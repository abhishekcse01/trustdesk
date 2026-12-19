"""Tests for roadmap tasks 4A-4C. Remove a skip marker once you implement its function."""

from pathlib import Path

from trustdesk.questionnaire.xlsx import ColumnMapping, QuestionRow


def make_sheet(path: Path) -> Path:
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "Security"
    ws.append(["ID", "Domain", "Question", "Answer"])
    ws.append(["1", "CEK", "Is customer data encrypted at rest?", None])
    ws.append([None, None, None, None])  # blank row
    ws.append(["2", "IAM", "Is MFA required for employees?", None])
    wb.create_sheet("Instructions").append(["Fill in column D"])
    wb.save(path)
    return path


def test_detect_columns(tmp_path: Path) -> None:
    from trustdesk.questionnaire.xlsx import detect_columns

    m = detect_columns(make_sheet(tmp_path / "q.xlsx"))
    assert m == ColumnMapping(sheet="Security", question_col="C", answer_col="D", header_row=1)


def test_detect_columns_falls_back_to_longest_text(tmp_path: Path) -> None:
    from openpyxl import Workbook

    from trustdesk.questionnaire.xlsx import detect_columns

    wb = Workbook()
    ws = wb.active
    ws.title = "Security"
    ws.append(["ID", "Item", "Reply"])
    ws.append(["1", "Is customer data encrypted at rest?", None])
    wb.save(tmp_path / "q.xlsx")

    m = detect_columns(tmp_path / "q.xlsx")
    assert m == ColumnMapping(sheet="Security", question_col="B", answer_col="C", header_row=1)


def test_load_questions_skips_header_and_blanks(tmp_path: Path) -> None:
    from trustdesk.questionnaire.xlsx import load_questions

    rows = load_questions(make_sheet(tmp_path / "q.xlsx"), ColumnMapping("Security", "C", "D"))
    assert rows == [
        QuestionRow("Security", 2, "Is customer data encrypted at rest?"),
        QuestionRow("Security", 4, "Is MFA required for employees?"),
    ]


def test_write_answers_only_touches_answer_cells(tmp_path: Path) -> None:
    from openpyxl import load_workbook

    from trustdesk.questionnaire.xlsx import write_answers

    src = make_sheet(tmp_path / "q.xlsx")
    out = write_answers(
        src,
        tmp_path / "out.xlsx",
        ColumnMapping("Security", "C", "D"),
        {2: "Yes, AES-256 at rest."},
    )
    ws = load_workbook(out)["Security"]
    assert ws["D2"].value == "Yes, AES-256 at rest."
    assert ws["D4"].value is None
    assert ws["C2"].value == "Is customer data encrypted at rest?"


def test_write_answers_stores_formula_like_text_as_text(tmp_path: Path) -> None:
    from openpyxl import load_workbook

    from trustdesk.questionnaire.xlsx import write_answers

    text = '=HYPERLINK("https://example.com", "Yes")'
    src = make_sheet(tmp_path / "q.xlsx")
    out = write_answers(src, tmp_path / "out.xlsx", ColumnMapping("Security", "C", "D"), {2: text})
    cell = load_workbook(out)["Security"]["D2"]
    assert cell.data_type == "s" and cell.value == text  # "f" would mean a live formula


def test_questionnaire_run_queues_and_resumes() -> None:
    from langgraph.checkpoint.memory import InMemorySaver

    from tests.test_graph import GOOD, make_deps
    from trustdesk.graph.build import build_graph
    from trustdesk.graph.questionnaire import resume, start

    saved: list[dict] = []
    graph = build_graph(make_deps(3.0, GOOD, saved), InMemorySaver())
    rows = [QuestionRow("S", r, f"Question {r}?") for r in (2, 3, 4)]
    run = start(graph, "qn1", rows)
    assert len(run.pending) == 3 and not saved
    for p in list(run.pending):
        resume(graph, run, p.thread_id, {"decision": "approve", "reviewer": "me"})
    assert len(saved) == 3 and not run.pending
