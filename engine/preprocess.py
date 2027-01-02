"""Photo preprocessing before image-to-3D: background, floor shadow and reflection removal, crop, square pad.

Phase 0 found that the photo background leaks into Tripo meshes: the reflective studio floor of H2/H3/H5
became a flat sheet fused to the piece (analysis/PHASE0_RESULTS.md). The cause, measured here: the
designers' studio renders are RGBA, and their alpha channel carries a translucent floor reflection and
contact shadow around the piece (alpha 0.02–0.75 over 10–40% of the frame). This module gives the
image-to-3D engine only the piece.

usage:
    import preprocess as P
    r = P.preprocess("photo.png")            # method "auto", transparent background, 8% margin
    r.image.save("clean.png")                # RGBA (or RGB on white with background="white")
    uv run python engine/preprocess.py photo.png out.png [--method birefnet] [--background white]

Mask methods (compared in analysis/PHASE0B_RESULTS.md §1):
- "alpha":     the image's own alpha, with the translucent floor halo cut away (studio renders)
- "classical": distance from a smooth background model fitted to the border, plus shadow suppression
- "u2net", "isnet", "birefnet-lite", "birefnet": open segmentation models (rembg's ONNX exports, MIT /
  Apache-2.0 weights) on CPU through onnxruntime. Downloaded once, pinned by SHA-256.
- "auto":      "alpha" when the image has a meaningful alpha channel, else "birefnet" (the best model in
  the comparison), else "classical" when the model can't be loaded.

No paid API. The original resolution is kept: masks are computed at model resolution and upsampled; the
crop is taken from the full-resolution photo.
"""
from __future__ import annotations

import hashlib
import os
import sys
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from scipy import ndimage

# ---------------------------------------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------------------------------------

ALPHA_MEANINGFUL = 0.01  # share of pixels with alpha < 0.5 needed to treat alpha as a matte


SOLID_ALPHA = 250  # alpha from here is the piece itself; a glow or a shadow laid round it stays under (129 to 249)
SOFT_EDGE = 500  # the long side over this: how far (px, at least 2) a soft edge reaches out from the solid piece
HOLE_FILLED = 0.95  # share of an enclosed opening over half alpha for it to be a stone, not glow round a hole's rim


def without_glow(im: Image.Image) -> Image.Image:
    """A transparent picture with the glow and shadow round the piece taken out of its alpha: they counted as metal, and
    every size read off the outline came out too big. Kept: what is solid, the soft edge beside it, and all that the
    solid piece closes round and the picture fills (a stone a matting tool left half transparent). A see-through stone that reaches the outline
    loses what lies outside the metal. A picture that is nowhere solid has nothing to tell by and stays as it is."""
    if "A" not in im.getbands() and "transparency" not in im.info:
        return im
    rgba = np.array(im.convert("RGBA"))
    alpha = rgba[..., 3]
    solid = alpha >= SOLID_ALPHA
    if not solid.any() or (alpha < 128).mean() <= ALPHA_MEANINGFUL:
        return im
    reach = max(2, round(max(alpha.shape) / SOFT_EDGE))
    keep = ndimage.binary_dilation(solid, iterations=reach)
    holes, n = ndimage.label(ndimage.binary_fill_holes(solid) & ~solid)
    if n:  # a stone fills its opening; a finger hole with glow round its rim is mostly empty
        filled = ndimage.mean(alpha > 128, holes, np.arange(1, n + 1))
        keep |= np.isin(holes, 1 + np.nonzero(filled >= HOLE_FILLED)[0])
    soft = (alpha >= 128) & ~keep  # what a reader takes for the piece; fainter is nobody's outline
    if not soft.any():
        return im
    rgba[..., 3][soft] = 0
    out = Image.fromarray(rgba, "RGBA")
    out.info = {k: v for k, v in im.info.items() if k != "transparency"}
    return out


