"""Self-check for engine/bar_ring.py (launch gate #241, block head.bar): fivestone, the gate's five-stone bar ring,
from its recorded reading, against its designer file (analysis/pairs/fivestone.md). Checks the plan, one closed
solid at the exact ID, the bar's measures against the designer's, blind seats with metal under every culet, the
beads, the band's karat floor, other counts and sizes, and the escalate region on a stand-in Tripo mesh."""

import copy
import json
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bar_ring as B
import design_spec as D
import escalate as E
import job as J

ROOT = Path(__file__).resolve().parents[1]
ID = 17.32  # US 7, the gate's order
D_STONE = 1.5


def reading(key):
    d = json.loads((ROOT / 'analysis' / 'understanding' / 'readings.json').read_text())
    d = d.get('readings', d)[key]
    return D.from_dict(d.get('design_spec', d.get('spec', d)))


class Rec:
    def __init__(self, w):
        self.stones = [{'size': {'width': w, 'length': w}}]


def close(a, b, what, tol=0.05):
    assert abs(a - b) <= tol, f'{what}: {a:.3f} vs {b:.3f} (±{tol})'


def metal_at(man, p, s=0.04):
    c = m3d.Manifold.cube([s, s, s]).translate([float(p[0]) - s / 2, float(p[1]) - s / 2, float(p[2]) - s / 2])
    return (man ^ c).volume() > 0.5 * s ** 3


def to_trimesh(man):
    m = man.to_mesh()
    return trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts), process=False)


def test_plan():
    assert B.plan(reading('fivestone')) == {'group': 0, 'count': 5}
    s = reading('fivestone')
    s.stones[0].count = 1
    assert B.plan(s) is None                                   # a solitaire is not a bar row
    s = reading('fivestone')
    s.shank.style = 'shank.split'
    assert B.plan(s) is None                                   # the band must be plain construction
    s = reading('fivestone')
    s.stones[0].shape = 'oval'
    assert B.plan(s) is None
    s = reading('fivestone')
    s.stones.append(copy.deepcopy(s.stones[0]))
    assert B.plan(s) is None                                   # a second stone group
    print('plan: fivestone = a 5-round bar on a plain band; a solitaire, a split shank, ovals, 2 groups are not')


def test_fivestone():
    man, gems, rep = B.build(ID, D_STONE, 5, karat=18, material='cz')
    tm = to_trimesh(man)
    assert rep['solid'] and rep['bodies'] == 1 and tm.is_watertight, rep
    assert J.solid_ok(tm)
    # the exact bore: nothing inside r_in, metal right outside it under the finger
    r = np.hypot(tm.vertices[:, 0], tm.vertices[:, 2])
    assert r.min() >= ID / 2 - 2e-3, r.min()
    assert metal_at(man, [0, 0, -(ID / 2 + 0.2)])
    # the designer's bar (fivestone.md §3): 10.7 long, 2.8 wide incl. the D band (here 2.7), rail top 1.83, pitch 1.9
    L, W = rep['bar_mm']
    close(L, 10.7, 'bar length', 0.1)
    close(W, 2.7, 'bar width', 0.11)
    close(rep['rail_top_over_bore_mm'], 1.83, 'rail top over the finger', 0.05)
    close(rep['pitch_mm'], 1.9, 'stone pitch', 0.05)
    assert rep['beads'] == 12, rep['beads']                     # a pair at every gap and both ends
    # the band stays under the rail top over the bar: the highest metal is a bead tip, never the band
    top = ID / 2 + rep['rail_top_over_bore_mm']
    over = tm.vertices[tm.vertices[:, 2] > top + 1e-3]
    assert len(over) and np.all(np.abs(over[:, 0]) <= L / 2), 'metal over the rail top outside the bar'
    # five gems in the pocket, along X, at the seats; each culet over 1.2 of metal, the pocket open above the girdle
    assert len(gems) == 5 and all(g.setting == 'bar' and g.material == 'cz' for g in gems)
    xs = sorted(g.position[0] for g in gems)
    assert np.allclose(np.diff(xs), rep['pitch_mm'], atol=1e-3) and abs(sum(xs)) < 1e-6
    for g in gems:
        x, y, z = g.position
        assert abs(y) < 1e-9 and z > top - 0.1, g.position
        assert not metal_at(man, [x, 0, z + 0.2]), 'the pocket is closed over a stone'
        assert metal_at(man, [x, 0, ID / 2 + 0.6]), 'no metal under a culet (blind seat)'
    print(f'fivestone: one solid, bar {L:.2f} x {W:.2f}, rail top {rep["rail_top_over_bore_mm"]:.2f} over the '
          f'finger (designer 1.83), pitch {rep["pitch_mm"]:.2f}, 12 beads, 5 gems, {rep["volume_mm3"]:.0f} mm3')


