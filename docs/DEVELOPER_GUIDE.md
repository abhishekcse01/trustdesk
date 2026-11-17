# Developer guide

Everything you need to keep building TrustDesk yourself: setup, how the code is organised, how a
request flows through it, and the conventions to follow. Diagrams use Mermaid, which GitHub and
most editors render.

Companion docs:
- [ROADMAP.md](ROADMAP.md) — remaining tasks, step by step, mapped to the requirements plan
- [REVIEW_GUIDE.md](REVIEW_GUIDE.md) — how to do the labelling tasks and read the code
- [BUILD_LOG.md](BUILD_LOG.md) — what was built and decided, day by day
- [adr/](adr/) — why key decisions were made
- Requirements plan: https://claude.ai/artifact/EHk26QLd69ek2ciwzUrN5M

---

## 1. Set up (Windows laptop)

```bash
cd C:\Users\abhis\Downloads\jobagent\trustdesk
python -m pip install uv          # once
python -m uv sync --extra api     # .venv with all dependencies
```

Local model: Ollama must be running with the integrated GPU enabled.

```powershell
$env:OLLAMA_IGPU_ENABLE = "1"; ollama serve     # in its own terminal
ollama pull qwen3:4b                            # once, ~2.5 GB
```

Secrets go in `.env` (git-ignored): `GEMINI_API_KEY=...`. Check it works with
`python -m uv run python -m trustdesk models`.

**Always run tools as modules** (`python -m ...`). Windows Smart App Control blocks the `.exe`
launchers in `.venv\Scripts` and some compiled libraries ([ADR 0002](adr/0002-windows-smart-app-control.md)).

| Task | Command |
| --- | --- |
| Tests | `python -m uv run python -m pytest -q` |
| Lint / format | `python -m uv run ruff check .` · `python -m uv run ruff format .` |
| Types | `python -m uv run python -m mypy` |
| Any CLI command | `python -m uv run python -m trustdesk <command>` |

Before every commit: format, lint, mypy and tests must all pass. CI runs the same on Linux.

---

## 2. Architecture at a glance

```mermaid
flowchart LR
    subgraph Sources
        P[GitLab handbook<br/>security pages]
        Q[Questionnaire<br/>XLSX - planned]
    end
    subgraph Ingest["Ingest (src/trustdesk/ingest)"]
        F[fetch.py<br/>crawler] --> C[chunk.py<br/>heading chunks]
        C --> I[index.py<br/>embeddings]
    end
    subgraph Store
        CH[(ChromaDB<br/>vectors)]
        BM[(BM25 index<br/>keywords)]
        SQ[(SQLite<br/>checkpoints + audit)]
    end
    subgraph Graph["Workflow (src/trustdesk/graph)"]
        G1[guard] --> G2[retrieve] --> G3[draft] --> G4[verify]
        G4 -->|retry| G2
        G4 -->|abstain| G5[abstain]
        G4 -->|review| G6[human_review]
        G5 --> G6 --> G7[save]
    end
    subgraph Cross["Cross-cutting"]
        L[llm.py<br/>Ollama + LiteLLM]
        T[telemetry.py<br/>OpenTelemetry]
        E[evals/<br/>golden set + judge]
    end
    P --> F
    I --> CH
    CH --> BM
    CH --> G2
    BM --> G2
    G3 --> L
    G6 --> SQ
    G7 --> SQ
    Q -.planned.-> G1
```

**Status today:** ingest, hybrid retrieval, drafting, verification, human review and audit are
built. Questionnaire import/export, the API and the review UI are next ([ROADMAP.md](ROADMAP.md)).

---

## 3. How one question flows

```mermaid
sequenceDiagram
    actor You
    participant CLI as cli.py (run)
    participant G as graph/build.py
    participant R as retrieval/search.py
    participant L as llm.py (Qwen3 4B)
    participant V as graph/verify.py
    participant DB as SQLite

    You->>CLI: trustdesk run "Is data encrypted at rest?"
    CLI->>G: invoke(question, thread_id)
    G->>G: guard: flag injection-like text
    G->>R: retrieve(question, k=3)
    R-->>G: dense + BM25 → RRF → rerank → top 3 chunks
    G->>L: draft with JSON schema
    L-->>G: answer + citations (or abstain)
    G->>V: score evidence, citations, support
    alt evidence < 0.3
        V-->>G: abstain → "Needs human input"
    else weak support and no retry yet
        V-->>G: retry with k=5
    else supported
        V-->>G: review
    end
    G->>DB: checkpoint state
    G-->>CLI: interrupt(draft, scores, flags)
    CLI->>You: show draft, ask approve / edit / reject
    You->>CLI: approve
    CLI->>G: Command(resume={"decision": "approve"})
    G->>DB: append audit row (SHA-256)
    G-->>CLI: status = approved
```

