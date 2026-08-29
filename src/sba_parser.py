"""SBA Form 1919 Commercial Loan Application Parser supporting LlamaCloud Agentic Parser, Multimodal PDF, Markdown, Text, and JSON inputs.

Converts raw SBA 1919 loan submissions (.pdf, .md, .txt, .json) into the canonical
``SbaCase`` model consumed by the dynamic multi-agent loan vetting workflow.
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any

from google import genai
from google.genai import types

from .schemas import SbaCase, SbaOwner, SbaEligibilityResponse


class SbaParseError(Exception):
    """Raised when an SBA 1919 document cannot be parsed."""


# Backward compatibility alias
AcordParseError = SbaParseError


_PARSER_INSTRUCTION = """You are an expert commercial loan document parser specializing in SBA Form 1919 (Borrower Information Form).
Analyze the provided SBA Form 1919 document (which may be LlamaCloud Agentic Markdown, text, or a PDF layout).
Extract all loan application details, applicant business information, owners/principals (20%+ equity), and eligibility question responses.

Return a single valid JSON object matching this schema:

{
  "case_id": "CASE-SBA-YYYY-XXXX (generate if missing)",
  "form_type": "SBA Form 1919",
  "borrower_name": "Legal Business Name of Applicant Entity",
  "dba_name": "Trade Name / DBA if applicable",
  "tax_id": "EIN or Tax ID",
  "address": "Full Business Street Address",
  "loan_amount": 500000.0,
  "loan_purpose": "Working Capital, Equipment, Commercial Real Estate, Expansion, etc.",
  "owners": [
    {
      "name": "Principal Full Legal Name",
      "title": "Officer/Owner Title e.g. CEO, President, Member",
      "ownership_pct": 50.0,
      "tax_id": "SSN or FEIN",
      "address": "Address",
      "citizenship": "US Citizen"
    }
  ],
  "eligibility_responses": [
    {
      "question_number": "Q1",
      "question_text": "Is the Applicant or any Owner currently under indictment, criminal charges, or incarcerated?",
      "response_value": false,
      "explanation": "Explanation if Yes"
    }
  ],
  "raw_fields": {
    "bank_name": "Lending Bank Name",
    "naics_code": "NAICS Industry Code",
    "num_employees": 15
  },
  "notes": "Free-text summary of loan application request and applicant profile"
}

