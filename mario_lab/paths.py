"""Locations shared by CLI commands and the dashboard."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
STAGE_CAPTURES = PROJECT_ROOT / "captures/all-stages"
