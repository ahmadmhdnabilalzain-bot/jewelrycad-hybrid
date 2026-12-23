"""Offline self-check for judge.py on synthetic cases (no network, no data files). Run: python test_judge.py"""
import json
import math

import numpy as np
import trimesh
from PIL import Image, ImageFilter

import judge as J


def solitaire(id_mm=17.3, head_r=2.6, band_w=2.0):
    band = trimesh.creation.annulus(r_min=id_mm / 2, r_max=id_mm / 2 + 1.0, height=band_w, sections=96)
    head = trimesh.creation.icosphere(subdivisions=3, radius=head_r)
    head.apply_translation([0, id_mm / 2 + 1.0 + head_r * 0.6, 0])
    prongs = []
    for a in range(4):
        p = trimesh.creation.cylinder(radius=0.35, height=2.2 * head_r, sections=12)
        ang = np.pi / 4 + a * np.pi / 2
        p.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
        p.apply_translation([head_r * np.cos(ang), id_mm / 2 + 1.0 + head_r, head_r * np.sin(ang)])
        prongs.append(p)
    return trimesh.util.concatenate([band, head] + prongs)


def wide_band(id_mm=17.3):
    band = trimesh.creation.annulus(r_min=id_mm / 2, r_max=id_mm / 2 + 1.6, height=7.0, sections=96)
    beads = []
    for a in np.linspace(-0.5, 0.5, 7):  # a row of seat bumps across the top
        b = trimesh.creation.icosphere(subdivisions=2, radius=0.7)
        b.apply_translation([id_mm / 2 * np.sin(a), (id_mm / 2 + 1.6) * np.cos(a), 0])
        beads.append(b)
    return trimesh.util.concatenate([band] + beads)


def pendant():
    plate = trimesh.creation.box([10, 14, 1.2])
    bail = trimesh.creation.annulus(r_min=1.2, r_max=1.8, height=1.0, sections=48)
    bail.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
    bail.apply_translation([0, 8.5, 0])
    return trimesh.util.concatenate([plate, bail])


def posed(m, seed, scale=1.0, noise=0.0):
    rng = np.random.default_rng(seed)
    q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    if np.linalg.det(q) < 0:
        q[:, 0] *= -1
    c = m.copy()
    c.vertices = (c.vertices @ q.T) * scale + rng.normal(0, noise, c.vertices.shape) + rng.normal(0, 5, 3)
    return c


def test_ring_detection_and_proportions():
    f = J.geometry_features(solitaire())
    assert f.is_ring, f
    assert abs(f.scale_mm - 17.3) < 0.5, f.scale_mm  # ID from the inscribed bore circle
    assert 0.25 < f.ring["head_height"] < 0.45, f.ring  # head top ≈ 1 + 1.6·2.6 above the bore → /17.3
    assert abs(f.ring["bottom_width"] - 2.0 / 17.3) < 0.03, f.ring
    assert abs(f.ring["bottom_thickness"] - 1.0 / 17.3) < 0.02, f.ring
    assert f.symmetry > 0.8, f.symmetry
    g = J.geometry_features(pendant())
    assert not g.is_ring
    # an AI mesh in arbitrary units still counts as a ring (bore wide relative to the piece)
    assert J.geometry_features(posed(solitaire(), 3, scale=0.05)).is_ring


def test_geometry_match_is_pose_scale_and_noise_invariant():
    ref = J.geometry_features(solitaire())
    for seed in range(3):
        cand = J.geometry_features(posed(solitaire(), seed, scale=1.3, noise=0.05), seed=seed + 1)
        r = J.compare_features(cand, ref)
        assert r.verdict == J.MATCH, (seed, r)
    other = J.compare_features(J.geometry_features(wide_band()), ref)
    assert other.verdict != J.MATCH, other
    assert J.compare_features(J.geometry_features(pendant()), ref).verdict == J.DIFFERENT
    # a bigger head on the same band is at most a partial match
    big = J.compare_features(J.geometry_features(solitaire(head_r=4.5)), ref)
    assert big.verdict != J.MATCH and big.scores["proportions"] < 0.9, big


