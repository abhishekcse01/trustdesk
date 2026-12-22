"""4F: answer eval questions through the phase 4 graph, so the judge scores the Verifier."""

from __future__ import annotations

import time
from typing import Any

from langgraph.types import Command

from trustdesk.agents.answer import AnswerResult, CitationCheck, DraftAnswer
from trustdesk.retrieval.dense import ChunkHit


def state_to_result(
    question: str, state: dict[str, Any], model: str, seconds: float
) -> AnswerResult:
    """Turn a finished graph state into the same `AnswerResult` the plain `answer()` returns.

    The graph stores plain dicts (so it can be checkpointed); the judge expects typed models.
    If the Verifier abstained, `state["draft"]` is already the abstain draft it wrote.
    """
    draft = state.get("draft")
    return AnswerResult(
        question=question,
        draft=DraftAnswer.model_validate(draft) if draft else None,
        error=state.get("draft_error"),
        checks=[CitationCheck.model_validate(c) for c in state.get("checks", [])],
        hits=[ChunkHit.model_validate(h) for h in state.get("hits", [])],
        model=model,
        seconds=seconds,
        trace_id=state.get("trace_id", ""),
    )


def answer_via_graph(question: str, qid: str, graph: Any, model: str) -> AnswerResult:
    """Run one question through the graph with no human: auto-approve at the review pause.

    `qid` becomes the LangGraph `thread_id`, so it must be unique per run (the checkpointer
    remembers every thread it has seen).
    """
    thread = {"configurable": {"thread_id": qid}}
    start = time.perf_counter()
    state = graph.invoke({"question_id": qid, "question": question}, thread)
    if "__interrupt__" in state:  # the graph paused at human_review
        approve = {"decision": "approve", "text": "", "reviewer": "eval"}
        state = graph.invoke(Command(resume=approve), thread)
    return state_to_result(question, state, model, time.perf_counter() - start)
