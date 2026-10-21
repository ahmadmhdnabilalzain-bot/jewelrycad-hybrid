"""Self-check for preprocess.py on synthetic photos with a known mask (offline, no model download).

usage: cd engine && uv run python test_preprocess.py
"""
import os
import tempfile

import numpy as np
from PIL import Image

os.environ["JEWELRY_MODELS"] = tempfile.mkdtemp()  # empty: "auto" must fall back to classical offline
import preprocess as P  # noqa: E402

H, W = 900, 1200


def ring_mask():
    """A ring seen from the front: a band (annulus, open bore) with a round head on top, off-centre."""
    yy, xx = np.mgrid[0:H, 0:W]
    cy, cx = 520, 700
    r = np.hypot(yy - cy, xx - cx)
    band = (r > 150) & (r < 200)
    head = np.hypot(yy - 330, xx - cx) < 70
    return band | head


def metal(mask):
    """Gold-ish metal with highlights and shading, so it is not a flat colour."""
    yy, xx = np.mgrid[0:H, 0:W]
    shade = 0.55 + 0.35 * np.sin(xx / 23.0) * np.cos(yy / 31.0)
    rgb = np.stack([0.95 * shade + 0.05, 0.75 * shade + 0.03, 0.30 * shade], 2)
    return np.where(mask[..., None], rgb, 0).astype(np.float32)


def studio_rgba():
    """Designer-style RGBA render: opaque piece + a translucent floor reflection and contact shadow below it."""
    m = ring_mask()
    yy, xx = np.mgrid[0:H, 0:W]
    reflection = np.zeros((H, W), np.float32)
    flipped = m[::-1][np.clip(np.arange(H) - (2 * 720 - H), 0, H - 1)]  # mirror of the piece under y=720
    reflection[720:] = 0.45 * flipped[720:] * np.exp(-(yy[720:] - 720) / 120.0)
    shadow = 0.85 * np.exp(-(((yy - 725) / 12.0) ** 2 + ((xx - 700) / 160.0) ** 2))  # 0.75-0.9 at contact
    alpha = np.maximum(np.maximum(reflection, shadow), m.astype(np.float32))
    rgb = metal(m) + (~m)[..., None] * 0.6
    return Image.fromarray((np.dstack([rgb, alpha]) * 255).astype(np.uint8), "RGBA"), m


def flat_photo():
    """Opaque photo: piece on a light-grey vignetted backdrop with a soft grey drop shadow."""
    m = ring_mask()
    yy, xx = np.mgrid[0:H, 0:W]
    bg = 0.90 - 0.08 * (((yy - H / 2) / H) ** 2 + ((xx - W / 2) / W) ** 2)
    shadow = 1 - 0.25 * np.exp(-(((yy - 740) / 25.0) ** 2 + ((xx - 720) / 200.0) ** 2))
    rgb = np.repeat((bg * shadow)[..., None], 3, 2) * np.array([1.0, 1.0, 1.01])
    rgb = np.where(m[..., None], metal(m), rgb)
    return Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8), "RGB"), m


def check_square(r, mask_true):
    w, h = r.image.size
    assert w == h, r.image.size
    ys, xs = np.nonzero(mask_true)
    side = max(np.ptp(ys), np.ptp(xs)) + 1
    assert abs(w - side * (1 + 2 * 0.08)) <= 0.02 * w, (w, side)  # original resolution kept, 8% margin each side
    a = np.asarray(r.image.convert("RGBA"))[..., 3] > 127
    ys2, xs2 = np.nonzero(a)
    cy, cx = (ys2.min() + ys2.max()) / 2, (xs2.min() + xs2.max()) / 2
    assert abs(cy - w / 2) < 3 and abs(cx - w / 2) < 3, (cy, cx, w)  # centred
    assert a[0].sum() == a[-1].sum() == a[:, 0].sum() == a[:, -1].sum() == 0  # nothing touches the frame


