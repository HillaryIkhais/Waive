from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Mapping

from .audit import AuditLog, digest, utc_now
from .protocol import ALLOWED_TRANSITIONS, CaseState, ReasonCode


class StateTransitionError(RuntimeError):
    pass


class Store:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.audit = AuditLog(self)
        self.init_db()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=15000")
        return conn

    def init_db(self) -> None:
        conn = self.connect()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS cases (
                    id TEXT PRIMARY KEY,
                    scenario_id TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    state TEXT NOT NULL,
                    verdict TEXT,
                    reason_code TEXT,
                    reason TEXT,
                    company_number TEXT NOT NULL,
                    penalty_reference TEXT NOT NULL,
                    authorized INTEGER NOT NULL DEFAULT 0,
                    killed INTEGER NOT NULL DEFAULT 0,
                    data TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS facts (
                    id TEXT PRIMARY KEY,
                    case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
                    source_id TEXT NOT NULL,
                    key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    claim TEXT NOT NULL,
                    quote TEXT NOT NULL,
                    captured_at TEXT NOT NULL,
                    trust TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS ledger_entries (
                    id TEXT PRIMARY KEY,
                    case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
                    claim TEXT NOT NULL,
                    fact_id TEXT NOT NULL,
                    source_id TEXT NOT NULL,
                    quote TEXT NOT NULL,
                    verdict TEXT NOT NULL,
                    reason_code TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS audit_events (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    case_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    action TEXT NOT NULL,
                    reason_code TEXT NOT NULL,
                    state TEXT NOT NULL,
                    input_hash TEXT NOT NULL,
                    output_hash TEXT NOT NULL,
                    metadata TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    hash TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS portal_appeals (
                    id TEXT PRIMARY KEY,
                    case_id TEXT NOT NULL,
                    company_number TEXT NOT NULL,
                    penalty_reference TEXT NOT NULL,
                    idempotency_key TEXT NOT NULL UNIQUE,
                    status TEXT NOT NULL,
                    confirmation_ref TEXT NOT NULL UNIQUE,
                    created_at TEXT NOT NULL,
                    payload TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS portal_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    appeal_id TEXT NOT NULL REFERENCES portal_appeals(id) ON DELETE CASCADE,
                    timestamp TEXT NOT NULL,
                    status TEXT NOT NULL,
                    message TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS kill_state (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    enabled INTEGER NOT NULL,
                    updated_at TEXT NOT NULL
                );

                INSERT OR IGNORE INTO kill_state (id, enabled, updated_at)
                VALUES (1, 0, '{timestamp}');
                """.format(timestamp=utc_now())
            )
            conn.commit()
        finally:
            conn.close()

    def create_case(
        self,
        *,
        case_id: str,
        scenario_id: str,
        run_id: str,
        company_number: str,
        penalty_reference: str,
        data: Mapping[str, Any],
    ) -> dict[str, Any]:
        now = utc_now()
        conn = self.connect()
        try:
            conn.execute(
                """
                INSERT INTO cases
                  (id, scenario_id, run_id, created_at, updated_at, state, verdict,
                   reason_code, reason, company_number, penalty_reference, authorized, killed, data)
                VALUES (?, ?, ?, ?, ?, ?, NULL, NULL, NULL, ?, ?, 0, 0, ?)
                """,
                (
                    case_id,
                    scenario_id,
                    run_id,
                    now,
                    now,
                    CaseState.INTAKE.value,
                    company_number,
                    penalty_reference,
                    json.dumps(dict(data), sort_keys=True),
                ),
            )
            conn.commit()
        finally:
            conn.close()
        return self.get_case(case_id)

    def get_case(self, case_id: str) -> dict[str, Any]:
        conn = self.connect()
        try:
            row = conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
            if row is None:
                raise KeyError(case_id)
            return self._decode_case(row)
        finally:
            conn.close()

    def list_cases(self) -> list[dict[str, Any]]:
        conn = self.connect()
        try:
            rows = conn.execute("SELECT * FROM cases ORDER BY created_at DESC").fetchall()
            return [self._decode_case(row) for row in rows]
        finally:
            conn.close()

    @staticmethod
    def _decode_case(row: sqlite3.Row) -> dict[str, Any]:
        result = dict(row)
        result["data"] = json.loads(result["data"])
        result["authorized"] = bool(result["authorized"])
        result["killed"] = bool(result["killed"])
        return result

    def update_case(
        self,
        case_id: str,
        *,
        state: CaseState | None = None,
        verdict: Any = None,
        reason_code: Any = None,
        reason: str | None = None,
        authorized: bool | None = None,
        killed: bool | None = None,
        data: Mapping[str, Any] | None = None,
        connection: Any = None,
    ) -> dict[str, Any]:
        conn = connection or self.connect()
        own = connection is None
        try:
            current = conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
            if current is None:
                raise KeyError(case_id)
            merged = json.loads(current["data"])
            if data is not None:
                merged.update(dict(data))
            conn.execute(
                """
                UPDATE cases SET state=?, verdict=?, reason_code=?, reason=?,
                    authorized=?, killed=?, data=?, updated_at=?
                WHERE id=?
                """,
                (
                    state.value if isinstance(state, CaseState) else (state or current["state"]),
                    verdict if verdict is not None else current["verdict"],
                    (
                        reason_code.value
                        if hasattr(reason_code, "value")
                        else (reason_code if reason_code is not None else current["reason_code"])
                    ),
                    reason if reason is not None else current["reason"],
                    int(current["authorized"] if authorized is None else authorized),
                    int(current["killed"] if killed is None else killed),
                    json.dumps(merged, sort_keys=True),
                    utc_now(),
                    case_id,
                ),
            )
            if own:
                conn.commit()
        finally:
            if own:
                conn.close()
        return self.get_case(case_id)

    def transition(self, case_id: str, target: CaseState, connection: Any = None) -> dict[str, Any]:
        case = self.get_case(case_id)
        current = CaseState(case["state"])
        if target not in ALLOWED_TRANSITIONS[current]:
            raise StateTransitionError(f"{current.value} -> {target.value} is not allowed")
        return self.update_case(case_id, state=target, connection=connection)

    def save_facts(self, case_id: str, facts: list[Mapping[str, Any]]) -> None:
        conn = self.connect()
        try:
            for fact in facts:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO facts
                      (id, case_id, source_id, key, value, claim, quote, captured_at, trust)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        fact["id"],
                        case_id,
                        fact["source_id"],
                        fact["key"],
                        str(fact["value"]),
                        fact["claim"],
                        fact["quote"],
                        fact["captured_at"],
                        fact["trust"],
                    ),
                )
            conn.commit()
        finally:
            conn.close()

    def get_facts(self, case_id: str) -> list[dict[str, Any]]:
        conn = self.connect()
        try:
            rows = conn.execute(
                "SELECT * FROM facts WHERE case_id=? ORDER BY rowid", (case_id,)
            ).fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()

    def save_ledger(self, case_id: str, entries: list[Mapping[str, Any]]) -> None:
        conn = self.connect()
        try:
            for entry in entries:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO ledger_entries
                      (id, case_id, claim, fact_id, source_id, quote, verdict, reason_code)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        entry["id"],
                        case_id,
                        entry["claim"],
                        entry["fact_id"],
                        entry["source_id"],
                        entry["quote"],
                        entry["verdict"],
                        entry["reason_code"],
                    ),
                )
            conn.commit()
        finally:
            conn.close()

    def get_ledger(self, case_id: str) -> list[dict[str, Any]]:
        conn = self.connect()
        try:
            rows = conn.execute(
                "SELECT * FROM ledger_entries WHERE case_id=? ORDER BY rowid", (case_id,)
            ).fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()

    def get_events(self, case_id: str) -> list[dict[str, Any]]:
        conn = self.connect()
        try:
            rows = conn.execute(
                "SELECT * FROM audit_events WHERE case_id=? ORDER BY sequence", (case_id,)
            ).fetchall()
            result = []
            for row in rows:
                item = dict(row)
                item["metadata"] = json.loads(item["metadata"])
                result.append(item)
            return result
        finally:
            conn.close()

    def create_portal_appeal(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        conn = self.connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute(
                "SELECT * FROM portal_appeals WHERE idempotency_key=?",
                (payload["idempotency_key"],),
            ).fetchone()
            if existing is not None:
                conn.execute(
                    "INSERT INTO portal_events (appeal_id, timestamp, status, message) VALUES (?, ?, ?, ?)",
                    (
                        existing["id"],
                        utc_now(),
                        existing["status"],
                        "Duplicate submit attempt refused by One-Shot Guard",
                    ),
                )
                conn.commit()
                return {"appeal": dict(existing), "duplicate": True}

            appeal_id = payload["idempotency_key"][:24]
            confirmation = f"CH-SBX-{digest({'key': payload['idempotency_key']})[:12].upper()}"
            conn.execute(
                """
                INSERT INTO portal_appeals
                  (id, case_id, company_number, penalty_reference, idempotency_key,
                   status, confirmation_ref, created_at, payload)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    appeal_id,
                    payload["case_id"],
                    payload["company_number"],
                    payload["penalty_reference"],
                    payload["idempotency_key"],
                    "RECEIVED",
                    confirmation,
                    utc_now(),
                    json.dumps(dict(payload), sort_keys=True),
                ),
            )
            conn.execute(
                "INSERT INTO portal_events (appeal_id, timestamp, status, message) VALUES (?, ?, ?, ?)",
                (appeal_id, utc_now(), "RECEIVED", "Appeal received by sandbox portal"),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM portal_appeals WHERE id=?", (appeal_id,)
            ).fetchone()
            return {"appeal": dict(row), "duplicate": False}
        finally:
            conn.close()

    def get_portal_appeal_by_key(self, key: str) -> dict[str, Any] | None:
        conn = self.connect()
        try:
            row = conn.execute(
                "SELECT * FROM portal_appeals WHERE idempotency_key=?", (key,)
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def get_portal_appeal_by_ref(self, ref: str) -> dict[str, Any] | None:
        conn = self.connect()
        try:
            row = conn.execute(
                "SELECT * FROM portal_appeals WHERE confirmation_ref=?", (ref,)
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def list_portal_appeals(self) -> list[dict[str, Any]]:
        conn = self.connect()
        try:
            rows = conn.execute(
                "SELECT * FROM portal_appeals ORDER BY created_at DESC"
            ).fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()

    def portal_appeal_events(self, appeal_id: str) -> list[dict[str, Any]]:
        conn = self.connect()
        try:
            rows = conn.execute(
                "SELECT * FROM portal_events WHERE appeal_id=? ORDER BY id", (appeal_id,)
            ).fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()

    def kill(self, enabled: bool) -> bool:
        conn = self.connect()
        try:
            conn.execute(
                "UPDATE kill_state SET enabled=?, updated_at=? WHERE id=1",
                (int(enabled), utc_now()),
            )
            conn.commit()
            return enabled
        finally:
            conn.close()

    def is_killed(self) -> bool:
        conn = self.connect()
        try:
            row = conn.execute("SELECT enabled FROM kill_state WHERE id=1").fetchone()
            return bool(row["enabled"])
        finally:
            conn.close()

    def export_case(self, case_id: str) -> dict[str, Any]:
        case = self.get_case(case_id)
        return {
            "case": case,
            "facts": self.get_facts(case_id),
            "ledger": self.get_ledger(case_id),
            "audit": self.get_events(case_id),
        }

    def verify_invariants(self) -> dict[str, Any]:
        conn = self.connect()
        try:
            duplicates = conn.execute(
                """
                SELECT company_number, penalty_reference, COUNT(*) AS n
                FROM portal_appeals GROUP BY company_number, penalty_reference HAVING n > 1
                """
            ).fetchall()
            cases_without_ledger = conn.execute(
                """
                SELECT c.id FROM cases c
                LEFT JOIN ledger_entries l ON l.case_id=c.id
                WHERE c.state IN ('SUBMITTED','REFUSED') AND l.id IS NULL
                """
            ).fetchall()
            submitted_without_appeal = conn.execute(
                """
                SELECT c.id FROM cases c
                LEFT JOIN portal_appeals p ON p.case_id=c.id
                WHERE c.state='SUBMITTED' AND p.id IS NULL
                """
            ).fetchall()
            return {
                "ok": not duplicates and not cases_without_ledger and not submitted_without_appeal,
                "duplicate_appeals": [dict(row) for row in duplicates],
                "cases_without_ledger": [row["id"] for row in cases_without_ledger],
                "submitted_without_appeal": [row["id"] for row in submitted_without_appeal],
            }
        finally:
            conn.close()
