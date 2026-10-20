"""CI hook: runs the schema and citation check of knowledge/expert/gold_production/."""
import runpy
import sys
from pathlib import Path

script = Path(__file__).resolve().parent.parent / "knowledge/expert/gold_production/validate.py"
sys.argv = [str(script)]
try:
    runpy.run_path(str(script), run_name="__main__")
except SystemExit as e:
    assert not e.code, "knowledge/expert/gold_production/validate.py failed"
print("ok")