def test_renderer_and_silhouette_search():
    m = solitaire()
    imgs = J.render_mesh(m, [(30, 20, 0), (0, 0, 0)], size=160, n_points=150_000)
    assert imgs[0].shape == (160, 160, 3) and imgs[0].dtype == np.uint8
    assert (imgs[0] < 250).any(axis=2).mean() > 0.05  # something was drawn
    # the bore is see-through in the front view: the image centre is background
    assert imgs[1][80, 80].min() > 250, imgs[1][80, 80]
    # find the view a "photo" was taken from
    pts, nrm = J.sample_surface(m, 200_000)
    photo, mask = J.render_points(pts, nrm, J.view_rotation(40, 30, 0), 256)
    assert J.object_mask(photo.astype(float) / 255).sum() > 0.8 * mask.sum()
    best = J.silhouette_match(pts[::4], mask)
    assert best["iou"] > 0.8, best
    wrong = J.silhouette_match(J.sample_surface(pendant(), 50_000)[0], mask)
    assert wrong["iou"] < best["iou"] - 0.15, (wrong, best)


def test_silhouette_refine_off_grid():
    """A photo taken between the bank's poses: the refined search finds it, and a sub-0.1 mm / 0.1° change of the
    mesh moves the refined IoU far less than the bank step (#223)."""
    m = solitaire()
    pts, nrm = J.sample_surface(m, 200_000, 0)
    _, mask = J.render_points(pts, nrm, J.view_rotation(51, 13, 7), 256)
    sub = pts[::4]
    coarse = J.silhouette_match(sub, mask)
    fine = J.silhouette_refine(sub, mask)
    assert fine["coarse_iou"] == coarse["iou"], (fine, coarse)
    true = J._sil_desc(sub, 51, 13, 7)
    t = J._mask_desc(mask, 64)
    at_pose = (true & t).sum() / (true | t).sum()  # the photo's own pose (the solitaire's mirror poses tie with it)
    assert coarse["iou"] < at_pose - 0.2, (coarse, at_pose)  # the bank misses an off-grid pose
    assert fine["iou"] >= at_pose - 0.005, (fine, at_pose)
    R = trimesh.transformations.rotation_matrix(math.radians(0.1), [0, 0, 1])[:3, :3]
    moved = J.silhouette_refine(sub @ R.T + 0.03, mask)
    assert abs(moved["iou"] - fine["iou"]) < 0.01, (moved, fine)


def test_spec_comparison():
    ref = {"piece_type": "ring", "stone_count": 7, "stone_pattern": "cluster", "setting_types": ["prong"],
           "motifs": ["flower"], "symmetric": True}
    assert J.compare_spec(dict(ref), ref).verdict == J.MATCH
    assert J.compare_spec({**ref, "stone_count": 8}, ref).verdict == J.MATCH  # ±10% (≥1) for counts ≤ 20
    assert J.compare_spec({**ref, "stone_count": 12}, ref).scores["stone_count"] == 0.0
    assert J.compare_spec({**ref, "motifs": ["leaf"]}, ref).verdict != J.MATCH
    assert J.compare_spec({**ref, "piece_type": "pendant"}, ref).verdict == J.DIFFERENT
    assert J.compare_spec({"stone_count": 3}, {"stone_count": 4}).scores["stone_count"] < 1  # exact for ≤ 5
    assert J.spec_from_features(J.geometry_features(pendant()))["piece_type"] == "other"


def jd(**kw):
    base = {"piece_type": 4, "silhouette": 4, "motif": 4, "stone_layout": 4, "proportions": 4, "details": 4,
            "verdict": "match", "reason": "x"}
    base.update(kw)
    return base


