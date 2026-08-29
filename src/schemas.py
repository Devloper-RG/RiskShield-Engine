"""Pydantic data contracts for the SBA 1919 Commercial Loan Vetting Multi-Agent System.

Defines the canonical data model for SBA Form 1919 borrower applications,
principals/owners, eligibility responses, research outputs, and synthesized profiles.
"""

from __future__ import annotations

import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


class SbaOwner(BaseModel):
    """An owner or principal holding 20%+ equity in the applicant business."""

    name: str = Field(..., description="Full legal name of the principal/owner")
    title: str = Field("Owner", description="Corporate title e.g. President, CEO, Member")
    ownership_pct: float = Field(0.0, description="Percentage ownership (0 to 100)")
    tax_id: str | None = Field(None, description="SSN or FEIN of the principal")
    address: str | None = Field(None, description="Residential or business address")
    citizenship: str | None = Field(None, description="US Citizen, Lawful Permanent Resident, etc.")


class SbaEligibilityResponse(BaseModel):
    """Responses to SBA Form 1919 eligibility & background questions."""

    question_number: str = Field(..., description="Question number in SBA 1919 form e.g. Q1, Q2")
    question_text: str = Field(..., description="Brief question summary")
    response_value: bool | None = Field(None, description="True (Yes) or False (No)")
    explanation: str | None = Field(None, description="Applicant explanation if Yes")


class SbaCase(BaseModel):
    """Canonical model for an SBA Form 1919 Commercial Loan Application."""

    case_id: str = Field(..., description="Unique case identifier e.g. CASE-SBA-2025-0001")
    form_type: str = Field("SBA Form 1919", description="Form type")
    borrower_name: str = Field(..., description="Legal business name of the applicant")
    dba_name: str | None = Field(None, description="Trade name / DBA if applicable")
    tax_id: str | None = Field(None, description="Employer Identification Number (EIN) or SSN")
    address: str | None = Field(None, description="Physical business street address")
    loan_amount: float | None = Field(None, description="Requested commercial loan amount in USD")
    loan_purpose: str | None = Field(None, description="Intended loan purpose e.g. Working Capital, Equipment, Real Estate")
    owners: list[SbaOwner] = Field(default_factory=list, description="List of principals/owners with 20%+ equity")
    eligibility_responses: list[SbaEligibilityResponse] = Field(default_factory=list, description="SBA eligibility question responses")
    raw_fields: dict[str, Any] = Field(default_factory=dict, description="Raw unparsed form key-values")
    notes: str | None = Field(None, description="General notes or intake comments")


# Backward compatibility alias
AcordCase = SbaCase
AcordParty = SbaOwner


class EvidenceItem(BaseModel):
    """A single piece of research evidence backed by a source citation."""

    source: str = Field(..., description="Source URL or document citation")
    claim: str = Field(..., description="Fact or finding extracted")
    confidence: float = Field(1.0, description="Confidence rating 0.0 to 1.0")
    tags: list[str] = Field(default_factory=list, description="Categorization tags")


class ResearchOutput(BaseModel):
    """Output contract produced by a specialist research agent."""

    agent_name: str = Field(..., description="Name of the research agent e.g. business_vetting_agent")
    summary: str = Field(..., description="Detailed narrative report of research findings")
    evidence: list[EvidenceItem] = Field(default_factory=list, description="Extracted evidence items")
    gaps: list[str] = Field(default_factory=list, description="Open questions or missing information flagged")


class GapAnalysis(BaseModel):
    """Decision output produced by the Deep Thinker Loan Planner agent."""

    gaps: list[str] = Field(default_factory=list, description="List of unresolved credit/eligibility gaps")
    action: Literal["research_business", "research_principals", "explore", "continue"] = Field(
        ..., description="Next workflow action decision"
    )
    reasoning: str = Field(..., description="Rationale for the chosen action")


class HumanFeedback(BaseModel):
    """Feedback gate input provided by the Loan Officer."""

    approval: bool = Field(True, description="True if approved to proceed to evidence synthesis")
    comments: str = Field("", description="Loan officer comments or risk warnings")
    additional_info: str = Field("", description="Additional custom research instructions or notes")


class Profile(BaseModel):
    """Synthesized holistic commercial loan vetting & underwriting profile."""

    case_id: str = Field(..., description="Case identifier")
    summary: str = Field(..., description="Holistic loan underwriting summary narrative")
    borrower: SbaCase | None = Field(None, description="Parsed SBA 1919 loan application case")
    entities: list[SbaOwner] = Field(default_factory=list, description="List of key principals/owners")
    risk_factors: list[str] = Field(default_factory=list, description="Identified loan credit & legal risk factors")
    evidence: list[EvidenceItem] = Field(default_factory=list, description="Synthesized evidence inventory")


class FormattedOutput(BaseModel):
    """Final structured JSON output contract."""

    case_id: str = Field(..., description="Case identifier")
    profile: Profile = Field(..., description="Holistic commercial loan underwriting profile")
    confidence: float = Field(..., description="Overall confidence score (0.0 to 1.0)")
    generated_at: str | None = Field(None, description="ISO timestamp of generation")
    metadata_notes: str = Field("", description="Execution status and metadata notes")
