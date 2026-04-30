"""Async SQLite setup and schema.

Tables:
- communities    — named filterable specifications a run can target
- agents         — synthetic-population profiles (each owned by a community)
- runs           — pipeline runs (one row per /briefs submission); carries
                   ``validation_status`` defaulting to 'unverified' and
                   ``community_id`` pointing at the community sampled from
- run_events     — append-only event log per run (per stage)
- reactions      — agent-level reaction rows produced during a run
- real_outcomes  — user-logged real-world outcomes for later reconciliation
                   against past predictions

On every ``init_db()`` call, a default community
("Default UAE Insurance Buyers") is created if missing and any agents/runs
without a ``community_id`` are reassigned to it. This is the migration path
from pre-Step-6.5 schemas.
"""
from __future__ import annotations

import json
import shutil
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import AsyncIterator
from uuid import uuid4

import aiosqlite

from .config import settings


DEFAULT_COMMUNITY_NAME = "Default UAE Insurance Buyers"
DEFAULT_COMMUNITY_DESCRIPTION = (
    "Population sampled from the natural UAE joint distribution across "
    "nationality, emirate, income, residency, archetype, and language."
)


TABLE_STATEMENTS: list[str] = [
    """
    CREATE TABLE IF NOT EXISTS communities (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL UNIQUE,
        description TEXT,
        is_default INTEGER NOT NULL DEFAULT 0,
        filters_json TEXT NOT NULL DEFAULT '{}',
        target_size INTEGER NOT NULL DEFAULT 200,
        random_fields_json TEXT NOT NULL DEFAULT '[]',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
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
        community_id TEXT,
        created_at TEXT NOT NULL,
        FOREIGN KEY (community_id) REFERENCES communities(id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS runs (
        id TEXT PRIMARY KEY,
        brief_json TEXT NOT NULL,
        status TEXT NOT NULL,
        validation_status TEXT NOT NULL DEFAULT 'unverified',
        community_id TEXT,
        created_at TEXT NOT NULL,
        completed_at TEXT,
        total_cost_usd REAL NOT NULL DEFAULT 0.0,
        FOREIGN KEY (community_id) REFERENCES communities(id)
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
    """
    CREATE TABLE IF NOT EXISTS real_outcomes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id TEXT NOT NULL,
        idea_id TEXT NOT NULL,
        outcome_json TEXT NOT NULL,
        recorded_at TEXT NOT NULL,
        FOREIGN KEY (run_id) REFERENCES runs(id)
    )
    """,
]


INDEX_STATEMENTS: list[str] = [
    "CREATE INDEX IF NOT EXISTS idx_run_events_run_ts ON run_events(run_id, ts)",
    "CREATE INDEX IF NOT EXISTS idx_reactions_run_agent ON reactions(run_id, agent_id)",
    "CREATE INDEX IF NOT EXISTS idx_real_outcomes_run_idea ON real_outcomes(run_id, idea_id)",
    "CREATE INDEX IF NOT EXISTS idx_agents_community ON agents(community_id)",
    "CREATE INDEX IF NOT EXISTS idx_runs_community ON runs(community_id)",
]


# Columns that may be missing on a pre-existing DB created before the schema
# evolved. Each entry is (table, column_name, full ADD COLUMN clause).
_BACKFILL_COLUMNS: list[tuple[str, str, str]] = [
    ("runs", "validation_status", "ALTER TABLE runs ADD COLUMN validation_status TEXT NOT NULL DEFAULT 'unverified'"),
    ("agents", "community_id", "ALTER TABLE agents ADD COLUMN community_id TEXT REFERENCES communities(id)"),
    ("runs", "community_id", "ALTER TABLE runs ADD COLUMN community_id TEXT REFERENCES communities(id)"),
]


async def _backfill_columns(db) -> None:
    """Add columns to existing tables that pre-date the current schema.

    SQLite has no ``ADD COLUMN IF NOT EXISTS``, so we introspect first.
    """
    for table, column, ddl in _BACKFILL_COLUMNS:
        async with db.execute(f"PRAGMA table_info({table})") as cur:
            cols = {row[1] async for row in cur}
        if column not in cols:
            await db.execute(ddl)


async def _ensure_default_community(db) -> str:
    """Create the default community if missing; return its id."""
    async with db.execute(
        "SELECT id FROM communities WHERE is_default = 1 LIMIT 1"
    ) as cur:
        row = await cur.fetchone()
    if row:
        return row[0]

    cid = uuid4().hex
    now = datetime.now(timezone.utc).isoformat()
    await db.execute(
        "INSERT INTO communities (id, name, description, is_default, filters_json, "
        "target_size, random_fields_json, created_at, updated_at) "
        "VALUES (?, ?, ?, 1, ?, ?, ?, ?, ?)",
        (
            cid,
            DEFAULT_COMMUNITY_NAME,
            DEFAULT_COMMUNITY_DESCRIPTION,
            json.dumps({}),
            200,
            json.dumps([
                "nationality_clusters",
                "emirates",
                "income_tiers",
                "residency_lengths",
                "buyer_archetypes",
                "primary_languages",
            ]),
            now,
            now,
        ),
    )
    return cid


async def _backup_db(target: Path) -> None:
    """Snapshot the SQLite file before applying a structural migration."""
    if not target.exists():
        return
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup = target.with_suffix(target.suffix + f".bak.{ts}")
    try:
        shutil.copy2(target, backup)
    except OSError:
        # Backup is best-effort; never block init_db on filesystem hiccups.
        pass


def _resolve_path(db_path: Path | None) -> Path:
    return Path(db_path) if db_path is not None else settings.db_path


async def init_db(db_path: Path | None = None) -> None:
    """Create the SQLite file (and parent dir) and apply schema idempotently.

    Also performs the Step 6.5 migration: creates the default community and
    backfills ``community_id`` on legacy agent/run rows. Snapshots the DB
    file before structural changes the first time those changes are needed.
    """
    target = _resolve_path(db_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    needs_backup = False
    if target.exists():
        async with aiosqlite.connect(target) as probe:
            async with probe.execute("PRAGMA table_info(agents)") as cur:
                cols = {row[1] async for row in cur}
            if "community_id" not in cols:
                needs_backup = True
    if needs_backup:
        await _backup_db(target)

    async with aiosqlite.connect(target) as db:
        await db.execute("PRAGMA foreign_keys = ON")
        # 1. Tables first (idempotent CREATE IF NOT EXISTS)
        for stmt in TABLE_STATEMENTS:
            await db.execute(stmt)
        # 2. Backfill any missing columns on legacy tables
        await _backfill_columns(db)
        # 3. Indexes last — safe now that columns exist
        for stmt in INDEX_STATEMENTS:
            await db.execute(stmt)

        default_id = await _ensure_default_community(db)

        # Backfill orphan agents/runs onto the default community.
        await db.execute(
            "UPDATE agents SET community_id = ? WHERE community_id IS NULL",
            (default_id,),
        )
        await db.execute(
            "UPDATE runs SET community_id = ? WHERE community_id IS NULL",
            (default_id,),
        )
        await db.commit()


@asynccontextmanager
async def get_connection(db_path: Path | None = None) -> AsyncIterator[aiosqlite.Connection]:
    target = _resolve_path(db_path)
    async with aiosqlite.connect(target) as db:
        await db.execute("PRAGMA foreign_keys = ON")
        yield db
