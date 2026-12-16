# Phase 4 hands-on: build 4A → 4C → 4B → 4D yourself, with Claude CLI as a coach

The goal is to **understand every change**. Claude explains and reviews; you type the code (or
you let it type one small piece at a time and read the diff before you accept it).

None of these tasks call Gemini or Ollama. All tests use fake data, so they cost no tokens
outside your Claude chat.

---

## 0. Setup (once, about 10 minutes)

### 0.1 Save current work and make a branch

The learning guides are not committed yet. Commit them first so your phase 4 changes are separate:

```powershell
cd C:\Users\abhis\Downloads\jobagent\trustdesk
git add START_HERE.md docs/LEARN_FROM_ZERO.md docs/WALKTHROUGH.md docs/PHASE4_HANDS_ON.md learn/
git commit -m "Add learning guides and practice scripts"
git checkout -b phase4a-import
```

### 0.2 Start Claude CLI in the repo

```powershell
cd C:\Users\abhis\Downloads\jobagent\trustdesk
claude
```

### 0.3 Claude CLI features that let you observe

| What | How | Why it helps you learn |
|---|---|---|
| **Plan mode** | Press `Shift+Tab` until it says *plan mode* | Claude can read and explain but **cannot edit**. Use it for every "explain" step |
| **Approve each edit** | Default mode asks before every file change and shows the diff | Read the red/green diff before you press yes. Say no and ask "why?" whenever you don't follow |
| **Run a shell command yourself** | Type `!` then the command, e.g. `!git diff` | You see the output; Claude sees it too and can explain it |
| **Stop** | `Esc` | Interrupt if it starts doing too much |
| **Undo** | `Esc` `Esc` (or `/rewind`) | Go back to an earlier point in the conversation and code |
| **Point at a file** | Type `@` and a path, e.g. `@src/trustdesk/questionnaire/xlsx.py` | Claude reads exactly that file |

### 0.4 Paste this at the start of every session

```
I am learning. Rules for this session:
1. Never edit a file unless I say "write it".
2. When you write code, write one function at a time, explain each line, and stop.
3. After any change, tell me which test to run and what output to expect.
4. If I make a mistake, give me a hint first, not the fix.
```

### 0.5 The loop you repeat for every function (red → green → clean)

```
1. Read     the stub and its test          (plan mode, ask Claude to explain)
2. Red      remove the @pytest.mark.skip line, run the test, watch it FAIL
3. Write    the function                   (you type it, or "write it" for one function)
4. Green    run the test, watch it PASS
5. Clean    ruff + mypy
6. Observe  !git diff  → read every changed line
7. Commit   one commit per function
```

Commands for step 2, 4 and 5:

```powershell
python -m uv run python -m pytest tests/test_questionnaire.py -v
python -m uv run ruff check .
python -m uv run python -m mypy
```

> If pytest errors with something about langsmith, add `-p no:langsmith_plugin`.

---

## Task 4A · Read questions from Excel (plain Python, easiest)

**File:** [xlsx.py](../src/trustdesk/questionnaire/xlsx.py) · **Test:** [test_questionnaire.py](../tests/test_questionnaire.py)
`openpyxl` is already installed (3.1.5), so no new package is needed.

### Step 1 · Understand (plan mode)

Ask Claude:

```
@src/trustdesk/questionnaire/xlsx.py @tests/test_questionnaire.py
Explain ColumnMapping and QuestionRow, what make_sheet builds (draw the sheet as a table),
and what test_detect_columns expects. Do not write code.
```

You should end up knowing this picture of the test sheet:

| row | A (ID) | B (Domain) | C (Question) | D (Answer) |
|---|---|---|---|---|
| 1 | ID | Domain | Question | Answer |
| 2 | 1 | CEK | Is customer data encrypted at rest? | |
| 3 | | | | |
| 4 | 2 | IAM | Is MFA required for employees? | |

Plus a second sheet "Instructions" that must be **ignored**.

### Step 2 · Learn the 6 openpyxl calls you need

Try them in a Python shell first (`python -m uv run python`):

```python
from openpyxl import load_workbook

wb = load_workbook("some.xlsx", read_only=True)  # open
wb.sheetnames  # ['Security', 'Instructions']
ws = wb["Security"]  # one sheet
ws.cell(row=1, column=3).value  # 'Question'  (1-based!)
ws.max_row, ws.max_column  # size
from openpyxl.utils import get_column_letter

get_column_letter(3)  # 'C'
```

Get a real file to poke at:

```powershell
python -m uv run python scripts/make_sample_questionnaire.py
```

### Step 3 · `load_questions` first (simpler than detect)

Remove the skip marker above `test_load_questions_skips_header_and_blanks`, run it, see it fail.

**Logic (write it yourself):**
1. Open the workbook, pick `mapping.sheet`.
2. Turn the letter `"C"` into a number (`column_index_from_string`).
3. Loop rows from `header_row + 1` to `max_row`.
4. Read the cell; skip `None` and empty-after-`.strip()`.
5. Append `QuestionRow(sheet, row, text.strip())`.
6. Bad sheet name → raise `QuestionnaireError` with a helpful message.

Remember the stub's rule: put `from openpyxl import ...` **inside** the function.

