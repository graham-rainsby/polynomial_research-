"""Coefficient computation for the Nullstellensatz polynomial.

The polynomial P = p1 * p2 where:
  p1 = prod_{i<j} (x_i - x_j)          (vertex label distinctness)
  p2 = prod_{i<j} (y_i - y_j)          (edge label distinctness)
  y_k = x_{source(k)} - x_{target(k)}  (directed edge labels)

We compute the coefficient of the monomial M = x_1^{n-1} * ... * x_n^{n-1}
using the interpolation formula:

  coeff(M) = sum_{a in A_1 x ... x A_n} P(a) / N(a)

where A_i = {1, ..., n} and N(a_1, ..., a_n) = prod_i prod_{b in A_i \\ {a_i}} (a_i - b).

Since A_i = {1,...,n} for all i, we only sum over permutations of {1,...,n}.
"""

from __future__ import annotations

import itertools
import math
from fractions import Fraction
from functools import reduce
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from src.math_engine.graphs import DirectedGraph


def _evaluate_p1(assignment: tuple[int, ...]) -> int:
    """Evaluate p1 = prod_{i<j} (x_i - x_j) at the given assignment."""
    n = len(assignment)
    result = 1
    for i in range(n):
        for j in range(i + 1, n):
            result *= assignment[i] - assignment[j]
    return result


def _evaluate_p2(assignment: tuple[int, ...], edges: tuple[tuple[int, int], ...]) -> int:
    """Evaluate p2 = prod_{i<j} (y_i - y_j) at the given assignment.

    y_k = assignment[source(k)] - assignment[target(k)] for each edge k.
    """
    edge_labels = [assignment[u] - assignment[v] for u, v in edges]
    m = len(edge_labels)
    result = 1
    for i in range(m):
        for j in range(i + 1, m):
            result *= edge_labels[i] - edge_labels[j]
    return result


def _evaluate_P(assignment: tuple[int, ...], edges: tuple[tuple[int, int], ...]) -> int:
    """Evaluate P = p1 * p2 at the given vertex assignment."""
    return _evaluate_p1(assignment) * _evaluate_p2(assignment, edges)


def _compute_N_value(assignment: tuple[int, ...], n: int) -> int:
    """Compute N(a_1, ..., a_n) = prod_i prod_{b in {1,...,n} \\ {a_i}} (a_i - b).

    Since all A_i = {1,...,n}, N only depends on the assignment values.
    For a permutation of {1,...,n}, this is:
      N = prod_i prod_{b != a_i} (a_i - b)

    For each a_i in {1,...,n}:
      prod_{b=1, b!=a_i}^{n} (a_i - b) = prod_{k=1}^{a_i-1} (a_i-k) * prod_{k=a_i+1}^{n} (a_i-k)
                                         = (a_i - 1)! * (-1)^{n - a_i} * (n - a_i)!

    So N = prod_i [ (a_i - 1)! * (-1)^{n - a_i} * (n - a_i)! ]

    Since a is a permutation of {1,...,n}, the product of (a_i-1)! * (n-a_i)!
    over all i is the same for every permutation: prod_{k=0}^{n-1} (k! * (n-1-k)!)
    which simplifies to (prod_{k=0}^{n-1} k!)^2.

    The sign factor is (-1)^{sum(n - a_i)} = (-1)^{n*n - sum(a_i)} = (-1)^{n^2 - n(n+1)/2}.
    """
    result = 1
    for a_i in assignment:
        factor = 1
        for b in range(1, n + 1):
            if b != a_i:
                factor *= (a_i - b)
        result *= factor
    return result


