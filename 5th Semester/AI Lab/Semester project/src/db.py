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


# ---------------------------------------------------------------- categories
CATEGORY_GROUPS = [
    "Electronics & Gadgets", "Stationery", "Clothing",
    "Bags & Accessories", "Documents & Cards", "Other",
]

# (slug, display name, group, cnn_class or None)
DEFAULT_CATEGORIES = [
    ("mobile_phone", "Mobile Phone", "Electronics & Gadgets", "mobile_phone"),
    ("laptop", "Laptop", "Electronics & Gadgets", "laptop"),
    ("headphones", "Headphones", "Electronics & Gadgets", "headphones"),
    ("charger", "Charger / Cable", "Electronics & Gadgets", None),
    ("earbuds", "Earbuds", "Electronics & Gadgets", None),
    ("smart_watch", "Smart Watch", "Electronics & Gadgets", None),
    ("calculator", "Calculator", "Electronics & Gadgets", None),
    ("book", "Book", "Stationery", "book"),
    ("notebook", "Notebook / Register", "Stationery", None),
    ("geometry_box", "Geometry Box", "Stationery", None),
    ("pen_pencil", "Pen / Pencil", "Stationery", None),
    ("jacket", "Jacket", "Clothing", None),
    ("hoodie", "Hoodie / Sweater", "Clothing", None),
    ("cap", "Cap", "Clothing", None),
    ("scarf_shawl", "Scarf / Shawl", "Clothing", None),
    ("shoes", "Shoes", "Clothing", None),
    ("backpack", "Backpack", "Bags & Accessories", "backpack"),
    ("handbag", "Handbag", "Bags & Accessories", "handbag"),
    ("wallet", "Wallet", "Bags & Accessories", "wallet"),
    ("umbrella", "Umbrella", "Bags & Accessories", "umbrella"),
    ("keys", "Keys", "Bags & Accessories", "keys"),
    ("glasses", "Glasses / Sunglasses", "Bags & Accessories", None),
    ("bottle", "Bottle", "Bags & Accessories", "bottle"),
    ("id_card", "ID Card", "Documents & Cards", None),
    ("documents", "Documents / File", "Documents & Cards", None),
    ("bank_card", "Bank Card", "Documents & Cards", None),
    ("other", "Other (write your own)", "Other", None),
]

CATEGORY_SCHEMA = """
CREATE TABLE IF NOT EXISTS categories (
    slug TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    group_name TEXT NOT NULL,
    cnn_class TEXT,
    active INTEGER DEFAULT 1,
    sort_order INTEGER DEFAULT 0
);
"""


def ensure_categories(conn: sqlite3.Connection) -> None:
    conn.executescript(CATEGORY_SCHEMA)
    for i, (slug, name, group, cnn_class) in enumerate(DEFAULT_CATEGORIES):
        conn.execute(
            "INSERT OR IGNORE INTO categories (slug, name, group_name, cnn_class, sort_order)"
            " VALUES (?,?,?,?,?)", (slug, name, group, cnn_class, i))
    conn.commit()


def list_categories(conn: sqlite3.Connection, only_active: bool = True) -> list[dict]:
    ensure_categories(conn)
    query = "SELECT * FROM categories"
    if only_active:
        query += " WHERE active=1"
    query += " ORDER BY sort_order, name"
    return [dict(row) for row in conn.execute(query)]


def slugify(name: str) -> str:
    slug = "".join(c.lower() if c.isalnum() else "_" for c in name.strip())
    return "_".join(part for part in slug.split("_") if part) or "other"


def add_category(conn: sqlite3.Connection, name: str, group_name: str) -> str:
    ensure_categories(conn)
    slug = slugify(name)
    conn.execute(
        "INSERT OR IGNORE INTO categories (slug, name, group_name, cnn_class, sort_order)"
        " VALUES (?,?,?,NULL,(SELECT COALESCE(MAX(sort_order),0)+1 FROM categories))",
        (slug, name.strip().title(), group_name))
    conn.commit()
    return slug


def update_category(conn: sqlite3.Connection, slug: str, name: str,
                    group_name: str, active: bool) -> None:
    conn.execute(
        "UPDATE categories SET name=?, group_name=?, active=? WHERE slug=?",
        (name.strip(), group_name, int(active), slug))
    conn.commit()


def delete_item(conn: sqlite3.Connection, item_id: int) -> None:
    conn.execute("DELETE FROM claims WHERE item_id=?", (item_id,))
    conn.execute("DELETE FROM items WHERE id=?", (item_id,))
    conn.commit()


def category_counts(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        """SELECT category, COUNT(*) AS total,
                  SUM(status='open') AS open_count,
                  SUM(status='resolved') AS resolved_count
           FROM items GROUP BY category ORDER BY total DESC""")
    return [dict(row) for row in rows]


# ---------------------------------------------------------------- locations
DEFAULT_LOCATIONS = [
    "Cafe", "Parking", "Library", "Sports Complex", "Other",
]

# Earlier default locations that are no longer offered; removed on startup
# so existing databases match the current list. Admin/user-added places stay.
REMOVED_DEFAULT_LOCATIONS = [
    "Main Library", "Cafeteria (Cafe)", "Parking Area", "CS Block",
    "Admin Block", "Auditorium", "Lecture Halls", "Lecture Hall 3",
    "Main Gate", "Hostel Gate", "Mosque",
]

LOCATION_SCHEMA = """
CREATE TABLE IF NOT EXISTS locations (
    name TEXT PRIMARY KEY,
    active INTEGER DEFAULT 1,
    sort_order INTEGER DEFAULT 0
);
"""


def ensure_locations(conn: sqlite3.Connection) -> None:
    conn.executescript(LOCATION_SCHEMA)
    conn.executemany("DELETE FROM locations WHERE name=?",
                     [(name,) for name in REMOVED_DEFAULT_LOCATIONS])
    for i, name in enumerate(DEFAULT_LOCATIONS):
        conn.execute(
            "INSERT OR IGNORE INTO locations (name, sort_order) VALUES (?,?)",
            (name, i))
    conn.commit()


def list_locations(conn: sqlite3.Connection, only_active: bool = True) -> list[str]:
    ensure_locations(conn)
    query = "SELECT name FROM locations"
    if only_active:
        query += " WHERE active=1"
    query += " ORDER BY sort_order, name"
    names = [row[0] for row in conn.execute(query)]
    # keep "Other" last so the write-your-own option is easy to find
    if "Other" in names:
        names.remove("Other")
        names.append("Other")
    return names


def add_location(conn: sqlite3.Connection, name: str) -> str:
    ensure_locations(conn)
    clean = " ".join(name.strip().split()).title()
    conn.execute(
        "INSERT OR IGNORE INTO locations (name, sort_order)"
        " VALUES (?,(SELECT COALESCE(MAX(sort_order),0)+1 FROM locations))",
        (clean,))
    conn.commit()
    return clean


def update_location(conn: sqlite3.Connection, old_name: str, new_name: str,
                    active: bool) -> None:
    ensure_locations(conn)
    clean = " ".join(new_name.strip().split())
    if clean and clean != old_name:
        conn.execute("INSERT OR IGNORE INTO locations (name, active, sort_order)"
                     " SELECT ?, ?, sort_order FROM locations WHERE name=?",
                     (clean, int(active), old_name))
        conn.execute("DELETE FROM locations WHERE name=?", (old_name,))
    else:
        conn.execute("UPDATE locations SET active=? WHERE name=?",
                     (int(active), old_name))
    conn.commit()
