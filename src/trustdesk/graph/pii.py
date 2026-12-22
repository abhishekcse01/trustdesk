"""Find personal data and secrets in text with regular expressions (phase 5, G3/G4).

This is the fallback the roadmap names for when Presidio (which needs spaCy) is not used: plain
patterns for emails, phone numbers, payment-card numbers and credential-like strings. It only
finds and names them; the graph turns the names into guard flags for the reviewer. Patterns
miss things and sometimes over-match, so treat a flag as "look here", not as proof.
"""

from __future__ import annotations

import re

EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
# Only typical phone shapes, so IDs, CVE numbers, IP addresses and ISBNs in policies don't match:
# "+46 70 123 45 67" (a + and a country code) or "(555) 123-4567" / "555-123-4567".
PHONE = re.compile(
    r"(?<![\w+-])(?:\+\d{1,3}(?:[ -]?\(?\d{1,4}\)?){2,5}"
    r"|\(\d{3}\) ?\d{3}-\d{4}|\d{3}-\d{3}-\d{4})(?![\w-])"
)
CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")
SECRET = re.compile(
    r"\b(?:AKIA[0-9A-Z]{16}"  # AWS access key id
    r"|gh[pousr]_[A-Za-z0-9]{36,}"  # GitHub token
    r"|glpat-[A-Za-z0-9_-]{20,}"  # GitLab personal access token
    r"|sk-[A-Za-z0-9_-]{20,}"  # OpenAI / Anthropic style API key
    r"|AIza[0-9A-Za-z_-]{35})"  # Google API key
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
)


def _luhn_ok(digits: str) -> bool:
    """Card numbers pass the Luhn checksum; most random digit runs do not."""
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2:
            n = n * 2 - 9 if n > 4 else n * 2
        total += n
    return total % 10 == 0


def find_pii(text: str) -> list[str]:
    """Return the kinds found, in a fixed order, each at most once: email, phone, card, secret."""
    kinds: list[str] = []
    if EMAIL.search(text):
        kinds.append("email")
    cards = [re.sub(r"\D", "", m.group()) for m in CARD.finditer(text)]
    card_digits = {d for d in cards if 13 <= len(d) <= 19 and _luhn_ok(d)}
    phones = [re.sub(r"\D", "", m.group()) for m in PHONE.finditer(text)]
    if any(9 <= len(d) <= 15 and d not in card_digits for d in phones):
        kinds.append("phone")
    if card_digits:
        kinds.append("card_number")
    if SECRET.search(text):
        kinds.append("secret")
    return kinds
