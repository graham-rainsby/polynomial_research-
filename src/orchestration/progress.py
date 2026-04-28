"""Progress tracking to detect stalling and force redirection.

Tracks novelty per iteration and flags when the agent is spinning
without producing new findings.
"""

from __future__ import annotations

import hashlib
import json
from collections import deque


class ProgressTracker:
    """Detects when the agent is stalling and suggests interventions."""

    def __init__(self, stall_threshold: int = 3, window_size: int = 5):
        self.stall_threshold = stall_threshold  # consecutive low-novelty iterations before stalling
        self.window_size = window_size
        self.iteration_scores: deque[dict] = deque(maxlen=window_size * 2)
        self.tool_call_hashes: deque[str] = deque(maxlen=window_size * 2)
        self.stall_count = 0

    def score_iteration(self, iteration_result: dict, kb_stats_before: dict, kb_stats_after: dict) -> dict:
        """Score an iteration for novelty/progress.

        Returns a dict with:
          - score: 0-10 novelty score
          - is_novel: bool
          - reasons: list of what was new/stale
          - is_stalling: bool (true if too many low-novelty iterations in a row)
        """
        score = 0
        reasons = []

        # 1. New KB entries?
        new_entries = kb_stats_after["total_entries"] - kb_stats_before["total_entries"]
        if new_entries > 0:
            score += min(new_entries * 2, 4)
            reasons.append(f"+{new_entries} KB entries")

        # 2. Conjectures resolved?
        resolved = (
            (kb_stats_after["conjectures_confirmed"] - kb_stats_before["conjectures_confirmed"])
            + (kb_stats_after["conjectures_disproven"] - kb_stats_before["conjectures_disproven"])
        )
        if resolved > 0:
            score += resolved * 3
            reasons.append(f"{resolved} conjectures resolved")

        # 3. New conjectures proposed?
        new_conjectures = len(iteration_result.get("conjectures", []))
        if new_conjectures > 0:
            score += 1
            reasons.append(f"{new_conjectures} new conjectures")

        # 4. Proof steps submitted?
        new_proof_steps = len(iteration_result.get("proof_steps", []))
        if new_proof_steps > 0:
            score += new_proof_steps
            reasons.append(f"{new_proof_steps} proof steps")

        # 5. Tool request (means agent is self-aware about limitations)?
        tool_requests = sum(
            1 for tc in iteration_result.get("tool_calls", [])
            if tc["tool"] == "request_new_tool"
        )
        if tool_requests > 0:
            score += 2
            reasons.append(f"{tool_requests} tool requests")

        # 6. Check for repetitive tool calls
        call_sig = self._tool_call_signature(iteration_result)
        is_repetitive = call_sig in self.tool_call_hashes
        if is_repetitive:
            score = max(score - 2, 0)
            reasons.append("REPETITIVE tool calls")
        self.tool_call_hashes.append(call_sig)

        # 7. Check for new established findings, dead ends, and procedure activity
        for tc in iteration_result.get("tool_calls", []):
            if tc["tool"] == "record_established_finding":
                score += 2
                reasons.append("new established finding")
            elif tc["tool"] == "record_dead_end":
                score += 1
                reasons.append("new dead end recorded")
            elif tc["tool"] == "record_procedure":
                score += 3
                reasons.append("new procedure recorded")
            elif tc["tool"] == "report_procedure_outcome":
                result = tc.get("result", {})
                if result.get("success"):
                    score += 2
                    reasons.append(f"procedure succeeded on {result.get('case', '?')}")
                else:
                    score += 1
                    reasons.append(f"procedure failed on {result.get('case', '?')}")

        is_novel = score >= 2

        # Track stalling
        if is_novel:
            self.stall_count = 0
        else:
            self.stall_count += 1

        result = {
            "score": score,
            "is_novel": is_novel,
            "reasons": reasons if reasons else ["no new findings"],
            "is_stalling": self.stall_count >= self.stall_threshold,
            "stall_count": self.stall_count,
        }

        self.iteration_scores.append(result)
        return result

    def get_stall_intervention(self) -> str:
        """Generate intervention text when the agent is stalling."""
        recent_reasons = []
        for score in list(self.iteration_scores)[-self.stall_threshold:]:
            recent_reasons.extend(score.get("reasons", []))

        return (
            f"\n⚠️ STALL DETECTED: {self.stall_count} consecutive iterations without new findings.\n"
            f"Recent activity: {', '.join(set(recent_reasons))}\n\n"
            f"You MUST change approach. Options:\n"
            f"1. Call `list_procedures` and apply an existing procedure to a new case\n"
            f"2. If you discovered something that works, save it with `record_procedure`\n"
            f"3. Use `request_new_tool` if you need a computation you can't currently do\n"
            f"4. Switch to a completely different strategy\n"
            f"5. Record a dead end and explain what's blocking progress\n\n"
            f"DO NOT repeat the same computations. If you're stuck, say why.\n"
        )

    def _tool_call_signature(self, iteration_result: dict) -> str:
        """Generate a hash signature of tool calls for repetition detection."""
        calls = []
        for tc in iteration_result.get("tool_calls", []):
            calls.append(f"{tc['tool']}:{json.dumps(tc['input'], sort_keys=True)}")
        calls.sort()
        sig = "|".join(calls)
        return hashlib.md5(sig.encode()).hexdigest()[:12]

    def get_stats(self) -> dict:
        """Get progress tracking stats."""
        scores = [s["score"] for s in self.iteration_scores]
        return {
            "iterations_tracked": len(scores),
            "avg_score": sum(scores) / len(scores) if scores else 0,
            "stall_count": self.stall_count,
            "is_stalling": self.stall_count >= self.stall_threshold,
            "recent_scores": scores[-5:] if scores else [],
        }
