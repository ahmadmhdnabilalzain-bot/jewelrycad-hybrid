"""Run: uv run python engine/test_nonring_job_earring.py (offline: an earring pair, the customer job end to end)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from nonring_jobs import run  # noqa: E402
from nonring_scenes import pair_scene  # noqa: E402

run('E1', pair_scene(), None)
print('test_nonring_job_earring: all checks passed')
