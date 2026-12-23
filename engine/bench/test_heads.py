"""Animal heads: the panther's head from the tool is the panther piece's head; clicks move what they name.

    uv run --no-sync python bench/test_heads.py        # from engine/, no pytest
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np

from bench import figure, fit_photo, forms, heads
from bench.camera import Camera

PANTHER = Path(__file__).resolve().parents[2] / 'agent/pieces/panther/build.py'
PLAIN = figure.Pose(np.zeros(3), np.eye(3), 1.0, {})
CAM = Camera(np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float), 200.0, 4000.0, 400, 400, 800, 800)   # from ahead


def _piece_head():
    spec = importlib.util.spec_from_file_location('panther_piece', PANTHER)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_the_panther_is_the_panther_pieces_head():
    piece = _piece_head()
    traced = {id(piece.EYE): 'SLIT', id(piece.LID): 'LID', id(piece.BAG): 'BAG', id(piece.CREST): 'CREST'}
    from bench.heads import panther

    class Traced:                               # the piece traces on its photo; the tool stores what that gave
        @staticmethod
        def on_surface(cam, work, px, **_):
            return np.array(getattr(panther, traced[id(px)]), float)
    keep = piece.head_pose, piece.figure
    piece.head_pose, piece.figure = (lambda cam: PLAIN), Traced
    try:
        old = piece.head(None)
    finally:
        piece.head_pose, piece.figure = keep
    new = heads.head(heads.Rig(heads.species('panther'), PLAIN))
    at = np.random.default_rng(0).uniform((-4, -3, -3.2), (1.5, 3, 3), (60000, 3))
    a, b = forms.distance(old, at), forms.distance(new, at)
    near = np.abs(a) < 0.4
    assert near.sum() > 3000 and np.abs(a - b)[near].max() < 0.005, np.abs(a - b)[near].max()


def _seen(rig):
    """The head's outline as the camera sees it: what `fit` holds the fitted head against."""
    return fit_photo.shadow(CAM, forms.mesh(heads.head(rig), .09))


def _lifted(mask, at, up: int, reach: int = 60):
    """`mask` with what lies within `reach` px of `at` drawn `up` px higher too: the photo of a head with that ear up."""
    x, y = (int(round(float(v))) for v in at)
    out = mask.copy()
    out[y - reach - up:y + reach - up, x - reach:x + reach] |= mask[y - reach:y + reach, x - reach:x + reach]
    return out


def _clicks(rig, move=None):
    names = ['brow', 'browL', 'browR', 'nose', 'earL', 'earR', 'jawL', 'cheekL']
    pixels = {n: tuple(CAM.project(rig.at(rig.species.landmarks[n]))[0]) for n in names}
    for name, by in (move or {}).items():
        pixels[name] = (pixels[name][0] + by[0], pixels[name][1] + by[1])
    return pixels


def test_fit_finds_the_head_and_bends_to_a_moved_click():
    panther = heads.species('panther')
    truth = heads.stand(panther, (1, 0, 0), (1, 0, 0), (0, 0, 1), 3 * panther.length)
    rig = heads.fit(panther, CAM, _clicks(truth), near=(1.0, 0, 0), outline=_seen(truth))
    ear = panther.landmarks['earL']
    assert np.linalg.norm(rig.at(ear) - truth.at(ear)) < 0.6
    pixels = _clicks(truth, {'earL': (0, -30)})                                  # the left ear stands higher
    seen = _lifted(_seen(truth), CAM.project(truth.at(ear))[0], 30)
    bent = heads.fit(panther, CAM, pixels, near=(1.0, 0, 0), outline=seen)
    assert np.linalg.norm(CAM.project(bent.at(ear))[0] - pixels['earL']) < 1.5
    assert bent.at(ear)[2] > rig.at(ear)[2] + 1.0


def test_a_bent_head_still_builds():
    panther = heads.species('panther')
    truth = heads.stand(panther, (1, 0, 0), (1, 0, 0), (0, 0, 1), 3 * panther.length)
    pixels = _clicks(truth, {'earL': (6, -14), 'nose': (0, 9), 'jawL': (-5, 7), 'browR': (4, 3), 'cheekL': (8, 0)})
    bent = heads.fit(panther, CAM, pixels, near=(1.0, 0, 0), outline=_seen(truth))
    assert forms.solid(heads.head(bent), 0.09).is_watertight


def test_a_hidden_twin_takes_the_mirrored_move():
    panther = heads.species('panther')
    truth = heads.stand(panther, (1, 0, 0), (1, 0, 0), (0, 0, 1), 3 * panther.length)
    pixels = _clicks(truth, {'earL': (0, -30)})
    del pixels['earR']
    seen = _seen(truth)
    between = np.mean([CAM.project(truth.at(panther.landmarks[e]))[0] for e in ('earL', 'earR')], axis=0)
    seen = _lifted(seen, between, 30, reach=150)                               # the whole top, ear to ear
    rig = heads.fit(panther, CAM, pixels, near=(1.0, 0, 0), outline=seen)
    assert np.allclose(np.array(rig.moved['earR']), np.array(rig.moved['earL']) * [1, -1, 1])


def test_wrong_input_names_what_is_wrong():
    panther = heads.species('panther')
    truth = heads.stand(panther, (1, 0, 0), (1, 0, 0), (0, 0, 1), 3 * panther.length)
    for call, word in ((lambda: heads.species('horse'), 'horse'),
                       (lambda: heads.fit(panther, CAM, {'horn': (1, 1)}, (0, 0, 0), outline=_seen(truth)), 'horn'),
                       (lambda: heads.fit(panther, CAM, _clicks(truth, {'jawL': (300, -300)}), (1, 0, 0), outline=_seen(truth)), 'landmark'),
                       (lambda: heads.stand(panther, (0, 0, 0), (1, 0, 0), (2, 0, 0), 5), 'up')):
        try:
            call()
        except ValueError as e:
            assert word in str(e), e
        else:
            raise AssertionError(word)


def test_every_head_is_one_closed_body_at_bangle_size():
    for name in heads.NAMES:
        kind = heads.species(name)
        rig = heads.stand(kind, (0, 0, 0), (1, 0, 0), (0, 0, 1), 14.0)
        metal = forms.solid(heads.head(rig), 0.09)
        assert metal.is_watertight and len(metal.split(only_watertight=False)) == 1, name
        assert 0.75 * 14 < np.ptp(metal.vertices[:, 0]) < 1.15 * 14, (name, np.ptp(metal.vertices[:, 0]))
        missing = [n for n, p in kind.landmarks.items() if abs(forms.distance(heads.head(rig), rig.at([p]))[0]) > 1.2]
        assert not missing, f'{name}: landmarks off its surface: {missing}'


def test_a_traced_line_that_no_species_reads_is_refused():
    for name in heads.NAMES:
        sp = heads.species(name)
        truth = heads.stand(sp, (0, 0, 0), (1, 0, 0), (0, 0, 1), 3 * sp.length)
        try:
            pixels = {n: tuple(CAM.project(truth.place(np.asarray(v, float)))[0]) for n, v in sp.landmarks.items()}
            heads.fit(sp, CAM, pixels, (0, 0, 0), lines={'no_such_line': [(1, 1), (2, 2)]}, outline=np.ones((800, 800), bool))
        except ValueError as e:
            assert 'no_such_line' in str(e), e
        else:
            raise AssertionError(f'{name} took a line it does not read')
    assert set(heads.species('panther').line_names) == {'slit', 'lid', 'bag', 'crest'}


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_') and (len(sys.argv) < 2 or name in sys.argv[1:]):
            test()
            print('ok', name)
