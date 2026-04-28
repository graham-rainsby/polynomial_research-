"""Finite field computations and Chinese Remainder Theorem reconstruction.

Enables coefficient computation over GF(p) for larger graphs where
exact integer arithmetic becomes expensive. Multiple primes + CRT
recovers the exact integer coefficient.
"""

from __future__ import annotations

import itertools
import math
from typing import TYPE_CHECKING

from src.math_engine.coefficient import _evaluate_P, _precompute_N_factors

if TYPE_CHECKING:
    from src.math_engine.graphs import DirectedGraph


def is_prime(n: int) -> bool:
    if n < 2:
        return False
    if n < 4:
        return True
    if n % 2 == 0 or n % 3 == 0:
        return False
    i = 5
    while i * i <= n:
        if n % i == 0 or n % (i + 2) == 0:
            return False
        i += 6
    return True


def compute_coefficient_mod(graph: DirectedGraph, prime: int) -> int:
    """Compute the coefficient of M modulo a prime p.

    Uses Fermat's little theorem for modular inverse.
    """
    n = graph.n_vertices
    edges = graph.edges
    p = prime

    N_val = _precompute_N_factors(n) % p
    if N_val == 0:
        raise ValueError(
            f"N is divisible by prime {p} for n={n}. Choose a different prime."
        )

    N_inv = pow(N_val, p - 2, p)

    total = 0
    for perm in itertools.permutations(range(1, n + 1)):
        p_val = _evaluate_P(perm, edges) % p
        total = (total + p_val) % p

    return (total * N_inv) % p


def search_nonzero_primes(
    graph: DirectedGraph, max_prime: int = 100
) -> list[tuple[int, int]]:
    """Find primes where the coefficient is nonzero mod p.

    Returns list of (prime, coefficient_mod_p) pairs where coeff != 0.
    """
    results = []
    n = graph.n_vertices

    for p in range(2, max_prime + 1):
        if not is_prime(p):
            continue
        # Skip primes that divide N
        N_val = _precompute_N_factors(n)
        if N_val % p == 0:
            continue
        try:
            coeff_mod_p = compute_coefficient_mod(graph, p)
            if coeff_mod_p != 0:
                results.append((p, coeff_mod_p))
        except ValueError:
            continue

    return results


def chinese_remainder_reconstruct(residues: list[tuple[int, int]]) -> int:
    """Reconstruct integer from (residue, modulus) pairs via CRT.

    Assumes all moduli are pairwise coprime.
    Returns the unique x in [0, M) where M = product of all moduli.
    """
    if not residues:
        return 0

    # Extended Euclidean algorithm
    def extended_gcd(a: int, b: int) -> tuple[int, int, int]:
        if a == 0:
            return b, 0, 1
        g, x1, y1 = extended_gcd(b % a, a)
        return g, y1 - (b // a) * x1, x1

    x = residues[0][0]
    m = residues[0][1]

    for r_i, m_i in residues[1:]:
        g, p, q = extended_gcd(m, m_i)
        if (r_i - x) % g != 0:
            raise ValueError("Residues are inconsistent")
        lcm = m * m_i // g
        x = (x + m * ((r_i - x) // g) * p) % lcm
        m = lcm

    return x % m


def compute_coefficient_crt(
    graph: DirectedGraph, primes: list[int] | None = None
) -> int:
    """Compute exact coefficient using CRT over multiple primes.

    If primes not specified, automatically selects enough primes to
    guarantee correctness based on a bound on the coefficient magnitude.
    """
    n = graph.n_vertices

    if primes is None:
        # Upper bound on |coefficient|: roughly n!^2 * n^{n(n-1)}
        # We need product of primes > 2 * bound
        bound = math.factorial(n) ** 2 * n ** (n * (n - 1))
        primes = []
        product = 1
        candidate = 2
        N_val = _precompute_N_factors(n)
        while product <= 2 * bound:
            if is_prime(candidate) and N_val % candidate != 0:
                primes.append(candidate)
                product *= candidate
            candidate += 1

    residues = []
    for p in primes:
        r = compute_coefficient_mod(graph, p)
        residues.append((r, p))

    result = chinese_remainder_reconstruct(residues)
    M = 1
    for _, p in residues:
        M *= p

    # Adjust for sign: result is in [0, M), but actual coefficient may be negative
    if result > M // 2:
        result -= M

    return result
