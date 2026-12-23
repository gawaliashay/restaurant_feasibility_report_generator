# Restaurant Feasibility Report Generator

A founder putting money into a site needs a **local** answer: this cuisine, this neighbourhood, this budget — not a national “F&B is growing” essay.

This project writes one **report** (Markdown and JSON) for that decision: demand, competitors, access, who lives nearby, licenses, risks, and a **GO / CONDITIONAL GO / NO GO** with next steps.

---

## The real problem

Opening a restaurant is a capital decision made **before** the first cover. The expensive mistakes are usually not recipes. They are:

- Choosing a **format the neighbourhood will not support** (wrong prices, wrong hours, wrong cuisine for who actually lives and works there).
- Underestimating **who already owns the street** — nearby kitchens, prices, and whether they are established enough to matter.
- Signing a lease on a **site customers cannot reach easily** (access, landmarks, traffic) and discovering **licenses and operating rules** only after rent starts.
- Paying for a consultant deck that takes weeks, or asking a chatbot that has **no local business listings, no Trends data, and no FSSAI / Shops Act text**.

City blogs and “food industry TAM” slides do not tell an owner whether **this** corner can carry **this** concept. What they need is a **report they can read and act on**.

---

## The solution

The output is a **single feasibility report** (`reports/report_*.md`), not a chat window.

You set concept, neighbourhood, city, and investment. The document answers, in order:

1. Is there demand for this format here, and is interest stable?
2. Who competes nearby, at what prices and ratings?
3. Is the locality workable as a site (reach, anchors, friction)?
4. Who lives and works nearby, and what does that imply for menu and hours?
5. What must the owner obtain and obey (licenses, hours, penalties)?
6. What can go wrong, with evidence?
7. Positioning, first actions, and a **GO / CONDITIONAL GO / NO GO**.

**What real data the owner gets, and why it helps**


| In the report   | Real data                                                    | Why it helps the owner                                                    |
| --------------- | ------------------------------------------------------------ | ------------------------------------------------------------------------- |
| Market          | Search + Google Trends for this cuisine / this city          | See if interest is real and steady, not a national “F&B is growing” claim |
| Competitors     | Google Local: nearby restaurants with type, rating, review count, price, services | See who already owns the street before you copy a menu or a ticket        |
| Location        | Google Local (colleges, malls, companies nearby) + web search: access, traffic | Check whether customers can actually reach the site                       |
| Demographics    | Local population and spend signals from web sources          | Match hours and menu to who lives and works nearby                        |
| Compliance      | Official FSSAI / shops text from the RAG store               | Know licenses, hours, and penalties before rent starts                    |
| Risk + strategy | Built from the sections above                                | Plain list of what can fail, then GO / CONDITIONAL GO / NO GO             |


Change concept or location and run again. Same report shape — for example a Baner momo report and a Kothrud Italian report — without rewriting the product.

How the graphs, tools, and RAG are wired: **[ARCHITECTURE.md](ARCHITECTURE.md)**.

---

## How it is built

Evidence first, then writing, then a document. RAG is **one tool** (compliance retrieve), not the whole product.

**1. Research (no chat LLM).** Five sections in parallel: market, competitive, location, demographics, compliance. Tools and queries live in `configs.yaml`. Tavily, Google Local, Google Trends, and RAG return raw results, then `EvidenceItem` records (source, title, content, Google Local type/rating/reviews/price/services), deduped, interleaved so every search keeps a share, and capped. Google Trends values are labelled `search interest N/100` so the LLM does not read them as counts.

**2. Report (chat LLM per section).** A LangGraph DAG writes Markdown from Insights only. Market through compliance can run together. **Risk** waits on those drafts. **Strategy** waits on risk. Risk and strategy do not re-query tools.

**3. Compile (no LLM).** Stack successful sections in YAML order, executive summary from first paragraphs, conclusion from the strategy verdict and first actions. Export: `reports/report_*.md` and `.json`.

```
Concept + location + investment
              │
              ▼
     Research graph          parallel · tools only · no chat LLM
     Tavily · Google Local · Trends · RAG
              │
              ▼
     Report graph            LLM per section · DAG
     evidence sections → risk → strategy
              │
              ▼
     Compiler                no LLM · Markdown + JSON
```


| Stage    | Chat LLM                           | Responsibility                                         |
| -------- | ---------------------------------- | ------------------------------------------------------ |
| Research | No                                 | Fan-out per YAML section; validate and cap evidence    |
| Report   | Yes (default OpenAI `gpt-4o-mini`) | One prompt per section; risk/strategy use other drafts |
| Compile  | No                                 | Headings, executive summary, GO/NO GO + next steps     |


LangGraph state is a `TypedDict` with reducers so parallel nodes merge. Pydantic (`EvidenceItem`, `ResearchSectionResult`, `ReportSectionResult`) validates payloads at node boundaries.

YAML **names** tools; `src/tools/registry.py` **maps** names to functions (one file per tool in `src/tools/`). Adding a source is a tool file, a config line and a registry entry, not a graph rewrite.

