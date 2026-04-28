"""Pattern analysis across graph families for proof strategy discovery.

Tools for finding structural patterns in graceful labelings, ideal reductions,
and polynomial behavior across families of graphs. The goal is to move from
'verified for specific cases' to 'generalizable patterns that suggest proofs'.
"""

from __future__ import annotations

import itertools
from collections import defaultdict
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.math_engine.graphs import DirectedGraph

from src.math_engine.graphs import make_cycle, make_disjoint_union, parse_graph_spec, enumerate_graph_specs
from src.math_engine.labeling import find_all_graceful_labelings, verify_labeling
from src.math_engine.coefficient import compute_coefficient


def analyze_labeling_family(max_n: int = 8) -> dict:
    """Analyze graceful labelings across single cycles C2 through Cmax_n.

    For each cycle, examines:
    - Number of labelings
    - Structure of labelings (differences between consecutive labels)
    - Common patterns across cycles
    - Whether labelings can be 'extended' from smaller cycles

    Returns structured analysis for pattern discovery.
    """
    results = {}

    for n in range(2, max_n + 1):
        graph = make_cycle(n)
        labelings = find_all_graceful_labelings(graph)

        if not labelings:
            results[f"C{n}"] = {
                "n": n,
                "count": 0,
                "has_labeling": False,
            }
            continue

        # Analyze labeling structure
        diff_patterns = []
        for lab in labelings:
            # Consecutive differences in the labeling
            diffs = tuple(lab[i+1] - lab[i] for i in range(n-1))
            diff_patterns.append(diffs)

        # Edge labels for each labeling
        edge_label_sets = []
        for lab in labelings:
            edges = tuple(lab[i] - lab[(i+1) % n] for i in range(n))
            edge_label_sets.append(edges)

        # Check for rotation/reflection relationships
        rotation_classes = _group_by_rotation(labelings, n)

        # Check if any labeling of Cn contains a "sub-labeling" of Cm for m < n
        sub_patterns = _find_sub_patterns(labelings, n)

        results[f"C{n}"] = {
            "n": n,
            "count": len(labelings),
            "has_labeling": True,
            "rotation_classes": len(rotation_classes),
            "labelings_sample": [list(l) for l in labelings[:10]],
            "diff_patterns_sample": [list(d) for d in diff_patterns[:10]],
            "edge_label_sample": [list(e) for e in edge_label_sets[:5]],
            "sub_patterns": sub_patterns,
        }

    # Cross-family analysis
    counts = {k: v["count"] for k, v in results.items()}
    growth_ratios = {}
    prev_count = None
    for k in sorted(results.keys(), key=lambda x: int(x[1:])):
        c = results[k]["count"]
        if prev_count and prev_count > 0 and c > 0:
            growth_ratios[k] = round(c / prev_count, 2)
        prev_count = c

    return {
        "cycles_analyzed": list(results.keys()),
        "per_cycle": results,
        "labeling_counts": counts,
        "growth_ratios": growth_ratios,
    }


def test_labeling_construction(construction_rule: str, max_n: int = 8) -> dict:
    """Test a proposed labeling construction rule across cycles.

    Supports these construction types:
    - "rotation": Try rotating known C_n labelings to get C_{n+1}
    - "extension": Try extending C_n labelings by inserting a new vertex
    - "formula:<expr>": Test a formula-based construction (Python expression)

    Returns which graphs the construction works for and which it fails on.
    """
    results = {"rule": construction_rule, "successes": [], "failures": []}

    if construction_rule == "rotation":
        # For each Cn labeling, check if rotating/shifting gives a Cn+1 labeling
        for n in range(2, max_n):
            graph_n = make_cycle(n)
            graph_n1 = make_cycle(n + 1)
            labelings_n = find_all_graceful_labelings(graph_n)

            found = False
            for lab in labelings_n:
                # Try inserting each value 1..n+1 at each position
                for pos in range(n + 1):
                    for val in range(1, n + 2):
                        new_lab = list(lab)
                        # Shift values >= val up by 1
                        new_lab = [v + 1 if v >= val else v for v in new_lab]
                        new_lab.insert(pos, val)
                        new_lab = tuple(new_lab)
                        if set(new_lab) == set(range(1, n + 2)) and verify_labeling(graph_n1, new_lab):
                            found = True
                            results["successes"].append({
                                "from": f"C{n}", "to": f"C{n+1}",
                                "original": list(lab), "extended": list(new_lab),
                                "inserted_pos": pos, "inserted_val": val,
                            })
                            break
                    if found:
                        break
                if found:
                    break

            if not found:
                results["failures"].append({
                    "from": f"C{n}", "to": f"C{n+1}",
                    "reason": "no extension found from any labeling",
                })

    elif construction_rule == "extension":
        # Same as rotation but more thorough
        return test_labeling_construction("rotation", max_n)

    elif construction_rule.startswith("formula:"):
        # Test a formula: expects Python expression using n, i as variables
        # e.g., "formula:((2*i+1) % n) + 1" defines labeling[i] for cycle Cn
        expr = construction_rule[8:]
        for n in range(2, max_n + 1):
            graph = make_cycle(n)
            try:
                labeling = tuple(eval(expr, {"n": n, "i": i, "__builtins__": {}}) for i in range(n))
                if set(labeling) == set(range(1, n + 1)) and verify_labeling(graph, labeling):
                    results["successes"].append({"graph": f"C{n}", "labeling": list(labeling)})
                else:
                    results["failures"].append({"graph": f"C{n}", "labeling": list(labeling), "reason": "invalid labeling"})
            except Exception as e:
                results["failures"].append({"graph": f"C{n}", "reason": str(e)})

    return results


