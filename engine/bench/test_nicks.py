"""A nick in a plain face is narrow and deep, and a jeweller sees it: depth counts, not only area."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import trimesh

from bench import checklist, nicks, signet


def _plate(deep: float = 0.0, across: float = 0.3, bend: float = 0.0) -> trimesh.Trimesh:
    """A 4 x 4 x 1 mm plate of 0.04 mm facets with a pit `deep` and `across` in its top; bend: the top's dome, mm."""
    m = trimesh.creation.box((4, 4, 1))
    v, f = trimesh.remesh.subdivide_to_size(m.vertices, m.faces, 0.05, max_iter=20)
    m = trimesh.Trimesh(v, f)
    v = m.vertices.copy()
    top = v[:, 2] > .49
    r = np.hypot(v[:, 0], v[:, 1])
    v[top, 2] += bend * np.cos(v[top, 0] * np.pi / 4) * np.cos(v[top, 1] * np.pi / 4)
    v[top, 2] -= deep * np.clip(1 - (2 * r[top] / across) ** 2, 0, None)
    return trimesh.Trimesh(v, m.faces)


def test_planted_nicks_are_found_with_their_depth():
    for deep in (0.03, 0.055, 0.1):
        found = nicks.find(_plate(deep))
        assert len(found) == 1, (deep, found)
        assert abs(found[0]['depth_mm'] - deep) < 0.35 * deep, (deep, found)
        assert np.linalg.norm(found[0]['at'][:2]) < 0.1, found


def test_plain_and_gently_waved_faces_have_none():
    assert nicks.find(_plate()) == []
    assert nicks.find(_plate(bend=0.15)) == []
    assert nicks.find(_plate(deep=0.05, across=2.0)) == []          # wide and shallow is a wave, bench.ripple's to judge
    assert nicks.find(trimesh.creation.icosphere(5, 2.0)) == []


def test_the_sign_off_refuses_a_nick_and_says_where_it_cannot_judge():
    ring, _ = signet.ring(17.3, (12, 10))
    v = ring.vertices.copy()
    at = v[v[:, 2].argmin()]                                        # the bottom of the hoop, outside: plain
    r = np.linalg.norm(v - at, axis=1)
    v -= ring.vertex_normals * (.06 * np.clip(1 - (r / .15) ** 2, 0, None))[:, None]
    order = checklist.Order('ring', inner_diameter_mm=17.3, design='nicked')
    with tempfile.TemporaryDirectory() as out:
        rep = checklist.sign_off(trimesh.Trimesh(v, ring.faces), [], order, out, photo_stones=[])
    assert any(n.startswith('nick: ') for n in rep['failing']) and not rep['castable'], rep['failing']
    assert any(r.startswith('nicks not judged by measuring on: ') for r in rep['remarks']), rep['remarks']


def test_where_no_face_is_plain_nothing_is_called_judged():
    assert 'top (100%)' not in nicks.unjudged(_plate())                        # only along its rim
    grooved = _plate()
    v = grooved.vertices.copy()
    v[v[:, 2] > .49, 2] -= .1 * np.abs(np.sin(v[v[:, 2] > .49, 0] * 8))          # hatched all over
    assert 'top (100%)' in nicks.unjudged(trimesh.Trimesh(v, grooved.faces))


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