def test_rubric_rules_and_providers():
    assert J.rubric_verdict(J.parse_judgment(jd())) == J.MATCH
    assert J.rubric_verdict(J.parse_judgment(jd(piece_type=0))) == J.DIFFERENT
    assert J.rubric_verdict(J.parse_judgment(jd(motif=2))) == J.PARTIAL  # motif must hold for a match
    low = jd(silhouette=1, motif=0, stone_layout=1, proportions=1, details=0, verdict="different")
    assert J.rubric_verdict(J.parse_judgment(low)) == J.DIFFERENT
    mid = jd(silhouette=2, motif=2, stone_layout=2, proportions=2, details=2, verdict="partial")
    assert J.rubric_verdict(J.parse_judgment(mid)) == J.PARTIAL
    for bad in (jd(motif=5), jd(verdict="same")):
        try:
            J.parse_judgment(bad)
            raise AssertionError("accepted an invalid judgment")
        except ValueError:
            pass
    rec = J.RecordedVisionProvider({"judgments": {"C01": jd(judge="claude-session")}})
    j = rec.judge([], None, key="C01")
    assert j.provider == "claude-session" and j.weighted == 4.0

    class FakeClient:  # stands in for anthropic.Anthropic(); records the request
        class messages:
            last = None

            @staticmethod
            def create(**req):
                FakeClient.messages.last = req

                class Block:
                    type, text = "text", json.dumps(jd(motif=3, details=3))

                class Resp:
                    stop_reason, content = "end_turn", [Block()]
                return Resp()

    prov = J.AnthropicVisionProvider(client=FakeClient())
    im = Image.new("RGB", (64, 64), "white")
    j = prov.judge([im, im], im)
    req = FakeClient.messages.last
    assert req["model"] == "claude-opus-5-6" and req["system"] == J.RUBRIC
    assert req["output_config"]["format"]["schema"] == J.RUBRIC_JSON_SCHEMA
    assert sum(b["type"] == "image" for b in req["messages"][0]["content"]) == 3
    assert j.scores["motif"] == 3 and J.rubric_verdict(j) == J.MATCH


def test_rubric_v2_extraneous_geometry_caps_at_partial():
    clean = J.parse_judgment(jd(extraneous_geometry=False))
    plate = J.parse_judgment(jd(extraneous_geometry=True))  # a perfect design on a fused floor plate
    assert J.rubric_verdict(clean) == J.MATCH
    assert plate.weighted == 4.0 and J.rubric_verdict(plate) == J.PARTIAL  # the cap, not the weights
    # the flag never lifts a verdict, and never lowers PARTIAL/DIFFERENT any further
    low = jd(silhouette=1, motif=0, stone_layout=1, proportions=1, details=0, extraneous_geometry=True)
    assert J.rubric_verdict(J.parse_judgment(low)) == J.DIFFERENT
    assert J.rubric_verdict(J.parse_judgment(jd(motif=2, extraneous_geometry=True))) == J.PARTIAL
    # v1 recordings (no flag) still parse, as not flagged; a non-boolean flag is rejected
    v1 = jd()
    assert J.parse_judgment(v1).extraneous_geometry is False
    try:
        J.parse_judgment(jd(extraneous_geometry="yes"))
        raise AssertionError("accepted a non-boolean flag")
    except ValueError:
        pass
    good = J.judge_design_match(vision=plate)
    assert good.verdict == J.PARTIAL and good.signals["vision"]["extraneous_geometry"] is True


def part(name, **kw):
    d = {k: 4 for k in J.RUBRIC_CRITERIA}
    d.update(kw)
    return {"part": name, **d}


def test_rubric_v2_parts_are_aggregated_by_mean():
    # a laid-flat bracelet: links perfect, clasp one point down on details and silhouette
    j = J.parse_judgment(jd(parts=[part("link"), part("clasp", silhouette=3, details=2)]))
    assert j.scores["silhouette"] == 3.5 and j.scores["details"] == 3.0 and j.scores["motif"] == 4.0
    assert abs(j.weighted - (0.25 * 3.5 + 0.30 * 4 + 0.20 * 4 + 0.15 * 4 + 0.10 * 3)) < 1e-9
    assert J.rubric_verdict(j) == J.MATCH and len(j.parts) == 2
    # the part aggregate replaces whatever top-level scores were given
    j2 = J.parse_judgment(jd(silhouette=0, parts=[part("link")]))
    assert j2.scores["silhouette"] == 4.0
    # piece type is the minimum: one part of another category makes the piece DIFFERENT
    assert J.rubric_verdict(J.parse_judgment(jd(parts=[part("link"), part("pendant", piece_type=0)]))) == J.DIFFERENT
    # a part without a counterpart in the photo (motif 0, details 0) drags the motif mean under the gate
    stray = J.parse_judgment(jd(parts=[part("front"), part("extra", motif=0, details=0)]))
    assert stray.scores["motif"] == 2.0 and J.rubric_verdict(stray) == J.PARTIAL
    # per-part scores are validated like piece scores
    try:
        J.parse_judgment(jd(parts=[part("link", motif=7)]))
        raise AssertionError("accepted an invalid part score")
    except ValueError:
        pass
    try:
        J.aggregate_parts([])
        raise AssertionError("aggregated nothing")
    except ValueError:
        pass


