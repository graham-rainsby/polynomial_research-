"""Analyze the inner sum mod p for various primes.

The inner sum is: T = sum_{sigma in S_n} sgn(sigma) * p2(sigma) * prod_i M[i][sigma_i]

Note: this sums over ALL permutations (not just graceful), since p2(sigma)=0
for non-graceful ones. This is important because it means T is like a
"p2-weighted determinant" of the matrix M.

If p2 were identically 1, T = det(M) = (-1)^{n(n-1)/2} / SF(n).

Question: what is T as a function of p2?
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import itertools
from math import factorial
from src.math_engine.graphs import make_cycle, make_disjoint_union
from src.math_engine.labeling import find_all_graceful_labelings


def mod_inv(a, p):
    return pow(a % p, p - 2, p)

def factorial_mod(n, p):
    r = 1
    for i in range(2, n + 1):
        r = (r * i) % p
    return r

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


def compute_M_mod_p(n, p):
    M = [[0] * (n + 1) for _ in range(n)]
    for a in range(1, n + 1):
        S = [j for j in range(1, n + 1) if j != a]
        e = [0] * n
        e[0] = 1
        for s in S:
            for i in range(min(len(S), n - 1), 0, -1):
                e[i] = (e[i] + e[i - 1] * s) % p
        sign_g = pow(-1, n - a, p)
        g_prime = (sign_g * factorial_mod(a - 1, p) * factorial_mod(n - a, p)) % p
        g_prime_inv = mod_inv(g_prime, p)
        for i in range(n):
            sign_i = pow(-1, i, p)
            M[i][a] = (sign_i * e[i] * g_prime_inv) % p
    return M


def compute_p2_mod_p(graph, labeling, p):
    edge_labels = [(labeling[u] - labeling[v]) % p for u, v in graph.edges]
    m = len(edge_labels)
    result = 1
    for i in range(m):
        for j in range(i + 1, m):
            result = (result * ((edge_labels[i] - edge_labels[j]) % p)) % p
    return result


def inner_sum_mod_p(graph, p):
    """Compute T = sum_{sigma in S_n} sgn(sigma) * p2(sigma) * prod_i M[i][sigma_i] mod p."""
    n = graph.n_vertices
    M = compute_M_mod_p(n, p)

    T = 0
    n_graceful = 0
    n_total = 0

    for sigma in itertools.permutations(range(1, n + 1)):
        n_total += 1
        sgn_s = permutation_sign(sigma) % p
        p2_val = compute_p2_mod_p(graph, sigma, p)

        if p2_val == 0:
            continue

        n_graceful += 1
        W = 1
        for i, a in enumerate(sigma):
            W = (W * M[i][a]) % p

        term = (sgn_s * p2_val * W) % p
        T = (T + term) % p

    return T, n_graceful, n_total


def det_M_mod_p(n, p):
    """Compute det(M) mod p.
    We know det(M) = (-1)^{n(n-1)/2} / SF(n) over Q.
    """
    sign = pow(-1, n * (n - 1) // 2, p)
    sf = 1
    for k in range(1, n):
        sf = (sf * factorial_mod(k, p)) % p
    return (sign * mod_inv(sf, p)) % p


def main():
    print("Inner sum analysis: T = sum sgn(sigma) * p2(sigma) * prod M[i][sigma_i]")
    print("Compare with det(M) = sum sgn(sigma) * prod M[i][sigma_i] (no p2 weight)")
    print("=" * 70)

    for graph, label in [
        (make_cycle(4), "C4"),
        (make_cycle(5), "C5"),
        (make_cycle(6), "C6"),
    ]:
        n = graph.n_vertices
        print(f"\n{label} (n={n}):")

        # Try multiple primes
        primes = [p for p in [11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47]
                   if p > 2 * n]

        det_vals = []
        T_vals = []
        ratio_vals = []

        for p in primes[:6]:
            T, n_g, n_t = inner_sum_mod_p(graph, p)
            det_val = det_M_mod_p(n, p)
            ratio = (T * mod_inv(det_val, p)) % p if det_val != 0 else "N/A"

            det_vals.append(det_val)
            T_vals.append(T)
            ratio_vals.append(ratio)

            print(f"  mod {p:2d}: T={T:4d}, det(M)={det_val:4d}, T/det(M)={ratio}")

        # Check: is T/det(M) constant across primes? That would mean T = c * det(M)
        # for some integer c
        if all(isinstance(r, int) for r in ratio_vals):
            if len(set(ratio_vals)) == 1:
                print(f"  >>> T/det(M) is CONSTANT = {ratio_vals[0]} across all primes!")
            else:
                # Try CRT to find the integer
                print(f"  >>> T/det(M) varies: {ratio_vals}")

    # Also: for C4, compute T over ALL permutations explicitly to see structure
    print(f"\n{'='*70}")
    print(f"C4: Detailed term-by-term over all 24 permutations (mod 11)")
    print(f"{'='*70}")
    graph = make_cycle(4)
    n = 4
    p = 11
    M = compute_M_mod_p(n, p)

    for sigma in itertools.permutations(range(1, n + 1)):
        sgn_s = permutation_sign(sigma) % p
        p2_val = compute_p2_mod_p(graph, sigma, p)
        W = 1
        for i, a in enumerate(sigma):
            W = (W * M[i][a]) % p
        term = (sgn_s * p2_val * W) % p

        graceful = "GRACEFUL" if p2_val != 0 else ""
        if p2_val != 0:
            print(f"  {sigma}: sgn={sgn_s:2d} p2={p2_val:4d} W={W:4d} term={term:4d}  {graceful}")


if __name__ == "__main__":
    main()
