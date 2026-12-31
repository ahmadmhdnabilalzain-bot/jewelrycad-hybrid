"""The delivery folder holds no casting file the run did not write.  python -P test_delivery_folder.py"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import manifold3d as m3d

import seats
from bench import checklist


def signed(folder):
    pendant = seats.manifold_to_trimesh(m3d.Manifold.cube([10, 8, 1.2], True))
    return checklist.sign_off(pendant, [], checklist.Order('pendant', length_mm=10, design='plain'), folder, [])


def stale(rep):
    return [f for f in rep['failing'] if f.startswith('delivery:')]


def test_an_old_casting_file_beside_the_new_one_is_refused_by_name_and_left_alone():
    with tempfile.TemporaryDirectory() as out:
        old = Path(out) / 'plain_piece_L99.00.stl'
        old.write_text('solid old\nendsolid old\n', encoding='utf-8')
        rep = signed(out)
        assert len(stale(rep)) == 1 and old.name in stale(rep)[0] and not rep['castable'], rep['failing']
        assert old.read_text(encoding='utf-8').startswith('solid old'), 'a file the run did not write was touched'


def test_a_second_run_over_its_own_files_is_not_refused():
    with tempfile.TemporaryDirectory() as out:
        assert not stale(signed(out))
        (Path(out) / 'notes.txt').write_text('not a casting file', encoding='utf-8')
        assert not stale(signed(out))


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
