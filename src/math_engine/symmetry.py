"""Symmetry analysis and cancellation decomposition.

Analyzes WHY certain coefficients cancel to zero by decomposing the sum
into contributions from different automorphism orbits of graceful labelings.
"""

from __future__ import annotations

import itertools
from collections import defaultdict
from typing import TYPE_CHECKING

from src.math_engine.coefficient import _evaluate_P, _precompute_N_factors

if TYPE_CHECKING:
    from src.math_engine.graphs import DirectedGraph


def compute_rotation_group(graph: DirectedGraph) -> list[dict[int, int]]:
    """Compute automorphisms arising from cycle rotations.

    For a disjoint union of cycles, the rotation group consists of
    independently rotating each cycle component.
    """
    # Parse component structure from edges
    components = _find_cycle_components(graph)
    automorphisms = [{}]  # identity

    for comp_vertices, comp_size in components:
        new_autos = []
        for existing in automorphisms:
            for shift in range(comp_size):
                auto = dict(existing)
                for i, v in enumerate(comp_vertices):
                    auto[v] = comp_vertices[(i + shift) % comp_size]
                new_autos.append(auto)
        automorphisms = new_autos

    return automorphisms


def _find_cycle_components(graph: DirectedGraph) -> list[tuple[list[int], int]]:
    """Find cycle components by following edges. Returns [(vertex_list, size), ...]."""
    visited = set()
    components = []

    for start in range(graph.n_vertices):
        if start in visited:
            continue
        # Follow the cycle from start
        cycle = [start]
        visited.add(start)
        current = start
        # Find the outgoing edge from current
        while True:
            next_v = None
            for u, v in graph.edges:
                if u == current:
                    next_v = v
                    break
            if next_v is None or next_v in visited:
                break
            cycle.append(next_v)
            visited.add(next_v)
            current = next_v
        components.append((cycle, len(cycle)))

    return components


def apply_automorphism(
    labeling: tuple[int, ...], auto: dict[int, int]
) -> tuple[int, ...]:
    """Apply an automorphism to a vertex labeling.

    auto maps vertex indices to vertex indices.
    The new labeling assigns label[auto^{-1}[v]] to vertex v.
    Equivalently: new_labeling[auto[i]] = labeling[i].
    """
    n = len(labeling)
    new_labeling = list(labeling)
    for old_idx, new_idx in auto.items():
        new_labeling[new_idx] = labeling[old_idx]
    return tuple(new_labeling)


def compute_orbits(
    labelings: list[tuple[int, ...]], automorphisms: list[dict[int, int]]
) -> list[list[tuple[int, ...]]]:
    """Group labelings into orbits under the automorphism group."""
    remaining = set(labelings)
    orbits = []

    while remaining:
        labeling = next(iter(remaining))
        orbit = set()
        for auto in automorphisms:
            transformed = apply_automorphism(labeling, auto)
            orbit.add(transformed)
        orbits.append(sorted(orbit))
        remaining -= orbit

    return orbits


def analyze_cancellation(graph: DirectedGraph) -> dict:
    """Decompose the coefficient sum into positive/negative contributions.

    Returns a detailed analysis of WHY the coefficient is zero (or nonzero).
    """
    n = graph.n_vertices
    edges = graph.edges
    N = _precompute_N_factors(n)

    # Compute P(perm) for all permutations
    positive_perms = []
    negative_perms = []
    zero_perms = []
    positive_sum = 0
    negative_sum = 0

    for perm in itertools.permutations(range(1, n + 1)):
        p_val = _evaluate_P(perm, edges)
        if p_val > 0:
            positive_perms.append((perm, p_val))
            positive_sum += p_val
        elif p_val < 0:
            negative_perms.append((perm, p_val))
            negative_sum += p_val
        else:
            zero_perms.append(perm)

    total = positive_sum + negative_sum
    coefficient = total // N if N != 0 and total % N == 0 else f"{total}/{N}"

    # Analyze by automorphism orbits
    automorphisms = compute_rotation_group(graph)
    nonzero_labelings = [p for p, _ in positive_perms] + [p for p, _ in negative_perms]
    orbits = compute_orbits(nonzero_labelings, automorphisms) if nonzero_labelings else []

    orbit_analysis = []
    for orbit in orbits:
        orbit_values = {}
        for perm in orbit:
            p_val = _evaluate_P(perm, edges)
            orbit_values[perm] = p_val
        orbit_sum = sum(orbit_values.values())
        orbit_analysis.append({
            "size": len(orbit),
            "sum": orbit_sum,
            "values": orbit_values,
            "cancels": orbit_sum == 0,
        })

    return {
        "graph": graph.name,
        "n_vertices": n,
        "N_denominator": N,
        "positive_count": len(positive_perms),
        "negative_count": len(negative_perms),
        "zero_count": len(zero_perms),
        "positive_sum": positive_sum,
        "negative_sum": negative_sum,
        "total_P_sum": total,
        "coefficient": coefficient,
        "is_zero": total == 0,
        "n_orbits": len(orbits),
        "orbit_analysis": orbit_analysis,
        "cancellation_summary": _summarize_cancellation(orbit_analysis),
    }


def _summarize_cancellation(orbit_analysis: list[dict]) -> str:
    """Generate a human-readable summary of the cancellation pattern."""
    if not orbit_analysis:
        return "No nonzero permutations — polynomial is identically zero on this graph."

    cancelling = sum(1 for o in orbit_analysis if o["cancels"])
    total_orbits = len(orbit_analysis)
    total_sum = sum(o["sum"] for o in orbit_analysis)

    if total_sum == 0:
        if cancelling == total_orbits:
            return (
                f"All {total_orbits} orbits cancel internally. "
                f"Each orbit sums to zero."
            )
        else:
            orbit_sums = [o["sum"] for o in orbit_analysis]
            return (
                f"Cross-orbit cancellation: {total_orbits} orbits with sums {orbit_sums} "
                f"cancel across orbits (total = 0). "
                f"{cancelling}/{total_orbits} cancel internally."
            )
    else:
        if cancelling > 0:
            return (
                f"{cancelling}/{total_orbits} orbits cancel internally. "
                f"Remaining orbits sum to {total_sum}. Coefficient is nonzero."
            )
        else:
            return (
                f"No orbits cancel internally ({total_orbits} orbits). "
                f"Total sum = {total_sum}. Coefficient is nonzero."
            )
