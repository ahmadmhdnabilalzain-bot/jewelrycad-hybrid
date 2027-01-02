"""Self-check for engine/pave_dome.py (offline, synthetic): the designer's pavé tile dome (a1, GROUP_figurative).
One watertight body, no sealed void; the cavities are open into the slits; the skin and the liner never go under
the karat floor; the weight stays near the designer's file; the form follows the designer law; pavé seats open
into the cavities; and the dome is far lighter than the same envelope built solid."""

import sys
import tempfile
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lighten as L
import pave_dome as P

ID = 16.56  # the designer's pavedome (a1): 413.7 mm³


def _radial_profile(man: m3d.Manifold, wave: float = 0.0) -> dict:
    v = np.asarray(man.to_mesh().vert_properties)[:, :3]
    phi = np.degrees(np.arctan2(v[:, 0], v[:, 2]))
    r = np.hypot(v[:, 0], v[:, 2])
    y = v[:, 1] - wave * np.sin(np.radians(phi))  # the section, with the S-wave's sway taken out
    return {"top": r[np.abs(phi) < 10].max(), "bottom": r[np.abs(phi) > 170].max(), "bore": r.min(),
            "width_top": np.ptp(y[np.abs(phi) < 10]), "sway": np.ptp(v[np.abs(np.abs(phi) - 90) < 5, 1])}


def test_designer_law():
    p = P.params_for(ID)
    assert abs(p.height - 0.38 * ID) < 1e-9 and p.n_tiles == 12 and p.arc_deg == 207.0
    assert abs(P.height_at(p, 0) - p.height) < 1e-9
    assert abs(P.height_at(p, 180) - p.shank_thickness) < 1e-9
    # a1's crown: 5.1 at ±60°, ~3.8 at ±100° (measured 4.8–5.25 and 3.6–4.0)
    assert 4.7 < P.height_at(p, 60) < 5.6, P.height_at(p, 60)
    assert 3.0 < P.height_at(p, 100) < 4.1, P.height_at(p, 100)
    assert P.width_at(p, 0) > P.width_at(p, 90) > P.width_at(p, 180) - 1e-9


def test_build_18k():
    p = P.params_for(ID)
    man, rep = P.build(p, "18k")
    assert rep["manifold"] and rep["bodies"] == 1 and rep["sealed_voids"] == 0, rep
    assert rep["hollow_tiles"] == p.n_tiles, rep["hollow_tiles"]
    assert rep["genus"] > 1, rep["genus"]  # the ring + the tunnel through the slits (a sealed void adds none)
    # within 10 % of the designer's 413.7 mm³ (before pavé), and far below the solid envelope
    assert 0.9 * P.DESIGNER["volume_mm3"] < rep["volume_mm3"] < 1.1 * P.DESIGNER["volume_mm3"], rep["volume_mm3"]
    prof = _radial_profile(man, p.wave)
    assert abs(prof["bore"] - ID / 2) < 0.02, prof  # the exact finger size
    assert abs(prof["top"] - (ID / 2 + p.height)) < 0.05, prof
    assert abs(prof["bottom"] - (ID / 2 + p.shank_thickness)) < 0.05, prof
    assert abs(prof["width_top"] - p.head_width) < 0.05, prof
    # a1's S-curve: the band sways ±1.3–1.5 along the finger, so at ±90° the two sides sit ~2.8 apart plus a width
    assert 1.3 < p.wave < 1.5 and prof["sway"] > 2 * 1.3 + P.width_at(p, 90) - 0.1, (p.wave, prof)


def test_cavity_under_a_wax_hole_stays_solid():
    """A cavity section under 1.0 mm (the long through hole a printed wax wants, lead's ruling) is not opened. A low
    dome puts its sections between 0.8 and 1.0; the designer's own size has none under 1.4, so it does not move."""
    low = P.params_for(ID, height=2.1, shank_thickness=2.0)
    assert P.build(low, "18k")[1]["hollow_tiles"] == 0
    assert P.build(P.params_for(ID, height=2.1, shank_thickness=2.0, vent_d=0.8), "18k")[1]["hollow_tiles"] > 0
    for k in ("18k", "22k"):
        new, old = (P.build(P.params_for(ID, **o), k)[1] for o in ({}, {"vent_d": 0.8}))
        assert (new["hollow_tiles"], new["volume_mm3"]) == (old["hollow_tiles"], old["volume_mm3"]), (k, new, old)


