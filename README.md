# RiskShield Engine: SBA Form 1919 Commercial Loan Vetting System (Google ADK 2.0)

**RiskShield Engine** is a production-grade, dynamic multi-agent system built on **Google Agent Development Kit (ADK) 2.0** and **LlamaCloud Agentic Parser** that turns **SBA Form 1919 (Borrower Information Form)** commercial loan applications into verified credit risk profiles, audit logs, and formatted PDF loan underwriting reports.

---

## 🌟 Key Features

1. **LlamaCloud Agentic PDF Parsing**:
   Uploads 4-page SBA 1919 PDFs to LlamaCloud (`tier="agentic"`), converts complex form tables and checkboxes into high-fidelity Markdown (`data/*.md`), and extracts canonical `SbaCase` models via Gemini structured output.

2. **Phase 1 Parallel Initial Vetting**:
   - **Business Vetting Agent**: Verifies Secretary of State business registration, corporate standing, operational history, UCC lien filings, and BBB complaints.
   - **Principal Background Agent**: Verifies 20%+ Owners & Officers for hidden bankruptcies (Ch 7/11/13), civil litigation, tax liens, federal debarments (SAM.gov), and SBA loan eligibility.

3. **Phase 2 Deep Thinker Loan Planner (Max 3 Iterations)**:
   - Evaluates credit risk and eligibility gaps, dynamically dispatching the **Exploratory Financial Agent** for up to **3 iterations** to investigate open questions.

4. **Phase 3 Loan Officer Human-in-the-Loop Gate**:
   - Presents accumulated research findings in the terminal and prompts the loan officer for interactive review (`[Y/n]`). If rejected (`n`), accepts custom underwriter queries for a targeted exploratory research run.

5. **Phase 4 & 5 Synthesis & Reports**:
   - **Credit Risk & Evidence Synthesis Agent**: Produces a holistic underwriting recommendation (`APPROVE`, `DECLINE`, or `FLAG FOR LOAN FRAUD / SIU REVIEW`).
   - **Report Generator**: Auto-generates printable **SBA Commercial Loan Vetting Reports** in PDF (`reports/*.pdf`), HTML (`reports/*.html`), and Markdown (`reports/*.md`) alongside complete JSON execution audit traces (`research_logs/*.json`).

---

## 🚀 Quickstart & Execution Modes

### 1. Prerequisites & Environment Setup
```bash
# Install dependencies
pip install -r requirements.txt

# Configure environment variables in .env
GEMINI_API_KEY="your_gemini_api_key_here"
llama_api_key="your_llama_cloud_api_key_here"
```

---

### 2. Running the System

#### Standard Command (Paid Tier / Unthrottled Mode)
Disables halting delays and runs model calls at maximum speed with automated HITL approval:

```powershell
python run.py --input "data/SBA-1919-GOOD_001-Lakeside-Precision.pdf" --no-pacing --auto-approve
```

#### Interactive Loan Officer Review Mode (Default HITL Prompt)
Displays research summaries in the terminal and prompts for interactive approval and underwriter notes:

```powershell
python run.py --input "data/SBA-1919-GOOD_002-Golden-Oak-Veterinary-Clinic-PLLC.pdf" --no-pacing
```

*Interactive Terminal Prompt (Approval Flow):*
```text
Approve commercial loan vetting findings to proceed to credit risk synthesis? [Y/n]: Y
Enter optional loan officer notes (or press Enter to approve): Verified entity details. Proceed with approval.
```

*Interactive Terminal Prompt (Rejection & Targeted Investigation Flow):*
```text
Approve commercial loan vetting findings to proceed to credit risk synthesis? [Y/n]: n
Enter specific prompt/question for targeted loan officer research: Check UCC lien filings and Secretary of State good standing status

[ExploratoryResearch] [Loan Officer Query] Searching question: "Check UCC lien filings and Secretary of State good standing status"
[ExploratoryResearch] Completed targeted loan officer research task.
```

#### Free Tier 30s Pacing Mode (For Free Tier API Keys)
Paces model calls with a 30-second interval between nodes:

```powershell
python run.py --input "data/SBA-1919-GOOD_001-Lakeside-Precision.pdf" --free-tier --auto-approve
```

---

### 3. Diagnostic Key & Model Tester
Test API key health and Gemini model availability directly outside the workflow graph:

```powershell
python scripts/test_gemini_models.py
```

---

## 🏗 System Architecture & Workflow Graph

