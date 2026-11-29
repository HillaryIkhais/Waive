from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from waive.agent import WAIVEAgent
from waive.config import Config
from waive.store import Store


@pytest.fixture
def harness(tmp_path: Path):
    base = Config.from_env()
    config = dataclasses.replace(
        base,
        db_path=tmp_path / "waive.sqlite3",
        trace_dir=tmp_path / "traces",
        evidence_dir=tmp_path / "evidence",
        screenshot_dir=tmp_path / "screenshots",
    )
    config.ensure_dirs()
    store = Store(config.db_path)
    return config, store, WAIVEAgent(config, store)