DO NOT invent or use placeholder names. Extract the exact applicant business name, owner names, addresses, and details present in the document. Return ONLY valid JSON.
"""


def extract_retry_delay_from_error(err_str: str, buffer_seconds: float = 3.0) -> float:
    """Extract exact retry delay seconds from Gemini 429 error message and add safety buffer."""
    match1 = re.search(r"retry in (\d+(?:\.\d+)?)s", err_str, re.IGNORECASE)
    if match1:
        return float(match1.group(1)) + buffer_seconds

    match2 = re.search(r"retrydelay['\"\s:]+(\d+)s", err_str, re.IGNORECASE)
    if match2:
        return float(match2.group(1)) + buffer_seconds

    return 15.0 + buffer_seconds


def _parse_pdf_with_llama_cloud(file_path: Path) -> Path | None:
    """Parse a PDF document using LlamaCloud agentic parser and save as a Markdown file."""
    llama_key = os.getenv("llama_api_key") or os.getenv("LLAMA_API_KEY")
    if not llama_key:
        return None

    try:
        from llama_cloud import LlamaCloud

        print(f"\n[LlamaCloud] Uploading and parsing SBA 1919 PDF via LlamaCloud Agentic Parser: {file_path.name}...")
        client = LlamaCloud(api_key=llama_key)

        with open(file_path, "rb") as f:
            file_obj = client.files.create(file=f, purpose="parse")

        result = client.parsing.parse(
            file_id=file_obj.id,
            tier="agentic",
            version="latest",
            expand=["markdown"],
        )

        full_markdown = "\n\n".join(
            page.markdown for page in result.markdown.pages if hasattr(page, "markdown") and page.markdown
        )

        output_md_path = file_path.with_suffix(".md")
        with open(output_md_path, "w", encoding="utf-8") as f:
            f.write(full_markdown)

        print(f"[LlamaCloud] SUCCESS: Saved parsed Markdown to: {output_md_path}")
        return output_md_path
    except Exception as exc:
        print(f"[LlamaCloudWarning] LlamaCloud parsing failed ({exc}). Falling back to native Gemini PDF parser...")
        return None


def parse_sba_document(doc: str | Path | dict[str, Any]) -> SbaCase:
    """Parse an SBA 1919 document (.pdf, .md, .txt, .json, or dict) into a canonical SbaCase.

    Args:
        doc: Either a file path (.pdf, .md, .txt, .json), a raw JSON string, or a dict.

    Returns:
        An ``SbaCase`` canonical model.

    Raises:
        SbaParseError: If the document cannot be read or parsed.
    """
    if isinstance(doc, dict):
        return _build_case_from_dict(doc)

    doc_path = Path(doc)
    if not doc_path.exists() and str(doc).strip().startswith("{"):
        try:
            data = json.loads(str(doc))
            return _build_case_from_dict(data)
        except Exception as exc:
            raise SbaParseError(f"Could not parse JSON string: {exc}") from exc

    if not doc_path.exists():
        raise SbaParseError(f"File not found: {doc_path}")

    suffix = doc_path.suffix.lower()

    if suffix == ".json":
        try:
            data = json.loads(doc_path.read_text(encoding="utf-8"))
            return _build_case_from_dict(data)
        except Exception as exc:
            raise SbaParseError(f"Failed to parse JSON file {doc_path}: {exc}") from exc

    if suffix == ".pdf":
        parsed_md_path = _parse_pdf_with_llama_cloud(doc_path)
        if parsed_md_path and parsed_md_path.exists():
            doc_path = parsed_md_path

    return _parse_with_gemini_or_text(doc_path)


# Alias for backward compatibility
parse_acord_document = parse_sba_document


def _build_case_from_dict(data: dict[str, Any]) -> SbaCase:
    """Hydrate an SbaCase model directly from a dictionary."""
    try:
        form_type = str(data.get("form_type", "SBA Form 1919"))
        case = SbaCase.model_validate(data)
        if not case.form_type:
            case.form_type = form_type
        if not case.case_id:
            case.case_id = f"CASE-SBA-{abs(hash(json.dumps(data, default=str))) % 10000:04d}"
        return case
    except Exception as exc:
        raise SbaParseError(f"Failed to validate SbaCase model: {exc}") from exc


def _parse_with_gemini_or_text(file_path: Path, max_retries: int = 5) -> SbaCase:
    """Parse PDF, Markdown, or Text SBA 1919 documents using Gemini multimodal extraction with text parsing fallback."""
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")

    if api_key:
        try:
            client = genai.Client(api_key=api_key)
            model_name = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")

            suffix = file_path.suffix.lower()
            contents: list[Any] = [_PARSER_INSTRUCTION]

            if suffix == ".pdf":
                pdf_text = ""
                try:
                    import pypdf
                    reader = pypdf.PdfReader(file_path)
                    pdf_text = "\n".join([page.extract_text() for page in reader.pages if page.extract_text()])
                except Exception:
                    pass

                if pdf_text and len(pdf_text.strip()) > 30:
                    contents.append(f"SBA Form 1919 Document Text ({file_path.name}):\n\n{pdf_text}")
                else:
                    file_bytes = file_path.read_bytes()
                    contents.append(
                        types.Part.from_bytes(
                            data=file_bytes,
                            mime_type="application/pdf",
                        )
                    )
            else:
                text_content = file_path.read_text(encoding="utf-8")
                contents.append(f"SBA Form 1919 Document Content ({file_path.name}):\n\n{text_content}")

            for attempt in range(1, max_retries + 1):
                try:
                    try:
                        from .config import GLOBAL_CALL_TRACKER
                    except ImportError:
                        from config import GLOBAL_CALL_TRACKER
                    GLOBAL_CALL_TRACKER.increment_and_log("sba_parser", model_name)

                    response = client.models.generate_content(
                        model=model_name,
                        contents=contents,
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                        ),
                    )

                    if response.text:
                        text = response.text.strip()
                        text = re.sub(r"^```json\s*", "", text, flags=re.IGNORECASE)
                        text = re.sub(r"```$", "", text).strip()
                        
                        data = json.loads(text)
                        return _build_case_from_dict(data)
                except Exception as exc:
                    err_str = str(exc)
                    print(f"[ParserError] Failed model call ({type(exc).__name__}: {exc})")
                    if ("429" in err_str or "RESOURCE_EXHAUSTED" in err_str or "quota" in err_str.lower()) and attempt < max_retries:
                        wait_time = extract_retry_delay_from_error(err_str, buffer_seconds=3.0)
                        print(f"[RateLimiter] Gemini 429 rate limit hit during SBA parsing. Sleeping {wait_time:.2f}s (with +3s buffer) [Attempt {attempt}/{max_retries}]...")
                        time.sleep(wait_time)
                    else:
                        break
        except Exception:
            pass

    # Deterministic fallback parsing for Markdown/Text files
    if file_path.suffix.lower() != ".pdf":
        return _fallback_text_parser(file_path)

    raise SbaParseError(f"Could not parse document {file_path}. Gemini API quota exhausted and PDF fallback requires API key.")


def _fallback_text_parser(file_path: Path) -> SbaCase:
    """Parse Markdown/Text SBA document using key-value regex matching."""
    content = file_path.read_text(encoding="utf-8")
    
    borrower_match = re.search(r"(?:Borrower|Business Name|Legal Name)[:\*]*\s*([^\n]+)", content, re.IGNORECASE)
    borrower_name = borrower_match.group(1).strip() if borrower_match else "Applicant Entity"

    addr_match = re.search(r"(?:Address|Location)[:\*]*\s*([^\n]+)", content, re.IGNORECASE)
    address = addr_match.group(1).strip() if addr_match else "Commercial Location"

    owner = SbaOwner(name=borrower_name, title="President / Owner", ownership_pct=100.0, address=address)

    return SbaCase(
        case_id="CASE-SBA-2025-0001",
        form_type="SBA Form 1919",
        borrower_name=borrower_name,
        address=address,
        owners=[owner],
        notes=f"Parsed from {file_path.name}",
    )
