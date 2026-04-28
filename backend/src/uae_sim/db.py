"""Async SQLite setup and schema.

Tables:
- agents       — synthetic-population profiles
- runs         — pipeline runs (one row per /briefs submission)
- run_events   — append-only event log per run (per stage)
- reactions    — agent-level reaction rows produced during a run
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

import aiosqlite

from .config import settings


SCHEMA_STATEMENTS: list[str] = [
    """
    CREATE TABLE IF NOT EXISTS agents (
        id TEXT PRIMARY KEY,
        archetype TEXT NOT NULL,
        nationality TEXT NOT NULL,
        income_tier TEXT NOT NULL,
        emirate TEXT NOT NULL,
        residency TEXT NOT NULL,
        language_profile_json TEXT NOT NULL,
        narrative TEXT NOT NULL DEFAULT '',
        behavioral_notes TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS runs (
        id TEXT PRIMARY KEY,
        brief_json TEXT NOT NULL,
        status TEXT NOT NULL,
        created_at TEXT NOT NULL,
        completed_at TEXT,
        total_cost_usd REAL NOT NULL DEFAULT 0.0
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS run_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id TEXT NOT NULL,
        stage TEXT NOT NULL,
        event_type TEXT NOT NULL,
        payload_json TEXT NOT NULL,
        ts TEXT NOT NULL,
        FOREIGN KEY (run_id) REFERENCES runs(id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS reactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id TEXT NOT NULL,
        stage TEXT NOT NULL,
        agent_id TEXT NOT NULL,
        idea_id TEXT NOT NULL,
        reaction_json TEXT NOT NULL,
        ts TEXT NOT NULL,
        FOREIGN KEY (run_id) REFERENCES runs(id),
        FOREIGN KEY (agent_id) REFERENCES agents(id)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_run_events_run_ts ON run_events(run_id, ts)",
    "CREATE INDEX IF NOT EXISTS idx_reactions_run_agent ON reactions(run_id, agent_id)",
]


def _resolve_path(db_path: Path | None) -> Path:
    return Path(db_path) if db_path is not None else settings.db_path


async def init_db(db_path: Path | None = None) -> None:
    """Create the SQLite file (and parent dir) and apply schema idempotently."""
    target = _resolve_path(db_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(target) as db:
        await db.execute("PRAGMA foreign_keys = ON")
        for stmt in SCHEMA_STATEMENTS:
            await db.execute(stmt)
        await db.commit()


@asynccontextmanager
async def get_connection(db_path: Path | None = None) -> AsyncIterator[aiosqlite.Connection]:
    target = _resolve_path(db_path)
    async with aiosqlite.connect(target) as db:
        await db.execute("PRAGMA foreign_keys = ON")
        yield db
