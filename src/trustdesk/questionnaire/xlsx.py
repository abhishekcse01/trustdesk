"""Read questions from a questionnaire spreadsheet and write approved answers back.

Roadmap tasks 4A (F4) and 4C (F8). Stubs: implement each function, then remove the skip marker
in tests/test_questionnaire.py. Needs `python -m uv add openpyxl`; import it inside the
functions so the rest of TrustDesk works without it.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


class QuestionnaireError(ValueError):
    """A problem with the uploaded questionnaire that the user can fix (bad file, sheet, column)."""


@dataclass(frozen=True)
class ColumnMapping:
    sheet: str
    question_col: str  # column letter, e.g. "C"
    answer_col: str  # column letter where approved answers are written
    header_row: int = 1  # first row with headers; data starts below it


@dataclass(frozen=True)
class QuestionRow:
    sheet: str
    row: int  # 1-based spreadsheet row
    text: str


def detect_columns(path: Path) -> ColumnMapping:
    """Guess the sheet, question column and answer column.

    Suggested approach:
      1. For each sheet, look at the header row for a cell containing "question".
      2. Otherwise pick the column with the longest average text in the first 50 rows.
      3. Answer column: a header containing "answer" or "response", else the next empty column.
    """
    raise NotImplementedError("Roadmap 4A: implement detect_columns")


def load_questions(path: Path, mapping: ColumnMapping) -> list[QuestionRow]:
    """Return one QuestionRow per non-empty question cell below the header row."""
    raise NotImplementedError("Roadmap 4A: implement load_questions")


def write_answers(src: Path, dest: Path, mapping: ColumnMapping, answers: dict[int, str]) -> Path:
    """Copy src to dest and write answers[row] into the answer column.

    Only approved answers should be passed in. Do not change any other cell or the layout.
    """
    raise NotImplementedError("Roadmap 4C: implement write_answers")
