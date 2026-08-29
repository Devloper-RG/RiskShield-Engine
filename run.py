"""Local CLI Entry Point for SBA Form 1919 Commercial Loan Vetting System.

Parses an SBA Form 1919 submission (.pdf, .md, .txt, .json), builds the ADK 2.0 dynamic research
workflow, and executes business vetting, principal background, gap analysis, and credit synthesis.

Usage:
    python run.py --input "data/SBA-1919-GOOD_001-Lakeside-Precision.pdf" --no-pacing
    python run.py --input "data/SBA-1919-FRAUD_001-Swift-Capital.pdf" --no-pacing --auto-approve
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

# Monkey-patch aiohttp for google-genai compatibility with older aiohttp versions
import aiohttp
if not hasattr(aiohttp, "ClientConnectorDNSError"):
    setattr(aiohttp, "ClientConnectorDNSError", getattr(aiohttp, "ClientConnectorError", Exception))

from dotenv import load_dotenv
try:
    from google.adk import App, Runner
except ImportError:
    try:
        from google.adk.apps import App
    except ImportError:
        App = None
    from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from src.sba_parser import parse_sba_document
from src.case_kb import get_kb
from src.workflow.research_flow import build_research_workflow

# Load environment variables from .env
load_dotenv()


def main() -> None:
    """Run local commercial loan vetting execution on specified input document."""
    parser = argparse.ArgumentParser(
        description="SBA Form 1919 Commercial Loan Vetting & Underwriting System (Google ADK 2.0)"
    )
    parser.add_argument(
        "--input",
        type=str,
        default=str(Path("data") / "SBA-1919-GOOD_001-Lakeside-Precision.pdf"),
        help="Path to input SBA 1919 document (.pdf, .md, .txt, .json)",
    )
    parser.add_argument(
        "--free-tier",
        action="store_true",
        help="Enable Free Tier mode with 30s pacing between model calls",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=30.0,
        help="Pacing interval in seconds for model calls (default: 30.0s)",
    )
    parser.add_argument(
        "--no-pacing",
        action="store_true",
        help="Run at full speed with zero halting intervals (for Paid Tier / Enterprise API keys)",
    )
    parser.add_argument(
        "--auto-approve",
        action="store_true",
        help="Auto-approve Loan Officer Human-in-the-Loop review gate without interactive terminal prompts",
    )
    args = parser.parse_args()

    if args.auto_approve:
        os.environ["AUTO_APPROVE_HITL"] = "true"

    if args.no_pacing:
        os.environ["FREE_TIER_MODE"] = "false"
        os.environ["FREE_TIER_INTERVAL"] = "0"
    elif args.free_tier:
        os.environ["FREE_TIER_MODE"] = "true"
        os.environ["FREE_TIER_INTERVAL"] = str(args.interval)

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"[Error] Specified input file does not exist: {input_path}")
        sys.exit(1)

    print("=" * 80)
    print(f"RiskShield Engine: SBA Form 1919 Commercial Loan Vetting System (Google ADK 2.0)")
    print(f"Input Document: {input_path.resolve()}")
    print("=" * 80)

    # 1. Clear previous session state & parse input document into canonical SbaCase
    kb = get_kb()
    kb.clear()

    print("\n[Step 1] Parsing SBA Form 1919 document into canonical loan case model...")
    case = parse_sba_document(input_path)
    kb.upsert_case(case)

    print(f"Successfully Parsed Case ID: '{case.case_id}' | Form Type: '{case.form_type}'")
    print(f"Borrower Business: {case.borrower_name} ({case.address or 'N/A'})")
    if case.owners:
        print(f"Principals/Owners ({len(case.owners)} identified): {', '.join([o.name for o in case.owners])}")

    # 2. Build ADK App, Session Service & Runner
    print("\n[Step 2] Initializing Multi-Agent Dynamic Workflow Graph & Session Service...")
    workflow = build_research_workflow()
    app_name = "sba_loan_vetting_system"
    session_id = f"session_{case.case_id}"
    user_id = "local_loan_officer"

    app = App(name=app_name, root_agent=workflow)
    runner = Runner(
        app=app,
        session_service=InMemorySessionService(),
        auto_create_session=True,
    )

    # 3. Execute Workflow
    user_message = json.dumps({"doc_path": str(input_path.resolve()), "case_id": case.case_id})
    print("\n[Step 3] Executing Dynamic Multi-Agent Loan Vetting Workflow Loops...\n")

    async def _run() -> None:
        async with runner:
            async for event in runner.run_async(
                user_id=user_id,
                session_id=session_id,
                new_message=types.UserContent(parts=[types.Part(text=user_message)]),
            ):
                if event.is_final_response():
                    print("-" * 80)
                    print("WORKFLOW COMPLETE - FINAL RESPONSE SUMMARY:")
                    print("-" * 80)
                    if event.content and getattr(event.content, "parts", None):
                        for part in event.content.parts:
                            if getattr(part, "text", None):
                                print(part.text)
                    elif hasattr(event, "text") and event.text:
                        print(event.text)

    asyncio.run(_run())

    # Output final summary from Case KB
    formatted = kb.get_formatted(case.case_id)
    if formatted:
        print("\n" + "=" * 80)
        print("FINAL STRUCTURED LOAN VETTING JSON:")
        print("=" * 80)
        print(json.dumps(formatted.model_dump(mode="json"), indent=2))

    log_path = Path("research_logs")
    log_files = sorted(log_path.glob(f"case_{case.case_id}_*.json"))
    if log_files:
        print("\n" + "=" * 80)
        print(f"AUDIT TRAIL PERSISTED TO FILE:\n{log_files[-1].resolve()}")
        print("=" * 80)


if __name__ == "__main__":
    main()