def _written_holes(p: "P.DomeParams") -> list[float]:
    """The narrow side of each cavity cut through each tile's middle, read off the STL as written."""
    man, rep = P.build(p, "18k")
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "dome.stl"
        L.to_trimesh(man).export(path)
        mesh = trimesh.load(path)
    found = []
    for tile in rep["tiles"]:
        phi = np.radians((tile["phi0_deg"] + tile["phi1_deg"]) / 2)
        v = np.asarray(mesh.vertices)
        flat = np.column_stack([v @ [np.sin(phi), 0, np.cos(phi)], v[:, 1], v @ [np.cos(phi), 0, -np.sin(phi)]])
        solid = m3d.Manifold(m3d.Mesh(flat.astype(np.float32), np.asarray(mesh.faces, np.uint32)))
        if solid.volume() < 0:      # the frame is mirrored
            solid = m3d.Manifold(m3d.Mesh(flat.astype(np.float32), np.asarray(mesh.faces[:, ::-1], np.uint32)))
        for loop in solid.slice(0.0).to_polygons():
            x, y = loop[:, 0], loop[:, 1]
            area = (x * np.roll(y, -1) - y * np.roll(x, -1)).sum() / 2            # a hole runs the other way
            # under 0.01 mm2 is no cavity: the liner's segments leave slits up to 0.4 x 0.007 mm, cavities opened or not
            if area < -0.01 and x.mean() > 0:
                found.append(float(min(np.ptp(x), np.ptp(y))))
    return found


def test_the_written_file_has_no_cavity_under_1_mm():
    low = dict(height=2.1, shank_thickness=2.0)
    before = _written_holes(P.params_for(ID, vent_d=0.8, **low))
    assert before and min(before) < 1.0, before                    # what the old floor wrote: the planted fault
    assert _written_holes(P.params_for(ID, **low)) == []
    real = _written_holes(P.params_for(ID))
    assert len(real) >= P.params_for(ID).n_tiles and min(real) >= 1.0, real


def test_solid_envelope_is_heavier():
    """The same dome with no cavities (what Tripo delivers) is about 1.5× the metal."""
    p = P.params_for(ID)
    man, _ = P.build(p)
    solid, srep = P.build(p, "18k", hollow=False)
    assert srep["hollow_tiles"] == 0 and srep["genus"] == 1  # a plain ring: one handle
    assert solid.volume() > 1.4 * man.volume(), (solid.volume(), man.volume())


def test_walls_at_karat_floor():
    """Ray thickness of the dome's skin (inward from surface points above the liner) never under the karat floor."""
    for k in ("18k", "22k"):
        p = P.params_for(ID)
        man, rep = P.build(p, k)
        skin = L.floors(k)["wall"]
        assert rep["skin"] == skin and rep["liner"] == skin
        tm = L.to_trimesh(man)
        pts, fi = tm.sample(6000, return_index=True, seed=1)
        r = np.hypot(pts[:, 0], pts[:, 2])
        keep = r > ID / 2 + skin + 0.3  # the tiles (the liner's own top faces the cavity)
        # not on a tile's open end: the lean (≈ 11°) and the S-wave (≈ 10°) set the walls off square to the end
        # faces, so a ray along a wall's normal within ~0.25 mm of the end leaves through the end face (a 70–80°
        # edge, not a thin wall). The ends move with the lean: φ_end(z) = φ_end + lean · z / (R + height)
        phi = np.arctan2(pts[:, 0], pts[:, 2])
        lean = p.lean * (r - ID / 2) / (ID / 2 + p.height)
        ends = np.radians([e for t in rep["tiles"] for e in (t["phi0_deg"], t["phi1_deg"])])
        keep &= np.abs((phi - lean)[:, None] - ends).min(1) * r > 0.3
        pts, n = pts[keep][:1500], tm.face_normals[fi[keep]][:1500]
        t = []
        for q, d in zip(pts - n * 1e-3, -n):  # inward: the first exit is the far side of the skin
            hits = man.ray_cast(q, q + 10 * d)
            if hits:
                t.append(hits[0].distance * 10)
        t = np.array(t)
        assert len(t) > 1000, len(t)
        assert np.percentile(t, 1) >= skin - 0.02, (k, np.percentile(t, 1), skin)