# Precompute N for all values 1..n since it's the same for every permutation
def _precompute_N_factors(n: int) -> int:
    """N is the same for every permutation of {1,...,n}.

    For a permutation (a_1,...,a_n) of {1,...,n}:
    N = prod_{i=1}^{n} prod_{b=1, b!=a_i}^{n} (a_i - b)

    Each factor for value v in {1,...,n} is:
      prod_{b=1, b!=v}^{n} (v - b) = (v-1)! * (-1)^{n-v} * (n-v)!

    Since the assignment is a permutation, each v appears exactly once:
    N = prod_{v=1}^{n} [(v-1)! * (-1)^{n-v} * (n-v)!]
      = (-1)^{sum_{v=1}^{n}(n-v)} * prod_{v=1}^{n} [(v-1)! * (n-v)!]
      = (-1)^{n(n-1)/2} * (prod_{k=0}^{n-1} k!)^2
    """
    sign_exp = n * (n - 1) // 2
    sign = (-1) ** sign_exp

    product_of_factorials_sq = 1
    for k in range(n):
        product_of_factorials_sq *= math.factorial(k)
    product_of_factorials_sq = product_of_factorials_sq ** 2

    return sign * product_of_factorials_sq


def compute_coefficient_exact(graph: DirectedGraph) -> Fraction:
    """Compute the coefficient of M using exact arithmetic (Fraction).

    Uses the interpolation formula:
      coeff = sum_{perm} P(perm) / N

    Since N is constant for all permutations of {1,...,n}, we can factor it out:
      coeff = (1/N) * sum_{perm} P(perm)

    This is the most reliable method. Feasible for n <= ~10.
    """
    n = graph.n_vertices
    edges = graph.edges

    N = _precompute_N_factors(n)
    total = 0

    for perm in itertools.permutations(range(1, n + 1)):
        p_val = _evaluate_P(perm, edges)
        total += p_val

    return Fraction(total, N)


def compute_coefficient(graph: DirectedGraph) -> int:
    """Compute the coefficient of the standard monomial M.

    Returns an integer. Raises ValueError if the result is not an integer
    (which would indicate a bug).
    """
    result = compute_coefficient_exact(graph)
    if result.denominator != 1:
        raise ValueError(
            f"Coefficient should be integer but got {result} for {graph.name}"
        )
    return result.numerator


def compute_coefficient_modular(graph: DirectedGraph, prime: int) -> int:
    """Compute the coefficient mod a prime.

    More efficient for large graphs since we avoid big integer arithmetic.
    """
    n = graph.n_vertices
    edges = graph.edges

    N_val = _precompute_N_factors(n) % prime

    # We need the modular inverse of N
    N_inv = pow(N_val, prime - 2, prime)  # Fermat's little theorem

    total = 0
    for perm in itertools.permutations(range(1, n + 1)):
        p_val = _evaluate_P(perm, edges) % prime
        total = (total + p_val) % prime

    return (total * N_inv) % prime


def compute_coefficient_for_monomial(
    graph: DirectedGraph, exponents: tuple[int, ...]
) -> Fraction:
    """Compute coefficient of an arbitrary monomial x_1^{e_1} * ... * x_n^{e_n}.

    Uses the generalized interpolation formula with A_i = {1, ..., e_i + 1}.
    This is for research into alternative monomials.
    """
    n = graph.n_vertices
    edges = graph.edges

    if len(exponents) != n:
        raise ValueError(f"Expected {n} exponents, got {len(exponents)}")

    # Build the sets A_i = {1, ..., e_i + 1}
    sets = [list(range(1, e + 2)) for e in exponents]

    total = Fraction(0)

    for assignment in itertools.product(*sets):
        # Check that we can evaluate (need all values to be distinct for vertex poly?
        # No — the polynomial itself handles distinctness; we sum over ALL assignments)
        p_val = _evaluate_P(assignment, edges)
        if p_val == 0:
            continue

        # Compute N for this assignment with these specific sets
        n_val = 1
        for i, a_i in enumerate(assignment):
            for b in sets[i]:
                if b != a_i:
                    n_val *= (a_i - b)

        if n_val == 0:
            # This shouldn't happen if sets have distinct elements
            continue

        total += Fraction(p_val, n_val)

    return total


