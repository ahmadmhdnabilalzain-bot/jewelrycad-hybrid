"""Run: uv run python engine/test_escalate.py (the escalation's region rebuilds on a real mesh: a plain band in the
canonical frame, finger axis Y, top +Z; the merged surface_pave and lattice modules do the geometry)."""
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
import escalate as E  # noqa: E402


def band():
    m = trimesh.creation.annulus(8.5, 10.5, 6.0, sections=128)
    m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    return m


def spec(**kw):
    base = dict(stones=[], piece=NS(category='ring', type='ring.band'), motifs=[], techniques=[], styles=[],
                openwork=False, findings=[], notes='')
    return NS(**{**base, **kw})


def test_pave():
    s = spec(stones=[NS(role='melee', setting='pave', count=20, arrangement='pave_field', field_rel=None)])
    rec = NS(stones=[{'size': {'width': 1.2, 'length': 1.2}}])
    out, settings, rep = E.rebuild_pave(band(), s, rec, 'cz', 17.0)
    n = sum(len(st.stones) for st in settings)
    assert n >= 8 and out.is_watertight, rep
    (mesh, st), r = E.step_regions(band(), s, rec, ['surface_pave', 'shank', 'findings'], 'cz', 18, 17.0)
    assert r['rebuilt'] and 'findings' in r['skipped'] and 'shank' not in r['skipped'], r
    print(f'pavé region: {n} stones on the band top, watertight')


def test_pave_skipped_region():
    """#135: a seed whose region is too small is skipped and the others still pave; the skipped row has no 'cover'
    key, which crashed the mermaid's surface_pave region with KeyError: 'cover' on every gate run."""
    import surface_pave as SP
    s = spec(stones=[NS(role='melee', setting='pave', count=20, arrangement='pave_field', field_rel=None)])
    rec = NS(stones=[{'size': {'width': 1.2, 'length': 1.2}}])
    grow, calls = SP.grow_region, []

    def first_tiny(mesh, seed, radius):
        calls.append(seed)
        m = grow(mesh, seed, radius)
        return np.zeros_like(m) if len(calls) == 1 else m
    seeds = E.pave_seeds
    SP.grow_region, E.pave_seeds = first_tiny, lambda mesh, g, sp: [*seeds(mesh, g, sp)] * 2
    try:
        out, settings, rep = E.rebuild_pave(band(), s, rec, 'cz', 17.0)
    finally:
        SP.grow_region, E.pave_seeds = grow, seeds
    assert any(r.get('skipped') for r in rep['groups']) and sum(len(st.stones) for st in settings) >= 8, rep
    print('pavé region: a too-small seed region is skipped, the rest paved')


def test_pave_cover():
    """A pavé field over the whole figure (many stones, no field size: a Serpenti) is paved tile by tile on every
    outward face; the finger side and the band's edges stay plain."""
    m = trimesh.creation.annulus(8.5, 10.5, 6.0, sections=8)  # 8 facets; the bottom 2 are the sizing arc
    for _ in range(4):
        m = m.subdivide()
    m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    whole = NS(role='melee', setting='pave', count=400, arrangement='pave_field', field_rel=None)  # more than fit
    assert E.covers_piece(whole)
    assert not E.covers_piece(NS(role='melee', setting='pave', count=20, arrangement='pave_field', field_rel=None))
    assert not E.covers_piece(NS(role='melee', setting='pave', count=160, arrangement='pave_field',
                                 field_rel=[0.3, 0.2]))
    tiles = E.cover_regions(m, 17.0)
    assert len(tiles) == 6, len(tiles)
    c, n = m.triangles_center, m.face_normals
    for t in tiles:
        r = np.hypot(c[t, 0], c[t, 2])
        assert (r > 9.0).all() and (np.abs(n[t, 1]) < 0.5).all(), 'a tile on the finger side or a band edge'
    rec = NS(stones=[{'size': {'width': 1.2, 'length': 1.2}}])
    out, settings, rep = E.rebuild_pave(m, spec(stones=[whole]), rec, 'cz', 17.0)
    paved = [r for r in rep['groups'] if r.get('stones')]
    n_st = sum(len(st.stones) for st in settings)
    assert len(paved) == 6 and all(r['cover'] for r in paved), rep['groups']
    _, seed_settings, _ = E.rebuild_pave(band(), spec(stones=[NS(**{**whole.__dict__, 'count': 20})]), rec, 'cz', 17.0)
    assert n_st > 2 * sum(len(st.stones) for st in seed_settings), n_st
    assert out.is_watertight, 'the paved figure must stay one closed solid'
    pos = np.array([f[:3, 3] for st in settings for _d, f, _k in st.stones])
    assert (np.degrees(np.arctan2(np.abs(pos[:, 0]), -pos[:, 2])) > E.COVER_SIZING_ARC_DEG / 2).all(), \
        'a stone in the bottom sizing arc'
    r_in = np.hypot(out.vertices[:, 0], out.vertices[:, 2]).min()
    assert r_in >= 8.5 - 0.01 and rep['finger_cut_mm3'] >= 0, (r_in, rep)   # nothing in the finger hole
    bump = trimesh.boolean.union([trimesh.creation.annulus(8.5, 10.5, 6.0, sections=64).apply_transform(
        trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0])),
        trimesh.creation.icosphere(2, 0.8).apply_translation([0, 0, -8.5])], engine='manifold')
    cut, removed = E.cut_finger(bump, 17.0)   # a bead that reached into the bore (CB02: ID 17.32 → 15.79)
    assert removed > 0.3 and np.hypot(cut.vertices[:, 0], cut.vertices[:, 2]).min() >= 8.5 - 0.01, removed
    import job as J
    rep, _ = J.step_castability(out)   # the job's valid solid is read, never a false 'no closed solid' (#185)
    assert 'flow' in rep['checks'] and rep.get('reason') is None, rep.get('reason')
    print(f'pavé cover: {n_st} stones on {len(paved)} tiles, finger side plain, watertight')


