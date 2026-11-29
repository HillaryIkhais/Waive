from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .protocol import Mode


@dataclass(frozen=True)
class Config:
    root: Path
    db_path: Path
    trace_dir: Path
    evidence_dir: Path
    screenshot_dir: Path
    portal_base_url: str
    fileclerk_mode: Mode
    fileclerk_api_url: str
    fileclerk_api_key: str
    guidance_mode: Mode
    keenable_api_url: str
    keenable_api_key: str
    submit_timeout_ms: int
    browser_step_delay_ms: int
    headless: bool

    @classmethod
    def from_env(cls, root: Path | None = None) -> "Config":
        project_root = root or Path(__file__).resolve().parents[2]
        fileclerk_mode = os.getenv("FILECLERK_MODE", "offline").strip().lower()
        guidance_mode = os.getenv("GUIDANCE_MODE", "offline").strip().lower()
        return cls(
            root=project_root,
            db_path=project_root / "traces" / "waive.sqlite3",
            trace_dir=project_root / "traces",
            evidence_dir=project_root / "evidence",
            screenshot_dir=project_root / "traces" / "screenshots",
            portal_base_url=os.getenv(
                "WAIVE_BASE_URL", "http://127.0.0.1:8765"
            ).rstrip("/"),
            fileclerk_mode="live" if fileclerk_mode == "live" else "offline",
            fileclerk_api_url=os.getenv("FILECLERK_API_URL", ""),
            fileclerk_api_key=os.getenv("FILECLERK_API_KEY", ""),
            guidance_mode="live" if guidance_mode == "live" else "offline",
            keenable_api_url=os.getenv("KEENABLE_API_URL", ""),
            keenable_api_key=os.getenv("KEENABLE_API_KEY", ""),
            submit_timeout_ms=int(os.getenv("WAIVE_SUBMIT_TIMEOUT_MS", "2200")),
            browser_step_delay_ms=int(os.getenv("WAIVE_BROWSER_STEP_MS", "120")),
            headless=os.getenv("WAIVE_HEADLESS", "1") != "0",
        )

    def ensure_dirs(self) -> None:
        for path in (self.trace_dir, self.evidence_dir, self.screenshot_dir):
            path.mkdir(parents=True, exist_ok=True)
