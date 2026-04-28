"""Graph construction for directed cycles and their disjoint unions."""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class DirectedGraph:
    """A directed graph represented by vertex count and edge list."""

    n_vertices: int
    edges: tuple[tuple[int, int], ...]  # (source, target) pairs
    name: str = ""

    @property
    def n_edges(self) -> int:
        return len(self.edges)

    def edge_expression_indices(self) -> list[tuple[int, int]]:
        """Return (source_idx, target_idx) for each edge.

        For a directed edge u -> v, the edge label is x_u - x_v.
        """
        return list(self.edges)

    def __repr__(self) -> str:
        return f"DirectedGraph({self.name}, V={self.n_vertices}, E={self.n_edges})"


def make_cycle(n: int) -> DirectedGraph:
    """Construct a directed cycle C_n with n vertices and n edges.

    Vertices: 0, 1, ..., n-1
    Edges: 0->1, 1->2, ..., (n-2)->(n-1), (n-1)->0
    """
    if n < 2:
        raise ValueError(f"Cycle must have at least 2 vertices, got {n}")
    edges = tuple((i, (i + 1) % n) for i in range(n))
    return DirectedGraph(n_vertices=n, edges=edges, name=f"C{n}")


def make_disjoint_union(*graphs: DirectedGraph) -> DirectedGraph:
    """Construct the disjoint union of multiple directed graphs.

    Vertices are renumbered so each component gets its own range.
    """
    if len(graphs) == 0:
        raise ValueError("Need at least one graph")
    if len(graphs) == 1:
        return graphs[0]

    all_edges: list[tuple[int, int]] = []
    offset = 0
    names: list[str] = []

    for g in graphs:
        for u, v in g.edges:
            all_edges.append((u + offset, v + offset))
        offset += g.n_vertices
        names.append(g.name)

    name = "+".join(names)
    return DirectedGraph(
        n_vertices=offset,
        edges=tuple(all_edges),
        name=name,
    )


def parse_graph_spec(spec: str) -> DirectedGraph:
    """Parse a graph specification string into a DirectedGraph.

    Examples:
        "C5" -> make_cycle(5)
        "C3+C4" -> make_disjoint_union(make_cycle(3), make_cycle(4))
        "C2+C2+C3" -> make_disjoint_union(make_cycle(2), make_cycle(2), make_cycle(3))
    """
    spec = spec.strip().replace(" ", "")
    parts = spec.split("+")
    cycles: list[DirectedGraph] = []

    for part in parts:
        match = re.fullmatch(r"C(\d+)", part)
        if not match:
            raise ValueError(f"Cannot parse graph component: {part!r}. Expected format: C<n>")
        n = int(match.group(1))
        cycles.append(make_cycle(n))

    if len(cycles) == 1:
        return cycles[0]
    return make_disjoint_union(*cycles)


def enumerate_graph_specs(max_vertices: int) -> list[str]:
    """Generate all disjoint-union-of-cycles specs up to max_vertices.

    Returns specs in canonical order (sorted cycle sizes, ascending total).
    """
    results: list[str] = []

    def _generate(remaining: int, min_cycle: int, parts: list[int]):
        if remaining == 0 and parts:
            results.append("+".join(f"C{c}" for c in parts))
            return
        for c in range(min_cycle, remaining + 1):
            if c < 2:
                continue
            _generate(remaining - c, c, parts + [c])

    for total in range(2, max_vertices + 1):
        _generate(total, 2, [])

    return results