def test_rubric_v2_text_and_schema():
    for phrase in ("judge structure, not sharpness", "CAST PARTS LAID FLAT", "MEAN over part types",
                   "extraneous_geometry", "3 = same pattern, count off by one or two",
                   "1 = only the principal stone matches"):
        assert phrase.lower() in J.RUBRIC.lower(), phrase
    sch = J.RUBRIC_JSON_SCHEMA
    assert sch["properties"]["extraneous_geometry"] == {"type": "boolean"}
    assert {"extraneous_geometry", "parts"} <= set(sch["required"])
    assert set(J.RUBRIC_CRITERIA) <= set(sch["properties"]["parts"]["items"]["required"])
    assert (J.RUBRIC_MATCH, J.RUBRIC_DIFFERENT) == (3.0, 2.0)


def test_preview_outlines_thin_features():
    # a prong in front of the head gets a dark edge where it steps over the head; the flat render does not
    m = solitaire()
    pts, nrm = J.sample_surface(m, 300_000)
    R = J.view_rotation(35, 25, 0)
    flat, mask = J.render_points(pts, nrm, R, 192, outline=False)
    edged, mask2 = J.render_points(pts, nrm, R, 192)
    assert (mask == mask2).all()
    darker = (edged.astype(int).sum(2) < flat.astype(int).sum(2) - 30) & mask
    assert 0.02 < darker.sum() / mask.sum() < 0.6, darker.sum() / mask.sum()
    assert (edged[~mask] == 255).all()  # the background is untouched


def test_combined_verdict_vetoes():
    good = J.parse_judgment(jd())
    geo_diff = J.FeatureMatch(J.DIFFERENT, 0.3, {"silhouette": 0.3})
    assert J.judge_design_match(vision=good).verdict == J.MATCH
    assert J.judge_design_match(vision=good, geometry=geo_diff).verdict == J.PARTIAL
    spec_type = J.FeatureMatch(J.DIFFERENT, 0.0, {"piece_type": 0.0})
    assert J.judge_design_match(vision=good, spec=spec_type).verdict == J.DIFFERENT
    assert J.judge_design_match(geometry=geo_diff).verdict == J.DIFFERENT
    try:
        J.judge_design_match()
        raise AssertionError("judged with no signal")
    except ValueError:
        pass


def c_band(r_in, r_out, height, gap_deg=0.0, sections=96):
    """A band around z; with gap_deg, an open shank (tension ring, cuff) missing that arc at +y."""
    ang = np.radians(np.linspace(gap_deg / 2, 360 - gap_deg / 2, sections)) + np.pi / 2
    parts = []
    for a0, a1 in zip(ang[:-1], ang[1:]):
        am = (a0 + a1) / 2
        seg = trimesh.creation.box([r_out - r_in, (r_out + r_in) / 2 * (a1 - a0) * 1.05, height])
        seg.apply_transform(trimesh.transformations.rotation_matrix(am, [0, 0, 1]))
        seg.apply_translation([(r_in + r_out) / 2 * np.cos(am), (r_in + r_out) / 2 * np.sin(am), 0])
        parts.append(seg)
    return trimesh.util.concatenate(parts)


def test_piece_classes_open_rings_and_bangles():
    # #87: an open tension ring is a ring (it read "other"), a bangle is not a ring (it read "ring")
    tension = J.geometry_features(c_band(8.65, 10.4, 3.0, gap_deg=40))
    assert tension.is_ring and tension.piece_class == "ring.open", tension.piece_class
    assert abs(tension.scale_mm - 17.3) < 1.0, tension.scale_mm
    bangle = J.geometry_features(c_band(30.0, 33.0, 6.0))
    assert not bangle.is_ring and bangle.piece_class == "bangle", bangle.piece_class
    cuff = J.geometry_features(c_band(30.0, 33.0, 12.0, gap_deg=70))
    assert cuff.piece_class == "cuff", cuff.piece_class
    assert J.spec_from_features(bangle)["piece_type"] == J.spec_from_features(cuff)["piece_type"] == "bracelet"
    assert J.spec_from_features(tension)["piece_type"] == "ring"
    assert J.geometry_features(solitaire()).piece_class == "ring"
    assert J.geometry_features(pendant()).piece_class == "other"
    # in arbitrary units (AI output) the ring/bangle split cannot use millimetres: the bore ratio decides
    assert J.geometry_features(posed(c_band(8.65, 10.4, 3.0, gap_deg=40), 2, scale=0.05)).is_ring


