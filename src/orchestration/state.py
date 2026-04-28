"""Research state management — tracks what's known, tried, and promising."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from src.agent.strategies import DEFAULT_STRATEGIES, Strategy


@dataclass
class ResearchState:
    """Tracks the full state of the research effort."""

    known_coefficients: dict[str, int] = field(default_factory=dict)
    known_labelings: dict[str, list] = field(default_factory=dict)
    strategies: list[Strategy] = field(default_factory=lambda: [Strategy(**s.to_dict()) for s in DEFAULT_STRATEGIES])
    conjectures: list[dict] = field(default_factory=list)
    proof_attempts: list[dict] = field(default_factory=list)
    dead_ends: list[dict] = field(default_factory=list)
    promising_directions: list[dict] = field(default_factory=list)
    established_findings: list[str] = field(default_factory=list)
    iteration_count: int = 0
    current_strategy: str | None = None
    research_plan: str = ""

    # Reference to the knowledge base — set by the loop
    _knowledge_base = None

    def to_summary(self, knowledge_base=None) -> str:
        """Generate a concise summary for the agent's context.

        If a knowledge_base is provided, uses it for smart context loading.
        Falls back to flat list rendering otherwise.
        """
        kb = knowledge_base or self._knowledge_base
        if kb:
            return self._to_smart_summary(kb)
        return self._to_flat_summary()

    def _to_smart_summary(self, kb) -> str:
        """Generate a summary using the knowledge base for relevance-based context."""
        lines = [
            f"## Research Progress (Iteration {self.iteration_count})",
        ]

        # Known coefficients (always compact — this is core data)
        lines.append("")
        lines.append(f"### Known Coefficients ({len(self.known_coefficients)} graphs computed)")
        nonzero = {k: v for k, v in self.known_coefficients.items() if v != 0}
        zero = {k: v for k, v in self.known_coefficients.items() if v == 0}
        if nonzero:
            lines.append(f"Nonzero: {', '.join(sorted(nonzero.keys()))}")
        if zero:
            lines.append(f"Zero (gap cases): {', '.join(sorted(zero.keys()))}")

        # Strategies (compact)
        lines.append("")
        lines.append("### Strategies")
        for s in self.strategies:
            lines.append(f"- [{s.status}] {s.name}")

        if self.current_strategy:
            lines.append(f"\n**Current Focus**: {self.current_strategy}")

        # Knowledge base generates the rest — dynamically sized and relevant
        kb_summary = kb.generate_summary(
            strategy=self.current_strategy,
            max_chars=3000,
        )
        if kb_summary:
            lines.append("")
            lines.append(kb_summary)

        return "\n".join(lines)

    def _to_flat_summary(self) -> str:
        """Legacy flat summary when no knowledge base is available."""
        lines = [
            f"## Research Progress (Iteration {self.iteration_count})",
        ]

        if self.established_findings:
            lines.append("")
            lines.append("### ESTABLISHED FINDINGS (already proven — do NOT re-derive)")
            for f in self.established_findings:
                lines.append(f"- {f}")

        lines.append("")
        lines.append(f"### Known Coefficients ({len(self.known_coefficients)} graphs computed)")
        nonzero = {k: v for k, v in self.known_coefficients.items() if v != 0}
        zero = {k: v for k, v in self.known_coefficients.items() if v == 0}
        if nonzero:
            lines.append(f"Nonzero (Nullstellensatz applies with standard monomial): {', '.join(sorted(nonzero.keys()))}")
        if zero:
            lines.append(f"Zero (standard monomial fails): {', '.join(sorted(zero.keys()))}")

        lines.append("")
        lines.append("### Strategies")
        for s in self.strategies:
            lines.append(f"- [{s.status}] {s.name}: {s.description[:80]}...")

        if self.conjectures:
            lines.append("")
            lines.append(f"### Active Conjectures ({len(self.conjectures)})")
            for c in self.conjectures[-3:]:
                lines.append(f"- [{c.get('status', 'unverified')}] {c['statement'][:150]}")

        if self.dead_ends:
            lines.append("")
            lines.append(f"### Dead Ends — do NOT revisit ({len(self.dead_ends)})")
            for d in self.dead_ends[-5:]:
                if isinstance(d, str):
                    lines.append(f"- {d[:120]}")
                else:
                    lines.append(f"- {d.get('summary', 'Unknown')[:120]}")

        if self.promising_directions:
            lines.append("")
            lines.append(f"### Promising Directions ({len(self.promising_directions)})")
            for p in self.promising_directions[-3:]:
                if isinstance(p, str):
                    lines.append(f"- {p[:200]}")
                else:
                    lines.append(f"- {p.get('summary', 'Unknown')[:200]}")

        if self.current_strategy:
            lines.append("")
            lines.append(f"### Current Focus: {self.current_strategy}")

        return "\n".join(lines)

    def update_from_iteration(self, iteration_result: dict):
        """Update state based on an iteration's results."""
        self.iteration_count += 1

        # Extract new coefficient values from tool results
        for tc in iteration_result.get("tool_calls", []):
            if tc["tool"] == "compute_coefficient":
                result = tc["result"]
                if "coefficient" in result:
                    self.known_coefficients[result["graph"]] = result["coefficient"]
            elif tc["tool"] == "find_graceful_labelings":
                result = tc["result"]
                if "labelings" in result:
                    self.known_labelings[result["graph"]] = result["labelings"]

        # Track conjectures
        for conj in iteration_result.get("conjectures", []):
            conj["status"] = "unverified"
            conj["iteration"] = self.iteration_count
            self.conjectures.append(conj)

        # Track proof steps
        for step in iteration_result.get("proof_steps", []):
            step["iteration"] = self.iteration_count
            self.proof_attempts.append(step)

    def save(self, path: str | Path):
        """Save state to JSON."""
        path = Path(path)
        data = {
            "known_coefficients": self.known_coefficients,
            "known_labelings": self.known_labelings,
            "strategies": [s.to_dict() for s in self.strategies],
            "conjectures": self.conjectures,
            "proof_attempts": self.proof_attempts,
            "dead_ends": self.dead_ends,
            "promising_directions": self.promising_directions,
            "established_findings": self.established_findings,
            "iteration_count": self.iteration_count,
            "current_strategy": self.current_strategy,
            "research_plan": self.research_plan,
        }
        path.write_text(json.dumps(data, indent=2, default=str))

    @classmethod
    def load(cls, path: str | Path) -> ResearchState:
        """Load state from JSON."""
        path = Path(path)
        data = json.loads(path.read_text())
        state = cls()
        state.known_coefficients = data.get("known_coefficients", {})
        state.known_labelings = data.get("known_labelings", {})
        state.strategies = [Strategy.from_dict(s) for s in data.get("strategies", [])]
        state.conjectures = data.get("conjectures", [])
        state.proof_attempts = data.get("proof_attempts", [])
        state.dead_ends = data.get("dead_ends", [])
        state.promising_directions = data.get("promising_directions", [])
        state.established_findings = data.get("established_findings", [])
        state.iteration_count = data.get("iteration_count", 0)
        state.current_strategy = data.get("current_strategy")
        state.research_plan = data.get("research_plan", "")
        return state


def initialize_state_with_known_results() -> ResearchState:
    """Create a new state pre-loaded with the 13 known results from the thesis."""
    state = ResearchState()
    state.known_coefficients = {
        "C2": -4,
        "C3": 0,
        "C4": 0,
        "C2+C2": 512,
        "C5": -3500,
        "C2+C3": 0,
        "C6": 70560,
        "C3+C3": 0,
        "C2+C2+C2": -1615104,
        "C2+C4": 0,
        "C3+C4": -6590304,
        "C2+C2+C3": 0,
        "C2+C5": 13465200,
        "C7": 0,
    }
    return state
