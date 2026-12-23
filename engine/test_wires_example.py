"""agent/examples/wires_ring.py, the example agent/skills/wires.md points a builder to: it builds, both weights sign
as castable, and the second one is the lighter.

    uv run python engine/test_wires_example.py
"""
from __future__ import annotations

import importlib.util
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

spec = importlib.util.spec_from_file_location('wires_ring', ROOT / 'agent/examples/wires_ring.py')
W = importlib.util.module_from_spec(spec)
spec.loader.exec_module(W)

page = (ROOT / 'agent/skills/wires.md').read_text(encoding='utf-8')
assert 'agent/examples/wires_ring.py' in page, 'the skill page does not name the example'

with tempfile.TemporaryDirectory() as out:
    assert W.main([out]) == 0
    stls = {p.parent.name: p for p in Path(out).glob('*/*.stl')}
    assert sorted(stls) == ['lightweight', 'standard'], stls
    standard, light = (W.seats.trimesh.load(stls[k]) for k in ('standard', 'lightweight'))
    for mesh in (standard, light):
        assert mesh.is_watertight and mesh.body_count == 1
    assert light.volume < 0.9 * standard.volume

print('wires example ok')
