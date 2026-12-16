# TrustDesk repo guide: status, map and every important detail

Status as of **14 Dec 2026**. Read this once top to bottom. Use the other docs for depth:
[WALKTHROUGH.md](WALKTHROUGH.md) (code path line by line), [LEARN_FROM_ZERO.md](LEARN_FROM_ZERO.md)
(concepts), [PHASE4_HANDS_ON.md](PHASE4_HANDS_ON.md) (what to build next, step by step).

---

## 1. What TrustDesk is (in 4 lines)

1. A company receives a **security questionnaire** (Excel, 100+ questions like "Is data encrypted at rest?").
2. TrustDesk **searches the company's security policies** (here: GitLab's public handbook) for evidence.
3. A local LLM **drafts an answer with word-for-word quotes**; a verifier scores it and **abstains**
   ("needs human input") when evidence is weak.
4. A **human approves, edits or rejects**; every decision goes into a **tamper-evident audit log**.

Why it's a good portfolio piece: RAG + agents + evaluation + governance, all measurable, all runnable
on a laptop for free.

---

## 2. Current status

### Done ✅

| Phase | What | Evidence |
|---|---|---|
| 1 | Crawler, heading-aware chunker, embeddings, ChromaDB, cited answers | [reports/phase1.md](../reports/phase1.md): 20/20 valid output, 17/22 citations verified |
| 2 | 100-question golden set, eval harness, Gemini LLM judge, OpenTelemetry tracing | [reports/phase2.md](../reports/phase2.md): **73% correct, 77% faithful** on 50 questions |
| 3 | BM25, hybrid search (RRF), cross-encoder reranker, experiment grid | [reports/phase3.md](../reports/phase3.md): hybrid + rerank fixed 3 of 9 failures |
| 4 (part 1) | LangGraph workflow, verifier, abstain threshold from data, human review, audit log | [ADR 0004](adr/0004-langgraph-verifier-and-human-review.md), `reports/evals/calibration.json` |
| Handover | START_HERE, developer guide, roadmap, review guide, walkthrough, learning kit, demo kit, stubs | `docs/`, `learn/` |

**Tests:** 34 pass, 5 skipped (the 5 skips are your phase 4 tasks). Ruff and mypy clean.

### Not saved to GitHub ⚠️

| Item | State |
|---|---|
| Commits `38433fe` (handover) and `0410bb4` (VS Code + demo) | committed locally, **not pushed** (`main` is ahead of origin by 2) |
| `docs/LEARN_FROM_ZERO.md`, `docs/WALKTHROUGH.md`, `docs/PHASE4_HANDS_ON.md`, `docs/REPO_GUIDE.md`, `learn/`, `START_HERE.md` edit | **not committed** |

### Pending: your work

| Kind | Task | Size |
|---|---|---|
| Labelling | Gold pages `evals/gold_pages/label-gold-pages.csv` | 0 / 225 rows (promised on LinkedIn) |
| Labelling | Judge sheet `evals/judge_validation/label-me-50.csv` | 0 / 50 |
| Labelling | Verify references `evals/golden/references.yaml` (`verified: true`) | 0 / 97 |
| Code | Phase 4: 4A import, 4B fan-out, 4C export, 4D API, 4E review UI, 4F verifier eval, 4G NLI | see [ROADMAP.md](ROADMAP.md) |
| Code | Phase 5 (guardrails, red team, roles, CI eval gate) and phase 6 (answer memory, MCP, showcase) | later |
| Other | LinkedIn post 3, Mercor demo rehearsal (`docs/demo/`) | |

---

## 3. The big picture

### Offline (run once): build the knowledge base

```
trustdesk fetch   →  data/raw/*.md        150 handbook pages as Markdown
trustdesk index   →  data/chroma/         1,674 chunks + 384-dim vectors (ChromaDB)
                  →  data/bm25.pkl        keyword index over the same chunks
```

### Online (per question): the LangGraph workflow (`trustdesk run "question"`)

