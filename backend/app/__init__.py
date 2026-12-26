"""Navisense backend.

The `ml` and `simulation` packages live beside `backend` in the repository, so
the repository root is added to the import path once, here.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
