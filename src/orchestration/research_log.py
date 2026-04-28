"""SQLite-backed research log for persistent tracking of all research activity."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path


class ResearchLog:
    """Persistent log of research iterations, computations, and conjectures."""

    def __init__(self, db_path: str | Path = "data/research.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS iterations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                iteration_number INTEGER NOT NULL,
                strategy TEXT,
                reasoning TEXT,
                tool_calls TEXT,  -- JSON
                conjectures TEXT, -- JSON
                proof_steps TEXT, -- JSON
                summary TEXT
            );

            CREATE TABLE IF NOT EXISTS computations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                iteration_id INTEGER,
                tool_name TEXT NOT NULL,
                graph_spec TEXT,
                input_json TEXT,
                result_json TEXT,
                duration_seconds REAL,
                FOREIGN KEY (iteration_id) REFERENCES iterations(id)
            );

            CREATE TABLE IF NOT EXISTS conjectures (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                iteration_id INTEGER,
                statement TEXT NOT NULL,
                evidence TEXT,
                status TEXT DEFAULT 'unverified',
                counterexample TEXT,
                critique TEXT,
                FOREIGN KEY (iteration_id) REFERENCES iterations(id)
            );

            CREATE TABLE IF NOT EXISTS proof_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                iteration_id INTEGER,
                conjecture_id INTEGER,
                steps_json TEXT,
                status TEXT DEFAULT 'unverified',
                gaps TEXT,
                FOREIGN KEY (iteration_id) REFERENCES iterations(id),
                FOREIGN KEY (conjecture_id) REFERENCES conjectures(id)
            );
        """)
        self.conn.commit()

    def log_iteration(self, iteration_number: int, result: dict, strategy: str | None = None) -> int:
        """Log a complete research iteration. Returns the iteration ID."""
        cursor = self.conn.execute(
            """INSERT INTO iterations
               (timestamp, iteration_number, strategy, reasoning, tool_calls, conjectures, proof_steps, summary)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                datetime.now().isoformat(),
                iteration_number,
                strategy,
                "\n\n".join(result.get("reasoning", [])),
                json.dumps(result.get("tool_calls", []), default=str),
                json.dumps(result.get("conjectures", []), default=str),
                json.dumps(result.get("proof_steps", []), default=str),
                result.get("summary", ""),
            ),
        )
        iteration_id = cursor.lastrowid

        # Log individual computations
        for tc in result.get("tool_calls", []):
            duration = tc.get("result", {}).get("_computation_time_seconds")
            graph_spec = tc.get("input", {}).get("graph_spec", "")
            self.conn.execute(
                """INSERT INTO computations
                   (timestamp, iteration_id, tool_name, graph_spec, input_json, result_json, duration_seconds)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    datetime.now().isoformat(),
                    iteration_id,
                    tc["tool"],
                    graph_spec,
                    json.dumps(tc["input"], default=str),
                    json.dumps(tc["result"], default=str),
                    duration,
                ),
            )

        # Log conjectures
        for conj in result.get("conjectures", []):
            self.conn.execute(
                """INSERT INTO conjectures
                   (timestamp, iteration_id, statement, evidence, status)
                   VALUES (?, ?, ?, ?, 'unverified')""",
                (
                    datetime.now().isoformat(),
                    iteration_id,
                    conj.get("statement", ""),
                    conj.get("evidence", ""),
                ),
            )

        self.conn.commit()
        return iteration_id

    def get_recent_iterations(self, n: int = 5) -> list[dict]:
        """Get the most recent n iterations."""
        rows = self.conn.execute(
            "SELECT * FROM iterations ORDER BY id DESC LIMIT ?", (n,)
        ).fetchall()
        return [dict(r) for r in rows]

    def get_all_conjectures(self) -> list[dict]:
        """Get all conjectures."""
        rows = self.conn.execute(
            "SELECT * FROM conjectures ORDER BY id"
        ).fetchall()
        return [dict(r) for r in rows]

    def search_computations(self, graph_spec: str) -> list[dict]:
        """Search computations for a specific graph."""
        rows = self.conn.execute(
            "SELECT * FROM computations WHERE graph_spec = ? ORDER BY id",
            (graph_spec,),
        ).fetchall()
        return [dict(r) for r in rows]

    def get_stats(self) -> dict:
        """Get summary statistics."""
        return {
            "total_iterations": self.conn.execute("SELECT COUNT(*) FROM iterations").fetchone()[0],
            "total_computations": self.conn.execute("SELECT COUNT(*) FROM computations").fetchone()[0],
            "total_conjectures": self.conn.execute("SELECT COUNT(*) FROM conjectures").fetchone()[0],
            "total_proof_attempts": self.conn.execute("SELECT COUNT(*) FROM proof_attempts").fetchone()[0],
        }

    def close(self):
        self.conn.close()
