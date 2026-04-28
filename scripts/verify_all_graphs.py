"""Verify the Hertz-Picouleau conjecture computationally for all graphs up to n=N.

For each disjoint union of directed cycles with n vertices, we check whether
a graceful difference labeling exists. Strategy:
  - Single cycles: covered by Theorem (zigzag construction), skip.
  - C3 and C2+C3: known exceptions, skip.
  - n <= 11: brute force (check all n! permutations, early exit).
  - n > 11: random search (try random permutations until one works).

The random search is effective because graceful labelings are not rare:
even at n=11, about 1.1% of permutations are graceful (Table 5 in paper).
For unions of small cycles, the fraction tends to be higher.
"""

import sys
import os
import random
import time
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.math_engine.graphs import DirectedGraph, make_cycle, make_disjoint_union, parse_graph_spec, enumerate_graph_specs
from src.math_engine.labeling import verify_labeling


EXCEPTIONS = {"C3", "C2+C3"}
# Single cycles are proven by Theorem (zigzag), so we can skip them,
# but we verify them anyway for completeness up to the brute-force limit.


def is_single_cycle(spec: str) -> bool:
    return '+' not in spec


def random_search(graph: DirectedGraph, max_attempts: int = 1_000_000) -> tuple[int, ...] | None:
    """Try random permutations until a graceful labeling is found."""
    n = graph.n_vertices
    base = list(range(1, n + 1))
    edges = graph.edges

    for _ in range(max_attempts):
        random.shuffle(base)
        # Inline check for speed: compute edge labels and check distinctness
        edge_labels = set()
        distinct = True
        for u, v in edges:
            label = base[u] - base[v]
            if label in edge_labels:
                distinct = False
                break
            edge_labels.add(label)
        if distinct:
            return tuple(base)
    return None


def brute_force_search(graph: DirectedGraph) -> tuple[int, ...] | None:
    """Check all permutations, return first graceful labeling or None."""
    import itertools
    n = graph.n_vertices
    edges = graph.edges

    for perm in itertools.permutations(range(1, n + 1)):
        edge_labels = set()
        distinct = True
        for u, v in edges:
            label = perm[u] - perm[v]
            if label in edge_labels:
                distinct = False
                break
            edge_labels.add(label)
        if distinct:
            return perm
    return None


def main():
    max_n = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    brute_force_limit = 11  # n! is manageable up to here

    print(f"Verifying Hertz-Picouleau conjecture for all graphs with n <= {max_n}")
    print(f"Brute force for n <= {brute_force_limit}, random search for n > {brute_force_limit}")
    print("=" * 80)

    all_specs = enumerate_graph_specs(max_n)
    print(f"Total graphs to check: {len(all_specs)}")

    # Count by n
    by_n = defaultdict(list)
    for spec in all_specs:
        graph = parse_graph_spec(spec)
        by_n[graph.n_vertices].append(spec)

    for n in sorted(by_n.keys()):
        print(f"  n={n:2d}: {len(by_n[n]):4d} graphs")

    print()

    verified = 0
    exceptions_found = 0
    failures = []
    total_time = 0

    for spec in all_specs:
        graph = parse_graph_spec(spec)
        n = graph.n_vertices

        if spec in EXCEPTIONS:
            exceptions_found += 1
            print(f"  {spec:30s}  n={n:2d}  KNOWN EXCEPTION (no graceful labeling)")
            continue

        t0 = time.time()

        if n <= brute_force_limit:
            result = brute_force_search(graph)
            method = "brute"
        else:
            # Random search with increasing attempts for larger n
            max_attempts = min(10_000_000, max(100_000, n * n * 10_000))
            result = random_search(graph, max_attempts=max_attempts)
            method = "random"

        dt = time.time() - t0
        total_time += dt

        if result is not None:
            verified += 1
            # Only print details for larger n or slow cases
            if n >= 12 or dt > 1.0:
                print(f"  {spec:30s}  n={n:2d}  VERIFIED ({method}, {dt:.2f}s)  labeling={result[:6]}...")
            elif n >= brute_force_limit:
                print(f"  {spec:30s}  n={n:2d}  VERIFIED ({method}, {dt:.2f}s)")
        else:
            failures.append(spec)
            print(f"  {spec:30s}  n={n:2d}  *** FAILED *** ({method}, {dt:.2f}s, no labeling found)")

    print()
    print("=" * 80)
    print(f"SUMMARY")
    print(f"  Total graphs:      {len(all_specs)}")
    print(f"  Known exceptions:  {exceptions_found}")
    print(f"  Verified (R != 0): {verified}")
    print(f"  Failures:          {len(failures)}")
    print(f"  Total time:        {total_time:.1f}s")

    if failures:
        print(f"\n  FAILURES (need investigation):")
        for f in failures:
            print(f"    {f}")
    else:
        print(f"\n  Conjecture VERIFIED for all non-exceptional graphs with n <= {max_n}")


if __name__ == "__main__":
    main()
