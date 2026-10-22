"""CI entry for engine/cad/test_shanks.py (ci.yml runs engine/test_*.py): the FULL-CAD shank library (#290)."""
import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parent / 'cad' / 'test_shanks.py'), run_name='__main__')
