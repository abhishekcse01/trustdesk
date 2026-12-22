from pathlib import Path

import pytest

from trustdesk.agents.answer import PROMPT_VERSION, SYSTEM_PROMPT
from trustdesk.agents.prompts import PROMPT_DIR, load_prompt
from trustdesk.evals.golden import REFERENCE_PROMPT, REFERENCE_VERSION
from trustdesk.evals.judge import JUDGE_PROMPT, JUDGE_VERSION


def test_prompts_load_from_files_by_version_id() -> None:
    assert load_prompt(PROMPT_VERSION) == SYSTEM_PROMPT
    assert load_prompt(JUDGE_VERSION) == JUDGE_PROMPT
    assert load_prompt(REFERENCE_VERSION) == REFERENCE_PROMPT
    assert "CONTEXT" in SYSTEM_PROMPT and "abstain" in SYSTEM_PROMPT


def test_every_prompt_file_is_nonempty() -> None:
    files = sorted(Path(PROMPT_DIR).glob("*.txt"))
    assert len(files) >= 3
    assert all(f.read_text(encoding="utf-8").strip() for f in files)


def test_unknown_prompt_lists_available_ids() -> None:
    with pytest.raises(FileNotFoundError, match="answer-v1"):
        load_prompt("nope")
