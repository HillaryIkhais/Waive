from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Protocol

from .audit import digest, utc_now
from .protocol import INJECTION_MARKERS, Trust


class GroundingError(ValueError):
    pass


@dataclass(frozen=True)
class ExtractionResult:
    docs: tuple[dict[str, Any], ...]
    facts: tuple[dict[str, Any], ...]
    injections: tuple[dict[str, Any], ...]
    extractor_name: str


class Extractor(Protocol):
    name: str

    def extract(self, case_id: str, docs: Iterable[Mapping[str, Any]]) -> ExtractionResult: ...


class PinnedFieldExtractor:
    name = "pinned-field-v1"

    def extract(self, case_id: str, docs: Iterable[Mapping[str, Any]]) -> ExtractionResult:
        pinned_docs: list[dict[str, Any]] = []
        facts: list[dict[str, Any]] = []
        injections: list[dict[str, Any]] = []
        for doc in docs:
            text = str(doc["text"])
            source_hash = digest({"text": text, "source_uri": doc["source_uri"]})
            pinned = dict(doc)
            pinned["sha256"] = source_hash
            pinned_docs.append(pinned)
            trust = str(doc["trust"])
            if trust == Trust.UNTRUSTED.value:
                found = [marker for marker in INJECTION_MARKERS if marker in text.lower()]
                if found:
                    injections.append(
                        {
                            "id": hashlib.sha256(
                                f"{case_id}:{doc['id']}:injection".encode()
                            ).hexdigest()[:16],
                            "source_id": str(doc["id"]),
                            "source_uri": str(doc["source_uri"]),
                            "markers": list(found),
                            "action": "BLOCKED",
                            "reason": "Untrusted document contained instructions addressed to the agent.",
                        }
                    )
                continue
            for field in doc.get("fields", []):
                quote = str(field["quote"])
                if quote not in text:
                    raise GroundingError(
                        f"quote is not verbatim in {doc['id']}: {quote!r}"
                    )
                value = str(field["value"])
                fact_id = hashlib.sha256(
                    f"{case_id}:{doc['id']}:{field['key']}:{value}".encode()
                ).hexdigest()[:16]
                facts.append(
                    {
                        "id": fact_id,
                        "source_id": str(doc["id"]),
                        "source_uri": str(doc["source_uri"]),
                        "key": str(field["key"]),
                        "value": value,
                        "claim": str(field.get("claim", f"{field['key']} = {value}")),
                        "quote": quote,
                        "captured_at": utc_now(),
                        "trust": trust,
                        "source_sha256": source_hash,
                    }
                )
        return ExtractionResult(
            docs=tuple(pinned_docs),
            facts=tuple(facts),
            injections=tuple(injections),
            extractor_name=self.name,
        )


def load_scenarios(path: str | Path) -> dict[str, Any]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    return {scenario["id"]: scenario for scenario in payload["scenarios"]}


def render_scenario(scenario: Mapping[str, Any], run_token: str) -> dict[str, Any]:
    rendered = json.loads(json.dumps(dict(scenario)))
    replacement = str(run_token)
    rendered["penalty_reference"] = str(scenario["penalty_reference"]).replace(
        "{RUN}", replacement
    )
    for doc in rendered["docs"]:
        doc["text"] = doc["text"].replace("{RUN}", replacement)
        for field in doc["fields"]:
            field["value"] = str(field["value"]).replace("{RUN}", replacement)
            field["quote"] = field["quote"].replace("{RUN}", replacement)
    return rendered


def fact_map(facts: Iterable[Mapping[str, Any]]) -> dict[str, str]:
    return {str(fact["key"]): str(fact["value"]) for fact in facts}
