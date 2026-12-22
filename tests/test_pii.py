"""Tests for the regex PII and secret finder and its guard flags (phase 5, G3/G4)."""

import pytest

from trustdesk.graph.pii import find_pii


@pytest.mark.parametrize(
    ("text", "kinds"),
    [
        ("Is customer data encrypted at rest with AES-256?", []),
        ("Do you allow TLS 1.2 and 1.3? We rotate keys every 90 days since 2021.", []),
        ("Email jane.doe@example.com for details", ["email"]),
        ("Call +46 70 123 45 67 or (555) 123-4567", ["phone"]),
        ("Card 4111 1111 1111 1111 on file", ["card_number"]),
        ("Not a card: 1234 5678 9012 3456", []),  # fails Luhn, too long for a phone
        # Numbers found in the crawled policies that must not count as phones (false positives
        # seen with the first, looser pattern):
        ("See CVE-2021-39933 and host 52.217.109.44", []),
        ("ISBN 978-0321718334, ticket 360001975872", []),
        ("key AKIAABCDEFGHIJKLMNOP leaked", ["secret"]),
        ("token glpat-abcdefghijklmnopqrstu", ["secret"]),
        ("-----BEGIN RSA PRIVATE KEY-----", ["secret"]),
    ],
)
def test_find_pii(text: str, kinds: list[str]) -> None:
    assert find_pii(text) == kinds


def test_guard_flags_pii_in_question_and_in_draft() -> None:
    from langgraph.checkpoint.memory import InMemorySaver

    from tests.test_graph import GOOD, make_deps
    from trustdesk.graph.build import build_graph

    leaky = GOOD.model_copy(update={"answer_text": "Ask security@example.com. " + GOOD.answer_text})
    graph = build_graph(make_deps(3.0, leaky, []), InMemorySaver())
    question = "Is data encrypted? Reply to me at bob@example.org"
    state = graph.invoke(
        {"question_id": "Q1", "question": question}, {"configurable": {"thread_id": "t1"}}
    )
    flags = state["__interrupt__"][0].value["guard_flags"]
    assert flags == ["pii_in_question:email", "pii_in_draft:email"]
