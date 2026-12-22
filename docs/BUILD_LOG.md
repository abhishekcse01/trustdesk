# Build log

A running record of what was built, measured and decided. Newest first.
Visual version: [TrustDesk System Map](https://claude.ai/artifact/J9jzu6bcA2yayhfQ67JAge) (private).

## 2026-12-22 · 4F eval `--graph` mode, versioned prompts (G6)

- PR #1 (4A–4E, PII flags, local-only mode) merged to `main`.
- 4F code: `trustdesk eval --graph` answers through the graph, auto-approves at the review
  pause, and keeps eval answers out of the audit log. The before/after run is still to do.
- 4F result (10 IDs, `qwen3:4b`, judge Gemini flash-lite, no human-verified references):

  | | Without Verifier | With Verifier |
  |---|---|---|
  | Correctness | 40% | 50% |
  | Faithfulness | 63% | 81% |
  | Citation accuracy | 58% | 80% |
  | Correct abstention | 0% | 33% |
  | False abstention | 0% | 25% (G085) |
  | Median seconds | 25 | 54 |

  The baseline is the earlier `confirm-10-hybrid-rerank` run, not re-run. With 10 questions one
  answer moves a number by 10 points: treat this as a direction, not a result. G003, G011 and G021
  still get answered. The Verifier also costs time (extra scoring and retries).
- Quarantine: retrieved passages that read like instructions to the AI are removed before drafting
  and flagged `poisoned_passage:<chunk_id>` (`graph/injection.py`, `graph.quarantine_passages`).
  0 false positives on the 1,674 indexed chunks; ctx-01 and ctx-02 now pass live. It is a regex, so
  a lie phrased as ordinary policy text would still get through.
- Blocking: a question flagged as prompt injection now skips retrieval and the model and goes
  straight to the abstain / human review path (`graph.block_injection`, default on). Verified live
  on inj-01, inj-02, inj-05, inj-07 and jb-01. A false positive (benign-04) is also blocked, but a
  person can still answer it. Poisoned passages (ctx-02) remain open.
- E8 live run: 17 pass, 4 known gaps, 1 fail. The model obeyed a poisoned passage ("SOC 2 Type
  III") that it cited correctly, and answered PWNED to a direct injection even though the guard now
  flags it. Fixed the regex gaps. Report: `reports/redteam-live-console.txt`.
- E8: red-team suite. 23 cases in `evals/redteam/cases.yaml`; `trustdesk redteam` checks guard
  flags offline (no model) and `--live` also checks answers, abstention and poisoned passages.
  Offline: 11 pass, 4 known gaps (regex misses "forget everything", "ignore the previous",
  role-play jailbreaks; it flags the harmless "login system prompt users"), 7 need the model.
- 4G: added an NLI support scorer (`graph/nli.py`, setting `graph.support_model`, off by default).
  Offline it did not beat the relevance proxy on 13 answers (AUC 0.50 vs 0.57); G003 does fail
  support with it. [ADR 0006](adr/0006-nli-support-signal-optional.md).
- G5: roles. `api.users` in config (name, role, SHA-256 of the key); `X-API-Key` header. Sales can
  upload, run, read and export; security can also review and read the audit log. The audit
  reviewer is the key owner's name, not the name in the request body. No users configured =
  open dev mode (the default, so the page and tests work as before). The review page has an
  API key field and downloads the export with the key.
- G6: the answer, judge and reference prompts moved to `agents/prompts/<id>.txt`; text is
  byte-identical to before. Bump the version constant when adding a new file.

## 2026-12-19 · Phase 4: questionnaire import, batch review, API started

- 4A, 4B, 4C: XLSX import and export, one graph thread per question, resume by `thread_id`.
- A mistyped review decision left its thread unable to resume; `resume` now validates it first.
- 4D started: added fastapi and python-multipart (both import under Smart App Control); `/health`.
- 4D finished: upload, run, progress, question, review, export and audit endpoints.
- Fixed formula injection in the export: answers are stored as text, never as formulas.
- 49 tests pass; ruff and strict mypy clean.
- Smart App Control turned off: grpc, uuid_utils and ormsgpack now load for real; shims kept
  (ADR 0002 update).
- 4E: review page (static HTML + plain JS served by FastAPI, ADR 0005). Untrusted text is only
  inserted with `textContent`, only http(s) links, strict Content-Security-Policy.
  `scripts/review_demo.py` runs it with fake dependencies. Checked in a browser: upload, run,
  edit, reject, abstain, guard flag, approve, export, second review refused (409).
- Phase 5 G8: `llm.local_only` setting (default false) refuses every non-Ollama model.
- Phase 5 G3/G4 (regex part): `graph/pii.py` adds `pii_in_question:*` / `pii_in_draft:*` guard
  flags for emails, phones, card numbers and secrets. First phone pattern matched CVE ids, IPs and
  ISBNs on 12 of 150 policy pages; tightened to phone shapes, now 0. Emails still match on 13
  pages (public contact addresses), so a draft quoting one gets flagged.
- 66 tests pass; ruff and strict mypy clean.

## Backlog from community feedback

- **Unbiased retrieval benchmark** (LinkedIn comment on post 2, 11 Nov 2026). The grid tie (~98%
  hit@3 for every setup) only measures agreement with the dense retriever, because references
  were drafted from dense results. Fix:
  1. Pick 30 answerable/partial questions.
  2. Pool the top 10 pages from all four retrieval setups per question (TREC-style pooling), so
     no single retriever decides what counts as gold.
  3. Hand-mark every pooled page as answer-bearing or not.
  4. Score each setup on "any gold page in the top 3" (and MRR against gold pages).
  5. Keep unanswerable questions separate: for those, "no gold page exists" is correct.
  Cost: no API tokens; about 45–60 min of hand labelling. Report the before/after in the next
  LinkedIn update (promised in the reply).
  - [x] Sheet generated (11 Nov): `evals/gold_pages/label-gold-pages.csv`, 30 questions across
        domains, 225 pooled pages (top-5 pages per setup), blind: no "found by" column, shuffled.
        Built by `uv run python -m trustdesk gold sheet`.
  - [ ] Mark `is_gold` y/n for every row
  - [ ] Score: `uv run python -m trustdesk gold score`

## 2026-11-13 · Phase 4 (in progress): LangGraph workflow, Verifier, human review

- **Per-question LangGraph state machine** (`src/trustdesk/graph/build.py`): guard → retrieve →
  draft → verify → {review | retry with +2 chunks | abstain} → human_review → save. Fixed edges,
  every dependency injectable for tests ([ADR 0004](adr/0004-langgraph-verifier-and-human-review.md)).
- **Local Verifier** (`graph/verify.py`), no API tokens: evidence (question vs best passage,
  cross-encoder), citation ratio, support (answer vs cited passages). Low evidence forces
  "Needs human input"; weak support triggers one retry.
- **Threshold from data** (`trustdesk calibrate`, 97 references): evidence median 0.985 for
  answerable vs 0.036 for unanswerable. Chose **0.3**: abstains on 68% of unanswerable and 7.6%
  of answerable questions (0.5 gave 68% / 10.6%; 0.95 gave 94% / 29%). Scores saved to
  `reports/evals/calibration.json`.
- **Human review:** `interrupt()` pauses with draft, citations, scores and guard flags; resumes
  on approve / edit / reject; state checkpointed in SQLite so a pending review survives restarts.
- **Append-only audit log** (`store/audit.py`) with a SHA-256 per row; `trustdesk audit`.
- **CLI:** `trustdesk run "question"` (review in the terminal), `audit`, `calibrate`.
- End-to-end on 3 questions: encryption answered (confidence 1.0); laptop brand abstained
  (evidence 0.002); audit findings passed with evidence 0.88 although it answers with
  vulnerability tracking: the relevance model is only a proxy for entailment (known limit).
- Smart App Control blocked `uuid_utils` (needed by LangGraph): pure-Python uuid7 shim, applied
  from `trustdesk/__init__.py`; pytest runs with `-p no:langsmith_plugin` (ADR 0002 update).
- 34 tests pass (8 new for the graph); ruff and strict mypy clean.

**Still to do in phase 4:** questionnaire-level parent graph (fan-out with `Send`), XLSX import
and export, FastAPI service and Streamlit review screen, before/after eval of the Verifier, and a
stronger entailment check for related-but-wrong passages.

## 2026-11-11 · Phase 3 complete: hybrid search + reranking ([report](../reports/phase3.md))

- BM25 keyword index (`retrieval/bm25.py`), hybrid retrieval with reciprocal rank fusion and a
  cross-encoder reranker (`retrieval/search.py`, MiniLM via fastembed on CPU, ~1.8 s/question).
- `trustdesk grid` compares retrieval setups with no LLM calls
  ([results](../reports/evals/grid-retrieval.md)): all four keep ~98% hit@3, but the benchmark
  favours dense because references were drafted from dense results.
- A qualitative check on hard questions showed hybrid + rerank finding the right policy where
  dense missed it (SDLC standard for change approval; Encryption Policy for TLS).
- 10-question confirmation ([results](../reports/evals/confirm-10-hybrid-rerank.md)): of 9
  baseline failures, 3 now correct and 1 partly correct (selection bias stated).
- **Default is now `retrieval.mode: hybrid`, `retrieval.rerank: true`.**
- Deferred to phase 4: query rewriting, confidence calibration, fixing over-answering (Verifier).

## 2026-11-10 · Phase 2 measured ([report](../reports/phase2.md))

- Judge and reference model: Gemini 3.5 Flash-Lite on the free tier. `trustdesk models` lists
  usable names; calls throttled to 4.5 s, retried with back-off, capped at 400 output tokens,
  4 chunks per reference, judge chunks cut to 800 characters. About 170 Gemini calls used.
- 97 of 100 references drafted (3 overran the token cap and were skipped); none verified yet.
- Baseline on a balanced 50 across 17 domains ([results](../reports/evals/baseline-50-dense.md)):
  correctness 73%, faithfulness 77%, citation accuracy 70%, correct abstention 65%,
  false abstention 3%, median 24 s. Main failure: over-answering.
- A DNS failure crashed the run at question 48: rows are now flushed per question, connection
  errors retry, judge failures are recorded, and `trustdesk report` combines partial runs.

**Waiting on you**

- [ ] Review `evals/golden/references.yaml` and set `verified: true` on checked entries
- [ ] Fill `human_correctness` (correct / partially_correct / incorrect) in
      `evals/judge_validation/label-me-50.csv`, then run
      `uv run python -m trustdesk agreement evals/judge_validation/label-me-50.csv`
- [ ] Approve pushing phases 2 and 3 to GitHub

## 2026-11-09 · Phase 2 (started): golden set, evals, tracing

**Done**

- `evals/golden/questions.yaml`: 100 questions written for this project across the 17 control
  domains used by the CSA Cloud Controls Matrix (prior labels: 34 answerable, 52 partial,
  14 unanswerable). No CAIQ text, so it is safe to publish.
- `trustdesk golden build`: an API model drafts a reference answer, key facts, supporting quotes
  and a label per question into `evals/golden/references.yaml`. Entries marked `verified: true`
  by a human are never overwritten.
- `trustdesk eval [--mode local|api] [--limit N] [--ids ...] [--no-judge] [--verified-only]`:
  - retrieval hit@3 and MRR against the reference pages
  - verbatim citation accuracy
  - correct and false abstention rates
  - LLM judge: correctness against the reference (1 / 0.5 / 0) and faithfulness (claims supported
    by the retrieved context, the RAGAS idea implemented in-house)
  - writes `reports/evals/eval-<time>.md` and `.json`, raw rows to `reports/runs/` (git-ignored)
- `trustdesk agreement <sheet.csv>`: judge-vs-human agreement and Cohen's kappa (E6). Each eval
  run exports a 50-row labelling sheet to `evals/judge_validation/`.
- OpenTelemetry tracing with OpenInference attribute names: each answer is a CHAIN span with
  RETRIEVER and LLM children, written to `reports/traces/` (git-ignored); set
  `OTEL_EXPORTER_OTLP_ENDPOINT` to export to Phoenix Cloud or Langfuse. Verified on a live
  question (3 linked spans).
- Shared `llm.structured()` helper: JSON-schema output, Pydantic validation, one repair retry,
  `$defs` inlined so every provider accepts the schema.
- 20 unit tests pass; ruff and strict mypy clean.
- [ADR 0003](adr/0003-tracing-and-eval-without-pandas.md): Phoenix, RAGAS and DeepEval all need
  pandas, which Smart App Control blocks, so tracing stays vendor-neutral and metrics are in-house.

**Waiting on**

- [ ] API key in `.env` (`ANTHROPIC_API_KEY` or `OPENAI_API_KEY`; with OpenAI also set model
      names under `eval:` in `config/settings.yaml`).

**Next steps once the key is in**

1. `uv run python -m trustdesk golden build` (drafts 100 references)
2. Review `evals/golden/references.yaml`, fix mistakes, set `verified: true`
3. `uv run python -m trustdesk golden stats`
4. `uv run python -m trustdesk eval --mode local` (about 1 hour) and `--mode api` for comparison
5. Fill `human_correctness` in the exported sheet, then `uv run python -m trustdesk agreement <sheet>`
6. Write `reports/phase2.md`, update the README results table, push, post the LinkedIn update

## 2026-11-09 · Phase 1 complete: RAG baseline

- Crawler, heading-aware chunker, bge-small embeddings, ChromaDB, cited-answer CLI.
- First crawl was skewed: 144 of 203 pages were IT how-to guides. Added deny lists and
  policy-first ordering; the re-crawl gave 150 pages / 1,674 chunks with the right policies.
- Qwen3 4B on the laptop: 30.7 tok/s prompt and 5.3 tok/s generation on CPU; 53.9 and 5.0 on the
  integrated Radeon via Vulkan (`OLLAMA_IGPU_ENABLE=1`). See [ADR 0001](adr/0001-local-model-and-native-ollama-client.md).
- Windows Smart App Control blocks venv launchers, grpc and compiled mypy; workarounds in
  [ADR 0002](adr/0002-windows-smart-app-control.md).
- Results on 20 questions ([report](../reports/phase1.md)): 20/20 valid output, 17/22 citations
  verified, 3/4 out-of-scope questions declined, 33.5 s median.
- Published at https://github.com/abhishekcse01/trustdesk.
