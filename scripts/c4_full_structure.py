"""Full decomposition of C4's 8 graceful labelings."""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from fractions import Fraction
from math import factorial
from src.math_engine.graphs import make_cycle
from src.math_engine.labeling import find_all_graceful_labelings


def permutation_sign(sigma):
    n = len(sigma)
    perm = [s - 1 for s in sigma]
    visited = [False] * n
    sign = 1
    for i in range(n):
        if visited[i]: continue
        cycle_len = 0
        j = i
        while not visited[j]:
            visited[j] = True
            j = perm[j]
            cycle_len += 1
        if cycle_len % 2 == 0:
            sign *= -1
    return sign


def compute_p2_value(graph, labeling):
    edge_labels = [labeling[u] - labeling[v] for u, v in graph.edges]
    m = len(edge_labels)
    result = Fraction(1)
    for i in range(m):
        for j in range(i + 1, m):
            result *= Fraction(edge_labels[i] - edge_labels[j])
    return result


def compute_M(n):
    M = [[Fraction(0)] * (n + 1) for _ in range(n)]
    for a in range(1, n + 1):
        S = [j for j in range(1, n + 1) if j != a]
        e = [Fraction(0)] * n
        e[0] = Fraction(1)
        for s in S:
            for i in range(min(len(S), n - 1), 0, -1):
                e[i] += e[i - 1] * s
        g_prime = Fraction((-1) ** (n - a) * factorial(a - 1) * factorial(n - a))
        for i in range(n):
            M[i][a] = Fraction((-1) ** i) * e[i] / g_prime
    return M


graph = make_cycle(4)
n = 4
labelings = find_all_graceful_labelings(graph)
M = compute_M(n)

print("C4: Full structure of all 8 graceful labelings")
print("=" * 80)
print(f"{'Labeling':<16} {'sgn(σ)':>7} {'p2':>12} {'sgn(p2)':>8} {'ε':>4} {'W':>14} {'w=|p2|·W':>14}")
print("-" * 80)

for sigma in labelings:
    sgn_s = permutation_sign(sigma)
    p2 = compute_p2_value(graph, sigma)
    sgn_p2 = 1 if p2 > 0 else -1
    eps = sgn_s * sgn_p2

    W = Fraction(1)
    for i, a in enumerate(sigma):
        W *= M[i][a]

    w = abs(p2) * W

    edge_labels = [sigma[u] - sigma[v] for u, v in graph.edges]

    print(f"{str(sigma):<16} {sgn_s:>7} {int(p2):>12} {sgn_p2:>8} {eps:>4} {float(W):>14.4f} {float(w):>14.1f}  edges={edge_labels}")

print()

# Now show the reflection pairing
print("\nReflection pairing (σ ↔ σ^rev):")
print("=" * 80)
seen = set()
for sigma in labelings:
    if sigma in seen:
        continue
    rev = tuple(reversed(sigma))
    seen.add(sigma)
    seen.add(rev)

    sgn_s = permutation_sign(sigma)
    p2 = compute_p2_value(graph, sigma)
    eps = sgn_s * (1 if p2 > 0 else -1)
    W = Fraction(1)
    for i, a in enumerate(sigma):
        W *= M[i][a]
    w = abs(p2) * W

    sgn_r = permutation_sign(rev)
    p2_r = compute_p2_value(graph, rev)
    eps_r = sgn_r * (1 if p2_r > 0 else -1)
    W_r = Fraction(1)
    for i, a in enumerate(rev):
        W_r *= M[i][a]
    w_r = abs(p2_r) * W_r

    print(f"  σ={sigma}  ε={eps:+d}  w={float(w):.1f}")
    print(f"  r={rev}  ε={eps_r:+d}  w={float(w_r):.1f}")
    print(f"  |p2| same? {abs(p2) == abs(p2_r)}   W diff: {float(W - W_r):.6f}   w-w_r = {float(w - w_r):.1f}")
    print()

# Cyclic rotation orbits
print("\nCyclic rotation orbits:")
print("=" * 80)
seen = set()
for sigma in labelings:
    if sigma in seen:
        continue
    orbit = []
    s = sigma
    for _ in range(n):
        orbit.append(s)
        seen.add(s)
        s = (s[-1],) + s[:-1]  # rotate right = shift last to front

    # Filter to those that are actually graceful
    graceful_orbit = [s for s in orbit if s in labelings]
    print(f"  Orbit from {sigma}:")
    for s in orbit:
        is_graceful = s in labelings
        if is_graceful:
            sgn_s = permutation_sign(s)
            p2 = compute_p2_value(graph, s)
            eps = sgn_s * (1 if p2 > 0 else -1)
            W_val = Fraction(1)
            for i, a in enumerate(s):
                W_val *= M[i][a]
            print(f"    {s}  GRACEFUL  ε={eps:+d}  W={float(W_val):.6f}")
        else:
            print(f"    {s}  not graceful")
    print()
