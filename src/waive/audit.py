from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Mapping

from .protocol import CaseState, ReasonCode


def canonical_bytes(value: Mapping[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def digest(value: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def event_hash(
    *,
    sequence: int,
    case_id: str,
    timestamp: str,
    actor: str,
    action: str,
    reason_code: str,
    state: str,
    input_hash: str,
    output_hash: str,
    metadata: Mapping[str, Any],
    previous_hash: str,
) -> str:
    return digest(
        {
            "sequence": sequence,
            "case_id": case_id,
            "timestamp": timestamp,
            "actor": actor,
            "action": action,
            "reason_code": reason_code,
            "state": state,
            "input_hash": input_hash,
            "output_hash": output_hash,
            "metadata": dict(metadata),
            "previous_hash": previous_hash,
        }
    )


class AuditLog:
    def __init__(self, store: Any) -> None:
        self.store = store

    def append(
        self,
        *,
        case_id: str,
        actor: str,
        action: str,
        reason_code: ReasonCode | str,
        state: CaseState | str,
        input_value: Mapping[str, Any] | None = None,
        output_value: Mapping[str, Any] | None = None,
        metadata: Mapping[str, Any] | None = None,
        connection: Any = None,
    ) -> dict[str, Any]:
        conn = connection or self.store.connect()
        own = connection is None
        try:
            sequence = conn.execute("SELECT COALESCE(MAX(sequence), 0) + 1 FROM audit_events").fetchone()[0]
            previous_hash = conn.execute(
                "SELECT hash FROM audit_events ORDER BY sequence DESC LIMIT 1"
            ).fetchone()
            previous = previous_hash[0] if previous_hash else "0" * 64
            timestamp = utc_now()
            reason = reason_code.value if isinstance(reason_code, ReasonCode) else str(reason_code)
            state_value = state.value if isinstance(state, CaseState) else str(state)
            input_hash_value = digest(input_value or {})
            output_hash_value = digest(output_value or {})
            metadata_value = dict(metadata or {})
            record_hash = event_hash(
                sequence=sequence,
                case_id=case_id,
                timestamp=timestamp,
                actor=actor,
                action=action,
                reason_code=reason,
                state=state_value,
                input_hash=input_hash_value,
                output_hash=output_hash_value,
                metadata=metadata_value,
                previous_hash=previous,
            )
            conn.execute(
                """
                INSERT INTO audit_events
                  (sequence, case_id, timestamp, actor, action, reason_code, state,
                   input_hash, output_hash, metadata, previous_hash, hash)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sequence,
                    case_id,
                    timestamp,
                    actor,
                    action,
                    reason,
                    state_value,
                    input_hash_value,
                    output_hash_value,
                    json.dumps(metadata_value, sort_keys=True),
                    previous,
                    record_hash,
                ),
            )
            if own:
                conn.commit()
            return {
                "sequence": sequence,
                "case_id": case_id,
                "timestamp": timestamp,
                "actor": actor,
                "action": action,
                "reason_code": reason,
                "state": state_value,
                "input_hash": input_hash_value,
                "output_hash": output_hash_value,
                "metadata": metadata_value,
                "previous_hash": previous,
                "hash": record_hash,
            }
        finally:
            if own:
                conn.close()

    def verify(self) -> dict[str, Any]:
        conn = self.store.connect()
        try:
            rows = conn.execute("SELECT * FROM audit_events ORDER BY sequence").fetchall()
            previous = "0" * 64
            for row in rows:
                recomputed = event_hash(
                    sequence=row["sequence"],
                    case_id=row["case_id"],
                    timestamp=row["timestamp"],
                    actor=row["actor"],
                    action=row["action"],
                    reason_code=row["reason_code"],
                    state=row["state"],
                    input_hash=row["input_hash"],
                    output_hash=row["output_hash"],
                    metadata=json.loads(row["metadata"]),
                    previous_hash=row["previous_hash"],
                )
                if recomputed != row["hash"] or row["previous_hash"] != previous:
                    return {
                        "ok": False,
                        "events": len(rows),
                        "failed_sequence": row["sequence"],
                        "expected": recomputed,
                        "found": row["hash"],
                    }
                previous = row["hash"]
            return {"ok": True, "events": len(rows), "head": previous}
        finally:
            conn.close()
