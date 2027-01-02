"""Run: uv run python engine/test_job_gate.py. The job's last reading is of the STL it wrote: a stone the shipped
file does not hold is refused, and a file changed after that reading is not handed over."""
import json
import sys
import tempfile
from pathlib import Path

import manifold3d as m3d

sys.path.insert(0, str(Path(__file__).parent))
import job  # noqa: E402
import seats  # noqa: E402
from test_pave_groups import CS, field, group, plate, sd  # noqa: E402

META = {'design': 'gate', 'metal': 'gold_18k_yellow', 'ring_size_us': 7}


def pave_plate():
    mesh = plate(10, 10)
    out = CS.build(mesh, sd.Detection([field(mesh, 0, 0, 5.0)], [], [group(1, 1.2)]), None, stone_type="cz",
                   karat=18, guard=False)
    return out.metal, out.gems


def shaved(metal):
    """What a finish that eats the beads leaves: everything above the girdles gone (-0.25; bead tops +0.23)."""
    top = metal.bounds[1][2]
    slab = m3d.Manifold.cube([40, 40, 2]).translate([-20, -20, top - 0.5])
    return seats.manifold_to_trimesh(seats.trimesh_to_manifold(metal) - slab)


def test_a_shaved_bead_in_the_delivered_file_fails_export(metal, gems):
    with tempfile.TemporaryDirectory() as d:
        _, good = job.step_export(d, metal, gems, META)
        assert good['verdict'] == 'pass', good['gate']['problems'][:3]
    with tempfile.TemporaryDirectory() as d:
        out, bad = job.step_export(d, shaved(metal), gems, META)
        assert bad['verdict'] == 'fail', bad
        assert any('not retained' in p or 'beads hold' in p for p in bad['gate']['problems']), bad['gate']['problems']
        assert json.loads(Path(out['manifest']).read_text())['gate'] == bad['gate']  # the file says what was judged


def test_a_file_changed_after_the_gate_is_not_handed_over(metal, gems):
    with tempfile.TemporaryDirectory() as d:
        out, rep = job.step_export(d, metal, gems, META)
        job.same_file(out['stl'], rep['gate'])  # untouched: passes
        shaved(metal).export(out['stl'])
        try:
            job.same_file(out['stl'], rep['gate'])
        except RuntimeError as e:
            assert 'changed after the gate' in str(e)
        else:
            raise AssertionError('a changed file was handed over')


if __name__ == '__main__':
    built = pave_plate()
    test_a_shaved_bead_in_the_delivered_file_fails_export(*built)
    test_a_file_changed_after_the_gate_is_not_handed_over(*built)
    print('test_job_gate: OK')
