"""Structured knowledge base with tagged entries and relevance-based retrieval.

Replaces flat lists of strings with a proper knowledge store that supports:
- Typed entries (computational_result, insight, conjecture, dead_end, technique)
- Tag-based categorization and retrieval
- Automatic deduplication via semantic similarity
- Relevance-based summary generation for agent context
- Conjecture lifecycle tracking (proposed → testing → confirmed/disproven/revised)
"""

from __future__ import annotations

import json
import sqlite3
import hashlib
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class EntryType(str, Enum):
    COMPUTATIONAL_RESULT = "computational_result"
    INSIGHT = "insight"
    CONJECTURE = "conjecture"
    DEAD_END = "dead_end"
    TECHNIQUE = "technique"
    PROCEDURE = "procedure"


class ConjectureStatus(str, Enum):
    PROPOSED = "proposed"
    TESTING = "testing"
    CONFIRMED = "confirmed"
    DISPROVEN = "disproven"
    REVISED = "revised"  # superseded by a new conjecture


class KnowledgeBase:
    """SQLite-backed structured knowledge store."""

    def __init__(self, db_path: str | Path = "data/knowledge.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entry_type TEXT NOT NULL,
                content TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                tags TEXT NOT NULL DEFAULT '[]',
                confidence TEXT DEFAULT 'verified',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                iteration INTEGER DEFAULT 0,
                superseded_by INTEGER DEFAULT NULL,
                metadata TEXT NOT NULL DEFAULT '{}',
                FOREIGN KEY (superseded_by) REFERENCES entries(id)
            );

            CREATE TABLE IF NOT EXISTS conjectures (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entry_id INTEGER NOT NULL,
                statement TEXT NOT NULL,
                evidence TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'proposed',
                test_results TEXT NOT NULL DEFAULT '[]',
                counterexample TEXT DEFAULT NULL,
                falsification_attempts INTEGER DEFAULT 0,
                max_falsification_attempts INTEGER DEFAULT 3,
                critique TEXT DEFAULT NULL,
                revised_from INTEGER DEFAULT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (entry_id) REFERENCES entries(id),
                FOREIGN KEY (revised_from) REFERENCES conjectures(id)
            );

            CREATE TABLE IF NOT EXISTS procedures (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entry_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                preconditions TEXT NOT NULL DEFAULT '[]',
                steps TEXT NOT NULL DEFAULT '[]',
                expected_outcome TEXT NOT NULL DEFAULT '',
                applicable_to TEXT NOT NULL DEFAULT '[]',
                success_count INTEGER DEFAULT 0,
                failure_count INTEGER DEFAULT 0,
                success_cases TEXT NOT NULL DEFAULT '[]',
                failure_cases TEXT NOT NULL DEFAULT '[]',
                follow_up TEXT DEFAULT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (entry_id) REFERENCES entries(id)
            );

            CREATE INDEX IF NOT EXISTS idx_entries_type ON entries(entry_type);
            CREATE INDEX IF NOT EXISTS idx_entries_hash ON entries(content_hash);
            CREATE INDEX IF NOT EXISTS idx_entries_tags ON entries(tags);
            CREATE INDEX IF NOT EXISTS idx_conjectures_status ON conjectures(status);
            CREATE INDEX IF NOT EXISTS idx_procedures_name ON procedures(name);
        """)
        self.conn.commit()

    def _content_hash(self, content: str) -> str:
        """Generate a hash for deduplication."""
        normalized = " ".join(content.lower().split())
        return hashlib.sha256(normalized.encode()).hexdigest()[:16]

    def _is_duplicate(self, content: str, entry_type: str) -> int | None:
        """Check if similar content already exists. Returns entry id if duplicate."""
        content_hash = self._content_hash(content)
        row = self.conn.execute(
            "SELECT id FROM entries WHERE content_hash = ? AND entry_type = ? AND superseded_by IS NULL",
            (content_hash, entry_type),
        ).fetchone()
        if row:
            return row["id"]

        # Also check for substring containment within same type
        normalized = " ".join(content.lower().split())
        rows = self.conn.execute(
            "SELECT id, content FROM entries WHERE entry_type = ? AND superseded_by IS NULL",
            (entry_type,),
        ).fetchall()
        for row in rows:
            existing = " ".join(row["content"].lower().split())
            # If the new content is >80% contained in existing, skip
            if len(normalized) > 20 and normalized[:len(normalized)//2] in existing:
                return row["id"]
        return None

    # ── Core CRUD ──

    def add_entry(
        self,
        entry_type: EntryType | str,
        content: str,
        tags: list[str] | None = None,
        confidence: str = "verified",
        iteration: int = 0,
        metadata: dict | None = None,
    ) -> int | None:
        """Add a knowledge entry. Returns entry id, or None if duplicate."""
        entry_type = entry_type.value if isinstance(entry_type, EntryType) else str(entry_type)
        tags = tags or []
        metadata = metadata or {}

        existing_id = self._is_duplicate(content, entry_type)
        if existing_id is not None:
            # Update the existing entry instead
            now = datetime.now().isoformat()
            self.conn.execute(
                "UPDATE entries SET updated_at = ?, iteration = MAX(iteration, ?) WHERE id = ?",
                (now, iteration, existing_id),
            )
            self.conn.commit()
            return existing_id

        now = datetime.now().isoformat()
        cursor = self.conn.execute(
            """INSERT INTO entries (entry_type, content, content_hash, tags, confidence, created_at, updated_at, iteration, metadata)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                entry_type,
                content,
                self._content_hash(content),
                json.dumps(tags),
                confidence,
                now,
                now,
                iteration,
                json.dumps(metadata),
            ),
        )
        self.conn.commit()
        return cursor.lastrowid

    def update_entry(self, entry_id: int, content: str | None = None, tags: list[str] | None = None, confidence: str | None = None):
        """Update an existing entry."""
        updates = []
        params = []
        if content is not None:
            updates.extend(["content = ?", "content_hash = ?"])
            params.extend([content, self._content_hash(content)])
        if tags is not None:
            updates.append("tags = ?")
            params.append(json.dumps(tags))
        if confidence is not None:
            updates.append("confidence = ?")
            params.append(confidence)
        updates.append("updated_at = ?")
        params.append(datetime.now().isoformat())
        params.append(entry_id)

        self.conn.execute(f"UPDATE entries SET {', '.join(updates)} WHERE id = ?", params)
        self.conn.commit()

    def supersede_entry(self, old_id: int, new_id: int):
        """Mark an entry as superseded by a newer one."""
        self.conn.execute("UPDATE entries SET superseded_by = ? WHERE id = ?", (new_id, old_id))
        self.conn.commit()

    # ── Conjecture lifecycle ──

    def add_conjecture(
        self,
        statement: str,
        evidence: str = "",
        tags: list[str] | None = None,
        iteration: int = 0,
        test_cases: list[str] | None = None,
        revised_from: int | None = None,
    ) -> tuple[int, int]:
        """Add a conjecture. Returns (entry_id, conjecture_id)."""
        entry_id = self.add_entry(
            EntryType.CONJECTURE,
            statement,
            tags=tags or ["conjecture"],
            confidence="unverified",
            iteration=iteration,
            metadata={"evidence": evidence, "test_cases": test_cases or []},
        )
        # add_entry may have returned an existing entry if duplicate
        existing = self.conn.execute(
            "SELECT id FROM conjectures WHERE entry_id = ?", (entry_id,)
        ).fetchone()
        if existing:
            return entry_id, existing["id"]

        now = datetime.now().isoformat()
        cursor = self.conn.execute(
            """INSERT INTO conjectures (entry_id, statement, evidence, status, test_results, revised_from, created_at, updated_at)
               VALUES (?, ?, ?, 'proposed', '[]', ?, ?, ?)""",
            (entry_id, statement, evidence, revised_from, now, now),
        )
        self.conn.commit()
        return entry_id, cursor.lastrowid

    def get_pending_conjectures(self) -> list[dict]:
        """Get conjectures that need testing (proposed or testing status)."""
        rows = self.conn.execute(
            """SELECT c.*, e.tags, e.iteration FROM conjectures c
               JOIN entries e ON c.entry_id = e.id
               WHERE c.status IN ('proposed', 'testing')
               AND e.superseded_by IS NULL
               ORDER BY c.id""",
        ).fetchall()
        return [dict(r) for r in rows]

    def update_conjecture_status(
        self,
        conjecture_id: int,
        status: ConjectureStatus | str,
        test_result: dict | None = None,
        counterexample: str | None = None,
        critique: str | None = None,
    ):
        """Update conjecture status and optionally add test results."""
        status = str(status)
        now = datetime.now().isoformat()

        updates = ["status = ?", "updated_at = ?"]
        params = [status, now]

        if counterexample is not None:
            updates.append("counterexample = ?")
            params.append(counterexample)
        if critique is not None:
            updates.append("critique = ?")
            params.append(critique)

        # Increment falsification attempts
        if test_result is not None:
            updates.append("falsification_attempts = falsification_attempts + 1")

        params.append(conjecture_id)
        self.conn.execute(
            f"UPDATE conjectures SET {', '.join(updates)} WHERE id = ?", params
        )

        # Append test result to the list
        if test_result is not None:
            row = self.conn.execute(
                "SELECT test_results FROM conjectures WHERE id = ?", (conjecture_id,)
            ).fetchone()
            results = json.loads(row["test_results"])
            results.append(test_result)
            self.conn.execute(
                "UPDATE conjectures SET test_results = ? WHERE id = ?",
                (json.dumps(results), conjecture_id),
            )

        # Update the parent entry confidence
        if status == ConjectureStatus.CONFIRMED:
            entry_id = self.conn.execute(
                "SELECT entry_id FROM conjectures WHERE id = ?", (conjecture_id,)
            ).fetchone()["entry_id"]
            self.update_entry(entry_id, confidence="confirmed")
        elif status == ConjectureStatus.DISPROVEN:
            entry_id = self.conn.execute(
                "SELECT entry_id FROM conjectures WHERE id = ?", (conjecture_id,)
            ).fetchone()["entry_id"]
            self.update_entry(entry_id, confidence="disproven")

        self.conn.commit()

    def revise_conjecture(
        self,
        old_conjecture_id: int,
        new_statement: str,
        new_evidence: str = "",
        tags: list[str] | None = None,
        iteration: int = 0,
    ) -> tuple[int, int]:
        """Mark old conjecture as revised and create a new one."""
        self.update_conjecture_status(old_conjecture_id, ConjectureStatus.REVISED)
        entry_id, conj_id = self.add_conjecture(
            new_statement, new_evidence, tags=tags, iteration=iteration,
            revised_from=old_conjecture_id,
        )
        return entry_id, conj_id

    # ── Procedure lifecycle ──

    def add_procedure(
        self,
        name: str,
        preconditions: list[str],
        steps: list[str],
        expected_outcome: str,
        applicable_to: list[str] | None = None,
        tags: list[str] | None = None,
        follow_up: str | None = None,
        iteration: int = 0,
    ) -> tuple[int, int]:
        """Add a learned procedure. Returns (entry_id, procedure_id).

        A procedure is an actionable recipe the agent discovered works.
        E.g., "to prove Cn has a graceful labeling, reduce P mod ideal and check nonzero."
        """
        content = f"PROCEDURE: {name} — {expected_outcome}"
        tags = tags or []
        tags.append("procedure")
        entry_id = self.add_entry(
            EntryType.PROCEDURE,
            content,
            tags=tags,
            confidence="tested",
            iteration=iteration,
            metadata={
                "preconditions": preconditions,
                "steps": steps,
                "expected_outcome": expected_outcome,
            },
        )

        # Check if procedure already exists for this entry
        existing = self.conn.execute(
            "SELECT id FROM procedures WHERE entry_id = ?", (entry_id,)
        ).fetchone()
        if existing:
            return entry_id, existing["id"]

        now = datetime.now().isoformat()
        cursor = self.conn.execute(
            """INSERT INTO procedures (entry_id, name, preconditions, steps, expected_outcome,
               applicable_to, follow_up, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                entry_id,
                name,
                json.dumps(preconditions),
                json.dumps(steps),
                expected_outcome,
                json.dumps(applicable_to or []),
                follow_up,
                now,
                now,
            ),
        )
        self.conn.commit()
        return entry_id, cursor.lastrowid

    def get_active_procedures(self) -> list[dict]:
        """Get all active procedures (not superseded)."""
        rows = self.conn.execute(
            """SELECT p.*, e.tags, e.confidence FROM procedures p
               JOIN entries e ON p.entry_id = e.id
               WHERE e.superseded_by IS NULL
               ORDER BY p.success_count DESC, p.id DESC""",
        ).fetchall()
        results = []
        for r in rows:
            d = dict(r)
            d["preconditions"] = json.loads(d["preconditions"])
            d["steps"] = json.loads(d["steps"])
            d["applicable_to"] = json.loads(d["applicable_to"])
            d["success_cases"] = json.loads(d["success_cases"])
            d["failure_cases"] = json.loads(d["failure_cases"])
            results.append(d)
        return results

    def record_procedure_outcome(
        self,
        procedure_id: int,
        case: str,
        success: bool,
        details: str = "",
    ) -> dict | None:
        """Record that a procedure was applied to a case. Returns a follow-up suggestion if applicable."""
        now = datetime.now().isoformat()
        row = self.conn.execute(
            "SELECT success_cases, failure_cases, applicable_to, follow_up, name, steps, preconditions, expected_outcome FROM procedures WHERE id = ?",
            (procedure_id,),
        ).fetchone()
        if not row:
            return None

        if success:
            cases = json.loads(row["success_cases"])
            if case not in cases:
                cases.append(case)
            self.conn.execute(
                "UPDATE procedures SET success_count = success_count + 1, success_cases = ?, updated_at = ? WHERE id = ?",
                (json.dumps(cases), now, procedure_id),
            )
        else:
            cases = json.loads(row["failure_cases"])
            if case not in cases:
                cases.append(case)
            self.conn.execute(
                "UPDATE procedures SET failure_count = failure_count + 1, failure_cases = ?, updated_at = ? WHERE id = ?",
                (json.dumps(cases), now, procedure_id),
            )
        self.conn.commit()

        # Derive follow-up: suggest the next case in the family
        follow_up = self._derive_follow_up(row, case, success)
        return follow_up

    def _derive_follow_up(self, procedure_row, case: str, success: bool) -> dict | None:
        """Suggest a follow-up action based on a procedure outcome.

        If a procedure worked on C5, suggest trying C6.
        If it worked on C3+C4, suggest C3+C5 or C4+C4.
        """
        if not success:
            return {"action": "investigate_failure", "case": case,
                    "suggestion": f"Procedure '{procedure_row['name']}' failed on {case}. "
                                  f"Check if preconditions were met, or record as a dead end."}

        import re
        # Parse the case as a graph spec to suggest next cases
        components = re.findall(r'C(\d+)', case)
        if not components:
            return None

        components = sorted([int(c) for c in components])
        suggestions = []

        if len(components) == 1:
            # Single cycle: suggest next cycle
            n = components[0]
            suggestions.append(f"C{n+1}")
            if n >= 4:
                suggestions.append(f"C{n+2}")
        else:
            # Union: suggest incrementing the largest component, or adding C2
            largest = max(components)
            others = [c for c in components if c != largest]
            new_components = others + [largest + 1]
            suggestions.append("+".join(f"C{c}" for c in sorted(new_components)))
            # Also suggest adding another small cycle
            all_plus_c2 = components + [2]
            suggestions.append("+".join(f"C{c}" for c in sorted(all_plus_c2)))

        if suggestions:
            return {
                "action": "apply_next",
                "procedure": procedure_row["name"],
                "completed_case": case,
                "suggested_cases": suggestions,
                "suggestion": f"Procedure '{procedure_row['name']}' succeeded on {case}. "
                              f"Try applying it to: {', '.join(suggestions)}",
            }
        return None

    # ── Retrieval ──

    def get_entries_by_type(self, entry_type: EntryType | str, active_only: bool = True) -> list[dict]:
        """Get all entries of a given type."""
        query = "SELECT * FROM entries WHERE entry_type = ?"
        if active_only:
            query += " AND superseded_by IS NULL"
        query += " ORDER BY id DESC"
        type_val = entry_type.value if isinstance(entry_type, EntryType) else str(entry_type)
        rows = self.conn.execute(query, (type_val,)).fetchall()
        return [dict(r) for r in rows]

    def get_entries_by_tags(self, tags: list[str], match_any: bool = True) -> list[dict]:
        """Get entries matching given tags."""
        all_rows = self.conn.execute(
            "SELECT * FROM entries WHERE superseded_by IS NULL ORDER BY id DESC"
        ).fetchall()
        results = []
        for row in all_rows:
            entry_tags = json.loads(row["tags"])
            if match_any:
                if any(t in entry_tags for t in tags):
                    results.append(dict(row))
            else:
                if all(t in entry_tags for t in tags):
                    results.append(dict(row))
        return results

    def get_relevant_context(self, strategy: str, max_entries: int = 20) -> list[dict]:
        """Get entries most relevant to a given strategy.

        Uses tag matching and keyword overlap to rank entries.
        """
        # Map strategies to relevant tags
        strategy_tags = {
            "edge_only_polynomial_with_vertex_constraint": ["edge_only", "polynomial", "vertex_constraint", "monomial", "nullstellensatz"],
            "generalized_nullstellensatz": ["nullstellensatz", "polynomial", "ideal_reduction", "theorem"],
            "symmetry_analysis_of_cancellation": ["symmetry", "cancellation", "automorphism", "orbit"],
            "alternative_monomial_in_original_P": ["monomial", "alternative", "polynomial", "coefficient"],
            "finite_field_analysis": ["finite_field", "modular", "prime", "CRT"],
            "labeling_class_decomposition": ["labeling", "decomposition", "bijection", "pattern"],
            "inductive_structure": ["inductive", "recurrence", "pattern", "sequence"],
        }

        relevant_tags = strategy_tags.get(strategy, [])
        strategy_keywords = strategy.lower().replace("_", " ").split()

        all_rows = self.conn.execute(
            "SELECT * FROM entries WHERE superseded_by IS NULL ORDER BY id DESC"
        ).fetchall()

        scored = []
        for row in all_rows:
            entry_tags = json.loads(row["tags"])
            content_lower = row["content"].lower()

            # Score by tag overlap
            tag_score = sum(1 for t in relevant_tags if t in entry_tags) * 3

            # Score by keyword overlap in content
            keyword_score = sum(1 for kw in strategy_keywords if kw in content_lower)

            # Boost confirmed/verified entries
            confidence_boost = 2 if row["confidence"] in ("verified", "confirmed") else 0

            # Boost computational results (always useful)
            type_boost = 1 if row["entry_type"] == "computational_result" else 0

            total = tag_score + keyword_score + confidence_boost + type_boost
            if total > 0:
                scored.append((total, dict(row)))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [entry for _, entry in scored[:max_entries]]

    # ── Summary generation ──

    def generate_summary(self, strategy: str | None = None, max_chars: int = 3000) -> str:
        """Generate a focused summary for the agent's context window.

        If strategy is provided, prioritize entries relevant to that strategy.
        Always includes: confirmed findings, active conjectures, dead ends.
        """
        lines = []
        chars = 0

        def _add(text: str) -> bool:
            nonlocal chars
            if chars + len(text) > max_chars:
                return False
            lines.append(text)
            chars += len(text)
            return True

        # 1. Confirmed findings (always included, highest priority)
        confirmed = self.get_entries_by_type(EntryType.INSIGHT)
        confirmed = [e for e in confirmed if e["confidence"] in ("verified", "confirmed")]
        if confirmed:
            _add("\n### ESTABLISHED FINDINGS (proven — do NOT re-derive)")
            for e in confirmed[:10]:
                if not _add(f"- {e['content'][:200]}"):
                    break

        # 2. Computational results summary
        comp_results = self.get_entries_by_type(EntryType.COMPUTATIONAL_RESULT)
        if comp_results:
            _add("\n### Computational Results")
            for e in comp_results[:15]:
                if not _add(f"- {e['content'][:150]}"):
                    break

        # 3. Active conjectures needing testing
        pending = self.get_pending_conjectures()
        if pending:
            _add("\n### CONJECTURES NEEDING VERIFICATION")
            _add("Priority: TEST these before exploring new territory.")
            for c in pending[:5]:
                status_detail = f"[{c['status']}] (tested {c['falsification_attempts']}/{c['max_falsification_attempts']}x)"
                if not _add(f"- {status_detail} {c['statement'][:200]}"):
                    break

        # 4. Dead ends
        dead_ends = self.get_entries_by_type(EntryType.DEAD_END)
        if dead_ends:
            _add(f"\n### Dead Ends — do NOT revisit ({len(dead_ends)} total)")
            for e in dead_ends[:5]:
                if not _add(f"- {e['content'][:150]}"):
                    break

        # 5. Strategy-relevant context
        if strategy:
            relevant = self.get_relevant_context(strategy, max_entries=5)
            # Filter out entries already shown
            shown_ids = {e.get("id") for section in [confirmed, comp_results, dead_ends] for e in section}
            relevant = [e for e in relevant if e["id"] not in shown_ids]
            if relevant:
                _add(f"\n### Context Relevant to Current Strategy")
                for e in relevant[:5]:
                    if not _add(f"- [{e['entry_type']}] {e['content'][:200]}"):
                        break

        # 6. LEARNED PROCEDURES — rendered as behavioral directives
        procedures = self.get_active_procedures()
        if procedures:
            _add("\n### AVAILABLE PROCEDURES — USE THESE before trying new approaches")
            _add("These are proven techniques you discovered. Apply them to new cases.")
            for proc in procedures:
                reliability = ""
                total = proc["success_count"] + proc["failure_count"]
                if total > 0:
                    rate = proc["success_count"] / total * 100
                    reliability = f" ({rate:.0f}% success, {total} cases)"
                header = f"\n**→ {proc['name']}**{reliability}"
                if not _add(header):
                    break
                if proc["preconditions"]:
                    _add(f"  When: {'; '.join(proc['preconditions'][:3])}")
                for i, step in enumerate(proc["steps"][:5], 1):
                    if not _add(f"  {i}. {step}"):
                        break
                if proc["expected_outcome"]:
                    _add(f"  → Expected: {proc['expected_outcome'][:150]}")
                if proc["success_cases"]:
                    _add(f"  ✓ Worked on: {', '.join(proc['success_cases'][:8])}")
                if proc["failure_cases"]:
                    _add(f"  ✗ Failed on: {', '.join(proc['failure_cases'][:5])}")
                # Inject follow-up directive if applicable
                if proc.get("follow_up"):
                    _add(f"  **NEXT**: {proc['follow_up']}")

        # 7. Techniques discovered (non-procedure techniques)
        techniques = self.get_entries_by_type(EntryType.TECHNIQUE)
        if techniques:
            _add("\n### Known Techniques")
            for e in techniques[:3]:
                if not _add(f"- {e['content'][:200]}"):
                    break

        return "\n".join(lines)

    # ── Migration from flat state ──

    def import_from_state(self, state) -> dict:
        """Import entries from an existing ResearchState object.

        Returns counts of imported entries by type.
        """
        counts = {"insights": 0, "dead_ends": 0, "conjectures": 0, "computational": 0}

        # Import established findings as insights
        for finding in getattr(state, "established_findings", []):
            tags = self._auto_tag(finding)
            entry_id = self.add_entry(EntryType.INSIGHT, finding, tags=tags)
            if entry_id:
                counts["insights"] += 1

        # Import dead ends
        for de in getattr(state, "dead_ends", []):
            content = de if isinstance(de, str) else de.get("summary", str(de))
            tags = self._auto_tag(content)
            tags.append("dead_end")
            entry_id = self.add_entry(EntryType.DEAD_END, content, tags=tags)
            if entry_id:
                counts["dead_ends"] += 1

        # Import conjectures
        for conj in getattr(state, "conjectures", []):
            statement = conj.get("statement", str(conj))
            evidence = conj.get("evidence", "")
            tags = self._auto_tag(statement)
            self.add_conjecture(statement, evidence, tags=tags,
                              iteration=conj.get("iteration", 0))
            counts["conjectures"] += 1

        # Import known coefficients as computational results
        for graph, coeff in getattr(state, "known_coefficients", {}).items():
            content = f"{graph}: standard monomial coefficient = {coeff} ({'nonzero' if coeff != 0 else 'zero'})"
            tags = ["coefficient", "standard_monomial"]
            if coeff == 0:
                tags.append("zero_coefficient")
            else:
                tags.append("nonzero_coefficient")
            self.add_entry(EntryType.COMPUTATIONAL_RESULT, content, tags=tags)
            counts["computational"] += 1

        return counts

    def _auto_tag(self, content: str) -> list[str]:
        """Automatically generate tags from content."""
        tags = []
        content_lower = content.lower()

        tag_keywords = {
            "polynomial": ["polynomial", "p1", "p2"],
            "monomial": ["monomial", "exponent"],
            "coefficient": ["coefficient"],
            "cancellation": ["cancellation", "cancel"],
            "symmetry": ["symmetry", "automorphism", "orbit", "rotation"],
            "nullstellensatz": ["nullstellensatz"],
            "edge_only": ["edge-only", "edge only", "p2 only", "p2 alone"],
            "labeling": ["labeling", "graceful"],
            "finite_field": ["mod p", "prime", "finite field", "gf("],
            "alternative": ["alternative", "permutation"],
        }

        for tag, keywords in tag_keywords.items():
            if any(kw in content_lower for kw in keywords):
                tags.append(tag)

        # Tag specific graphs mentioned
        import re
        graph_refs = re.findall(r'C\d+', content)
        for g in set(graph_refs):
            tags.append(g.lower())

        return tags

    # ── Stats ──

    def get_stats(self) -> dict:
        """Get summary statistics."""
        return {
            "total_entries": self.conn.execute("SELECT COUNT(*) FROM entries WHERE superseded_by IS NULL").fetchone()[0],
            "insights": self.conn.execute("SELECT COUNT(*) FROM entries WHERE entry_type = 'insight' AND superseded_by IS NULL").fetchone()[0],
            "computational_results": self.conn.execute("SELECT COUNT(*) FROM entries WHERE entry_type = 'computational_result' AND superseded_by IS NULL").fetchone()[0],
            "conjectures_total": self.conn.execute("SELECT COUNT(*) FROM conjectures").fetchone()[0],
            "conjectures_pending": self.conn.execute("SELECT COUNT(*) FROM conjectures WHERE status IN ('proposed', 'testing')").fetchone()[0],
            "conjectures_confirmed": self.conn.execute("SELECT COUNT(*) FROM conjectures WHERE status = 'confirmed'").fetchone()[0],
            "conjectures_disproven": self.conn.execute("SELECT COUNT(*) FROM conjectures WHERE status = 'disproven'").fetchone()[0],
            "dead_ends": self.conn.execute("SELECT COUNT(*) FROM entries WHERE entry_type = 'dead_end' AND superseded_by IS NULL").fetchone()[0],
            "procedures": self.conn.execute("SELECT COUNT(*) FROM procedures").fetchone()[0],
        }

    def close(self):
        self.conn.close()