---

## What the report includes

Configured under `report.sections` in `src/configuration/configs.yaml`.


| Section                   | Question it answers                                   | Evidence              |
| ------------------------- | ----------------------------------------------------- | --------------------- |
| Market analysis           | Is there demand for this format?                      | Trends + web search   |
| Competitive analysis      | Who operates nearby, and at what price?               | Google Local + web search |
| Location analysis         | Is the locality workable as a site?                   | Google Local + web search |
| Customer demographics     | Who lives here?                                       | Web search            |
| Compliance                | What must the owner obtain and obey?                  | RAG corpus            |
| Risk assessment           | What can go wrong, with evidence?                     | The five drafts above |
| Strategic recommendations | Positioning, action plan, GO / CONDITIONAL GO / NO GO | Drafts including risk |


The competitor table is **built in code** (`competitor_table.py`) from Google Local data, not written by the LLM: places with **20 or more** reviews and a listing with type, rating, reviews and a price, most reviewed first, up to 10. Services are shown as "not listed" when Google leaves them blank, as it often does for street-food stalls. Each name links to the place's Google Maps page. Code also states the price range above the table and groups places into Budget / Mid / Premium below it; the prompt tells the LLM to copy those groups, not redo them. Under the table, code lists the review Google quotes for a place when it gives one (quoted text only, never Google's own summary line). The LLM writes only the commentary around it and does not receive the raw place data. Citations are inline (`*Sources: …`*). Prompts instruct the model to stay on Insights (no invented market sizes or placeholder `N/A` cells).

---

## Tools


| Name            | Provider                 | Role                                          |
| --------------- | ------------------------ | --------------------------------------------- |
| `tavily_search` | Tavily                   | Market, location, and demographic web results |
| `google_local`  | SerpAPI                  | Nearby places, each with a Google Maps link   |
| `google_trends` | SerpAPI                  | Search interest summary per term (India)      |
| `rag`           | Qdrant retrieve          | Licenses, hours, penalties                    |

SerpAPI calls are retried once on a timeout or dropped connection; other errors fail straight away. Each tool call is traced in LangSmith (when enabled), so per-tool speed and failures are visible there.

A section with no evidence (for example, every search failed) is marked failed and left out of the report. The LLM is never asked to write it from general knowledge.