def test_spec_vetoes_without_vision():
    # #87: these pairs scored 0.80-0.94 on geometry and MATCH on spec before the vetoes
    prong = {"piece_type": "ring", "stone_count": 1, "stone_pattern": "single", "setting_types": ["prong"],
             "openwork": False, "techniques": [], "shank_style": "shank.plain"}
    bezel = {**prong, "setting_types": ["bezel"]}
    shoulders = {**prong, "stone_count": 25, "setting_types": ["pave", "prong"]}
    assert J.compare_spec(bezel, prong).verdict != J.MATCH
    assert J.compare_spec(shoulders, prong).verdict != J.MATCH
    assert J.compare_spec({**prong, "stone_count": 4, "stone_pattern": "row"},
                          {**prong, "stone_count": 3, "stone_pattern": "row"}).verdict != J.MATCH  # a 4- vs 3-stone bar
    assert J.compare_spec({**prong, "techniques": ["engraving.groove"]}, prong).verdict != J.MATCH
    relief = {**prong, "techniques": ["setting.bezel_tube"]}
    assert J.compare_spec({**relief, "techniques": ["relief.figurative", "setting.bezel_tube"]}, relief).verdict \
        != J.MATCH  # synth C0305 vs C0289: one technique of two shared
    assert J.compare_spec({**prong, "shank_style": "shank.tapered"}, prong).scores["shank_style"] == 0.0
    assert J.compare_spec(dict(prong), prong).verdict == J.MATCH
    geo = J.FeatureMatch(J.MATCH, 0.9, {"silhouette": 0.9})
    spec_p = J.compare_spec(bezel, prong)
    assert J.judge_design_match(geometry=geo, spec=spec_p).verdict == J.PARTIAL  # was MATCH: geometry outvoted spec
    assert J.judge_design_match(geometry=geo, spec=J.compare_spec(dict(prong), prong)).verdict == J.MATCH


def plate_with_seats(n=6, d=2.0, shape="round", pitch=4.0):
    """A flat 0.8 mm link with n seat openings cut through (round, square or a 2:1 baguette slot), as a laid-flat
    cast part."""
    import manifold3d as m3d
    w = pitch * n + 2
    plate = m3d.Manifold.cube([w, pitch + 2, 0.8], center=True)
    for i in range(n):
        x = -w / 2 + 1 + pitch / 2 + i * pitch
        cut = (m3d.Manifold.cylinder(2, d / 2, d / 2, 48, center=True) if shape == "round"
               else m3d.Manifold.cube([d, d / 2 if shape == "slot" else d, 2], center=True))
        plate = plate - cut.translate([x, 0, 0])
    mm = plate.to_mesh()
    return trimesh.Trimesh(np.asarray(mm.vert_properties)[:, :3], np.asarray(mm.tri_verts), process=False)


