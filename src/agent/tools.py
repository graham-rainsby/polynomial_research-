"""Tool definitions and dispatch for the research agent.

These are the computational tools the Claude agent can call via tool use.
Each tool wraps a function from the math engine.
"""

from __future__ import annotations

import itertools
import json
import signal
import time
import traceback

# Maximum seconds for any single tool call before timeout
TOOL_TIMEOUT_SECONDS = 120

# Module-level reference to the research state, set by the loop before iterations run.
# This allows record_established_finding and record_dead_end to persist across iterations.
_research_state = None


_knowledge_base = None


def set_research_state(state):
    """Set the module-level research state reference. Called by the loop."""
    global _research_state
    _research_state = state


def set_knowledge_base(kb):
    """Set the module-level knowledge base reference. Called by the loop."""
    global _knowledge_base
    _knowledge_base = kb


from src.math_engine.graphs import parse_graph_spec, enumerate_graph_specs
from src.math_engine.coefficient import (
    compute_coefficient,
    compute_coefficient_for_monomial,
    compute_P_values,
    compute_edge_only_coefficient,
    search_edge_only_nonzero_monomial,
)
from src.math_engine.labeling import (
    find_all_graceful_labelings,
    verify_labeling,
    classify_labelings_by_edge_pattern,
)
from src.math_engine.symmetry import analyze_cancellation
from src.math_engine.fields import search_nonzero_primes, compute_coefficient_crt
from src.math_engine.polynomial import (
    find_nonzero_monomials,
    extract_coefficient_symbolic,
    reduce_mod_ideal,
    reduce_mod_vanishing_ideal,
    reduce_mod_vanishing_ideal_modular,
    evaluate_P_on_grid_sample,
    optimized_ideal_reduction,
    analyze_reduced_polynomial_structure,
)
from src.math_engine.pattern_analysis import (
    analyze_labeling_family,
    test_labeling_construction,
    compare_ideal_reductions,
    analyze_labeling_construction_paths,
    compute_labeling_statistics,
)
from src.verification.computational_verifier import (
    cross_verify_coefficient,
    verify_nullstellensatz_conditions,
    full_verification_report,
)


