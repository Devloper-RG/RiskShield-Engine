"""Smoke tests for the SBA Form 1919 Commercial Loan Vetting System.

These tests verify:
1. The SBA document parser produces a canonical ``SbaCase``.
2. The research workflow graph builds and validates.
3. The Case Knowledge Base can store/retrieve SBA loan cases.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.sba_parser import parse_sba_document
from src.case_kb import CaseKnowledgeBase
from src.schemas import SbaCase, SbaOwner
from src.workflow.research_flow import build_research_workflow


def test_parse_sba_case_dict() -> None:
    dict_data = {
        "case_id": "CASE-SBA-2025-0001",
        "form_type": "SBA Form 1919",
        "borrower_name": "Lakeside Precision Manufacturing LLC",
        "loan_amount": 750000.0,
        "owners": [
            {"name": "Robert Lakeside", "title": "President", "ownership_pct": 100.0}
        ],
    }
    case = parse_sba_document(dict_data)
    assert isinstance(case, SbaCase)
    assert case.case_id == "CASE-SBA-2025-0001"
    assert case.borrower_name == "Lakeside Precision Manufacturing LLC"
    assert case.loan_amount == 750000.0
    assert len(case.owners) == 1
    assert case.owners[0].name == "Robert Lakeside"


def test_workflow_builds_and_validates() -> None:
    wf = build_research_workflow()
    assert wf.graph is not None
    node_names = {n.name for n in wf.graph.nodes}
    expected = {
        "parse_acord",
        "deep_thinker",
        "company_research",
        "domain_research",
        "join_phase1",
        "human_in_the_loop",
        "evidence_processing",
        "formatter",
    }
    assert expected.issubset(node_names)


def test_case_kb_roundtrip() -> None:
    kb = CaseKnowledgeBase()
    case = SbaCase(case_id="KB-SBA-1", form_type="SBA Form 1919", borrower_name="Test Borrower LLC")
    kb.upsert_case(case)
    assert kb.has_case("KB-SBA-1")
    assert kb.get_case("KB-SBA-1") == case
    assert kb.get_case("missing") is None
