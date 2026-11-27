from __future__ import annotations

from pathlib import Path

import pytest

EVAL_DIR = Path(__file__).resolve().parents[2] / "eval"


@pytest.fixture
def eval_dir() -> Path:
    return EVAL_DIR
