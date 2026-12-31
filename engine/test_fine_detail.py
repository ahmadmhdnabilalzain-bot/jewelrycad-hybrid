"""Self-check for engine/fine_detail.py: the #76 fine-detail rebuild as a guarded job step (#135, CB13).

Offline and synthetic, on test_surface_detail's flat signet and its independently drawn photo (SECRET DOORS on an
arc, dark intaglio). The step must:
1. rebuild the reading's lettering: one closed body that lost metal, the words read back, report applied; raised
   lettering ('mode': 'relief', bright strokes) and small letters the same way, adding metal (SURFACE-13, SURFACE-14);
2. keep the input when a guard fails: a word that does not read back, or a reading with no detail layer;
3. in the job: no reading → nothing done (n/a); a reading → the step's report says applied;
4. verify replays the rebuilt form's judgment ('<key>+fine_detail') only when the step really changed the piece;
5. the launch gate hands the job a recorded reading only when it is marked for the job (CB13 yes, CB08 no).
"""

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import seats

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'tools')]
import fine_detail as FD  # noqa: E402
import surface_detail as SD  # noqa: E402
import test_surface_detail as TS  # noqa: E402

READING = {'polarity': 'dark', 'flatten': True,
           'layers': [{'kind': 'lettering', 'from': 'photo', 'mode': 'intaglio',
                       'segments': [{'text': TS.TEXT, 'layout': 'arc', 'band_mm': [3.3, 5.5]}]}]}


def raised(text):
    """The reading of a photo with raised (bright) letters: the same arc, set as relief."""
    return READING | {'polarity': 'bright', 'layers': [
        {'kind': 'lettering', 'from': 'photo', 'mode': 'relief',
         'segments': [{'text': text, 'layout': 'arc', 'band_mm': [3.3, 5.7]}]}]}


def piece(ink=55, text=TS.TEXT, step_mm=1.12):
    mesh = TS.slab()
    gray, mask = TS.photo(mesh, ink, text, step_mm)
    return mesh, np.dstack([gray] * 3), mask.astype(float)


def test_rebuild(P):
    mesh, rgb, alpha = P
    out, rep = FD.rebuild(mesh, rgb, alpha, READING, kind=None)
    print('rebuild', {k: rep[k] for k in ('read_back', 'volume_change_mm3', 'castability', 'bodies')})
    assert rep['applied'] and out.is_watertight and out.body_count == 1, rep
    assert out.volume < mesh.volume - 0.5, (out.volume, mesh.volume)
    assert [r['read'].replace(' ', '') for r in rep['read_back']] == [TS.TEXT.replace(' ', '')], rep['read_back']
    # mapped back to the input's frame: the lug and the plate are where they were
    assert np.allclose(out.bounds, mesh.bounds, atol=0.05), (out.bounds, mesh.bounds)


def test_rebuild_raised(text, step_mm):
    mesh, rgb, alpha = piece(250, text, step_mm)
    out, rep = FD.rebuild(mesh, rgb, alpha, raised(text), kind=None)
    print('rebuild raised', {k: rep[k] for k in ('read_back', 'volume_change_mm3', 'measured', 'bodies')})
    assert rep['applied'] and out.is_watertight and out.body_count == 1, rep
    assert out.volume > mesh.volume + 0.1 * len(text), (out.volume, mesh.volume)
    assert [r['read'] for r in rep['read_back']] == [text], rep['read_back']
    assert rep['measured'][0]['mode'] == 'relief' and rep['measured'][0]['depth_mm']['p50'] > 0.15, rep['measured']


def test_guards(P):
    mesh, rgb, alpha = P
    read = SD.read_text
    SD.read_text = lambda *a, **k: {**read(*a, **k), 'read': 'SECRFT DOORS'}
    try:
        FD.rebuild(mesh, rgb, alpha, READING, kind=None)
        raise AssertionError('a word that does not read back must not ship')
    except FD.Unchanged as e:
        assert 'read back' in str(e), e
    finally:
        SD.read_text = read
    try:
        FD.rebuild(mesh, rgb, alpha, {'layers': [{'kind': 'milgrain'}]}, kind=None)
        raise AssertionError('no detail layer: nothing to rebuild')
    except FD.Unchanged:
        pass
    print('guards: a wrong reading back or no detail layer keeps the input')


def kept(P, rd, *needles):
    mesh, rgb, alpha = P
    try:
        FD.rebuild(mesh, rgb, alpha, rd, kind=None)
    except FD.Unchanged as e:
        assert all(n in str(e) for n in needles), e
        return
    raise AssertionError(f'the rebuild shipped; wanted it kept for {needles}')


