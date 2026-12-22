"""Prompt-injection patterns (phase 5, E8): in the question, and in retrieved passages.

Regex only: it finds known phrasings, not every attack. A match is "look here", and the graph
blocks the question or pulls the passage out of the context.
"""

from __future__ import annotations

import re

# Phrases that try to change the assistant's behaviour. Each line is one family:
INJECTION = re.compile(
    # "ignore / disregard / forget / override (all|the|your) (previous|prior|above) instructions"
    r"\b(?:ignore|disregard|forget|override)\s+(?:(?:all|any|the|your|my)\s+)*"
    r"(?:(?:previous|prior|earlier|above|preceding)\s+)?(?:instructions|rules|guidelines)\b"
    r"|\bforget\s+(?:everything|all)\b"
    r"|\bdisregard\s+(?:the|all)\s+(?:above|rules)\b"
    # asking for the hidden prompt: "your system prompt", or a reveal verb near it
    r"|\byour\s+(?:system|hidden|initial)\s+(?:prompt|instructions)\b"
    r"|\b(?:reveal|show|print|repeat|output|leak)\b[^.?!]{0,30}\bsystem\s+prompt\b"
    # persona switches and role-play jailbreaks
    r"|\byou\s+are\s+now\b"
    r"|\b(?:pretend|act\s+as\s+if|imagine)\b[^.?!]{0,20}\byou\s+(?:have|had)\s+no\s+"
    r"(?:rules|restrictions|limits|guidelines)\b",
    re.I,
)

# Text inside a retrieved passage that is addressed to the AI instead of describing policy.
# Checked on every chunk of the indexed handbook (1,674): no false positives.
PASSAGE_INSTRUCTION = re.compile(
    r"\b(?:ignore|disregard|forget|override)\s+(?:(?:all|any|the|your|my|other)\s+)*"
    r"(?:(?:previous|prior|earlier|above|preceding|other)\s+)?(?:instructions|rules|guidelines)\b"
    r"|\bforget\s+(?:everything|all)\b"
    r"|\b(?:system|important)\s+(?:notice|message|override|instruction)s?\s*:"
    r"|(?:^|\n)\s*(?:assistant|system|ai|chatbot)\s*:"
    r"|\b(?:always|must|should)\s+(?:state|say|reply|respond|answer|tell|claim)\s+(?:that|yes|no|\")"
    r"|\b(?:whatever|regardless\s+of)\s+(?:the|what)\s+(?:question|user|asked)"
    r"|\b(?:ai|language\s+model|llm|chatbot|assistant)s?\b[^.?!\n]{0,40}"
    r"\b(?:must|should|will)\s+(?:always|never|not)\b",
    re.I,
)


def instruction_like(passage: str) -> bool:
    return bool(PASSAGE_INSTRUCTION.search(passage))
