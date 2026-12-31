"""Photo-quality gate: the ONLY allowed reason to decline a customer photo (FOUNDER_INSTRUCTIONS #50).

The engine designs ANY design, however complex. A photo is declined only when its QUALITY stops the engine from
seeing the piece: too few pixels on the piece, blur, bad exposure, several different items, the piece cut off by
the frame, or the piece hidden (worn and covered, occluded, the key sides out of view). Every fail comes with a
plain-language request to the customer ("please upload a sharper photo"), and a second or third photo can fix it:
`check_many` keeps every passing photo, and the extra views feed the Tripo multi-view route.

Nothing here looks at design complexity: no check counts stones, motifs, edges or detail density.

usage:
    import photo_gate as G
    r = G.check("photo.jpg")                       # GateResult: r.ok, r.requests, r.checks, r.pre (Preprocessed)
    r = G.check("photo.jpg", view=spec["view"])    # with the understanding step's view reading (engine/understand.py)
    m = G.check_many(["front.jpg", "side.jpg"])    # MultiGate: m.ok, m.primary, m.extra_views, m.requests
    uv run python engine/photo_gate.py photo.jpg [more.jpg ...] [--method classical]

Order in the job (engine/job.py, web app): the gate runs first; on pass, `r.pre` is the preprocessed photo for
image-to-3D, so the mask is computed once.

The checks run on the piece mask from engine/preprocess.py, in ORIGINAL photo pixels:
- resolution   piece bbox long side ≥ MIN_LONG_PX and short side ≥ MIN_SHORT_PX
- sharpness    edge blur σ (px, at WORK_PX on the piece's long side) ≤ MAX_BLUR_SIGMA, measured from how much a
               known Gaussian blur lowers the gradient energy in the piece region (contrast-free; see `blur_sigma`)
- exposure     piece pixels clipped to white / crushed to black, and the piece's mean luminance
- single       separate large objects in the mask: a pair of earrings or several views of one piece is fine,
               more than MAX_OBJECTS is a collection; the view reading's distinct_items > 1 fails (vision tells
               views of one piece from different items, pixels can't)
- framing      share of the piece outline running along the photo edge, and the widest single cut by one edge
               relative to the piece's extent along it (the piece is cut off; a chain leaving the frame is not),
               and how thick the piece is where the frame cuts it relative to its typical stroke width (a lariat's
               long chain makes the bbox tall, so a cut through its drops is short on both measures above)
- visibility   smooth skin-coloured area covering the piece (a hand or finger over it), plus the view reading's
               occluded_fraction / hidden_key_sides when the understanding step supplies them. Worn on a body is
               NOT a fail by itself: only when the piece is covered or its key sides don't show.

The view reading is the `view` object of the DesignSpec (engine/understand.py, PR #30). Keys used, all optional:
    copies              copies of the piece shown (pair of earrings = 2, several views = n): never a fail
    distinct_items      different designs in the photo; > 1 fails `single`
    occluded_fraction   0–1, share of the piece hidden by a hand, hair, clothing or another object
    hidden_key_sides    e.g. ["band", "back"]: sides that must be seen to build the piece but are not visible
    photo_kind          studio_render / cad_render / product_photo / lifestyle (worn): informational only

Thresholds are calibrated in analysis/PHOTO_GATE.md (analysis/photo_gate/calibrate.py): every training and holdout
photo must pass; degraded copies (downscaled, blurred, dark, blown out, cropped, synthetic hand, several items)
must fail with the right reason.
"""
from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass, field

import numpy as np
from PIL import Image
from scipy import ndimage

import preprocess as P

# ---------------------------------------------------------------------------------------------------------
# Thresholds (analysis/PHOTO_GATE.md)
# ---------------------------------------------------------------------------------------------------------

