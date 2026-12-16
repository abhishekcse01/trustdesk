"""Lesson 3: chunking cuts long pages into small pieces that can be cited.

Run:  python -m uv run python learn/03_chunking.py
Why? An LLM can read only a limited amount of text at once, and small pieces make citations precise.
"""

from trustdesk.ingest.chunk import split_sections, window

page = """# Data Protection
Intro text about protecting data.

## Encryption
Customer data is encrypted at rest using AES-256. Keys are rotated yearly.

## Backups
Backups run daily and are stored in a second region.
"""

print("=== split_sections: one piece per heading, keeping the heading path ===")
for path, body in split_sections(page, "Data Protection"):
    print(f"[{path}]  {body[:60]!r}")

print("\n=== window: long text becomes overlapping windows ===")
long_text = " ".join(f"w{i}" for i in range(1, 31))  # 30 fake words
for piece in window(long_text, target=13, overlap=4):  # about 9 words each, about 3 shared
    print(piece)
print("\nThe last words of each window repeat at the start of the next one.")
print("Real settings: ~300 tokens per chunk, 50 overlap (config/settings.yaml).")
