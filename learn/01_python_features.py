"""Lesson 1: Python features this project uses that beginners often haven't seen.

Run:  python -m uv run python learn/01_python_features.py
Every section prints something. Read each section's code alongside its output.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal, TypedDict

from pydantic import BaseModel, ValidationError

print("\n=== 1. Type hints: labels that say what a variable should hold ===")


def add(a: int, b: int) -> int:  # "a and b are ints; returns an int"
    return a + b


print("add(2, 3) =", add(2, 3))
print("Python does NOT enforce type hints when the code runs. mypy checks them beforehand.")

print("\n=== 2. dataclass: a class that writes __init__ for you ===")


@dataclass
class Point:
    x: int
    y: int = 0  # default value


print(Point(3), "-> no __init__ written by hand. Deps in graph/build.py is a dataclass.")

print("\n=== 3. TypedDict: a dict whose keys have known types ===")


class State(TypedDict, total=False):  # total=False: every key is optional
    question: str
    attempts: int


s: State = {"question": "Is data encrypted?"}
s["attempts"] = 1
print(s, "-> QuestionState in graph/state.py is exactly this")

print("\n=== 4. Pydantic: a dataclass that VALIDATES data ===")


class Answer(BaseModel):
    choice: Literal["Yes", "No"] | None  # only "Yes", "No" or None allowed
    text: str


print(Answer(choice="Yes", text="We encrypt."))
try:
    Answer(choice="Maybe", text="hmm")  # type: ignore[arg-type]  # invalid on purpose
except ValidationError as e:
    print("Rejected bad data:", str(e).splitlines()[0])
print("From JSON:", Answer.model_validate_json('{"choice":"No","text":"x"}'))
print("To dict:", Answer(choice="No", text="x").model_dump())
print("-> DraftAnswer in agents/answer.py checks the LLM's JSON this way")

print("\n=== 5. Functions inside functions (closures) ===")


def make_greeter(name: str):  # type: ignore[no-untyped-def]
    def greet() -> str:  # the inner function 'remembers' name
        return f"hello {name}"

    return greet


print(
    make_greeter("reviewer")(),
    "-> build_graph() defines its nodes like this, so they can use 'deps'",
)

print("\n=== 6. lambda: a one-line function without a name ===")
square = lambda n: n * n  # noqa: E731
print("square(4) =", square(4), "-> the tests pass lambdas as fake models")

print("\n=== 7. Decorators: @something wraps a function ===")


@lru_cache(maxsize=1)  # remember the result, so the second call is instant
def load_big_model() -> str:
    print("   (loading model... only happens once)")
    return "model"


load_big_model()
load_big_model()
print("-> _cross_encoder() in retrieval/search.py loads the reranker only once")
print("   @app.command() in cli.py is also a decorator: it registers a CLI command")

print("\n=== 8. Context managers: 'with' does setup and guaranteed cleanup ===")


@contextmanager
def timer(name: str) -> Iterator[None]:
    print(f"   start {name}")
    yield
    print(f"   end {name}")


with timer("retrieve"):
    print("   ...work...")
print("-> span(...) in telemetry.py works like this to time each step")

print("\n=== 9. zip, sorted with key, comprehensions ===")
ids = ["c1", "c2", "c3"]
scores = [0.2, 0.9, 0.5]
ranked = sorted(zip(ids, scores, strict=True), key=lambda pair: pair[1], reverse=True)
print("ranked:", ranked, "-> rerank() in retrieval/search.py works this way")
print("dict comprehension:", {i: sc for i, sc in ranked})

print("\n=== 10. Merging dicts with | and |= ===")
update = {"route": "retry"}
update |= {"attempts": "1"}
print(update, "-> used in the verify node in graph/build.py")

print("\n=== 11. Hashing: a fingerprint of data ===")
print(hashlib.sha256(b"approved").hexdigest()[:16], "...")
print(hashlib.sha256(b"approvee").hexdigest()[:16], "... (one letter changed, totally different)")
print("-> store/audit.py hashes each row, so tampering can be detected")
