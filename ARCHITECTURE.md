# Architecture

Internal wiring: LangGraph graphs, `run_tool`, and RAG ingest/retrieve.

Product context, setup, and how to run: **[README.md](README.md)**.

---

## Pipeline

**Product entry:** `python -m src.pipeline_runners.pipeline`  
(`src/pipeline_runners/pipeline.py`)

Loads `business_case.default` into `WorkflowState`, then:

1. `ResearchWorkflow.run(state)` — `StateGraph` fan-out
2. Save evidence → `processed_evidence/research_results_*.json`
3. `ReportWorkflow.run(state)` — `StateGraph` DAG
4. `ReportCompiler.compile(state)` — Python, not a graph
5. `export_report(...)` → `reports/report_*.md` and `.json`

Stage checkers (same graphs, stop after one stage):


| Module                        | Role                                                                                                  |
| ----------------------------- | ----------------------------------------------------------------------------------------------------- |
| `research_pipeline_runner.py` | Research only; save evidence JSON (`processed_evidence/research_results_*.json`)                      |
| `report_pipeline_runner.py`   | Report + compile from a saved research JSON (argument, or newest under `processed_evidence/`). Restores that run's saved `inputs`. No tool calls |


Tools are not a separate runner. Research nodes call `run_tool` (tool pipeline below). RAG ingest: `python -m src.rag.run_ingestion_pipeline` (offline). Retrieve is the `rag` tool inside research, not a separate graph.

Shared state: `src/graph_states/workflow_states.py`.  
Research merges `research_results` with `operator.or_`.  
Report merges `section_reports` with `operator.or_`.

---



## Research graph (fan-out)

**Graph:** `src/workflow/research/research_workflow.py`  
**Node:** `src/workflow/research/research_section_runner.py`

`START` → every enabled `research.sections` node → `END`. No edges between sections. No chat LLM. If no section is enabled, research is skipped and the state is returned unchanged.

```mermaid
flowchart LR
    S([START]) --> MA[market_analysis]
    S --> CA[competitive_analysis]
    S --> LA[location_analysis]
    S --> CD[customer_demographics]
    S --> CR[compliance_requirements]
    MA --> E([END])
    CA --> E
    LA --> E
    CD --> E
    CR --> E
```



Each node:

1. Formats YAML query templates from state.
2. Calls `run_tool` (tool pipeline below).
3. Normalizes with `EvidenceProcessor` into `EvidenceItem` dicts.
4. Dedupes, then interleaves by search query (searches take turns, best score first) so the `limits` character cap cannot drop a whole search.
5. Returns `{ research_results: { section_name: result } }`. Failed searches are in the result's `errors`.

---



## Report graph (DAG)

**Graph:** `src/workflow/report/report_workflow.py`  
**Node:** `src/workflow/report/report_section_runner.py`

Edges from `report.sections.*.dependencies`. A section waits for all of its enabled dependencies; disabled ones are ignored. Strategy also lists the five evidence sections, because it reads them (the diagram shows only the direct path through risk).

```mermaid
flowchart TB
    S([START]) --> MR[market_report]
    S --> CPR[competitive_report]
    S --> LR[location_report]
    S --> DR[demographics_report]
    S --> COR[compliance_report]
    MR --> RA[risk_assessment]
    CPR --> RA
    LR --> RA
    DR --> RA
    COR --> RA
    RA --> SR[strategic_recommendations]
    SR --> E([END])
```



`_build_prompt`: `research_section` set → Insights = the first `limits.max_tool_results_per_section` items (20) of that section's `research_results` (research already took turns between searches, so every search is represented). `research_section: null` → Insights = the full reports of the sections in `dependencies`: risk reads the five evidence sections, strategy reads those plus risk.

`competitor_table: true` (competitive section): `competitor_table.py` builds the table in code from Google Local evidence (20+ reviews, complete listings, max 10). The LLM receives the table but not the raw Google Local items, and the table is placed above its text. Code also writes the price range (caption) and Budget / Mid / Premium price groups (by the top of each price range: up to ₹600, up to ₹1,200, above).

The owner's target customers go only into the strategy prompt, not the evidence sections, so the evidence sections describe the data rather than the owner's plan.

Chat LLM via `model_loader` (`defaults.analysis_llm`). Output: `ReportSectionResult`. Retry: `reporting.retry`.

---



## Compiler

`src/workflow/report/report_compiler.py` and `report_exporter.py`. No LLM. Successful sections only. `##` section titles; LLM headings become `###`. Executive summary from first paragraphs. Conclusion from strategy GO / CONDITIONAL GO / NO GO and numbered actions.

---



## Tool pipeline

**Files:** `src/tools/executor.py`, `src/tools/registry.py`

Every research node calls `run_tool(name, params)`. YAML may only name keys in `TOOLS`. A tool returns its results or raises an error; only `run_tool` builds the standard answer.

```mermaid
flowchart TD
    A[YAML tool name + params] --> B{Name in TOOLS?}
    B -->|no| F[status failed · empty data]
    B -->|yes| C{query non-empty?}
    C -->|no| F
    C -->|yes| D{google_local?}
    D -->|yes, no location| F
    D -->|no, or location set| E[call tool function]
    E --> G{raised an error?}
    G -->|yes| F
    G -->|no| H["{ tool, status, data, error }"]
```




