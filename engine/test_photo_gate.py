"""Self-check for photo_gate.py on synthetic photos (offline: the classical mask, no model download).

usage: cd engine && uv run python test_photo_gate.py
"""
import os
import tempfile

import numpy as np
from PIL import Image
from scipy import ndimage

os.environ["JEWELRY_MODELS"] = tempfile.mkdtemp()  # empty: never download a model here
import photo_gate as G  # noqa: E402

H, W = 900, 1200
M = "classical"


def ring_mask(cy=480, cx=600, r0=150, r1=200):
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.hypot(yy - cy, xx - cx)
    return ((r > r0) & (r < r1)) | (np.hypot(yy - (cy - r1 - 10), xx - cx) < 70)


def metal(shape, freq=23.0):
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]]
    shade = 0.55 + 0.35 * np.sin(xx / freq) * np.cos(yy / (freq * 1.35))
    return np.stack([0.95 * shade + 0.05, 0.75 * shade + 0.03, 0.30 * shade], 2).astype(np.float32)


def photo(mask, freq=23.0):
    rgb = np.full((H, W, 3), 0.88, np.float32)
    rgb = np.where(mask[..., None], metal(mask.shape, freq), rgb)
    return rgb


def img(rgb):
    return Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")


def gate(rgb, **kw):
    return G.check(img(rgb), method=M, **kw)


def expect_fail(r, reason, label):
    assert not r.ok and reason in r.reasons, (label, r.reasons, {c.name: c.value for c in r.checks})
    assert G.REQUESTS[reason] in r.requests, label


# 1. blur_sigma recovers a known edge blur (step edge, σ 1–5 px)
yy, xx = np.mgrid[0:256, 0:256]
step = (xx > 128).astype(np.float32)
region = np.abs(xx - 128) < 40
for s0 in (1.0, 2.0, 3.0, 5.0):
    est = G.blur_sigma(ndimage.gaussian_filter(step, s0), region)
    assert abs(est - s0) < 0.25 * s0 + 0.15, (s0, est)
assert G.blur_sigma(ndimage.gaussian_filter(step, 2.0) * 0.2, region) - G.blur_sigma(ndimage.gaussian_filter(step, 2.0), region) < 1e-6  # contrast-free

m = ring_mask()
clean = photo(m)

# 2. a clean photo passes, and returns its preprocessed image for the job
r = gate(clean)
assert r.ok, (r.reasons, {c.name: c.value for c in r.checks})
assert r.pre is not None and r.pre.image.mode == "RGBA" and r.requests == []