def test_part_layout_and_seats():
    links = []
    for i in range(5):  # 5 equal links laid out in a row, 3 mm apart
        lk = plate_with_seats(3, 2.0, "square")
        lk.apply_translation([i * 17.0, 0, 0])
        links.append(lk)
    piece = trimesh.util.concatenate(links)
    pts, _ = J.sample_surface(piece, 1_500_000)
    lay = J.part_layout(pts[::5])
    assert lay.n_parts == 5 and lay.laid_flat, lay.to_json()
    assert len(lay.types) == 1 and lay.types[0]["count"] == 5, lay.types
    c, vt = J._pca_frame(pts[::5])
    strip, closes = J.part_closeups((pts[::5] - c) @ vt.T, np.tile([0.0, 0.0, 1.0], (len(lay.labels), 1)), lay, 192)
    assert strip.size == (3 * 144, 144) and [cap for cap, _ in closes] == ["PART A  x5"], (strip.size, closes)
    seats = J.seat_layout(pts)
    assert seats["applicable"] and seats["count"] == 15, seats
    assert max(seats["shapes"], key=seats["shapes"].get) == "square", seats
    good = J.compare_seats(seats, [{"shape": "princess", "count": 15}])
    assert good.verdict == J.MATCH, good
    assert J.compare_seats(seats, [{"shape": "marquise", "count": 40}]).verdict == J.DIFFERENT
    assert J.compare_seats(seats, [{"shape": "round", "count": 15}]).verdict == J.PARTIAL
    ring_pts, _ = J.sample_surface(solitaire(), 200_000)
    assert J.part_layout(ring_pts).n_parts == 1 and not J.seat_layout(ring_pts)["applicable"]
    assert J.compare_seats(J.seat_layout(ring_pts), [{"shape": "round", "count": 1}]) is None
    assert J.compare_seats(seats, []) is None  # no stones read: openwork openings are not seats
    assert J.compare_seats(seats, [{"shape": "mixed", "count": 40}]).verdict == J.PARTIAL  # shape unknown
    # #96: a laid-flat vision MATCH needs geometry to agree
    flat = J.parse_judgment(jd(parts=[{"part": "link", **{k: 4 for k in J.RUBRIC_CRITERIA}}]))
    assert J.rubric_verdict(flat) == J.MATCH
    alone = J.judge_design_match(vision=flat)
    assert alone.verdict == J.PARTIAL and alone.signals["rules"], alone
    assert J.judge_design_match(vision=flat, seats=good).verdict == J.MATCH
    bad = J.compare_seats(seats, [{"shape": "marquise", "count": 40}])
    assert J.judge_design_match(vision=flat, seats=bad).verdict == J.PARTIAL
    assert J.judge_design_match(vision=J.parse_judgment(jd()), laid_flat=True).verdict == J.PARTIAL
    assert J.judge_design_match(vision=J.parse_judgment(jd())).verdict == J.MATCH  # one-piece: unchanged


def test_part_types_need_the_same_shape():
    """#96: links of one size but a different stone shape are different part types (glbr0013 lays out rows of
    round, heart, emerald, pear and oval links of one size), and the strip shows real, different parts."""
    links = []
    for i, shape in enumerate(["round", "round", "slot", "round", "slot"]):
        lk = plate_with_seats(3, 3.0, shape)
        lk.apply_translation([i * 17.0, 0, 0])
        links.append(lk)
    pts, _ = J.sample_surface(trimesh.util.concatenate(links), 1_000_000)
    lay = J.part_layout(pts)
    assert lay.n_parts == 5 and sorted(t["count"] for t in lay.types) == [2, 3], lay.to_json()
    c, vt = J._pca_frame(pts)
    q = (pts - c) @ vt.T
    strip, closes = J.part_closeups(q, np.tile([0.0, 0.0, 1.0], (len(q), 1)), lay, 192)
    assert sorted(cap for cap, _ in closes) == ["PART A  x2", "PART B  x3"], closes  # slots carry more surface
    a = J._top_mask(q[lay.labels == lay.types[0]["members"][0]])
    b = J._top_mask(q[lay.labels == lay.types[1]["members"][0]])
    assert J._mask_agreement(a, a[::-1, ::-1]) == 1.0 and J._mask_agreement(a, b) < J.PART_SHAPE_MIN
    tiles = np.asarray(strip).reshape(144, 3, 144, 3)
    assert not np.array_equal(tiles[:, 0], tiles[:, 1])  # real copies, sampled separately, not one tile pasted
    # a long part (a ladder of 8 seats, 8.5:1) also gets a zoomed, tilted detail of one end; the 3-seat links do not
    ladders = []
    for i in range(3):
        lk = plate_with_seats(8, 2.0, "square")
        lk.apply_translation([0, i * 12.0, 0])
        ladders.append(lk)
    lp, _ = J.sample_surface(trimesh.util.concatenate(ladders), 600_000)
    lay2 = J.part_layout(lp)
    c2, vt2 = J._pca_frame(lp)
    caps = [cap for cap, _ in J.part_closeups((lp - c2) @ vt2.T, np.tile([0.0, 0.0, 1.0], (len(lp), 1)), lay2, 192)[1]]
    assert caps == ["PART A  x3", "PART A  detail: one end, tilted 45"], caps


