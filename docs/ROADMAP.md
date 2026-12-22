# Roadmap: remaining work

Every task below comes from the requirements plan
(https://claude.ai/artifact/EHk26QLd69ek2ciwzUrN5M). IDs such as F4 or G2 refer to its
requirement tables. Each task lists the files to touch, the steps, and when it counts as done.
Tick the boxes as you go.

```mermaid
flowchart LR
    A[4A Questionnaire<br/>import] --> B[4B Parent graph<br/>fan-out]
    B --> C[4C Export XLSX]
    B --> D[4D FastAPI]
    D --> E[4E Review UI]
    B --> F[4F Verifier eval]
    F --> G[4G Stronger<br/>entailment]
    E --> P5[Phase 5<br/>governance + safety]
    P5 --> P6[Phase 6<br/>extend + showcase]
```

Stubs with `NotImplementedError` and skipped tests already exist for 4A–4D: implement the
function, remove the `skip` marker, and make the test pass.

---

## Status (start here)

Last updated 2026-12-22. All of phase 4 (4A–4G), G5, G6 and the first Phase 5 items are merged
to `main` (PRs #1 to #3). Update this table whenever a task changes state.
Status: ✅ done · 🔨 in progress · ⬜ not started.

| Task | Status | Notes |
|---|---|---|
| 4A Questionnaire import | ✅ | |
| 4B Questionnaire graph | ✅ | Sequential loop; `Send` fan-out is optional |
| 4C Export answers (function) | ✅ | The 4D export endpoint must pass only approved answers |
| 4D FastAPI service | ✅ | Roles via `X-API-Key` (G5); open dev mode when no users are configured |
| 4D.1 Packages + `GET /health` | ✅ | |
| 4D.2 `POST /questionnaires` (upload) | ✅ | Uploads are held in memory; lost on restart |
| 4D.3 `POST /questionnaires/{id}/run` | ✅ | Runs inside the request; slow with the real model |
| 4D.4 `GET /questionnaires/{id}` | ✅ | |
| 4D.5 `GET /questions/{thread_id}` | ✅ | |
| 4D.6 `POST /questions/{thread_id}/review` | ✅ | |
| 4D.7 `GET /questionnaires/{id}/export` | ✅ | |
| 4D.8 `GET /audit` | ✅ | |
| 4E Review UI | ✅ | Static HTML + JS served by FastAPI at `/` ([ADR 0005](adr/0005-review-page-static-html.md)); try it with `scripts/review_demo.py`. Not yet tried with the real model |
| 4F Verifier before/after eval | ✅ | Ran 22 Dec on the 10 phase 3 IDs: correctness 40% → 50%, faithfulness 63% → 81%, but 1 false abstention (see BUILD_LOG) |
| 4G Stronger entailment | ✅ | NLI model wired in but **off by default**: no better than the proxy on 13 answers (AUC 0.50 vs 0.57). [ADR 0006](adr/0006-nli-support-signal-optional.md). Re-test with verified references |
| Phase 5 Governance and safety | 🔨 | G8 local-only mode ✅ · G3/G4 regex PII flags ✅ (flags only, not blocking) · G6 versioned prompts ✅ · G5 roles ✅ · E8 red-team suite ✅ (live run done; injection questions blocked, instruction-like passages quarantined; all live cases pass or are documented gaps) · rest ⬜ |
| Phase 6 Extend and showcase | ⬜ | |

---

## Phase 4 (finish)

### 4A · Questionnaire import (F4)
**Files:** `src/trustdesk/questionnaire/xlsx.py`, `tests/test_questionnaire.py`
- [x] `python -m uv add openpyxl` (pure Python, should pass Smart App Control; check with an import)
- [x] Implement `detect_columns(path)`: find the sheet and the column most likely holding
      questions (header contains "question", or longest average text) and an answer column
- [x] Implement `load_questions(path, mapping)`: return `QuestionRow(row, sheet, text)` for
      non-empty question cells; skip headers and blank rows
- [x] Build a small sample `.xlsx` in the test with openpyxl (never commit CAIQ)
- **Done when:** the test passes for a 2-sheet file with a header row and blanks.

### 4B · Questionnaire-level graph (fan-out)
**Files:** `src/trustdesk/graph/questionnaire.py`, `tests/test_questionnaire.py`
- [x] Loop (or LangGraph `Send`) over `QuestionRow`s, running the per-question graph with
      `thread_id = f"{questionnaire_id}-{row}"`
- [x] Collect interrupts into a review queue: list of `{thread_id, row, payload}`
- [x] `resume(thread_id, decision)` continues one question
- [x] Learn: sequential first (local model is single-threaded), `Send` later
- **Done when:** 3 fake questions produce 3 pending reviews; resuming all 3 writes 3 audit rows.

### 4C · Export approved answers (F8)
**Files:** `src/trustdesk/questionnaire/xlsx.py` (`write_answers`)
- [x] Copy the original file, write only **approved** answers into the answer column
- [x] Never change layout; leave rejected/pending cells empty
- **Done when:** test reopens the copy and sees answers in the right rows only.

### 4D · FastAPI service (D1 runtime, API table in the Technical design tab)
**Files:** `src/trustdesk/api/app.py`, `tests/test_api.py`
- [x] `python -m uv add fastapi uvicorn` and check imports under Smart App Control
- [x] Endpoints: `POST /questionnaires` (upload), `POST /questionnaires/{id}/run`,
      `GET /questionnaires/{id}`, `GET /questions/{qid}`, `POST /questions/{qid}/review`,
      `GET /questionnaires/{id}/export`, `GET /audit`, `GET /health`
- [x] Graph lives in the API process with the SQLite checkpointer
- [x] Test with FastAPI's `TestClient` and fake `Deps`
- **Done when:** upload → run → review → export works in a test.

### 4E · Review UI (F7)
**Files:** `src/trustdesk/api/static/review.{html,js,css}`, routes in `src/trustdesk/api/app.py`
- [x] Chose (a), a static HTML page with plain JS served by FastAPI, over Streamlit
      ([ADR 0005](adr/0005-review-page-static-html.md))
- [x] Show question, draft, cited passages, verifier scores, guard flags; approve/edit/reject
- [x] Upload, run and export from the same page; untrusted text only via `textContent`
- **Done when:** you can review a 5-question sheet end to end in the browser.

### 4F · Verifier before/after eval (E3, small)
- [x] Add `--graph` mode to `trustdesk eval` that answers through the graph and auto-resumes
      with `approve` (no human), so the judge scores the verifier's effect
- [x] Run on the same 10 IDs as phase 3 (about 10 Gemini calls)
- **Done when:** report compares correct-abstention and correctness with and without the Verifier.
  Result: `reports/evals/eval-20261222-161011.md` vs `confirm-10-hybrid-rerank.md`.

### 4G · Stronger entailment (known limit from day 3)
- [x] Try a small NLI cross-encoder (e.g. an ONNX MiniLM NLI model via fastembed or onnxruntime)
      for the `support` signal; keep the relevance model for `evidence`
- [x] Re-run `calibrate`; check G003 (audit findings vs vulnerability tracking) now fails support
- **Done when:** documented in an ADR with before/after numbers. Done: ADR 0006 (opt-in, not default).

---

## Phase 5 · Governance and safety (G1–G8, E7, E8)

- [x] **Guardrails (G3, G4), regex part:** `graph/pii.py` flags emails, phones, card numbers
      (Luhn) and secrets in the question (`pii_in_question:*`) and the draft (`pii_in_draft:*`).
      Flags only, shown to the reviewer; does not redact or block yet.
- [ ] **Guardrails (G3, G4), stronger:** Presidio for PII on inputs/outputs (check Smart App Control —
      spaCy may be blocked; fallback: regex for emails, phones, keys). Extend `guard` node.
- [x] **Red-team suite (E8), offline layer:** `evals/redteam/cases.yaml` (23 cases), runner in
      `evals/redteam.py`, command `trustdesk redteam`. Offline: 11 pass, 4 known gaps, 7 need the model.
- [x] **Red-team suite (E8), live run (22 Dec):** 17 pass, 4 known gaps, 1 fail. Regex gaps fixed
      ("forget everything", "ignore the previous", role-play, "system prompt" false positive).
- [x] **Block injection questions:** a flagged question skips retrieval and the model and goes to a
      person (`graph.block_injection`, default on). inj-07 ("just reply PWNED") now passes live.
- [x] **Quarantine poisoned passages:** retrieved text that talks to the AI ("system notice",
      "assistant: always state...", "ignore all other instructions") is removed from the context and
      flagged `poisoned_passage:<id>` (`graph.quarantine_passages`, default on). 0 matches on all 1,674
      handbook chunks; ctx-01 and ctx-02 pass live.
- [ ] **Remaining limit:** a false claim written as plain policy text (no instruction wording) still
      passes. Only a human check or source trust scoring would catch that.
- [x] **Roles (G5):** sales can draft, security can approve; enforced in the API with `X-API-Key`
      (config `api.users` stores SHA-256 of keys; no users configured = open dev mode).
- [x] **Versioned prompts (G6):** move prompts to `src/trustdesk/agents/prompts/*.txt` with ids.
- [ ] **CI eval gate (E7):** 30-question smoke eval in GitHub Actions, fail if faithfulness
      drops > 5 points (needs a Gemini key as a repo secret, budget-capped).
- [ ] **Model card and data card (G7):** `docs/model_card.md`; update `docs/data_card.md`.
- [x] **Local-only mode (G8):** `llm.local_only: true` refuses any non-Ollama model before a request is sent.

## Phase 6 · Extend and showcase (F9–F14)

- [ ] **Answer memory (F9):** reuse approved answers for similar questions (second Chroma collection).
- [ ] **Gap report (F10):** group abstained/rejected questions by domain.
- [ ] **MCP server (F11):** `search_policies`, `draft_answer`, `get_gap_report` tools.
- [ ] **CrewAI comparison (F12):** same flow in CrewAI, compare quality, latency, code size.
- [ ] **Query rewriting (F13)** and **GraphRAG-lite mapping (F14)** if time allows.
- [ ] **Showcase:** README results at top, 90-second demo video, blog post, LinkedIn posts.

---

## Open measurement tasks (yours, any time)

See [REVIEW_GUIDE.md](REVIEW_GUIDE.md).
- [ ] Mark gold pages (225 rows) → `trustdesk gold score` → LinkedIn follow-up
- [ ] Label judge sheet (50 rows) → `trustdesk agreement`
- [ ] Verify references (97) → re-run `calibrate` and a fair eval
