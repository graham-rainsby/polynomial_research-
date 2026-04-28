"""Main autonomous research loop with Aletheia-style generate → verify → revise cycle."""

from __future__ import annotations

import signal
import sys
import time
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown

from src.agent.research_agent import ResearchAgent
from src.agent.tools import set_research_state, set_knowledge_base
from src.orchestration.state import ResearchState, initialize_state_with_known_results
from src.orchestration.research_log import ResearchLog
from src.orchestration.knowledge_base import KnowledgeBase, ConjectureStatus
from src.orchestration.progress import ProgressTracker


class ResearchLoop:
    """Orchestrates the autonomous research cycle with conjecture verification."""

    def __init__(
        self,
        agent: ResearchAgent,
        state: ResearchState | None = None,
        log: ResearchLog | None = None,
        knowledge_base: KnowledgeBase | None = None,
        state_path: str = "data/research_state.json",
        strategy_review_interval: int = 5,
    ):
        self.agent = agent
        self.state = state or initialize_state_with_known_results()
        self.log = log or ResearchLog()
        self.kb = knowledge_base or KnowledgeBase()
        self.state_path = Path(state_path)
        self.strategy_review_interval = strategy_review_interval
        self.progress = ProgressTracker(stall_threshold=3)
        self.console = Console()
        self._interrupted = False
        self._stall_warning = ""  # injected into next iteration if stalling

    def run(self, max_iterations: int = 100, resume: bool = True):
        """Run the autonomous research loop.

        Args:
            max_iterations: Maximum number of iterations to run.
            resume: If True and state file exists, resume from saved state.
        """
        # Resume from saved state if available
        if resume and self.state_path.exists():
            self.console.print(
                f"[yellow]Resuming from saved state ({self.state.iteration_count} iterations completed)[/yellow]"
            )
            self.state = ResearchState.load(self.state_path)

        # Wire up state and knowledge base references for tools
        set_research_state(self.state)
        set_knowledge_base(self.kb)
        self.state._knowledge_base = self.kb

        # Set up graceful interrupt
        original_handler = signal.getsignal(signal.SIGINT)
        signal.signal(signal.SIGINT, self._handle_interrupt)

        self.console.print(Panel(
            "[bold green]Polynomial Research Agent[/bold green]\n"
            "Autonomous research on the Hertz-Picouleau Graceful Difference Labeling Conjecture\n\n"
            f"Starting from iteration {self.state.iteration_count + 1}\n"
            f"Max iterations: {max_iterations}\n"
            f"Model: {self.agent.model}\n"
            f"Knowledge base: {self.kb.get_stats()['total_entries']} entries",
            title="Research Session",
        ))

        iterations_run = 0
        try:
            while iterations_run < max_iterations and not self._interrupted:
                iterations_run += 1

                # Strategic review checkpoint (using Opus if configured)
                if (self.agent.strategy_model
                        and self.strategy_review_interval > 0
                        and self.state.iteration_count > 0
                        and self.state.iteration_count % self.strategy_review_interval == 0):
                    self._run_strategic_review()

                # ── PHASE 1: Check for conjectures needing verification ──
                pending = self.kb.get_pending_conjectures()
                if pending:
                    self._run_verification_phase(pending)
                    # Count as an iteration
                    self.state.iteration_count += 1
                    self._save_state()
                    if iterations_run < max_iterations and not self._interrupted:
                        self.console.print("[dim]Waiting 15s between iterations...[/dim]")
                        time.sleep(15)
                    iterations_run += 1
                    if iterations_run >= max_iterations or self._interrupted:
                        break

                # ── PHASE 2: Normal research iteration (generate) ──
                self._run_iteration()

                # Pace iterations to stay under rate limits
                if iterations_run < max_iterations and not self._interrupted:
                    self.console.print("[dim]Waiting 15s between iterations...[/dim]")
                    time.sleep(15)
        except Exception as e:
            self.console.print(f"[red]Error: {e}[/red]")
            import traceback
            traceback.print_exc()
        finally:
            # Save state
            self._save_state()
            signal.signal(signal.SIGINT, original_handler)

            # Print summary
            stats = self.log.get_stats()
            kb_stats = self.kb.get_stats()
            progress_stats = self.progress.get_stats()
            self.console.print(Panel(
                f"Iterations completed: {iterations_run}\n"
                f"Total iterations (all sessions): {self.state.iteration_count}\n"
                f"Total computations: {stats['total_computations']}\n"
                f"Knowledge base: {kb_stats['total_entries']} entries\n"
                f"Conjectures: {kb_stats['conjectures_pending']} pending, "
                f"{kb_stats['conjectures_confirmed']} confirmed, "
                f"{kb_stats['conjectures_disproven']} disproven\n"
                f"Progress scores: {progress_stats['recent_scores']} "
                f"(avg {progress_stats['avg_score']:.1f})\n"
                f"State saved to: {self.state_path}",
                title="Session Complete",
                style="green",
            ))

            # Display any pending tool requests
            tool_requests = self.kb.get_entries_by_tags(["tool_request"])
            if tool_requests:
                self.console.print(Panel(
                    "\n".join(f"- {r['content'][:200]}" for r in tool_requests[:5]),
                    title="Pending Tool Requests",
                    style="yellow",
                ))

    def _run_iteration(self):
        """Execute a single research iteration (generate phase)."""
        iteration_num = self.state.iteration_count + 1

        self.console.print(f"\n[bold cyan]{'='*60}[/bold cyan]")
        self.console.print(f"[bold cyan]Iteration {iteration_num} — EXPLORE[/bold cyan]")
        self.console.print(f"[bold cyan]{'='*60}[/bold cyan]\n")

        # Snapshot KB stats before iteration for progress tracking
        kb_stats_before = self.kb.get_stats()

        # Get state summary — knowledge base provides smart context
        state_summary = self.state.to_summary(self.kb)

        # Inject stall warning if agent has been spinning
        if self._stall_warning:
            state_summary += self._stall_warning
            self._stall_warning = ""

        # Run the agent with its self-directed research plan
        self.console.print("[dim]Agent is thinking...[/dim]")
        research_plan = getattr(self.state, 'research_plan', '') or ''
        # Fallback: load from file if state has no plan
        if not research_plan:
            import os
            plan_path = os.path.join("data", "research_plan.md")
            if os.path.exists(plan_path):
                with open(plan_path) as f:
                    research_plan = f.read().strip()
        if research_plan:
            self.console.print(f"[dim]Following research plan: {research_plan[:100]}...[/dim]")
        result = self.agent.run_iteration(state_summary, research_plan=research_plan)

        # Display reasoning
        for text in result["reasoning"]:
            self.console.print(Panel(
                Markdown(text[:2000]),
                title="Agent Reasoning",
                border_style="blue",
            ))

        # Display tool calls
        for tc in result["tool_calls"]:
            tool_summary = f"[yellow]{tc['tool']}[/yellow]({tc['input']})"
            result_preview = str(tc["result"])[:200]
            self.console.print(f"  Tool: {tool_summary}")
            self.console.print(f"  Result: {result_preview}...")

        # Display conjectures
        for conj in result["conjectures"]:
            self.console.print(Panel(
                f"[bold]{conj['statement']}[/bold]\n\nEvidence: {conj.get('evidence', 'N/A')}",
                title="New Conjecture",
                border_style="magenta",
            ))

        # Update state and log
        self.state.update_from_iteration(result)
        self.log.log_iteration(iteration_num, result, self.state.current_strategy)

        # Sync new conjectures to knowledge base
        for conj in result["conjectures"]:
            tags = self.kb._auto_tag(conj["statement"])
            tags.append("conjecture")
            self.kb.add_conjecture(
                conj["statement"],
                conj.get("evidence", ""),
                tags=tags,
                iteration=iteration_num,
                test_cases=conj.get("test_cases"),
            )

        # Track progress
        kb_stats_after = self.kb.get_stats()
        progress = self.progress.score_iteration(result, kb_stats_before, kb_stats_after)

        score_style = "green" if progress["is_novel"] else "red"
        self.console.print(f"\n  [{score_style}]Progress: score={progress['score']} "
                          f"({'NOVEL' if progress['is_novel'] else 'STALE'}) "
                          f"— {', '.join(progress['reasons'])}[/{score_style}]")

        if progress["is_stalling"]:
            self.console.print(Panel(
                f"[bold red]STALL DETECTED[/bold red]: {progress['stall_count']} consecutive "
                f"iterations without new findings. Injecting intervention.",
                title="⚠️ Progress Alert",
                border_style="red",
            ))
            self._stall_warning = self.progress.get_stall_intervention()

        # Check for tool requests and display them prominently
        for tc in result["tool_calls"]:
            if tc["tool"] == "request_new_tool":
                self.console.print(Panel(
                    f"[bold yellow]Tool: {tc['input'].get('name', '?')}[/bold yellow]\n"
                    f"{tc['input'].get('description', '')[:300]}\n\n"
                    f"Motivation: {tc['input'].get('motivation', '')[:200]}",
                    title="🔧 Tool Request",
                    border_style="yellow",
                ))

        # Save state after each iteration
        self._save_state()

    def _run_verification_phase(self, pending_conjectures: list[dict]):
        """Run the verification phase: test pending conjectures.

        This is the Aletheia-inspired verify → revise loop.
        For each pending conjecture:
        1. Ask the agent to try to FALSIFY it (find counterexamples)
        2. If falsified → mark disproven, record as dead end
        3. If survives → increment test count, mark confirmed if enough tests pass
        4. If partially wrong → revise the conjecture
        """
        iteration_num = self.state.iteration_count + 1

        self.console.print(f"\n[bold yellow]{'='*60}[/bold yellow]")
        self.console.print(f"[bold yellow]Iteration {iteration_num} — VERIFY ({len(pending_conjectures)} conjectures)[/bold yellow]")
        self.console.print(f"[bold yellow]{'='*60}[/bold yellow]\n")

        # Pick the oldest pending conjecture
        conj = pending_conjectures[0]
        conj_id = conj["id"]

        self.console.print(Panel(
            f"[bold]{conj['statement'][:300]}[/bold]\n\n"
            f"Status: {conj['status']} | Tests: {conj['falsification_attempts']}/{conj['max_falsification_attempts']}",
            title="Testing Conjecture",
            border_style="yellow",
        ))

        # Mark as testing
        self.kb.update_conjecture_status(conj_id, ConjectureStatus.TESTING)

        # Build a verification-focused prompt
        state_summary = self.state.to_summary(self.kb)
        verification_prompt = self._build_verification_prompt(conj, state_summary)

        # Run the agent with verification focus
        self.console.print("[dim]Agent is attempting to falsify...[/dim]")
        result = self.agent.run_verification(verification_prompt)

        # Display reasoning
        for text in result["reasoning"]:
            self.console.print(Panel(
                Markdown(text[:2000]),
                title="Verification Reasoning",
                border_style="yellow",
            ))

        # Display tool calls
        for tc in result["tool_calls"]:
            tool_summary = f"[yellow]{tc['tool']}[/yellow]({tc['input']})"
            result_preview = str(tc["result"])[:200]
            self.console.print(f"  Tool: {tool_summary}")
            self.console.print(f"  Result: {result_preview}...")

        # Parse the verdict from the agent's output
        verdict = self._parse_verification_verdict(result)

        if verdict["status"] == "disproven":
            self.kb.update_conjecture_status(
                conj_id, ConjectureStatus.DISPROVEN,
                test_result={"iteration": iteration_num, "verdict": "disproven"},
                counterexample=verdict.get("counterexample", ""),
            )
            # Record as dead end
            self.kb.add_entry(
                "dead_end",
                f"Conjecture disproven: {conj['statement'][:200]} — {verdict.get('reason', 'counterexample found')}",
                tags=["disproven_conjecture"],
                iteration=iteration_num,
            )
            self.console.print(Panel(
                f"[red]DISPROVEN[/red]: {verdict.get('reason', 'counterexample found')}",
                title="Verdict",
                border_style="red",
            ))

        elif verdict["status"] == "revised":
            new_statement = verdict.get("revised_statement", "")
            if new_statement:
                _, new_conj_id = self.kb.revise_conjecture(
                    conj_id, new_statement,
                    new_evidence=verdict.get("evidence", ""),
                    iteration=iteration_num,
                )
                self.console.print(Panel(
                    f"[yellow]REVISED[/yellow]: {new_statement[:300]}",
                    title="Verdict",
                    border_style="yellow",
                ))
            else:
                # Revision without a new statement — just mark as needing more tests
                self.kb.update_conjecture_status(
                    conj_id, ConjectureStatus.TESTING,
                    test_result={"iteration": iteration_num, "verdict": "inconclusive"},
                )

        elif verdict["status"] == "supported":
            self.kb.update_conjecture_status(
                conj_id, ConjectureStatus.TESTING,
                test_result={"iteration": iteration_num, "verdict": "supported"},
            )
            # Check if enough tests have passed to confirm
            updated = self.kb.conn.execute(
                "SELECT falsification_attempts, max_falsification_attempts FROM conjectures WHERE id = ?",
                (conj_id,),
            ).fetchone()
            if updated and updated["falsification_attempts"] >= updated["max_falsification_attempts"]:
                self.kb.update_conjecture_status(conj_id, ConjectureStatus.CONFIRMED)
                # Promote to established finding
                self.kb.add_entry(
                    "insight",
                    f"CONFIRMED: {conj['statement'][:500]}",
                    tags=self.kb._auto_tag(conj['statement']) + ["confirmed"],
                    confidence="confirmed",
                    iteration=iteration_num,
                )
                self.console.print(Panel(
                    f"[green]CONFIRMED[/green] after {updated['falsification_attempts']} verification rounds",
                    title="Verdict",
                    border_style="green",
                ))
            else:
                self.console.print(Panel(
                    f"[cyan]SUPPORTED[/cyan] — {updated['falsification_attempts']}/{updated['max_falsification_attempts']} tests passed",
                    title="Verdict",
                    border_style="cyan",
                ))
        else:
            # Inconclusive
            self.kb.update_conjecture_status(
                conj_id, ConjectureStatus.TESTING,
                test_result={"iteration": iteration_num, "verdict": "inconclusive"},
            )
            self.console.print(Panel(
                "[dim]INCONCLUSIVE — will test again[/dim]",
                title="Verdict",
                border_style="dim",
            ))

        # Log the verification iteration
        self.log.log_iteration(iteration_num, result, f"verify_conjecture_{conj_id}")

    def _build_verification_prompt(self, conjecture: dict, state_summary: str) -> str:
        """Build a prompt focused on falsifying a specific conjecture."""
        return f"""## VERIFICATION TASK

You are in VERIFICATION mode. Your job is to try to FALSIFY the following conjecture.
Do NOT explore new territory. Focus ONLY on testing this conjecture.

### Conjecture to Test
{conjecture['statement']}

### Evidence So Far
{conjecture.get('evidence', 'None provided')}

### Previous Test Results
{conjecture.get('test_results', '[]')}

### Instructions
1. Think about what would make this conjecture FALSE
2. Identify specific test cases that could be counterexamples
3. Use computational tools to check those cases
4. Try at least 3 different test cases the conjecture hasn't been tested on

### Your Verdict
After testing, you MUST end your response with exactly one of these verdicts:
- VERDICT: DISPROVEN — [counterexample and explanation]
- VERDICT: SUPPORTED — [what you tested and why it passed]
- VERDICT: REVISED — [what's wrong and the corrected statement]
- VERDICT: INCONCLUSIVE — [why you couldn't determine either way]

### Research Context
{state_summary}
"""

    def _parse_verification_verdict(self, result: dict) -> dict:
        """Parse the agent's verification verdict from its output."""
        verdict = {"status": "inconclusive", "reason": ""}

        # Look through all reasoning blocks for the verdict
        for text in result.get("reasoning", []):
            text_upper = text.upper()
            if "VERDICT:" in text_upper:
                if "DISPROVEN" in text_upper:
                    verdict["status"] = "disproven"
                    # Extract the explanation after DISPROVEN
                    idx = text_upper.index("DISPROVEN")
                    verdict["reason"] = text[idx + 10:idx + 500].strip().lstrip("—- ")
                    verdict["counterexample"] = verdict["reason"]
                elif "SUPPORTED" in text_upper:
                    verdict["status"] = "supported"
                    idx = text_upper.index("SUPPORTED")
                    verdict["reason"] = text[idx + 10:idx + 500].strip().lstrip("—- ")
                elif "REVISED" in text_upper:
                    verdict["status"] = "revised"
                    idx = text_upper.index("REVISED")
                    remainder = text[idx + 8:].strip().lstrip("—- ")
                    verdict["revised_statement"] = remainder[:500]
                    verdict["reason"] = remainder[:200]
                elif "INCONCLUSIVE" in text_upper:
                    verdict["status"] = "inconclusive"

        return verdict

    def _run_strategic_review(self):
        """Run an Opus-powered strategic review of research progress."""
        self.console.print(f"\n[bold magenta]{'='*60}[/bold magenta]")
        self.console.print(f"[bold magenta]Strategic Review (using {self.agent.strategy_model})[/bold magenta]")
        self.console.print(f"[bold magenta]{'='*60}[/bold magenta]\n")

        state_summary = self.state.to_summary(self.kb)

        # Include KB stats in review
        kb_stats = self.kb.get_stats()
        state_summary += (
            f"\n\n### Knowledge Base Stats\n"
            f"Total entries: {kb_stats['total_entries']}\n"
            f"Conjectures: {kb_stats['conjectures_pending']} pending, "
            f"{kb_stats['conjectures_confirmed']} confirmed, "
            f"{kb_stats['conjectures_disproven']} disproven\n"
        )

        try:
            review = self.agent.strategic_review(state_summary)
            self.console.print(Panel(
                Markdown(review[:3000]),
                title="Strategic Review",
                border_style="magenta",
            ))
            # Store the review as an insight
            self.kb.add_entry(
                "insight",
                f"[Strategic Review iter {self.state.iteration_count}] {review[:500]}",
                tags=["strategic_review"],
                confidence="advisory",
                iteration=self.state.iteration_count,
            )
            # Also inject into state for backward compat
            self.state.promising_directions.insert(0, f"[Strategic Review] {review[:500]}")
            self.state.promising_directions = [
                d for d in self.state.promising_directions
                if not d.startswith("[Strategic Review]")
            ][:5] + [
                d for d in self.state.promising_directions
                if d.startswith("[Strategic Review]")
            ][:2]
        except Exception as e:
            self.console.print(f"[red]Strategic review failed: {e}[/red]")

    def _save_state(self):
        """Save current state to disk."""
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state.save(self.state_path)

    def _handle_interrupt(self, signum, frame):
        """Handle Ctrl+C gracefully."""
        if self._interrupted:
            # Second interrupt — force quit
            self.console.print("\n[red]Force quitting...[/red]")
            sys.exit(1)
        self._interrupted = True
        self.console.print(
            "\n[yellow]Interrupt received — finishing current iteration and saving state...[/yellow]"
        )