def test_cover_figure():
    """A figure standing proud of the band (a panther head) is paved on every side not turned to the finger: its
    front faces along the band, not away from the finger (CB01's muzzle got no stone)."""
    ring = trimesh.creation.annulus(8.5, 10.5, 6.0, sections=64).apply_transform(
        trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    head = trimesh.creation.box([8.0, 10.0, 6.0]).apply_translation([0, 0, 13.0])    # z 10 → 16: 7.5 mm proud
    m = trimesh.boolean.union([ring, head], engine='manifold')
    v, f = trimesh.remesh.subdivide_to_size(m.vertices, m.faces, max_edge=0.5)
    m = trimesh.Trimesh(v, f)
    tiles = np.logical_or.reduce(E.cover_regions(m, 17.0))
    c, n = m.triangles_center, m.face_normals
    front = (np.abs(n[:, 0]) > 0.99) & (c[:, 2] > 12.0)                 # the head's front and back: tangential
    band_side = (np.abs(n[:, 1]) > 0.99) & (c[:, 2] < 9.0)               # the band's flat sides stay plain
    assert tiles[front].mean() > 0.95 and not tiles[band_side].any(), (tiles[front].mean(), tiles[band_side].sum())
    # the head's cheeks, wider than the band (|y| 5 on a band of half-width 3) and lower than 3 mm above the bore
    # near its base (z 10 → 11.4), are the figure too (CB01's cheeks stayed Tripo texture)
    cheek = (np.abs(n[:, 1]) > 0.99) & (c[:, 2] > 10.2) & (c[:, 2] < 11.4) & (np.abs(c[:, 0]) < 3.5)
    assert cheek.any() and tiles[cheek].mean() > 0.95, tiles[cheek].mean()
    # the covering field starts from the figure, not the head top (CB01: the neck came before the chin)
    o = E.cover_origin(m, 17.0)
    assert abs(o[0]) < 1.0 and abs(o[1]) < 1.0 and 10.0 < o[2] < 16.0 and o[2] < E._apex(m)[2] - 1.0, o
    assert np.allclose(E.cover_origin(ring, 17.0), E._apex(ring))   # no figure: the head top
    print(f'cover figure: {tiles[front].mean():.0%} of the proud head front and {tiles[cheek].mean():.0%} of its '
          f'low cheeks paved, band sides plain')


def test_pave_cover_budget():
    """A covering field is paved from the head outward until its stone count is placed: the tiles past the figure
    stay plain (CB01: a pavé panther head on a polished bypass shank). A keep-out ball (an inlay eye) gets no stone."""
    m = trimesh.creation.annulus(8.5, 10.5, 6.0, sections=8)
    for _ in range(4):
        m = m.subdivide()
    m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    rec = NS(stones=[{'size': {'width': 1.2, 'length': 1.2}}])
    head = NS(role='melee', setting='pave', count=50, arrangement='pave_field', field_rel=None)
    apex = E._apex(m)
    eye = m.triangles_center[np.argmin(np.linalg.norm(m.triangles_center - apex, axis=1))]
    out, settings, rep = E.rebuild_pave(m, spec(stones=[head]), rec, 'cz', 17.0, keep_out=[(eye, 1.5)])
    paved = [r for r in rep['groups'] if r.get('stones')]
    rest = [r for r in rep['groups'] if r.get('skipped') == 'stone count placed']
    n_st = sum(len(st.stones) for st in settings)
    assert n_st == 50 and 0 < len(paved) < 8 and rest, (n_st, rep['groups'])   # gap fill counts: no overshoot
    d = [np.linalg.norm(np.array(r['seed']) - apex) for r in paved + rest]
    assert d[:len(paved)] == sorted(d[:len(paved)]) and max(d[:len(paved)]) <= min(d[len(paved):]) + 1e-6, d
    pos = np.array([f[:3, 3] for st in settings for _, f, _ in st.stones])
    near = np.linalg.norm(pos - eye, axis=1).min() - 0.6   # the nearest girdle edge (stone Ø 1.2)
    assert 1.5 - 0.05 <= near < 1.5 + 0.9, (near, 'a girdle inside the keep-out, or the pavé held off past it')
    ball = next(r['cover_ball_mm'] for r in rep['groups'] if 'cover_ball_mm' in r)
    assert ball and np.linalg.norm(pos - apex, axis=1).max() <= ball + 1.0, (ball, 'a stone past the head ball')
    assert E.cover_ball(m, E.cover_regions(m, 17.0), apex, 1e6) == float('inf')   # more than fits: every tile
    assert out.is_watertight
    print(f'pavé cover budget: {n_st} stones on {len(paved)} of 8 tiles, head first, eye kept clear')


def test_lattice():
    s = spec(openwork=True, motifs=['motif.lattice'])
    assert E.wants_lattice(s) == 'hex' and E.wants_lattice(spec()) is None
    # ORCH-29: a motif names a net's pattern, never the net: a flower cluster and a scaled tail are solid metal
    assert E.wants_lattice(spec(motifs=['custom:flower_cluster'])) is None
    assert E.wants_lattice(spec(motifs=['custom:fish_scale'])) is None
    assert E.wants_lattice(spec(openwork=True, motifs=['custom:flower'])) == 'hex'
    assert E.wants_lattice(spec(openwork=True, motifs=['motif.flower_of_life'])) == 'flower_of_life'
    out, settings, rep = E.rebuild_lattice(band(), s)
    assert len(out.faces) > len(band().faces) and rep['pattern'] == 'hex', rep
    print('lattice region: hex relief rebuilt')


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


def test_no_region():
    try:
        E.step_regions(band(), spec(), NS(stones=[]), ['surface_pave', 'lattice'], 'cz', 18, 17.0)
    except E.NoRegion as e:
        assert 'surface_pave' in str(e) and 'lattice' in str(e)
    else:
        raise AssertionError('a design without pavé or lattice must not report a rebuild')
    print('no region: the step fails honestly')


def test_pave_dome():
    """A pavé dome reading (pavedome, #231): the whole ring is rebuilt as the designer's tile dome, at the exact
    finger size, with its own pavé; surface_pave and lattice are not run on top; the old seats are dropped."""
    s = spec(stones=[NS(role='melee', setting='pave', count=200, arrangement='pave_field', field_rel=None)],
             piece=NS(category='ring', type='ring.cocktail.dome'), head=NS(style='head.dome_pave'), openwork=True,
             motifs=['custom:ribs'])
    assert E.wants_pave_dome(s) and not E.wants_pave_dome(spec())
    assert E.main_path_regions(s) == ['pave_dome']  # NOTESA-02: from the first attempt, never the Tripo dome first
    assert E.region_targets(s)[0] == 'pave_dome' and 'pave_dome' not in E.region_targets(spec())
    rec = NS(stones=[{'size': {'width': 1.0, 'length': 1.0}}])  # the gate's recommendation: 1.0 melee (#247)
    (mesh, st), r = E.step_regions(band(), s, rec, ['pave_dome', 'surface_pave', 'lattice'], 'cz', 18, 17.32)
    assert r['replaces_ring'] and [d['region'] for d in r['rebuilt']] == ['pave_dome'], r
    assert set(r['skipped']) == {'surface_pave', 'lattice'}, r['skipped']
    assert mesh.is_watertight and mesh.body_count == 1
    bore = np.hypot(mesh.vertices[:, 0], mesh.vertices[:, 2]).min()
    assert abs(bore - 17.32 / 2) < 0.02, bore
    n = sum(len(x.stones) for x in st)
    assert n >= 50 and r['rebuilt'][0]['pave']['sealed_voids'] == 0, r['rebuilt'][0]['pave']
    # 200 stones read: the melee is sized to the count (0.8, a1's own), not the recommended 1.0 (124 on the gate dome)
    assert r['rebuilt'][0]['pave']['stone_d'] == 0.8 and n >= 100, r['rebuilt'][0]['pave']
    print(f'pave_dome region: {n} stones, {mesh.volume:.0f} mm³, bore {2 * bore:.2f}')


if __name__ == '__main__':
    test_pave()
    test_pave_skipped_region()
    test_pave_cover()
    test_cover_figure()
    test_pave_cover_budget()
    test_lattice()
    test_envelope()
    test_no_region()
    test_pave_dome()
    print('test_escalate: OK')
