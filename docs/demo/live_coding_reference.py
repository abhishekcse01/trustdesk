"""Reference solution for the live-coding task (roadmap 4A). PRACTICE MATERIAL.

Do not import this from src/. Rehearse by typing your own version into
src/trustdesk/questionnaire/xlsx.py, and peek here only when stuck.
Check it with: python -m uv run python -m pytest -q tests/test_questionnaire.py
"""

from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from trustdesk.questionnaire.xlsx import ColumnMapping, QuestionnaireError, QuestionRow


def _open(path: Path):  # type: ignore[no-untyped-def]
    """Validate the file, then open it read-only (values, not formulas)."""
    if path.suffix.lower() != ".xlsx":
        raise QuestionnaireError(f"expected an .xlsx file, got {path.suffix or 'no extension'}")
    if not path.exists():
        raise QuestionnaireError(f"file not found: {path}")
    try:
        return load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:  # corrupt or password-protected files
        raise QuestionnaireError(f"could not read {path.name}: {exc}") from exc


def load_questions(path: Path, mapping: ColumnMapping) -> list[QuestionRow]:
    wb = _open(path)
    try:
        if mapping.sheet not in wb.sheetnames:
            raise QuestionnaireError(
                f"sheet {mapping.sheet!r} not found; available: {', '.join(wb.sheetnames)}"
            )
        ws = wb[mapping.sheet]
        rows: list[QuestionRow] = []
        col = mapping.question_col.upper()
        for (cell,) in ws.iter_rows(
            min_row=mapping.header_row + 1, min_col=_index(col), max_col=_index(col)
        ):
            text = str(cell.value).strip() if cell.value is not None else ""
            if text:
                rows.append(QuestionRow(mapping.sheet, cell.row, text))
        return rows
    finally:
        wb.close()


def detect_columns(path: Path) -> ColumnMapping:
    wb = _open(path)
    try:
        for ws in wb.worksheets:
            header = next(ws.iter_rows(min_row=1, max_row=1, values_only=True), ())
            names = [str(v).strip().lower() if v is not None else "" for v in header]
            q = next((i for i, n in enumerate(names) if "question" in n), None)
            if q is None:
                continue
            a = next((i for i, n in enumerate(names) if "answer" in n or "response" in n), q + 1)
            return ColumnMapping(ws.title, get_column_letter(q + 1), get_column_letter(a + 1), 1)
        raise QuestionnaireError("no question column found; map the columns manually")
    finally:
        wb.close()


def _index(letter: str) -> int:
    from openpyxl.utils import column_index_from_string

    return int(column_index_from_string(letter))


# Edge-case test to add live (copy into tests/test_questionnaire.py):
#
# def test_missing_sheet_lists_available_sheets(tmp_path: Path) -> None:
#     from trustdesk.questionnaire.xlsx import QuestionnaireError, load_questions
#     path = make_sheet(tmp_path / "q.xlsx")
#     with pytest.raises(QuestionnaireError, match="available: Security, Instructions"):
#         load_questions(path, ColumnMapping("Nope", "C", "D"))
