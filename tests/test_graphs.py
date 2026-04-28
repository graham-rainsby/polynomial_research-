"""Tests for graph construction."""

import sys
sys.path.insert(0, "/Users/grahamrainsby2/Desktop/Adult Projects/polynomial_research")

from src.math_engine.graphs import (
    make_cycle,
    make_disjoint_union,
    parse_graph_spec,
    enumerate_graph_specs,
)


def test_make_cycle_c4():
    g = make_cycle(4)
    assert g.n_vertices == 4
    assert g.n_edges == 4
    assert g.edges == ((0, 1), (1, 2), (2, 3), (3, 0))
    assert g.name == "C4"


def test_make_cycle_c2():
    g = make_cycle(2)
    assert g.n_vertices == 2
    assert g.n_edges == 2
    assert g.edges == ((0, 1), (1, 0))


def test_disjoint_union():
    c3 = make_cycle(3)
    c4 = make_cycle(4)
    g = make_disjoint_union(c3, c4)
    assert g.n_vertices == 7
    assert g.n_edges == 7
    assert g.name == "C3+C4"
    # C3 edges: (0,1), (1,2), (2,0)
    # C4 edges shifted by 3: (3,4), (4,5), (5,6), (6,3)
    assert g.edges == ((0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 6), (6, 3))


def test_parse_graph_spec_single():
    g = parse_graph_spec("C5")
    assert g.n_vertices == 5
    assert g.name == "C5"


def test_parse_graph_spec_union():
    g = parse_graph_spec("C2+C3")
    assert g.n_vertices == 5
    assert g.name == "C2+C3"


def test_parse_graph_spec_triple():
    g = parse_graph_spec("C2+C2+C2")
    assert g.n_vertices == 6
    assert g.name == "C2+C2+C2"


def test_enumerate_graph_specs():
    specs = enumerate_graph_specs(6)
    assert "C2" in specs
    assert "C3" in specs
    assert "C4" in specs
    assert "C5" in specs
    assert "C6" in specs
    assert "C2+C2" in specs
    assert "C2+C3" in specs
    assert "C2+C4" in specs
    assert "C3+C3" in specs
    assert "C2+C2+C2" in specs