def pave_band(n_seats=12, id_mm=17.3, width=4.0, thick=1.8, seat_d=1.3, hole_d=0.6, beads=True):
    """A ring band with a pavé field over the top: n_seats cups (cone to a through-hole) in two staggered rows,
    with a bead between neighbours; n_seats=0 leaves the bumps only (pavé as image-to-3D makes it)."""
    import manifold3d as m3d
    r_out = id_mm / 2 + thick
    band = (m3d.Manifold.cylinder(width, r_out, r_out, 192, center=True)
            - m3d.Manifold.cylinder(width + 1, id_mm / 2, id_mm / 2, 192, center=True))
    pitch = (seat_d + 0.15) / r_out
    rows = n_seats // 2 or 6
    for i in range(rows):
        for j, z in enumerate((-0.8, 0.8)):
            a = math.pi / 2 + (i - rows / 2 + 0.25 * (1 if j else -1)) * pitch
            c, s = math.cos(a), math.sin(a)
            rot = [math.degrees(math.atan2(s, c)) - 90]  # cutter axis along the radius
            if n_seats:
                cup = m3d.Manifold.cylinder(0.6, hole_d / 2, seat_d / 2, 32).translate([0, 0, -0.6])
                hole = m3d.Manifold.cylinder(thick + 1, hole_d / 2, hole_d / 2, 16).translate([0, 0, -thick - 0.6])
                cutter = (cup + hole).rotate([-90, 0, 0]).rotate([0, 0, rot[0]])
                band = band - cutter.translate([r_out * c, r_out * s, z])
            if beads:
                b = m3d.Manifold.sphere(0.3, 16).translate([(r_out + 0.05) * math.cos(a + pitch / 2),
                                                             (r_out + 0.05) * math.sin(a + pitch / 2), z * 0.0])
                band = band + b
    mm = band.to_mesh()
    return trimesh.Trimesh(np.asarray(mm.vert_properties)[:, :3], np.asarray(mm.tri_verts), process=False)


def test_pave_seats_on_rings_and_curved_pieces():
    """#78 item 2: seats on a ring are counted from the radial height field; bumps without seats are not seats; a
    model far short of the read pavé count caps a vision MATCH at PARTIAL."""
    seated = pave_band(12)
    pts, _ = J.sample_surface(seated, J.SEAT_POINTS)
    lay = J.pave_seat_layout(pts)
    assert lay["applicable"] and lay["field"] == "ring" and 12 <= lay["count"] <= 14, lay
    bumps = J.pave_seat_layout(J.sample_surface(pave_band(0), J.SEAT_POINTS)[0])
    assert bumps["count"] <= 1, bumps
    plain = J.pave_seat_layout(J.sample_surface(solitaire(), 400_000)[0])
    assert plain["count"] <= 1, plain
    read = [{"shape": "round", "count": 1, "setting": "prong"}, {"shape": "round", "count": 12, "setting": "pave"}]
    assert J.compare_pave_seats(lay, read).verdict == J.MATCH
    assert J.compare_pave_seats({**lay, "count": 30}, read).verdict == J.MATCH  # more pits never veto
    assert J.compare_pave_seats({**lay, "count": 7}, read).verdict == J.PARTIAL
    missing = J.compare_pave_seats(bumps, read)
    assert missing.verdict == J.DIFFERENT, missing
    assert J.compare_pave_seats(lay, read[:1]) is None  # a solitaire: nothing to check
    assert J.compare_pave_seats(lay, [{"count": 5, "setting": "pave"}]) is None  # under PAVE_SEAT_MIN_READ
    assert J.compare_pave_seats(lay, [{"count": 12, "setting": "prong"}]) is None  # prong heads are not cut seats
    # a flat bar of 6 seats seen from whichever ±PCA side shows them (its face normal is not the smallest extent)
    bar = plate_with_seats(6, 1.6, pitch=2.2)
    bar.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    blay = J.pave_seat_layout(J.sample_surface(bar, 600_000)[0])
    assert blay["applicable"] and blay["count"] == 6 and blay["field"].startswith(("pca", "world")), blay
    # the same bar facing an arbitrary way, counted along its own facing (pave_seat_count_along, #223)
    tilt = trimesh.transformations.rotation_matrix(0.9, [1, 1, 0])
    bar2 = plate_with_seats(6, 1.6, pitch=2.2)
    bar2.apply_transform(tilt)
    face = tilt[:3, :3] @ [0, 0, 1.0]
    assert J.pave_seat_count_along(J.sample_surface(bar2, 600_000)[0], face) == 6
    assert J.pave_seat_count_along(J.sample_surface(pave_band(0), 400_000)[0], [0, 1.0, 0]) <= 1  # bumps: none
    # the judge: a vision MATCH with the pavé seats missing is PARTIAL; with them present it stays MATCH
    v = J.parse_judgment(jd())
    assert J.judge_design_match(vision=v, pave_seats=J.compare_pave_seats(lay, read)).verdict == J.MATCH
    capped = J.judge_design_match(vision=v, pave_seats=missing)
    assert capped.verdict == J.PARTIAL and "a feature signal is DIFFERENT" in capped.signals["rules"], capped
    assert J.judge_design_match(pave_seats=missing).verdict == J.DIFFERENT  # without vision: the weakest signal