Key rule: anything with side effects (saving) runs **after** `interrupt()`, because LangGraph
re-runs an interrupted node from its start when it resumes.

---

## 4. Repository map

```
trustdesk/
├─ config/
│  ├─ settings.yaml        all tunable settings (retrieval mode, thresholds, token caps)
│  └─ sources.yaml         which pages to crawl, deny lists, priority keywords
├─ src/trustdesk/
│  ├─ __init__.py          applies Windows shims before anything else imports
│  ├─ _compat.py           stand-ins for blocked grpc / uuid_utils (ADR 0002)
│  ├─ config.py            typed settings (pydantic) + API model selection
│  ├─ cli.py               every command (Typer)
│  ├─ llm.py               model calls: Ollama native API, LiteLLM, retries, throttle
│  ├─ telemetry.py         OpenTelemetry spans → reports/traces/*.jsonl
│  ├─ ingest/              fetch.py → chunk.py → index.py
│  ├─ retrieval/           dense.py (types), bm25.py, search.py (hybrid + rerank)
│  ├─ agents/answer.py     prompt, DraftAnswer schema, citation checker
│  ├─ graph/               state.py, build.py (workflow), verify.py, runtime.py, calibrate.py
│  ├─ store/audit.py       append-only audit log
│  ├─ evals/               golden.py, judge.py, metrics.py, run.py, grid.py, gold.py
│  ├─ questionnaire/       NEXT: xlsx import/export (stubs)
│  └─ api/                 NEXT: FastAPI service (stubs)
├─ evals/                  test questions, references, labelling sheets
├─ reports/                phase reports and eval results
├─ tests/                  pytest; conftest.py imports trustdesk first
└─ docs/                   this guide, roadmap, review guide, build log, ADRs, system map
```

---

## 5. Commands

| Command | What it does | API tokens? |
| --- | --- | --- |
| `fetch` | Crawl policy pages into `data/raw/` | no |
| `index` | Chunk, embed, store in ChromaDB | no |
| `search "q" --k 5` | Show retrieved chunks | no |
| `ask "q"` | Phase 1 single-chain answer | no |
| `run "q"` | Phase 4 workflow with your review | no |
| `audit` | Recent reviewed answers | no |
| `calibrate` | Choose the abstain threshold | no |
| `grid` | Compare retrieval setups | no |
| `gold sheet` / `gold score` | Unbiased retrieval benchmark | no |
| `golden build` / `golden stats` | Draft / count reference answers | **yes** (Gemini) |
| `eval --ids G001,G002` | Score answers with the judge | **yes** (Gemini judge) |
| `report <runs...>` | Combine eval runs | no |
| `agreement <sheet>` | Judge vs human agreement | no |
| `models` | List Gemini models for your key | 1 call |

**Token rule:** keep Gemini runs small (`--ids` with 1–10 questions) unless you decide otherwise.

---

## 6. Conventions

- **Settings, not constants:** new knobs go in `config.py` (typed) and `config/settings.yaml`.
- **Inject dependencies:** the graph takes a `Deps` object so tests use fakes. Follow that for
  new components (questionnaire, API).
- **Structured output:** any model call returns a Pydantic model via `llm.structured()`.
- **Trace it:** wrap new steps in `telemetry.span(name, kind)`.
- **Test pure logic:** routing rules, metrics, parsing. Keep tests fast and offline.
- **Record decisions:** a short ADR in `docs/adr/` for anything a reviewer might ask "why?".
- **Never commit:** `.env`, `data/`, `reports/runs/`, `reports/traces/`, raw CAIQ text.
- **Commits:** imperative subject, body explains what and why.

---

## 7. Adding a new graph node (worked example)

1. Add any new fields to `graph/state.py` (`QuestionState`).
2. Write the node function in `graph/build.py` inside `build_graph`: it reads `state` and returns
   a dict of fields to update.
3. Register it: `g.add_node("name", fn)` and wire edges.
4. If it calls something external, add it to `Deps` and to `real_deps()` in `graph/runtime.py`.
5. Add a test in `tests/test_graph.py` using the fake `Deps` (see `make_deps`).

---

## 8. Troubleshooting

| Symptom | Fix |
| --- | --- |
| `An Application Control policy has blocked this file` | Run as `python -m ...`; for a new library, see ADR 0002 and add a shim in `_compat.py` |
| `ollama` connection refused | Start `ollama serve` (with `OLLAMA_IGPU_ENABLE=1`) |
| Gemini `429` / rate limit | Wait; calls are throttled to 4.5 s and retried; reduce `--ids` |
| `No pages in data/raw` | Run `fetch` then `index` |
| Very slow answers | Normal: ~25 s per question on this laptop (generation ~5 tok/s) |
| Tests fail importing `uuid_utils` | Run pytest via `python -m pytest` so `conftest.py` loads first |