def _evaluate_p2_only(assignment: tuple[int, ...], edges: tuple[tuple[int, int], ...]) -> int:
    """Evaluate ONLY p2 (edge distinctness polynomial) at the given assignment.

    p2 = prod_{i<j} (y_i - y_j) where y_k = assignment[src(k)] - assignment[tgt(k)].
    This is the polynomial used in the edge-only strategy from the thesis.
    """
    return _evaluate_p2(assignment, edges)


def compute_edge_only_coefficient(
    graph: DirectedGraph, exponents: tuple[int, ...]
) -> Fraction:
    """Compute coefficient of a monomial in p2 ONLY (edge polynomial without p1).

    This implements the thesis's key insight: use only the edge-distinctness
    polynomial p2 and enforce vertex distinctness through the input sets.

    For the edge-only approach:
    - The polynomial is p2 = prod_{i<j} (y_i - y_j)
    - Input sets have decreasing sizes to enforce distinct vertex labels
    - The monomial exponents should be a permutation of (n-1, n-2, ..., 1, 0)
    - Sets are A_i = {1, ..., exponent_i + 1}

    Uses the interpolation formula:
      coeff = sum_{assignments} p2(a) / N(a)
    where N(a) = prod_i prod_{b in A_i \\ {a_i}} (a_i - b)
    """
    n = graph.n_vertices
    edges = graph.edges

    if len(exponents) != n:
        raise ValueError(f"Expected {n} exponents, got {len(exponents)}")

    # Build the sets A_i = {1, ..., e_i + 1}
    sets = [list(range(1, e + 2)) for e in exponents]

    total = Fraction(0)

    for assignment in itertools.product(*sets):
        p2_val = _evaluate_p2(assignment, edges)
        if p2_val == 0:
            continue

        # Compute N for this assignment with these specific sets
        n_val = 1
        for i, a_i in enumerate(assignment):
            for b in sets[i]:
                if b != a_i:
                    n_val *= (a_i - b)

        if n_val == 0:
            continue

        total += Fraction(p2_val, n_val)

    return total


def search_edge_only_nonzero_monomial(
    graph: DirectedGraph,
) -> list[tuple[tuple[int, ...], Fraction]]:
    """Search ALL permutations of (n-1, n-2, ..., 1, 0) for nonzero coefficients in p2.

    This is the core of the thesis's recommended strategy.
    Returns list of (exponent_permutation, coefficient) for all nonzero cases.
    """
    n = graph.n_vertices
    base_exponents = tuple(range(n - 1, -1, -1))  # (n-1, n-2, ..., 1, 0)
    results = []
    seen = set()  # avoid duplicate exponent tuples

    for perm in itertools.permutations(base_exponents):
        if perm in seen:
            continue
        seen.add(perm)

        coeff = compute_edge_only_coefficient(graph, perm)
        if coeff != 0:
            results.append((perm, coeff))

    return results


def compute_P_sum(graph: DirectedGraph) -> int:
    """Compute sum of P over all permutations (numerator before dividing by N).

    Useful for analysis — the sign pattern of individual P values reveals
    the cancellation structure.
    """
    n = graph.n_vertices
    edges = graph.edges
    total = 0
    for perm in itertools.permutations(range(1, n + 1)):
        total += _evaluate_P(perm, edges)
    return total


def compute_P_values(graph: DirectedGraph) -> list[tuple[tuple[int, ...], int]]:
    """Compute P(perm) for every permutation. Returns (perm, value) pairs.

    Only returns nonzero values. Useful for cancellation analysis.
    """
    n = graph.n_vertices
    edges = graph.edges
    results = []
    for perm in itertools.permutations(range(1, n + 1)):
        val = _evaluate_P(perm, edges)
        if val != 0:
            results.append((perm, val))
    return results
