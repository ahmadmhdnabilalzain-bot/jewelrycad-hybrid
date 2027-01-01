"""uv run python engine/bench/test_hanging_pieces.py: bench.hanging on finished pieces of this repository whose build
needs no photo (rehearsal_r3, met446732), each as its worn.py asks it. neck10010 reads its stem off the photo, which is
not in git: agent/pieces/neck10010/worn.py <photo> asks the same of it. About 2.5 minutes and 4.5 GB."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))


def piece_module(piece: str, name: str):
    """agent/pieces/<piece>/<name>.py under a name of its own: every piece calls its builder `build`."""
    spec = importlib.util.spec_from_file_location(f'{piece}_{name}', ROOT / 'agent/pieces' / piece / f'{name}.py')
    module = sys.modules[spec.name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(piece: str):
    sys.modules.pop('build', None)
    worn = piece_module(piece, 'worn')
    builder = sys.modules.pop('build')
    return worn.worn(builder.build(None))


def test_the_earrings_droop_on_their_posts():
    """Posts on the back face with the weight in front of them: both earrings look down past the limit, alike."""
    report = run('rehearsal_r3')
    left, right = report.parts
    assert (left.faces, right.faces) == ('forward', 'forward')
    assert 10 < left.nod_deg < 13 and abs(left.nod_deg - right.nod_deg) < .2, (left.nod_deg, right.nod_deg)
    assert abs(left.roll_deg) < 5, left.roll_deg
    assert [f.split(':')[0] for f in report.failures] == ['hanging.nod', 'hanging.nod'], report.failures
    assert report.crosses == ()


def test_a_wide_back_does_not_lift_the_earrings():
    """In a real lobe they droop as far as on the post alone: they turn on the leaning post itself, and no back holds that."""
    sys.modules.pop('build', None)
    worn = piece_module('rehearsal_r3', 'worn')
    made = sys.modules.pop('build').build(None)
    for nut, disc in zip(worn.in_the_ear(made, worn.NUT), worn.in_the_ear(made, worn.DISC)):
        assert 10 < nut.nod_deg < 13 and abs(nut.nod_deg - disc.nod_deg) < .2, (nut, disc)
        assert nut.about_post_deg > 9, nut


def test_the_heavy_heads_of_the_kada_turn_to_the_bottom():
    """The piece that must fail: its two heads sit on top in the photo and weigh more than the hoop under them."""
    report = run('met446732')
    assert abs(report.parts[0].roll_deg) > 170, report.parts[0].roll_deg
    assert [f.split(':')[0] for f in report.failures] == ['hanging.roll'], report.failures


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