def compare_ideal_reductions(max_n: int = 5) -> dict:
    """Compare ideal reductions across a family of graphs.

    For each graph up to max_n vertices, computes the ideal reduction
    and analyzes which terms survive, looking for patterns.

    Only feasible for n <= 5.
    """
    from src.math_engine.polynomial import reduce_mod_vanishing_ideal

    results = {}
    for n in range(2, max_n + 1):
        graph = make_cycle(n)
        reduction = reduce_mod_vanishing_ideal(graph)
        results[f"C{n}"] = {
            "is_nonzero": reduction["is_nonzero"],
            "reduced_terms": reduction.get("reduced_terms", 0),
            "method": reduction.get("method", "vanishing_ideal_reduction"),
            "sample_terms": reduction.get("sample_terms", {}),
        }

    # Also try small unions
    union_specs = ["C2+C2", "C2+C3", "C3+C3"]
    for spec in union_specs:
        graph = parse_graph_spec(spec)
        if graph.n_vertices <= max_n:
            reduction = reduce_mod_vanishing_ideal(graph)
            results[spec] = {
                "is_nonzero": reduction["is_nonzero"],
                "reduced_terms": reduction.get("reduced_terms", 0),
                "method": reduction.get("method", "vanishing_ideal_reduction"),
                "sample_terms": reduction.get("sample_terms", {}),
            }

    # Pattern summary
    nonzero = [k for k, v in results.items() if v["is_nonzero"]]
    zero = [k for k, v in results.items() if not v["is_nonzero"]]

    return {
        "graphs_analyzed": list(results.keys()),
        "per_graph": results,
        "nonzero_reduction": nonzero,
        "zero_reduction": zero,
        "pattern_note": (
            f"Nonzero reductions (labeling exists): {nonzero}. "
            f"Zero reductions (no labeling): {zero}. "
            "If a pattern holds: reduction is zero iff graph is C3 or contains C3+C2 as the only components."
        ),
    }


def analyze_labeling_construction_paths(max_n: int = 8) -> dict:
    """Analyze whether graceful labelings can be constructed incrementally.

    For pairs (Cn, Cn+1), (Cn, Cn+2), etc., check if labelings of the
    larger graph can be derived from labelings of the smaller by some
    transformation. This is key to an inductive proof.
    """
    results = {
        "extensions": [],  # Cn -> Cn+1 constructions that work
        "gaps": [],        # Pairs where no construction found
        "transforms": [],  # Discovered transformations
    }

    # Cache all labelings
    all_labelings = {}
    for n in range(2, max_n + 1):
        graph = make_cycle(n)
        all_labelings[n] = find_all_graceful_labelings(graph)

    # For each pair Cn -> Cm where m > n, check for transformations
    for n in range(2, max_n):
        for step in [1, 2, 3]:
            m = n + step
            if m > max_n:
                continue

            lab_n = all_labelings.get(n, [])
            lab_m = all_labelings.get(m, [])

            if not lab_n or not lab_m:
                if lab_m and not lab_n:
                    results["gaps"].append({
                        "from": f"C{n}", "to": f"C{m}",
                        "reason": f"C{n} has no labelings to start from",
                    })
                continue

            # Check: can any Cm labeling be obtained by transforming a Cn labeling?
            found_transform = False

            # Transform 1: subsequence — does any Cm labeling contain a Cn labeling as a subsequence?
            for lab_large in lab_m[:50]:  # cap for performance
                for lab_small in lab_n[:20]:
                    if _is_order_preserving_subsequence(lab_small, lab_large, n, m):
                        results["transforms"].append({
                            "type": "subsequence",
                            "from": f"C{n}", "to": f"C{m}",
                            "small": list(lab_small),
                            "large": list(lab_large),
                        })
                        found_transform = True
                        break
                if found_transform:
                    break

            # Transform 2: value shift — check if Cm labeling = Cn labeling + shift + insert
            if not found_transform:
                for lab_large in lab_m[:30]:
                    for lab_small in lab_n[:10]:
                        transform = _find_insertion_transform(lab_small, lab_large, n, m)
                        if transform:
                            results["transforms"].append({
                                "type": "insertion",
                                "from": f"C{n}", "to": f"C{m}",
                                **transform,
                            })
                            found_transform = True
                            break
                    if found_transform:
                        break

            if found_transform:
                results["extensions"].append({"from": f"C{n}", "to": f"C{m}", "step": step})
            else:
                results["gaps"].append({
                    "from": f"C{n}", "to": f"C{m}",
                    "reason": "no transformation found in sampled labelings",
                })

    return results


