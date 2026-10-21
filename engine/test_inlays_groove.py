"""Self-check for the closed-groove fit in engine/inlays.py (issue #69, CB13: an enamel groove framing a signet).

A synthetic photo with a known answer: a gold oval signet face, tilted (an ellipse in the image), framed by a
black groove 10 px wide. Like CB13's photo, the groove shows in three arcs (glare breaks it twice), the
polished shoulders carry two dark mirror reflections outside the frame, and the table carries dark engraved
strokes inside it. From the photo + DesignSpec alone:
- the groove is ONE region, an ellipse within 3 px of the planted centre line, covering ≥ 90 % of the planted
  groove (glare gaps bridged) and ≤ 1.5 × its area
- the shoulder reflections are not cells; the engraved strokes are not cells when the piece is engraved
- a reading that names no groove keeps the old per-blob behaviour (no loop is invented)
Run: uv run python engine/test_inlays_groove.py"""
import math

import numpy as np

import inlays

H = W = 600
CTR = np.array([330.0, 300.0])
AX = (110.0, 170.0)   # semi-axes of the groove's centre line
TILT = math.radians(12)
GOLD, BLACK = (0.86, 0.70, 0.46), (0.05, 0.04, 0.04)


def ellipse_r(xx, yy, ax=AX):
    """Normalised radius of the tilted ellipse at each pixel (1 on the curve)."""
    c, s = math.cos(TILT), math.sin(TILT)
    dx, dy = xx - CTR[0], yy - CTR[1]
    u, v = dx * c + dy * s, -dx * s + dy * c
    return np.sqrt((u / ax[0]) ** 2 + (v / ax[1]) ** 2)


def photo():
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    rgb = np.ones((H, W, 3))
    piece = (ellipse_r(xx, yy, (AX[0] + 60, AX[1] + 60)) < 1) | \
        ((np.abs(yy - 360) < 70) & (xx > 40) & (xx < 300))            # face + a shoulder/shank to the left
    rgb[piece] = GOLD
    # the groove: centre line ± 5 px
    c, s = math.cos(TILT), math.sin(TILT)
    dx, dy = xx - CTR[0], yy - CTR[1]
    u, v = dx * c + dy * s, -dx * s + dy * c
    ang = np.degrees(np.arctan2(v / AX[1], u / AX[0])) % 360
    t = np.linspace(0, 2 * np.pi, 4000)
    cu = np.c_[AX[0] * np.cos(t), AX[1] * np.sin(t)]
    from scipy.spatial import cKDTree
    d, _ = cKDTree(cu).query(np.c_[u.ravel(), v.ravel()])
    groove = (d.reshape(H, W) <= 5) & piece
    glare = ((ang > 340) | (ang < 15)) | ((ang > 150) & (ang < 175))  # two gaps (≈ 17 % of the loop)
    rgb[groove & ~glare] = BLACK
    # shoulder mirror reflections: two long dark streaks outside the frame
    rgb[(np.abs(yy - 330) < 9) & (xx > 60) & (xx < 250)] = BLACK
    rgb[(np.abs(yy - 0.8 * xx - 210) < 7) & (xx > 70) & (xx < 190)] = BLACK
    # engraved strokes on the table (letters): short dark bars inside the frame
    for x0, y0 in [(290, 240), (330, 250), (300, 330), (350, 360), (320, 400)]:
        rgb[y0:y0 + 6, x0:x0 + 26] = BLACK
    return rgb, piece, groove


SPEC = {"piece": {"category": "ring", "type": "ring.signet"}, "head": {"style": "head.signet_table"},
        "techniques": ["engraving.hand", "enamel.champleve"], "stones": [],
        "notes": "Oval signet: an engraved table framed by a black enamel groove."}


def main():
    rgb, piece, groove = photo()
    regs = inlays.detect(rgb, piece, SPEC)
    print([(r.kind, r.shape, int(r.area_px)) for r in regs])
    assert len(regs) == 1 and regs[0].shape == "groove", regs
    band = regs[0].mask
    cover = (band & groove).sum() / groove.sum()
    print(f"groove cover {cover:.3f}, area ratio {band.sum() / groove.sum():.2f}")
    assert cover >= 0.9 and band.sum() <= 1.5 * groove.sum()
    # the fitted centre line is the planted one
    loop = inlays.fit_loop([b for b in inlays._blobs(inlays.colour_classes(rgb, piece)["black"], "black")],
                           piece, float(max(np.ptp(np.nonzero(piece)[0]), np.ptp(np.nonzero(piece)[1])) + 1))
    assert loop is not None
    pts = inlays.ellipse_points(loop["centre"], loop["axes"], loop["dirs"], 720)
    off = np.abs(ellipse_r(pts[:, 0], pts[:, 1]) - 1) * min(AX)
    print(f"centre line max off {off.max():.2f} px, width {loop['width_px']:.1f} px, cover {loop['cover']:.2f}")
    assert off.max() <= 3.0 and 7 <= loop["width_px"] <= 14
    # not engraved: a dark panel inside the frame stays a cell; the shoulders still do not
    spec2 = {**SPEC, "techniques": ["enamel.champleve"]}
    rgb2 = rgb.copy()
    rgb2[270:330, 300:350] = BLACK   # a 50×60 panel in the field
    regs2 = inlays.detect(rgb2, piece, spec2)
    kinds = sorted(r.shape for r in regs2)
    print("not engraved:", [(r.shape, int(r.area_px)) for r in regs2])
    assert kinds.count("groove") == 1 and len(regs2) >= 2
    assert all(inlays.in_loop(loop, np.array([r.centre_px]))[0] for r in regs2)
    # a reading without a groove: no loop is invented
    spec3 = {**SPEC, "head": {"style": "head.figural"}, "notes": "Black enamel stripes."}
    regs3 = inlays.detect(rgb, piece, spec3)
    assert all(r.shape != "groove" for r in regs3) and len(regs3) >= 2
    print("test_inlays_groove: ok")


if __name__ == "__main__":
    main()
