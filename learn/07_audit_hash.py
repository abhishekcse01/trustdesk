"""Lesson 7: SQLite + hashing = an audit log where tampering is detectable.

Run:  python -m uv run python learn/07_audit_hash.py
Uses a temporary database, not your real one.
"""

import hashlib
import json
import sqlite3
import tempfile
from pathlib import Path

from trustdesk.store import audit

db = Path(tempfile.mkdtemp()) / "demo.sqlite"
sha = audit.record(
    db,
    {
        "question_id": "Q1",
        "question": "Is data encrypted?",
        "status": "approved",
        "decision": "approve",
        "reviewer": "me",
        "answer_text": "We encrypt data at rest.",
    },
)
print("Saved one row. Its fingerprint:", sha[:16], "...")

print("\nNow someone edits the answer directly in the database...")
with sqlite3.connect(db) as conn:
    conn.execute("UPDATE answers SET answer_text = 'We encrypt everything twice.'")

row = audit.recent(db)[0]
fields = {k: row[k] for k in row if k not in ("id", "payload_sha256")}
recomputed = hashlib.sha256(json.dumps(fields, sort_keys=True).encode("utf-8")).hexdigest()
print("Stored fingerprint:    ", row["payload_sha256"][:16])
print("Recomputed fingerprint:", recomputed[:16])
print("-> TAMPERED!" if recomputed != row["payload_sha256"] else "-> intact")