# Tool schema definitions for the Claude API
TOOL_DEFINITIONS = [
    {
        "name": "compute_coefficient",
        "description": (
            "Compute the coefficient of the standard monomial M = x1^(n-1)*...*xn^(n-1) "
            "in the polynomial P = p1*p2 for a given graph. Returns the integer coefficient. "
            "A nonzero result means the Combinatorial Nullstellensatz guarantees a graceful labeling exists."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "graph_spec": {
                    "type": "string",
                    "description": "Graph specification like 'C5', 'C3+C4', 'C2+C2+C3'",
                },
            },
            "required": ["graph_spec"],
        },
    },
    {
        "name": "compute_alternative_monomial",
        "description": (
            "Compute the coefficient of an alternative monomial x1^e1 * x2^e2 * ... * xn^en "
            "in P. Use this to search for monomials with nonzero coefficients when the standard "
            "monomial has coefficient zero. Exponents should sum to n*(n-1)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "graph_spec": {"type": "string", "description": "Graph specification"},
                "exponents": {
                    "type": "array",
                    "items": {"type": "integer"},
                    "description": "List of exponents [e1, e2, ..., en]",
                },
            },
            "required": ["graph_spec", "exponents"],
        },
    },
    {
        "name": "find_nonzero_monomials_at_degree",
        "description": (
            "Find ALL monomials with nonzero coefficients at the target total degree n*(n-1) "
            "in P. WARNING: Only feasible for n <= 5 due to full polynomial expansion. "
            "Returns dict of {exponent_tuple: coefficient}."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "graph_spec": {"type": "string", "description": "Graph specification (n <= 5)"},
            },
            "required": ["graph_spec"],
        },
    },
    {
        "name": "compute_edge_only_coefficient",
        "description": (
            "THESIS STRATEGY: Compute the coefficient of a monomial in p2 ONLY "
            "(the edge-distinctness polynomial, WITHOUT p1). This uses the thesis's key insight: "
            "enforce vertex distinctness through input sets of decreasing size instead of "
            "through the polynomial. The exponents should be a permutation of (n-1, n-2, ..., 1, 0). "
            "The input sets are A_i = {1,...,exponent_i+1}."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "graph_spec": {"type": "string", "description": "Graph specification"},
                "exponents": {
                    "type": "array",
                    "items": {"type": "integer"},
                    "description": "Exponents - should be a permutation of [n-1, n-2, ..., 1, 0]",
                },
            },
            "required": ["graph_spec", "exponents"],
        },
    },
    {
        "name": "search_edge_only_nonzero_monomial",
        "description": (
            "THESIS STRATEGY: Search ALL permutations of (n-1, n-2, ..., 1, 0) as exponents "
            "in the edge-only polynomial p2 to find ANY permutation giving a nonzero coefficient. "
            "This is the most promising approach from the thesis. If ANY permutation gives a "
            "nonzero coefficient, the Nullstellensatz guarantees a graceful labeling exists. "
            "WARNING: n! permutations to check. Feasible for n <= 8."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "graph_spec": {"type": "string", "description": "Graph specification (n <= 8)"},
            },
            "required": ["graph_spec"],
        },
    },
    {
        "name": "find_graceful_labelings",
        "description": (
            "Find all graceful difference labelings for a graph by brute force. "
            "Returns all valid vertex labelings. Feasible for n <= 10."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "graph_spec": {"type": "string", "description": "Graph specification"},
            },
            "required": ["graph_spec"],
        },
    },
    {
        "name": "analyze_cancellation",
        "description": (
            "Decompose the coefficient sum into positive/negative contributions "
            "grouped by automorphism orbits. Reveals WHY the coefficient cancels to zero. "
            "Shows orbit structure, individual P-values, and cancellation patterns."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "graph_spec": {"type": "string", "description": "Graph specification"},
            },
            "required": ["graph_spec"],
        },
    },
    {
        "name": "search_nonzero_primes",
        "description": (
            "Find primes p where the coefficient is nonzero modulo p. "
            "If the coefficient is zero over the integers but nonzero mod some prime, "
            "this reveals the cancellation is specific to integer arithmetic."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "graph_spec": {"type": "string", "description": "Graph specification"},
                "max_prime": {
                    "type": "integer",
                    "description": "Search up to this prime (default 100)",
                    "default": 100,
                },
            },
            "required": ["graph_spec"],
        },
    },
    {
        "name": "verify_nullstellensatz_conditions",
        "description": (
            "Check all conditions of the Combinatorial Nullstellensatz theorem for this graph. "
            "Reports: degree match, set sizes, coefficient value, and whether all conditions are met."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "graph_spec": {"type": "string", "description": "Graph specification"},
            },
            "required": ["graph_spec"],
        },
    },
    {
        "name": "full_verification_report",
        "description": (
            "Generate a comprehensive verification report: cross-verify coefficient, "
            "check labeling existence, verify Nullstellensatz conditions."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "graph_spec": {"type": "string", "description": "Graph specification"},
            },
            "required": ["graph_spec"],
        },
    },
    {
        "name": "classify_labelings",
        "description": (
            "Group graceful labelings by their edge label patterns. "
            "Useful for understanding structural relationships between different solutions."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "graph_spec": {"type": "string", "description": "Graph specification"},
            },
            "required": ["graph_spec"],
        },
    },
    {
        "name": "compute_P_values_for_graph",
        "description": (
            "Compute P(perm) for all permutations. Returns only nonzero values as "
            "(permutation, P_value) pairs. Use for detailed cancellation analysis."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "graph_spec": {"type": "string", "description": "Graph specification"},
            },
            "required": ["graph_spec"],
        },
    },
    {
        "name": "enumerate_graphs",
        "description": (
            "List all disjoint-union-of-cycles graph specifications up to a given vertex count."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "max_vertices": {
                    "type": "integer",
                    "description": "Maximum number of vertices",
                },
            },
            "required": ["max_vertices"],
        },
    },
    {
        "name": "submit_conjecture",
        "description": (
            "Record a mathematical conjecture with supporting evidence. "
            "The conjecture will be logged and tested computationally."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "statement": {
                    "type": "string",
                    "description": "Precise mathematical statement of the conjecture",
                },
                "evidence": {
                    "type": "string",
                    "description": "Summary of evidence supporting the conjecture",
                },
                "test_cases": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Graph specs to test the conjecture against",
                },
            },
            "required": ["statement", "evidence"],
        },
    },
    {
        "name": "submit_proof_step",
        "description": (
            "Submit a deductive proof step for verification. Each step must have "
            "a clear statement and justification."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "statement": {
                    "type": "string",
                    "description": "The mathematical claim being made in this step",
                },
                "justification": {
                    "type": "string",
                    "description": "How this step is justified: 'computation', 'theorem:Name', 'definition', 'deduction from steps X,Y'",
                },
                "details": {
                    "type": "string",
                    "description": "Detailed explanation of the reasoning",
                },
            },
            "required": ["statement", "justification"],
        },
    },
    {
        "name": "record_established_finding",
        "description": (
            "Record a computationally verified finding that future iterations should NOT re-derive. "
            "Use this when you have PROVEN something (not just conjectured). "
            "This persists across iterations so the agent doesn't waste time re-discovering it. "
            "Examples: 'The edge-only polynomial gives false positives for C3', "
            "'Monomial (3,2,0,1) has nonzero coefficient 72 for C4 in P=p1*p2'."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "finding": {
                    "type": "string",
                    "description": "Clear, concise statement of the proven finding. Include specific values.",
                },
            },
            "required": ["finding"],
        },
    },
    {
        "name": "reduce_polynomial_mod_ideal",
        "description": (
            "GENERALIZED NULLSTELLENSATZ (CORRECTED): Reduce P = p1*p2 modulo the vanishing "
            "ideal for {1,...,n}, generated by g_i(x_i) = (x_i-1)(x_i-2)...(x_i-n). "
            "The remainder R satisfies R(a) = P(a) for all grid points a. "
            "If R != 0, then P has a nonzero evaluation on {1,...,n}^n, proving a graceful "
            "labeling exists via the generalized Combinatorial Nullstellensatz (Alon Thm 1.1). "
            "If R = 0, no graceful labeling exists. "
            "NOTE: Previous version used WRONG ideal (x_i^n - x_i) which gave false positives. "
            "This corrected version uses the proper vanishing polynomials and includes "
            "cross-checks verifying R(perm) = P(perm) at sample points. "
            "WARNING: Full polynomial expansion required, only feasible for n <= 5."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "graph_spec": {"type": "string", "description": "Graph specification (n <= 5)"},
            },
            "required": ["graph_spec"],
        },
    },
    {
        "name": "evaluate_P_on_grid",
        "description": (
            "Evaluate P = p1*p2 at points in {1,...,n}^n. First checks all permutations of {1,...,n} "
            "(where graceful labelings live), then samples random grid points. If ANY evaluation is "
            "nonzero, P is not identically zero — proving existence of a graceful labeling. "
            "Feasible for n <= 8 (permutations) or n <= 10 (random sampling)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "graph_spec": {"type": "string", "description": "Graph specification"},
                "sample_size": {
                    "type": "integer",
                    "description": "Number of random grid points to sample (default 1000)",
                    "default": 1000,
                },
            },
            "required": ["graph_spec"],
        },
    },
    {
        "name": "query_knowledge",
        "description": (
            "Search the structured knowledge base for relevant findings, insights, computational results, "
            "or dead ends. Use this to check what's already known before starting new computations. "
            "You can search by tags (e.g., 'monomial', 'cancellation', 'c4') or by entry type."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "tags": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Tags to search for (e.g., ['monomial', 'c4'])",
                },
                "entry_type": {
                    "type": "string",
                    "enum": ["computational_result", "insight", "conjecture", "dead_end", "technique"],
                    "description": "Filter by entry type (optional)",
                },
            },
            "required": ["tags"],
        },
    },
    {
        "name": "analyze_labeling_family",
        "description": (
            "PATTERN DISCOVERY: Analyze graceful labelings across single cycles C2 through Cn. "
            "For each cycle, examines labeling structure, rotation classes, difference patterns, "
            "and cross-family growth. Use this to find patterns that could generalize to a proof."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "max_n": {
                    "type": "integer",
                    "description": "Analyze cycles up to C_max_n (default 8, max 10)",
                    "default": 8,
                },
            },
            "required": [],
        },
    },
    {
        "name": "test_construction_rule",
        "description": (
            "PROOF STRATEGY: Test whether a proposed labeling construction rule works across "
            "a family of graphs. Supports: 'rotation' (extend Cn labeling to Cn+1 by insertion), "
            "'formula:<python_expr>' (test a formula using variables n and i). "
            "If a construction works for ALL graphs, it constitutes a constructive proof."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "construction_rule": {
                    "type": "string",
                    "description": "Rule to test: 'rotation', 'extension', or 'formula:<expr>' where expr uses n,i",
                },
                "max_n": {
                    "type": "integer",
                    "description": "Test up to C_max_n (default 8)",
                    "default": 8,
                },
            },
            "required": ["construction_rule"],
        },
    },
    {
        "name": "compare_ideal_reductions",
        "description": (
            "PATTERN DISCOVERY: Compare ideal reductions P mod (xi^n - xi) across multiple "
            "graphs to find patterns in which terms survive. If we can characterize WHY the "
            "reduction is nonzero for graceful graphs, that's the path to a proof. Max n=5."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "max_n": {
                    "type": "integer",
                    "description": "Analyze graphs up to this vertex count (max 5)",
                    "default": 5,
                },
            },
            "required": [],
        },
    },
    {
        "name": "find_construction_paths",
        "description": (
            "INDUCTIVE PROOF: Analyze whether graceful labelings of larger cycles can be "
            "derived from smaller ones by transformation (insertion, subsequence, etc.). "
            "If Cn labelings can always be extended to Cn+k, this gives an inductive proof. "
            "Reports which transitions work and which have gaps."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "max_n": {
                    "type": "integer",
                    "description": "Analyze up to C_max_n (default 8)",
                    "default": 8,
                },
            },
            "required": [],
        },
    },
    {
        "name": "labeling_statistics",
        "description": (
            "PATTERN DISCOVERY: Compute detailed statistics about labeling counts and structure "
            "across single cycles. Includes count/n! ratios, coefficient values, edge label ranges. "
            "Look for growth patterns that suggest existence for all n."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "max_n": {
                    "type": "integer",
                    "description": "Compute statistics up to C_max_n (default 10)",
                    "default": 10,
                },
            },
            "required": [],
        },
    },
    {
        "name": "set_research_plan",
        "description": (
            "SET YOUR RESEARCH PLAN FOR THE NEXT ITERATION. This is critical — it's how you "
            "maintain direction across iterations. Your plan will be injected into the next "
            "iteration's prompt so you don't have to re-derive what to do.\n\n"
            "Your plan should include:\n"
            "1. GOAL: What are you trying to prove/discover?\n"
            "2. APPROACH: What specific method are you using?\n"
            "3. NEXT STEP: The EXACT computation or analysis to run next\n"
            "4. IF-THEN: What to do based on the result (e.g., 'if construction works for C8, "
            "try C9; if it fails, try a different insertion point')\n\n"
            "Call this at the END of every iteration."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "plan": {
                    "type": "string",
                    "description": "Your research plan. Be specific and actionable.",
                },
                "strategy": {
                    "type": "string",
                    "description": "Which strategy this plan belongs to (e.g., 'constructive_proof', 'inductive', 'algebraic')",
                },
                "priority_tools": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Which tools to use first in the next iteration",
                },
            },
            "required": ["plan"],
        },
    },
    {
        "name": "request_new_tool",
        "description": (
            "REQUEST A NEW COMPUTATIONAL TOOL. Use this when you need to perform a computation "
            "that no existing tool supports. Describe precisely: (1) what the tool should compute, "
            "(2) the mathematical definition, (3) what inputs it needs, (4) why you need it for "
            "your current research direction. Tool requests are logged and may be implemented "
            "between sessions. This is MUCH better than repeatedly trying workarounds with "
            "existing tools — if you can't compute what you need, REQUEST IT."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Suggested name for the tool (e.g., 'compute_ideal_membership')",
                },
                "description": {
                    "type": "string",
                    "description": "What the tool should compute. Be mathematically precise.",
                },
                "inputs": {
                    "type": "string",
                    "description": "What inputs the tool needs (e.g., 'graph_spec, polynomial expression')",
                },
                "motivation": {
                    "type": "string",
                    "description": "Why you need this — what research question would it answer?",
                },
            },
            "required": ["name", "description", "motivation"],
        },
    },
    {
        "name": "record_procedure",
        "description": (
            "SAVE A LEARNED PROCEDURE. When you discover a technique that WORKS on a specific case, "
            "record it as a reusable procedure. This is critical — procedures are injected into future "
            "iterations as actionable directives, not passive findings.\n\n"
            "Example: You discover that reducing P mod (x_i^n - x_i) proves C4 has a graceful labeling. "
            "Record this as a procedure with preconditions ('graph has zero standard coefficient'), "
            "steps ('1. Compute reduce_polynomial_mod_ideal', '2. Check if result is nonzero'), "
            "and expected outcome ('nonzero reduction proves labeling exists via generalized Nullstellensatz').\n\n"
            "Good procedures are SPECIFIC and ACTIONABLE — not 'try things' but 'do X, then Y, expect Z'."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Short name for the procedure (e.g., 'ideal_reduction_proof', 'extension_construction')",
                },
                "preconditions": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "When to apply this procedure (e.g., ['graph has zero standard monomial coefficient', 'n <= 5'])",
                },
                "steps": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Ordered steps to execute (e.g., ['Call reduce_polynomial_mod_ideal for the graph', 'If nonzero, record as proven via generalized Nullstellensatz'])",
                },
                "expected_outcome": {
                    "type": "string",
                    "description": "What success looks like (e.g., 'Nonzero reduction proves graceful labeling exists')",
                },
                "applicable_to": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Graph specs this has been tested on (e.g., ['C4', 'C2+C3'])",
                },
                "follow_up": {
                    "type": "string",
                    "description": "What to try next after this procedure succeeds (e.g., 'Apply to C5, C6, ...')",
                },
            },
            "required": ["name", "preconditions", "steps", "expected_outcome"],
        },
    },
    {
        "name": "list_procedures",
        "description": (
            "List all learned procedures with their success/failure rates. "
            "Check this BEFORE starting a new approach — a procedure may already exist. "
            "Procedures are ranked by reliability (success rate)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "report_procedure_outcome",
        "description": (
            "Report the outcome of applying a procedure to a specific case. "
            "This updates the procedure's track record and may generate follow-up suggestions. "
            "ALWAYS call this after applying a procedure, whether it succeeded or failed."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "procedure_id": {
                    "type": "integer",
                    "description": "The procedure ID (from list_procedures)",
                },
                "case": {
                    "type": "string",
                    "description": "The graph spec this was applied to (e.g., 'C5')",
                },
                "success": {
                    "type": "boolean",
                    "description": "Whether the procedure achieved its expected outcome",
                },
                "details": {
                    "type": "string",
                    "description": "What happened (e.g., 'reduction was nonzero with 45 terms')",
                },
            },
            "required": ["procedure_id", "case", "success"],
        },
    },
    {
        "name": "modular_ideal_reduction",
        "description": (
            "SYMBOLIC IDEAL REDUCTION mod prime — the key structural analysis tool. "
            "Computes R = P mod vanishing ideal in GF(p) using fast dense numpy arrays. "
            "Returns the FULL set of surviving monomials in R with their coefficients mod p. "
            "This gives the actual algebraic structure of R — which monomials survive, "
            "degree distributions, term counts. Use this to study WHY R is nonzero. "
            "Feasible up to n=7 (vs n=4 for exact symbolic). "
            "If R != 0 mod p for ANY prime, then R != 0 over Z (labeling exists). "
            "Compare results across different primes and graphs to find structural patterns. "
            "KEY DATA: term counts, degree distributions, which monomials always survive."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "graph_spec": {"type": "string", "description": "Graph specification (feasible up to n=7)"},
                "prime": {
                    "type": "integer",
                    "description": "Prime to work in (default 97, must be > n)",
                    "default": 97,
                },
            },
            "required": ["graph_spec"],
        },
    },
    {
        "name": "optimized_ideal_reduction",
        "description": (
            "FAST IDEAL REDUCTION TEST for n >= 5. Tests whether R = P mod vanishing ideal is "
            "nonzero WITHOUT full symbolic polynomial expansion. Uses numerical evaluation: "
            "P(perm) at all permutations of {1,...,n} (fast integer arithmetic). "
            "If any P(perm) != 0, then R != 0, proving graceful labeling exists via "
            "generalized Nullstellensatz. Also provides: cancellation analysis, modular "
            "verification (coefficient mod primes), graceful labeling enumeration. "
            "Feasible for n <= 11 (vs n <= 5 for symbolic reduction). "
            "Use this for gap cases (C4, C7, C2+C4, etc.) where the standard coefficient is zero "
            "but graceful labelings exist."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "graph_spec": {"type": "string", "description": "Graph specification (feasible up to n=11)"},
            },
            "required": ["graph_spec"],
        },
    },
    {
        "name": "analyze_reduced_polynomial_structure",
        "description": (
            "PATTERN DISCOVERY: Analyze the structure of R = P mod vanishing ideal across "
            "multiple graph families. For n <= 4, does full symbolic reduction and extracts: "
            "term counts, degree distributions, which monomials survive, coefficient magnitudes. "
            "For n > 4, falls back to numerical analysis. Compares structure across graphs "
            "with and without graceful labelings. Use this to find algebraic invariants that "
            "distinguish graphs with labelings from those without — the key to a general proof."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "max_n": {
                    "type": "integer",
                    "description": "Max vertices to analyze (default 5, max 7 — symbolic for n<=5, numerical for n>5)",
                    "default": 5,
                },
            },
            "required": [],
        },
    },
    {
        "name": "get_monomial_coefficients",
        "description": (
            "Get the coefficient of SPECIFIC monomials in R = P mod vanishing ideal, in GF(prime). "
            "This lets you query exact monomial coefficients without needing the full term list. "
            "Works up to n=7. Provide a list of exponent tuples and get their coefficients mod p. "
            "Use this to track specific monomial families (like the staircase) across different graphs."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "graph_spec": {"type": "string", "description": "Graph specification (e.g. 'C5', 'C3+C4')"},
                "monomials": {
                    "type": "array",
                    "items": {
                        "type": "array",
                        "items": {"type": "integer"},
                    },
                    "description": "List of exponent tuples, e.g. [[3,2,1,0], [0,1,2,3]]",
                },
                "prime": {
                    "type": "integer",
                    "description": "Prime to work in (default 97, must be > n)",
                    "default": 97,
                },
            },
            "required": ["graph_spec", "monomials"],
        },
    },
    {
        "name": "get_monomial_family_across_primes",
        "description": (
            "Check monomial coefficients across MULTIPLE primes to determine if the integer "
            "coefficient is likely nonzero. A monomial nonzero mod all tested primes almost "
            "certainly has nonzero integer coefficient. Returns per-monomial results with "
            "coefficient mod each prime and a 'likely_nonzero' flag. "
            "KEY USE: Check if the staircase monomial (n-1, n-2, ..., 1, 0) is nonzero "
            "across primes for different graphs."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "graph_spec": {"type": "string", "description": "Graph specification"},
                "monomials": {
                    "type": "array",
                    "items": {
                        "type": "array",
                        "items": {"type": "integer"},
                    },
                    "description": "List of exponent tuples",
                },
                "primes": {
                    "type": "array",
                    "items": {"type": "integer"},
                    "description": "Primes to check (default [97, 101, 103])",
                },
            },
            "required": ["graph_spec", "monomials"],
        },
    },
    {
        "name": "record_dead_end",
        "description": (
            "Record an approach that has been tried and definitively ruled out. "
            "Future iterations will see this and skip the approach. "
            "Use when an approach is PROVEN not to work, not just when one test failed."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "approach": {
                    "type": "string",
                    "description": "The approach that was tried",
                },
                "reason": {
                    "type": "string",
                    "description": "Why it definitively doesn't work",
                },
            },
            "required": ["approach", "reason"],
        },
    },
]


