#!/usr/bin/env python3
"""Thin entrypoint for the field-session dashboard workflow."""

from __future__ import annotations

import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC.parent))

from src.cli import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())