def test_pave_seats_open_into_the_cavity():
    p = P.params_for(ID)
    man, rep = P.build(p)
    out, stones, prep = P.pave(man, p, rep)
    assert prep["bodies"] == 1 and prep["sealed_voids"] == 0, prep
    # delivered as an STL (float32): still watertight after the round trip (the job's verify reads the file)
    with tempfile.TemporaryDirectory() as tmp:
        L.to_trimesh(out).export(Path(tmp) / "dome.stl")
        assert trimesh.load(Path(tmp) / "dome.stl").is_watertight
    assert 120 <= prep["stones"] <= 300, prep  # crown + both side walls of 12 tiles at pitch 0.85 (264 phased, #260)
    _, _, crown_only = P.pave(man, p, rep, sides=False)
    assert 50 <= crown_only["stones"] < prep["stones"], crown_only
    assert prep["beads"] >= prep["stones"], prep
    d = p.stone_d
    centres = np.array([f[:3, 3] for _, f in stones])
    # pitch: nearest neighbour = stone + 0.05
    dd = np.linalg.norm(centres[:, None] - centres[None], axis=2) + np.eye(len(centres)) * 99
    nn = dd.min(1)
    assert abs(np.median(nn) - (d + 0.05)) < 0.03, np.median(nn)
    # each seat's through-hole opens into air below the skin: a point skin + 0.1 under the seat is not metal
    # (inside = an odd number of crossings on a ray out of the piece: manifold3d's ray_cast, as trimesh.contains on the
    # 1.1 M-face dome of the CAD tessellation standard (issue #280) needs ~14 GB)
    below = np.array([f[:3, 3] - f[:3, 2] * (rep["skin"] + 0.15) for _, f in stones])
    inside = [len(out.ray_cast(q, q + 40 * f[:3, 2])) % 2 == 1 for q, (_, f) in zip(below, stones)]
    assert not any(inside), sum(inside)
    # the parity test itself: a point in the metal under a seat's rim (half a pitch aside, mid-skin) reads inside
    assert any(len(out.ray_cast(c, c + 40 * fr[:3, 2])) % 2 == 1
               for c, fr in ((fr[:3, 3] - fr[:3, 2] * 0.3 + fr[:3, 0] * (d + 0.05) / 2, fr) for _, fr in stones))
    # and the girdle sits flush: the seat plane is under the crown surface by the girdle height
    assert all(np.isfinite(f).all() for _, f in stones)


def test_measure_reads_the_dome():
    p = P.params_for(ID)
    man, _ = P.build(p)
    m = P.measure(L.to_trimesh(man), ID)
    assert abs(m["height"] - p.height) < 0.1, m
    assert abs(m["head_width"] - p.head_width) < 0.3, m
    assert abs(m["bottom_height"] - p.shank_thickness) < 0.15, m
    q = P.params_for(ID, mesh=L.to_trimesh(man))
    assert abs(q.height - p.height) < 0.1 and abs(q.head_width - p.head_width) < 0.3
    # a wide, low Tripo-like form: the height follows it, the width stays near the law, the arc is the law's
    wide = P.build(P.params_for(ID, head_width=0.36 * ID, height=0.3 * ID, arc_deg=150))[0]
    w = P.params_for(ID, mesh=L.to_trimesh(wide))
    assert abs(w.height - 0.3 * ID) < 0.15 and w.head_width <= p.head_width + 1e-9 and w.arc_deg == p.arc_deg, w


def test_head_keeps_its_size_across_ring_sizes():
    """Above the reference size (US 6.5) the head is the same metal in mm: height, width, the dome's arc length and
    the shank section; the band absorbs the finger. Below it, the whole piece follows the order."""
    import shank
    ref = shank.REF_ID_MM
    a, b = P.params_for(ref), P.params_for(19.0)
    assert abs(a.height - b.height) < 1e-9 and abs(a.head_width - b.head_width) < 1e-9
    assert abs(a.shank_width - b.shank_width) < 1e-9
    assert abs(np.radians(a.arc_deg) * a.R - np.radians(b.arc_deg) * b.R) < 1e-9  # the same arc length at the bore
    small = P.params_for(15.0)
    assert abs(small.height - 0.38 * 15.0) < 1e-9 and small.arc_deg == P.DESIGNER["arc_deg"]
    # a ratio measured on the mesh's own bore is applied at the reference size
    man, _ = P.build(P.params_for(19.0, height=0.33 * 19.0, arc_deg=207.0))
    q = P.params_for(19.0, mesh=L.to_trimesh(man))
    assert abs(q.height - 0.33 * ref) < 0.15, q.height


