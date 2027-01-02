"""CI entry for engine/cad/test_no_silent.py (ci.yml runs engine/test_*.py): builders that clamped without a word."""
import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parent / 'cad' / 'test_no_silent.py'), run_name='__main__')
