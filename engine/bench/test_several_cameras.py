"""A right and a wrong fit of the same four photos (the sculptor's ram, Met 547771): the median miss did not tell them apart."""
import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from bench import several_cameras

RAM = json.loads(Path(__file__).with_name('test_several_cameras.json').read_text())


class Pinhole:
    """The sculptor's camera: q = R p + t, looking down -z."""

    def __init__(self, turn, shift, focal, size):
        self.rot, self.t, self.f, self.c = Rotation.from_rotvec(turn).as_matrix(), np.array(shift), focal, np.array(size) / 2

    def project(self, p):
        q = np.asarray(p) @ self.rot.T + self.t
        return self.c + self.f * np.stack([q[..., 0], -q[..., 1]], -1) / -q[..., 2:], q[..., 2]


def check(which: str, held=None, marks=None):
    cams = {v: Pinhole(**d) for v, d in RAM[which].items()}
    return several_cameras.check(cams, marks or RAM['marks'], RAM['held'] if held is None else held)


def test_the_wrong_fit_is_refused_and_the_right_one_passes():
    refused, _ = check('wrong')
    assert any("'cobra foot -'" in line for line in refused), refused
    refused, told = check('right')
    assert not refused, refused
    assert any('camera R is held only to' in line for line in told), told     # its turn stays slack: say so
    assert any('mm of depth' in line for line in told), told


def test_a_fit_that_keeps_no_mark_out_is_left_open():
    assert any('no mark was kept out' in line for line in check('right', held=[])[1])


def test_a_camera_that_shares_few_marks_is_said():
    thin = {n: d for n, d in RAM['marks'].items() if 'R' not in d or n in ('disc', 'hole', 'cobra foot -', 'eye -')}
    assert any('camera R shares 4 marks' in line for line in check('right', marks=thin)[1])


def test_a_mark_in_no_known_photo_is_an_error():
    try:
        check('right', marks={'x': {'F': (1, 1), 'Z': (2, 2)}})
    except ValueError as e:
        assert "'Z'" in str(e)
    else:
        raise AssertionError('accepted')


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
