"""Run: uv run python tools/test_phase1_exit.py (offline; synthetic ring STL through the exit runner)"""
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
from phase1_exit import check_file, known_non_rings, table, verdict

ok = {'file': 'a.stl', 'watertight': True, 'castability': 'PASS', 'cast_reason': '', 'ring': True, 'id_mm': 17.3,
      'resize': {us: {'id_error_mm': 0.01, 'head_max_dev_mm': 1e-12} for us in (5, 7, 9, 12)}}
assert verdict(ok)
assert not verdict(ok | {'watertight': False})
assert not verdict(ok | {'castability': 'FAIL'})
assert not verdict(ok | {'castability': 'WARN'}) and verdict(ok | {'castability': 'WARN', 'cast_reason': 'thick mass'})
assert not verdict(ok | {'castability': 'skipped'})  # a missing module never counts as a pass
assert not verdict(ok | {'resize': {5: {'id_error_mm': 0.06, 'head_max_dev_mm': 0}}})
assert not verdict(ok | {'resize': {5: {'id_error_mm': 0.0, 'head_max_dev_mm': 0.02}}})
assert not verdict(ok | {'resize': {5: {'status': 'skipped'}}})
assert not verdict(ok | {'error': 'boom'})

# decoded non-ring pairs are never resized: 122 is a drop earring whose hoop is finger-sized (14.1 mm)
nr = known_non_rings()
assert 'earring' in nr['122.stl'] and 'GPD-0006.stl' in nr, nr
assert not {'1 (158).stl', 'a1.stl', 'Ring021.stl'} & set(nr), nr

r_in = 17.32 / 2
band = trimesh.creation.annulus(r_min=r_in, r_max=r_in + 1.7, height=2.8, sections=128)
band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
with tempfile.TemporaryDirectory() as d:
    p = Path(d, 'band.stl')
    band.export(p)
    row = check_file(p, Path(d, 'jobs'), cast_points=300_000)
    assert 'error' not in row, row.get('traceback')
    assert row['watertight'] and abs(row['id_mm'] - 17.32) < 0.05, row
    assert row['ring'] and row['castability'] in ('PASS', 'WARN'), row  # plain 1.7 mm band: castable
    for us in (5, 7, 9, 12):
        assert abs(row['resize'][us]['id_error_mm']) <= 0.05 and row['resize'][us]['head_max_dev_mm'] <= 0.01, row
    assert row['pass'], row
    assert Path(d, 'jobs', 'band', 'as_is', 'job_report.json').exists()
    md = table([row, ok | {'pass': True}])
    assert md.count('\n') == 4 and '| band.stl |' in md and '+0.010 / 1.0e-12' in md, md

# rows come back from the child processes and the shards as JSON (string keys); a killed child is an error row
import json  # noqa: E402
from phase1_exit import run_isolated  # noqa: E402
rt = json.loads(json.dumps(ok | {'pass': True}))
assert verdict(rt) and '+0.010 / 1.0e-12' in table([rt])
with tempfile.TemporaryDirectory() as d:
    bad = Path(d, 'missing.stl')
    row = run_isolated(bad, Path(d, 'row.json'), Path(d, 'jobs'), 120)
    assert not row['pass'] and 'error' in row, row
print('phase1_exit self-check OK')
