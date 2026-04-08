"""Experiment utilities shared across all experiment scripts."""

from __future__ import annotations

import os
from pathlib import Path

RESULTS_DIR = Path(__file__).resolve().parents[3] / "results"


def ensure_results_dir() -> Path:
    """Create the results/ directory if it doesn't exist and return its path."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    return RESULTS_DIR
