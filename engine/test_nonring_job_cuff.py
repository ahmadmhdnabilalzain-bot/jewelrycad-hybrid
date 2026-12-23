"""Run: uv run python engine/test_nonring_job_cuff.py (offline: a cuff, the customer job end to end)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from nonring_jobs import run  # noqa: E402
from nonring_scenes import cuff_scene  # noqa: E402

run('B1', cuff_scene(), {'wrist_mm': 165.0})
print('test_nonring_job_cuff: all checks passed')
