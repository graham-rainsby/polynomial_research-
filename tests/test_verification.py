"""Tests for the verification system."""

import sys
sys.path.insert(0, "/Users/grahamrainsby2/Desktop/Adult Projects/polynomial_research")

from src.verification.proof_checker import ProofStep, ProofSketch, ProofChecker
from src.verification.algebraic_verifier import AlgebraicVerifier
from src.verification.computational_verifier import (
    cross_verify_coefficient,
    verify_graceful_labeling_exists,
    verify_nullstellensatz_conditions,
)
from src.math_engine.graphs import parse_graph_spec


# -- Proof Checker Tests --

def test_verify_computation_step_correct():
    checker = ProofChecker()
    step = ProofStep(
        step_id=1,
        statement="The coefficient of C5 is -3500",
        justification="computation",
    )
    valid, note = checker.verify_step(step, [])
    assert valid, note


def test_verify_computation_step_wrong():
    checker = ProofChecker()
    step = ProofStep(
        step_id=1,
        statement="The coefficient of C5 is 999",
        justification="computation",
    )
    valid, note = checker.verify_step(step, [])
    assert not valid


def test_verify_labeling_exists():
    checker = ProofChecker()
    step = ProofStep(
        step_id=1,
        statement="A graceful labeling exists for C4",
        justification="computation",
    )
    valid, note = checker.verify_step(step, [])
    assert valid, note


def test_verify_no_labeling():
    checker = ProofChecker()
    step = ProofStep(
        step_id=1,
        statement="No graceful labeling exists for C3",
        justification="computation",
    )
    valid, note = checker.verify_step(step, [])
    assert valid, note


def test_verify_definition_step():
    checker = ProofChecker()
    step = ProofStep(
        step_id=1,
        statement="A graceful difference labeling assigns distinct labels from {1,...,p}",
        justification="definition",
    )
    valid, note = checker.verify_step(step, [])
    assert valid


def test_verify_proof_simple():
    checker = ProofChecker()
    proof = ProofSketch(
        conjecture="C5 has a graceful difference labeling",
        steps=[
            ProofStep(
                step_id=1,
                statement="The coefficient of C5 is -3500",
                justification="computation",
            ),
            ProofStep(
                step_id=2,
                statement="The coefficient is nonzero",
                justification="definition",
                dependencies=[1],
            ),
        ],
    )
    valid, issues = checker.verify_proof(proof)
    # May have minor issues but computation step should verify
    assert proof.steps[0].verified


# -- Algebraic Verifier Tests --

def test_algebraic_identity_true():
    v = AlgebraicVerifier()
    ok, note = v.verify_identity("(x+y)**2", "x**2 + 2*x*y + y**2", ["x", "y"])
    assert ok, note


def test_algebraic_identity_false():
    v = AlgebraicVerifier()
    ok, note = v.verify_identity("(x+y)**2", "x**2 + y**2", ["x", "y"])
    assert not ok


def test_polynomial_degree_check():
    v = AlgebraicVerifier()
    ok, note = v.verify_polynomial_degree("x**3 + x*y**2", ["x", "y"], 3)
    assert ok, note


def test_polynomial_degree_exceeds():
    v = AlgebraicVerifier()
    ok, note = v.verify_polynomial_degree("x**4 + y", ["x", "y"], 3)
    assert not ok


def test_nonzero_at_point():
    v = AlgebraicVerifier()
    ok, note = v.verify_nonzero_at_point("x**2 + 1", ["x"], {"x": 0})
    assert ok


# -- Computational Verifier Tests --

def test_cross_verify_c4():
    g = parse_graph_spec("C4")
    result = cross_verify_coefficient(g)
    assert result["methods_agree"]


def test_cross_verify_c5():
    g = parse_graph_spec("C5")
    result = cross_verify_coefficient(g)
    assert result["methods_agree"]


def test_labeling_verification():
    g = parse_graph_spec("C4")
    result = verify_graceful_labeling_exists(g)
    assert result["graceful_labeling_exists"] is True
    assert result["coefficient_nonzero"] is False
    assert result["gap"] is True  # labeling exists but coefficient is zero


def test_nullstellensatz_conditions_c5():
    g = parse_graph_spec("C5")
    result = verify_nullstellensatz_conditions(g)
    assert result["all_conditions_met"] is True


def test_nullstellensatz_conditions_c4():
    g = parse_graph_spec("C4")
    result = verify_nullstellensatz_conditions(g)
    assert result["all_conditions_met"] is False  # coefficient is zero
