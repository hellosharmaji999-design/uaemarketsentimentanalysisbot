"""Community storage helpers.

A community is a named, filterable specification of agents that briefs run
against. The default community is created automatically by ``init_db()``;
custom communities are user-defined via the CLI or future UI.
"""
from .service import (
    create_community,
    delete_community,
    get_community,
    get_community_by_name,
    get_default_community,
    list_communities,
    row_to_community,
    update_community_timestamp,
)

__all__ = [
    "create_community",
    "delete_community",
    "get_community",
    "get_community_by_name",
    "get_default_community",
    "list_communities",
    "row_to_community",
    "update_community_timestamp",
]
