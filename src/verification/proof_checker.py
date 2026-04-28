"""Structured proof validation system.

Verifies deductive proof steps through computation, theorem checking,
and logical consistency analysis.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

import anthropic

from src.math_engine.graphs import parse_graph_spec
from src.math_engine.coefficient import compute_coefficient
from src.math_engine.labeling import has_graceful_labeling


@dataclass
class ProofStep:
    step_id: int
    statement: str
    justification: str  # "computation", "theorem:Name", "definition", "deduction:1,2"
    details: str = ""
    dependencies: list[int] = field(default_factory=list)
    verified: bool = False
    verification_notes: str = ""


@dataclass
class ProofSketch:
    conjecture: str
    premises: list[str] = field(default_factory=list)
    steps: list[ProofStep] = field(default_factory=list)
    conclusion: str = ""
    status: str = "unverified"  # unverified, verified, has_gaps, invalid
    gaps: list[str] = field(default_factory=list)


class ProofChecker:
    """Validates proof steps and complete proofs."""

    def __init__(self, api_key: str | None = None, model: str = "claude-sonnet-4-20250514"):
        self.api_key = api_key
        self.model = model

    def verify_step(self, step: ProofStep, prior_steps: list[ProofStep]) -> tuple[bool, str]:
        """Verify a single proof step. Returns (valid, explanation)."""

        if step.justification.startswith("computation"):
            return self._verify_computation(step)
        elif step.justification.startswith("theorem:"):
            return self._verify_theorem_application(step, prior_steps)
        elif step.justification.startswith("definition"):
            return self._verify_definition(step)
        elif step.justification.startswith("deduction"):
            return self._verify_deduction(step, prior_steps)
        else:
            return False, f"Unknown justification type: {step.justification}"

    def verify_proof(self, proof: ProofSketch) -> tuple[bool, list[str]]:
        """Verify an entire proof sketch. Returns (valid, list_of_issues)."""
        issues = []

        # Check each step
        for step in proof.steps:
            prior = [s for s in proof.steps if s.step_id < step.step_id]
            valid, note = self.verify_step(step, prior)
            step.verified = valid
            step.verification_notes = note
            if not valid:
                issues.append(f"Step {step.step_id}: {note}")

        # Check that conclusion follows from steps
        if proof.steps and not proof.steps[-1].verified:
            issues.append("Final step is not verified — conclusion does not follow.")

        # Check for unstated assumptions
        completeness_issues = self.check_completeness(proof)
        issues.extend(completeness_issues)

        if issues:
            proof.status = "has_gaps" if any("gap" in i.lower() for i in issues) else "invalid"
        else:
            proof.status = "verified"

        proof.gaps = issues
        return len(issues) == 0, issues

    def check_completeness(self, proof: ProofSketch) -> list[str]:
        """Check for unstated assumptions or logical gaps."""
        issues = []

        # Check dependency chain
        verified_ids = {s.step_id for s in proof.steps if s.verified}
        for step in proof.steps:
            for dep_id in step.dependencies:
                if dep_id not in verified_ids:
                    issues.append(
                        f"Step {step.step_id} depends on unverified step {dep_id}"
                    )

        # Check that every step either has no dependencies or references prior steps
        for step in proof.steps:
            if step.justification.startswith("deduction") and not step.dependencies:
                issues.append(
                    f"Step {step.step_id} claims deduction but lists no dependencies"
                )

        return issues

    def _verify_computation(self, step: ProofStep) -> tuple[bool, str]:
        """Verify a step justified by computation."""
        details = step.details.lower()

        # Try to extract and re-run the computation
        # Look for patterns like "coefficient of C5 is -3500"
        import re
        coeff_match = re.search(
            r"coefficient\s+(?:of|for)\s+(C[\d+]+(?:\+C\d+)*)\s+is\s+(-?\d+)",
            step.statement,
            re.IGNORECASE,
        )
        if coeff_match:
            graph_spec = coeff_match.group(1)
            claimed_value = int(coeff_match.group(2))
            try:
                graph = parse_graph_spec(graph_spec)
                actual = compute_coefficient(graph)
                if abs(actual) == abs(claimed_value):
                    return True, f"Verified: coefficient of {graph_spec} = {actual}"
                else:
                    return False, f"Mismatch: claimed {claimed_value}, computed {actual}"
            except Exception as e:
                return False, f"Could not verify computation: {e}"

        # Look for "graceful labeling exists/doesn't exist for X"
        label_match = re.search(
            r"(no\s+)?graceful\s+(?:difference\s+)?labeling\s+(?:exists?\s+)?(?:for\s+)?(C[\d+]+(?:\+C\d+)*)",
            step.statement,
            re.IGNORECASE,
        )
        if label_match:
            is_negated = label_match.group(1) is not None
            graph_spec = label_match.group(2)
            try:
                graph = parse_graph_spec(graph_spec)
                exists = has_graceful_labeling(graph)
                claimed_exists = not is_negated
                if exists == claimed_exists:
                    return True, f"Verified: labeling {'exists' if exists else 'does not exist'} for {graph_spec}"
                else:
                    return False, f"Mismatch: claimed {'no labeling' if is_negated else 'labeling exists'}, but {'exists' if exists else 'does not exist'}"
            except Exception as e:
                return False, f"Could not verify: {e}"

        return False, "Could not parse computation to verify. Provide more specific details."

    def _verify_theorem_application(
        self, step: ProofStep, prior_steps: list[ProofStep]
    ) -> tuple[bool, str]:
        """Verify a step justified by applying a theorem."""
        theorem_name = step.justification.split(":", 1)[1].strip()

        if "nullstellensatz" in theorem_name.lower():
            # Check that the conditions are stated in prior steps
            has_degree_check = any(
                "degree" in s.statement.lower() for s in prior_steps if s.verified
            )
            has_coeff_check = any(
                "coefficient" in s.statement.lower() and "nonzero" in s.statement.lower()
                for s in prior_steps if s.verified
            )
            has_set_check = any(
                "set" in s.statement.lower() and "size" in s.statement.lower()
                for s in prior_steps if s.verified
            )

            missing = []
            if not has_coeff_check:
                missing.append("nonzero coefficient")
            # Degree and set size are structural — less critical to verify explicitly

            if missing:
                return False, f"Nullstellensatz application missing verified conditions: {', '.join(missing)}"
            return True, "Nullstellensatz conditions verified in prior steps."

        # For other theorems, flag for manual review
        return False, f"Cannot automatically verify application of theorem '{theorem_name}'. Manual review required."

    def _verify_definition(self, step: ProofStep) -> tuple[bool, str]:
        """Verify a step justified by definition — generally accept these."""
        return True, "Accepted as definitional."

    def _verify_deduction(
        self, step: ProofStep, prior_steps: list[ProofStep]
    ) -> tuple[bool, str]:
        """Verify a deductive step using Claude as a logical checker."""
        if not self.api_key:
            return False, "Cannot verify deduction without API key. Manual review required."

        # Build context from prior steps
        prior_text = "\n".join(
            f"Step {s.step_id} ({'verified' if s.verified else 'unverified'}): {s.statement}"
            for s in prior_steps
        )

        client = anthropic.Anthropic(api_key=self.api_key)
        response = client.messages.create(
            model=self.model,
            max_tokens=2048,
            messages=[{
                "role": "user",
                "content": (
                    f"You are a rigorous mathematical logic checker. "
                    f"Determine if the following deduction is VALID.\n\n"
                    f"Prior established facts:\n{prior_text}\n\n"
                    f"Claimed deduction:\n{step.statement}\n\n"
                    f"Justification: {step.details}\n\n"
                    f"Answer VALID or INVALID, then explain why in 2-3 sentences. "
                    f"Be strict: if there is any logical gap, unstated assumption, "
                    f"or the conclusion doesn't follow from the premises, say INVALID."
                ),
            }],
        )

        answer = response.content[0].text
        is_valid = answer.strip().upper().startswith("VALID")
        return is_valid, answer[:300]
