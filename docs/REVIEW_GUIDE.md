# Review guide

Two kinds of review are waiting: **labelling** (makes the numbers trustworthy) and **code
reading** (so you own every line). Do them in this order.

```mermaid
flowchart TD
    A[1. Gold pages<br/>225 rows · 45-60 min] --> A2[trustdesk gold score]
    A2 --> A3[LinkedIn follow-up]
    B[2. Judge sheet<br/>50 rows · 30-45 min] --> B2[trustdesk agreement]
    C[3. References<br/>97 entries · 1.5-2.5 h] --> C2[calibrate + fair eval]
```

---

## 1. Gold pages — `evals/gold_pages/label-gold-pages.csv`

**Question to ask for each row:** *Could I answer this question from this page?*

| Column | Meaning |
| --- | --- |
| `question` | the questionnaire question |
| `page_title`, `section`, `snippet` | what was retrieved |
| `page_url` | open it if the snippet is not enough |
| `is_gold` | **you fill:** `y` or `n` |

Rules:
- Several `y` per question is fine; all `n` is fine (it means no retriever found an answer).
- Judge the **page**, not just the snippet.
- Do not guess which retriever found it (the sheet is blind on purpose).

Then: `python -m uv run python -m trustdesk gold score`

## 2. Judge sheet — `evals/judge_validation/label-me-50.csv`

Fill `human_correctness` with exactly one of `correct`, `partially_correct`, `incorrect`,
comparing `candidate` (TrustDesk's answer) with the policies. **Cover the
`judge_correctness` column** while labelling so it does not influence you.

| Label | When |
| --- | --- |
| correct | states the right facts, or rightly abstains on an uncovered question |
| partially_correct | some right facts, vaguer or incomplete |
| incorrect | wrong facts, answers an uncovered question, or wrongly abstains |

Then: `python -m uv run python -m trustdesk agreement evals/judge_validation/label-me-50.csv`
A kappa above 0.6 means the judge is usable; below 0.4 means its scores need caution.

## 3. References — `evals/golden/references.yaml`

For each entry:
1. Read `question` and `reference_answer`.
2. Open `supporting_urls`; check the `key_facts` are really there.
3. Fix `label` if wrong (several "unanswerable" ones look answerable, e.g. G019, G029).
4. Edit `reference_answer` / `key_facts` if needed; add a `notes` line on what you changed.
5. Set `verified: true`.

`golden build` never overwrites verified entries. Then run `trustdesk calibrate` and a fair eval
with `--verified-only`.

---

## 4. Code reading path (about 2 hours)

Read in this order; each step builds on the one before. Run the command beside it while reading.

| # | File | Look for | Try |
| --- | --- | --- | --- |
| 1 | `config/settings.yaml`, `config.py` | every knob and its default | change `top_k`, run `search` |
| 2 | `ingest/fetch.py`, `chunk.py` | deny list, heading path | `search "encryption"` |
| 3 | `retrieval/search.py`, `bm25.py` | `rrf()`, `rerank()` | `grid` |
| 4 | `agents/answer.py` | prompt rules, `check_citations()` | `ask "..."` |
| 5 | `llm.py` | `structured()`, retries, throttle | read only |
| 6 | `graph/verify.py` | `decide()` routing table | `pytest tests/test_graph.py` |
| 7 | `graph/build.py` | nodes, edges, `interrupt()` | `run "..."` |
| 8 | `store/audit.py` | append-only, SHA-256 | `audit` |
| 9 | `evals/metrics.py`, `judge.py` | hit@k, MRR, kappa, judge prompt | `pytest tests/test_evals.py` |
| 10 | `telemetry.py` | span kinds | open `reports/traces/*.jsonl` |

## 5. Code review checklist (use for your own changes too)

- [ ] Does it do what the requirement ID says, and nothing extra?
- [ ] New settings live in `config.py` + `settings.yaml`, not hard-coded?
- [ ] External calls injected (testable with fakes)?
- [ ] Model outputs parsed into Pydantic models, with failure handled?
- [ ] Traced with a span?
- [ ] Tests for the pure logic; all tests, ruff and mypy pass?
- [ ] No secrets, `data/`, or CAIQ text staged?
- [ ] Decision worth an ADR?
- [ ] Build log updated?
