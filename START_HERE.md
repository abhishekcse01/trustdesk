# Start here

You own TrustDesk now. This page gets you from zero to "I understand every part" in about an
hour, in VS Code. Read top to bottom.

---

> **New to AI concepts?** Start with [docs/LEARN_FROM_ZERO.md](docs/LEARN_FROM_ZERO.md)
> instead. It assumes only basic Python and comes with 7 runnable practice scripts in `learn/`
> and a 10-day plan.

## 1. What TrustDesk is (2 minutes)

Before a B2B deal closes, the buyer sends a **security questionnaire**: 100–300 questions like
"Is customer data encrypted at rest?". People answer them by hand from policy documents.

**TrustDesk drafts those answers from the company's own policies**, with three rules:
1. Every answer **cites the exact policy sentence** it is based on.
2. If the policies don't cover a question, it says **"Needs human input"** instead of guessing.
3. **Nothing is final until a human approves it**, and every decision is logged.

The demo corpus is GitLab's public security handbook (150 pages, 1,674 chunks).

---

## 2. Open it in VS Code (5 minutes)

```bash
code C:\Users\abhis\Downloads\jobagent\trustdesk
```

1. Accept **"Install recommended extensions"** (Python, Ruff, Mermaid preview, Rainbow CSV).
2. Bottom-right, check the interpreter is `.venv` (`Ctrl+Shift+P` → *Python: Select Interpreter*).
3. `Ctrl+Shift+B` runs **Check all** (format, lint, types, tests). Expect `34 passed, 5 skipped`.
4. Testing panel (flask icon) shows every test; click ▶ to run one.
5. `Terminal → Run Task…` has ready-made demo commands (search, run, audit, start Ollama).
6. Run and Debug (`Ctrl+Shift+D`) has debug configs: put a breakpoint in
   `src/trustdesk/graph/verify.py` → `decide()` and run **Debug: graph tests**.

> `.env` (your Gemini key) is hidden in the explorer on purpose. Never open it while screen
> sharing.

---

## 3. The whole system in one picture

```mermaid
flowchart LR
    A[Policy pages] -->|fetch + chunk| B[(ChromaDB + BM25)]
    Q[Question] --> G1[guard]
    G1 --> G2[retrieve<br/>hybrid + rerank]
    B --> G2
    G2 --> G3[draft<br/>Qwen3 4B, JSON]
    G3 --> G4{verify}
    G4 -->|weak support| G2
    G4 -->|no evidence| AB[abstain]
    G4 -->|supported| HR[human review<br/>interrupt]
    AB --> HR
    HR -->|approve / edit / reject| S[(audit log)]
```

Then open [docs/DEVELOPER_GUIDE.md](docs/DEVELOPER_GUIDE.md) for the detailed diagrams (preview:
`Ctrl+Shift+V`).

---

## 4. See it work (10 minutes)

Start Ollama first (Run Task → **Start Ollama (iGPU)**), then:

| Run Task | What you'll see |
| --- | --- |
| Demo: search | Top 5 policy chunks with scores and URLs |
| Demo: run question through the workflow | Draft answer, citation, verifier scores, then it **asks you** approve / edit / reject |
| (pick "laptop brand") | Abstains: "Needs human input" (evidence ≈ 0.00) |
| Demo: audit log | Your decision recorded with time and reviewer |

---

## 5. Read the code (40 minutes)