class _ToolTimeout(Exception):
    pass


def _timeout_handler(signum, frame):
    raise _ToolTimeout(f"Tool call timed out after {TOOL_TIMEOUT_SECONDS}s")


def dispatch_tool(tool_name: str, tool_input: dict) -> str:
    """Execute a tool call and return the result as a string.

    Each tool call is limited to TOOL_TIMEOUT_SECONDS to prevent runaway computations.
    """
    t0 = time.time()
    # Set alarm for timeout
    old_handler = signal.signal(signal.SIGALRM, _timeout_handler)
    signal.alarm(TOOL_TIMEOUT_SECONDS)
    try:
        result = _dispatch_impl(tool_name, tool_input)
        elapsed = time.time() - t0
        if isinstance(result, dict):
            result["_computation_time_seconds"] = round(elapsed, 3)
        return json.dumps(result, indent=2, default=str)
    except _ToolTimeout:
        elapsed = time.time() - t0
        return json.dumps({
            "error": f"Computation timed out after {elapsed:.0f}s. Try a smaller graph or simpler computation.",
            "tool": tool_name,
            "input": tool_input,
        }, indent=2)
    except Exception as e:
        return json.dumps({
            "error": str(e),
            "traceback": traceback.format_exc(),
            "tool": tool_name,
            "input": tool_input,
        }, indent=2)
    finally:
        signal.alarm(0)  # Cancel the alarm
        signal.signal(signal.SIGALRM, old_handler)