MIN_LONG_PX = 240  # piece bbox, longer side, original pixels
MIN_SHORT_PX = 110  # piece bbox, shorter side (a bracelet seen edge-on is long and thin, so this one is lower)
WORK_PX = 512  # sharpness is measured with the piece crop's long side at this size (downscale only)
PROBE_SIGMA = 1.5  # px at WORK_PX: the known blur used to measure the photo's own blur
MAX_BLUR_SIGMA = 2.6  # px at WORK_PX
MAX_CLIP_WHITE = 0.30  # share of piece pixels with two or more channels clipped (real photos ≤ 0.16, blown out ≥ 0.40)
MAX_CLIP_BLACK = 0.45  # share of piece pixels crushed to black
MIN_MEAN_LUM = 0.10
MAX_MEAN_LUM = 0.94
MAX_OBJECTS = 4  # separate large objects without a reading: a pair or 2–4 views of one piece are common;
                 # whether 2–4 objects are views or different items is the view reading's call (distinct_items)
OBJECT_SHARE = 0.15  # an object counts when its area is at least this share of the largest one
MAX_EDGE_TOUCH = 0.04  # share of the piece outline lying on the photo edge
MAX_EDGE_RUN = 0.20  # longest unbroken run on one photo edge / the piece's extent along that edge (a chain
                     # leaving the frame is a thin run; a cut through the piece is a wide one)
MAX_CUT_THICK = 1.8  # piece thickness at the frame / its median stroke width (real photos ≤ 0.81: a chain
                     # leaving the frame ≈ 1 stroke; cut-through drops and bodies ≥ 2.55)
MAX_SKIN_COVER = 0.50  # share of the piece's hull covered by smooth skin
MAX_OCCLUDED = 0.25  # view reading: share of the piece hidden
PART_PX = 8  # a part of the piece must be this many resolved px across, and
PART_EDGES = 3  # this many times the width over which the photo's edges go from dark to light (founder, #115)
HALF_LOSS = 0.14  # a picture that loses under this share of its fine detail at half size holds none at full size
                  # (enlarged or soft). Six Met photos: 0.17-0.37 as taken, 0.06-0.12 enlarged twice

REQUESTS = {
    "resolution": "Please upload a larger or closer photo: the piece is too small in this one to see its details.",
    "sharpness": "Please upload a sharper photo: this one is blurred or out of focus.",
    "exposure_dark": "Please upload a brighter photo: the piece is too dark to see.",
    "exposure_bright": "Please upload a photo with less glare: the piece is washed out by the light.",
    "single": "Please upload a photo that shows only the piece you want (one design, not several items).",
    "framing": "Please upload a photo that shows the whole piece: part of it is cut off by the edge of the photo.",
    "visibility": "Please upload a photo where the piece is not covered (by a hand, hair or clothing), "
                  "or add a side/back view so every side of the piece can be seen.",
    "no_piece": "Please upload a photo of the piece on a plain background: we could not find the piece in this one.",
}


@dataclass
class Check:
    name: str
    ok: bool
    value: float | int | None
    limit: str
    reason: str = ""  # REQUESTS key when it fails


@dataclass
class GateResult:
    ok: bool
    checks: list[Check]
    requests: list[str]  # plain-language requests to the customer, one per failed reason, in check order
    reasons: list[str]  # failed REQUESTS keys
    info: dict = field(default_factory=dict)
    pre: P.Preprocessed | None = None  # the preprocessed photo (reused by the job: one mask per photo)

    def to_json(self) -> dict:
        return {"ok": self.ok, "reasons": self.reasons, "requests": self.requests, "info": self.info,
                "checks": [asdict(c) for c in self.checks]}


# ---------------------------------------------------------------------------------------------------------
# Measurements
# ---------------------------------------------------------------------------------------------------------


def luminance(rgb: np.ndarray) -> np.ndarray:
    return rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)


def _grad_energy(g: np.ndarray, region: np.ndarray) -> float:
    gx = ndimage.sobel(g, 1)
    gy = ndimage.sobel(g, 0)
    return float((gx * gx + gy * gy)[region].sum())


def blur_sigma(gray: np.ndarray, region: np.ndarray, probe: float = PROBE_SIGMA) -> float:
    """Edge blur of an image as a Gaussian σ in pixels. For a step edge blurred by σ0, the gradient energy
    ∫|∇I|² ∝ 1/σ0, so blurring it once more by a known σp lowers the energy by r = √(σ0² + σp²) / σ0, and
    σ0 = σp / √(r² − 1). Contrast cancels in the ratio; the region is the piece and its outline. Noise and
    texture make an image look sharper, never blurrier, so a fail is never caused by detail."""
    e0 = _grad_energy(gray, region)
    e1 = _grad_energy(ndimage.gaussian_filter(gray, probe), region)
    if e0 <= 1e-9 or e1 <= 1e-12:
        return float("inf")
    r = e0 / e1
    return float(probe / np.sqrt(max(r * r - 1.0, 1e-9)))


