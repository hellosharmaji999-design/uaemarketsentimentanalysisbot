"""DB-facing helpers for community CRUD.

All functions assume ``init_db()`` has already been called so the schema
and the default-community row exist.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from ..db import get_connection
from ..models import Community, CommunityFilters


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def row_to_community(row: tuple[Any, ...]) -> Community:
    """Hydrate a Community Pydantic model from a SELECT * row in the canonical
    column order:
        id, name, description, is_default, filters_json, target_size,
        random_fields_json, created_at, updated_at
    """
    filters_raw = json.loads(row[4]) if row[4] else {}
    return Community(
        id=row[0],
        name=row[1],
        description=row[2],
        is_default=bool(row[3]),
        filters=CommunityFilters.model_validate(filters_raw),
        target_size=int(row[5] or 0),
        random_fields=json.loads(row[6]) if row[6] else [],
        created_at=row[7],
        updated_at=row[8],
    )


_SELECT_COLS = (
    "id, name, description, is_default, filters_json, target_size, "
    "random_fields_json, created_at, updated_at"
)


async def list_communities() -> list[Community]:
    async with get_connection() as db:
        async with db.execute(
            f"SELECT {_SELECT_COLS} FROM communities ORDER BY is_default DESC, name ASC"
        ) as cur:
            rows = await cur.fetchall()
    return [row_to_community(r) for r in rows]


async def get_community(community_id: str) -> Community | None:
    async with get_connection() as db:
        async with db.execute(
            f"SELECT {_SELECT_COLS} FROM communities WHERE id = ?", (community_id,)
        ) as cur:
            row = await cur.fetchone()
    return row_to_community(row) if row else None


async def get_community_by_name(name: str) -> Community | None:
    async with get_connection() as db:
        async with db.execute(
            f"SELECT {_SELECT_COLS} FROM communities WHERE name = ?", (name,)
        ) as cur:
            row = await cur.fetchone()
    return row_to_community(row) if row else None


async def get_default_community() -> Community:
    async with get_connection() as db:
        async with db.execute(
            f"SELECT {_SELECT_COLS} FROM communities WHERE is_default = 1 LIMIT 1"
        ) as cur:
            row = await cur.fetchone()
    if not row:
        raise RuntimeError(
            "No default community found. init_db() should have created one. "
            "Run: uv run python -c 'from uae_sim.db import init_db; import asyncio; asyncio.run(init_db())'"
        )
    return row_to_community(row)


def _empty_filter_field_names(filters: CommunityFilters) -> list[str]:
    """Return names of filter fields the user left empty (so they will be
    randomized at sample time). Used to surface 'random_fields' to the UI."""
    out: list[str] = []
    for field, value in filters.model_dump().items():
        if value is None or (isinstance(value, list) and not value):
            out.append(field)
    return out


async def create_community(
    name: str,
    description: str | None,
    filters: CommunityFilters,
    target_size: int = 200,
) -> Community:
    if not name.strip():
        raise ValueError("community name is required")
    cid = uuid4().hex
    now = _now()
    random_fields = _empty_filter_field_names(filters)
    async with get_connection() as db:
        await db.execute(
            "INSERT INTO communities (id, name, description, is_default, filters_json, "
            "target_size, random_fields_json, created_at, updated_at) "
            "VALUES (?, ?, ?, 0, ?, ?, ?, ?, ?)",
            (
                cid,
                name.strip(),
                description,
                filters.model_dump_json(),
                int(target_size),
                json.dumps(random_fields),
                now,
                now,
            ),
        )
        await db.commit()
    fetched = await get_community(cid)
    assert fetched is not None
    return fetched


async def delete_community(community_id: str) -> None:
    """Delete a non-default community. Refuses to delete the default community."""
    target = await get_community(community_id)
    if target is None:
        raise LookupError(f"community not found: {community_id}")
    if target.is_default:
        raise PermissionError("the default community cannot be deleted")
    async with get_connection() as db:
        await db.execute("DELETE FROM communities WHERE id = ?", (community_id,))
        await db.commit()


async def update_community_timestamp(community_id: str) -> None:
    async with get_connection() as db:
        await db.execute(
            "UPDATE communities SET updated_at = ? WHERE id = ?",
            (_now(), community_id),
        )
        await db.commit()
