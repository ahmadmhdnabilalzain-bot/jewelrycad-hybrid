"""Run: uv run python engine/test_nonring_job_pendant.py (offline: a pendant on its chain, the customer job end to end)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from nonring_jobs import run  # noqa: E402
from nonring_scenes import chain_scene  # noqa: E402

run('P1', chain_scene(), {'us': 7})
print('test_nonring_job_pendant: all checks passed')