| YAML name       | Function                                            |
| --------------- | --------------------------------------------------- |
| `tavily_search` | `tavily_search.tavily_search`                       |
| `google_local`  | `google_local.google_local` (`query` + `location`)  |
| `google_trends` | `google_trends.google_trends`                       |
| `rag`           | `rag_search.rag_search` → RAG retrieve below        |

Both SerpAPI tools use `serpapi.serpapi_request` (settings, request, errors; the API key is hidden in error messages).
It retries once on `Timeout` / `ConnectionError` only; HTTP and other errors fail immediately.
For Tavily, an error is `failed`; a search that finds nothing is `success` with no data.
Each `TOOLS` entry is wrapped with LangSmith `traceable(run_type="tool")`.


Failed calls go on section `errors`. Remaining successes still pass through `EvidenceProcessor`.
If a section ends with **no evidence** (for example, every tool failed), its status is `failed` ("No evidence collected").
The report step then skips that section without calling the LLM ("No research evidence"); risk and strategy are skipped
the same way if no evidence section succeeded ("No section reports"). No evidence, no generated text.

---



## RAG pipeline

**Ingest** (offline) and **retrieve** (the `rag` tool). No chat LLM in either.

### Ingest

**Files:** `src/rag/run_ingestion_pipeline.py`, `src/rag/ingestion_pipeline.py`  
**Sources:** `rag_sources` in `configs.yaml` (`local_pdfs`, `websites`, `online_pdfs`).

```mermaid
flowchart LR
    SRC[rag_sources] --> P[Parser]
    P --> C[RecursiveCharacterTextSplitter]
    C --> E[Embeddings]
    E --> Q[(Qdrant collection)]
```



Collection: `rag_vectorstores.qdrant.collection_name`.

### Retrieve

**Files:** `src/tools/rag_search.py` → `src/rag/retriever.py` → `vector_store`

```mermaid
flowchart TD
    Q[query] --> C[rag_search]
    C --> R[Retriever.retrieve]
    R --> V["vector_store.search(top_k, score_threshold)"]
    V --> OUT[RetrievedChunk list]
```

Limits: `rag_retrieval` in `configs.yaml` (`top_k`, `score_threshold`). Text length is cut once, later, by the evidence processor (`limits.max_text_per_result`). No chat LLM.

Compliance sends 10 fixed searches (`research.sections.compliance_requirements.queries.rag`), one topic each, worded like the handbook's chapters. Searches that mix two topics match neither well. With the 20-item cap, each search keeps about 2 chunks.

---

## Evals

`python -m evals.eval_tools [research_file]`: lists each configured search as OK (items kept), FAILED (error) or EMPTY. No API calls.

`python -m evals.eval_retrieval`: DeepEval. Each golden question with an answer in `evals/retrieval_golden_set.yaml` becomes an `LLMTestCase`: the question is the input, its proof phrases are the expected output, and the chunks the app's `Retriever` returns are the retrieval context. Metrics: Contextual Precision (are the answer chunks ranked first?), Contextual Recall (do the chunks hold every expected fact?) and Contextual Relevancy (how much of the retrieved text is on topic?). Relevancy is low by design (four large chunks for a one-fact question), so read it as a score, not pass/fail. Judge `gpt-4o` (paid).

`python -m evals.eval_generation [report_file]`: DeepEval. For each of the 7 report sections, the saved `prompt` is the retrieval context and the section text is the output. For risk and strategy, that prompt holds the section reports they were written from. Metrics: Faithfulness, Groundedness (G-Eval) and Answer Relevancy. Judge `gpt-4o` (paid).

Both run through `deepeval.evaluate()` with `ignore_errors`, so a judge error (such as an answer cut off at `max_tokens`) marks one metric and the run continues. Results are saved in `.deepeval/` (git-ignored). Number grounding is part of Groundedness. The competitor table is built in code and covered by `tests/test_competitor_table.py`.

---

## Output paths

| Layer | What | Example |
| ----- | ---- | ------- |
| `.env` | Directory names | `REPORTS_DIRECTORY`, `PROCESSED_EVIDENCE_DIRECTORY` |
| `configs.yaml` → `paths` | Resolved at load via `${ENV_VAR}` | `paths.reports`, `paths.processed_evidence` |
| Runners / `export_report` | Read `paths.*`; write files | Evidence JSON (with `inputs`) + `report_*.md` / `.json` (with `research_file`, `sections` incl. prompts) |
| `WorkflowState.export_paths` | Runtime output (not YAML) | `{"md": "...", "json": "..."}` after export; API download uses this |

Defaults match repo layout: `processed_evidence/`, `reports/`. Change `.env` only — no code edits needed.

---



## State contracts


| Field                 | Reducer        | Role                                      |
| --------------------- | -------------- | ----------------------------------------- |
| Business and location | —              | Input                                     |
| `research_results`    | `operator.or_` | Evidence per research section             |
| `section_reports`     | `operator.or_` | Markdown per report section (incl. risk/strategy) |
| `export_paths`        | —              | API download paths after export           |


Pydantic: `src/common/schemas.py`. Nodes `model_validate` then `model_dump()` into the TypedDict.