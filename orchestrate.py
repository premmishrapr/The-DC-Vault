#!/usr/bin/env python3
# Path: orchestrate.py
"""
Thin wrapper for The Redacted Files pipeline.

Delegates to pipeline.orchestrator for modular execution.
Kept for backward compatibility with GitHub Actions workflow.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Add pipeline to path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pipeline.orchestrator import main as pipeline_main


if __name__ == "__main__":
    raise SystemExit(pipeline_main())