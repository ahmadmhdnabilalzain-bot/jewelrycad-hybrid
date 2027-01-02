"""Run: uv run python engine/test_escalate_envelope.py (test_escalate's slowest case, alone so CI can shard it)."""
import trimesh
import numpy as np

from test_escalate import NS, E, spec


def test_envelope():
    """#146 (CB11): a flat, tilted openwork plate on a split shank (test_envelope.ai_ring, in the job's frame: finger
    axis Y, head +Z) is rebuilt as the reading's dome and net, in place, in one body, the bore untouched."""
    import test_envelope as TE
    ai = TE.ai_ring()
    ai.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))  # bore z → Y, head y → +Z
    net = NS(pattern='grid', holes_along=9, holes_across=7, profile='brightcut', skew_deg=0.0)
    s = spec(openwork=True, net=net, piece=NS(category='ring', type='ring.cocktail.dome'), symmetry='mirror',
             head=NS(style='head.none_openwork'), shank=NS(style='shank.split'))
    assert E.wants_envelope(s) and not E.wants_envelope(spec(openwork=True))
    assert E.region_targets(s)[:2] == ['envelope', 'lattice'], E.region_targets(s)
    import shank as SH
    fid = SH.measure_id(ai)  # the fixture's shoulder posts stand inside its 8.5 bore: the job's ID is the measured one
    (out, _), r = E.step_regions(ai, s, NS(stones=[]), ['lattice', 'envelope'], 'cz', 18, fid)
    rep = r['rebuilt'][0]
    assert [d['region'] for d in r['rebuilt']] == ['envelope'] and 'lattice' in r['skipped'], r
    R = rep['frame']['bore_radius_mm']
    assert abs(R - fid / 2) < 1e-3, rep['frame']
    # the cap stands on its base plane at the chosen height, above the head (+Z), not tilted (the AI's 10°)
    top = out.vertices[out.vertices[:, 2] > out.vertices[:, 2].max() - 0.3]
    assert abs(out.vertices[:, 2].max() - (E.ENVELOPE_Y0_FRAC * R + rep['height_mm'])) < 0.5, rep
    assert abs(top[:, 1].mean()) < 0.6 and abs(top[:, 0].mean()) < 0.6, top.mean(0)
    import seats
    man = seats.trimesh_to_manifold(out)
    assert len(man.decompose()) == 1 and man.genus() >= 20, man.genus()  # open cells, one body
    # the finger hole is the AI's: no new metal toward the axis (surface samples: the bore wall has vertices only at
    # its edges; the fixture's shoulder posts already reach r 7.65 at their feet)
    def r_min(m):
        v = np.asarray(m.sample(300_000))
        near = np.abs(v[:, 1]) < 1.5
        return np.hypot(v[near, 0], v[near, 2]).min()
    assert r_min(out) > r_min(ai) - 0.05, (r_min(out), r_min(ai))
    # the ordered size holds: the split shank's reading drops the band under the dome, which opens the finger hole on
    # top, so the sized band is kept there instead
    assert rep['id_check'] and abs(SH.measure_id(out) - fid) <= E.ENVELOPE_ID_TOL_MM, (rep['id_check'], fid,
                                                                                         SH.measure_id(out))
    print(f"envelope region: dome {rep['height_mm']} mm on R {R}, genus {man.genus()}, one body, {rep['id_check']}")


if __name__ == '__main__':
    test_envelope()
    print('test_escalate_envelope: OK')
