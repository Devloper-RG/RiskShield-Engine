# ACORD Research Agent - Scaffolding TODO

## Plan

### Information Gathered
- **ADK Version**: `google-adk 2.5.0` installed in Anaconda env.
- **Workflow API** (`google.adk.workflow`):
  - `Workflow` class with `edges` defining graph; supports parallel fan-out (tuples), conditional routing (`route`), `max_concurrency`, `JoinNode` synchronization.
  - `@node` decorator wraps functions into `FunctionNode`s.
  - **Dynamic scheduling**: `ctx.run_node(node, node_input=...)` lets any node dynamically invoke another node/agent at runtime and await its output — this is the core mechanism for the "Deep Thinker / Planner" agent.
  - `LlmAgent` with `instruction`, `tools`, `output_schema`, `mode` (chat/task/single_turn); embedded as workflow nodes.
  - `JoinNode` waits for all predecessors (parallel Phase 1 join).
  - Human-in-the-loop via `rerun_on_resume=True`, `ctx.resume_inputs`, `RequestInput`/`request_input` tool.
- **Entry points**: `App(root_agent=...)`, `InMemoryRunner` / `Runner`, `run_async()`.
- **Search**: `google.adk.tools.google_search` (Google Search grounding tool) for Gemini models.
- **Model**: `gemini-2.5-flash` per user preference.
- **Environment**: Python 3.12.7, Anaconda, packages include `google-genai`, `openai`, `Crawl4AI`, `tavily-python`, `pydantic`, `pytest`.

### Scope (per user)
- Workflow scaffolding only (running skeleton with clear TODOs).
- Use `gemini-2.5-flash`.
- Use Grounding with Google Search for research.
- Sample/data ACORD parser stub.

## Steps

- [x] 1. Create `requirements.txt` and `.env.example`
- [x] 2. Create `src/schemas.py` (Pydantic data models)
- [x] 3. Create `src/acord_parser.py` (ACORD parser stub)
- [x] 4. Create `src/case_kb.py` (Case Knowledge Base)
- [x] 5. Create `src/tools/` (company/domain/exploratory research tool stubs)
- [x] 6. Create `src/agents/` (deep_thinker, company_research, domain_research, exploratory, hitl, evidence, formatter)
- [x] 7. Create `src/workflow/research_flow.py` (wire up dynamic graph)
- [x] 8. Create `agent.py` (App assembly)
- [x] 9. Create `run.py` (entry point)
- [x] 10. Create `data/sample_acord.json`
- [x] 11. Create `tests/test_workflow.py`
- [x] 12. Create `README.md` (done)
- [x] 13. Verify imports / run smoke test (3 tests pass; workflow graph validated)