def test_karats_and_counts():
    for karat in (14, 18, 21, 22):
        man, _g, rep = B.build(ID, D_STONE, 5, karat=karat)
        assert rep['solid'] and rep['bodies'] == 1
        assert min(rep['band']['thickness_bottom'], rep['band']['thickness_top']) >= rep['band_floor_mm']
    for n, d, idmm in ((3, 2.0, 15.7), (7, 1.3, 19.8), (2, 2.5, 16.5)):
        man, gems, rep = B.build(idmm, d, n)
        assert rep['solid'] and rep['bodies'] == 1 and len(gems) == n and rep['beads'] == 2 * (n + 1), rep
    for bad in ((1, 1.5), (10, 1.5), (5, 3.5)):
        try:
            B.build(ID, bad[1], bad[0])
        except B.NotBarRing:
            continue
        raise AssertionError(f'{bad}: should be refused')
    print('karats 14–22 over the band floor; 3, 7 and 2 stones at other sizes; 1, 10 stones and 3.5 mm refused')


def test_fit_and_section():
    """The bar's length from the Tripo bar: fivestone's reading gives 2.1 mm stones (a 14.2 mm bar); its Tripo bar
    reads 11.8 at US 7, so the row steps down to 1.6 (11.4; the designer's 1.5 makes 10.8). The reading's D profile
    reaches the band."""
    close(B.bar_length(1.5, 5), 10.77, 'bar length at 1.5 (designer 10.7)', 0.02)
    assert B.fit_stone(2.1, 5, 11.77) == 1.6
    assert B.fit_stone(1.5, 5, 11.77) == 1.5                   # a recommendation that fits is kept
    assert B.fit_stone(2.1, 5, None) == 2.1                    # no measure: the recommendation stands
    # measure a stand-in: a 2 mm band plus a flat 11 mm bar on top
    band = trimesh.creation.annulus(ID / 2, ID / 2 + 1.8, 2.7, sections=256)
    band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    bar = trimesh.creation.box([11.0, 2.7, 1.0])
    bar.apply_translation([0, 0, ID / 2 + 1.4])
    L = B.measure_bar(trimesh.util.concatenate([band, bar]), ID / 2)
    close(L, 11.0, 'measured bar', 0.15)
    spec = reading('fivestone')
    tripo = trimesh.util.concatenate([band, bar])
    _out, settings, rep = B.rebuild(tripo, spec, Rec(2.1), ID, 18, 'cz')
    assert rep['band']['section'] == 'd' and rep['stone_recommended_mm'] == 2.1 and rep['stone_mm'] < 1.6, rep
    assert len(settings[0].gems) == 5 and settings[0].gems[0].size_mm == (rep['stone_mm'],)
    print(f'fit: 2.1 mm read → {rep["stone_mm"]} mm on an 11 mm Tripo bar; D profile from the reading')


# fivestone's designer STL, the section at the bottom (mm off the centre line → outside T, inside rise), #241
DESIGNER_SECTION = {0.0: (1.69, 0.0), 0.6: (1.60, 0.01), 1.0: (1.42, 0.06), 1.2: (1.29, 0.09)}


def section_at_bottom(tm, y):
    """(outside T, inside rise) of the band's bottom section `y` off the centre line."""
    locs, _, _ = tm.ray.intersects_location([[0.0, y, 0.0], [0.0, y, -30.0]], [[0, 0, -1.0], [0, 0, 1.0]])
    r = -locs[locs[:, 2] < 0, 2] - ID / 2
    return float(r.max()), float(r.min())