def test_rubric_v3_gates():
    assert J.RUBRIC_VERSION == 3
    for phrase in ("legibility", "signature", "signature_elements", "PART close-ups", "cropped to one"):
        assert phrase.lower() in J.RUBRIC.lower(), phrase
    sch = J.RUBRIC_JSON_SCHEMA
    assert {"legibility", "signature", "signature_elements"} <= set(sch["required"])
    assert J.rubric_verdict(J.parse_judgment(jd(legibility=4, signature=4))) == J.MATCH
    illegible = J.parse_judgment(jd(silhouette=4, motif=3, details=2, legibility=1))  # CB13: 3.5 weighted
    assert illegible.weighted >= J.RUBRIC_MATCH and J.rubric_verdict(illegible) == J.PARTIAL
    assert J.rubric_verdict(J.parse_judgment(jd(signature=2))) == J.PARTIAL
    # two deviations at once (motif one element off AND a detail missing) is PARTIAL; either alone stays MATCH
    two = jd(silhouette=3, motif=3, stone_layout=4, proportions=3, details=2)  # rg180 vs rg188, 3.10
    assert J.parse_judgment(two).weighted >= J.RUBRIC_MATCH and J.rubric_verdict(J.parse_judgment(two)) == J.PARTIAL
    assert J.rubric_verdict(J.parse_judgment(jd(silhouette=3, motif=4, proportions=3, details=2))) == J.MATCH
    assert J.rubric_verdict(J.parse_judgment(jd(silhouette=3, motif=3, proportions=3, details=3))) == J.MATCH
    assert J.parse_judgment(jd()).gates == {}  # v1-v2 recordings carry no gates and keep their verdicts
    try:
        J.parse_judgment(jd(legibility=6))
        raise AssertionError("accepted an invalid gate score")
    except ValueError:
        pass


def studio_render(size=800, cx=0.5, cy=0.5, r=0.25):
    """A catalogue-like synthetic render: clean white background and a bright, crisply shaded rose-gold ring
    with polished highlights (the designers' studio look)."""
    yy, xx = np.mgrid[0:size, 0:size] / size
    d = np.hypot(xx - cx, yy - cy)
    ring = (d > r * 0.72) & (d < r)
    img = np.ones((size, size, 3))
    facets = np.floor(np.arctan2(yy - cy, xx - cx) * 12) % 3  # faceted bands give crisp internal edges
    tone = 0.62 + 0.14 * facets
    tone = np.where(np.abs(d - r * 0.86) < r * 0.03, 0.97, tone)  # a polished highlight line
    base = np.array([0.98, 0.80, 0.72])
    img[ring] = np.clip(tone[ring, None] * base / 0.85, 0, 1)
    return Image.fromarray((img * 255).astype(np.uint8))


def test_render_quality():
    good = studio_render()
    q = J.judge_render_quality(good)
    assert q.verdict == "catalogue", q
    bad = {
        "blur": good.filter(ImageFilter.GaussianBlur(8)),
        "dark": Image.fromarray((np.asarray(good) * 0.3).astype(np.uint8)),
        "tiny": studio_render(r=0.04),
        "cut_off": studio_render(cx=0.95),
        "cluttered": Image.fromarray(np.where(np.asarray(studio_render(r=0.25)) == 255,
                                              (np.random.default_rng(0).random((800, 800, 3)) * 255).astype(np.uint8),
                                              np.asarray(good))),
    }
    for name, im in bad.items():
        q = J.judge_render_quality(im)
        assert q.verdict == "reject", (name, q.metrics)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
    print("all judge checks passed")