```
 START
   │
 guard ──────── flags prompt-injection / off-topic text (doesn't block yet)
   │
 retrieve ───── hybrid search: dense top-20 + BM25 top-20 → RRF → rerank → top 3
   │
 draft ──────── Qwen3 4B (Ollama) → JSON DraftAnswer {answer_choice, answer_text, citations[]}
   │
 verify ─────── evidence (reranker), citation ratio (quotes found verbatim), support
   │            confidence = 0.4·evidence + 0.3·ratio + 0.3·support
   ├── review ──────────────┐
   ├── retry (+2 chunks) ───┘→ back to retrieve (max 1 retry)
   └── abstain ─────────────┐ evidence < 0.3 → "Needs human input"
                            ▼
 human_review ── interrupt(): graph PAUSES, state saved in data/checkpoints.sqlite
   │             human sends Command(resume={"decision": approve|edit|reject, ...})
 save ────────── audit row (SHA-256) in data/trustdesk.sqlite
   │
  END
```

There is also the older **single-chain** path `trustdesk ask "question"` (phase 1:
retrieve → draft → check citations, no graph, no review). Evals use it.

---

## 4. Folder map

```
trustdesk/
├── START_HERE.md            first doc to open
├── README.md                public face on GitHub (results, how to run)
├── pyproject.toml           packages, ruff/mypy/pytest settings
├── uv.lock                  exact package versions (don't edit by hand)
├── config/
│   ├── settings.yaml        ALL tunable numbers (see §6)
│   └── sources.yaml         what to crawl (GitLab security handbook, deny lists)
├── src/trustdesk/           the code (§5)
├── tests/                   pytest, all offline with fakes (§7)
├── evals/                   evaluation DATA (questions, references, label sheets)
├── reports/                 results of phases + eval runs (committed)
├── data/                    git-ignored: raw pages, Chroma, BM25, SQLite DBs, sample xlsx
├── docs/                    guides, roadmap, ADRs, demo kit, system map
├── learn/                   7 runnable beginner scripts
├── scripts/                 bench_ollama.py, make_sample_questionnaire.py
├── .github/workflows/ci.yml ruff + format + mypy + pytest on every push
├── .vscode/                 launch/debug configs and tasks
└── Dockerfile               container build (not used day to day)
```

---

## 5. Code map: every module in `src/trustdesk/`

Lines are approximate sizes, so you know what's big.

### Entry points