def test_d_section():
    """The D band is fivestone's section (§3, measured on the designer STL in #241): the outside dome falls to
    0.6 × T at the sides, the inside is flat at the centre (the exact finger hole), domed 0.07 and rounded over
    0.25 at its two edges, the bright line along each bore edge of the designer render. The outside's fall from
    the centre ±0.06 of the designer's (whose bottom T is 1.69 against our 1.75), the inside ±0.04."""
    man, _g, rep = B.build(ID, D_STONE, 5, section='d')
    tm = to_trimesh(man)
    t0 = section_at_bottom(tm, 0.0)[0]
    for y, (t_out, t_in) in DESIGNER_SECTION.items():
        for s in (1, -1):
            o, i = section_at_bottom(tm, s * y)
            close(t0 - o, DESIGNER_SECTION[0.0][0] - t_out, f'outside dome fall at {s * y}', 0.06)
            close(i, t_in, f'inside rise at {s * y}', 0.04)
    edge_in = section_at_bottom(tm, rep['band']['width_bottom'] / 2 - 0.03)[1]
    assert 0.15 <= edge_in <= 0.35, f'inside edge round {edge_in:.2f} (designer 0.25)'
    close(float(np.min(np.hypot(tm.vertices[:, 0], tm.vertices[:, 2]))), ID / 2, 'bore', 2e-3)
    flat, _g, _r = B.build(ID, D_STONE, 5, section='d', waist=False)
    assert section_at_bottom(to_trimesh(flat), 1.2)[1] < 0.07, 'waist=False: no inside round'
    print(f'D band: outside {[round(section_at_bottom(tm, y)[0], 2) for y in DESIGNER_SECTION]}, inside '
          f'{[round(section_at_bottom(tm, y)[1], 2) for y in DESIGNER_SECTION]} (designer '
          f'{list(DESIGNER_SECTION.values())}), inside edge {edge_in:.2f}')


def outer_t(tm, a_deg):
    """The band's outer T on the mid plane at `a_deg` from the top (a ray from outside toward the centre)."""
    t = np.radians(a_deg)
    d = np.array([np.sin(t), 0.0, np.cos(t)])
    locs, _, _ = tm.ray.intersects_location([d * 30], [-d])
    return float(max(locs @ d)) - ID / 2


# fivestone's designer STL on the same rays (degrees from the top → T): the bar end at 31.6, the waist, the side
DESIGNER_T = {36: 1.12, 40: 0.89, 45: 0.84, 50: 0.90, 55: 0.99, 60: 1.10, 70: 1.39, 90: 1.80}


def test_waist():
    """The concave waist outside each bar end (fivestone.md §3, §6 step 3) follows the designer STL ±0.06 on both
    sides at 18k; 22k keeps it 1.4 × as thick (the flat-part multiplier); the waist never thins the band at the
    sides or the bottom; the ring stays one closed solid on the exact ID."""
    man, _g, rep = B.build(ID, D_STONE, 5, section='d')
    tm = to_trimesh(man)
    close(rep['bar_end_deg'], 31.6, 'bar end angle', 1.0)
    for a, t in DESIGNER_T.items():
        for side in (1, -1):
            close(outer_t(tm, side * a), t, f'T at {side * a} deg from the top', 0.06)
    close(rep['waist_mm'], 0.84, 'waist')
    assert rep['solid'] and rep['bodies'] == 1
    close(S_ID := float(2 * np.min(np.hypot(tm.vertices[:, 0], tm.vertices[:, 2]))), ID, 'bore', 0.01)
    flat, _g, rf = B.build(ID, D_STONE, 5, section='d', waist=False)
    assert rf['waist_mm'] is None and outer_t(to_trimesh(flat), 45) > 1.7, 'waist=False: the constant band'
    for a in (90, 135, 180):
        close(outer_t(tm, a), outer_t(to_trimesh(flat), a), f'side/bottom T at {a} deg unchanged', 0.03)
    m22, _g, r22 = B.build(ID, D_STONE, 5, section='d', karat=22)
    close(r22['waist_mm'], 0.84 * 1.4, '22k waist')
    assert outer_t(to_trimesh(m22), 45) >= 0.84 * 1.4 - 0.03
    print(f'waist: {rep["waist_mm"]} at 18k, {r22["waist_mm"]} at 22k; T 45 deg {outer_t(tm, 45):.2f} '
          f'(designer 0.84), bar end {rep["bar_end_deg"]} deg (designer 31.6), ID {S_ID:.3f}')