```text
                     SBA Form 1919 PDF Application
                                   │
                                   ▼
                    LlamaCloud Agentic PDF Parser
                        (tier="agentic" ➔ MD)
                                   │
                                   ▼
                    Canonical SbaCase Data Model
                     (Gemini Structured Output)
                                   │
                                   ▼
                          Case Knowledge Base
                                   │
                                   ▼
                  ┌─────────────────────────────────┐
                  │                                 │◄─────────────────┐
                  │  Deep Thinker / Planner Agent   │                  │
                  │ (Evaluates gaps & dispatches)   │                  │
                  │                                 │                  │
                  └──────┬───────────────────┬──────┘                  │
                         │                   │                         │
             PHASE 1:    │                   │  PHASE 2:               │
             INITIAL     │                   │  DEEP THINKING          │
             VETTING     │                   │  GAP ANALYSIS           │
            (Parallel)   │                   │  (Max 3 Iterations)     │
               ┌─────────┴─────────┐         │                         │
               ▼                   ▼         ▼                         │
     ┌──────────────────┐ ┌──────────────────┐ ┌──────────────────┐    │
     │ Business Vetting │ │    Principal     │ │   Exploratory    │    │
     │      Agent       │ │ Background Agent │ │ Financial Agent  │    │
     │ (SoS, UCC, BBB)  │ │ (SAM, Bankruptcy)│ │(Credit/Risks)    │    │
     └─────────┬────────┘ └─────────┬────────┘ └─────────┬────────┘    │
               └─────────┬──────────┘                    │             │
                         │                               │             │
                         ▼                               ▼             │
                  ┌─────────────────────────────────────────┐          │
                  │    Loan Officer Human-in-the-Loop       │          │
                  │ - Reviews accumulated research findings │          │
                  │ - Approves underwriting direction [Y/n] ├──────────┘
                  │ - Injects custom underwriter notes      │   Loop back
                  └────────────────────┬────────────────────┘  if unapproved
                                       │
                                       │ (When approved or auto-approved)
                                       ▼
                         ┌─────────────────────────┐
                         │ Credit Risk & Evidence  │
                         │    Synthesis Agent      │
                         │ (Approve/Decline/SIU)   │
                         └─────────────┬───────────┘
                                       │
                                       ▼
                         ┌─────────────────────────┐
                         │ Multi-Format Report     │
                         │     Generator           │
                         └─────────────┬───────────┘
                                       │
                                       ▼
                  ┌────────────────────┴────────────────────┐
                  ▼                                         ▼
     Printable Underwriting Reports            Full JSON Execution Audit Trace
       (reports/*.pdf, html, md)                   (research_logs/*.json)

```

---

## ⚙️ Configuration & Model Settings (`.env`)

All primary models, fallback candidate chains, rate limiters, LlamaCloud keys, and per-agent model overrides are fully configurable from `.env`:

```env
# Google Gemini API Key
GEMINI_API_KEY=your_gemini_api_key_here

# LlamaCloud API Key (For Agentic PDF Parsing)
llama_api_key=your_llama_cloud_api_key_here

# Global Primary Model Selection
GEMINI_MODEL=gemini-3.1-flash-lite

# Model Fallback Chain (Comma-separated order for rate-limit retries)
GEMINI_FALLBACK_MODELS=gemini-3.1-flash-lite,gemini-3.5-flash,gemini-2.0-flash

# Free Tier 30s Pacing Mode (Set to false for Paid Tier unthrottled execution)
FREE_TIER_MODE=false
FREE_TIER_INTERVAL=0.0

# Auto-Approve HITL Gate (Set to true for automated runs)
AUTO_APPROVE_HITL=false
```

---

## 📊 Output Artifacts & Reports

Upon workflow completion, outputs are automatically saved to two locations:

1. **Commercial Loan Vetting Reports (`reports/`)**:
   - `reports/loan_vetting_report_<case_id>_<timestamp>.pdf`: Professional printable PDF loan report with headers, metadata grids, owner equity table, risk badges, and underwriting recommendations.
   - `reports/loan_vetting_report_<case_id>_<timestamp>.html`: Styled HTML dashboard report.
   - `reports/loan_vetting_report_<case_id>_<timestamp>.md`: Markdown report.

2. **Step Trace Audit Logs (`research_logs/`)**:
   - `research_logs/case_<case_id>_<timestamp>.json`: Complete JSON audit trail capturing all prompt events, gap decisions, research findings, and confidence scores.

---

## 🧪 Testing

Run pytest to verify parser, schema validation, and workflow graph nodes:

```bash
pytest
```
