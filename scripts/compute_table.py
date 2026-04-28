#!/usr/bin/env python3
"""Compute coefficient table for all disjoint unions of cycles up to a given size."""

import sys
import time

sys.path.insert(0, "/Users/grahamrainsby2/Desktop/Adult Projects/polynomial_research")

import click
from rich.console import Console
from rich.table import Table

from src.math_engine.graphs import enumerate_graph_specs, parse_graph_spec
from src.math_engine.coefficient import compute_coefficient
from src.math_engine.labeling import has_graceful_labeling


@click.command()
@click.option("--max-vertices", default=8, help="Maximum number of vertices")
@click.option("--check-labelings/--no-check-labelings", default=True, help="Also check for graceful labelings")
def main(max_vertices: int, check_labelings: bool):
    console = Console()
    table = Table(title=f"Coefficient Table (up to {max_vertices} vertices)")
    table.add_column("Graph", style="cyan")
    table.add_column("n", justify="right")
    table.add_column("Coefficient", justify="right")
    table.add_column("Nonzero?", justify="center")
    if check_labelings:
        table.add_column("Has Labeling?", justify="center")
        table.add_column("Nullstellensatz?", justify="center")
    table.add_column("Time (s)", justify="right")

    specs = enumerate_graph_specs(max_vertices)

    for spec in specs:
        graph = parse_graph_spec(spec)
        n = graph.n_vertices

        t0 = time.time()
        coeff = compute_coefficient(graph)
        t_coeff = time.time() - t0

        nonzero = coeff != 0
        nonzero_str = "[green]YES[/green]" if nonzero else "[red]NO[/red]"

        row = [spec, str(n), str(coeff), nonzero_str]

        if check_labelings:
            t1 = time.time()
            has_label = has_graceful_labeling(graph)
            t_label = time.time() - t1
            label_str = "[green]YES[/green]" if has_label else "[red]NO[/red]"

            # Does the Nullstellensatz apply? (nonzero coeff → labeling must exist)
            if nonzero:
                ns_str = "[green]APPLIES[/green]"
            elif has_label:
                ns_str = "[yellow]FAILS (labeling exists but coeff=0)[/yellow]"
            else:
                ns_str = "[dim]N/A (no labeling)[/dim]"

            row.extend([label_str, ns_str])
            row.append(f"{t_coeff + t_label:.3f}")
        else:
            row.append(f"{t_coeff:.3f}")

        table.add_row(*row)

    console.print(table)


if __name__ == "__main__":
    main()