def test_rows():
    """The spec sheet follows the rebuilt row: fivestone's read row (5 × 2.1 prong, the seat step's 'placed only')
    becomes the 5 bar-set stones actually seated; a mixed-size rebuild keeps the read rows."""
    _m, gems, _r = B.build(ID, 1.6, 5, material='cz')
    read = [{'role': 'centre', 'shape': 'round', 'count': 5, 'size_mm': [2.1, 2.1], 'setting': 'prong',
             'cast_in_place': True, 'seat': 'placed only'}]
    rows = J.rows_from_gems(gems, read)
    assert rows == [{'role': 'centre', 'shape': 'round', 'count': 5, 'size_mm': [1.6, 1.6], 'setting': 'bar',
                     'cast_in_place': False, 'seats_cut': 5, 'seat': 'rebuilt with the ring'}], rows
    _m, small, _r = B.build(ID, 1.3, 3)
    assert J.rows_from_gems(gems + small, read) is read
    print('rows: the sheet lists 5 x 1.6 mm bar-set (set after casting); mixed sizes keep the read rows')


def test_region():
    """escalate: bar_ring is a main-path region for fivestone; step_regions replaces the ring and returns gems."""
    spec = reading('fivestone')
    assert E.main_path_regions(spec) == ['bar_ring'] and 'bar_ring' in E.region_targets(spec)
    tripo = trimesh.creation.annulus(ID / 2, ID / 2 + 2.0, 2.8, sections=128)
    tripo.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    (out, settings), rep = E.step_regions(tripo, spec, Rec(D_STONE), ['bar_ring'], 'cz', 18, ID)
    assert rep['replaces_ring'] and rep['rebuilt'][0]['region'] == 'bar_ring'
    assert out.is_watertight and len(settings) == 1 and len(settings[0].gems) == 5
    try:
        E.step_regions(tripo, reading('H1') if _has('H1') else None, Rec(D_STONE), ['bar_ring'], 'cz', 18, ID)
    except E.NoRegion:
        pass
    else:
        raise AssertionError('a non-bar design must skip the region')
    print('escalate region bar_ring: main path for fivestone, the Tripo ring replaced, 5 gems back')


def test_shoulders():
    """The bar's ends drop into the band: metal from the band up to the bar under each end, even for a bar long
    enough that its ends pass beyond the band's top (2.1 mm stones: 14.2 on a 17.3 finger); a bar longer than the
    finger is refused."""
    man, _g, rep = B.build(ID, 2.1, 5)
    assert rep['solid'] and rep['bodies'] == 1
    x = rep['bar_mm'][0] / 2 - 0.2
    z_band = np.sqrt((ID / 2 + 1.7) ** 2 - x ** 2)
    assert all(metal_at(man, [s * x, 0, z]) for s in (-1, 1) for z in np.linspace(z_band, ID / 2 + 1.0, 6))
    try:
        B.build(15.0, 3.0, 5)
    except B.NotBarRing:
        pass
    else:
        raise AssertionError('a bar longer than the finger must be refused')
    print('shoulders: metal under both bar ends down to the band; a bar longer than the finger refused')


def _has(key):
    d = json.loads((ROOT / 'analysis' / 'understanding' / 'readings.json').read_text())
    return key in d.get('readings', d)


def test_rebuilt_judgment():
    """The gate replays fivestone's judgment of the rebuilt form ('fivestone+bar_ring', MATCH) only on an attempt
    whose regions step rebuilt the bar ring; the Tripo form keeps its own judgment."""
    sys.path.insert(0, str(ROOT / 'tools'))
    import judge
    import launch_gate as G
    import verify as V
    j = G.judgments_for('fivestone', 'gate')
    assert {'fivestone', 'fivestone+bar_ring'} <= set(j), set(j)
    assert judge.rubric_verdict(judge.parse_judgment(j['fivestone+bar_ring'])) == judge.MATCH

    class View:
        def __init__(self, rebuilt):
            self.rep = {'rebuilt': [{'region': r} for r in rebuilt]}

        def step_report(self, name):
            return self.rep if name == 'regions' else None

    vision = judge.RecordedVisionProvider(j)
    assert V.judgment_key(View(['bar_ring']), vision, 'fivestone') == 'fivestone+bar_ring'
    assert V.judgment_key(View([]), vision, 'fivestone') == 'fivestone'


if __name__ == '__main__':
    test_plan()
    test_fivestone()
    test_karats_and_counts()
    test_fit_and_section()
    test_d_section()
    test_waist()
    test_rows()
    test_region()
    test_shoulders()
    test_rebuilt_judgment()
    print('bar_ring: all checks pass')
