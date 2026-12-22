from trustdesk.graph.nli import nli_support


class FakeNli:
    def __init__(self) -> None:
        self.seen: list[tuple[str, str]] = []

    def entailment(self, premise: str, hypothesis: str) -> float:
        self.seen.append((premise, hypothesis))
        return 0.87654


def test_nli_support_joins_cited_passages_and_rounds() -> None:
    fake = FakeNli()
    score = nli_support("We encrypt data.", ["Passage one.", "Passage two."], fake)  # type: ignore[arg-type]
    assert score == 0.8765
    assert fake.seen == [("Passage one.\n\nPassage two.", "We encrypt data.")]


def test_nli_support_is_zero_without_answer_or_citations() -> None:
    fake = FakeNli()
    assert nli_support("", ["x"], fake) == 0.0  # type: ignore[arg-type]
    assert nli_support("We encrypt data.", [], fake) == 0.0  # type: ignore[arg-type]
    assert fake.seen == []
