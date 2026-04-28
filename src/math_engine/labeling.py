"""Graceful difference labeling enumeration and verification."""

from __future__ import annotations

import itertools
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.math_engine.graphs import DirectedGraph


def verify_labeling(graph: DirectedGraph, labeling: tuple[int, ...]) -> bool:
    """Check if a vertex labeling is a valid graceful difference labeling.

    Requirements:
    1. Vertex labels are distinct integers from {1, ..., n}
    2. Edge labels (f(u) - f(v) for directed edge u->v) are all distinct
    """
    n = graph.n_vertices

    # Check vertex labels are a permutation of {1, ..., n}
    if len(labeling) != n:
        return False
    if set(labeling) != set(range(1, n + 1)):
        return False

    # Compute edge labels and check distinctness
    edge_labels = []
    for u, v in graph.edges:
        edge_labels.append(labeling[u] - labeling[v])

    return len(edge_labels) == len(set(edge_labels))


def find_all_graceful_labelings(graph: DirectedGraph) -> list[tuple[int, ...]]:
    """Find all graceful difference labelings by brute force.

    Enumerates all permutations of {1, ..., n} and checks each.
    Feasible for n <= ~10.
    """
    n = graph.n_vertices
    results = []
    for perm in itertools.permutations(range(1, n + 1)):
        if verify_labeling(graph, perm):
            results.append(perm)
    return results


def has_graceful_labeling(graph: DirectedGraph) -> bool:
    """Check if at least one graceful difference labeling exists."""
    n = graph.n_vertices
    for perm in itertools.permutations(range(1, n + 1)):
        if verify_labeling(graph, perm):
            return True
    return False


def count_graceful_labelings(graph: DirectedGraph) -> int:
    """Count the number of graceful difference labelings."""
    return len(find_all_graceful_labelings(graph))


def classify_labelings_by_edge_pattern(
    graph: DirectedGraph,
) -> dict[tuple[int, ...], list[tuple[int, ...]]]:
    """Group graceful labelings by their edge label tuples.

    Returns {edge_label_tuple: [list of vertex labelings producing it]}.
    Useful for understanding the structure of solutions.
    """
    labelings = find_all_graceful_labelings(graph)
    groups: dict[tuple[int, ...], list[tuple[int, ...]]] = {}

    for labeling in labelings:
        edge_labels = tuple(labeling[u] - labeling[v] for u, v in graph.edges)
        groups.setdefault(edge_labels, []).append(labeling)

    return groups
