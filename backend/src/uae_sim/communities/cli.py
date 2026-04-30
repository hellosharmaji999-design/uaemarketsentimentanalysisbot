"""CLI for community management.

Usage:
    uv run python -m uae_sim.communities.cli list
    uv run python -m uae_sim.communities.cli create --filters-file path/to/spec.yaml
    uv run python -m uae_sim.communities.cli show <id>
    uv run python -m uae_sim.communities.cli delete <id>

Filter-file YAML schema:
    name: "Dubai Filipino Insurance Shoppers"
    description: "Filipino expats in Dubai shopping for self-paid health"
    target_size: 50
    filters:
      emirates: [dubai]
      nationality_clusters: [filipino_se_asian]
      buyer_archetypes: [self_paid_health]
      income_tiers: [aed_5_15k, aed_15_40k]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

import yaml

from ..db import init_db
from ..models import CommunityFilters
from .service import (
    create_community,
    delete_community,
    get_community,
    list_communities,
)


async def _list() -> int:
    await init_db()
    communities = await list_communities()
    if not communities:
        print("(no communities)")
        return 0
    print(f"{'id':<34} {'default':<8} {'size':<5} {'name'}")
    print("-" * 90)
    for c in communities:
        print(
            f"{c.id:<34} {('yes' if c.is_default else 'no'):<8} "
            f"{c.target_size:<5} {c.name}"
        )
    return 0


async def _show(community_id: str) -> int:
    await init_db()
    c = await get_community(community_id)
    if c is None:
        print(f"community not found: {community_id}", file=sys.stderr)
        return 2
    out = {
        "id": c.id,
        "name": c.name,
        "description": c.description,
        "is_default": c.is_default,
        "target_size": c.target_size,
        "random_fields": c.random_fields,
        "filters": c.filters.model_dump(exclude_none=True),
        "created_at": c.created_at.isoformat() if hasattr(c.created_at, "isoformat") else c.created_at,
        "updated_at": c.updated_at.isoformat() if hasattr(c.updated_at, "isoformat") else c.updated_at,
    }
    print(json.dumps(out, indent=2, default=str))
    return 0


async def _create(filters_file: str) -> int:
    await init_db()
    path = Path(filters_file)
    if not path.exists():
        print(f"file not found: {filters_file}", file=sys.stderr)
        return 2
    with open(path, "r", encoding="utf-8") as f:
        doc = yaml.safe_load(f) or {}

    name = doc.get("name")
    if not name:
        print("filter file must include 'name'", file=sys.stderr)
        return 2
    description = doc.get("description")
    target_size = int(doc.get("target_size", 200))
    raw_filters = doc.get("filters", {}) or {}
    try:
        filters = CommunityFilters.model_validate(raw_filters)
    except Exception as exc:
        print(f"invalid filters: {exc}", file=sys.stderr)
        return 2

    community = await create_community(
        name=name, description=description, filters=filters, target_size=target_size
    )
    print(f"created community: id={community.id} name={community.name}")
    return 0


async def _delete(community_id: str) -> int:
    await init_db()
    try:
        await delete_community(community_id)
    except LookupError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except PermissionError as exc:
        print(str(exc), file=sys.stderr)
        return 3
    print(f"deleted community: {community_id}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage communities.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="list all communities")

    show = sub.add_parser("show", help="print community details as JSON")
    show.add_argument("community_id")

    create = sub.add_parser("create", help="create a community from a YAML filter spec")
    create.add_argument("--filters-file", required=True)

    delete = sub.add_parser("delete", help="delete a non-default community")
    delete.add_argument("community_id")

    args = parser.parse_args()
    if args.cmd == "list":
        return asyncio.run(_list())
    if args.cmd == "show":
        return asyncio.run(_show(args.community_id))
    if args.cmd == "create":
        return asyncio.run(_create(args.filters_file))
    if args.cmd == "delete":
        return asyncio.run(_delete(args.community_id))
    parser.error(f"unknown command: {args.cmd}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
