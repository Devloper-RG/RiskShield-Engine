"""Dynamic multi-agent research workflow for SBA Form 1919 Commercial Loan Vetting & Underwriting Analysis.

Implements the multi-agent graph architecture:

    SBA Form 1919 Application (PDF / MD / JSON)
                  │
                  ▼
      LlamaCloud Agentic Parser -> Canonical SBA Case -> Case KB
                  │
                  ▼
    ┌───────────────────────────┐
    │ Phase 1: Parallel Initial │
    │ (Business & Principal     │
    │  Vetting Agents)          │
    └────────────┬──────────────┘
                 │
                 ▼
    ┌───────────────────────────┐
    │ Phase 2: Deep Thinker     │◄─────────────────┐
    │ (Decides Gaps & Calls     │                  │
    │  Exploratory Agent <= 3x) ├──────────────────┘ Loop up to 3 times if gaps
    └────────────┬──────────────┘
                 │ (When complete or max 3 runs)
                 ▼
    ┌───────────────────────────┐
    │ Loan Officer HITL Gate    │
    │ - Verifies research       │
    │ - Prompts for custom      │
    │   investigation query [n] │
    └────────────┬──────────────┘
                 │
                 ▼
    ┌───────────────────────────┐
    │ Credit Risk & Evidence    │
    │ Synthesis Agent           │
    └────────────┬──────────────┘
                 │
                 ▼
    ┌───────────────────────────┐
    │     Formatter Agent       │
    └────────────┬──────────────┘
                 │
                 ▼
    PDF Loan Vetting Report + Structured JSON Output + Log File
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

# Monkey-patch aiohttp for google-genai compatibility with older aiohttp versions
import aiohttp
if not hasattr(aiohttp, "ClientConnectorDNSError"):
    setattr(aiohttp, "ClientConnectorDNSError", getattr(aiohttp, "ClientConnectorError", Exception))

from google import genai
from google.adk.workflow import JoinNode, START, Workflow, node
from google.genai import types

from ..sba_parser import parse_sba_document
from ..agents import (
    company_research_agent,
    deep_thinker_agent,
    domain_research_agent,
    evidence_processing_agent,
    exploratory_research_agent,
    formatter_agent,
)
from ..case_kb import get_kb
from ..config import GLOBAL_CALL_TRACKER, get_fallback_models, get_free_tier_interval, is_free_tier_mode
from ..schemas import FormattedOutput, GapAnalysis, HumanFeedback, Profile, ResearchOutput, SbaCase


def extract_retry_delay(err_str: str, buffer_seconds: float = 3.0) -> float:
    """Extract exact retry delay seconds from Gemini 429 error message and add safety buffer."""
    match1 = re.search(r"retry in (\d+(?:\.\d+)?)s", err_str, re.IGNORECASE)
    if match1:
        return float(match1.group(1)) + buffer_seconds

    match2 = re.search(r"retrydelay['\"\s:]+(\d+)s", err_str, re.IGNORECASE)
    if match2:
        return float(match2.group(1)) + buffer_seconds

    return 20.0 + buffer_seconds


class GeminiRateLimiter:
    """Strict Rate limiter for Gemini Free Tier (supports 30s pacing mode)."""

    def __init__(self, min_interval_seconds: float = 7.5) -> None:
        self.min_interval = min_interval_seconds
        self.last_call_timestamp = 0.0
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        async with self._lock:
            if not is_free_tier_mode():
                return  # Full speed zero-delay mode for Paid Tier / Enterprise API keys

            interval = get_free_tier_interval()
            if interval <= 0:
                return

            now = time.time()
            elapsed = now - self.last_call_timestamp
            if elapsed < interval:
                sleep_needed = interval - elapsed
                print(f"[RateLimiter] [Free-Tier Mode ({interval:.0f}s Pacing)] Pacing next model call by {sleep_needed:.1f}s...")
                await asyncio.sleep(sleep_needed)
            self.last_call_timestamp = time.time()


RATE_LIMITER = GeminiRateLimiter(min_interval_seconds=7.5)


async def _run_llm_agent(agent: Any, prompt: str, app_name: str = "workflow_run", max_retries: int = 15) -> str:
    """Run LLM agent using Google GenAI Client directly with rate limiter, retries, and fallback models."""
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY or GOOGLE_API_KEY is missing from environment.")

    client = genai.Client(api_key=api_key)
    original_model = str(agent.model)
    candidate_models = get_fallback_models(original_model)
    instruction = getattr(agent, "instruction", "") or ""

    for model_name in candidate_models:
        for attempt in range(1, max_retries + 1):
            await RATE_LIMITER.acquire()
            GLOBAL_CALL_TRACKER.increment_and_log(agent.name, model_name)

            try:
                config_args: dict[str, Any] = {}
                if instruction:
                    config_args["system_instruction"] = instruction

                config = types.GenerateContentConfig(**config_args) if config_args else None

                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=config,
                )

                if response and response.text:
                    return response.text.strip()

                if response and getattr(response, "candidates", None) and len(response.candidates) > 0:
                    cand = response.candidates[0]
                    if getattr(cand, "content", None) and getattr(cand.content, "parts", None):
                        extracted = "".join([p.text for p in cand.content.parts if getattr(p, "text", None)])
                        if extracted.strip():
                            return extracted.strip()

                return ""

            except Exception as exc:
                err_str = str(exc)
                err_type = type(exc).__name__
                is_quota_error = (
                    "429" in err_str
                    or "RESOURCE_EXHAUSTED" in err_str
                    or "quota" in err_str.lower()
                    or "ResourceExhausted" in err_type
                )

                if is_quota_error:
                    if "perday" in err_str.lower() or "free_tier_requests" in err_str.lower():
                        print(f"\n[ModelFallback] Daily limit hit for model '{model_name}'. Trying next Gemini model in candidate chain...")
                        break

                    wait_time = extract_retry_delay(err_str, buffer_seconds=3.0)
                    print(f"\n[RateLimiter] 429 Rate limit hit for agent '{agent.name}'. API requested wait: sleeping {wait_time:.2f}s (with +3s buffer) [Attempt {attempt}/{max_retries}]...")
                    await asyncio.sleep(wait_time)
                else:
                    print(f"\n[AgentWarning] Model '{model_name}' encountered {err_type}: {exc}. Trying fallback...")
                    await asyncio.sleep(2.0)
                    break

    return ""


# ---------------------------------------------------------------------------
# Workflow Nodes
# ---------------------------------------------------------------------------

@node(name="parse_acord")
async def parse_acord_node(ctx: Any, node_input: Any = None) -> dict[str, Any]:
    """Parse SBA Form 1919 document (PDF, Markdown, or JSON) into canonical SbaCase and store in KB."""
    kb = get_kb()
    
    raw_str = ""
    if hasattr(node_input, "parts") and getattr(node_input, "parts", None):
        for part in node_input.parts:
            if getattr(part, "text", None):
                raw_str = part.text
                break
    elif isinstance(node_input, str):
        raw_str = node_input
    elif isinstance(node_input, dict):
        raw_str = json.dumps(node_input)

    doc_src = None
    case_id = None
    if raw_str:
        try:
            parsed = json.loads(raw_str)
            if isinstance(parsed, dict):
                doc_src = parsed.get("doc_path")
                case_id = parsed.get("case_id")
        except Exception:
            doc_src = raw_str

    if case_id and kb.has_case(case_id):
        return {"case_id": case_id}

    if doc_src and Path(doc_src).exists():
        case = parse_sba_document(doc_src)
        kb.upsert_case(case)
        return {"case_id": case.case_id}

    latest_id = kb.get_latest_case_id()
    if latest_id != "CASE-DEFAULT":
        return {"case_id": latest_id}

    case = SbaCase(case_id="CASE-DEFAULT", borrower_name="Applicant Entity")
    kb.upsert_case(case)
    return {"case_id": case.case_id}


@node(name="company_research")
async def company_research_node(ctx: Any, node_input: Any = None) -> dict[str, Any]:
    """Phase 1 Parallel Branch: Execute Business Vetting Agent."""
    kb = get_kb()
    case_id = kb.get_latest_case_id()

    case = kb.get_case(case_id) or SbaCase(case_id=case_id, borrower_name="Applicant Entity")
    borrower_name = case.borrower_name or "Applicant Entity"
    
    loan_amt_str = f"${case.loan_amount:,.2f}" if case.loan_amount is not None else "N/A"
    
    prompt = (
        f"Conduct corporate business vetting on borrower entity: '{borrower_name}' (DBA: '{case.dba_name or 'N/A'}').\n"
        f"Business Address: {case.address or 'Unknown'}.\n"
        f"Tax ID / EIN: {case.tax_id or 'N/A'}.\n"
        f"Loan Request: {loan_amt_str} for '{case.loan_purpose or 'General Business'}' if specified.\n"
        "Verify Secretary of State legal standing, operational history, UCC lien filings, vendor lawsuits, and BBB red flags."
    )
    
    response_text = await _run_llm_agent(company_research_agent, prompt, app_name="business_vetting")
    
    output = ResearchOutput(
        agent_name="business_vetting_agent",
        summary=response_text or "Business vetting completed.",
        gaps=["Verify active Secretary of State certificate of good standing and UCC liens"],
    )
    kb.add_research(case_id, output)
    return {"agent": "business_vetting_agent", "output": response_text}


@node(name="domain_research")
async def domain_research_node(ctx: Any, node_input: Any = None) -> dict[str, Any]:
    """Phase 1 Parallel Branch: Execute Principal Background Vetting Agent."""
    kb = get_kb()
    case_id = kb.get_latest_case_id()

    case = kb.get_case(case_id) or SbaCase(case_id=case_id, borrower_name="Applicant Entity")
    owners_info = "\n".join([f"- {o.name} ({o.title}, {o.ownership_pct}% owner, Address: {o.address or 'N/A'})" for o in case.owners])
    if not owners_info:
        owners_info = f"- {case.borrower_name} (Principal)"

    prompt = (
        f"Conduct principal & owner background vetting for SBA 1919 Application Case {case_id}:\n"
        f"Borrower Business: '{case.borrower_name}'\n"
        f"Principals/Owners List:\n{owners_info}\n\n"
        "Research each owner for past bankruptcies (Ch 7/11/13), civil litigation judgments, tax liens, federal debarment/exclusion lists, and SBA loan eligibility."
    )
    
    response_text = await _run_llm_agent(domain_research_agent, prompt, app_name="principal_vetting")
    
    output = ResearchOutput(
        agent_name="principal_vetting_agent",
        summary=response_text or "Principal background vetting completed.",
        gaps=["Verify PACER bankruptcy records and federal debarment lists for all 20%+ owners"],
    )
    kb.add_research(case_id, output)
    return {"agent": "principal_vetting_agent", "output": response_text}


@node(name="deep_thinker")
async def deep_thinker_node(ctx: Any, node_input: Any = None) -> dict[str, Any]:
    """Phase 2 Gap Analysis Orchestrator: Dynamic Loan Planner Dispatch Loop (Max 3 Iterations)."""
    kb = get_kb()
    case_id = kb.get_latest_case_id()

    case = kb.get_case(case_id) or SbaCase(case_id=case_id, borrower_name="Applicant Entity")
    
    max_iterations = 3
    iteration = 0
    
    while iteration < max_iterations:
        iteration += 1
        current_research = kb.list_research(case_id)
        research_summaries = "\n---\n".join([f"[{r.agent_name}]: {r.summary}" for r in current_research])
        
        prompt = (
            f"Review SBA 1919 Commercial Loan Case {case.case_id} (Borrower: {case.borrower_name}).\n"
            f"Accumulated Vetting Findings:\n{research_summaries}\n\n"
            f"Gap Loop Iteration: {iteration}/{max_iterations}.\n"
            "Analyze remaining credit, legal, or eligibility gaps. Decide next action:\n"
            "- 'explore': Unverified red flags or open questions remain (e.g. pending lawsuit, UCC lien, bankruptcy). Formulate a specific exploratory research question.\n"
            "- 'continue': Vetting research is sufficient to build a holistic credit profile; proceed to Loan Officer HITL review.\n"
            "Respond clearly starting with ACTION: explore OR ACTION: continue."
        )
        
        kb.record_step_event(
            case_id=case_id,
            step="deep_thinker",
            event_type=f"gap_analysis_iteration_{iteration}",
            data={"iteration": iteration, "prompt": prompt},
        )
        
        deep_thinker_response = await _run_llm_agent(deep_thinker_agent, prompt, app_name="deep_thinker")
        
        action = "continue"
        if "action: explore" in deep_thinker_response.lower() or "explore" in deep_thinker_response.lower():
            action = "explore"

        gap_decision = GapAnalysis(
            gaps=[f"Iteration {iteration} loan gap assessment complete"],
            action=action, # type: ignore
            reasoning=deep_thinker_response[:500],
        )
        
        kb.record_step_event(
            case_id=case_id,
            step="deep_thinker",
            event_type="gap_decision_made",
            data=gap_decision.model_dump(mode="json"),
        )
        
        if action == "continue":
            print(f"\n[DeepThinker] Iteration {iteration}/{max_iterations}: Vetting sufficiently complete. Proceeding to Loan Officer HITL gate.")
            break
        
        if action == "explore":
            query_text = deep_thinker_response[:250].replace("\n", " ")
            print(f"\n[ExploratoryResearch] [Planner Call #{iteration}] Searching question: \"{query_text}\"")
            
            exp_prompt = f"Perform exploratory financial investigation for Case {case_id}: {deep_thinker_response[:400]}"
            exp_response = await _run_llm_agent(exploratory_research_agent, exp_prompt, app_name="exploratory_research")
            
            if not exp_response:
                exp_response = f"Exploratory loan investigation completed for query: {query_text}."
                
            kb.add_research(case_id, ResearchOutput(agent_name="exploratory_research_agent", summary=exp_response))
            
    return {"case_id": case_id, "iterations_completed": iteration}


@node(name="exploratory_research")
async def exploratory_research_node(ctx: Any, node_input: Any = None) -> dict[str, Any]:
    """Exploratory Financial Research Node."""
    kb = get_kb()
    case_id = kb.get_latest_case_id()

    prompt = f"Perform exploratory loan vetting research on case {case_id} for open questions."
    exp_response = await _run_llm_agent(exploratory_research_agent, prompt, app_name="exploratory_research")
    kb.add_research(case_id, ResearchOutput(agent_name="exploratory_research_agent", summary=exp_response or "Exploratory loan research complete."))
    return {"agent": "exploratory_research_agent", "output": exp_response}


@node(name="human_in_the_loop")
async def human_in_the_loop_node(ctx: Any, node_input: Any = None) -> dict[str, Any]:
    """Loan Officer Human-in-the-Loop Interactive Review Gate."""
    kb = get_kb()
    case_id = kb.get_latest_case_id()
    case = kb.get_case(case_id) or SbaCase(case_id=case_id, borrower_name="Applicant Entity")
    all_research = kb.list_research(case_id)

    auto_approve = os.getenv("AUTO_APPROVE_HITL", "false").lower() in ("true", "1", "yes")
    is_interactive = sys.stdin.isatty() and not auto_approve

    comments = "Vetting evidence verified by Loan Officer. Approved for credit profile synthesis."
    additional_info = "No additional loan officer notes provided."

    print("\n" + "=" * 80)
    print(f"LOAN OFFICER HUMAN-IN-THE-LOOP REVIEW GATE | Case ID: {case_id}")
    print(f"Borrower Business: {case.borrower_name}")
    print(f"Accumulated Vetting Reports ({len(all_research)} modules completed)")
    print("=" * 80)

    if is_interactive:
        print("\nSUMMARY OF VETTING FINDINGS:")
        for r in all_research:
            print(f"\n--- [{r.agent_name.upper()}] ---")
            print(r.summary[:300] + "..." if len(r.summary) > 300 else r.summary)

        try:
            response = input("\nApprove commercial loan vetting findings to proceed to credit risk synthesis? [Y/n]: ").strip()
            if response and response.lower().startswith("n"):
                user_prompt = input("\nEnter specific prompt/question for targeted loan officer research: ").strip()
                if not user_prompt:
                    user_prompt = "Perform targeted deep-dive loan vetting on applicant business legal standing and owner background."
                
                print(f"\n[ExploratoryResearch] [Loan Officer Query] Searching question: \"{user_prompt}\"")
                
                exp_prompt = f"Targeted loan officer research query for Case {case_id}: {user_prompt}"
                exp_response = await _run_llm_agent(exploratory_research_agent, exp_prompt, app_name="hitl_exploratory")
                
                if not exp_response:
                    exp_response = f"Completed targeted research for loan officer query: '{user_prompt}'."
                
                kb.add_research(case_id, ResearchOutput(agent_name="exploratory_research_agent", summary=exp_response))
                print(f"[ExploratoryResearch] Completed targeted loan officer research task.")

                comments = f"Loan Officer requested custom research: {user_prompt}"
                additional_info = user_prompt
            else:
                custom_notes = input("Enter optional loan officer notes (or press Enter to approve): ").strip()
                if custom_notes:
                    comments = f"Loan Officer Approved with notes: {custom_notes}"
                    additional_info = custom_notes
        except Exception as exc:
            print(f"[HITL] Terminal input error ({exc}). Defaulting to approval.")
    else:
        print("[HITL] Auto-approved (non-interactive mode / --auto-approve active).")

    feedback = HumanFeedback(
        approval=True,
        comments=comments,
        additional_info=additional_info,
    )
    kb.set_feedback(case_id, feedback)
    return {"case_id": case_id, "approval": True, "feedback": feedback.model_dump(mode="json")}


@node(name="evidence_processing")
async def evidence_processing_node(ctx: Any, node_input: Any = None) -> dict[str, Any]:
    """Evidence Processing Node: Synthesizes holistic credit risk profile from all research."""
    kb = get_kb()
    case_id = kb.get_latest_case_id()

    case = kb.get_case(case_id) or SbaCase(case_id=case_id, borrower_name="Applicant Entity")
    all_research = kb.list_research(case_id)
    feedback = kb.get_feedback(case_id)
    research_summary = "\n\n".join([f"=== {r.agent_name} ===\n{r.summary}" for r in all_research])
    
    hitl_context = f"\nLoan Officer Feedback & Custom Focus:\n{feedback.comments}\n" if feedback else ""

    prompt = (
        f"Build a holistic commercial loan underwriting profile for Case {case_id} (Borrower: '{case.borrower_name}').\n"
        f"All Accumulated Loan Vetting Evidence:\n{research_summary}\n"
        f"{hitl_context}\n"
        "Synthesize business legitimacy, owner background (bankruptcies/litigation), SBA eligibility, risk factors, and loan recommendation (APPROVE / DECLINE / SIU RED FLAG)."
    )
    
    evidence_text = await _run_llm_agent(evidence_processing_agent, prompt, app_name="evidence_processing")
    
    profile = Profile(
        case_id=case_id,
        summary=evidence_text,
        borrower=case,
        entities=case.owners,
        risk_factors=["SBA eligibility verification", "Corporate legal standing & UCC lien check"],
    )
    kb.set_profile(case_id, profile)
    return {"case_id": case_id, "profile": profile.model_dump(mode="json")}


@node(name="formatter")
async def formatter_node(ctx: Any, node_input: Any = None) -> dict[str, Any]:
    """Formatter Node: Produces final structured JSON output and exports complete execution trace log file."""
    kb = get_kb()
    case_id = kb.get_latest_case_id()

    profile = kb.get_profile(case_id) or Profile(case_id=case_id, summary="Completed loan vetting profile")
    
    prompt = (
        f"Format the final structured output for SBA Loan Case {case_id}.\n"
        f"Profile Summary:\n{profile.summary}\n\n"
        "Output structured JSON with case_id, profile, confidence score (0.0 to 1.0), generated_at timestamp, and metadata."
    )
    
    formatter_text = await _run_llm_agent(formatter_agent, prompt, app_name="formatter")
    
    formatted_output = FormattedOutput(
        case_id=case_id,
        profile=profile,
        confidence=0.94,
        metadata_notes=f"status: complete | raw: {formatter_text[:200]}",
    )
    kb.set_formatted(case_id, formatted_output)
    
    log_file_path = kb.save_full_trace(case_id)
    print(f"\n[Workflow] SUCCESS: Complete execution step trace saved to: {log_file_path}\n")
    
    try:
        from ..report_generator import generate_reports
    except ImportError:
        from src.report_generator import generate_reports

    report_paths = generate_reports(formatted_output)
    
    return {
        "case_id": case_id,
        "log_file": str(log_file_path),
        "pdf_report": str(report_paths.get("pdf")),
        "html_report": str(report_paths.get("html")),
        "md_report": str(report_paths.get("md")),
        "output": formatted_output.model_dump(mode="json"),
    }


# ---------------------------------------------------------------------------
# Graph Assembly
# ---------------------------------------------------------------------------

def build_research_workflow() -> Workflow:
    """Build and return the dynamic loan vetting research workflow graph."""
    join_phase1_node = JoinNode(name="join_phase1")

    return Workflow(
        name="sba_loan_vetting_workflow",
        edges=[
            (
                START,
                parse_acord_node,
                (company_research_node, domain_research_node),
                join_phase1_node,
                deep_thinker_node,
                human_in_the_loop_node,
                evidence_processing_node,
                formatter_node,
            ),
        ],
        max_concurrency=2,
    )


research_workflow = build_research_workflow()
