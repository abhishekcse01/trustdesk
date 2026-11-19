"""Create a small sample questionnaire for demos: data/samples/sample-questionnaire.xlsx.

Questions are written for this project (no CAIQ text). Usage:
    python -m uv run python scripts/make_sample_questionnaire.py
"""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

QUESTIONS = [
    ("CEK-01", "Cryptography", "Is customer data encrypted at rest?"),
    ("CEK-02", "Cryptography", "Which TLS versions do you allow for data in transit?"),
    ("IAM-01", "Identity", "Is multi-factor authentication required for employees?"),
    ("IAM-02", "Identity", "How often are user access rights reviewed?"),
    ("TVM-01", "Vulnerabilities", "Do you perform penetration tests, and how often?"),
    ("SEF-01", "Incidents", "Do you have a documented incident response process?"),
    ("CCC-01", "Change", "Do changes to production require review and approval?"),
    ("UEM-01", "Endpoints", "What brand and model of laptop is issued to engineers?"),
]


def main(out: Path = Path("data/samples/sample-questionnaire.xlsx")) -> Path:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Security Questionnaire"
    ws.append(["Ref", "Domain", "Question", "Answer", "Comments"])
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for i, row in enumerate(QUESTIONS):
        ws.append(list(row))
        if i == 3:
            ws.append([])  # a blank row, as real questionnaires have
    ws.column_dimensions["C"].width = 70
    ws.column_dimensions["D"].width = 60
    wb.create_sheet("Instructions").append(["Answer every question in column D."])
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    print(f"wrote {out} ({len(QUESTIONS)} questions)")
    return out


if __name__ == "__main__":
    main()
