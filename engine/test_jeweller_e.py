"""Some of test_jeweller.py's slow tests, by name in its PARTS["e"]: see there.

    PYTHONPATH=engine python engine/test_jeweller_e.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import test_jeweller  # noqa: E402

test_jeweller.run('e')