Ask Claude to review, not fix:

```
I wrote load_questions. Review it for bugs and edge cases (numbers in cells, extra spaces,
missing sheet). Give hints only.
```

### Step 4 · `detect_columns`

Remove its skip marker. Logic:
1. For each sheet: read the header row. A cell containing "question" (lower-case compare) → that's
   the question column. First sheet that has one wins.
2. Answer column: header containing "answer" or "response"; else the column right after the
   question column.
3. No sheet matched → fallback: the column with the longest average text in the first 50 rows
   (do this last, after the test passes).
4. Nothing usable → `QuestionnaireError`.

Expected result for the test sheet: `ColumnMapping("Security", "C", "D", 1)`.

**4A done when:** both tests pass, ruff and mypy are clean. Then:

```powershell
git add -A
git commit -m "4A: import questions from XLSX"
```

---

## Task 4C · Write approved answers back (do it right after 4A, same file)

Remove the skip on `test_write_answers_only_touches_answer_cells`.

Logic:
1. `shutil.copyfile(src, dest)` so the original is never touched.
2. `load_workbook(dest)` (**not** read-only: you are writing).
3. For each `row, text` in `answers`: `ws[f"{mapping.answer_col}{row}"] = text`.
4. `wb.save(dest)` and return `dest`.

Why copy first? Customers' files have formatting, hidden sheets and formulas. Editing a copy and
only touching answer cells keeps their layout exactly.

Observe: open the generated `out.xlsx` in Excel and compare it with the original.

---

## Task 4B · Run a whole questionnaire through the graph (the LangGraph task)

**File:** [questionnaire.py](../src/trustdesk/graph/questionnaire.py) · new branch `phase4b-fanout`

### Step 1 · Understand how one question works today (plan mode)

```
@src/trustdesk/cli.py @src/trustdesk/graph/build.py
Walk me through run_cmd: what is thread_id, what does graph.invoke return when it pauses,
what is __interrupt__, and how Command(resume=...) continues it. Do not write code.
```

Then run the toy graph and watch the pause/resume:

```powershell
python -m uv run python learn/06_langgraph.py
```

### Step 2 · The idea

```
rows = [Q2, Q3, Q4]
start():   for each row → graph.invoke(...) with thread_id "qn1-2", "qn1-3", "qn1-4"
           each one pauses at human_review → put payload in run.pending
resume():  graph.invoke(Command(resume=decision), thread_id) → final state
           → remove from pending, store in run.finished[row]
```

Each question has its **own thread**, so they pause and resume independently, in any order.

### Step 3 · Write `start`, then `resume`

Remove the skip on `test_questionnaire_run_queues_and_resumes`. It uses fake Deps and an
in-memory checkpointer, so there is no model call.

Hints:
- `config = {"configurable": {"thread_id": f"{questionnaire_id}-{row.row}"}}`
- `state = graph.invoke({"question_id": f"{questionnaire_id}-{row.row}", "question": row.text}, config)`
- If `"__interrupt__"` in state → `PendingReview(thread_id, row.row, state["__interrupt__"][0].value)`
- Else it finished without pausing → put it in `finished`
- In `resume`, find the pending item by `thread_id` (unknown id → `KeyError` with a clear message)

**Observe:** add a temporary `print(state.keys())` after each invoke and run the test with
`-s` to see what LangGraph returns. Remove the print afterwards.

**Later (optional):** replace the loop with LangGraph `Send` for parallel fan-out. Keep the loop
first; Ollama answers one request at a time anyway.

---

## Task 4D · FastAPI service

New branch `phase4d-api`. This one adds packages, so check Smart App Control first:

```powershell
python -m uv add fastapi uvicorn python-multipart
python -m uv run python -c "import fastapi, uvicorn; print('ok')"
```

If the import is blocked, stop and ask Claude to help you write an ADR (see `docs/adr/0002`).

Order: `GET /health` (the test is ready), then upload → run → get → review → export, each with a
`TestClient` test using fake Deps. Ask Claude first:

```
Explain FastAPI basics with one tiny example: app, route, path parameter, request body with
Pydantic, TestClient. Then explain how create_app(deps) lets tests inject fakes.
```

---

## Prompts that keep you in control

| Situation | Say |
|---|---|
| Want to understand first | `Explain <function> line by line. No edits.` |
| Stuck | `Give me one hint for the next step, not the code.` |
| Wrote something | `Review my code. List problems, don't fix.` |
| Test fails | `!python -m uv run python -m pytest tests/test_questionnaire.py -v` then `Explain this failure.` |
| Let Claude write a piece | `Write only <function>. Explain each line. Stop after.` |
| After any edit | `!git diff` then `Explain this diff.` |
| Interview prep | `Ask me 3 interview questions about what I just built.` |

## Checklist

- [ ] 0 · guides committed, branch created
- [ ] 4A · `load_questions` test green
- [ ] 4A · `detect_columns` test green
- [ ] 4C · `write_answers` test green
- [ ] 4B · `start` / `resume` test green
- [ ] 4D · `/health` test green, then the other endpoints
- [ ] Update `docs/BUILD_LOG.md` and tick the boxes in `docs/ROADMAP.md`
