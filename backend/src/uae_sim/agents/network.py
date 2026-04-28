"""Synthetic social network for the equilibrium stage.

Edges represent realistic UAE social ties:
- Same emirate           — high probability (people you actually see)
- Same primary language  — high probability (chat groups, cultural circles)
- Same archetype         — moderate probability (life-stage homophily)
- Same nationality       — moderate probability (diaspora circles)
- Cross-language         — rare (workplace ties only)
- Cross-emirate          — rare (workplace / family extension)

Returns a `networkx.Graph` over a sample of `size` agents drawn from the
input pool. Each node is the agent.id; the agent itself is attached as a
`agent` node attribute.
"""
from __future__ import annotations

import random
from typing import Iterable

import networkx as nx

from ..models import Agent


def _edge_probability(a: Agent, b: Agent) -> float:
    """Probability of an edge between two agents.

    Calibrated to give a typical sample of ~50 a mean degree of ~6-10.
    """
    if a.id == b.id:
        return 0.0
    p = 0.01  # weak baseline — strangers in the same city occasionally cross paths
    if a.emirate == b.emirate:
        p += 0.10
    if a.language_profile.primary == b.language_profile.primary:
        p += 0.18
    if a.archetype == b.archetype:
        p += 0.06
    if a.nationality == b.nationality:
        p += 0.10
    if a.income_tier == b.income_tier:
        p += 0.04
    # Workplace-implied cross-language tie: same emirate + same income, but
    # different language — small bump so networks aren't purely siloed.
    if (
        a.emirate == b.emirate
        and a.language_profile.primary != b.language_profile.primary
        and a.income_tier == b.income_tier
    ):
        p += 0.03
    return min(p, 0.55)


def build_social_network(
    agents: list[Agent],
    size: int = 50,
    seed: int | None = None,
) -> nx.Graph:
    """Sample `size` agents from `agents` and wire up a probabilistic graph."""
    if not agents:
        raise ValueError("Cannot build network from empty agent pool")
    rng = random.Random(seed)
    sample = list(agents) if len(agents) <= size else rng.sample(agents, size)

    g = nx.Graph()
    for a in sample:
        g.add_node(a.id, agent=a)

    for i in range(len(sample)):
        for j in range(i + 1, len(sample)):
            a, b = sample[i], sample[j]
            if rng.random() < _edge_probability(a, b):
                g.add_edge(a.id, b.id)

    # If the graph has many isolates (< 1 edge), add one random edge per
    # isolate so they hear at least one neighbor in equilibrium.
    isolates = [n for n in g.nodes if g.degree[n] == 0]
    nodelist = list(g.nodes)
    for n in isolates:
        if len(nodelist) > 1:
            other = rng.choice([x for x in nodelist if x != n])
            g.add_edge(n, other)

    return g


def network_summary(g: nx.Graph) -> dict:
    """Cheap diagnostics for the runner / UI."""
    n = g.number_of_nodes()
    m = g.number_of_edges()
    degrees = [d for _, d in g.degree()]
    return {
        "nodes": n,
        "edges": m,
        "mean_degree": round(sum(degrees) / n, 2) if n else 0.0,
        "max_degree": max(degrees) if degrees else 0,
        "isolates_after_repair": sum(1 for d in degrees if d == 0),
        "components": nx.number_connected_components(g),
    }