**Best path:** [docs/WALKTHROUGH.md](docs/WALKTHROUGH.md) follows one question through every
line of code, with links, "Try it" exercises and a self-check quiz.
(Shorter alternative: the 10-step path in [docs/REVIEW_GUIDE.md](docs/REVIEW_GUIDE.md#4-code-reading-path-about-2-hours).)
The five files that matter most:

| File | One-line summary |
| --- | --- |
| `src/trustdesk/retrieval/search.py` | dense + keyword search, fused (RRF), reranked |
| `src/trustdesk/agents/answer.py` | the prompt, the answer schema, the citation checker |
| `src/trustdesk/graph/build.py` | the workflow: nodes, routes, human pause |
| `src/trustdesk/graph/verify.py` | when to answer, retry or abstain |
| `src/trustdesk/evals/metrics.py` | how quality is measured |

---

## 6. Glossary (the words you'll be asked about)

| Term | Plain meaning in this project |
| --- | --- |
| **RAG** | Retrieve relevant policy text first, then let the model answer only from it |
| **Chunk** | ~300-token piece of a policy page, keeps its heading path for citations |
| **Embedding** | A vector for text; similar meaning → nearby vectors (bge-small, on CPU) |
| **Dense search** | Find chunks by embedding similarity (ChromaDB) |
| **BM25** | Classic keyword search; catches exact terms like "TLS 1.2" |
| **RRF** | Reciprocal rank fusion: merge two ranked lists by ranks, not scores |
| **Reranker / cross-encoder** | Small model that reads question + chunk together to reorder candidates |
| **Structured output** | Model must reply in a JSON schema, validated by Pydantic |
| **Abstain** | Refuse to answer and ask a human, when evidence is weak |
| **Verifier** | Graph step that scores evidence, citations and support, then routes |
| **LangGraph** | Library for stateful agent workflows: nodes, edges, checkpoints |
| **interrupt()** | Pause the workflow until a human sends a decision |
| **Checkpointer** | Saves workflow state (SQLite) so a paused review survives a restart |
| **Golden set** | 100 test questions with reference answers |
| **LLM-as-judge** | A stronger model (Gemini) grades answers against references |
| **Faithfulness** | Share of answer claims supported by the retrieved text |
| **hit@3 / MRR** | Was a correct page in the top 3? How high was the first correct page? |
| **Cohen's kappa** | Agreement between judge and human, adjusted for chance |
| **Calibration** | Choosing the abstain threshold from measured data |
| **OpenTelemetry trace** | Timed record of each step (retrieve, draft) for debugging |
| **ADR** | Architecture decision record: one page explaining a "why" |
| **Smart App Control** | Windows feature that blocks some compiled libraries on this laptop |

---

## 7. Where things are

| You want… | Go to |
| --- | --- |
| The plan and requirements | https://claude.ai/artifact/EHk26QLd69ek2ciwzUrN5M |
| Interactive architecture + daily log | https://claude.ai/artifact/J9jzu6bcA2yayhfQ67JAge |
| What to build next | [docs/ROADMAP.md](docs/ROADMAP.md) |
| Your labelling tasks | [docs/REVIEW_GUIDE.md](docs/REVIEW_GUIDE.md) |
| Why decisions were made | [docs/adr/](docs/adr/) |
| What happened each day | [docs/BUILD_LOG.md](docs/BUILD_LOG.md) |
| Results | [reports/](reports/) |
| **Mercor demo prep** | [docs/demo/DEMO_SCRIPT.md](docs/demo/DEMO_SCRIPT.md), [INTERVIEW_QA.md](docs/demo/INTERVIEW_QA.md) |
| **Demo playbook with timer** | https://claude.ai/artifact/7nvSCnuCZECd21qCZ8LYPD (source: `docs/demo/demo-playbook.html`) |
| Sample questionnaire | `python -m uv run python scripts/make_sample_questionnaire.py` → `data/samples/` |

---

## 8. Numbers to remember

| Fact | Value |
| --- | --- |
| Corpus | 150 pages → 1,674 chunks |
| Baseline correctness (50 questions, judge) | 73% |
| Faithfulness / citation accuracy | 77% / 70% |
| Verifier threshold | 0.3 → catches 68% of unanswerable, wrongly declines 7.6% |
| Evidence median answerable vs unanswerable | 0.985 vs 0.036 |
| Speed | ~25 s per question on this laptop (no GPU), reranker ~1.8 s |
| Tests | 34 passing |
| Gemini calls used in total | ~180 (free tier) |
