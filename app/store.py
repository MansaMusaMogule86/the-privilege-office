"""SQLite persistence for enquiries, internal notes and activity history.

The schema is created on first use and extended in place, so an existing
data/privilege.sqlite3 from an earlier build keeps working. Every statistic exposed to
the office dashboard is computed from these rows - nothing is simulated.
"""
from __future__ import annotations

import csv
import io
import json
import os
import secrets
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = Path(os.environ.get("TPO_DB_PATH", str(ROOT / "data" / "privilege.sqlite3")))

STATUSES = ["new", "in_review", "quoted", "confirmed", "closed"]
STATUS_LABELS = {
    "new": "New enquiry",
    "in_review": "In review",
    "quoted": "Quotation sent",
    "confirmed": "Confirmed",
    "closed": "Closed",
}
PRIORITIES = ["standard", "priority", "urgent"]

ENQUIRY_COLUMNS = {
    "id": "TEXT PRIMARY KEY",
    "created_at": "TEXT NOT NULL",
    "updated_at": "TEXT NOT NULL DEFAULT ''",
    "name": "TEXT NOT NULL",
    "email": "TEXT NOT NULL",
    "phone": "TEXT NOT NULL DEFAULT ''",
    "category": "TEXT NOT NULL DEFAULT 'concierge'",
    "item": "TEXT NOT NULL DEFAULT ''",
    "destination": "TEXT NOT NULL DEFAULT ''",
    "requested_date": "TEXT NOT NULL DEFAULT ''",
    "guests": "TEXT NOT NULL DEFAULT ''",
    "message": "TEXT NOT NULL",
    "status": "TEXT NOT NULL DEFAULT 'new'",
    "priority": "TEXT NOT NULL DEFAULT 'standard'",
    "assigned_to": "TEXT NOT NULL DEFAULT ''",
    "budget": "TEXT NOT NULL DEFAULT ''",
    "source_route": "TEXT NOT NULL DEFAULT ''",
    "structured": "TEXT NOT NULL DEFAULT '{}'",
    "supplier": "TEXT NOT NULL DEFAULT ''",
}


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(DB_PATH), timeout=20)
    db.row_factory = sqlite3.Row
    return db


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def init() -> None:
    with connect() as db:
        try:
            db.execute("PRAGMA journal_mode = WAL")
        except sqlite3.Error:
            pass
        db.execute("CREATE TABLE IF NOT EXISTS enquiries (id TEXT PRIMARY KEY)")
        existing = {row["name"] for row in db.execute("PRAGMA table_info(enquiries)")}
        for name, definition in ENQUIRY_COLUMNS.items():
            if name in existing or name == "id":
                continue
            db.execute(f"ALTER TABLE enquiries ADD COLUMN {name} {definition}")
        db.execute("""
            CREATE TABLE IF NOT EXISTS enquiry_notes (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              enquiry_id TEXT NOT NULL,
              created_at TEXT NOT NULL,
              author TEXT NOT NULL DEFAULT 'office',
              body TEXT NOT NULL
            )""")
        db.execute("""
            CREATE TABLE IF NOT EXISTS enquiry_activity (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              enquiry_id TEXT NOT NULL,
              created_at TEXT NOT NULL,
              actor TEXT NOT NULL DEFAULT 'office',
              action TEXT NOT NULL,
              detail TEXT NOT NULL DEFAULT ''
            )""")
        for statement in (
            "CREATE INDEX IF NOT EXISTS idx_enquiries_created ON enquiries(created_at DESC)",
            "CREATE INDEX IF NOT EXISTS idx_enquiries_status ON enquiries(status)",
            "CREATE INDEX IF NOT EXISTS idx_enquiries_category ON enquiries(category)",
            "CREATE INDEX IF NOT EXISTS idx_notes_enquiry ON enquiry_notes(enquiry_id)",
            "CREATE INDEX IF NOT EXISTS idx_activity_enquiry ON enquiry_activity(enquiry_id)",
        ):
            db.execute(statement)
        db.commit()


def reference() -> str:
    return f"TPO-{secrets.token_hex(4).upper()}"


