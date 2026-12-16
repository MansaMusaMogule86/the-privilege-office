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
import tempfile
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Vercel's project filesystem is read-only; only the temp dir is writable.
# shortcut: on Vercel the temp DB is wiped on every cold start, so enquiries are lost; move to a hosted DB before launch.
_DEFAULT_DB_DIR = Path(tempfile.gettempdir()) if os.environ.get("VERCEL") else ROOT / "data"
DB_PATH = Path(os.environ.get("TPO_DB_PATH", str(_DEFAULT_DB_DIR / "privilege.sqlite3")))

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
    "request_key": "TEXT NOT NULL DEFAULT ''",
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
        db.execute("""
            CREATE TABLE IF NOT EXISTS waitlist (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              destination_id TEXT NOT NULL,
              email TEXT NOT NULL,
              name TEXT NOT NULL DEFAULT '',
              interests TEXT NOT NULL DEFAULT '[]',
              created_at TEXT NOT NULL,
              UNIQUE (destination_id, email)
            )""")
        db.execute("""
            CREATE TABLE IF NOT EXISTS destination_settings (
              node_id TEXT PRIMARY KEY,
              status TEXT NOT NULL DEFAULT '',
              seo_title TEXT NOT NULL DEFAULT '',
              seo_description TEXT NOT NULL DEFAULT '',
              intro TEXT NOT NULL DEFAULT '',
              content_status TEXT NOT NULL DEFAULT '',
              image TEXT NOT NULL DEFAULT '',
              updated_at TEXT NOT NULL,
              updated_by TEXT NOT NULL DEFAULT 'office'
            )""")
        db.execute("""
            CREATE TABLE IF NOT EXISTS destination_custom (
              id TEXT PRIMARY KEY,
              type TEXT NOT NULL,
              parent TEXT,
              slug TEXT NOT NULL,
              name TEXT NOT NULL,
              status TEXT NOT NULL DEFAULT 'planned',
              continent TEXT NOT NULL DEFAULT '',
              summary TEXT NOT NULL DEFAULT '',
              created_at TEXT NOT NULL
            )""")
        db.execute("""
            CREATE TABLE IF NOT EXISTS admin_audit (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              created_at TEXT NOT NULL,
              actor TEXT NOT NULL DEFAULT 'office',
              entity TEXT NOT NULL,
              entity_id TEXT NOT NULL,
              before TEXT NOT NULL DEFAULT '{}',
              after TEXT NOT NULL DEFAULT '{}'
            )""")
        for statement in (
            "CREATE INDEX IF NOT EXISTS idx_waitlist_destination ON waitlist(destination_id)",
            "CREATE INDEX IF NOT EXISTS idx_enquiries_created ON enquiries(created_at DESC)",
            "CREATE INDEX IF NOT EXISTS idx_enquiries_status ON enquiries(status)",
            "CREATE INDEX IF NOT EXISTS idx_enquiries_category ON enquiries(category)",
            "CREATE INDEX IF NOT EXISTS idx_notes_enquiry ON enquiry_notes(enquiry_id)",
            "CREATE INDEX IF NOT EXISTS idx_activity_enquiry ON enquiry_activity(enquiry_id)",
            # One enquiry per client retry key; old rows carry '' and are excluded.
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_enquiries_request_key ON enquiries(request_key) WHERE request_key != ''",
        ):
            db.execute(statement)
        db.commit()


def reference() -> str:
    return f"TPO-{secrets.token_hex(4).upper()}"


