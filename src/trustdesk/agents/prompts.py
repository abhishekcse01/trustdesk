"""G6: prompts live in `agents/prompts/<id>.txt`; the id is the file name and the version tag.

To change a prompt, add a new file (`answer-v2.txt`) and bump the matching version constant, so
old eval reports still say which prompt produced them.
"""

from __future__ import annotations

from pathlib import Path

PROMPT_DIR = Path(__file__).parent / "prompts"


def load_prompt(prompt_id: str) -> str:
    """Return the text of `prompts/<prompt_id>.txt`; unknown ids list the ones that exist."""
    file = PROMPT_DIR / f"{prompt_id}.txt"
    if not file.is_file():
        known = ", ".join(sorted(p.stem for p in PROMPT_DIR.glob("*.txt")))
        raise FileNotFoundError(f"No prompt {prompt_id!r}. Available: {known}")
    return file.read_text(encoding="utf-8")