def create_enquiry(payload: dict, structured: dict | None = None, source_route: str = "") -> str:
    ref = reference()
    with connect() as db:
        db.execute(
            """INSERT INTO enquiries (id, created_at, updated_at, name, email, phone, category, item,
               destination, requested_date, guests, message, status, priority, budget, source_route, structured)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (ref, now_iso(), now_iso(), payload.get("name", ""), payload.get("email", ""),
             payload.get("phone", ""), payload.get("category", "concierge"), payload.get("item", ""),
             payload.get("destination", ""), payload.get("date", ""), str(payload.get("guests", "") or ""),
             payload.get("message", ""), "new", payload.get("priority", "standard"),
             payload.get("budget", ""), source_route, json.dumps(structured or {})),
        )
        db.execute("INSERT INTO enquiry_activity (enquiry_id, created_at, actor, action, detail) VALUES (?,?,?,?,?)",
                   (ref, now_iso(), "system", "enquiry_received", f"Source route {source_route or 'direct'}"))
        db.commit()
    return ref


def list_enquiries(status: str = "", category: str = "", search: str = "", destination: str = "",
                   assigned: str = "", limit: int = 200) -> list[dict]:
    clauses: list[str] = []
    params: list = []
    if status:
        clauses.append("status = ?")
        params.append(status)
    if category:
        clauses.append("category = ?")
        params.append(category)
    if destination:
        clauses.append("destination = ?")
        params.append(destination)
    if assigned:
        clauses.append("assigned_to = ?")
        params.append(assigned)
    if search:
        clauses.append("(name LIKE ? OR email LIKE ? OR phone LIKE ? OR id LIKE ? OR item LIKE ? OR message LIKE ?)")
        params.extend([f"%{search}%"] * 6)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with connect() as db:
        # `where` is assembled from a fixed allowlist of column comparisons; values stay parameterised.
        rows = db.execute(f"SELECT * FROM enquiries {where} ORDER BY created_at DESC LIMIT ?",  # noqa: S608
                          (*params, limit)).fetchall()
    return [dict(row) for row in rows]


def get_enquiry(ref: str) -> dict | None:
    with connect() as db:
        row = db.execute("SELECT * FROM enquiries WHERE id = ?", (ref,)).fetchone()
    return dict(row) if row else None


def notes_for(ref: str) -> list[dict]:
    with connect() as db:
        rows = db.execute("SELECT * FROM enquiry_notes WHERE enquiry_id = ? ORDER BY created_at DESC",
                          (ref,)).fetchall()
    return [dict(row) for row in rows]


def activity_for(ref: str) -> list[dict]:
    with connect() as db:
        rows = db.execute("SELECT * FROM enquiry_activity WHERE enquiry_id = ? ORDER BY created_at DESC LIMIT 60",
                          (ref,)).fetchall()
    return [dict(row) for row in rows]


def log_activity(ref: str, action: str, detail: str = "", actor: str = "office") -> None:
    with connect() as db:
        db.execute("INSERT INTO enquiry_activity (enquiry_id, created_at, actor, action, detail) VALUES (?,?,?,?,?)",
                   (ref, now_iso(), actor, action, detail))
        db.execute("UPDATE enquiries SET updated_at = ? WHERE id = ?", (now_iso(), ref))
        db.commit()


def add_note(ref: str, body: str, author: str = "office") -> int:
    with connect() as db:
        cursor = db.execute(
            "INSERT INTO enquiry_notes (enquiry_id, created_at, author, body) VALUES (?,?,?,?)",
            (ref, now_iso(), author, body))
        db.execute("INSERT INTO enquiry_activity (enquiry_id, created_at, actor, action, detail) VALUES (?,?,?,?,?)",
                   (ref, now_iso(), author, "note_added", body[:140]))
        db.commit()
        return int(cursor.lastrowid)


def update_fields(ref: str, fields: dict) -> bool:
    allowed = {"status", "priority", "assigned_to", "supplier", "budget"}
    changes = {key: value for key, value in fields.items() if key in allowed and value is not None}
    if not changes:
        return False
    assignments = ", ".join(f"{key} = ?" for key in changes)
    with connect() as db:
        # `assignments` comes from the allowlist above, so only known columns reach the statement.
        cursor = db.execute(f"UPDATE enquiries SET {assignments}, updated_at = ? WHERE id = ?",  # noqa: S608
                            (*changes.values(), now_iso(), ref))
        for key, value in changes.items():
            db.execute("INSERT INTO enquiry_activity (enquiry_id, created_at, actor, action, detail) VALUES (?,?,?,?,?)",
                       (ref, now_iso(), "office", f"{key}_changed", str(value)[:140]))
        db.commit()
        return cursor.rowcount > 0


def stats() -> dict:
    with connect() as db:
        total = db.execute("SELECT COUNT(*) AS n FROM enquiries").fetchone()["n"]
        by_status = {row["status"]: row["n"] for row in
                     db.execute("SELECT status, COUNT(*) AS n FROM enquiries GROUP BY status")}
        by_category = [dict(row) for row in db.execute(
            "SELECT category, COUNT(*) AS n FROM enquiries GROUP BY category ORDER BY n DESC")]
        by_destination = [dict(row) for row in db.execute(
            "SELECT destination, COUNT(*) AS n FROM enquiries GROUP BY destination ORDER BY n DESC")]
        last_seven = db.execute(
            "SELECT COUNT(*) AS n FROM enquiries WHERE created_at >= datetime('now','-7 days')").fetchone()["n"]
        notes = db.execute("SELECT COUNT(*) AS n FROM enquiry_notes").fetchone()["n"]
        unassigned = db.execute(
            "SELECT COUNT(*) AS n FROM enquiries WHERE assigned_to = '' AND status <> 'closed'").fetchone()["n"]
        first = db.execute("SELECT MIN(created_at) AS first FROM enquiries").fetchone()["first"]
    return {
        "total": total, "by_status": by_status, "by_category": by_category,
        "by_destination": by_destination, "last_seven_days": last_seven, "notes": notes,
        "unassigned_open": unassigned, "first_enquiry": first or "",
    }


def export_csv(limit: int = 10000) -> str:
    fields = ["id", "created_at", "updated_at", "name", "email", "phone", "category", "item",
              "destination", "requested_date", "guests", "budget", "status", "priority",
              "assigned_to", "supplier", "message"]
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(fields)
    with connect() as db:
        # `fields` is a constant tuple defined in this function.
        rows = db.execute(f"SELECT {','.join(fields)} FROM enquiries ORDER BY created_at DESC LIMIT ?",  # noqa: S608
                          (limit,)).fetchall()
    for row in rows:
        values = []
        for value in row:
            text = str(value if value is not None else "")
            # Guard against spreadsheet formula injection.
            if text.startswith(("=", "+", "-", "@", "\t", "\r")):
                text = "'" + text
            values.append(text)
        writer.writerow(values)
    return buffer.getvalue()


def health() -> tuple[bool, str]:
    try:
        with connect() as db:
            db.execute("SELECT 1").fetchone()
        return True, "available"
    except sqlite3.Error as exc:
        return False, str(exc)


init()


