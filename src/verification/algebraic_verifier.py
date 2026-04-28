"""Symbolic algebraic verification using SymPy."""

from __future__ import annotations

import sympy
from sympy import Symbol, simplify, expand, degree


class AlgebraicVerifier:
    """Verifies algebraic identities and polynomial properties."""

    def verify_identity(
        self, lhs: str, rhs: str, variables: list[str]
    ) -> tuple[bool, str]:
        """Check if lhs == rhs symbolically.

        Args:
            lhs: Left-hand side expression string
            rhs: Right-hand side expression string
            variables: List of variable names

        Returns:
            (is_equal, explanation)
        """
        syms = {name: Symbol(name) for name in variables}
        try:
            lhs_expr = sympy.sympify(lhs, locals=syms)
            rhs_expr = sympy.sympify(rhs, locals=syms)
            diff = simplify(expand(lhs_expr - rhs_expr))

            if diff == 0:
                return True, "Verified: expressions are symbolically equal."
            else:
                return False, f"Not equal. Difference simplifies to: {diff}"
        except Exception as e:
            return False, f"Error during verification: {e}"

    def verify_polynomial_degree(
        self, expr_str: str, variables: list[str], max_degree: int
    ) -> tuple[bool, str]:
        """Check that a polynomial has degree <= max_degree in each variable.

        Returns (within_bounds, explanation).
        """
        syms = {name: Symbol(name) for name in variables}
        try:
            expr = sympy.sympify(expr_str, locals=syms)
            expr = expand(expr)

            for name, sym in syms.items():
                d = degree(expr, sym)
                if d > max_degree:
                    return False, f"Degree in {name} is {d}, exceeds bound {max_degree}"

            return True, f"All variable degrees are within bound {max_degree}."
        except Exception as e:
            return False, f"Error: {e}"

    def verify_nonzero_at_point(
        self, expr_str: str, variables: list[str], values: dict[str, int]
    ) -> tuple[bool, str]:
        """Check that an expression is nonzero at a specific point."""
        syms = {name: Symbol(name) for name in variables}
        try:
            expr = sympy.sympify(expr_str, locals=syms)
            substituted = expr.subs({syms[k]: v for k, v in values.items()})
            result = simplify(substituted)

            if result != 0:
                return True, f"Expression evaluates to {result} (nonzero) at the given point."
            else:
                return False, f"Expression evaluates to 0 at the given point."
        except Exception as e:
            return False, f"Error: {e}"

    def factor_expression(self, expr_str: str, variables: list[str]) -> str:
        """Factor an expression and return the factored form."""
        syms = {name: Symbol(name) for name in variables}
        try:
            expr = sympy.sympify(expr_str, locals=syms)
            factored = sympy.factor(expr)
            return str(factored)
        except Exception as e:
            return f"Error: {e}"
