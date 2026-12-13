

## Meeting 1:

| Deliverable | Where |
| --- | --- |
| Project description | `README.md` → Project Brief |
| Example data | `data/wardrobe.json`, `data/weather_profiles.json` |
| Read-only tools | `src/agent_project/tools.py` (`get_weather_profile`, `search_wardrobe`) |
| Agent loop with stop conditions (12 steps, USD 0.10) | `src/agent_project/agent.py`, run with `uv run outfit-planner` |
| Successful run | `evidence/trace-success.jsonl` |
| Unsuccessful run (step limit) | `evidence/trace-step-limit.jsonl` |
| Provider, tokens, cost, and latency in traces | Every `model_response` event in the traces above |
| Mock tests | `tests/test_agent.py`, `tests/test_setup.py` |

## Meeting 2: Tools, function calling, and MCP

| Deliverable | Where |
| --- | --- |
| Read-only, reversible write, and sensitive tools | `src/agent_project/tools.py` |
| Checks: allowlist, arguments, confirmation | `src/agent_project/policy.py` (`execute_tool`) |
| Local MCP server reusing the same functions | `src/agent_project/mcp_server.py` |
| Run where an observation changes the plan | `evidence/trace-already-exists-new-name.jsonl` |
| Confirmation approved and denied | `evidence/trace-confirmation-approved.jsonl`, `evidence/trace-confirmation-denied.jsonl` |
| Deterministic tests | `tests/test_tools.py`, `tests/test_policy.py`, `tests/test_mcp_server.py` |
| Diagram: model requests vs application controls | `evidence/tool-control-diagram.png` |

## Meeting 3: State, memory, RAG, and execution graphs

| Deliverable | Where |
| --- | --- |
| Documents (46 Wikipedia articles + 5 guides) | `data/docs/`, sources in `data/DOCS_SOURCES.md` |
| Reproducible index (FastEmbed) | `src/agent_project/retrieval.py`, `data/index/` |
| LangGraph state graph | `src/agent_project/qa_graph.py`, `evidence/state-graph.png`, `evidence/state-graph.mmd` |
| Citation check in code | `verify_citations` in `src/agent_project/qa_graph.py` |
| Cited answer / abstention / clarification | `evidence/eval-traces/q01.jsonl`, `u01.jsonl`, `a01.jsonl` |
| First retrieval insufficient, then a second search | `evidence/eval-traces/q11.jsonl` |
| Evaluation set (47 questions, 7 unanswerable) | `data/eval/questions.json`, run with `uv run outfit-eval` |
| Retrieval and answer quality, reported separately | `evidence/eval-report.md`, `evidence/eval-report-5docs.md`|
| Failure analysis | `evidence/eval-failure-analysis.md` |
| Tests | `tests/test_retrieval.py`, `tests/test_qa_graph.py` |

## Meeting 4: Vision, planning, safety, and evaluation

| Deliverable | Where |
| --- | --- |
| Multimodal path and typed planning | `src/agent_project/vision_agent.py` (`run_visual_agent`, `PlannedAction`) |
| Safe executor and sandbox | `SafeExecutor` in `src/agent_project/vision_agent.py`; wardrobe checks in `src/agent_project/shopping.py` |
| Interactive run | `uv run outfit-vision --image data/images/products/p27846.jpg "I'm in a shop. Should I buy this?"` |
| Architecture diagram  | `evidence/vision-architecture.png` |
| Fixed cases | `data/eval/vision_cases.json`; photos in `data/images/products/`; labels in `data/eval/product_photos.json` |
| Results | `evidence/vision-eval/`; earlier run of the same photos in `evidence/vision-eval-products/` |
| Report: effectiveness, safety, time, usage, cost, release recommendation | `evidence/vision-report.md` |
| Regression tests for each control | `tests/test_vision_agent.py` |

## Meeting 5:

| Deliverable | Where |
| --- | --- |
| Final report (2 pages) | `evidence/final-report.md` |
| Trust-boundary diagrams: what the model may propose vs what the application checks and executes | `evidence/tool-control-diagram.png` (tools and MCP), `evidence/vision-architecture.png` (shop-or-skip agent) |
| Setup and tests | `uv sync --locked`, `cp .env.example .env` (add the OpenRouter key), `uv run pytest` (mock client, no key needed) |
| Run: outfit planner | `uv run outfit-planner` |
| Run: MCP server | `uv run outfit-planner-mcp` |
| Run: questions from documents | `uv run outfit-ask "Can I wear my suede Chelsea boots in the rain?"` |
| Run: should I buy this? | `uv run outfit-vision --image data/images/products/p27846.jpg "I'm in a shop. Should I buy this?"` |
| Rebuild the document index | `uv run outfit-index` |
| Evaluation: retrieval and answers (47 questions) | `uv run outfit-eval`, results in `evidence/eval-report.md` |
| Evaluation: visual agent (80 cases, 3 runs each) | `uv run outfit-vision-eval`, results in `evidence/vision-eval/` and `evidence/vision-report.md` |
| Fixed cases | `data/eval/questions.json`, `data/eval/vision_cases.json` |
| Data sources | `data/DOCS_SOURCES.md` (documents), `data/images/products/SOURCES.md` (photos) |