def open_photo(photo) -> Image.Image:
    """A photo (path or image) turned upright by its EXIF tag, loaded. Every reader of a customer's photo opens it
    here: a phone stores the picture as the sensor saw it and only notes how to turn it. A picture file also loses the
    glow round its piece (`without_glow`); an image already open is taken as it is (a crop has its own edges)."""
    if isinstance(photo, Image.Image):
        return ImageOps.exif_transpose(photo)
    with Image.open(photo) as im:
        return without_glow(ImageOps.exif_transpose(im))


def load(path_or_img) -> tuple[np.ndarray, np.ndarray | None]:
    """(RGB float [0,1] HxWx3 at full resolution, alpha float HxW or None). EXIF rotation applied.
    RGB under transparent pixels is kept as stored (not composited), so models can be run on any background."""
    im = open_photo(path_or_img)
    alpha = None
    if im.mode in ("RGBA", "LA", "P", "PA"):
        im = im.convert("RGBA")
        a = np.asarray(im)[..., 3] / 255.0
        if (a < 0.5).mean() > ALPHA_MEANINGFUL:
            alpha = a
    return np.asarray(im.convert("RGB"), np.float32) / 255.0, alpha


def composite(rgb: np.ndarray, alpha: np.ndarray, background=(1.0, 1.0, 1.0)) -> np.ndarray:
    bg = np.broadcast_to(np.asarray(background, np.float32), rgb.shape)
    return rgb * alpha[..., None] + bg * (1 - alpha[..., None])


# ---------------------------------------------------------------------------------------------------------
# Mask methods. Each returns a soft matte in [0, 1] at the input resolution.
# ---------------------------------------------------------------------------------------------------------

# Studio renders: the piece is fully opaque (alpha exactly 1.0); the floor reflection stays below 0.75 and the
# contact shadow where the piece touches the floor reaches 0.75-0.9 (H3).
ALPHA_CORE = 0.97
EDGE_BAND_PX = 1  # anti-aliased edge kept around the opaque core, in pixels at 2600 px (scaled with size)


def alpha_matte(alpha: np.ndarray) -> np.ndarray:
    """Cut the translucent floor halo out of a studio render's alpha. The piece is the opaque core
    (alpha ≥ ALPHA_CORE); its anti-aliased edge is the thin band around the core, where alpha keeps its value.
    Everything else (reflection, contact shadow, glow) goes to 0."""
    core = alpha >= ALPHA_CORE
    band = max(1, round(EDGE_BAND_PX * max(alpha.shape) / 2600))
    near = ndimage.binary_dilation(core, iterations=band)
    return np.where(core, 1.0, np.where(near, alpha, 0.0)).astype(np.float32)


