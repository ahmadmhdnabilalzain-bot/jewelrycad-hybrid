"""Run: uv run python engine/test_nonring_job_tennis.py (offline: a tennis bracelet, the customer job end to end)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from nonring_jobs import run  # noqa: E402
from nonring_scenes import loop_scene  # noqa: E402

run('T1', loop_scene(), {'length_mm': 165.0})
print('test_nonring_job_tennis: all checks passed')
