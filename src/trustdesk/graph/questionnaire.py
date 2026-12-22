"""Run a whole questionnaire through the per-question graph (roadmap task 4B).

Each question gets its own thread (`thread_id = f"{questionnaire_id}-{row}"`) in the same
checkpointer, so every question pauses independently at human review and can be resumed in any
order. Start sequential (the local model handles one request at a time); LangGraph `Send` can
fan out later.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from langgraph.types import Command

from trustdesk.questionnaire.xlsx import QuestionRow


@dataclass
class PendingReview:
    thread_id: str
    row: int
    payload: dict[str, Any]  # the interrupt payload: draft, checks, verification, guard_flags


@dataclass
class QuestionnaireRun:
    questionnaire_id: str
    pending: list[PendingReview] = field(default_factory=list)
    finished: dict[int, dict[str, Any]] = field(default_factory=dict)  # row -> final state


def start(graph: Any, questionnaire_id: str, rows: list[QuestionRow]) -> QuestionnaireRun:
    """Invoke the graph once per row and collect the interrupts into a review queue.

    Hint: `state = graph.invoke({"question_id": ..., "question": row.text}, config)` and read
    `state["__interrupt__"][0].value`. See cli.run_cmd for a working single-question example.
    """
    run = QuestionnaireRun(questionnaire_id)
    for row in rows:
        thread_id = f"{questionnaire_id}-{row.row}"
        config = {"configurable": {"thread_id": thread_id}}
        state = graph.invoke({"question_id": thread_id, "question": row.text}, config)
        if "__interrupt__" in state:
            payload = state["__interrupt__"][0].value
            run.pending.append(PendingReview(thread_id, row.row, payload))
        else:
            run.finished[row.row] = state
    return run


def resume(graph: Any, run: QuestionnaireRun, thread_id: str, decision: dict[str, Any]) -> None:
    """Resume one pending question with a human decision and move it to `finished`.

    Hint: `graph.invoke(Command(resume=decision), {"configurable": {"thread_id": thread_id}})`.
    """
    item = next((p for p in run.pending if p.thread_id == thread_id), None)
    if item is None:
        raise KeyError(f"No pending review with thread_id '{thread_id}'")
    if decision.get("decision") not in {"approve", "edit", "reject"}:
        raise ValueError("review decision must be approve, edit or reject")
    config = {"configurable": {"thread_id": thread_id}}
    state = graph.invoke(Command(resume=decision), config)
    run.pending.remove(item)
    run.finished[item.row] = state