| File | Lines | What it does |
|---|---|---|
| `__main__.py` | 5 | lets you run `python -m trustdesk` |
| `cli.py` | 328 | **all commands** (Typer). Start reading here. List in §8 |
| `_compat.py` | 154 | Windows Smart App Control shims: fakes for blocked compiled modules (chromadb's OTLP exporter, `uuid_utils`, `ormsgpack`). Applied at import. Don't touch unless an import breaks |
| `config.py` | 194 | loads `settings.yaml` into typed Pydantic models (`Settings`, `RetrievalCfg`, `GraphCfg`…); `path()` makes repo-relative paths; `load_env()` reads `.env` keys |

### `ingest/`: build the knowledge base

| File | Lines | What it does |
|---|---|---|
| `fetch.py` | 159 | polite crawler: seeds → follow links under `allow_prefix`, skip `deny_prefixes`, policy pages first, 1 s delay, HTML → Markdown into `data/raw/` |
| `chunk.py` | 139 | `split_sections` (by heading) → `window` (~300 tokens, 50 overlap) → `chunk_page` adds heading path + source URL + chunk id |
| `index.py` | 73 | embeds chunks with bge-small (fastembed), writes Chroma collection `policies` with cosine HNSW, builds BM25 |

### `retrieval/`: find evidence

| File | Lines | What it does |
|---|---|---|
| `dense.py` | 14 | `ChunkHit` type (chunk_id, text, url, title, heading, score) |
| `bm25.py` | 74 | keyword index; tokenizer keeps `aes-256`, `1.2` together; cached in `data/bm25.pkl` |
| `search.py` | 115 | **`search()`** = the pipeline: `dense()`, `keyword()`, `rrf()`, `rerank()`. Mode and rerank come from config |

### `agents/` and `llm.py`: draft the answer

| File | Lines | What it does |
|---|---|---|
| `agents/answer.py` | 139 | `SYSTEM_PROMPT` (rules: only use context, quote word for word, abstain if unsure); `DraftAnswer` Pydantic model; `check_citations` (quote in that chunk after normalising?); `answer()` single-chain path |
| `llm.py` | 189 | one function for every model call: **`structured(model, system, user, Schema)`** → JSON schema output, Pydantic validate, 1 repair retry. `ollama/...` uses the native Ollama client; anything else goes through LiteLLM (Gemini, Claude, OpenAI) |

### `graph/`: the LangGraph workflow

| File | Lines | What it does |
|---|---|---|
| `state.py` | 24 | `QuestionState` TypedDict: question, hits, draft, checks, verification, attempts, status, review, final_answer |
| `build.py` | 181 | **the graph**: `Deps` (retrieve/draft/rerank/save functions passed in, so tests use fakes), the nodes, the edges. `build_graph(deps, checkpointer)` |
| `verify.py` | 90 | **`decide()`**: pure function, scores → route (review / retry / abstain). Easiest file to unit-test |
| `runtime.py` | 60 | `real_deps(cfg)` wires real search, Ollama, reranker, audit; `open_graph(cfg)` adds SqliteSaver |
| `calibrate.py` | 85 | runs the verifier on golden questions to choose `abstain_threshold` (→ 0.3) |
| `questionnaire.py` | 45 | **STUB, task 4B**: `start()`, `resume()` |

### `questionnaire/` and `api/`: your next code

| File | What it does |
|---|---|
| `questionnaire/xlsx.py` | **STUB, tasks 4A/4C**: `detect_columns`, `load_questions`, `write_answers` |
| `api/app.py` | **STUB, task 4D**: `create_app()`, endpoint table in the docstring |

### `store/` and `telemetry.py`: governance and observability

| File | Lines | What it does |
|---|---|---|
| `store/audit.py` | 76 | append-only SQLite table; `record()` stores a SHA-256 of each row's content, `recent()` reads rows. There is no verify command yet: `learn/07_audit_hash.py` shows how the hash detects an edit (a good small task to add) |
| `telemetry.py` | 122 | OpenTelemetry spans (CHAIN → RETRIEVER + LLM), written as JSONL to `reports/traces/`; optional export to Phoenix/Langfuse via `OTEL_EXPORTER_OTLP_ENDPOINT` |

### `evals/`: measure quality

| File | Lines | What it does |
|---|---|---|
| `golden.py` | 148 | load the 100 questions; draft references with an API model (`golden build`) |
| `run.py` | 210 | `trustdesk eval`: run questions, score, write `reports/evals/eval-*.md/.json` |
| `judge.py` | 89 | LLM judge: correctness vs reference (1 / 0.5 / 0) + faithfulness (claims supported) |
| `metrics.py` | 89 | hit@k, MRR, Cohen's kappa |
| `grid.py` | 92 | compare 4 retrieval setups with no LLM calls |
| `gold.py` | 137 | gold-pages labelling sheet: make it, then score retrieval against your labels |

---

## 6. Configuration: `config/settings.yaml`

| Key | Value | Meaning |
|---|---|---|
| `chunking.target_tokens / overlap_tokens / min_tokens` | 300 / 50 / 40 | chunk size, overlap, merge tiny sections |
| `embedding.model` | `BAAI/bge-small-en-v1.5` | 384-dim, ONNX on CPU |
| `retrieval.mode` | `hybrid` | or `dense` |
| `retrieval.rerank` | `true` | cross-encoder on/off |
| `retrieval.candidates` | 20 | pool per retriever before fusion |
| `retrieval.top_k` | 3 | chunks sent to the LLM |
| `retrieval.rrf_k` | 60 | RRF constant |
| `llm.drafter` | `ollama/qwen3:4b` | local model; any LiteLLM name works |
| `llm.temperature / num_ctx / timeout_s` | 0.1 / 8192 / 600 | |
| `eval.judge_model / reference_model` | empty = chosen from `.env` key | Gemini Flash-Lite on free tier |
| `eval.max_output_tokens` | 400 | caps every API reply (token budget) |
| `graph.abstain_threshold` | **0.3** | from `calibrate`: abstains on 68% unanswerable, 7.6% answerable |
| `graph.max_retries / retry_extra_k` | 1 / 2 | one retry with 2 more chunks |
| `graph.checkpoint_db / audit_db` | `data/checkpoints.sqlite` / `data/trustdesk.sqlite` | |

`.env` (git-ignored) holds API keys, e.g. `GEMINI_API_KEY`. **Only evals need it.** The app itself is local.

---

## 7. Tests: `tests/`

All offline: fakes instead of Ollama/Gemini. Run: `python -m uv run python -m pytest -q`
(add `-p no:langsmith_plugin` if langsmith complains).

| File | Covers |
|---|---|
| `test_chunk.py` | heading split, windows, overlap |
| `test_fetch.py` | URL allow/deny rules |
| `test_retrieval.py` | RRF maths, BM25 tokenizer |
| `test_answer.py` | JSON parsing, citation check (made-up quote fails) |
| `test_evals.py` | hit@k, MRR, kappa |
| `test_gold.py` | gold sheet scoring |
| `test_graph.py` | **graph with fake Deps**: review route, abstain route, retry, resume, audit. `make_deps()` and `GOOD` are reused by 4B's test |
| `test_questionnaire.py` | 4 skipped tests = tasks 4A, 4B, 4C |
| `test_api.py` | 1 skipped test = task 4D |
| `conftest.py` | shared setup |

---

## 8. Commands

Prefix every command with `python -m uv run python -m trustdesk` (Smart App Control blocks the
`trustdesk.exe` launcher; see ADR 0002).

| Command | Needs | Does |
|---|---|---|
| `fetch` | internet | crawl → `data/raw/` (already done) |
| `index` | nothing | chunk + embed + BM25 (already done) |
| `search "q" --k 5` | nothing | show retrieved chunks; **free, great for learning** |
| `ask "q"` | Ollama | single-chain answer (~25 s) |
| `run "q"` | Ollama | **full graph** with pause for your decision |
| `audit --limit 10` | nothing | show recent reviewed answers |
| `batch` | Ollama | answer a questions file |
| `golden build / golden stats` | API key | draft references / show counts |
| `eval [--limit N] [--ids ...] [--no-judge]` | Ollama (+ API for judge) | run an eval ⚠ costs Gemini tokens unless `--no-judge` |
| `report run1.json run2.json` | nothing | compare runs |
| `grid` | nothing | compare retrieval setups (no LLM) |
| `calibrate` | nothing (no LLM) | choose abstain threshold from reranker evidence scores |
| `gold sheet` / `gold score` | nothing | make / score gold-page labels |
| `agreement sheet.csv` | nothing | judge vs human kappa |
| `models` | API key | list models your key can use |

**Free and safe to play with right now:** `search`, `audit`, `grid`, `calibrate`, `gold score`, all of `learn/`.

---

## 9. Data and results files

| Path | Committed? | What |
|---|---|---|
| `data/raw/` (150 .md, 1.9 MB) | no | crawled pages, rebuild with `fetch` |
| `data/chroma/` (18 MB) | no | vector DB, rebuild with `index` |
| `data/bm25.pkl` (3.5 MB) | no | keyword index |
| `data/checkpoints.sqlite` | no | paused graph threads |
| `data/trustdesk.sqlite` | no | audit log |
| `data/samples/sample-questionnaire.xlsx` | no | test file for 4A, rebuild with `scripts/make_sample_questionnaire.py` |
| `evals/golden/questions.yaml` | yes | 100 questions, 17 domains, each with `expect: answerable / partial / unanswerable` |
| `evals/golden/references.yaml` | yes | 97 Gemini-drafted reference answers (**none verified**) |
| `evals/gold_pages/` | yes | your gold-page labelling sheet + rankings |
| `evals/judge_validation/label-me-50.csv` | yes | your judge-agreement sheet |
| `reports/phase1-3.md`, `reports/evals/*` | yes | results; `reports/runs/` and `reports/traces/` are git-ignored |

---

## 10. Key numbers to remember (interview)

| Number | Value |
|---|---|
| Corpus | 150 pages → 1,674 chunks |
| Baseline (50 questions, dense) | 73% correct, 77% faithful, 70% citation accuracy, 100% valid JSON |
| Abstention | 65% correct abstention, 3% false abstention |
| Grid (66 q, no LLM) | dense hit@3 98%, dense+rerank 100%; ~29 ms vs ~1.8 s per query |
| Phase 3 fix | hybrid + rerank fixed 3 of 9 baseline failures (39% vs 0% on those 9) |
| Verifier threshold | 0.3, abstains on 68% unanswerable / 7.6% answerable |
| Speed | ~24 s per answer on CPU (Qwen3 4B, ~5 tok/s generation) |

**Honest caveats** (say them before an interviewer does):
- References are Gemini drafts, not human-verified → that's your labelling task.
- The grid favours dense, because references were drafted from dense results.
- `support` uses a relevance model, not true entailment (task 4G).
- Approving an abstained answer stores status "approved" with "Needs human input" text. A
  separate status would be cleaner (a small fix you can do).

---

## 11. Design decisions (ADRs in `docs/adr/`)

| ADR | Decision | Why |
|---|---|---|
| 0001 | Qwen3 4B on Ollama, native client | free, private, runs on laptop iGPU |
| 0002 | Windows Smart App Control workarounds | it blocks venv launchers, grpc, compiled mypy, pandas → `python -m`, `_compat.py` shims, pure-Python mypy |
| 0003 | No Phoenix/RAGAS/DeepEval; own metrics + OpenTelemetry | they all need pandas (blocked) |
| 0004 | LangGraph + verifier + human review | loops, pause/resume, checkpointing; LangChain not used |

**Your next ADR:** 4E's UI choice (static HTML vs Streamlit), because Streamlit needs pandas.

---

## 12. Windows gotchas (read before you get stuck)

- **Always** `python -m uv run python -m <tool>`, never `trustdesk`, `pytest` or `uv` alone.
- "An Application Control policy has blocked this file" on first import → just **run it again**;
  if it keeps failing, that package is blocked: find a pure-Python alternative and write an ADR.
- New package? `python -m uv add <pkg>` then test the import **before** writing code.
- Ollama must be running for `ask`, `run`, `batch`, `eval` (`ollama serve`, model `qwen3:4b`).
- Token budget: Gemini free tier. Use `--limit`, `--ids`, `--no-judge`; never run a full eval casually.

---

## 13. How to work from here

1. **Save:** commit the guides, push the 2 old commits (see START_HERE).
2. **Learn (days 1–3):** `learn/01` → `07`, then [WALKTHROUGH.md](WALKTHROUGH.md) with the code open.
3. **Play (free):** `search "Is MFA required?"`, `audit`, `grid`, change `top_k` / `mode` and search again.
4. **Build:** follow [PHASE4_HANDS_ON.md](PHASE4_HANDS_ON.md): 4A → 4C → 4B → 4D.
5. **Label** a little every day: 20 gold-page rows a day = done in ~2 weeks.
6. **Log** each work day in `docs/BUILD_LOG.md`, tick boxes in `docs/ROADMAP.md`.
