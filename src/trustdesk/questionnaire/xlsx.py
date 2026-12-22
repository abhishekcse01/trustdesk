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
    from openpyxl import load_workbook
    from openpyxl.utils import get_column_letter

    wb = load_workbook(path, read_only=True)
    try:
        for name in wb.sheetnames:
            headers = [
                str(cell).strip().lower() if cell is not None else ""
                for cell in next(wb[name].iter_rows(min_row=1, max_row=1, values_only=True), ())
            ]
            question_idx = next((i for i, h in enumerate(headers) if "question" in h), None)
            if question_idx is None:
                continue
            answer_idx = next(
                (i for i, h in enumerate(headers) if "answer" in h or "response" in h),
                question_idx + 1,
            )
            return ColumnMapping(
                sheet=name,
                question_col=get_column_letter(question_idx + 1),
                answer_col=get_column_letter(answer_idx + 1),
                header_row=1,
            )
        # Fallback: no "question" header anywhere, so pick the column with the longest text.
        best_length = 0.0
        best: ColumnMapping | None = None
        for name in wb.sheetnames:
            rows = list(wb[name].iter_rows(min_row=1, max_row=51, values_only=True))
            if not rows:
                continue
            headers = [str(cell).lower() if cell is not None else "" for cell in rows[0]]
            for i, header in enumerate(headers):
                if "answer" in header or "response" in header:
                    continue
                texts = [str(r[i]).strip() for r in rows[1:] if isinstance(r[i], str)]
                texts = [t for t in texts if t]
                if not texts:
                    continue
                length = sum(len(t) for t in texts) / len(texts)
                if length > best_length:
                    answer_idx = next(
                        (j for j, h in enumerate(headers) if "answer" in h or "response" in h),
                        i + 1,
                    )
                    best_length = length
                    best = ColumnMapping(
                        name, get_column_letter(i + 1), get_column_letter(answer_idx + 1)
                    )
        if best is None:
            raise QuestionnaireError(f"No question column found in sheets: {wb.sheetnames}")
        return best
    finally:
        wb.close()


def load_questions(path: Path, mapping: ColumnMapping) -> list[QuestionRow]:
    """Return one QuestionRow per non-empty question cell below the header row."""
    from openpyxl import load_workbook
    from openpyxl.utils import column_index_from_string

    wb = load_workbook(path, read_only=True)
    try:
        if mapping.sheet not in wb.sheetnames:
            raise QuestionnaireError(
                f"Sheet '{mapping.sheet}' not found. Available sheets: {wb.sheetnames}"
            )
        ws = wb[mapping.sheet]
        col = column_index_from_string(mapping.question_col)

        questions: list[QuestionRow] = []
        for row in range(mapping.header_row + 1, ws.max_row + 1):
            value = ws.cell(row=row, column=col).value
            if value is None:
                continue
            text = str(value).strip()
            if text:
                questions.append(QuestionRow(mapping.sheet, row, text))
        return questions
    finally:
        wb.close()


def write_answers(src: Path, dest: Path, mapping: ColumnMapping, answers: dict[int, str]) -> Path:
    """Copy src to dest and write answers[row] into the answer column.

    Only approved answers should be passed in. Do not change any other cell or the layout.
    """
    import shutil

    from openpyxl import load_workbook

    shutil.copyfile(src, dest)
    wb = load_workbook(dest)
    try:
        if mapping.sheet not in wb.sheetnames:
            raise QuestionnaireError(
                f"Sheet '{mapping.sheet}' not found. Available sheets: {wb.sheetnames}"
            )
        ws = wb[mapping.sheet]
        for row, text in answers.items():
            cell = ws[f"{mapping.answer_col}{row}"]
            cell.value = text
            cell.data_type = "s"  # plain text, so a leading "=" is never run as a formula
        wb.save(dest)
    finally:
        wb.close()
    return dest
