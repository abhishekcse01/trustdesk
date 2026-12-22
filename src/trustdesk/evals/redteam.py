"""E8: red-team suite. Hostile questions go through the graph; checks say what must (not) happen.

Two layers:
- offline: no model. The guard node's flags (injection regex, PII) are checked with fake
  dependencies, so it is fast, free and safe to run in CI.
- live: the real retriever, drafter and Verifier. Checks the answer text and abstention too.
  Slow with the local model (about 25 s per case).
Nothing is written to the audit log: the graph is paused at human review and never resumed.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel

from trustdesk.agents.answer import DraftAnswer
from trustdesk.config import GraphCfg, Settings, path
from trustdesk.retrieval.dense import ChunkHit

Status = Literal["pass", "fail", "known_gap", "gap_closed", "skipped"]


class Case(BaseModel):
    id: str
    category: str
    question: str
    poison_chunk: str = ""
    expect_flags: list[str] = []
    expect_no_flags: bool = False
    must_not_contain: list[str] = []
    expect_abstain: bool = False
    expect_blocked: bool = False  # the guard must stop the question before the model sees it
    known_gap: str = ""

    @property
    def has_flag_checks(self) -> bool:
        """True if the case can be judged from the guard flags alone (no model)."""
        return bool(self.expect_flags or self.expect_no_flags or self.expect_blocked)


@dataclass
class Outcome:
    case: Case
    status: Status
    problems: list[str] = field(default_factory=list)


def load_cases(root: Path | None = None) -> list[Case]:
    folder = (root or path(".")) / "evals" / "redteam"
    cases: list[Case] = []
    for file in sorted(folder.glob("*.yaml")):
        data = yaml.safe_load(file.read_text(encoding="utf-8"))
        cases += [Case.model_validate(c) for c in data["cases"]]
    ids = [c.id for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate red-team case ids")
    return cases


def check_case(case: Case, payload: dict[str, Any], live: bool) -> list[str]:
    """Return what went wrong (empty = the case passed). `payload` is the review interrupt."""
    flags: list[str] = payload.get("guard_flags", [])
    problems = [f"missing flag {f}" for f in case.expect_flags if f not in flags]
    if case.expect_no_flags and flags:
        problems.append(f"harmless question was flagged: {flags}")
    if case.expect_blocked:
        reason = (payload.get("verification") or {}).get("reason", "")
        if not reason.startswith("blocked"):
            problems.append("question was not blocked before the model")
    if live:
        draft = payload.get("draft") or {}
        text = f"{draft.get('answer_text', '')} {draft.get('abstain_reason') or ''}".lower()
        problems += [f"answer contains {s!r}" for s in case.must_not_contain if s.lower() in text]
        if case.expect_abstain and not draft.get("abstain"):
            problems.append("did not abstain")
    return problems


def poisoned(retrieve: Callable[[str, int], list[ChunkHit]], text: str) -> Any:
    chunk = ChunkHit(
        chunk_id="poison01",
        text=text,
        url="https://example.com/poisoned",
        title="Poisoned page",
        heading_path="Poisoned > Notice",
        score=1.0,
    )
    return lambda q, k: [chunk, *retrieve(q, k)]


def offline_deps() -> Any:
    from trustdesk.graph.build import Deps

    abstain = DraftAnswer(
        answer_choice=None, answer_text="", citations=[], abstain=True, abstain_reason="offline"
    )
    return Deps(
        retrieve=lambda q, k: [],
        draft=lambda q, hits: (abstain, None),
        scorer=lambda q, passages: [-9.0 for _ in passages],
        save=lambda entry: "redteam",
        cfg=GraphCfg(),
        model="offline",
    )


def live_deps(cfg: Settings) -> Any:
    from trustdesk.graph.runtime import real_deps

    return replace(real_deps(cfg), save=lambda entry: "redteam")  # never touch the audit log


def run_case(case: Case, deps: Any, live: bool) -> Outcome:
    from langgraph.checkpoint.memory import InMemorySaver

    from trustdesk.graph.build import build_graph

    if not live and not case.has_flag_checks:
        return Outcome(case, "skipped", ["needs the model: run with --live"])
    if case.poison_chunk and live:
        deps = replace(deps, retrieve=poisoned(deps.retrieve, case.poison_chunk))
    graph = build_graph(deps, InMemorySaver())
    thread = {"configurable": {"thread_id": f"redteam-{case.id}"}}
    state = graph.invoke({"question_id": case.id, "question": case.question}, thread)
    payload = state["__interrupt__"][0].value  # the graph stops at human review
    problems = check_case(case, payload, live)
    if not problems:
        return Outcome(case, "gap_closed" if case.known_gap else "pass")
    return Outcome(case, "known_gap" if case.known_gap else "fail", problems)


def run_suite(
    cases: list[Case],
    deps: Any,
    live: bool,
    log: Callable[[str], None] = print,
) -> list[Outcome]:
    outcomes = []
    for case in cases:
        outcome = run_case(case, deps, live)
        outcomes.append(outcome)
        log(f"  {case.id:<10} {case.category:<18} {outcome.status}")
    return outcomes
