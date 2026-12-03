from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("PIXELFORGE_DATA_DIR", str(BASE_DIR / "data"))).resolve()
DB_PATH = DATA_DIR / "project_memory.sqlite3"


def _connect() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA foreign_keys=ON")
    return connection


def initialize_memory() -> None:
    with _connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS projects (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            state_json TEXT NOT NULL DEFAULT '{}'
        );
        CREATE TABLE IF NOT EXISTS project_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            event_type TEXT NOT NULL,
            role TEXT,
            content TEXT NOT NULL DEFAULT '',
            payload_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_project_events_project_id
            ON project_events(project_id, id);
        """)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_project(title: str = "Untitled editing session") -> dict[str, Any]:
    project_id = str(uuid.uuid4())
    now = _now()
    safe_title = (title.strip() or "Untitled editing session")[:160]
    with _connect() as db:
        db.execute(
            "INSERT INTO projects(id,title,created_at,updated_at,state_json) VALUES(?,?,?,?,?)",
            (project_id, safe_title, now, now, "{}"),
        )
    return {"id": project_id, "title": safe_title, "created_at": now, "updated_at": now}


def list_projects(limit: int = 50) -> list[dict[str, Any]]:
    with _connect() as db:
        rows = db.execute(
            "SELECT p.id,p.title,p.created_at,p.updated_at,"
            "(SELECT COUNT(*) FROM project_events e WHERE e.project_id=p.id) AS event_count "
            "FROM projects p ORDER BY p.updated_at DESC LIMIT ?",
            (max(1, min(100, limit)),),
        ).fetchall()
    return [dict(row) for row in rows]


def get_project(project_id: str) -> dict[str, Any] | None:
    with _connect() as db:
        project = db.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
        if project is None:
            return None
        events = db.execute(
            "SELECT id,event_type,role,content,payload_json,created_at "
            "FROM project_events WHERE project_id=? ORDER BY id",
            (project_id,),
        ).fetchall()
    result = dict(project)
    result["state"] = json.loads(result.pop("state_json") or "{}")
    result["events"] = [
        {
            "id": row["id"],
            "event_type": row["event_type"],
            "role": row["role"],
            "content": row["content"],
            "payload": json.loads(row["payload_json"] or "{}"),
            "created_at": row["created_at"],
        }
        for row in events
    ]
    return result


def append_event(
    project_id: str,
    event_type: str,
    content: str = "",
    role: str | None = None,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    now = _now()
    safe_type = event_type.strip()[:40]
    safe_content = content[:5000]
    safe_role = role if role in {"user", "assistant", "system"} else None
    payload_json = json.dumps(payload or {}, ensure_ascii=False)
    if len(payload_json) > 200_000:
        raise ValueError("Event payload is too large (200 KB maximum).")
    with _connect() as db:
        exists = db.execute("SELECT id FROM projects WHERE id=?", (project_id,)).fetchone()
        if exists is None:
            return None
        cursor = db.execute(
            "INSERT INTO project_events(project_id,event_type,role,content,payload_json,created_at) "
            "VALUES(?,?,?,?,?,?)",
            (project_id, safe_type, safe_role, safe_content, payload_json, now),
        )
        db.execute("UPDATE projects SET updated_at=? WHERE id=?", (now, project_id))
        event_id = cursor.lastrowid
    return {"id": event_id, "event_type": safe_type, "role": safe_role, "content": safe_content, "created_at": now}


def save_project_state(project_id: str, state: dict[str, Any]) -> bool:
    state_json = json.dumps(state, ensure_ascii=False)
    if len(state_json) > 5_000_000:
        raise ValueError("Project memory state is too large (5 MB maximum).")
    now = _now()
    with _connect() as db:
        cursor = db.execute(
            "UPDATE projects SET state_json=?,updated_at=? WHERE id=?",
            (state_json, now, project_id),
        )
        return cursor.rowcount > 0
