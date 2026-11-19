# Mercor "Software Mastery" demo: 41-minute script

Format: AI interview, you share your screen and narrate a live workflow in a tool you've
mastered. Your tool: **VS Code + Python**, building on TrustDesk. Interactive version with a
timer: see the demo playbook artifact.

```mermaid
gantt
    dateFormat mm
    axisFormat %M
    section Interview
    Intro and project           :a1, 00, 4m
    Architecture and design      :a2, after a1, 6m
    Live coding                  :a3, after a2, 15m
    Testing and debugging        :a4, after a3, 7m
    Deployment and scalability   :a5, after a4, 5m
    Technical summary            :a6, after a5, 4m
```

---

## Before you press "Share your screen" (do this 20 minutes early)

- [ ] Close Gmail, LinkedIn, banking, everything personal. Share **only the VS Code window**.
- [ ] `.env` must be closed (it is hidden in the explorer; don't open it).
- [ ] Run Task → **Start Ollama (iGPU)**; then **Demo: warm up models** (first call is slow).
- [ ] `Ctrl+Shift+B` → expect `34 passed, 5 skipped`.
- [ ] Practice branch is clean: `git switch -c demo/live-coding` (so mistakes never touch `main`).
- [ ] `src/trustdesk/questionnaire/xlsx.py` still has the stubs (that is your live-coding task).
- [ ] Open these tabs in order: `START_HERE.md` (preview), `docs/DEVELOPER_GUIDE.md` (preview),
      `graph/build.py`, `graph/verify.py`, `questionnaire/xlsx.py`, `tests/test_questionnaire.py`.
- [ ] Zoom VS Code to 125% (`Ctrl +`) so text is readable on the recording.
- [ ] Have `docs/demo/live_coding_reference.py` **closed**; only peek if you are stuck.
- [ ] Water, quiet room, phone silent. You have 3 retakes.

---

## 00–04 · Introduction and project selection

**Show:** `START_HERE.md` preview, section 1 and the picture in section 3.

**Say (adapt in your words):**
> "I'm Abhishek, a technical architect building agentic and generative AI systems. I'll demo
> TrustDesk, an open-source agent I built that drafts answers to vendor security questionnaires
> from a company's own policies. Security teams spend days on these. TrustDesk retrieves the
> relevant policy text, drafts an answer with a citation to the exact sentence, abstains when
> the policies don't cover the question, and never finalises anything without a human approval
> that's logged. Today I'll walk through the architecture, then build a real feature live:
> importing questions from a customer's Excel questionnaire."

**Show for 20 seconds:** Run Task → *Demo: run question through the workflow* → "encrypted at
rest" (answer + citation + scores) → type `approve`. Then *Demo: audit log*.

---

## 04–10 · Architecture and design

**Show:** `docs/DEVELOPER_GUIDE.md` preview → sections 2 and 3 (diagrams).

Cover four things, ~90 seconds each:

1. **Requirements.** Cited answers, abstain instead of guess, human approval, audit trail,
   runs on a 16 GB laptop with no GPU. (Numbers: 150 pages, 1,674 chunks.)
2. **Components.** Ingest (crawler → heading chunker → bge-small embeddings) → ChromaDB +
   BM25 → hybrid search fused with RRF → cross-encoder rerank → Qwen3 4B drafts JSON →
   Verifier → human review → audit log. Open `graph/build.py` and point at the nodes and
   `add_conditional_edges`.
3. **Data model.** `QuestionState` (`graph/state.py`), `DraftAnswer` + `Citation`
   (`agents/answer.py`), audit table (`store/audit.py`: append-only, SHA-256 per row).
4. **API design (planned, `api/app.py` docstring).** Upload questionnaire → run → list pending
   reviews → POST review decision (resumes the graph) → export XLSX. Graph and SQLite
   checkpointer live in the API process.

**Key design decisions to say out loud:**
- Fixed graph edges, not an LLM router: small models route badly; fixed edges are testable.
- Approval enforced **inside the graph** with `interrupt()`, so no client can skip it.
- Verifier threshold chosen from data: evidence median 0.985 (answerable) vs 0.036
  (unanswerable); threshold 0.3 catches 68% of unanswerable, wrongly declines 7.6%.

---

## 10–25 · Live coding: questionnaire import (roadmap task 4A)

**Goal:** implement `load_questions()` and `detect_columns()` in
`src/trustdesk/questionnaire/xlsx.py` so the skipped tests pass. This is a real roadmap item
with real tests, which reads much better than a toy exercise.

**Step by step (narrate each):**

1. *(1 min)* Open `tests/test_questionnaire.py`. Read the sample sheet: header row, a blank row,
   an extra "Instructions" sheet. "Tests first tell me the contract."
2. *(1 min)* Remove `@pytest.mark.skip` on `test_load_questions_skips_header_and_blanks`.
   Run it → fails with `NotImplementedError`. "Red first."
3. *(5 min)* Implement `load_questions`:
   - validate the file exists and is `.xlsx` → raise `QuestionnaireError` with a clear message;
   - open read-only with `openpyxl.load_workbook(path, read_only=True, data_only=True)`;
   - validate the sheet name exists, otherwise list the available sheets in the error;
   - iterate rows below `header_row`, read the question column, `strip()`, skip empty cells;
   - return `QuestionRow(sheet, row_number, text)`.
4. *(1 min)* Run the test → green.
5. *(5 min)* Remove the skip on `test_detect_columns` and implement `detect_columns`:
   - pick the first sheet whose header row has a cell containing "question";
   - answer column: header containing "answer" or "response", else the column after questions;
   - if nothing matches, raise `QuestionnaireError("no question column found; map it manually")`.
6. *(2 min)* Run both tests → green. Run **Check all** → ruff and mypy clean.

**Narrate these design choices (this is what they're scoring):**
- *Validation at the boundary:* bad user files fail early with a message a user can act on.
- *A domain exception* (`QuestionnaireError`) instead of leaking openpyxl's internals.
- *Read-only mode* for large sheets; *data_only* to read values, not formulas.
- *Pure function, typed dataclasses:* easy to test, no hidden state.
- *1-based row numbers* kept, so approved answers can be written back to the same row later.

If you get stuck: the reference is in `docs/demo/live_coding_reference.py`. Rehearse at least
twice; aim to finish in 12 minutes.

---

## 25–32 · Testing and debugging

1. *(2 min)* Run the full suite in the Testing panel. Point out `tests/test_graph.py` runs the
   **whole workflow with fake dependencies** in milliseconds: interrupt/resume, forced abstain,
   retry, edit, reject.
2. *(3 min)* **Edge case, live:** add a test that a missing sheet raises `QuestionnaireError`
   with the list of available sheets (template in the reference file). Run it.
3. *(2 min)* **Debugger:** breakpoint in `graph/verify.py` → `decide()`, run *Debug: graph tests*,
   step through the low-evidence case and show `route == "abstain"`.

Failure handling to mention (real examples from the build log):
- Network drop at question 48 of an eval → results now flushed per question, connection errors
  retried with back-off, partial runs combined with `trustdesk report`.
- Model returns invalid JSON → Pydantic validation + one repair retry.
- Gemini free-tier rate limits → 4.5 s throttle, token caps, exponential back-off.
- Windows blocked compiled libraries → small pure-Python shims, documented in ADR 0002.

---

## 32–37 · Deployment and scalability

**Show:** `Dockerfile`, `.github/workflows/ci.yml`, then talk through the production picture in
`docs/demo/INTERVIEW_QA.md` (section "Production architecture").

Say what exists vs what's designed. **Be precise:**
- **Exists:** CI on every push (ruff, mypy, pytest), OpenTelemetry traces, SQLite checkpoints,
  audit log, config-driven model routing (local ↔ API via LiteLLM).
- **Drafted, not yet built/tested:** `Dockerfile` (Docker isn't installed on this laptop).
- **Designed:**
  - API workers stateless; checkpoints and audit move from SQLite to **Postgres**.
  - Questionnaires fan out through a **queue** (Redis + RQ/Celery): one job per question,
    retries per job.
  - **Caching:** embeddings computed once per chunk version; BM25 index cached; approved
    answers reused for similar questions (answer memory).
  - Vector store: Chroma → Qdrant or pgvector at scale; model serving: Ollama → vLLM on GPU,
    or an API model with a budget cap.
  - **Monitoring:** traces to Phoenix/Langfuse; dashboards for p95 latency, abstain rate,
    reviewer edit rate, cost per questionnaire; CI eval gate fails a PR if faithfulness drops.

---

## 37–41 · Technical summary

**Trade-offs:** local 4B model = private and free but slow (~25 s/question) → API mode for
bulk; abstaining protects trust but costs 7.6% false abstentions.

**Limitations (say them before they ask):**
- Verifier uses a relevance model as an entailment proxy; "audit findings" answered with
  vulnerability-tracking text still passed → next: an NLI model.
- References are unverified Gemini drafts; I built a blind, pooled gold-page benchmark after
  reader feedback showed my retrieval test favoured dense search.

**Improvements next:** spreadsheet export, API + review UI, guardrails and red-team suite, CI
eval gate, answer memory.

**Business impact:** a 100–300 question questionnaire goes from days of manual work to a
reviewed draft in hours; every answer is cited and auditable, which is what security teams
need to sign off.

**Close:**
> "Everything I showed is open source on GitHub with decision records and eval reports. Happy
> to go deeper into any part."