def test_alpha_halo():
    im, m = studio_rgba()
    rgb, alpha = P.load(im)
    assert alpha is not None
    halo = (alpha > 0.02) & ~m
    assert halo.sum() > 0.5 * m.sum()  # the test image really has a big floor halo
    r = P.preprocess(im)  # auto → alpha
    assert r.info["method"] == "alpha", r.info
    iou = P.iou(r.mask, m)
    leak = P.halo_leak(r.mask, alpha)
    assert iou > 0.99, iou
    assert leak < 0.005, leak
    check_square(r, m)
    # the bore of the ring stays open (it is not a pinhole)
    a = np.asarray(r.image)[..., 3]
    assert a[a.shape[0] * 2 // 3, a.shape[1] // 2] == 0
    print(f"alpha halo: IoU {iou:.4f}, halo leak {leak:.4f}, out {r.image.size}")


def test_classical_shadow():
    im, m = flat_photo()
    r = P.preprocess(im, method="auto", download=False)  # no model in the empty cache → classical
    assert r.info["method"] == "classical", r.info
    iou = P.iou(r.mask, m)
    assert iou > 0.95, iou
    shadow_zone = np.zeros_like(m)
    shadow_zone[715:780, 520:920] = True
    shadow_zone &= ~m
    kept = (r.mask & shadow_zone).sum() / shadow_zone.sum()
    assert kept < 0.05, kept  # only a rim of 1-2 px next to the piece (edge gradient) survives
    check_square(r, m)
    print(f"classical: IoU {iou:.4f}, shadow kept {kept:.4f}")


def test_white_background_and_debris():
    im, m = flat_photo()
    arr = np.asarray(im).copy()
    arr[60:66, 60:66] = 30  # dust speck far from the piece
    r = P.preprocess(Image.fromarray(arr), method="classical", background="white", margin=0.1)
    assert r.image.mode == "RGB"
    assert not r.mask[60:66, 60:66].any()
    px = np.asarray(r.image)
    assert (px[:5, :5] == 255).all()  # pure white outside the piece
    print("white background + debris removal: ok")


def test_clean_mask_keeps_bore():
    m = ring_mask()
    noisy = m.copy()
    noisy[520, 525] = False  # a pinhole in the band → filled
    out = P.clean_mask(noisy.astype(np.float32))
    assert out[520, 525] and not out[520, 700]  # pinhole filled, bore kept open
    print("clean_mask: pinhole filled, bore open")


def three_views():
    """A catalogue layout (pavedome, #228): three separate views of one ring. The upper one looks straight through
    the bore (the most pixels, but a hole); the lower-left side view is the largest view without a see-through hole.
    Returns (all views, the lower-left view)."""
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.hypot(yy - 260, xx - 600)
    front = (r > 145) & (r < 190)
    left = ((yy - 680) / 80.0) ** 2 + ((xx - 300) / 160.0) ** 2 < 1
    right = ((yy - 680) / 80.0) ** 2 + ((xx - 900) / 140.0) ** 2 < 1
    return front | left | right, left


def test_one_copy():
    m, keep = three_views()
    im = Image.fromarray((np.dstack([metal(m), m.astype(np.float32)]) * 255).astype(np.uint8), "RGBA")
    every = P.preprocess(im)  # default: the whole photo, as before
    assert "copies" not in every.info and P.iou(every.mask, m) > 0.99, every.info
    r = P.preprocess(im, copies=3)
    assert r.info["copies"]["found"] == 3 and r.info["copies"]["expected"] == 3, r.info
    assert P.iou(r.mask, keep) > 0.99, P.iou(r.mask, keep)  # the side view, not the see-through front view
    check_square(r, keep)  # cropped, squared and centred on that one view
    # a loose bit next to the kept view stays with it; the other views go
    arr = np.asarray(im).copy()
    arr[548:597, 280:330] = [200, 160, 60, 255]  # a loose part (a drop) just above the side view
    r2 = P.preprocess(Image.fromarray(arr), copies=3)
    assert r2.mask[548:597, 280:330].all() and not r2.mask[:, 700:].any() and not r2.mask[:450].any()
    # copies that touch (one component) are not split here; the mesh side splits them (parts.split_copies)
    pair = m.copy()
    pair[660:700, 300:900] = True
    pair[400:700, 590:610] = True  # every view touches the next
    one, info = P.one_copy(pair)
    assert info["found"] == 1 and info["kept_xyxy"] is None and (one == pair).all(), info
    print(f"one copy: 3 views -> the side view, out {r.image.size}")


if __name__ == "__main__":
    test_alpha_halo()
    test_classical_shadow()
    test_white_background_and_debris()
    test_clean_mask_keeps_bore()
    test_one_copy()
    print("preprocess: all checks passed")