def _border(h: int, w: int) -> np.ndarray:
    b = max(2, min(h, w) // 40)
    m = np.zeros((h, w), bool)
    m[:b], m[-b:], m[:, :b], m[:, -b:] = True, True, True, True
    return m


def _background_model(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Quadratic per-channel background fitted to the border (handles gradients and vignetting), plus the
    border mask. Same model as judge.object_mask."""
    h, w = rgb.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    yy, xx = yy / h - 0.5, xx / w - 0.5
    A = np.stack([np.ones(h * w), xx.ravel(), yy.ravel(), xx.ravel() ** 2, yy.ravel() ** 2, (xx * yy).ravel()], 1)
    border = _border(h, w)
    Ab = A[border.ravel()]
    bgm = np.empty((h * w, 3), np.float32)
    for c in range(3):
        coef, *_ = np.linalg.lstsq(Ab, rgb[..., c].ravel()[border.ravel()], rcond=None)
        bgm[:, c] = A @ coef
    return bgm.reshape(h, w, 3), border


def classical_matte(rgb: np.ndarray, work: int = 1024) -> np.ndarray:
    """Background model from the border, then:
    - foreground = colour distance above a threshold set from the border's own spread
    - shadow suppression: pixels that are a darker copy of the background (same chromaticity, luminance
      ratio 0.35–0.97) and smooth (no metal highlights or edges) are floor shadow, not piece
    - reflections that are dimmer copies of the piece are not separable classically; models handle them."""
    H, W = rgb.shape[:2]
    s = min(1.0, work / max(H, W))
    small = _resize(rgb, s) if s < 1 else rgb
    bgm, border = _background_model(small)
    d = np.linalg.norm(small - bgm, axis=2)
    thr = max(0.08, 2.5 * float(np.quantile(d[border], 0.95)))
    fg = d > thr
    lum = small.mean(2) + 1e-4
    blum = bgm.mean(2) + 1e-4
    ratio = lum / blum
    chroma = np.linalg.norm(small / lum[..., None] - bgm / blum[..., None], axis=2)
    gy, gx = np.gradient(ndimage.gaussian_filter(lum, 1.0))
    grad = ndimage.maximum_filter(np.hypot(gx, gy), 5)
    shadow = (ratio > 0.35) & (ratio < 0.97) & (chroma < 0.06) & (grad < 0.03)
    fg &= ~shadow
    fg = ndimage.binary_opening(fg, iterations=1)
    m = _resize(fg.astype(np.float32), 1 / s, (W, H)) if s < 1 else fg.astype(np.float32)
    return m


def _resize(a: np.ndarray, s: float, size: tuple[int, int] | None = None) -> np.ndarray:
    """Resize a float HxW or HxWxC array by s (or to size=(W, H)) with PIL, channel by channel."""
    h, w = a.shape[:2]
    size = size or (max(1, round(w * s)), max(1, round(h * s)))
    if a.ndim == 2:
        return np.asarray(Image.fromarray(a.astype(np.float32), "F").resize(size, Image.BILINEAR))
    return np.stack([np.asarray(Image.fromarray(a[..., c].astype(np.float32), "F").resize(size, Image.BILINEAR))
                     for c in range(a.shape[2])], 2)


# rembg's ONNX exports (https://github.com/danielgatis/rembg, release v0.0.0). Weights: U²-Net Apache-2.0,
# IS-Net (DIS) Apache-2.0, BiRefNet MIT.
MODEL_URL = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/"
MODELS = {  # name: (file, input size, mean, std, output activation, sha256)
    "u2net": ("u2net.onnx", 320, (0.485, 0.456, 0.406), (0.229, 0.224, 0.225), "minmax",
              "8d10d2f3bb75ae3b6d527c77944fc5e7dcd94b29809d47a739a7a728a912b491"),
    "isnet": ("isnet-general-use.onnx", 1024, (0.5, 0.5, 0.5), (1.0, 1.0, 1.0), "minmax",
              "60920e99c45464f2ba57bee2ad08c919a52bbf852739e96947fbb4358c0d964a"),
    "birefnet-lite": ("BiRefNet-general-bb_swin_v1_tiny-epoch_232.onnx", 1024, (0.485, 0.456, 0.406),
                      (0.229, 0.224, 0.225), "sigmoid",
                      "5600024376f572a557870a5eb0afb1e5961636bef4e1e22132025467d0f03333"),
    "birefnet": ("BiRefNet-general-epoch_244.onnx", 1024, (0.485, 0.456, 0.406), (0.229, 0.224, 0.225),
                 "sigmoid", "58f621f00f5d756097615970a88a791584600dcf7c45b18a0a6267535a1ebd3c"),
}
_SESSIONS: dict = {}


def model_dir() -> Path:
    return Path(os.environ.get("JEWELRY_MODELS", Path.home() / ".cache" / "jewelrycad" / "models"))


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def model_path(name: str, download: bool = True) -> Path:
    fn, *_, sha = MODELS[name]
    p = model_dir() / fn
    if not p.exists():
        if not download:
            raise FileNotFoundError(p)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".part")
        print(f"downloading {fn} ...", file=sys.stderr)
        urllib.request.urlretrieve(MODEL_URL + fn, tmp)
        if _sha256(tmp) != sha:
            tmp.unlink()
            raise RuntimeError(f"{fn}: SHA-256 mismatch")
        tmp.rename(p)
    return p


def release_models():
    """Drop the loaded matting models (about 1 GB of weights each): the CAD steps need the memory."""
    _SESSIONS.clear()


def model_matte(rgb: np.ndarray, name: str, download: bool = True) -> np.ndarray:
    """Soft matte from an open segmentation model on CPU. The model sees the whole frame resized to its
    input size; the matte is resized back to full resolution."""
    import onnxruntime as ort
    fn, size, mean, std, act, _ = MODELS[name]
    if name not in _SESSIONS:
        so = ort.SessionOptions()
        so.enable_cpu_mem_arena = False  # BiRefNet peaks near 14 GB with the arena; runners have 16 GB
        so.enable_mem_pattern = False
        _SESSIONS[name] = ort.InferenceSession(str(model_path(name, download)), so, providers=["CPUExecutionProvider"])
    sess = _SESSIONS[name]
    H, W = rgb.shape[:2]
    x = _resize(rgb, 0, (size, size))
    if act == "minmax":  # rembg's U²-Net/IS-Net preprocessing: scale by the image maximum first
        x = x / max(float(x.max()), 1e-6)
    x = (x - np.asarray(mean, np.float32)) / np.asarray(std, np.float32)
    x = x.transpose(2, 0, 1)[None].astype(np.float32)
    y = sess.run(None, {sess.get_inputs()[0].name: x})[0][0, 0]
    if act == "sigmoid":
        y = 1 / (1 + np.exp(-y))
    y = (y - y.min()) / max(float(y.max() - y.min()), 1e-6)
    return np.clip(_resize(y.astype(np.float32), 0, (W, H)), 0, 1)


# ---------------------------------------------------------------------------------------------------------
# Mask clean-up, crop and pad
# ---------------------------------------------------------------------------------------------------------

KEEP_COMPONENT = 0.05  # components smaller than this share of the largest are dropped (dust, watermark)
FILL_HOLE = 0.002  # holes smaller than this share of the object bbox are filled (pinholes, not ring bores)


def clean_mask(matte: np.ndarray, thr: float = 0.5) -> np.ndarray:
    """Binary piece mask from a soft matte: threshold, drop small components and specks far from the piece,
    fill pinholes. Ring bores and openwork stay open."""
    m = matte >= thr
    lab, k = ndimage.label(m)
    if k == 0:
        return m
    sizes = ndimage.sum(m, lab, range(1, k + 1))
    keep = np.nonzero(sizes >= KEEP_COMPONENT * sizes.max())[0] + 1
    m = np.isin(lab, keep)
    ys, xs = np.nonzero(m)
    bbox_area = (np.ptp(ys) + 1) * (np.ptp(xs) + 1)
    holes = ndimage.binary_fill_holes(m) & ~m
    hl, hk = ndimage.label(holes)
    if hk:
        hs = ndimage.sum(holes, hl, range(1, hk + 1))
        m |= np.isin(hl, np.nonzero(hs < FILL_HOLE * bbox_area)[0] + 1)
    return m


STONE_HUE = 0.2  # between the colour balance of the backdrop in 150 openings (0.08 and less, in deep shadow too) and of a
# clear stone a model took for one (0.34): 70 museum photos, analysis/PHASE0B_RESULTS.md


def fill_stones(mask: np.ndarray, rgb: np.ndarray) -> np.ndarray:
    """The mask with those enclosed holes filled that do not show the backdrop: a clear or smoky stone in its setting
    looks like a dim piece of backdrop to a matting model. Light or dark, a backdrop keeps its colour balance, a stone over
    metal has another. A grey stone on a grey backdrop has nothing to tell by and stays a hole."""
    holes, k = ndimage.label(ndimage.binary_fill_holes(mask) & ~mask)
    ground = ~ndimage.binary_dilation(ndimage.binary_fill_holes(mask), iterations=8)
    if not k or not ground.any():
        return mask

    def balance(pixels):
        c = np.median(pixels, 0)
        return c / (c.mean() + 1e-4)
    plain, out = balance(rgb[ground]), mask.copy()
    for i, box in enumerate(ndimage.find_objects(holes), 1):
        hole = holes[box] == i
        inside = ndimage.binary_erosion(np.pad(hole, 1), iterations=max(1, round(hole.sum() ** 0.5 / 20)))[1:-1, 1:-1]
        if np.linalg.norm(balance(rgb[box][inside if inside.any() else hole]) - plain) > STONE_HUE:
            out[box] |= hole
    return out


COPY_AREA_RATIO = 0.45  # parts.find_copies: components are copies when the smaller has >= 45 % of the larger's area
COPY_PAD = 0.03  # loose bits (a drop, a stone) reaching this share of the kept copy's size beyond its box stay with it


def one_copy(mask: np.ndarray) -> tuple[np.ndarray, dict]:
    """The photo shows several copies of the piece (several views of one ring, a pair of earrings: DesignSpec
    view.copies). Image-to-3D models every copy it sees, fused (pavedome: three views became three interlocked
    rings, launch gate #228), so only ONE copy goes on, plus the small bits next to it. The kept copy is the one with
    the most object pixels less its see-through pixels (holes it encloses): a view straight through a ring's bore
    hides the band's depth, and a three-quarter view shows it (pavedome: the front view has the most pixels, the
    three-quarter view wins). Copies that touch in the photo stay as they are (one component); the mesh side splits
    those (parts.split_copies)."""
    lab, k = ndimage.label(mask)
    if k < 2:
        return mask, {"found": int(k), "kept_xyxy": None}
    areas = ndimage.sum(mask, lab, range(1, k + 1))
    big = [i + 1 for i in np.argsort(-areas) if areas[i] >= COPY_AREA_RATIO * areas.max()]
    if len(big) < 2:
        return mask, {"found": 1, "kept_xyxy": None}
    def score(lb):
        c = lab == lb
        return int(c.sum()) - int((ndimage.binary_fill_holes(c) & ~c).sum())
    keep = max(big, key=score)
    ys, xs = np.nonzero(lab == keep)
    x0, y0, x1, y1 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
    p = int(COPY_PAD * max(x1 - x0, y1 - y0)) + 1
    near = np.zeros_like(mask)
    near[max(0, y0 - p):y1 + p, max(0, x0 - p):x1 + p] = True
    loose = set(np.unique(lab[near])) - set(big) - {0}  # whole small components that reach the kept view
    out = np.isin(lab, [keep, *loose])
    return out, {"found": len(big), "kept_xyxy": [int(x0), int(y0), int(x1), int(y1)]}


@dataclass
class Preprocessed:
    image: Image.Image  # square, piece centred, clean background
    mask: np.ndarray  # bool HxW piece mask at the ORIGINAL photo resolution
    info: dict = field(default_factory=dict)


def preprocess(path_or_img, method: str = "auto", margin: float = 0.08, background: str = "transparent",
               min_side: int = 0, max_side: int = 4096, download: bool = True, copies: int = 1) -> Preprocessed:
    """Photo → square, centred piece on a clean background.

    method      mask method (see module docstring)
    margin      free space on each side of the piece, as a share of its larger bbox side
    background  "transparent" (RGBA: the alpha is the clean matte, so the 3D engine's own background
                removal has nothing left to misread) or "white" (RGB on pure white)
    min_side    upscale (Lanczos) when the square is smaller; 0 keeps the original resolution
    max_side    downscale when larger (Tripo accepts up to 4096 px)
    copies      how many copies of the piece the photo shows (DesignSpec view.copies); with >= 2, only ONE copy is
                kept (one_copy), so image-to-3D builds one piece
    """
    rgb, alpha = load(path_or_img)
    used = method
    if method == "auto":
        used = "alpha" if alpha is not None else "birefnet"
    if used == "alpha":
        if alpha is None:
            raise ValueError("method 'alpha' needs an image with a meaningful alpha channel")
        matte = alpha_matte(alpha)
    elif used == "classical":
        src = composite(rgb, alpha) if alpha is not None else rgb
        matte = classical_matte(src)
    else:
        src = composite(rgb, alpha) if alpha is not None else rgb
        try:
            matte = model_matte(src, used, download)
        except Exception as e:  # no network / no onnxruntime: degrade, and say so
            if method != "auto":
                raise
            print(f"preprocess: {used} unavailable ({e!r}); using classical", file=sys.stderr)
            used, matte = "classical", classical_matte(src)
    mask = clean_mask(matte)
    if used != "alpha":  # an alpha channel says itself where the piece is open
        filled = fill_stones(mask, src)
        matte, mask = np.where(filled & ~mask, 1.0, matte), filled
    if not mask.any():
        raise ValueError("no object found")
    kept, full = None, mask
    if copies >= 2:
        mask, kept = one_copy(mask)
        kept["expected"] = int(copies)
    # soft edge: the matte inside a 2-px band around the binary mask, 1 inside, 0 outside
    edge = ndimage.binary_dilation(mask, iterations=2) & ~ndimage.binary_erosion(mask, iterations=2)
    a = np.where(mask, 1.0, 0.0)
    a = np.where(edge, np.clip(matte, 0, 1), a).astype(np.float32)
    a[~ndimage.binary_dilation(mask, iterations=2)] = 0
    # crop + square pad at full resolution
    H, W = mask.shape
    ys, xs = np.nonzero(mask)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    side = round(max(y1 - y0, x1 - x0) * (1 + 2 * margin))
    cy, cx = (y0 + y1) / 2, (x0 + x1) / 2
    top, left = round(cy - side / 2), round(cx - side / 2)
    out_rgb = np.ones((side, side, 3), np.float32)
    out_a = np.zeros((side, side), np.float32)
    sy0, sx0 = max(0, top), max(0, left)
    sy1, sx1 = min(H, top + side), min(W, left + side)
    out_rgb[sy0 - top:sy1 - top, sx0 - left:sx1 - left] = rgb[sy0:sy1, sx0:sx1]
    out_a[sy0 - top:sy1 - top, sx0 - left:sx1 - left] = a[sy0:sy1, sx0:sx1]
    flat = composite(out_rgb, out_a)  # RGB on white; also the colour under transparent pixels (no fringes)
    if background == "white":
        im = Image.fromarray((np.clip(flat, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
    elif background == "transparent":
        im = Image.fromarray((np.clip(np.dstack([flat, out_a]), 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")
    else:
        raise ValueError(f"background {background!r}")
    if min_side and side < min_side:
        im = im.resize((min_side, min_side), Image.LANCZOS)
    elif side > max_side:
        im = im.resize((max_side, max_side), Image.LANCZOS)
    info = {"method": used, "requested": method, "source_size": [W, H], "crop_xyxy": [int(x0), int(y0), int(x1), int(y1)],
            "square_side": int(side), "output_size": list(im.size), "background": background,
            "had_alpha": alpha is not None, "mask_fraction": round(float(mask.mean()), 4),
            "removed_halo_fraction": round(float(((alpha if alpha is not None else matte) > 0.02).mean() - full.mean()), 4)}
    if kept is not None:
        info["copies"] = kept
    return Preprocessed(im, mask, info)


# ---------------------------------------------------------------------------------------------------------
# Comparison helpers (analysis/PHASE0B_RESULTS.md §1)
# ---------------------------------------------------------------------------------------------------------


def iou(a: np.ndarray, b: np.ndarray) -> float:
    return float((a & b).sum() / max(1, (a | b).sum()))


def halo_leak(mask: np.ndarray, alpha: np.ndarray) -> float:
    """Share of the floor-halo zone (translucent alpha that is not the piece) that a mask wrongly keeps."""
    halo = (alpha > 0.02) & ~ndimage.binary_dilation(alpha_matte(alpha) > 0.5, iterations=2)
    return float((mask & halo).sum() / max(1, halo.sum()))


if __name__ == "__main__":
    args = sys.argv[1:]
    opt = {k: args[args.index(k) + 1] for k in ("--method", "--background", "--margin") if k in args}
    pos = [a for i, a in enumerate(args) if not a.startswith("--") and (i == 0 or not args[i - 1].startswith("--"))]
    r = preprocess(pos[0], opt.get("--method", "auto"), float(opt.get("--margin", 0.08)),
                   opt.get("--background", "transparent"))
    r.image.save(pos[1])
    print(r.info)
