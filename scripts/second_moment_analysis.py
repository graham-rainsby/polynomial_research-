"""Second moment analysis of the staircase coefficient.

For each graph, compute:
- All graceful labelings σ
- epsilon(σ) = sgn(σ) * sgn(p2(σ))
- w(σ) = |p2(σ)| * W(σ) where W(σ) = prod_i M[i][σ_i]
- Decompose into ε=+1 and ε=-1 classes
- Compare μ+ vs μ- (average weight per class)

The staircase coefficient S ∝ N+ * μ+ - N- * μ-.
If ε is balanced (N+ = N-), then S = 0 iff μ+ = μ-.
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from fractions import Fraction
from math import factorial, perm
import itertools

from src.math_engine.graphs import make_cycle, make_disjoint_union, parse_graph_spec
from src.math_engine.labeling import find_all_graceful_labelings


def permutation_sign(sigma: tuple[int, ...]) -> int:
    """Compute sign of permutation (+1 or -1)."""
    n = len(sigma)
    # Convert to 0-indexed
    perm = [s - 1 for s in sigma]
    visited = [False] * n
    sign = 1
    for i in range(n):
        if visited[i]:
            continue
        cycle_len = 0
        j = i
        while not visited[j]:
            visited[j] = True
            j = perm[j]
            cycle_len += 1
        if cycle_len % 2 == 0:
            sign *= -1
    return sign


def compute_p2(graph, labeling: tuple[int, ...]) -> Fraction:
    """Compute p2(σ) = prod_{i<j} (y_i - y_j) where y_k are edge labels."""
    edge_labels = []
    for u, v in graph.edges:
        edge_labels.append(labeling[u] - labeling[v])

    m = len(edge_labels)
    result = Fraction(1)
    for i in range(m):
        for j in range(i + 1, m):
            result *= Fraction(edge_labels[i] - edge_labels[j])
    return result


def compute_M(n: int) -> list[list[Fraction]]:
    """Compute the Lagrange basis coefficient matrix M.

    M[i][a] = coefficient of x^{n-1-i} in L_a(x), for a in {1,...,n}.

    Uses: M[i][a] = (-1)^i * e_i({1,...,n} \ {a}) / g'(a)
    where g'(a) = (-1)^{n-a} * (a-1)! * (n-a)!
    """
    # Compute elementary symmetric polynomials for each subset {1,...,n}\{a}
    M = [[Fraction(0)] * (n + 1) for _ in range(n)]

    for a in range(1, n + 1):
        # The set {1,...,n} \ {a}
        S = [j for j in range(1, n + 1) if j != a]

        # Compute e_i(S) for i = 0, ..., n-1
        # e_0 = 1, e_1 = sum, ..., e_{n-1} = product
        e = [Fraction(0)] * n
        e[0] = Fraction(1)
        for s in S:
            # Update e in reverse order to avoid overwriting
            for i in range(min(len(S), n - 1), 0, -1):
                e[i] += e[i - 1] * s

        # g'(a) = (-1)^{n-a} * (a-1)! * (n-a)!
        g_prime = Fraction((-1) ** (n - a) * factorial(a - 1) * factorial(n - a))

        for i in range(n):
            M[i][a] = Fraction((-1) ** i) * e[i] / g_prime

    return M


def compute_W(M: list[list[Fraction]], sigma: tuple[int, ...]) -> Fraction:
    """Compute W(σ) = prod_i M[i][σ_i]."""
    result = Fraction(1)
    for i, a in enumerate(sigma):
        result *= M[i][a]
    return result


def analyze_graph(graph, label: str):
    """Full second moment analysis for a graph."""
    n = graph.n_vertices

    # Find all graceful labelings
    labelings = find_all_graceful_labelings(graph)
    N = len(labelings)

    if N == 0:
        print(f"\n{'='*60}")
        print(f"{label} (n={n}): NO graceful labelings (exception)")
        return

    # Compute M matrix
    M = compute_M(n)

    # For each labeling, compute epsilon and w
    plus_weights = []
    minus_weights = []
    all_data = []

    for sigma in labelings:
        sgn_sigma = permutation_sign(sigma)
        p2_val = compute_p2(graph, sigma)
        sgn_p2 = 1 if p2_val > 0 else -1
        eps = sgn_sigma * sgn_p2

        W_val = compute_W(M, sigma)
        w = abs(p2_val) * W_val  # should be positive since |p2|>0 and W>0

        assert w > 0, f"w should be positive, got {w}"

        if eps == 1:
            plus_weights.append(w)
        else:
            minus_weights.append(w)

        all_data.append((sigma, eps, w, abs(p2_val), W_val))

    N_plus = len(plus_weights)
    N_minus = len(minus_weights)

    S_plus = sum(plus_weights)
    S_minus = sum(minus_weights)
    S = S_plus - S_minus

    # Average weights per class
    mu_plus = S_plus / N_plus if N_plus > 0 else Fraction(0)
    mu_minus = S_minus / N_minus if N_minus > 0 else Fraction(0)

    # Second moment quantities
    total_w = S_plus + S_minus
    sum_w2 = sum(w * w for _, _, w, _, _ in all_data)

    # Variance of w
    mean_w = total_w / N
    var_w = sum_w2 / N - mean_w * mean_w

    # The "imbalance ratio": |S| / total_w
    # If this is 0, perfect cancellation; if 1, no cancellation
    imbalance = abs(S) / total_w if total_w > 0 else 0

    print(f"\n{'='*60}")
    print(f"{label} (n={n})")
    print(f"  Graceful labelings: {N} (N+={N_plus}, N-={N_minus})")
    print(f"  Epsilon balanced: {'YES' if N_plus == N_minus else 'NO'}")
    print(f"")
    print(f"  Sum weights (ε=+1): {float(S_plus):.6g}")
    print(f"  Sum weights (ε=-1): {float(S_minus):.6g}")
    print(f"  S = S+ - S-:        {float(S):.6g}")
    print(f"  S (exact):          {S}")
    print(f"")
    print(f"  Avg weight μ+: {float(mu_plus):.6g}")
    print(f"  Avg weight μ-: {float(mu_minus):.6g}")
    ratio_str = f"{float(mu_plus / mu_minus):.6f}" if mu_minus != 0 else "inf"
    print(f"  μ+ / μ-:       {ratio_str}")
    print(f"")
    print(f"  Total weight:  {float(total_w):.6g}")
    print(f"  |S| / total:   {float(imbalance):.6f}  (imbalance ratio)")
    print(f"  Var(w)/E[w]²:  {float(var_w / (mean_w * mean_w)) if mean_w != 0 else 'N/A':.6f}  (coefficient of variation²)")

    # Show the actual weight distribution in each class
    if N <= 40:
        print(f"\n  Weight distribution:")
        plus_sorted = sorted(plus_weights, reverse=True)
        minus_sorted = sorted(minus_weights, reverse=True)
        print(f"    ε=+1: {[float(w) for w in plus_sorted[:8]]}{'...' if len(plus_sorted) > 8 else ''}")
        print(f"    ε=-1: {[float(w) for w in minus_sorted[:8]]}{'...' if len(minus_sorted) > 8 else ''}")


def main():
    graphs = [
        (make_cycle(2), "C2"),
        (make_cycle(4), "C4"),
        (make_cycle(5), "C5"),
        (make_cycle(6), "C6"),
        (make_cycle(7), "C7"),
        (make_disjoint_union(make_cycle(2), make_cycle(2)), "C2+C2"),
        (make_disjoint_union(make_cycle(3), make_cycle(3)), "C3+C3"),
        (make_disjoint_union(make_cycle(2), make_cycle(4)), "C2+C4"),
        (make_disjoint_union(make_cycle(3), make_cycle(4)), "C3+C4"),
        (make_disjoint_union(make_cycle(2), make_cycle(5)), "C2+C5"),
    ]

    for graph, label in graphs:
        try:
            analyze_graph(graph, label)
        except Exception as e:
            print(f"\n{label}: ERROR - {e}")


if __name__ == "__main__":
    main()