def compute_labeling_statistics(max_n: int = 10) -> dict:
    """Compute statistics about labeling counts and structure for pattern discovery.

    Computes: count, coefficient, count/n! ratio, edge label range statistics.
    """
    import math
    results = []

    for n in range(2, max_n + 1):
        graph = make_cycle(n)
        labelings = find_all_graceful_labelings(graph)
        count = len(labelings)

        coeff = compute_coefficient(graph)

        # Edge label statistics
        edge_ranges = []
        for lab in labelings[:100]:
            edges = [lab[i] - lab[(i+1) % n] for i in range(n)]
            edge_ranges.append((min(edges), max(edges)))

        results.append({
            "graph": f"C{n}",
            "n": n,
            "n_edges": n,
            "labeling_count": count,
            "coefficient": coeff,
            "ratio_to_n_factorial": round(count / math.factorial(n), 6) if count > 0 else 0,
            "has_labeling": count > 0,
            "coeff_nonzero": coeff != 0,
            "edge_range_sample": edge_ranges[:5] if edge_ranges else [],
        })

    # Find count pattern
    counts = [(r["n"], r["labeling_count"]) for r in results if r["labeling_count"] > 0]
    ratios = [(r["n"], r["ratio_to_n_factorial"]) for r in results if r["ratio_to_n_factorial"] > 0]

    return {
        "per_cycle": results,
        "labeling_counts": counts,
        "count_ratios": ratios,
        "zero_cases": [r["graph"] for r in results if not r["has_labeling"]],
        "nonzero_coeff_cases": [r["graph"] for r in results if r["coeff_nonzero"]],
        "gap_cases": [r["graph"] for r in results if r["has_labeling"] and not r["coeff_nonzero"]],
    }


# ── Helpers ──

def _group_by_rotation(labelings: list[tuple], n: int) -> list[list[tuple]]:
    """Group labelings by cyclic rotation equivalence."""
    seen = set()
    groups = []
    for lab in labelings:
        canonical = min(tuple(lab[i:] + lab[:i]) for i in range(n))
        if canonical not in seen:
            seen.add(canonical)
            group = []
            for rot in range(n):
                rotated = tuple(lab[rot:] + lab[:rot])
                if rotated in set(labelings):
                    group.append(rotated)
            groups.append(group)
    return groups


def _find_sub_patterns(labelings: list[tuple], n: int) -> dict:
    """Check if labelings contain recognizable sub-patterns."""
    patterns = {}

    # Check for arithmetic progressions
    ap_count = 0
    for lab in labelings:
        for start in range(n):
            for length in range(3, n + 1):
                subseq = [lab[(start + i) % n] for i in range(length)]
                diffs = [subseq[i+1] - subseq[i] for i in range(len(subseq)-1)]
                if len(set(diffs)) == 1:
                    ap_count += 1

    patterns["arithmetic_progressions"] = ap_count

    # Check for monotone runs
    max_run = 0
    for lab in labelings:
        run = 1
        for i in range(n - 1):
            if lab[i+1] > lab[i]:
                run += 1
                max_run = max(max_run, run)
            else:
                run = 1
    patterns["max_monotone_run"] = max_run

    return patterns


def _is_order_preserving_subsequence(small: tuple, large: tuple, n: int, m: int) -> bool:
    """Check if small is an order-preserving subsequence of large (after normalization)."""
    # Normalize both to relative ordering
    def to_ranks(seq):
        sorted_vals = sorted(enumerate(seq), key=lambda x: x[1])
        ranks = [0] * len(seq)
        for rank, (idx, _) in enumerate(sorted_vals):
            ranks[idx] = rank
        return tuple(ranks)

    small_ranks = to_ranks(small)
    large_ranks = to_ranks(large)

    # Check if small_ranks appears as a subsequence pattern in large_ranks
    j = 0
    for i in range(len(large_ranks)):
        if j < len(small_ranks) and large_ranks[i] == small_ranks[j]:
            j += 1
    return j == len(small_ranks)


def _find_insertion_transform(small: tuple, large: tuple, n: int, m: int) -> dict | None:
    """Try to find an insertion transform from small to large labeling."""
    if m != n + 1:
        return None

    # Try removing each element from large and checking if result matches small (after renumbering)
    for remove_pos in range(m):
        remaining = list(large[:remove_pos] + large[remove_pos + 1:])
        removed_val = large[remove_pos]

        # Renumber: shift values > removed_val down by 1
        renumbered = tuple(v - 1 if v > removed_val else v for v in remaining)

        if renumbered == small:
            return {
                "small": list(small),
                "large": list(large),
                "removed_position": remove_pos,
                "removed_value": removed_val,
            }

    return None