def create_enquiry(payload: dict, structured: dict | None = None, source_route: str = "") -> str:
    """Store an enquiry and return its reference. A repeated request_key (double tap, retry after a lost
    response) returns the reference already stored instead of creating a second record."""
    key = str(payload.get("request_id", "") or "")
    ref = reference()
    with connect() as db:
        if key:
            existing = db.execute("SELECT id FROM enquiries WHERE request_key = ?", (key,)).fetchone()
            if existing:
                return existing["id"]
        try:
            db.execute(
                """INSERT INTO enquiries (id, created_at, updated_at, name, email, phone, category, item,
                   destination, requested_date, guests, message, status, priority, budget, source_route, structured,
                   request_key)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (ref, now_iso(), now_iso(), payload.get("name", ""), payload.get("email", ""),
                 payload.get("phone", ""), payload.get("category", "concierge"), payload.get("item", ""),
                 payload.get("destination", ""), payload.get("date", ""), str(payload.get("guests", "") or ""),
                 payload.get("message", ""), "new", payload.get("priority", "standard"),
                 payload.get("budget", ""), source_route, json.dumps(structured or {}), key),
            )
        except sqlite3.IntegrityError:
            if not key:
                raise
            # A parallel retry with the same key won the insert race.
            db.rollback()
            return db.execute("SELECT id FROM enquiries WHERE request_key = ?", (key,)).fetchone()["id"]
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


def public_status(ref: str, email: str) -> dict | None:
    """Return only the stage of a request, and only when the reference and email both match.

    Nothing from the request body, notes, supplier or budget is exposed: a client sees where the request is,
    never what our office has recorded about it.
    """
    ref = (ref or "").strip().upper()
    email = (email or "").strip().lower()
    if not ref or not email:
        return None
    with connect() as db:
        row = db.execute("SELECT id, created_at, updated_at, email, category, status FROM enquiries WHERE id = ?",
                         (ref,)).fetchone()
    if not row or (row["email"] or "").strip().lower() != email:
        return None
    status = row["status"] if row["status"] in STATUSES else "new"
    return {"reference": row["id"], "created_at": row["created_at"], "updated_at": row["updated_at"],
            "category": row["category"], "status": status, "status_label": STATUS_LABELS[status],
            "stage": STATUSES.index(status)}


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


def _csv_cell(value) -> str:
    """Text for one CSV cell, with spreadsheet formula injection neutralised."""
    text = str(value if value is not None else "")
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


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
        writer.writerow([_csv_cell(value) for value in row])
    return buffer.getvalue()


def health() -> tuple[bool, str]:
    try:
        with connect() as db:
            db.execute("SELECT 1").fetchone()
        return True, "available"
    except sqlite3.Error as exc:
        return False, str(exc)


init()




# ---------------------------------------------------------------------------
# Waitlist, destination configuration and admin audit
# ---------------------------------------------------------------------------
SETTING_FIELDS = ("status", "seo_title", "seo_description", "intro", "content_status", "image")


def add_waitlist(destination_id: str, email: str, name: str = "", interests: list[str] | None = None) -> bool:
    """Register interest once per destination and address. Returns False if already registered."""
    with connect() as db:
        cursor = db.execute(
            "INSERT OR IGNORE INTO waitlist (destination_id, email, name, interests, created_at) VALUES (?,?,?,?,?)",
            (destination_id, email.strip().lower(), name[:140], json.dumps(interests or []), now_iso()))
        db.commit()
        return cursor.rowcount == 1


def waitlist(destination_id: str = "", limit: int = 1000) -> list[dict]:
    with connect() as db:
        if destination_id:
            rows = db.execute("SELECT * FROM waitlist WHERE destination_id = ? ORDER BY created_at DESC LIMIT ?",
                              (destination_id, limit)).fetchall()
        else:
            rows = db.execute("SELECT * FROM waitlist ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    return [dict(row) for row in rows]


def waitlist_counts() -> dict[str, int]:
    with connect() as db:
        rows = db.execute("SELECT destination_id, COUNT(*) AS n FROM waitlist GROUP BY destination_id").fetchall()
    return {row["destination_id"]: row["n"] for row in rows}


def waitlist_csv() -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["destination_id", "email", "name", "interests", "created_at"])
    for row in waitlist(limit=100000):
        writer.writerow([_csv_cell(value) for value in (
            row["destination_id"], row["email"], row["name"],
            ";".join(json.loads(row["interests"] or "[]")), row["created_at"])])
    return out.getvalue()


def destination_settings() -> dict[str, dict]:
    with connect() as db:
        rows = db.execute("SELECT * FROM destination_settings").fetchall()
    return {row["node_id"]: {field: row[field] for field in SETTING_FIELDS if row[field]} for row in rows}


def save_destination_settings(node_id: str, values: dict, actor: str = "office") -> None:
    clean = {field: (values.get(field) or "").strip() for field in SETTING_FIELDS}
    with connect() as db:
        before = db.execute("SELECT * FROM destination_settings WHERE node_id = ?", (node_id,)).fetchone()
        db.execute(
            """INSERT INTO destination_settings (node_id, status, seo_title, seo_description, intro, content_status,
                   image, updated_at, updated_by) VALUES (?,?,?,?,?,?,?,?,?)
               ON CONFLICT(node_id) DO UPDATE SET status=excluded.status, seo_title=excluded.seo_title,
                   seo_description=excluded.seo_description, intro=excluded.intro,
                   content_status=excluded.content_status, image=excluded.image,
                   updated_at=excluded.updated_at, updated_by=excluded.updated_by""",
            (node_id, *[clean[field] for field in SETTING_FIELDS], now_iso(), actor))
        db.execute("INSERT INTO admin_audit (created_at, actor, entity, entity_id, before, after) VALUES (?,?,?,?,?,?)",
                   (now_iso(), actor, "destination_settings", node_id,
                    json.dumps({field: before[field] for field in SETTING_FIELDS} if before else {}),
                    json.dumps(clean)))
        db.commit()


def custom_destinations() -> list[dict]:
    with connect() as db:
        rows = db.execute("SELECT * FROM destination_custom ORDER BY created_at").fetchall()
    return [{key: row[key] for key in row.keys() if key != "created_at"} for row in rows]


def add_custom_destination(row: dict, actor: str = "office") -> None:
    with connect() as db:
        db.execute("""INSERT INTO destination_custom (id, type, parent, slug, name, status, continent, summary,
                      created_at) VALUES (?,?,?,?,?,?,?,?,?)""",
                   (row["id"], row["type"], row.get("parent"), row["slug"], row["name"], row["status"],
                    row.get("continent", ""), row.get("summary", ""), now_iso()))
        db.execute("INSERT INTO admin_audit (created_at, actor, entity, entity_id, before, after) VALUES (?,?,?,?,?,?)",
                   (now_iso(), actor, "destination_custom", row["id"], "{}", json.dumps(row)))
        db.commit()


def remove_custom_destination(node_id: str) -> None:
    """Used only to roll back a row the registry rejected in the same request."""
    with connect() as db:
        db.execute("DELETE FROM destination_custom WHERE id = ?", (node_id,))
        db.commit()


def admin_audit(limit: int = 50) -> list[dict]:
    with connect() as db:
        rows = db.execute("SELECT * FROM admin_audit ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(row) for row in rows]