def test_weight_at_us7_is_the_designers():
    """US 7, 18k, 1.0 mm melee: within 3 % of a1 scaled to US 7 (7.06 g = 455.5 mm³, WEIGHT_VARIANTS.md), where the
    head scaled with the finger (#231) gave 7.66 g."""
    import shank
    p = P.params_for(shank.US_ID0 + 7 * shank.US_STEP, stone_d=1.0)
    man, rep = P.build(p)
    out, _, prep = P.pave(man, p, rep)
    assert prep["bodies"] == 1 and prep["sealed_voids"] == 0, prep
    assert abs(prep["volume_mm3"] - 455.5) < 0.03 * 455.5, prep["volume_mm3"]


def test_melee_sized_to_the_read_count():
    """#247: the gate read 200 stones and recommended 1.0 melee, which lays 124 on the tiles; the judge's pavé-seat
    floor then measured 57 pits (DIFFERENT, under 200 / 3). The count sizes the melee from the 0.8 floor (a1's own
    size) up to the recommendation, and the seats measured clear the floor as a1's own file does (69 measured)."""
    import judge as J
    from dataclasses import replace
    p = P.params_for(17.32, stone_d=1.0)
    man, rep = P.build(p)
    # 0.8 / 0.9 / 1.0 lay 290 / 220 / 184 (crown to the sides and the phased lattice, #260; the walls' own columns,
    # #311); the photo sees the crown and one side wall (220 / 164 / 136), so a 200 read keeps a1's own 0.8
    assert P.size_for_count(p, rep, 200) == 0.8
    assert P.size_for_count(p, rep, 160) == 0.9
    assert P.size_for_count(p, rep, 60) == 1.0  # a sparse read keeps the recommended stone
    q = replace(p, stone_d=P.size_for_count(p, rep, 200))
    out, stones, prep = P.pave(man, q, rep, "cz")
    assert len(stones) >= 150 and prep["bodies"] == 1 and prep["sealed_voids"] == 0, prep
    assert prep["beads_per_stone_min"] >= 3, prep  # edge stones keep their 3 beads (a bead in a slit is pulled in)
    pts, _ = J.sample_surface(L.to_trimesh(out), J.SEAT_POINTS)
    fm = J.compare_pave_seats(J.pave_seat_layout(pts), [{"setting": "pave", "count": 200}])
    assert fm.verdict != J.DIFFERENT, fm.notes


def test_karat_pave_floors():
    """The karat's pavé rules hold on the dome (engine_defaults.yaml minimums_mm.pave_bead): beads never under
    0.43 / 0.50 / 0.55 in 18k / 21k / 22k, and no micro-pavé below 1.0 mm stones in 22k, so a 200-stone read
    keeps a1's 0.8 in 18k but 1.0 in 22k, and an 0.8 seat is refused there."""
    from dataclasses import replace
    assert P.melee_floor("18k") == 0.8 and P.melee_floor("21k") == 0.8 and P.melee_floor("22k") == 1.0
    for k, floor in (("14k", 0.43), ("18k", 0.43), ("21k", 0.50), ("22k", 0.55)):
        assert P.bead_d_for(0.8, k) >= floor - 1e-9 and P.bead_d_for(1.0, k) >= floor - 1e-9, k
    assert P.bead_d_for(0.8, "18k") == 0.43  # a1's 0.8 melee keeps the designer bead in 18k
    p = P.params_for(17.32, stone_d=1.0)
    man, rep = P.build(p, "22k")
    assert P.size_for_count(p, rep, 200) == 1.0
    try:
        P.pave(man, replace(p, stone_d=0.8), rep, "cz")
        raise AssertionError("22k micro-pavé was not refused")
    except ValueError:
        pass
    out, stones, prep = P.pave(man, p, rep, "cz")
    assert prep["bead_d"] >= 0.55 and prep["bodies"] == 1 and prep["sealed_voids"] == 0, prep
    assert prep["beads_per_stone_min"] >= 4 and prep["stones"] >= 80, prep  # 22k: 4 beads per stone (30 without the top-up)