Compliance ingest (`python -m src.rag.run_ingestion_pipeline`) loads `rag_sources`: local PDFs, websites, and PDFs fetched by URL. At runtime the RAG tool **retrieves** only (`top_k`, score threshold). Execution path: [ARCHITECTURE.md](ARCHITECTURE.md#tool-pipeline) and [RAG pipeline](ARCHITECTURE.md#rag-pipeline).

---

## Quick start

Python **3.13+**. Install [uv](https://docs.astral.sh/uv/) first. API keys: OpenAI (or switch `defaults.analysis_llm`), Tavily, SerpAPI, Qdrant. LangSmith is optional (tracing, including per-tool timing).

```bash
uv sync                    # creates .venv; installs the exact versions in uv.lock (incl. pytest, deepeval)
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
cp .env.example .env
```

Set in `.env`: `OPENAI_API_KEY`, `TAVILY_API_KEY`, `SERPAPI_API_KEY`, `SERPAPI_ENDPOINT`, `SERPAPI_TIMEOUT`, `QDRANT_URL`, `QDRANT_API_KEY`. Do not commit `.env`.

```bash
python -m src.rag.run_ingestion_pipeline
python -m src.pipeline_runners.pipeline
pytest tests/ -q
python -m evals.eval_tools
python -m evals.eval_retrieval      # paid: OpenAI judge
python -m evals.eval_generation     # paid: OpenAI judge
```

No CLI flags on the product run. `pipeline` is research → report → compile → save.
The research JSON saves the run's inputs (concept, location, …). The report JSON saves each section's text, the exact prompt sent to the LLM, and which research file it came from, so any report can be re-checked later.


| Command                                                   | What it does                                                                                          |
| --------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| `python -m src.pipeline_runners.pipeline`                 | Full run. Writes `reports/report_*.md` and `.json`, plus `processed_evidence/research_results_*.json` |
| `python -m src.pipeline_runners.research_pipeline_runner` | Research graph only. Writes `processed_evidence/research_results_*.json`                              |
| `python -m src.pipeline_runners.report_pipeline_runner [research_file]` | Report + compile from the given research JSON (default: newest), using that run's saved inputs. Writes `reports/report_*.md` and `.json` |
| `python -m evals.eval_tools`                              | For each configured search in the newest research JSON: evidence kept, failed (with error), or empty. No API calls |
| `python -m evals.eval_retrieval`                                | DeepEval on the 27 golden compliance questions: Contextual Precision (ranking), Contextual Recall (coverage) and Contextual Relevancy (noise; a score, not pass/fail) of the chunks the app's Retriever returns. Uses OpenAI `gpt-4o` (paid). Dev dependency: `uv sync --group dev` |
| `python -m evals.eval_generation`                           | DeepEval on the newest report: Faithfulness, Groundedness (G-Eval) and Answer Relevancy for all 7 sections, judged against the saved prompt. Uses OpenAI `gpt-4o` (paid). Dev dependency: `uv sync --group dev` |


RAG ingest is not a pipeline stage: `python -m src.rag.run_ingestion_pipeline` fills Qdrant. Retrieve runs inside research (compliance).

HTTP API and demo page (same pipeline): `uv run uvicorn app.main:app --reload` (development; in production drop `--reload` and run one worker).
Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/) for a form that starts a report, checks its status every 5 seconds and shows the finished report with download links. API docs: [/docs](http://127.0.0.1:8000/docs).
Routes: `POST /reports` (202; 409 while a run is going), `GET /reports/{id}` (status), `GET /reports/{id}/download?file_format=md|json`, `GET /health`. Jobs are kept in memory, so a restart forgets them; report files stay on disk.

---

## Layout

```
.
├── README.md                          # what this project is and how to run it
├── ARCHITECTURE.md                    # graphs, tool pipeline, RAG wiring
├── pyproject.toml                     # the package list, and pytest settings
├── uv.lock                            # exact versions of every package (made by uv)
├── .env.example                       # copy to .env and fill API keys
├── app/                               # HTTP API and demo page (same pipeline as CLI)
│   ├── main.py                        # FastAPI routes; serves the page at /
│   └── static/
│       └── index.html                 # demo page: form, status checks, report view
├── src/                               # pipeline code
│   ├── configuration/                 # YAML the operator edits
│   │   ├── configs.yaml               # concept, location, tools, models, limits
│   │   ├── prompts.yaml               # how each report section is written
│   │   ├── config_loader.py           # loads configs.yaml
│   │   └── prompts_loader.py          # loads prompts.yaml
│   ├── graph_states/                  # TypedDict shared across graphs
│   │   └── workflow_states.py         # shared LangGraph state
│   ├── pipeline_runners/              # how you start a run
│   │   ├── pipeline.py                 # full run: research → report → compile → save report files
│   │   ├── research_pipeline_runner.py # research only; save evidence JSON
│   │   └── report_pipeline_runner.py   # report + compile from saved research JSON
│   ├── workflow/
│   │   ├── research/                  # tools only; no chat LLM
│   │   │   ├── research_workflow.py   # parallel graph, one node per section
│   │   │   ├── research_section_runner.py  # run tools → evidence
│   │   │   └── evidence_processor.py  # raw tool output → EvidenceItem; dedupe, interleave, cap
│   │   └── report/                    # chat LLM, then assemble
│   │       ├── report_workflow.py     # DAG: sections → risk → strategy
│   │       ├── report_section_runner.py  # prompt + LLM → Markdown
│   │       ├── competitor_table.py    # competitor table built in code (no LLM)
│   │       ├── report_compiler.py     # stack sections (no LLM)
│   │       └── report_exporter.py     # write reports/*.md and *.json
│   ├── common/                        # shared types and LLM
│   │   ├── schemas.py                 # Pydantic evidence and section types
│   │   └── model_loader.py            # chat LLM for the report stage
│   ├── tools/                         # one file per research tool (fetch raw data only)
│   │   ├── registry.py                # YAML tool name → function
│   │   ├── executor.py                # run_tool: validate, call, return
│   │   ├── tavily_search.py           # web search
│   │   ├── google_local.py            # nearby places via SerpAPI
│   │   ├── google_trends.py           # search interest via SerpAPI
│   │   ├── serpapi.py                 # shared SerpAPI request (key hidden in errors)
│   │   └── rag_search.py              # RAG retrieve
│   ├── rag/                           # compliance corpus in Qdrant
│   │   ├── run_ingestion_pipeline.py  # load local/remote PDFs and websites
│   │   ├── ingestion_pipeline.py      # parse → split → embed → store
│   │   ├── parser.py                  # read PDFs and web pages
│   │   ├── vector_store.py            # Qdrant write and search
│   │   ├── retriever.py               # find the most similar chunks (retrieve-only)
│   │   └── model_schema.py            # chunk and retrieve types
│   └── logging_exception/
│       ├── logger.py                  # structured logging (run ID, secrets masked)
│       └── custom_exception.py        # app exceptions
├── tests/                             # unit tests (fake data, no API calls)
├── evals/
│   ├── eval_tools.py                  # per-search result: kept / failed / empty (no API calls)
│   ├── eval_retrieval.py              # DeepEval retrieval scores on the golden set (paid)
│   ├── retrieval_golden_set.yaml      # 27 compliance questions with the chunks that answer them
│   ├── eval_generation.py             # DeepEval LLM-judge scores per report section (paid)
│   └── common.py                      # finds the newest saved report or research file
├── processed_evidence/                # research_results_*.json (evidence packet)
└── reports/                           # report_*.md and report_*.json
```

---

Third-party APIs and source documents remain subject to their own terms.