# 3. design complexity never fails: very fine, dense detail (filigree-like texture) and openwork
yy, xx = np.mgrid[0:H, 0:W]
lattice = m & ~(((xx // 9) % 3 == 0) & ((yy // 9) % 3 == 0))
r = gate(photo(lattice, freq=2.5))
assert r.ok, ("complex", r.reasons, {c.name: c.value for c in r.checks})

# 4. too few pixels on the piece
small = np.asarray(img(clean).resize((W // 6, H // 6), Image.BILINEAR), np.float32) / 255
expect_fail(G.check(img(small), method=M), "resolution", "downscaled")

# 5. blurred
expect_fail(gate(ndimage.gaussian_filter(clean, (9, 9, 0))), "sharpness", "blurred")

# 6. exposure
expect_fail(gate(clean * 0.07), "exposure_dark", "dark")
bright = np.where(m[..., None], np.clip(clean * 3.0 + 0.3, 0, 1), clean)
expect_fail(gate(bright), "exposure_bright", "blown out")

# 7. cut off by the frame: the ring sits half outside the right edge
expect_fail(gate(photo(ring_mask(cx=1150))), "framing", "cropped")
# ...but a pendant whose thin chain leaves the frame is whole
pend = (np.hypot(yy - 600, xx - 600) < 160) | ((np.abs(xx - 600) < 4) & (yy < 600))
r = gate(photo(pend))
assert r.ok, ("chain off frame", r.reasons, {c.name: c.value for c in r.checks})
assert {c.name: c.value for c in r.checks}["framing_cut"] < 1.5
# ...and a lariat cut through its drop: the long oblique chain keeps the edge share and the run small, but the
# frame cuts a body several strokes thick (calibration run 2's one miss, 12-10013P)
d = np.abs((yy - 40) * 1150 - (xx - 40) * 560) / np.hypot(1150, 560)
lariat = ((d < 5) & (xx >= 40) & (xx <= 1190)) | (np.hypot(yy - 600, xx - 1190) < 34)
r = gate(photo(lariat))
v = {c.name: c.value for c in r.checks}
assert v["framing_run"] <= G.MAX_EDGE_RUN and v["framing"] <= G.MAX_EDGE_TOUCH, v
expect_fail(r, "framing", "lariat cut through its drop")
assert v["framing_cut"] > 2.5, v

# 8. a hand over the piece: smooth skin, gently shaded
hand = ((yy - 520) / 230.0) ** 2 + ((xx - 600) / 330.0) ** 2 < 1
skin = np.stack([0.86 - 0.05 * (yy - 520) / 230, 0.66 - 0.05 * (yy - 520) / 230, 0.55 - 0.04 * (yy - 520) / 230], 2)
expect_fail(gate(np.where(hand[..., None], skin, clean).astype(np.float32)), "visibility", "hand")

# 9. several items: six separate pieces in one photo
many = np.zeros((H, W), bool)
for cy in (220, 660):
    for cx in (220, 600, 980):
        many |= np.hypot(yy - cy, xx - cx) < 110
expect_fail(gate(photo(many)), "single", "six items")
# ...but a pair (two copies, e.g. earrings) passes
pair = (np.hypot(yy - 450, xx - 380) < 140) | (np.hypot(yy - 450, xx - 820) < 140)
assert gate(photo(pair)).ok

# 10. the view reading: distinct items, occlusion, worn but fully visible
expect_fail(gate(clean, view={"distinct_items": 2}), "single", "reading: two designs")
expect_fail(gate(clean, view={"occluded_fraction": 0.4}), "visibility", "reading: occluded")
assert gate(clean, view={"photo_kind": "lifestyle", "occluded_fraction": 0.1, "copies": 1}).ok  # worn is fine

# 11. no piece at all
r = G.check(img(np.full((H, W, 3), 0.88, np.float32)), method=M)
assert not r.ok and r.reasons == ["no_piece"]

# 12. several photos: a bad first photo does not decline the job; the good one becomes the primary
d = tempfile.mkdtemp()
pb, pg, pg2 = (os.path.join(d, f) for f in ("blur.png", "good.png", "side.png"))
img(ndimage.gaussian_filter(clean, (9, 9, 0))).save(pb)
img(clean).save(pg)
img(photo(ring_mask(cx=560, cy=500))).save(pg2)
mg = G.check_many([pb, pg], method=M)
assert mg.ok and mg.primary == 1 and mg.extra_views == [] and mg.requests == []
mg = G.check_many([pb], method=M)
assert not mg.ok and G.REQUESTS["sharpness"] in mg.requests
# hidden key sides: one photo is not enough, a second passing view fixes it (Tripo multi-view)
mg = G.check_many([pg], views=[{"hidden_key_sides": ["back"]}], method=M)
assert not mg.ok and G.REQUESTS["visibility"] in mg.requests
mg = G.check_many([pg, pg2], views=[{"hidden_key_sides": ["back"]}, None], method=M)
assert mg.ok and sorted([mg.primary] + mg.extra_views) == [0, 1], mg.to_json()["primary"]
assert isinstance(mg.to_json()["results"][0]["checks"], list)

# 9. which parts of a piece a photo can show (founder, #115): a part must be 8 resolved px across and 3 edge widths.
# It warns, it never declines: no sharpness measure parts the two soft Met 15.95.33 snapshots from good photos.
# A picture as a camera takes one: detail at every scale, the lens's blur over piece and background alike, grain. A
# drawn picture, with hard edges and no grain, loses too little to show that it was enlarged. The piece is 480 px long
rng = np.random.default_rng(0)
freq = np.hypot(np.fft.fftfreq(H)[:, None], np.fft.rfftfreq(W)[None, :])
freq[0, 0] = 1
tex = np.fft.irfft2(np.fft.rfft2(rng.normal(size=(H, W))) / freq, s=(H, W))
tex = 0.6 + 0.15 * (tex - tex.mean()) / tex.std()
taken = np.where(m[..., None], tex[..., None] * np.array([0.95, 0.75, 0.30]), 0.88)
sharp = img(ndimage.gaussian_filter(taken, (0.7, 0.7, 0)) + rng.normal(0, 0.01, (H, W, 1)))
parts = {"stone": 3.0, "bead": 0.5, "engraved line": 0.1}


def unseen(photo, **kw):
    return " ".join(G.unseen_parts(photo, 20.0, parts, method=M, **kw))  # 24 px per mm


said = unseen(sharp)
assert "engraved line" in said and "bead" not in said and "stone" not in said, said
assert "without flash" in said, "the line asks for the photo again"
soft = img(ndimage.gaussian_filter(taken, (3, 3, 0)) + rng.normal(0, 0.01, (H, W, 1)))
assert "bead" in unseen(soft) and "stone" not in unseen(soft), unseen(soft)
for k in (2, 3):
    assert "engraved line" in unseen(sharp.resize((W * k, H * k), Image.BICUBIC)), f"enlarged {k} times shows no more"
assert G.check(soft, method=M).ok == G.check(sharp, method=M).ok, "a part that does not show declines nothing"

print("photo_gate self-check OK")