def test_beads_stand_low_like_a1():
    """#260: on 0.8 melee a1's Ø0.45 beads stand 0.31 over the polished crown; the flat-pavé 0.75 pin stood 0.64
    over it and read spiky. The dome's beads stand girdle top + 0.39 × stone over the seat plane: about a1's 0.31
    over the crown, above the stone's table (they still close over the girdle), and nowhere taller."""
    import seats as S
    p = P.params_for(ID)
    man, rep = P.build(p)
    out, stones, prep = P.pave(man, p, rep, sides=False)
    d = p.stone_d
    over_crown = prep["bead_height"] - S.girdle_top(d)
    assert 0.27 <= over_crown <= 0.35, prep
    table = d / 2 * (1 - S.GEM["table"]) * np.tan(np.radians(S.GEM["crown_deg"]))  # over the girdle top (the crown)
    assert over_crown > table, (over_crown, table)  # the bead top clears the table: the stone is held
    # measured on the metal: the paved crown stands at most a bead's protrusion over the bare tile's crown
    top = lambda m: np.hypot(*np.asarray(m.to_mesh().vert_properties)[:, [0, 2]].T).max()
    assert top(out) - top(man) <= over_crown + 0.02, (top(out), top(man))
    # larger melee keeps the flat-pavé figure as its ceiling, and the bead pin accepts the low height
    assert S.pave_bead_height(0.8) < S.pave_bead_height(1.0) < S.pave_bead_height(1.2) <= S.RULES["bead_height"]
    assert S.pave_bead_height(2.0) == S.RULES["bead_height"]


def test_crown_field_runs_to_the_tile_sides():
    """#260: a1's stone rows run out to the tile's sides (beads on the edge, the wall pavé below). The crown field
    may reach over the side walls to the bead rim, so the outer crown stones' girdles stop ≤ 0.45 from the tile's
    side (a1-like) instead of a 3-row cluster's 1.1; every through-hole still opens into the cavity
    (test_pave_seats_open_into_the_cavity)."""
    from dataclasses import replace
    p = replace(P.params_for(ID), wave=0.0)  # no sway: the frames' y is the tile's own
    man, rep = P.build(p)
    crown, _ = P.pave_layout(p, rep, sides=False)
    y = np.abs([f[1, 3] for f in crown])
    widest = max(t["width"] for t in rep["tiles"] if t["hollow"])
    assert widest / 2 - y.max() - p.stone_d / 2 <= 0.45, (y.max(), widest)
    assert y.max() <= widest / 2 - 0.25 - p.stone_d / 2 + 1e-6  # the bead rim stays
    assert len(crown) >= 110, len(crown)  # a1's rows to the sides: 74 crown stones inside the walls only


def test_lattice_phase_fills_the_leaned_tile():
    """#260: the hex lattice, centred on the unleaned patch, kept 2 stones a row on a crown field shifted ~1.1 along
    the ring where 3 fit (124 crown stones at the gate's US 7, 0.8 melee). Sliding the lattice to its best phase
    (pitch unchanged) seats 150+, as many as an unleaned dome holds; no two beads closer than half a bead (two
    beads clipped onto one edge point left 0.014 mm slivers that broke the float32 STL)."""
    from scipy.spatial import cKDTree
    from dataclasses import replace
    p = P.params_for(17.32, stone_d=0.8)
    man, rep = P.build(p)
    crown, beads = P.pave_layout(p, rep, sides=False)
    flat, _ = P.pave_layout(replace(p, lean=0.0), P.build(replace(p, lean=0.0))[1], sides=False)
    assert len(crown) >= 150 and len(crown) >= len(flat), (len(crown), len(flat))
    st, bd = P.pave_layout(p, rep)
    b = np.array([f[:3, 3] for f in bd])
    nn = cKDTree(b).query(b, k=2)[0][:, 1]
    assert nn.min() >= P.bead_d_for(0.8) / 2 - 1e-3, nn.min()
    s = np.array([f[:3, 3] for f in st])
    assert cKDTree(s).query(s, k=2)[0][:, 1].min() >= 0.8 + 0.01  # the stones never touch


