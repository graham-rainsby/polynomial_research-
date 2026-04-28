#!/usr/bin/env python3
"""Entry point for the autonomous research agent."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import click
from dotenv import load_dotenv

from src.agent.research_agent import ResearchAgent
from src.orchestration.loop import ResearchLoop
from src.orchestration.state import ResearchState, initialize_state_with_known_results
from src.orchestration.research_log import ResearchLog
from src.orchestration.knowledge_base import KnowledgeBase


@click.command()
@click.option("--max-iterations", default=10, help="Maximum iterations to run")
@click.option(
    "--model",
    default="claude-sonnet-4-20250514",
    help="Claude model for computation iterations",
)
@click.option(
    "--strategy-model",
    default=None,
    help="Model for strategic reviews (e.g. claude-opus-4-20250514). If unset, no strategic reviews.",
)
@click.option(
    "--strategy-interval",
    default=5,
    help="Run strategic review every N iterations (default 5)",
)
@click.option("--resume/--fresh", default=True, help="Resume from saved state or start fresh")
@click.option("--state-path", default="data/research_state.json", help="Path to state file")
@click.option("--db-path", default="data/research.db", help="Path to SQLite database")
@click.option("--kb-path", default="data/knowledge.db", help="Path to knowledge base database")
@click.option("--max-tool-rounds", default=15, help="Max tool use rounds per iteration")
def main(
    max_iterations: int,
    model: str,
    strategy_model: str | None,
    strategy_interval: int,
    resume: bool,
    state_path: str,
    db_path: str,
    kb_path: str,
    max_tool_rounds: int,
):
    """Run the polynomial research agent autonomously."""
    load_dotenv()

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        click.echo(
            "Error: ANTHROPIC_API_KEY not set. "
            "Set it in .env or as an environment variable.",
            err=True,
        )
        sys.exit(1)

    agent = ResearchAgent(
        api_key=api_key,
        model=model,
        strategy_model=strategy_model,
        max_tool_rounds=max_tool_rounds,
    )

    state = None
    if resume and os.path.exists(state_path):
        state = ResearchState.load(state_path)
    else:
        state = initialize_state_with_known_results()

    log = ResearchLog(db_path)
    kb = KnowledgeBase(kb_path)

    # Migrate existing state data to knowledge base on first run
    if kb.get_stats()["total_entries"] == 0 and state is not None:
        click.echo("Migrating existing state to knowledge base...")
        counts = kb.import_from_state(state)
        click.echo(
            f"  Imported: {counts['insights']} insights, {counts['dead_ends']} dead ends, "
            f"{counts['conjectures']} conjectures, {counts['computational']} computational results"
        )

    loop = ResearchLoop(
        agent=agent,
        state=state,
        log=log,
        knowledge_base=kb,
        state_path=state_path,
        strategy_review_interval=strategy_interval,
    )

    try:
        loop.run(max_iterations=max_iterations, resume=False)  # already loaded state
    finally:
        log.close()
        kb.close()


if __name__ == "__main__":
    main()