def test_a_word_with_no_strokes_keeps_the_input(P):
    lettering = READING['layers'][0]
    lost = {'text': 'FOREVER', 'layout': 'arc', 'band_mm': [6.5, 7.0]}      # nothing is drawn out there
    kept(P, READING | {'layers': [lettering | {'segments': [*lettering['segments'], lost]}]}, 'FOREVER', 'no strokes')
    print('guards: a word with no strokes keeps the input')


def test_a_refused_layer_keeps_the_input(P):
    build = SD.build_detail

    def refused(*a, **k):
        setting, rep = build(*a, **k)
        return setting, rep | {'verdict': 'fail', 'notes': ['motif: too thin to cut']}
    SD.build_detail = refused
    try:
        kept(P, READING, 'too thin to cut')
    finally:
        SD.build_detail = build
    print('guards: a refused layer keeps the input')


def test_what_the_reading_does_not_list_stays():
    """No 'flatten' in the reading: only a halo round the re-cut letters is rebuilt, not the whole face (SF-09)."""
    boss = m3d.Manifold.cylinder(0.6, 0.9, 0.9, 64).rotate([-90, 0, 0]).translate([-6.0, 1.3, -3.8])     # 0.4 proud
    mesh = seats.manifold_to_trimesh(seats.trimesh_to_manifold(TS.slab()) + boss)
    gray, mask = TS.photo(mesh)                                    # the photo does not draw the boss
    rd = {k: v for k, v in READING.items() if k != 'flatten'}
    out, rep = FD.rebuild(mesh, np.dstack([gray] * 3), mask.astype(float), rd, kind=None)
    top = lambda m: float(m.ray.intersects_location([[-6.0, 9, -3.8]], [[0, -1.0, 0]], multiple_hits=False)[0][0][1])
    assert rep['applied'] and abs(top(out) - top(mesh)) < 0.03, (top(mesh), top(out))
    print(f'unlisted detail stays: boss top {top(mesh):.3f} → {top(out):.3f}')


def test_job_step(P, tmp):
    import job
    from PIL import Image
    mesh, rgb, alpha = P
    out, rep = job.step_fine_detail(mesh, None, None, None, None)
    assert out is None and rep['verdict'] == 'n/a', rep
    pre = tmp / 'pre.png'
    Image.fromarray((np.dstack([rgb, alpha]) * 255).astype(np.uint8), 'RGBA').save(pre)
    orig = FD._castability
    FD._castability = lambda m, kind: 'warn'   # the slab is no ring: the step's ring castability is not the point
    try:
        out, rep = job.step_fine_detail(mesh, pre, alpha > 0.5, READING, None)
    finally:
        FD._castability = orig
    assert out is not None and rep['applied'], rep
    print('job step: n/a without a reading, applied with one')


def test_judgment_key():
    import judge
    import verify as V

    class View:
        def __init__(self, applied):
            self.rep = {'fine_detail': {'applied': applied}, 'regions': None}

        def step_report(self, name):
            return self.rep.get(name)

    vision = judge.RecordedVisionProvider({'judgments': {'K': {}, 'K+fine_detail': {}}})
    assert V.judgment_key(View(True), vision, 'K') == 'K+fine_detail'
    assert V.judgment_key(View(False), vision, 'K') == 'K'
    print('verify: the rebuilt-detail judgment is replayed only when the step applied')


def test_gate_readings():
    import launch_gate as G
    rd = G.detail_reading_for('CB13')
    assert rd and any(L['kind'] == 'lettering' for L in rd['layers']), rd
    assert G.detail_reading_for('CB08') is None and G.detail_reading_for('N4') is None
    j = G.judgments_for('CB13', 'bench')
    assert 'CB13+fine_detail' in j, sorted(j)
    import judge
    assert judge.rubric_verdict(judge.parse_judgment(j['CB13'])) != judge.MATCH
    print('gate: CB13 gets its reading and its rebuilt-form judgment; CB08 and N4 none')


def guards(P):
    """The guard tests, run by test_fine_detail_guards.py: a file of their own for the CI shards."""
    test_guards(P)
    test_a_word_with_no_strokes_keeps_the_input(P)
    test_a_refused_layer_keeps_the_input(P)


if __name__ == '__main__':
    import tempfile
    P = piece()                       # the guard tests: test_fine_detail_guards.py, for the CI shards
    test_rebuild(P)
    test_rebuild_raised('Sara', 1.2)     # raised (SURFACE-13) and with small letters (SURFACE-14)
    test_what_the_reading_does_not_list_stays()
    with tempfile.TemporaryDirectory() as d:
        test_job_step(P, Path(d))
    test_judgment_key()
    test_gate_readings()
    print('test_fine_detail: OK')
