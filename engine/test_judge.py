"""Offline self-check for judge.py on synthetic cases (no network, no data files). Run: python test_judge.py"""
import json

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
                    type, text = "text", json.dumps(jd(motif=3, details=2))

                class Resp:
                    stop_reason, content = "end_turn", [Block()]
                return Resp()

    prov = J.AnthropicVisionProvider(client=FakeClient())
    im = Image.new("RGB", (64, 64), "white")
    j = prov.judge([im, im], im)
    req = FakeClient.messages.last
    assert req["model"] == "claude-opus-5-5" and req["system"] == J.RUBRIC
    assert req["output_config"]["format"]["schema"] == J.RUBRIC_JSON_SCHEMA
    assert sum(b["type"] == "image" for b in req["messages"][0]["content"]) == 3
    assert j.scores["motif"] == 3 and J.rubric_verdict(j) == J.MATCH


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
