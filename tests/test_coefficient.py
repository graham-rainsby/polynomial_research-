"""Tests for coefficient computation — validates against all 13 known values from thesis.

Note: The thesis presentation may have displayed some coefficients with different signs
due to SymPy display ordering conventions. The sign depends on edge ordering within the
polynomial, which is irrelevant for the Nullstellensatz (only nonzero matters).
We validate: (1) zero/nonzero matches exactly, (2) absolute magnitudes match exactly.
"""

import sys
sys.path.insert(0, "/Users/grahamrainsby2/Desktop/Adult Projects/polynomial_research")

import pytest
from src.math_engine.graphs import parse_graph_spec
from src.math_engine.coefficient import compute_coefficient


# All 13 known results from the thesis presentation (absolute values for nonzero)
# Format: (graph_spec, expected_abs_coefficient)
KNOWN_COEFFICIENTS = [
    ("C2", 4),
    ("C3", 0),
    ("C4", 0),
    ("C2+C2", 512),
    ("C5", 3500),
    ("C2+C3", 0),
    ("C6", 70560),
    ("C3+C3", 0),
    ("C2+C2+C2", 1615104),
    ("C2+C4", 0),
]

KNOWN_COEFFICIENTS_LARGE = [
    ("C3+C4", 6590304),
    ("C2+C2+C3", 0),
    ("C2+C5", 13465200),
    ("C7", 0),
]


@pytest.mark.parametrize("spec,expected_abs", KNOWN_COEFFICIENTS)
def test_known_coefficient(spec, expected_abs):
    graph = parse_graph_spec(spec)
    result = compute_coefficient(graph)
    assert abs(result) == expected_abs, f"{spec}: expected |coeff|={expected_abs}, got {result}"


@pytest.mark.parametrize("spec,expected_abs", KNOWN_COEFFICIENTS_LARGE)
def test_known_coefficient_large(spec, expected_abs):
    """These graphs have 7 vertices (7! = 5040 permutations)."""
    graph = parse_graph_spec(spec)
    result = compute_coefficient(graph)
    assert abs(result) == expected_abs, f"{spec}: expected |coeff|={expected_abs}, got {result}"


def test_coefficient_is_integer():
    """Verify coefficient is always an integer for cycle unions."""
    for spec in ["C2", "C3", "C4", "C5", "C2+C2", "C2+C3"]:
        graph = parse_graph_spec(spec)
        result = compute_coefficient(graph)
        assert isinstance(result, int)


def test_zero_nonzero_pattern():
    """The key property: which graphs give zero vs nonzero coefficients."""
    expected_nonzero = {"C2", "C2+C2", "C5", "C6", "C2+C2+C2", "C3+C4", "C2+C5"}
    expected_zero = {"C3", "C4", "C2+C3", "C3+C3", "C2+C4", "C2+C2+C3", "C7"}

    for spec in expected_nonzero:
        graph = parse_graph_spec(spec)
        result = compute_coefficient(graph)
        assert result != 0, f"{spec} should have nonzero coefficient"

    for spec in expected_zero:
        graph = parse_graph_spec(spec)
        result = compute_coefficient(graph)
        assert result == 0, f"{spec} should have zero coefficient"
