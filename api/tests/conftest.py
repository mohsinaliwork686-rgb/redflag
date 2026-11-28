from __future__ import annotations

import os
from pathlib import Path

import pytest

EVAL_DIR = Path(__file__).resolve().parents[2] / "eval"


@pytest.fixture
def eval_dir() -> Path:
    return EVAL_DIR


@pytest.fixture(autouse=True)
def no_real_services(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test reads the developer's keys or settings, and no test can reach the real API.

    With no key, ``auto`` picks the facts-only scorer; and if anything did build a real Anthropic
    client, its requests would go to a closed local port instead.
    """
    for name in list(os.environ):
        if name.startswith(("ANTHROPIC_", "REDFLAG_")):
            monkeypatch.delenv(name)
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:9")
