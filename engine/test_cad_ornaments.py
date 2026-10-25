"""Run: uv run python engine/test_cad_ornaments.py  — CI's `engine/test_*.py` glob does not reach engine/cad/, so this
runs engine/cad/test_ornaments.py (FULL-CAD track E, #292)."""
import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parent / "cad" / "test_ornaments.py"), run_name="__main__")
