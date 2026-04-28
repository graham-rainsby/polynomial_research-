"""Tests for graceful labeling enumeration."""

import sys
sys.path.insert(0, "/Users/grahamrainsby2/Desktop/Adult Projects/polynomial_research")

from src.math_engine.graphs import parse_graph_spec
from src.math_engine.labeling import verify_labeling, find_all_graceful_labelings, has_graceful_labeling


def test_c4_known_labeling():
    """C4 with labeling (1,2,4,3) should be graceful (from thesis slide 8)."""
    g = parse_graph_spec("C4")
    assert verify_labeling(g, (1, 2, 4, 3))


def test_c4_second_labeling():
    """C4 with labeling (1,3,4,2) should also be graceful (from thesis slide 23)."""
    g = parse_graph_spec("C4")
    assert verify_labeling(g, (1, 3, 4, 2))


def test_c4_invalid_labeling():
    """C4 with labeling (1,2,3,4) should NOT be graceful."""
    g = parse_graph_spec("C4")
    assert not verify_labeling(g, (1, 2, 3, 4))


def test_c2_has_graceful():
    g = parse_graph_spec("C2")
    assert has_graceful_labeling(g)


def test_c3_no_graceful():
    """C3 is one of the two exceptions — should have no graceful labeling."""
    g = parse_graph_spec("C3")
    assert not has_graceful_labeling(g)


def test_c4_labelings_count():
    """C4 should have exactly 8 graceful labelings (two distinct solutions x 4 rotations each)."""
    g = parse_graph_spec("C4")
    labelings = find_all_graceful_labelings(g)
    assert len(labelings) == 8


def test_c5_has_graceful():
    g = parse_graph_spec("C5")
    assert has_graceful_labeling(g)


def test_c2_c2_has_graceful():
    g = parse_graph_spec("C2+C2")
    assert has_graceful_labeling(g)
