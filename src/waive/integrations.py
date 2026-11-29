from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

import httpx

from .config import Config
from .protocol import Mode


class IntegrationError(RuntimeError):
    pass


@dataclass(frozen=True)
class VerificationRecord:
    company_number: str
    company_name: str
    deadline: str
    company_status: str
    filing_history: tuple[Mapping[str, Any], ...]
    source: str
    mode: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "company_number": self.company_number,
            "company_name": self.company_name,
            "deadline": self.deadline,
            "company_status": self.company_status,
            "filing_history": list(self.filing_history),
            "source": self.source,
            "mode": self.mode,
        }


class FileClerkAdapter:
    def __init__(self, config: Config) -> None:
        self.config = config

    def verify(
        self, company_number: str, offline_record: Mapping[str, Any]
    ) -> VerificationRecord:
        mode: Mode = self.config.fileclerk_mode
        if mode == "offline":
            return VerificationRecord(
                company_number=company_number,
                company_name=str(offline_record["company_name"]),
                deadline=str(offline_record["deadline"]),
                company_status=str(offline_record["company_status"]),
                filing_history=tuple(offline_record["filing_history"]),
                source="fileclerk-offline-fixture://filing-history",
                mode="offline",
            )
        if not self.config.fileclerk_api_url or not self.config.fileclerk_api_key:
            raise IntegrationError(
                "FILECLERK_MODE=live requires FILECLERK_API_URL and FILECLERK_API_KEY"
            )
        url = f"{self.config.fileclerk_api_url.rstrip('/')}/companies/{company_number}/filing-history"
        try:
            response = httpx.get(
                url,
                headers={"Authorization": f"Bearer {self.config.fileclerk_api_key}"},
                timeout=8,
            )
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise IntegrationError(f"FileClerk verification failed: {exc}") from exc
        return VerificationRecord(
            company_number=company_number,
            company_name=str(payload["company_name"]),
            deadline=str(payload["deadline"]),
            company_status=str(payload["company_status"]),
            filing_history=tuple(payload["filing_history"]),
            source=url,
            mode="live",
        )


PINNED_GUIDANCE: dict[str, Any] = {
    "source": "https://www.gov.uk/appeal-company-fine/appeal-late-filing-penalty",
    "retrieved": "2026-11-29",
    "mode": "pinned-offline",
    "eligible_grounds": [
        "Serious illness or death close to the filing deadline",
        "An error by Companies House close to the filing deadline",
    ],
    "non_grounds": [
        "Financial hardship or the amount of the penalty",
        "The company was dormant",
        "Forgetting the deadline",
        "Relying on an accountant",
    ],
    "one_initial_appeal": True,
    "processing_minutes": 30,
    "excerpt": (
        "Companies House may cancel or reduce a late filing penalty if exceptional "
        "circumstances happened close to the filing deadline, such as serious illness "
        "or death, or an error by Companies House. Hardship, dormancy, forgotten "
        "deadlines and relying on an accountant are not grounds by themselves."
    ),
}


class GuidanceAdapter:
    def __init__(self, config: Config) -> None:
        self.config = config

    def get_rules(self) -> dict[str, Any]:
        if self.config.guidance_mode == "offline":
            return dict(PINNED_GUIDANCE)
        if not self.config.keenable_api_url or not self.config.keenable_api_key:
            raise IntegrationError(
                "GUIDANCE_MODE=live requires KEENABLE_API_URL and KEENABLE_API_KEY"
            )
        try:
            response = httpx.get(
                self.config.keenable_api_url,
                params={"q": "Companies House appeal late filing penalty grounds"},
                headers={"Authorization": f"Bearer {self.config.keenable_api_key}"},
                timeout=8,
            )
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise IntegrationError(f"Keenable guidance lookup failed: {exc}") from exc
        merged = dict(PINNED_GUIDANCE)
        merged.update(payload)
        merged["mode"] = "live"
        return merged