def _dispatch_impl(tool_name: str, tool_input: dict) -> dict:
    """Route tool calls to math engine functions."""

    if tool_name == "compute_coefficient":
        graph = parse_graph_spec(tool_input["graph_spec"])
        coeff = compute_coefficient(graph)
        return {
            "graph": graph.name,
            "n_vertices": graph.n_vertices,
            "coefficient": coeff,
            "nonzero": coeff != 0,
        }

    elif tool_name == "compute_alternative_monomial":
        graph = parse_graph_spec(tool_input["graph_spec"])
        exponents = tuple(tool_input["exponents"])
        from fractions import Fraction
        result = compute_coefficient_for_monomial(graph, exponents)
        return {
            "graph": graph.name,
            "exponents": list(exponents),
            "coefficient": str(result) if result.denominator != 1 else int(result),
            "is_integer": result.denominator == 1,
            "nonzero": result != 0,
        }

    elif tool_name == "compute_edge_only_coefficient":
        graph = parse_graph_spec(tool_input["graph_spec"])
        exponents = tuple(tool_input["exponents"])
        from fractions import Fraction
        result = compute_edge_only_coefficient(graph, exponents)
        return {
            "graph": graph.name,
            "polynomial": "p2_only (edge distinctness)",
            "exponents": list(exponents),
            "coefficient": str(result) if result.denominator != 1 else int(result),
            "is_integer": result.denominator == 1,
            "nonzero": result != 0,
            "note": "If nonzero and exponents are a permutation of (n-1,...,0), Nullstellensatz applies with sets A_i={1,...,e_i+1}",
        }

    elif tool_name == "search_edge_only_nonzero_monomial":
        graph = parse_graph_spec(tool_input["graph_spec"])
        n = graph.n_vertices
        if n > 8:
            return {"error": f"Graph has {n} vertices; search over {n}! permutations is too expensive (max 8)"}
        results = search_edge_only_nonzero_monomial(graph)
        return {
            "graph": graph.name,
            "polynomial": "p2_only (edge distinctness)",
            "base_exponents": list(range(n - 1, -1, -1)),
            "n_permutations_checked": len(set(itertools.permutations(range(n - 1, -1, -1)))),
            "nonzero_count": len(results),
            "nonzero_monomials": [
                {"exponents": list(exp), "coefficient": str(coeff) if coeff.denominator != 1 else int(coeff)}
                for exp, coeff in results[:30]  # cap output
            ],
            "has_nonzero": len(results) > 0,
            "nullstellensatz_applies": len(results) > 0,
            "truncated": len(results) > 30,
        }

    elif tool_name == "find_nonzero_monomials_at_degree":
        graph = parse_graph_spec(tool_input["graph_spec"])
        if graph.n_vertices > 5:
            return {"error": f"Graph has {graph.n_vertices} vertices; max supported is 5"}
        monomials = find_nonzero_monomials(graph)
        return {
            "graph": graph.name,
            "total_degree": graph.n_vertices * (graph.n_vertices - 1),
            "nonzero_monomial_count": len(monomials),
            "monomials": {str(k): v for k, v in sorted(monomials.items())},
        }

    elif tool_name == "find_graceful_labelings":
        graph = parse_graph_spec(tool_input["graph_spec"])
        labelings = find_all_graceful_labelings(graph)
        return {
            "graph": graph.name,
            "count": len(labelings),
            "labelings": [list(l) for l in labelings[:50]],  # cap at 50
            "truncated": len(labelings) > 50,
        }

    elif tool_name == "analyze_cancellation":
        graph = parse_graph_spec(tool_input["graph_spec"])
        analysis = analyze_cancellation(graph)
        # Convert tuple keys to strings for JSON serialization
        for orbit in analysis.get("orbit_analysis", []):
            if "values" in orbit:
                orbit["values"] = {
                    str(list(k)): v
                    for k, v in list(orbit["values"].items())[:20]
                }
                if len(orbit["values"]) >= 20:
                    orbit["values_truncated"] = True
        return analysis

    elif tool_name == "search_nonzero_primes":
        graph = parse_graph_spec(tool_input["graph_spec"])
        max_prime = tool_input.get("max_prime", 100)
        primes = search_nonzero_primes(graph, max_prime)
        return {
            "graph": graph.name,
            "max_prime_searched": max_prime,
            "nonzero_primes": [{"prime": p, "coefficient_mod_p": c} for p, c in primes],
            "count": len(primes),
        }

    elif tool_name == "verify_nullstellensatz_conditions":
        graph = parse_graph_spec(tool_input["graph_spec"])
        return verify_nullstellensatz_conditions(graph)

    elif tool_name == "full_verification_report":
        graph = parse_graph_spec(tool_input["graph_spec"])
        return full_verification_report(graph)

    elif tool_name == "classify_labelings":
        graph = parse_graph_spec(tool_input["graph_spec"])
        groups = classify_labelings_by_edge_pattern(graph)
        return {
            "graph": graph.name,
            "n_edge_patterns": len(groups),
            "patterns": {
                str(k): [list(l) for l in v]
                for k, v in list(groups.items())[:20]
            },
        }

    elif tool_name == "compute_P_values_for_graph":
        graph = parse_graph_spec(tool_input["graph_spec"])
        values = compute_P_values(graph)
        return {
            "graph": graph.name,
            "nonzero_count": len(values),
            "values": [
                {"permutation": list(p), "P_value": v}
                for p, v in values[:100]  # cap
            ],
            "truncated": len(values) > 100,
        }

    elif tool_name == "enumerate_graphs":
        specs = enumerate_graph_specs(tool_input["max_vertices"])
        return {"max_vertices": tool_input["max_vertices"], "graphs": specs}

    elif tool_name == "submit_conjecture":
        return {
            "status": "recorded",
            "statement": tool_input["statement"],
            "evidence": tool_input["evidence"],
            "test_cases": tool_input.get("test_cases", []),
        }

    elif tool_name == "submit_proof_step":
        return {
            "status": "recorded",
            "statement": tool_input["statement"],
            "justification": tool_input["justification"],
            "details": tool_input.get("details", ""),
        }

    elif tool_name == "analyze_labeling_family":
        max_n = min(tool_input.get("max_n", 8), 10)
        return analyze_labeling_family(max_n)

    elif tool_name == "test_construction_rule":
        rule = tool_input["construction_rule"]
        max_n = min(tool_input.get("max_n", 8), 10)
        return test_labeling_construction(rule, max_n)

    elif tool_name == "compare_ideal_reductions":
        max_n = min(tool_input.get("max_n", 5), 5)
        return compare_ideal_reductions(max_n)

    elif tool_name == "find_construction_paths":
        max_n = min(tool_input.get("max_n", 8), 10)
        return analyze_labeling_construction_paths(max_n)

    elif tool_name == "labeling_statistics":
        max_n = min(tool_input.get("max_n", 10), 10)
        return compute_labeling_statistics(max_n)

    elif tool_name == "reduce_polynomial_mod_ideal":
        graph = parse_graph_spec(tool_input["graph_spec"])
        if graph.n_vertices > 5:
            return {"error": f"Graph has {graph.n_vertices} vertices; max supported is 5 for ideal reduction"}
        return reduce_mod_ideal(graph)

    elif tool_name == "evaluate_P_on_grid":
        graph = parse_graph_spec(tool_input["graph_spec"])
        sample_size = tool_input.get("sample_size", 1000)
        return evaluate_P_on_grid_sample(graph, sample_size)

    elif tool_name == "query_knowledge":
        if _knowledge_base is None:
            return {"error": "Knowledge base not initialized"}
        tags = tool_input["tags"]
        entry_type = tool_input.get("entry_type")
        if entry_type:
            entries = _knowledge_base.get_entries_by_type(entry_type)
            # Filter by tags
            entries = [
                e for e in entries
                if any(t in json.loads(e["tags"]) for t in tags)
            ]
        else:
            entries = _knowledge_base.get_entries_by_tags(tags)
        return {
            "count": len(entries),
            "entries": [
                {
                    "type": e["entry_type"],
                    "content": e["content"][:300],
                    "tags": json.loads(e["tags"]),
                    "confidence": e["confidence"],
                }
                for e in entries[:15]
            ],
        }

    elif tool_name == "set_research_plan":
        plan = tool_input["plan"]
        strategy = tool_input.get("strategy", "")
        priority_tools = tool_input.get("priority_tools", [])
        # Store in the research state
        if _research_state is not None:
            _research_state.research_plan = plan
            if strategy:
                _research_state.current_strategy = strategy
        # Also persist to a file for cross-session continuity
        import os
        plan_path = os.path.join("data", "research_plan.md")
        os.makedirs("data", exist_ok=True)
        with open(plan_path, "w") as f:
            f.write(f"# Research Plan\n\n")
            f.write(f"**Strategy**: {strategy}\n\n")
            f.write(f"**Priority tools**: {', '.join(priority_tools)}\n\n")
            f.write(plan)
        return {
            "status": "plan_set",
            "message": "Research plan saved. It will be injected into the next iteration's prompt.",
            "plan_preview": plan[:200],
        }

    elif tool_name == "request_new_tool":
        request = {
            "name": tool_input["name"],
            "description": tool_input["description"],
            "inputs": tool_input.get("inputs", ""),
            "motivation": tool_input["motivation"],
        }
        # Store in knowledge base as a technique request
        if _knowledge_base is not None:
            _knowledge_base.add_entry(
                "technique",
                f"TOOL REQUEST: {tool_input['name']} — {tool_input['description'][:300]}. "
                f"Motivation: {tool_input['motivation'][:200]}",
                tags=["tool_request", "needed"],
                confidence="requested",
            )
        # Also write to a file so it's easy to find
        import os
        requests_path = os.path.join("data", "tool_requests.jsonl")
        os.makedirs("data", exist_ok=True)
        with open(requests_path, "a") as f:
            f.write(json.dumps(request) + "\n")
        return {
            "status": "recorded",
            "message": "Tool request logged. It may be implemented between sessions. "
                       "In the meantime, try a different approach or use existing tools creatively.",
            **request,
        }

    elif tool_name == "record_procedure":
        if _knowledge_base is None:
            return {"error": "Knowledge base not initialized"}
        entry_id, proc_id = _knowledge_base.add_procedure(
            name=tool_input["name"],
            preconditions=tool_input["preconditions"],
            steps=tool_input["steps"],
            expected_outcome=tool_input["expected_outcome"],
            applicable_to=tool_input.get("applicable_to", []),
            tags=_knowledge_base._auto_tag(tool_input["name"] + " " + tool_input["expected_outcome"]),
            follow_up=tool_input.get("follow_up"),
            iteration=_research_state.iteration_count if _research_state else 0,
        )
        return {
            "status": "procedure_saved",
            "procedure_id": proc_id,
            "name": tool_input["name"],
            "message": "Procedure saved. It will appear as an actionable directive in future iterations. "
                       "Apply it to cases and report outcomes with report_procedure_outcome.",
        }

    elif tool_name == "list_procedures":
        if _knowledge_base is None:
            return {"error": "Knowledge base not initialized"}
        procedures = _knowledge_base.get_active_procedures()
        if not procedures:
            return {"count": 0, "procedures": [], "message": "No procedures recorded yet. "
                    "When you discover a technique that works, save it with record_procedure."}
        return {
            "count": len(procedures),
            "procedures": [
                {
                    "id": p["id"],
                    "name": p["name"],
                    "preconditions": p["preconditions"],
                    "steps": p["steps"],
                    "expected_outcome": p["expected_outcome"],
                    "success_count": p["success_count"],
                    "failure_count": p["failure_count"],
                    "success_cases": p["success_cases"],
                    "failure_cases": p["failure_cases"],
                    "follow_up": p.get("follow_up"),
                }
                for p in procedures
            ],
        }

    elif tool_name == "report_procedure_outcome":
        if _knowledge_base is None:
            return {"error": "Knowledge base not initialized"}
        follow_up = _knowledge_base.record_procedure_outcome(
            procedure_id=tool_input["procedure_id"],
            case=tool_input["case"],
            success=tool_input["success"],
            details=tool_input.get("details", ""),
        )
        result = {
            "status": "outcome_recorded",
            "procedure_id": tool_input["procedure_id"],
            "case": tool_input["case"],
            "success": tool_input["success"],
        }
        if follow_up:
            result["follow_up"] = follow_up
            result["message"] = follow_up.get("suggestion", "")
        return result

    elif tool_name == "modular_ideal_reduction":
        graph = parse_graph_spec(tool_input["graph_spec"])
        prime = tool_input.get("prime", 97)
        if graph.n_vertices > 7:
            return {"error": f"Graph has {graph.n_vertices} vertices; max supported is 7 for modular reduction"}
        return reduce_mod_vanishing_ideal_modular(graph, prime)

    elif tool_name == "optimized_ideal_reduction":
        graph = parse_graph_spec(tool_input["graph_spec"])
        if graph.n_vertices > 11:
            return {"error": f"Graph has {graph.n_vertices} vertices; max supported is 11 for optimized reduction"}
        return optimized_ideal_reduction(graph)

    elif tool_name == "analyze_reduced_polynomial_structure":
        max_n = min(tool_input.get("max_n", 5), 7)
        return analyze_reduced_polynomial_structure(max_n)

    elif tool_name == "get_monomial_coefficients":
        graph = parse_graph_spec(tool_input["graph_spec"])
        monomials = [tuple(m) for m in tool_input["monomials"]]
        prime = tool_input.get("prime", 97)
        if graph.n_vertices > 7:
            return {"error": f"Graph has {graph.n_vertices} vertices; max supported is 7"}
        from src.math_engine.polynomial import get_monomial_coefficients as _get_mono
        return _get_mono(graph, monomials, prime)

    elif tool_name == "get_monomial_family_across_primes":
        graph = parse_graph_spec(tool_input["graph_spec"])
        monomials = [tuple(m) for m in tool_input["monomials"]]
        primes = tool_input.get("primes", [97, 101, 103])
        if graph.n_vertices > 7:
            return {"error": f"Graph has {graph.n_vertices} vertices; max supported is 7"}
        from src.math_engine.polynomial import get_monomial_family_across_primes as _get_family
        return _get_family(graph, monomials, primes)

    elif tool_name == "record_established_finding":
        finding = tool_input["finding"]
        if _research_state is not None:
            if finding not in _research_state.established_findings:
                _research_state.established_findings.append(finding)
        # Also write to knowledge base
        if _knowledge_base is not None:
            tags = _knowledge_base._auto_tag(finding)
            tags.append("established")
            _knowledge_base.add_entry("insight", finding, tags=tags, confidence="verified")
        return {
            "status": "recorded",
            "finding": finding,
            "note": "This finding will persist across iterations. Future iterations will see it and skip re-derivation.",
        }

    elif tool_name == "record_dead_end":
        summary = f"{tool_input['approach']}: {tool_input['reason']}"
        if _research_state is not None:
            if summary not in _research_state.dead_ends:
                _research_state.dead_ends.append(summary)
        # Also write to knowledge base
        if _knowledge_base is not None:
            tags = _knowledge_base._auto_tag(summary)
            tags.append("dead_end")
            _knowledge_base.add_entry("dead_end", summary, tags=tags)
        return {
            "status": "recorded",
            "approach": tool_input["approach"],
            "reason": tool_input["reason"],
            "note": "This dead end will persist across iterations. Future iterations will skip this approach.",
        }

    else:
        return {"error": f"Unknown tool: {tool_name}"}