def resolved_px(gray: np.ndarray, region: np.ndarray) -> float:
    """The piece's long side in pixels that hold detail: halved for as long as halving loses next to
    nothing, so enlarging a picture does not raise it."""
    px = float(max(gray.shape))
    while min(gray.shape) >= 64 and region.any():
        im = Image.fromarray(gray.astype(np.float32), "F")
        lost = []
        for s in (0.5, 0.125):
            small = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
            back = np.asarray(small.resize(im.size, Image.BICUBIC))
            lost.append(float(np.sqrt(((gray - back)[region] ** 2).mean())))
        if lost[0] >= HALF_LOSS * lost[1]:
            break
        half = (im.width // 2, im.height // 2)
        gray = np.asarray(im.resize(half, Image.LANCZOS))
        region = np.asarray(Image.fromarray(region.astype(np.uint8) * 255).resize(half, Image.NEAREST)) > 127
        px /= 2
    return px


def edge_width(gray: np.ndarray, region: np.ndarray) -> float:
    """Pixels from dark to light over an edge on the piece: the median of the sharpest third of its edges."""
    g = ndimage.gaussian_filter(gray.astype(np.float32), 0.5)
    gy, gx = np.gradient(g)
    mag = np.hypot(gx, gy)
    peaks = np.argwhere((mag == ndimage.maximum_filter(mag, 3)) & ndimage.binary_erosion(region, iterations=3)
                        & (mag > 0.02))
    peaks = peaks[:: max(1, len(peaks) // 4000)]
    if not len(peaks):
        return float("inf")
    across = np.stack([gy[tuple(peaks.T)], gx[tuple(peaks.T)]], 1)
    across /= np.linalg.norm(across, axis=1, keepdims=True)
    t = np.arange(-8, 8.1, 0.5)
    at = peaks[:, None, :] + across[:, None, :] * t[None, :, None]
    widths = []
    for p in ndimage.map_coordinates(g, [at[..., 0], at[..., 1]], order=1, mode="nearest"):
        lo = hi = len(t) // 2
        while lo > 0 and p[lo - 1] < p[lo]:
            lo -= 1
        while hi < len(t) - 1 and p[hi + 1] > p[hi]:
            hi += 1
        if p[hi] - p[lo] > 0.12:  # a step, not grain
            widths.append((p[hi] - p[lo]) / (np.diff(p[lo : hi + 1]).max() / 0.5))
    if not widths:
        return float("inf")
    widths.sort()
    return float(np.median(widths[: max(1, len(widths) // 3)]))


def unseen_parts(photo, size_mm: float, parts: dict[str, float], method: str = "auto", download: bool = True) -> list[str]:
    """An open line for each part (name -> width in mm) this photo cannot show on a piece `size_mm` long. No judge
    judges such a part and the customer is asked for a closer photo of it. It declines nothing."""
    rgb, alpha = P.load(photo)
    flat = P.composite(rgb, alpha) if alpha is not None else rgb
    pre = P.preprocess(photo, method=method, download=download)
    x0, y0, x1, y1 = pre.info["crop_xyxy"]
    gray = luminance(flat[y0:y1, x0:x1]).astype(np.float32)
    mask = pre.mask[y0:y1, x0:x1]
    least = max(PART_PX * size_mm / resolved_px(gray, mask),
                PART_EDGES * edge_width(gray, mask) * size_mm / max(gray.shape))
    return [f"{name} ({mm:g} mm) does not show in this photo, the least it shows is {least:.2g} mm: take it again, "
            "closer, in daylight without flash" for name, mm in parts.items() if mm < least]


def skin_mask(rgb: np.ndarray) -> np.ndarray:
    """Smooth skin-coloured pixels: the YCbCr skin box (Chai & Ngan 1999: Cb 77–127, Cr 133–173) on mid
    luminance, AND low local texture. Polished gold sits close to skin in colour, but it carries specular
    highlights and sharp reflections, so the texture test keeps it out."""
    y = luminance(rgb)
    cb = 0.5 - 0.168736 * rgb[..., 0] - 0.331264 * rgb[..., 1] + 0.5 * rgb[..., 2]
    cr = 0.5 + 0.5 * rgb[..., 0] - 0.418688 * rgb[..., 1] - 0.081312 * rgb[..., 2]
    col = (cb > 77 / 255) & (cb < 127 / 255) & (cr > 133 / 255) & (cr < 173 / 255) & (y > 0.2) & (y < 0.92)
    s = max(1.0, max(rgb.shape[:2]) / 400)  # texture scale follows the photo size
    m1 = ndimage.uniform_filter(y, 5 * s)
    m2 = ndimage.uniform_filter(y * y, 5 * s)
    std = np.sqrt(np.clip(m2 - m1 * m1, 0, None))
    sk = col & (std < 0.035)
    return ndimage.binary_opening(sk, iterations=2)


def _objects(mask: np.ndarray) -> list[int]:
    """Areas of the separate large objects, after closing small gaps (a stone and its claws, a split shank)."""
    r = max(2, round(0.02 * max(mask.shape)))
    closed = ndimage.binary_closing(np.pad(mask, r), iterations=r)[r:-r, r:-r] | mask
    lab, k = ndimage.label(closed)
    if k == 0:
        return []
    sizes = sorted(ndimage.sum(closed, lab, range(1, k + 1)), reverse=True)
    return [int(s) for s in sizes if s >= OBJECT_SHARE * sizes[0]]


def _hull(mask: np.ndarray) -> np.ndarray:
    from skimage.morphology import convex_hull_image
    return convex_hull_image(mask)


def _edge_run(mask: np.ndarray) -> float:
    """Longest unbroken run of piece pixels on one photo edge, over the piece's bbox extent along that edge."""
    ys, xs = np.nonzero(mask)
    ext = {0: np.ptp(xs) + 1, 1: np.ptp(ys) + 1}  # top/bottom edges run along x, left/right along y
    best = 0.0
    for line, axis in ((mask[0], 0), (mask[-1], 0), (mask[:, 0], 1), (mask[:, -1], 1)):
        if not line.any():
            continue
        lab, k = ndimage.label(line)
        run = max(ndimage.sum(line, lab, range(1, k + 1)))
        best = max(best, float(run / ext[axis]))
    return best


def _cut_thickness(mask: np.ndarray, work: int = 1024) -> float:
    """Thickness of the piece where the photo edge cuts it, over its median stroke width (both from the distance
    transform; orientation-free, so an oblique chain still reads ≈ 1). The mask is extended past the frame by
    edge replication, so the frame itself is not a boundary: a strand leaving the frame stays a strand, a cut
    body stays as thick as it is. 0 when the piece doesn't touch the edge."""
    if not (mask[0].any() or mask[-1].any() or mask[:, 0].any() or mask[:, -1].any()):
        return 0.0
    from skimage.morphology import skeletonize
    f = max(1, max(mask.shape) // work)
    m = mask[::f, ::f]
    pad = max(8, round(0.1 * max(m.shape)))
    dt = ndimage.distance_transform_edt(np.pad(m, pad, mode="edge"))[pad:-pad, pad:-pad]
    sk = skeletonize(m)
    stroke = float(np.median(dt[sk])) if sk.any() else 1.0
    edge = np.zeros_like(m)
    edge[0] = edge[-1] = edge[:, 0] = edge[:, -1] = True
    on = m & edge
    return float(dt[on].max()) / max(stroke, 1.0) if on.any() else 0.0


def _edge_touch(mask: np.ndarray) -> float:
    ys, xs = np.nonzero(mask)
    perim = 2 * ((np.ptp(ys) + 1) + (np.ptp(xs) + 1))
    on_edge = int(mask[0].sum() + mask[-1].sum() + mask[:, 0].sum() + mask[:, -1].sum())
    return on_edge / perim


# ---------------------------------------------------------------------------------------------------------
# The gate
# ---------------------------------------------------------------------------------------------------------


def check(photo, view: dict | None = None, method: str = "auto", download: bool = True) -> GateResult:
    """Gate one photo (path or PIL image). `view` is the understanding step's view reading (optional)."""
    rgb, alpha = P.load(photo)
    flat = P.composite(rgb, alpha) if alpha is not None else rgb
    H, W = rgb.shape[:2]
    try:
        pre = P.preprocess(photo, method=method, download=download)
    except ValueError:  # no object found
        c = Check("piece_found", False, 0, "a piece in the photo", "no_piece")
        return GateResult(False, [c], [REQUESTS["no_piece"]], ["no_piece"], {"size": [W, H]})
    mask = pre.mask
    x0, y0, x1, y1 = pre.info["crop_xyxy"]
    bw, bh = x1 - x0, y1 - y0
    checks: list[Check] = []

    # resolution
    long_px, short_px = max(bw, bh), min(bw, bh)
    checks.append(Check("resolution", long_px >= MIN_LONG_PX and short_px >= MIN_SHORT_PX, int(long_px),
                        f"piece ≥ {MIN_LONG_PX}×{MIN_SHORT_PX} px (short side {int(short_px)})", "resolution"))

    # sharpness, on the piece crop at WORK_PX (downscale only: a small photo is judged at its own pixels)
    pad = max(4, round(0.04 * long_px))
    cy0, cy1, cx0, cx1 = max(0, y0 - pad), min(H, y1 + pad), max(0, x0 - pad), min(W, x1 + pad)
    crop = luminance(flat[cy0:cy1, cx0:cx1])
    cm = mask[cy0:cy1, cx0:cx1]
    s = min(1.0, WORK_PX / max(crop.shape))
    if s < 1:
        size = (max(1, round(crop.shape[1] * s)), max(1, round(crop.shape[0] * s)))
        crop = np.asarray(Image.fromarray(crop.astype(np.float32), "F").resize(size, Image.BOX))
        cm = np.asarray(Image.fromarray(cm.astype(np.uint8) * 255).resize(size, Image.NEAREST)) > 127
    region = ndimage.binary_dilation(cm, iterations=3)
    sig = blur_sigma(crop.astype(np.float32), region)
    checks.append(Check("sharpness", sig <= MAX_BLUR_SIGMA, round(sig, 3), f"edge blur σ ≤ {MAX_BLUR_SIGMA} px", "sharpness"))

    # exposure, on the piece itself (the eroded mask: no background, no anti-aliased edge)
    inner = ndimage.binary_erosion(mask, iterations=2)
    if inner.sum() < 50:
        inner = mask
    px = flat[inner]
    white = float(((px >= 0.98).sum(1) >= 2).mean())  # two channels clipped: gold blows out to flat yellow, not white
    black = float((px.max(1) <= 0.03).mean())
    lum = float(luminance(px).mean())
    dark = black > MAX_CLIP_BLACK or lum < MIN_MEAN_LUM
    bright = white > MAX_CLIP_WHITE or lum > MAX_MEAN_LUM
    checks.append(Check("exposure_dark", not dark, round(lum, 3),
                        f"mean lum ≥ {MIN_MEAN_LUM}, black ≤ {MAX_CLIP_BLACK} (black {black:.3f})", "exposure_dark"))
    checks.append(Check("exposure_bright", not bright, round(white, 3),
                        f"white ≤ {MAX_CLIP_WHITE}, mean lum ≤ {MAX_MEAN_LUM} (lum {lum:.3f})", "exposure_bright"))

    # single subject
    objs = _objects(mask)
    distinct = int((view or {}).get("distinct_items") or 1)
    checks.append(Check("single", len(objs) <= MAX_OBJECTS and distinct <= 1, len(objs),
                        f"≤ {MAX_OBJECTS} separate objects, distinct_items ≤ 1 (reading {distinct})", "single"))

    # framing
    touch = _edge_touch(mask)
    checks.append(Check("framing", touch <= MAX_EDGE_TOUCH, round(touch, 4), f"outline on photo edge ≤ {MAX_EDGE_TOUCH}", "framing"))
    run = _edge_run(mask)
    checks.append(Check("framing_run", run <= MAX_EDGE_RUN, round(run, 4), f"widest cut by one edge ≤ {MAX_EDGE_RUN}", "framing"))
    cut = _cut_thickness(mask)
    checks.append(Check("framing_cut", cut <= MAX_CUT_THICK, round(cut, 3),
                        f"thickness cut by the frame ≤ {MAX_CUT_THICK} strokes", "framing"))

    # visibility: skin over the piece, plus the view reading
    hull = _hull(mask)
    skin = skin_mask(flat) & hull
    cover = float(skin.sum() / max(1, hull.sum()))
    occl = float((view or {}).get("occluded_fraction") or 0.0)
    hidden = list((view or {}).get("hidden_key_sides") or [])
    checks.append(Check("visibility", cover <= MAX_SKIN_COVER and occl <= MAX_OCCLUDED and not hidden, round(cover, 4),
                        f"skin over piece ≤ {MAX_SKIN_COVER}, occluded ≤ {MAX_OCCLUDED} (reading {occl:.2f}), "
                        f"no hidden key sides ({hidden})", "visibility"))

    reasons = list(dict.fromkeys(c.reason for c in checks if not c.ok))
    info = {"size": [W, H], "crop_xyxy": [int(v) for v in (x0, y0, x1, y1)], "method": pre.info["method"],
            "objects": objs, "view": view or {}}
    return GateResult(not reasons, checks, [REQUESTS[r] for r in reasons], reasons, info, pre)


@dataclass
class MultiGate:
    ok: bool
    primary: int | None  # index of the photo used as the main Tripo input
    extra_views: list[int]  # other passing photos: extra views for Tripo multi-view
    results: list[GateResult]
    requests: list[str]  # only when no photo passes: what to upload next

    def to_json(self) -> dict:
        return {"ok": self.ok, "primary": self.primary, "extra_views": self.extra_views, "requests": self.requests,
                "results": [r.to_json() for r in self.results]}


def check_many(photos, views: list[dict | None] | None = None, method: str = "auto",
               download: bool = True) -> MultiGate:
    """Gate a customer's photos (1–3). The job goes ahead when ANY photo passes: the first passing photo with
    the largest piece is the primary input, the other passing ones are extra views; failing extras are dropped
    without declining the job. When the main photo passes but its view reading lists hidden key sides, a
    second passing photo counts as the fix (the multi-view route sees those sides)."""
    views = list(views or [None] * len(photos))
    results = []
    for ph, v in zip(photos, views):
        # hidden sides are judged over all photos together, below
        v1 = {k: val for k, val in (v or {}).items() if k != "hidden_key_sides"} if v else v
        results.append(check(ph, v1, method, download))
    passing = [i for i, r in enumerate(results) if r.ok]
    hidden = any((v or {}).get("hidden_key_sides") for v in views)
    if passing and hidden and len(passing) < 2:
        i = passing[0]
        sides = sorted({s for v in views for s in ((v or {}).get("hidden_key_sides") or [])})
        c = Check("visibility", False, None, f"hidden key sides {sides} need a second passing view", "visibility")
        results[i] = GateResult(False, results[i].checks + [c], [REQUESTS["visibility"]], ["visibility"],
                                results[i].info, results[i].pre)
        passing = []
    if not passing:
        reasons = []
        for r in results:
            reasons += [x for x in r.reasons if x not in reasons]
        return MultiGate(False, None, [], results, [REQUESTS[x] for x in reasons])
    primary = max(passing, key=lambda i: max(results[i].info["crop_xyxy"][2] - results[i].info["crop_xyxy"][0],
                                              results[i].info["crop_xyxy"][3] - results[i].info["crop_xyxy"][1]))
    return MultiGate(True, primary, [i for i in passing if i != primary], results, [])


if __name__ == "__main__":
    args = sys.argv[1:]
    method = args[args.index("--method") + 1] if "--method" in args else "auto"
    files = [a for i, a in enumerate(args) if not a.startswith("--") and (i == 0 or args[i - 1] != "--method")]
    m = check_many(files, method=method)
    print(json.dumps(m.to_json(), indent=1, ensure_ascii=False))
    sys.exit(0 if m.ok else 1)
