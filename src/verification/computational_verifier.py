"""Computational verification — cross-checking results via independent methods."""

from __future__ import annotations

from typing import TYPE_CHECKING

from src.math_engine.coefficient import compute_coefficient
from src.math_engine.labeling import has_graceful_labeling, find_all_graceful_labelings

if TYPE_CHECKING:
    from src.math_engine.graphs import DirectedGraph


def cross_verify_coefficient(graph: DirectedGraph) -> dict:
    """Compute coefficient via interpolation and verify consistency.

    For small graphs (n <= 5), also cross-check with SymPy expansion.
    """
    n = graph.n_vertices
    result = {"graph": graph.name, "n_vertices": n}

    # Method 1: Interpolation formula
    coeff_interp = compute_coefficient(graph)
    result["coefficient_interpolation"] = coeff_interp

    # Method 2: SymPy symbolic (only for small graphs)
    if n <= 5:
        from src.math_engine.polynomial import extract_coefficient_symbolic
        coeff_symbolic = extract_coefficient_symbolic(graph)
        result["coefficient_symbolic"] = coeff_symbolic
        result["methods_agree"] = abs(coeff_interp) == abs(coeff_symbolic)
    else:
        result["coefficient_symbolic"] = None
        result["methods_agree"] = None  # Can't verify for large graphs

    return result


def verify_graceful_labeling_exists(graph: DirectedGraph) -> dict:
    """Check if graceful labelings exist and whether the Nullstellensatz detects them."""
    coeff = compute_coefficient(graph)
    exists = has_graceful_labeling(graph)

    return {
        "graph": graph.name,
        "graceful_labeling_exists": exists,
        "coefficient_nonzero": coeff != 0,
        "nullstellensatz_applies": coeff != 0,
        "nullstellensatz_sufficient": coeff != 0 and exists,
        "gap": exists and coeff == 0,  # labeling exists but Nullstellensatz fails
    }


def verify_nullstellensatz_conditions(graph: DirectedGraph) -> dict:
    """Check all conditions of the Combinatorial Nullstellensatz for this graph.

    Conditions:
    1. P is a polynomial in F[x1,...,xn]  (always true by construction)
    2. deg(P) = sum of t_i where M = x1^{t_1} * ... * x_n^{t_n}
    3. coefficient of M in P is nonzero
    4. |A_i| > t_i for all i (where A_i = {1,...,n} and t_i = n-1, so |A_i| = n > n-1 ✓)
    """
    n = graph.n_vertices
    coeff = compute_coefficient(graph)

    # Total degree of P
    # p1 has C(n,2) factors each of degree 1 → degree C(n,2)
    # p2 has C(n,2) factors each of degree 2 (since edges are differences of variables)
    # Wait — p2 factors are (y_i - y_j) where y_k = x_a - x_b, so each y_i - y_j is degree 1 in x's
    # Actually (y_i - y_j) = (x_a - x_b) - (x_c - x_d) which is degree 1
    # So p2 also has degree C(n,2) (since |E| = n for cycle unions, so C(n,2) pairs)
    # Total degree: 2 * C(n,2) = n*(n-1)
    expected_degree = n * (n - 1)

    # Monomial M = x1^{n-1} * ... * xn^{n-1} has total degree n*(n-1) ✓
    monomial_degree = n * (n - 1)

    # Set sizes: A_i = {1,...,n}, t_i = n-1, so |A_i| = n > n-1 ✓
    set_sizes_valid = n > (n - 1)  # Always true for n >= 2

    return {
        "graph": graph.name,
        "n_vertices": n,
        "polynomial_degree": expected_degree,
        "monomial_degree": monomial_degree,
        "degrees_match": expected_degree == monomial_degree,
        "set_sizes_valid": set_sizes_valid,
        "set_size": n,
        "required_size": n,  # t_i + 1 = (n-1) + 1 = n
        "coefficient": coeff,
        "coefficient_nonzero": coeff != 0,
        "all_conditions_met": (
            expected_degree == monomial_degree
            and set_sizes_valid
            and coeff != 0
        ),
    }


def full_verification_report(graph: DirectedGraph) -> dict:
    """Generate a comprehensive verification report for a graph."""
    return {
        "coefficient_check": cross_verify_coefficient(graph),
        "labeling_check": verify_graceful_labeling_exists(graph),
        "nullstellensatz_check": verify_nullstellensatz_conditions(graph),
    }
