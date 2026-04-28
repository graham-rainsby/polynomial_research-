"""Mod-p analysis of the staircase coefficient.

Working in GF(p) where p > 2n:
- All edge differences are distinct mod p (no spurious collisions)
- M[i][a] has clean modular form
- Wilson's theorem: (p-1)! = -1 mod p

Goal: understand the structure of S mod p and find a proof that S ≠ 0.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from math import factorial
from src.math_engine.graphs import make_cycle, make_disjoint_union, parse_graph_spec
from src.math_engine.labeling import find_all_graceful_labelings


def mod_inv(a, p):
    """Modular inverse via Fermat's little theorem."""
    return pow(a % p, p - 2, p)


def factorial_mod(n, p):
    """n! mod p."""
    r = 1
    for i in range(2, n + 1):
        r = (r * i) % p
    return r


def compute_M_mod_p(n, p):
    """Compute M[i][a] mod p.

    M[i][a] = (-1)^i * e_i({1,...,n}\\{a}) / g'(a)
    g'(a) = (-1)^{n-a} * (a-1)! * (n-a)!
    """
    M = [[0] * (n + 1) for _ in range(n)]

    for a in range(1, n + 1):
        S = [j for j in range(1, n + 1) if j != a]

        # Compute e_i(S) mod p using dynamic programming
        e = [0] * n
        e[0] = 1
        for s in S:
            for i in range(min(len(S), n - 1), 0, -1):
                e[i] = (e[i] + e[i - 1] * s) % p

        # g'(a) mod p
        sign_g = pow(-1, n - a, p)  # (-1)^{n-a} mod p
        g_prime = (sign_g * factorial_mod(a - 1, p) * factorial_mod(n - a, p)) % p
        g_prime_inv = mod_inv(g_prime, p)

        for i in range(n):
            sign_i = pow(-1, i, p)
            M[i][a] = (sign_i * e[i] * g_prime_inv) % p

    return M


def compute_p2_mod_p(graph, labeling, p):
    """Compute p2(sigma) mod p."""
    edge_labels = [(labeling[u] - labeling[v]) % p for u, v in graph.edges]
    m = len(edge_labels)
    result = 1
    for i in range(m):
        for j in range(i + 1, m):
            result = (result * ((edge_labels[i] - edge_labels[j]) % p)) % p
    return result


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


def compute_staircase_mod_p(graph, p):
    """Compute the full staircase coefficient mod p.

    S = SF(n) * sum_{sigma graceful} sgn(sigma) * p2(sigma) * prod_i M[i][sigma_i]

    All arithmetic mod p.
    """
    n = graph.n_vertices
    M = compute_M_mod_p(n, p)
    labelings = find_all_graceful_labelings(graph)

    # SF(n) mod p
    sf = 1
    for k in range(1, n):
        sf = (sf * factorial_mod(k, p)) % p

    inner_sum = 0
    terms = []

    for sigma in labelings:
        sgn_s = permutation_sign(sigma) % p
        p2_val = compute_p2_mod_p(graph, sigma, p)

        W = 1
        for i, a in enumerate(sigma):
            W = (W * M[i][a]) % p

        term = (sgn_s * p2_val * W) % p
        inner_sum = (inner_sum + term) % p
        terms.append((sigma, sgn_s, p2_val, W, term))

    S = (sf * inner_sum) % p
    return S, inner_sum, sf, terms, M