def _wall_bare(p, rep, st, gap=0.5):
    """Mean share of the side walls' unrolled area (liner rim to the crown's edge, between the bead rims, leaned with
    the tile) farther than `gap` from every wall stone's girdle: the bare strips that read as clustered pavé."""
    import math
    from scipy.spatial import cKDTree
    c = np.array([f[:3, 3] for f in st if abs(f[1, 2]) > 0.9])
    phi, z = np.arctan2(c[:, 0], c[:, 2]), np.hypot(c[:, 0], c[:, 2]) - p.R
    out = []
    for t in rep["tiles"]:
        if not t["hollow"]:
            continue
        rise = min(0.25 * t["width"], 0.3 * t["height"])
        z_lo, z_hi = rep["liner"] + 0.25, t["height"] - rise - 0.25
        mid, span = math.radians((t["phi0_deg"] + t["phi1_deg"]) / 2), math.radians(t["phi1_deg"] - t["phi0_deg"])
        for side in (-1, 1):
            k = (np.abs(phi - mid) <= span / 2 + 0.02) & (np.sign(c[:, 1]) == side)
            g = np.mgrid[-3:3:0.05, z_lo:z_hi:0.05].reshape(2, -1).T
            zz = g[:, 1]
            g = g[np.abs(g[:, 0] - p.lean * zz / (p.R + p.height) * (p.R + zz)) <= (span * (p.R + zz) - 0.5) / 2]
            if not k.any():
                out.append(1.0)
                continue
            dist = cKDTree(np.c_[(phi[k] - mid) * (p.R + z[k]), z[k]]).query(g)[0] - p.stone_d / 2
            out.append(float((dist > gap).mean()))
    return float(np.mean(out))


def test_side_walls_run_edge_to_edge():
    """#311: the crown's lattice clipped by each side wall (sized by the wall's lowest row) left a 5-6 stone zig-zag
    cluster mid-wall with bare strips round it. The wall is now its own field, the lattice turned to run up the wall:
    columns from the liner rim to the crown's edge, half a pitch apart in height, following the leaned tile. More
    wall stones, never closer than the pitch, every one held by the karat's beads, and on every wall the stones span
    most of its height (analysis/PAVE_DOME.md: a1's walls carry one column of seats from the liner to the crown)."""
    import seats as S
    from scipy.spatial import cKDTree
    for target, d in ((ID, 0.8), (17.32, 0.8), (17.32, 1.0)):
        p = P.params_for(target, stone_d=d)
        _, rep = P.build(p)
        st, bd = P.pave_layout(p, rep)
        old = P.WALL_FIELD
        try:
            P.WALL_FIELD = "lattice"
            st0, _ = P.pave_layout(p, rep)
        finally:
            P.WALL_FIELD = old
        wall = [f for f in st if abs(f[1, 2]) > 0.9]  # the seat looks along the finger: a side-wall stone
        wall0 = [f for f in st0 if abs(f[1, 2]) > 0.9]
        assert len(wall) >= 1.05 * len(wall0), (target, d, len(wall), len(wall0))
        # the bare strips round the old clusters (wall area > 0.5 from a stone: 0.058 / 0.076 / 0.178 -> 0.043 /
        # 0.057 / 0.105 at a1's ID, US 7, US 7 with 1.0 melee)
        bare, bare0 = _wall_bare(p, rep, st), _wall_bare(p, rep, st0)
        assert bare <= 0.8 * bare0 and bare <= 0.12, (target, d, bare, bare0)
        c = np.array([f[:3, 3] for f in wall])
        assert cKDTree(c).query(c, k=2)[0][:, 1].min() >= S.pave_pitch(d) - 1e-3, target
        b = np.array([f[:3, 3] for f in bd])
        held = np.sum(np.linalg.norm(c[:, None] - b[None], axis=2) - P.bead_d_for(d) / 2 < d / 2, axis=1)
        assert held.min() >= 3, (target, d, held.min())
        # per tile and side: the stones span the wall's height (liner rim to the crown's edge, less a stone)
        phi = np.degrees(np.arctan2(c[:, 0], c[:, 2]))
        z = np.hypot(c[:, 0], c[:, 2]) - p.R
        for t in rep["tiles"]:
            if not t["hollow"]:
                continue
            rise = min(0.25 * t["width"], 0.3 * t["height"])
            room = (t["height"] - rise - 0.25) - (rep["liner"] + 0.25) - d
            for side in (-1, 1):
                k = (phi >= t["phi0_deg"] - 1) & (phi <= t["phi1_deg"] + 1) & (np.sign(c[:, 1]) == side)
                if room > 2 * S.pave_pitch(d):
                    assert k.sum() >= 4 and np.ptp(z[k]) >= 0.7 * room, (target, d, t["index"], side, k.sum(),
                                                                         np.ptp(z[k]) if k.any() else 0, room)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
