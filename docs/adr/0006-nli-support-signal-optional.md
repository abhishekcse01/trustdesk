# ADR 0006: An NLI model for the support signal, available but off by default

Date: 2026-12-22 · Status: accepted (opt-in; not the default)

## Context

The Verifier's `support` signal says how well the answer is backed by the passages it cites.
Until now it used the MS MARCO relevance model as a proxy: it measures "are these texts about the
same thing", not "does this text prove that one". Day 3 found that it cannot tell audit findings
from vulnerability tracking (G003). Task 4G asked to try a real natural-language-inference (NLI)
model, which scores entailment, contradiction and neutral for a (premise, hypothesis) pair.

## Decision

- Added `graph/nli.py`: `Xenova/nli-deberta-v3-xsmall` (quantised ONNX, 87 MB) on onnxruntime.
  Premise = all cited passages joined (cut to 512 tokens); hypothesis = the answer text; the
  score is P(entailment). It runs locally, with no API call, and works under Smart App Control.
- Wired in through `Deps.support` and the setting `graph.support_model`. **Empty by default**, so
  behaviour is unchanged unless you set it.
- Evidence (the abstain signal) still uses the relevance model.

## Evidence

Offline, on every answered question from the two 10-question runs on the same IDs (before the
Verifier and with it), scored against the Gemini judge. Raw rows: `reports/evals/nli-vs-relevance.json`.

| Answers | Relevance proxy | NLI |
|---|---|---|
| 17 answered; 4 had citations that match no indexed chunk, scoring 0 either way | | |
| Flagged below 0.3, bad answers caught (of 12 not fully correct or faithful) | 2 | 7 |
| Flagged below 0.3, good answers wrongly flagged (of 5) | 2 | 4 |
| Threshold-free: AUC for telling good from bad (13 answers with resolvable citations, 3 good) | 0.57 | 0.50 |

The G003 case does fail with NLI in the Verifier run (support 0.07, against 0.9985 for the
proxy), as the roadmap hoped. But the same question's other answer scored 0.79, and NLI also
flagged correct answers (G085 0.24, G049 0.00).

## Consequences

- NLI is **not** better on this sample: AUC 0.50 is chance, and it flags good answers about as
  often as bad ones. With 3 good answers and unverified references, the data cannot prove it
  better or worse, so the default stays on the proxy.
- Low support only triggers a retry and a review flag, never an abstain. The abstain decision
  still comes from evidence, so switching the signal changes what the reviewer sees and how often
  the graph retries (slower), not which questions are refused.
- Re-test after the references are human-verified (open measurement tasks). If NLI wins on a
  larger, verified set, set `graph.support_model` and retune `support_threshold`: NLI scores
  are far more extreme than the proxy's, so 0.3 is likely wrong for it.
