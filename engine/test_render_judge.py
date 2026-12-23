"""Offline self-check of engine/render_judge.py: synthetic studio images, degraded copies, masks, recorded
judgments. Plain asserts; run with `uv run python test_render_judge.py` from engine/."""
import json
import os

import numpy as np
from PIL import Image, ImageFilter

import render_judge as R

HERE = os.path.dirname(os.path.abspath(__file__))
REC = os.path.join(HERE, "..", "analysis", "render_judge", "judgments.json")


def studio(size=1400, seed=0):
    """A synthetic high-key studio render: white background, a shaded gold torus-like band with highlights."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:size, 0:size] / size - 0.5
    r = np.hypot(xx, yy)
    band = (r > 0.17) & (r < 0.27)
    t = (r - 0.22) / 0.05  # -1..1 across the band
    ang = np.arctan2(yy, xx)
    shade = 0.62 + 0.30 * np.cos(ang * 3) * (1 - t ** 2) + 0.25 * np.exp(-((t - 0.4) / 0.15) ** 2)
    shade = np.clip(shade + rng.normal(0, 0.002, shade.shape), 0, 1)
    img = np.ones((size, size, 3))
    gold = np.array([1.0, 0.82, 0.55])
    img[band] = np.clip(shade[band, None] * gold * 1.08, 0, 1)
    return (img * 255).round().astype(np.uint8), band


def test_precheck_clean_and_degraded():
    img, band = studio()
    pc = R.precheck(img)
    assert pc.passed, pc.failures
    assert pc.values["long_side_px"] == 1400

    small = np.asarray(Image.fromarray(img).resize((800, 800)))
    pc = R.precheck(small)
    assert not pc.passed and any("resolution" in f for f in pc.failures)

    blank = np.full_like(img, 255)
    pc = R.precheck(blank)
    assert not pc.passed and any("empty" in f for f in pc.failures)

    rng = np.random.default_rng(1)
    noisy = np.clip(img.astype(float) + rng.normal(0, 18, img.shape), 0, 255).astype(np.uint8)
    pc = R.precheck(noisy)
    assert not pc.passed and any("noise" in f for f in pc.failures), pc.values

    blown = img.copy()
    blown[band] = np.clip(blown[band].astype(float) * 2.2, 0, 255).astype(np.uint8)  # overexposed metal
    pc = R.precheck(blown)
    assert not pc.passed and any("clipped" in f or "empty" in f for f in pc.failures), pc.values


def test_gem_containment():
    metal = np.zeros((200, 200), bool)
    metal[60:140, 60:140] = True
    metal[80:120, 80:120] = False  # the seat opening: a gem sits inside the ring of metal
    gem = np.zeros_like(metal)
    gem[85:115, 85:115] = True
    assert R.gem_containment(gem, metal) == 1.0
    floating = np.zeros_like(metal)
    floating[10:30, 160:180] = True  # a gem off the piece
    assert R.gem_containment(gem | floating, metal) < 0.7
    assert R.gem_containment(np.zeros_like(metal), metal) == 1.0
    crown = np.zeros_like(metal)
    crown[30:62, 85:115] = True  # a crown standing above the claws: outside the silhouette, but held by it
    assert R.gem_containment(crown, metal) == 1.0
    assert abs(R.gem_containment(crown | floating, metal) - 960 / 1360) < 1e-9, "only the floating gem counts against"

    img, band = studio()
    gm = np.zeros(band.shape, bool)
    gm[50:120, 50:120] = True  # far from the band
    pc = R.precheck(img, gem_mask=gm, metal_mask=band)
    assert not pc.passed and any("gem" in f for f in pc.failures)


def j(**kw):
    base = {k: 5 for k in R.RENDER_CRITERIA}
    base.update(verdict="CATALOGUE", reason="", defects=[])
    base.update(kw)
    return R.parse_render_judgment(base, "test")


def test_rubric_verdict_rules():
    assert R.render_rubric_verdict(j()) == R.CATALOGUE
    assert R.render_rubric_verdict(j(gem_realism=None)) == R.CATALOGUE
    assert R.render_rubric_verdict(j(lighting=3)) == R.ACCEPTABLE
    assert R.render_rubric_verdict(j(**{k: 4 for k in R.RENDER_CRITERIA})) == R.ACCEPTABLE  # all 4: mean < 4.3
    assert R.render_rubric_verdict(j(metal_realism=4, lighting=4, framing=4)) == R.CATALOGUE  # mean 4.57
    assert R.render_rubric_verdict(j(artefacts=2)) == R.REJECT
    assert R.render_rubric_verdict(j(framing=1, verdict="CATALOGUE")) == R.REJECT  # rules, not the judge's own call
    for bad in ({"lighting": 6}, {"lighting": 0}, {"verdict": "GOOD"}):
        try:
            j(**bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted {bad}")


def test_judge_render_combination():
    img, _ = studio()
    v = R.judge_render(img, None, ranges={})
    assert v.verdict == R.ACCEPTABLE  # no vision → never catalogue
    v = R.judge_render(img, j(), ranges={})
    assert v.verdict == R.CATALOGUE, v
    v = R.judge_render(img, j(), ranges={"object_luma": (0.99, 1.0)})  # vision says catalogue, metrics don't
    assert v.verdict == R.ACCEPTABLE and v.reasons
    v = R.judge_render(img, j(gem_realism=2, defects=["stones missing"]), ranges={})
    assert v.verdict == R.REJECT and "stones missing" in v.reasons
    small = np.asarray(Image.fromarray(img).resize((900, 900)))
    assert R.judge_render(small, j(), ranges={}).verdict == R.REJECT  # a pre-check failure overrides vision
    blurred = np.asarray(Image.fromarray(img).filter(ImageFilter.GaussianBlur(1)))
    assert R.judge_render(blurred, j(sharpness=3), ranges={}).verdict == R.ACCEPTABLE
    rgba = np.dstack([img, np.full(img.shape[:2], 255, np.uint8)])
    assert R.judge_render(rgba, j(), ranges={}).verdict == R.CATALOGUE


def test_design_verdict():
    C = R.RenderVerdict(R.CATALOGUE, [], {})
    A = R.RenderVerdict(R.ACCEPTABLE, [], {})
    X = R.RenderVerdict(R.REJECT, [], {})
    assert R.design_render_verdict([C, C, C, A]) == R.CATALOGUE
    assert R.design_render_verdict([A, C, C, C]) == R.ACCEPTABLE  # the hero must be catalogue
    assert R.design_render_verdict([C, C, C, X]) == R.CATALOGUE  # the rejected view is simply not offered
    assert R.design_render_verdict([C, C, A, X]) == R.ACCEPTABLE  # 2/4 catalogue < 75 %
    assert R.design_render_verdict([X, X]) == R.REJECT
    assert R.design_render_verdict([]) == R.REJECT


def test_providers():
    rec = R.RecordedRenderProvider({"judgments": {"k1": {**{k: 4 for k in R.RENDER_CRITERIA},
                                                         "gem_realism": None, "verdict": "ACCEPTABLE"}}})
    out = rec.judge_render(None, key="k1")
    assert out.scores["gem_realism"] is None and out.mean == 4.0
    try:
        rec.judge_render(None, key="nope")
    except KeyError:
        pass
    else:
        raise AssertionError("missing key accepted")
    img = Image.fromarray(studio(256)[0])
    req = R.AnthropicRenderProvider().build_request(img, "18k yellow gold", False)
    assert req["system"] == R.RENDER_RUBRIC and "18k yellow gold" in req["messages"][0]["content"][0]["text"]
    assert req["output_config"]["format"]["schema"] is R.RENDER_RUBRIC_JSON_SCHEMA


def test_recorded_calibration():
    """The recorded calibration (analysis/RENDER_JUDGE_CALIBRATION.md) holds: every recorded judgment parses,
    ≥ 95 % of designer positives reach ACCEPTABLE, no degraded negative is rated CATALOGUE."""
    with open(REC, encoding="utf-8") as f:
        data = json.load(f)
    res = data["results"]
    for k, rec in data["judgments"].items():
        R.parse_render_judgment(rec)
    pos = [r for r in res if r["set"] == "positive"]
    neg = [r for r in res if r["set"].startswith("negative")]
    ok = sum(r["verdict"] in (R.CATALOGUE, R.ACCEPTABLE) for r in pos)
    assert ok >= 0.95 * len(pos), (ok, len(pos))
    assert not [r for r in neg if r["verdict"] == R.CATALOGUE]


def test_recorded_calibration_needs_its_record():
    """With the file gone the calibration test used to pass (RJ-10)."""
    global REC
    kept, REC = REC, REC + ".gone"
    try:
        test_recorded_calibration()
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("the calibration passed without its record")
    finally:
        REC = kept


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