def analyze_M_structure(n, p):
    """Analyze the Lagrange matrix M mod p for patterns."""
    M = compute_M_mod_p(n, p)

    print(f"\n  M matrix mod {p} (rows=i=0..{n-1}, cols=a=1..{n}):")
    header = "     " + "".join(f"  a={a:2d}" for a in range(1, n + 1))
    print(header)
    for i in range(n):
        row = f"  i={i}: " + "  ".join(f"{M[i][a]:4d}" for a in range(1, n + 1))
        print(row)

    # Check: what is det(M) mod p?
    # We know det(M) = (-1)^{n(n-1)/2} / SF(n) over Q
    # So SF(n) * det(M) = (-1)^{n(n-1)/2}

    # Product of each row's entries
    print(f"\n  Row products mod {p}:")
    for i in range(n):
        prod = 1
        for a in range(1, n + 1):
            prod = (prod * M[i][a]) % p
        print(f"    Row {i}: {prod}")

    # Column products
    print(f"  Column products mod {p}:")
    for a in range(1, n + 1):
        prod = 1
        for i in range(n):
            prod = (prod * M[i][a]) % p
        print(f"    Col a={a}: {prod}")

    # Check M[i][a] = (-1)^{i+n+a} * binom(n-1, i) * binom(n-1, a-1)^{-1} ...
    # Actually M[i][a] = (-1)^i * e_i(S\{a}) / ((-1)^{n-a} * (a-1)! * (n-a)!)
    # Let's check if there's a binomial coefficient pattern
    print(f"\n  Checking for binomial patterns:")
    print(f"  M[0][a] = 1/g'(a) (leading Lagrange coeff):")
    for a in range(1, n + 1):
        g_prime_inv = mod_inv(
            (pow(-1, n - a, p) * factorial_mod(a - 1, p) * factorial_mod(n - a, p)) % p,
            p
        )
        binom_inv = mod_inv(
            (factorial_mod(a - 1, p) * factorial_mod(n - a, p)) % p,
            p
        )
        # M[0][a] should = 1/g'(a) = (-1)^{n-a} / ((a-1)!(n-a)!)
        # = (-1)^{n-a} * binom(n-1, a-1)^{-1} / (n-1)!  ... no
        # Actually 1/((a-1)!(n-a)!) = binom(n-1,a-1) / (n-1)!
        binom_val = (factorial_mod(n - 1, p) * mod_inv(factorial_mod(a - 1, p), p) % p * mod_inv(factorial_mod(n - a, p), p)) % p
        print(f"    a={a}: M[0][a]={M[0][a]}, binom(n-1,a-1)={binom_val}, (n-1)!={factorial_mod(n-1,p)}")


def main():
    # For each graph, compute staircase mod the smallest prime > 2n
    # and analyze the structure

    primes_gt_2n = {
        2: 5, 4: 11, 5: 11, 6: 13, 7: 17, 8: 17
    }

    test_cases = [
        (make_cycle(4), "C4"),
        (make_cycle(5), "C5"),
        (make_cycle(6), "C6"),
        (make_cycle(7), "C7"),
    ]

    for graph, label in test_cases:
        n = graph.n_vertices
        p = primes_gt_2n[n]

        print(f"\n{'='*70}")
        print(f"{label} (n={n}) mod {p}")
        print(f"{'='*70}")

        S, inner, sf, terms, M = compute_staircase_mod_p(graph, p)

        print(f"  SF({n}) mod {p} = {sf}")
        print(f"  Inner sum mod {p} = {inner}")
        print(f"  S = SF * inner mod {p} = {S}")
        print(f"  Wilson check: ({p}-1)! mod {p} = {factorial_mod(p-1, p)}")

        analyze_M_structure(n, p)

        # Show individual terms for small cases
        if len(terms) <= 24:
            print(f"\n  Individual terms (sgn * p2 * W mod {p}):")
            for sigma, sgn_s, p2_val, W, term in terms:
                print(f"    {sigma}: sgn={sgn_s:+d}, p2={p2_val:4d}, W={W:4d}, term={term:4d}")

    # Special analysis: what happens when p is chosen so that n = p-1?
    # This is the Drisko case (Alon-Tarsi for n=p-1)
    print(f"\n\n{'='*70}")
    print(f"SPECIAL: n = p-1 analysis (Drisko-relevant)")
    print(f"{'='*70}")

    for n, p in [(4, 5), (6, 7), (10, 11), (12, 13)]:
        if n <= 8:  # only compute what's feasible
            graph = make_cycle(n)
            S, inner, sf, terms, M = compute_staircase_mod_p(graph, p)
            print(f"  C{n} mod {p} (n=p-1): S={S}, inner={inner}")
            # Note: p=n+1 should give 0 by our scaling theorem

    # And n = p+1 (Glynn case)
    print(f"\n  n = p+1 analysis (Glynn-relevant):")
    for p, n in [(3, 4), (5, 6)]:
        if n <= 8:
            graph = make_cycle(n)
            S, inner, sf, terms, M = compute_staircase_mod_p(graph, p)
            print(f"  C{n} mod {p} (n=p+1): S={S}, inner={inner}")


if __name__ == "__main__":
    main()
