"""SQLite storage for lost/found reports.

Contact details are stored but never shown publicly: they are revealed
only after a claimant answers the reporter's verification question
correctly (see the claim flow in app.py).  This is the main privacy
safeguard for sensitive items such as wallets and ID cards.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import date
from pathlib import Path

import numpy as np

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_type TEXT NOT NULL CHECK (report_type IN ('lost', 'found')),
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    predicted_category TEXT,
    prediction_confidence REAL,
    description TEXT DEFAULT '',
    location TEXT DEFAULT '',
    item_date TEXT DEFAULT '',
    image_path TEXT DEFAULT '',
    embedding TEXT DEFAULT '',
    contact_name TEXT DEFAULT '',
    contact_info TEXT DEFAULT '',
    verification_question TEXT DEFAULT '',
    verification_answer_hash TEXT DEFAULT '',
    status TEXT DEFAULT 'open' CHECK (status IN ('open', 'resolved')),
    is_sample INTEGER DEFAULT 0,
    created_at TEXT DEFAULT (date('now'))
);
CREATE TABLE IF NOT EXISTS claims (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id INTEGER NOT NULL REFERENCES items(id),
    claimant_name TEXT DEFAULT '',
    message TEXT DEFAULT '',
    verified INTEGER DEFAULT 0,
    created_at TEXT DEFAULT (date('now'))
);
"""


def connect(db_path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def _hash_answer(answer: str) -> str:
    return hashlib.sha256(answer.strip().lower().encode()).hexdigest()


def add_item(conn: sqlite3.Connection, item: dict,
             embedding: np.ndarray | None = None) -> int:
    cur = conn.execute(
        """INSERT INTO items (report_type, title, category, predicted_category,
               prediction_confidence, description, location, item_date, image_path,
               embedding, contact_name, contact_info, verification_question,
               verification_answer_hash, is_sample)
           VALUES (:report_type, :title, :category, :predicted_category,
               :prediction_confidence, :description, :location, :item_date,
               :image_path, :embedding, :contact_name, :contact_info,
               :verification_question, :verification_answer_hash, :is_sample)""",
        {
            "report_type": item["report_type"],
            "title": item["title"],
            "category": item["category"],
            "predicted_category": item.get("predicted_category"),
            "prediction_confidence": item.get("prediction_confidence"),
            "description": item.get("description", ""),
            "location": item.get("location", ""),
            "item_date": item.get("item_date") or date.today().isoformat(),
            "image_path": item.get("image_path", ""),
            "embedding": json.dumps([round(float(v), 6) for v in embedding])
            if embedding is not None else "",
            "contact_name": item.get("contact_name", ""),
            "contact_info": item.get("contact_info", ""),
            "verification_question": item.get("verification_question", ""),
            "verification_answer_hash": _hash_answer(item["verification_answer"])
            if item.get("verification_answer") else "",
            "is_sample": int(item.get("is_sample", 0)),
        },
    )
    conn.commit()
    return int(cur.lastrowid)


def list_items(conn: sqlite3.Connection, report_type: str | None = None,
               category: str | None = None, search: str = "",
               only_open: bool = True) -> list[dict]:
    query = "SELECT * FROM items WHERE 1=1"
    params: list = []
    if only_open:
        query += " AND status='open'"
    if report_type:
        query += " AND report_type=?"
        params.append(report_type)
    if category and category != "All":
        query += " AND category=?"
        params.append(category)
    if search:
        query += " AND (title LIKE ? OR description LIKE ? OR location LIKE ?)"
        params += [f"%{search}%"] * 3
    query += " ORDER BY id DESC"
    return [dict(row) for row in conn.execute(query, params)]


def get_item(conn: sqlite3.Connection, item_id: int) -> dict | None:
    row = conn.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()
    return dict(row) if row else None


def embeddings_of(items: list[dict]) -> np.ndarray:
    vectors = []
    for item in items:
        raw = item.get("embedding") or ""
        vectors.append(json.loads(raw) if raw else [0.0] * 128)
    return np.array(vectors, dtype=np.float32) if vectors else np.zeros((0, 128), np.float32)


def verify_claim(conn: sqlite3.Connection, item_id: int, answer: str,
                 claimant_name: str = "", message: str = "") -> bool:
    item = get_item(conn, item_id)
    if not item:
        return False
    expected = item.get("verification_answer_hash") or ""
    verified = bool(expected) and _hash_answer(answer) == expected
    conn.execute(
        "INSERT INTO claims (item_id, claimant_name, message, verified) VALUES (?,?,?,?)",
        (item_id, claimant_name, message, int(verified)),
    )
    conn.commit()
    return verified


def mark_resolved(conn: sqlite3.Connection, item_id: int) -> None:
    conn.execute("UPDATE items SET status='resolved' WHERE id=?", (item_id,))
    conn.commit()


def stats(conn: sqlite3.Connection) -> dict:
    row = conn.execute(
        """SELECT
             SUM(report_type='lost' AND status='open') AS open_lost,
             SUM(report_type='found' AND status='open') AS open_found,
             SUM(status='resolved') AS resolved,
             COUNT(*) AS total
           FROM items"""
    ).fetchone()
    return {k: int(row[k] or 0) for k in row.keys()}
