"""Set coloured stones and colour inlays on complex pieces (issue #69): eyes, cabochons, enamel, onyx, lacquer.

Tripo models every stone and every colour region as metal: an emerald eye comes back as a lump or nothing,
black enamel stripes as raised ridges, an onyx link as a flat bar. A designer would cut each one into the
metal. This module does what the designer does, from the DesignSpec and the photo:

1. **Find them in the photo** (`detect`). Inside the object mask, pixels whose colour is not gold are
   classed (black, green, blue, red, …). The DesignSpec says what to look for: each coloured stone group
   (role, shape, count, colour) takes its `count` most compact blobs of its colour; enamel/lacquer techniques
   and black or coloured inlay groups take the remaining regions of their colour as cells.
2. **Put them on the mesh** (`place`). The photo-matched pose (`photo_map.fit_pose`, which starts from
   `judge.canonical_frame` + `judge.silhouette_match`) maps every photo region onto the visible faces of
   the repaired mesh. Each stone gets a frame (centre, outward normal, long axis) and a calibrated size
   (`knowledge/expert/gems_settings/calibrated_sizes.csv`, `seats.snap_stone`); each inlay a set of faces.
   An expected stone the photo does not show (one eye hidden by the pose) is mirrored from its partner when
   the DesignSpec says the figure is mirror-symmetric.
3. **Cut** (`build`), returning `seats.Setting`s that `seats.apply_settings` booleans (bases, cutters,
   retainers, post-cutters, in that order):
   - **Stones**: the AI lump is cut back to the surrounding surface level, then the holder the policy picks
     (`stone_policy.construction_rules`): a bezel cup for cabochons and bezel/collet eyes (wall from the
     policy's `bezel_wall_base`, 1/3 of a cabochon's height inside the bezel: BZ-015), or a shaped seat with
     prongs. Round faceted stones in prongs use `seats.prong_head` itself. Cast in place only when the
     policy says so (never for bezels: CIP-031/037); then the seat is the stone body + 0.03 and is cut after
     the prongs (ST-E04), as seats.py does for round stones.
   - **Inlays**: a recessed cell under each colour region with a flat floor, `cell_depth` below the
     surrounding metal level and walls ≥ `cell_wall` between cells (champlevé numbers from
     `knowledge/expert/design_vocabulary/techniques.yaml`), and small key pits in the floor so the enamel,
     lacquer or the glued onyx plaque is keyed.
4. **Deliver**: gem solids for the 3DM Stones layer (`export.Stone`, cabochon domes included) and the inlay
   fill solids for the 3DM Inlays layer (`export.export_3dm(..., inlays=...)`), with material, area and volume
   for the spec sheet. The cast STL carries metal only.

    regions = detect(rgb, pose.mask, spec)
    plan = place(mesh, pose, regions, spec)
    result = build(mesh, plan, karat=18)
    result.mesh, result.stones, result.inlays, result.report

All dimensions are mm. Numbers name their source; ENGINEERING marks our own, derived from cited numbers.
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
import yaml
from scipy import ndimage
from scipy.spatial import cKDTree

import export
import recommend
import seats
import stone_policy

ROOT = Path(__file__).resolve().parents[1]
KB = ROOT / "knowledge" / "expert"

# --- Rules from the knowledge bases ---------------------------------------------------------------------


@cache
def _techniques() -> dict:
    return yaml.safe_load((KB / "design_vocabulary" / "techniques.yaml").read_text(encoding="utf-8"))


def _tech(name: str) -> dict:
    t = _techniques()
    for group in t.values():
        if isinstance(group, dict) and name in group:
            return group[name]
    raise KeyError(name)


@cache
def inlay_rules() -> dict:
    """Cell depth and wall per inlay material.
    enamel: champlevé, cad_default cell_depth 0.5 (range 0.5–0.7), cell_wall 0.45 (ganoksin.champleve).
    lacquer / cold enamel: laid into the same champlevé cells (ENGINEERING: same numbers, no separate source).
    onyx (a cut stone plaque glued into a cell): 0.8 deep so a ≥ 0.8 plaque sits flush (ENGINEERING; onyx
    plaques are sawn ≥ 0.8), wall = the bezel base wall 0.45 (stone_policy._bezel_walls, BZ-007/009)."""
    ch = _tech("enamel.champleve")
    depth, wall = float(ch["cad_default"]["cell_depth"]), float(ch["cad_default"]["cell_wall"])
    lo, hi = (float(v) for v in ch["dims"]["cell_depth"])
    cl = _tech("enamel.cloisonne")
    return {
        "enamel": {"depth": depth, "depth_range": (lo, hi), "wall": wall,
                   "src": "techniques.yaml enamel.champleve (ganoksin.champleve)"},
        "lacquer": {"depth": depth, "depth_range": (lo, hi), "wall": wall,
                    "src": "techniques.yaml enamel.champleve; ENGINEERING: lacquer uses the enamel cell"},
        "onyx": {"depth": 0.8, "depth_range": (0.8, 1.0), "wall": max(wall, stone_policy._bezel_walls(3.0)[0]),
                 "src": "ENGINEERING: plaque ≥ 0.8 flush; wall = bezel base wall (BZ-007/009)"},
        "cloison_wall": float(cl["cad_default"]["wall_thickness_cast"]),
    }


KEY = {"d": 0.5, "depth": 0.25, "pitch": 1.5}  # ENGINEERING: keying pits for enamel/epoxy/glue in the floor
LUMP_CLEAR = 0.3   # metal above the surrounding level that is cut back around a stone (the AI lump), mm
BEZEL_PROUD = 0.2  # ENGINEERING: the bezel lip stands 0.2 proud of the surrounding sculpt so it can be burnished
BEZEL_EMBED = 0.6  # the bezel cup reaches 0.6 into the metal under the seat (≥ CD-044's 0.15 overlap)
SEGMENT_FLAT = 0.12  # max deviation of a cell segment from its floor plane before it is split, mm
MIN_CELL_AREA = 0.3  # mm²
SIDE_COS = 0.8  # a face ends where its surface tilts > 37° from the cell (a link's rounded side), below the level
SKIM = 0.5  # mm: band around a cell in which the AI's raised inlay is cut back to the surrounding level
CAB_DEPTH = 0.4    # cabochon dome height / width (low cabochon; stone_policy opal depth_pct is 40)

# Colour in the photo → stone type for the policy. Black has no heat-safe stone type in the policy: black
# stones and plaques are onyx (dyed chalcedony; the dye does not survive the flask), always set after casting.
COLOUR_STONE = {"green": "emerald", "blue": "sapphire", "red": "ruby", "pink": "sapphire", "purple": "amethyst",
                "orange": "garnet", "yellow": "sapphire", "black": "onyx"}
ONYX = {"name": "Onyx (black chalcedony)", "sg": 2.6, "cip": "no",
        "why": "dyed black chalcedony: the dye does not survive the flask (ENGINEERING); set after casting"}


def snap_size(shape: str, L: float, W: float) -> tuple[float, float]:
    """Nearest calibrated size of the shape (recommend's table; cabochons: round or oval; a shape without sizes of its
    own: oval); a stone the table does not reach keeps its measured size to 0.1 mm (custom cut)."""
    key = {"cabochon": "oval", "cabochon_round": "round"}.get(shape, shape)
    if shape == "round":  # faceted round: melee table / 0.05 mm (seats)
        d = seats.snap_stone((L + W) / 2)
        return d, d
    table = [(d, d) for d in seats.MELEE_MM] if key == "round" else []
    table += [(le, w) for le, w, _ in recommend.calibrated_table().get(key, recommend.calibrated_table()["oval"])]
    arr = np.array(table, float)
    lo, hi = recommend.SNAP_REACH
    if not lo * arr[:, 1].min() <= W <= hi * arr[:, 1].max():  # figurative eyes are often custom cut
        return round(max(L, 0.8), 1), round(max(W, 0.6), 1)
    i = int(np.argmin(np.hypot(np.log(arr[:, 0] / L), np.log(arr[:, 1] / W))))
    return float(arr[i, 0]), float(arr[i, 1])


# --- 1. Detection in the photo --------------------------------------------------------------------------

def hsv(rgb: np.ndarray) -> np.ndarray:
    mx, mn = rgb.max(-1), rgb.min(-1)
    d = mx - mn
    h = np.zeros_like(mx)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    nz = d > 1e-6
    i = nz & (mx == r)
    h[i] = ((g - b)[i] / d[i]) % 6
    i = nz & (mx == g) & (mx != r)
    h[i] = (b - r)[i] / d[i] + 2
    i = nz & (mx == b) & (mx != r) & (mx != g)
    h[i] = (r - g)[i] / d[i] + 4
    s = np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0)
    return np.stack([h * 60.0, s, mx], -1)


# hue windows in degrees; gold (yellow/rose/white) is 10–65 or unsaturated-bright and is never a class
HUES = {"red": [(335, 360), (0, 8)], "pink": [(300, 335)], "purple": [(260, 300)], "blue": [(185, 260)],
        "green": [(75, 185)]}


def colour_classes(rgb: np.ndarray, mask: np.ndarray) -> dict[str, np.ndarray]:
    """Per-colour masks of the non-gold pixels inside the (eroded) object mask."""
    H = hsv(rgb)
    h, s, v = H[..., 0], H[..., 1], H[..., 2]
    inner = ndimage.binary_erosion(mask, iterations=max(1, round(0.004 * max(mask.shape))))
    # black enamel / onyx: dark and not a warm gold shadow (gold shadows keep a saturated brown)
    vmed = np.median(v[inner]) if inner.any() else 0.5
    # (below V 0.12 the hue and saturation of a JPEG are noise: any colour that dark is black)
    black = inner & (v < min(0.30, 0.55 * vmed)) & ((s < 0.6) | (v < 0.12))
    out = {"black": black}
    for name, wins in HUES.items():
        hm = np.zeros_like(inner)
        for a, b in wins:
            hm |= (h >= a) & (h < b)
        sat = 0.55 if name in ("red", "pink") else 0.28  # rose gold sits at hue 10–25, S ≈ 0.3–0.5
        out[name] = inner & hm & (s > sat) & (v > 0.10)
    for k in out:  # clean speckle: open then close at ~0.3 % of the image; highlights inside a region are filled
        it = max(1, round(0.002 * max(mask.shape)))
        m = ndimage.binary_closing(ndimage.binary_opening(out[k], iterations=1), iterations=it)
        out[k] = ndimage.binary_fill_holes(m) & inner
    return out


def _merged(m: np.ndarray) -> np.ndarray:
    """A set stone's facets and reflections split it into fragments: close at ~0.6 % of the image."""
    it = max(1, round(0.006 * max(m.shape)))
    return ndimage.binary_fill_holes(ndimage.binary_closing(m, iterations=it))


@dataclass(eq=False)
class Region:
    kind: str                  # "stone" | "inlay"
    colour: str
    mask: np.ndarray           # photo pixels
    area_px: float
    centre_px: tuple           # (col, row)
    axes_px: tuple             # (L, W) of the equivalent ellipse
    angle: float               # long axis angle in the image, radians (col, -row)
    compact: float             # area / ellipse area (1 = a filled ellipse)
    group: int | None = None   # index into spec["stones"], None for technique inlays
    role: str = ""
    shape: str = ""
    material: str = ""
    setting: str = ""
    source: str = "photo"      # "photo" or "mirror" (inferred from the partner, #75)
    width_px: float = 0.0      # a groove's measured width in the photo
    why: str = ""              # why a groove fell back to per-piece cells


def _blobs(m: np.ndarray, colour: str) -> list[Region]:
    lab, n = ndimage.label(m)
    out = []
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        sub = lab[sl] == i
        ys, xs = np.nonzero(sub)
        a = float(len(ys))
        if a < 12:
            continue
        ys, xs = ys + sl[0].start, xs + sl[1].start
        c = np.array([xs.mean(), ys.mean()])
        cov = np.cov(np.stack([xs - c[0], -(ys - c[1])])) + np.eye(2) * 0.25
        ev, evec = np.linalg.eigh(cov)
        L, W = 4 * math.sqrt(ev[1]), 4 * math.sqrt(ev[0])
        full = np.zeros(m.shape, bool)
        full[ys, xs] = True
        out.append(Region("", colour, full, a, (float(c[0]), float(c[1])), (L, W),
                          float(math.atan2(evec[1, 1], evec[0, 1])), min(1.0, a / (math.pi / 4 * L * W))))
    return out


# --- closed grooves (CB13: a black enamel groove framing a signet table) -----------------------------------
# A framing groove is one closed band, but the photo shows it in pieces: where the polished rim mirrors the light
# the groove reads gold, and the dark mirror reflections on the shoulders read as black blobs beside it. Cut as
# found, it becomes a row of fragments plus cells on the shoulders. Instead the band's centre line is fitted as
# one ellipse (a circle or oval in perspective) through the long dark arcs, and the cell follows the whole loop.
LOOP_MIN_LEN = 0.25      # an arc that seeds the fit is ≥ 25 % of the piece long (letters and specks are shorter)
LOOP_TOL = 0.008         # centre-line samples within 0.8 % of the piece of the ellipse are on it
LOOP_COVER = 0.6         # ≥ 60 % of the ellipse's perimeter lies on dark pixels (the rest is glare)
LOOP_MIN_AXIS = 0.1      # semi-minor axis ≥ 10 % of the piece: a frame, not a ring-shaped letter
LOOP_TRIALS = 3000


def _conic(q: np.ndarray) -> np.ndarray:
    x, y = q[:, 0], q[:, 1]
    return np.linalg.svd(np.c_[x * x, x * y, y * y, x, y, np.ones_like(x)], full_matrices=False)[2][-1]


def _conic_dist(c: np.ndarray, q: np.ndarray) -> np.ndarray:
    """Sampson (first order geometric) distance of points to a conic."""
    A, B, C, D, E, F = c
    x, y = q[:, 0], q[:, 1]
    f = A * x * x + B * x * y + C * y * y + D * x + E * y + F
    return np.abs(f) / np.maximum(np.hypot(2 * A * x + B * y + D, B * x + 2 * C * y + E), 1e-12)


def _ellipse(c: np.ndarray):
    """(centre, semi-axes, axis directions as columns) of a conic, or None if it is not a real ellipse."""
    A, B, C, D, E, F = c
    if B * B - 4 * A * C >= 0:
        return None
    ctr = np.linalg.solve(np.array([[2 * A, B], [B, 2 * C]]), [-D, -E])
    f0 = F + 0.5 * (D * ctr[0] + E * ctr[1])
    ev, evec = np.linalg.eigh(np.array([[A, B / 2], [B / 2, C]]))
    if np.any(-f0 / ev <= 0):
        return None
    return ctr, np.sqrt(-f0 / ev), evec


def ellipse_points(ctr, ax, evec, n: int = 360) -> np.ndarray:
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return ctr + np.c_[ax[0] * np.cos(t), ax[1] * np.sin(t)] @ evec.T


def fit_loop(dark: list[Region], mask: np.ndarray, extent: float, seed: int = 0) -> dict | None:
    """One closed groove through the long dark arcs, or None. Returns the band's pixel mask (centre line ±
    the measured half width, inside the object), the ellipse (centre, axes, axis directions, in pixels), its
    width and the share of its perimeter the photo shows dark."""
    from skimage.morphology import skeletonize
    arcs = [b for b in dark if b.axes_px[0] >= LOOP_MIN_LEN * extent]
    if not arcs:
        return None
    m = np.zeros(mask.shape, bool)
    for b in arcs:
        m |= b.mask
    ys, xs = np.nonzero(skeletonize(m))
    if len(xs) < 30:
        return None
    pts = np.c_[xs, ys].astype(float)
    mu, s = pts.mean(0), 1.0 / max(np.ptp(pts), 1.0)
    q = (pts - mu) * s
    tol = LOOP_TOL * extent * s
    rng = np.random.default_rng(seed)
    best, inl = 0, None
    for _ in range(LOOP_TRIALS):
        c = _conic(q[rng.choice(len(q), 6, replace=False)])
        if _ellipse(c) is None:
            continue
        ok = _conic_dist(c, q) < tol
        if ok.sum() > best:
            best, inl = int(ok.sum()), ok
    if inl is None or best < 30:
        return None
    e = _ellipse(_conic(q[inl]))
    if e is None:
        return None
    ctr, ax, evec = e[0] / s + mu, e[1] / s, e[2]
    if ax.min() < LOOP_MIN_AXIS * extent:
        return None
    curve = ellipse_points(ctr, ax, evec)
    h, w = mask.shape
    ij = np.round(curve).astype(int)
    inside = (ij[:, 0] >= 0) & (ij[:, 0] < w) & (ij[:, 1] >= 0) & (ij[:, 1] < h)
    if inside.mean() < 1.0 or mask[ij[:, 1], ij[:, 0]].mean() < 0.95:
        return None  # a closed groove lies on the piece
    dist_dark = ndimage.distance_transform_edt(~m)
    cover = float((dist_dark[ij[:, 1], ij[:, 0]] <= LOOP_TOL * extent).mean())
    if cover < LOOP_COVER:
        return None
    # width: twice the distance to the arc's edge at the centre-line samples on the ellipse
    half = ndimage.distance_transform_edt(m)[ys[inl], xs[inl]]
    width = float(max(2.0, 2 * np.median(half)))
    line = np.zeros(mask.shape, bool)
    dense = ellipse_points(ctr, ax, evec, int(4 * np.pi * ax.max()))
    dj = np.round(dense).astype(int)
    line[np.clip(dj[:, 1], 0, h - 1), np.clip(dj[:, 0], 0, w - 1)] = True
    band = (ndimage.distance_transform_edt(~line) <= width / 2) & mask
    return {"band": band, "centre": ctr, "axes": ax, "dirs": evec, "width_px": width, "cover": cover}


LOOP_WORDS = ("groove", "framed by", "border")  # not "frame": readings say "small in the frame"


def wants_loop(spec: dict) -> bool:
    """A closed groove is looked for when the reading names one (a groove or frame around a table or field) or
    the head is a signet table."""
    notes = (spec.get("notes") or "").lower()
    head = ((spec.get("head") or {}).get("style") or "")
    return any(w in notes for w in LOOP_WORDS) or head.startswith("head.signet")


def in_loop(loop: dict, xy: np.ndarray) -> np.ndarray:
    """Whether image points (col, row) lie inside the loop's ellipse (the framed field)."""
    u = (xy - loop["centre"]) @ loop["dirs"]
    return (u[:, 0] / loop["axes"][0]) ** 2 + (u[:, 1] / loop["axes"][1]) ** 2 < 1.0


def stone_groups(spec: dict) -> list[tuple[int, dict]]:
    """The DesignSpec's coloured set stones (eyes, cabochons, coloured accents): not pavé, not colourless."""
    out = []
    for i, g in enumerate(spec.get("stones") or []):
        col = (g.get("colour") or "").lower()
        if g.get("setting") in ("pave",) or col in ("", "colourless", "white", "clear", "none"):
            continue
        if g.get("shape") in ("baguette", "mixed") and col == "black":
            continue  # onyx/lacquer links and plaques: inlay cells, not seats (CB17, CB22)
        out.append((i, g))
    return out


def inlay_materials(spec: dict) -> dict[str, str]:
    """{colour: material} of the inlays the DesignSpec asks for. Enamel techniques take every non-gold colour
    not claimed by a stone; black plaques and links (shape baguette/mixed) are onyx."""
    mats = {}
    tech = spec.get("techniques") or []
    if any(t.startswith("enamel.") for t in tech):
        for c in ("black", "blue", "green", "red", "pink", "purple"):
            mats[c] = "enamel"
    for g in spec.get("stones") or []:
        col = (g.get("colour") or "").lower()
        if g.get("shape") in ("baguette", "mixed") and col == "black":
            mats["black"] = "onyx"
            # links of two materials ("onyx / red lacquer bars", CB17): the other colour named with lacquer
            detail = (g.get("setting_detail") or "").lower()
            for c in ("red", "blue", "green", "pink", "purple"):
                if "lacquer" in detail and c in detail:
                    mats.setdefault(c, "lacquer")
    if any(t in tech for t in ("lacquer", "enamel.cold", "lacquer.inlay")):
        mats.setdefault("black", "lacquer")
    return mats


def stone_colour_relaxed(rgb: np.ndarray, mask: np.ndarray) -> dict[str, np.ndarray]:
    """Weaker colour evidence, used only to complete a stone group the strict classes leave short (#193): a dark
    navy sapphire seen edge-on reads S ≈ 0.2, a black diamond's facets mirror the metal and read V ≈ 0.35."""
    H = hsv(rgb)
    h, s, v = H[..., 0], H[..., 1], H[..., 2]
    inner = ndimage.binary_erosion(mask, iterations=max(1, round(0.004 * max(mask.shape))))
    vmed = np.median(v[inner]) if inner.any() else 0.5
    out = {"black": inner & (v < min(0.45, 0.55 * vmed)) & (s < 0.35)}
    for name, wins in HUES.items():
        hm = np.zeros_like(inner)
        for a, b in wins:
            hm |= (h >= a) & (h < b)
        sat = 0.35 if name in ("red", "pink") else 0.2
        out[name] = inner & hm & (s > sat) & (v > 0.10) & (v < 0.8 * vmed)
    for k in out:
        it = max(1, round(0.002 * max(mask.shape)))
        m = ndimage.binary_closing(ndimage.binary_opening(out[k], iterations=1), iterations=it)
        out[k] = ndimage.binary_fill_holes(m) & inner
    return out


# a set stone seen at up to ~72° from its axis is foreshortened to ≤ 3.5 × as long as wide (with its bezel shadow); a long
# cut (pear, marquise, oval, baguette) adds its own ratio. A longer dark sliver is a facet edge or a reflection.
MAX_ASPECT = {"round": 3.5, "cabochon": 4.0, "pear": 4.5, "marquise": 5.5, "oval": 4.5, "baguette": 8.0,
              "mixed": 8.0}
NOSE_WORDS = ("nose", "snout", "muzzle")
POLISHED = ("onyx", "lacquer")  # inlays cut and polished flush: they take the relaxed colour evidence too (#193)


def _is_nose(g: dict) -> bool:
    return g.get("role") == "nose" or any(w in (g.get("setting_detail") or "").lower() for w in NOSE_WORDS)


def _face_ok(b: Region, eyes: list[Region], extent: float) -> bool:
    """A nose sits with the eyes of its face: below and between a pair (0.3–1.8 eye spacings from their midpoint,
    and not beyond either eye along the eye line), or within a third of the piece of a single eye. The faceted
    pyramids of CB03 cast dark facet shadows all over the body; only the nose is in the face."""
    if not eyes:
        return True
    c = np.array(b.centre_px)
    if len(eyes) == 1:
        return math.dist(b.centre_px, eyes[0].centre_px) <= 0.35 * extent
    a, e = np.array(eyes[0].centre_px), np.array(eyes[1].centre_px)
    s = float(np.linalg.norm(e - a))
    d = c - (a + e) / 2
    return 0.3 <= _face_ratio(b, eyes) <= 1.8 and abs(float(d @ (e - a))) / max(s * s, 1e-6) <= 1.0


def _face_ratio(b: Region, eyes: list[Region]) -> float:
    """Distance from the eyes' midpoint in eye spacings (a nose: ≈ 0.6–1.4 on animal and human faces)."""
    a, e = np.array(eyes[0].centre_px), np.array(eyes[1].centre_px)
    return float(np.linalg.norm(np.array(b.centre_px) - (a + e) / 2) / max(np.linalg.norm(e - a), 1e-6))


def detect(rgb: np.ndarray, mask: np.ndarray, spec: dict, classes: dict | None = None) -> list[Region]:
    """Stones and inlay regions in the photo, as the DesignSpec asks for them."""
    classes = classes or colour_classes(rgb, mask)
    obj = float(mask.sum())
    ys, xs = np.nonzero(mask)
    extent = float(max(np.ptp(ys), np.ptp(xs)) + 1) if len(ys) else float(max(mask.shape))
    blobs = {c: _blobs(m, c) for c, m in classes.items()}
    stone_blobs: dict[tuple, list] = {}
    relaxed = None
    used: set[int] = set()
    taken = np.zeros(mask.shape, bool)
    out: list[Region] = []
    eyes: list[Region] = []
    # a nose is placed relative to the eyes, so it goes last
    groups = sorted(stone_groups(spec), key=lambda t: _is_nose(t[1]))
    for gi, g in groups:
        col = g["colour"].lower()
        col = {"grey": "black"}.get(col, col)
        shape = g.get("shape") or "round"
        n = int(g.get("count") or 1)
        nose = _is_nose(g)

        def candidates(level: str) -> list[Region]:
            nonlocal relaxed
            if (col, level) not in stone_blobs:
                if level == "strict":
                    m = classes.get(col, np.zeros(mask.shape, bool))
                else:
                    relaxed = relaxed if relaxed is not None else stone_colour_relaxed(rgb, mask)
                    m = relaxed.get(col, np.zeros(mask.shape, bool))
                stone_blobs[(col, level)] = _blobs(_merged(m), col)
            cs = [b for b in stone_blobs[(col, level)] if id(b) not in used and not (b.mask & taken).any()]
            # a set stone is compact, not a large part of the piece (≤ 6 % of the object; ≥ 0.01 %) and not a sliver
            cs = [b for b in cs if b.compact > 0.45 and 1e-4 * obj <= b.area_px <= 0.06 * obj
                  and b.axes_px[0] <= MAX_ASPECT.get(shape, 4.5) * max(b.axes_px[1], 1.0)]
            if nose:
                cs = [b for b in cs if _face_ok(b, eyes, extent)]
            return cs

        def choose(cands: list[Region]) -> tuple[list[Region], bool]:
            """The group's pick, and whether it holds a pair that passes the pair test."""
            if nose and len(eyes) == 2:  # the dark spot nearest where a nose sits (≈ 1 eye spacing from them)
                return sorted(cands, key=lambda b: abs(_face_ratio(b, eyes) - 1.0))[:n], False
            rank = sorted(cands, key=lambda b: -b.compact * math.log1p(b.area_px))
            if n < 2:
                return rank[:n], False
            best, pick = None, []  # a pair (eyes): the two most alike in size, then the most compact
            for i in range(len(cands)):
                for j in range(i + 1, len(cands)):
                    a, b = cands[i], cands[j]
                    sim = min(a.area_px, b.area_px) / max(a.area_px, b.area_px)
                    d = math.dist(a.centre_px, b.centre_px)
                    # two eyes of one face: apart by more than their size, closer than a third of the piece
                    if sim < 0.15 or d < 1.5 * math.sqrt(max(a.area_px, b.area_px)) or d > 0.35 * extent:
                        continue
                    sc = sim * (a.compact + b.compact) * math.log1p(a.area_px + b.area_px)
                    if best is None or sc > best:
                        best, pick = sc, [a, b]
            paired = bool(pick)
            if not pick:
                pick = rank[:1]
            return (pick + [b for b in rank if b not in pick])[:n], paired

        strict = candidates("strict")
        pick, _ = choose(strict)
        # the strict colour leaves the group short (a pair with one eye, a nose with no dark spot in the face): try
        # the weaker evidence, keeping what the strict pass found, and take it only if it completes more of the
        # group (a pair only as a pair). A weak blob within one stone diameter of a stone already found is that
        # stone's reflection in its own collet (CB05), not a second stone.
        if len(pick) < n:
            found = out + pick
            more = [b for b in candidates("relaxed")
                    if not any((b.mask & p.mask).any() for p in strict)
                    and all(math.dist(b.centre_px, p.centre_px) > p.axes_px[0] for p in found)]
            pick2, paired = choose(strict + more)
            if len(pick2) > len(pick) and all(p in pick2 for p in pick) and (n < 2 or paired):
                pick = pick2
        if g.get("role") == "eye":
            eyes.extend(pick[:2])
        for b in pick:
            used.add(id(b))
            taken |= b.mask
            b.kind, b.group, b.role, b.colour = "stone", gi, g.get("role", ""), col
            b.shape = g.get("shape") or "round"
            b.setting = g.get("setting") or "bezel"
            b.material = COLOUR_STONE.get(col, "sapphire")
            out.append(b)
    mats = inlay_materials(spec)
    stone_cols = {g["colour"].lower() for _, g in stone_groups(spec)}
    for col, mat in mats.items():
        if col in stone_cols and mat == "enamel":
            continue  # leftovers of a stone's colour (reflections, the halo of an eye) are not enamel
        edge = mask & ~ndimage.binary_erosion(mask, iterations=max(2, round(0.015 * extent)))
        cand = blobs.get(col, [])
        if mat in POLISHED:  # a polished plaque mirrors the studio (CB17's onyx reads V 0.3, S 0.25 blue-grey)
            relaxed = relaxed if relaxed is not None else stone_colour_relaxed(rgb, mask)
            cand = _blobs(classes.get(col, np.zeros(mask.shape, bool)) | relaxed.get(col, False), col)
        free = [b for b in cand if id(b) not in used and not (b.mask & taken).any()]
        loop = fit_loop(free, mask, extent) if wants_loop(spec) else None
        if loop is not None:
            band = loop["band"]
            r = _blobs(band, col)
            # the band can split where it leaves the object mask; it is one groove, so one region
            b = max(r, key=lambda b: b.area_px) if r else None
            if b is not None:
                b.mask = band
                b.area_px = float(band.sum())
                b.kind, b.material, b.colour, b.shape = "inlay", mat, col, "groove"
                b.width_px = loop["width_px"]
                out.append(b)
                taken |= band
            engraved = any(t.startswith("engraving.") for t in spec.get("techniques") or [])
        for b in free:
            # with a groove: it takes the arcs on it; outside the frame dark blobs are mirror reflections of the
            # polished shoulders, and inside it dark strokes are the engraving when the piece is engraved
            if loop is not None and (engraved or not in_loop(loop, np.array([b.centre_px]))[0]):
                continue
            if (b.mask & taken).any():
                continue
            # an inlay is a band (stripe, groove, link: ≥ 0.1 % of the piece and ≥ 2.5 × as long as wide) or a
            # panel (≥ 0.5 % of the piece), not a dark facet, a letter or a speck; and not a shadow on the outline
            band = b.area_px >= 1e-3 * obj and b.axes_px[0] >= 2.5 * b.axes_px[1]
            if not band and b.area_px < 5e-3 * obj:
                continue
            if (b.mask & edge).sum() > 0.5 * b.area_px:
                continue
            used.add(id(b))
            b.kind, b.material, b.colour = "inlay", mat, col
            out.append(b)
    return out


# --- 2. Placement on the mesh ---------------------------------------------------------------------------

@dataclass
class StonePlan:
    region: Region
    centre: np.ndarray        # point on the surrounding metal level
    normal: np.ndarray        # outward seat axis
    x_axis: np.ndarray        # long axis
    size: tuple               # calibrated (L, W)
    measured: tuple           # (L, W) on the surface before snapping
    lump: float               # height of the AI lump above the surrounding level
    faces: np.ndarray


@dataclass
class InlayPlan:
    region: Region
    points: np.ndarray        # dense surface samples under the region (visible from the photo)
    normals: np.ndarray


@dataclass
class Plan:
    stones: list = field(default_factory=list)
    inlays: list = field(default_factory=list)
    missing: list = field(default_factory=list)   # what the DesignSpec asked for and the photo/mesh did not give
    notes: list = field(default_factory=list)
    px_per_mm: float | None = None                # photo scale at the pose (a groove's width)
    plane_off: list = field(default_factory=list)  # mm off a bilateral head's plane, per unpaired stone (_onto_plane)
    head_plane: tuple | None = None               # (point, normal) of a bilateral head's mirror plane (_mirror_head)


def _frame(n: np.ndarray, x: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    n = n / np.linalg.norm(n)
    x = x - n * (x @ n)
    if np.linalg.norm(x) < 1e-6:
        x = np.cross(n, [1.0, 0, 0] if abs(n[0]) < 0.9 else [0, 1.0, 0])
    x = x / np.linalg.norm(x)
    return x, np.cross(n, x), n


def _ring_level(mesh, tree, centre, normal, r_in, r_out, exclude: set) -> float | None:
    """Height (along normal) of the metal around a patch: median over the faces in an annulus that face the
    same way and are not the patch itself. None when there is no such metal."""
    idx = tree.query_ball_point(centre, r_out)
    if not idx:
        return None
    idx = np.array([i for i in idx if i not in exclude])
    if not len(idx):
        return None
    c = mesh.triangles_center[idx] - centre
    h = c @ normal
    rad = np.linalg.norm(c - np.outer(h, normal), axis=1)
    ok = (rad >= r_in) & (mesh.face_normals[idx] @ normal > 0.5) & (np.abs(h) < r_out)
    return float(np.median(h[ok])) if ok.sum() >= 5 else None


def _bump(mesh, tree, c, n, r, min_h: float = 0.15):
    """The AI lump under a stone: faces within r of c that stand > half the peak above the plane fitted to the
    annulus [r, r + 1.5] around it. Returns (centre on the plane, normal, x axis, L, W, height, faces) or None."""
    idx = np.array(tree.query_ball_point(c, r + 1.5))
    if len(idx) < 20:
        return None
    q = mesh.triangles_center[idx] - c
    h = q @ n
    rad = np.linalg.norm(q - np.outer(h, n), axis=1)
    ring = (rad >= r) & (mesh.face_normals[idx] @ n > 0.3)
    if ring.sum() < 10:
        return None
    # the surrounding surface as a quadric over the annulus (a curved head is not a plane)
    x0, y0, _ = _frame(n, np.array([1.0, 0, 0]))
    u, v = q @ x0, q @ y0
    A = np.c_[u, v, np.ones(len(u)), u * u, u * v, v * v]
    coef, *_ = np.linalg.lstsq(A[ring], h[ring], rcond=None)
    nn = n - coef[0] * x0 - coef[1] * y0
    nn /= np.linalg.norm(nn)
    base = c + coef[2] * n
    inner = rad < r
    hh = (h - A @ coef) * (n @ nn)  # height above the fitted surface
    peak = hh[inner].max() if inner.any() else 0.0
    if peak < min_h:
        return None
    sel = inner & (hh > 0.5 * peak)
    f = idx[sel]
    w = mesh.area_faces[f]
    p = mesh.triangles_center[f]
    cc = (p * w[:, None]).sum(0) / w.sum()
    cc = cc - ((cc - base) @ nn) * nn
    # the outline is where the lump meets the surface: the extent of the faces above 10 % of the peak
    foot = idx[inner & (hh > 0.1 * peak)]
    pf = mesh.triangles_center[foot] - cc
    _, _, vt = np.linalg.svd(pf - pf.mean(0), full_matrices=False)
    x, y, _ = _frame(nn, vt[0])
    L, W = float(np.ptp(pf @ x)), float(np.ptp(pf @ y))
    return cc, nn, x, L, W, float(peak), f


SAMPLE_DENSITY = 60.0  # surface samples per mm² for inlay regions (≈ 0.13 mm apart)


def place(mesh: trimesh.Trimesh, pose, regions: list[Region], spec: dict, mirror_plane=None,
          rgb: np.ndarray | None = None) -> Plan:
    """Regions → stones and inlays on the mesh. mirror_plane: (point, normal) of a bilateral figure (for a ring,
    hidden_sides' plane through the finger axis and the head); with it, a stone of a pair the photo does not show is
    mirrored from its partner, unless the photo (rgb) shows plain metal where it would be."""
    import judge as J
    plan = Plan(px_per_mm=float(pose.px_per_mm))
    ref, _ = J.sample_surface(mesh, 250_000, 5)
    tree = cKDTree(mesh.triangles_center)
    area = mesh.area_faces
    samples = None
    for r in regions:
        if r.kind == "inlay":
            if samples is None:
                n_s = int(min(4e6, max(3e5, SAMPLE_DENSITY * mesh.area)))
                sp, sn = J.sample_surface(mesh, n_s, 7)
                suv, _ = pose.project(sp)
                svis = (sn @ pose.view_dir > 0.05) & pose.visible(sp, ref=ref)
                scol, srow = np.round(suv[:, 0]).astype(int), np.round(suv[:, 1]).astype(int)
                h, w = pose.mask.shape
                sin = (scol >= 0) & (scol < w) & (srow >= 0) & (srow < h) & svis
                samples = (sp, sn, scol, srow, sin)
            sp, sn, scol, srow, sin = samples
            hit = np.zeros(len(sp), bool)
            hit[sin] = r.mask[srow[sin], scol[sin]]
            if hit.sum() < 20:
                plan.missing.append({"kind": r.kind, "colour": r.colour, "why": "not on a visible face"})
                continue
            plan.inlays.append(InlayPlan(r, sp[hit], sn[hit]))
            continue
        grow = ndimage.binary_dilation(r.mask, iterations=1)
        faces = pose.faces_in(mesh, grow, ref=ref)
        if len(faces) < 3:
            plan.missing.append({"kind": r.kind, "role": r.role, "colour": r.colour, "why": "not on a visible face"})
            continue
        w = area[faces]
        pts = mesh.triangles_center[faces]
        c = (pts * w[:, None]).sum(0) / w.sum()
        n = (mesh.face_normals[faces] * w[:, None]).sum(0)
        n = n / np.linalg.norm(n)
        d = pose.unproject_dir(math.cos(r.angle), -math.sin(r.angle))
        x, y, n = _frame(n, d)
        q = pts - c
        L = 4 * math.sqrt(max(np.cov(q @ x, aweights=w), 1e-6))
        W = 4 * math.sqrt(max(np.cov(q @ y, aweights=w), 1e-6))
        if W > L:
            L, W, x, y = W, L, y, -x
        R = max(L, W) / 2
        bump = None
        for _ in range(3):  # re-centre on the AI lump when there is one (sharper than the photo map)
            bb = _bump(mesh, tree, c if bump is None else bump[0], n if bump is None else bump[1],
                       max(1.0, 1.3 * R if bump is None else 0.6 * max(bump[3], bump[4]) + 0.3))
            if bb is None:
                break
            bump = bb
        # the lump is the stone only when it is about the size of the stone region and where it is (a brow or a
        # head next to a small eye is a bigger lump nearby)
        if bump is not None and max(bump[3], bump[4]) <= 1.5 * max(L, 1.0) and \
                np.linalg.norm(bump[0] - c) <= max(R, 0.6):
            c, n, x, L, W, lump, faces = bump
            if r.shape == "round" or r.shape == "cabochon":
                L = W = (L + W) / 2 if L / max(W, 1e-6) < 1.15 else L
            level = 0.0
        else:
            level = _ring_level(mesh, tree, c, n, R + 0.2, R + 1.5, set(faces.tolist()))
            hmax = float((q @ n).max())
            level = 0.0 if level is None else level
            lump = max(0.0, hmax - level)
        shape = r.shape
        if shape == "cabochon":
            shape = "cabochon_round" if L / max(W, 1e-6) < 1.15 else "cabochon"
        elif shape == "round":
            L = W = (L + W) / 2
        size = snap_size(shape, L, W)
        plan.stones.append(StonePlan(r, c + level * n, n, x, size, (round(L, 3), round(W, 3)), lump,
                                     np.asarray(faces)))
    _merge_plaques(plan)
    if mirror_plane is not None:
        _mirror_missing(mesh, pose, plan, spec, mirror_plane, rgb)
    elif figurative(spec):
        _mirror_head(mesh, pose, plan, spec, rgb)
    return plan


PLAQUE_D = 0.3       # mm: samples this close lie on one face…
PLAQUE_SHARE = 0.5   # …and a region with this share of its samples on another's face is part of that plaque


def _merge_plaques(plan: Plan) -> None:
    """One polished plaque read as two materials (CB17's top bar: red lacquer at its edge, black where it mirrors
    the dark studio) gives two cells that each keep `wall` from the other, and neither survives. A plaque mirrors
    black but cannot show a hue it does not have, so when two polished inlay regions lie on one face the black one
    joins the coloured one (two of one kind: the smaller joins the larger), as one region of its material."""
    pol = [ip for ip in plan.inlays if (ip.region.material or "") in POLISHED]
    for a in sorted(pol, key=lambda ip: len(ip.points)):
        best = None
        for b in pol:
            if b is a or b not in plan.inlays or b.region.material == a.region.material:
                continue
            share = float((cKDTree(b.points).query(a.points, distance_upper_bound=PLAQUE_D)[0] < PLAQUE_D).mean())
            a_black, b_black = a.region.colour == "black", b.region.colour == "black"
            keep_b = (a_black and not b_black) or (a_black == b_black and len(b.points) >= len(a.points))
            if share >= PLAQUE_SHARE and keep_b and (best is None or share > best[0]):
                best = (share, b)
        if best is None:
            continue
        share, b = best
        b.points, b.normals = np.vstack([b.points, a.points]), np.vstack([b.normals, a.normals])
        plan.inlays.remove(a)
        plan.notes.append(f"{a.region.colour} {a.region.material} region lies on the {b.region.colour} "
                          f"{b.region.material} plaque ({share:.0%} of it): one plaque, {b.region.material}")


def figurative(spec: dict) -> bool:
    return any(s.startswith("style.figurative") for s in spec.get("styles") or []) or \
        "relief.figurative" in (spec.get("techniques") or [])


# --- a bilateral head on a piece that is not symmetric as a whole (CB21: a panther head on an open cuff) ---------
HEAD_R = (3.0, 4.5, 6.0)  # balls around the head searched for its own mirror plane, × the eye's size (a ball must
HEAD_R_MM = (5.0, 14.0)   # hold both eyes and the head; a smaller one finds a skull's spurious near-symmetry), mm
PLANE_DIRS = 300        # candidate normals over the half sphere (≈ 6° apart; the best is refined)
PLANE_ERR = 0.045       # ENGINEERING: a head is bilateral when its mirror error is ≤ 4.5 % of the ball radius…
PLANE_GAIN = 0.45       # …and ≤ 45 % of a typical plane's (an asymmetric lump has no plane much better than any)
EYE_NEIGHBOURHOOD = 1.5  # × the eye size: the surface around the seen eye that must mirror onto the far side…
EYE_LOCAL = 2.5          # …within this × the sample spacing there (best 75 % mean): calibrated in test_inlays_head


def _half_sphere(n: int) -> np.ndarray:
    i = np.arange(n) + 0.5
    z = i / n
    phi = i * math.pi * (3 - math.sqrt(5))
    r = np.sqrt(1 - z * z)
    return np.c_[r * np.cos(phi), r * np.sin(phi), z]


def local_mirror_plane(mesh: trimesh.Trimesh, seed: np.ndarray, r: float, min_off: float = 0.0, iters: int = 3,
                       pts: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray, float, float] | None:
    """The mirror plane of the figure around `seed` (a stone of a pair, off the plane): the plane whose reflection
    of the surface within r maps best onto the surface, keeping the stone at least min_off from it (it is one of a
    pair, not on the plane: a smooth skull alone has many near-symmetries). The error is the mean of the best 75 % of
    the distances, so the part of the body the ball takes in (a cuff leaving the back of the head) does not decide it;
    the offset is fitted, not the centroid's.
    The ball starts on the stone and is re-centred on the stone's foot on the plane (between the pair), so it ends
    up on the head. Returns (point, normal, median error mm, error / median candidate error) or None when there is
    too little surface."""
    if pts is None:
        import judge as J
        pts, _ = J.sample_surface(mesh, 300_000, 23)
    dirs = _half_sphere(PLANE_DIRS)
    rng = np.random.default_rng(0)
    cap = 0.25 * r  # a reflected point further than this from the surface is simply "off" (and fast to query)

    def err(P, c, n):
        if abs(float((seed - c) @ n)) < min_off:
            return math.inf
        d = tree.query(P - 2 * np.outer((P - c) @ n, n), distance_upper_bound=cap, workers=-1)[0]
        d = np.sort(np.minimum(d, cap))
        return float(d[:int(0.75 * len(d))].mean())

    seed = np.asarray(seed, float)
    centre, best = seed, None
    for _ in range(iters):
        near = pts[np.linalg.norm(pts - centre, axis=1) <= 1.5 * r]
        near = near[rng.permutation(len(near))[:30_000]]  # ≈ 0.1–0.2 mm apart on a head: enough to tell planes
        tree = cKDTree(near)
        P = near[np.linalg.norm(near - centre, axis=1) <= r]
        if len(P) < 200:
            return None
        P = P[rng.permutation(len(P))[:1000]]
        c0 = np.median(P, axis=0)
        # coarse: every direction, and offsets around the median (the body the ball takes in pulls the median off)
        grid = [(err(P, c0 + t * n, n), k, t) for k, n in enumerate(dirs) for t in np.linspace(-0.3 * r, 0.3 * r, 5)]
        errs = np.array([min(g[0] for g in grid if g[1] == k) for k in range(len(dirs))])
        e, n, c = math.inf, dirs[0], c0
        seeds, taken_k = [], set()
        for g in sorted(grid):  # refine the 4 best distinct directions: the coarse best can be a local minimum
            if g[1] not in taken_k and math.isfinite(g[0]):
                seeds.append(g)
                taken_k.add(g[1])
            if len(seeds) == 4:
                break
        for e1, k, t in seeds:
            n1, c1 = dirs[k], c0 + t * dirs[k]
            for step in (0.08, 0.04, 0.02, 0.01, 0.005):  # refine the offset and the normal in turn
                for _ in range(2):
                    for tt in np.linspace(-3 * step * r, 3 * step * r, 7):
                        et = err(P, c1 + tt * n1, n1)
                        if et < e1:
                            e1, c1 = et, c1 + tt * n1
                    x, y, _ = _frame(n1, np.array([1.0, 0, 0]))
                    for dn in (x, -x, y, -y, x + y, x - y, -x + y, -x - y):
                        m = (n1 + step * dn) / np.linalg.norm(n1 + step * dn)
                        em = err(P, c1, m)
                        if em < e1:
                            e1, n1 = em, m
            if e1 < e:
                e, n, c = e1, n1, c1
        if not math.isfinite(e):
            return None
        best = (c, n, e, e / float(np.median(errs[np.isfinite(errs)])))
        centre = seed - ((seed - c) @ n) * n
    return best


def _mirror_head(mesh, pose, plan: Plan, spec: dict, rgb=None):
    """A pair of eyes the photo shows one of, on a figurative head whose piece is not mirror-symmetric as a whole:
    the head's own plane (`local_mirror_plane`) mirrors the eye, with `_mirror_missing`'s guards."""
    for gi, g in stone_groups(spec):
        have = [s for s in plan.stones if s.region.group == gi]
        if g.get("role") != "eye" or int(g.get("count") or 1) != 2 or len(have) != 1:
            continue
        s = have[0]
        import judge as J
        pts, _ = J.sample_surface(mesh, 300_000, 23)
        fits = []
        for k in HEAD_R:
            r = float(np.clip(k * max(s.size), *HEAD_R_MM))
            lp = local_mirror_plane(mesh, s.centre, r, min_off=0.75 * max(s.size), pts=pts)
            if lp is not None:
                fits.append((lp[3], r, lp))
        if not fits:
            plan.notes.append(f"eye {gi}: too little surface around the head for its mirror plane")
            continue
        # each ball's plane, scored on one common set (the surface within the middle ball of the seen eye): the
        # best plane of a small ball can be a near-symmetry of the skull alone, of a big one a fit to the body
        rm = float(np.clip(HEAD_R[len(HEAD_R) // 2] * max(s.size), *HEAD_R_MM))
        common = pts[np.linalg.norm(pts - s.centre, axis=1) <= 1.5 * rm]
        common = common[np.random.default_rng(1).permutation(len(common))[:30_000]]
        ctree = cKDTree(common)
        P = common[np.linalg.norm(common - s.centre, axis=1) <= rm][:2000]

        def score(f):
            c, n = f[2][0], f[2][1]
            d = np.minimum(ctree.query(P - 2 * np.outer((P - c) @ n, n), distance_upper_bound=0.25 * rm,
                                       workers=-1)[0], 0.25 * rm)
            return float(np.sort(d)[:int(0.75 * len(d))].mean())
        _, r, (c, n, err, gain) = min(fits, key=score)
        # where the stone goes: the surface around the seen eye must mirror onto surface like it (a brow, the
        # socket, the AI's own eye lump), not just the skull's overall symmetry
        rho = EYE_NEIGHBOURHOOD * max(s.size)
        Q = pts[np.linalg.norm(pts - s.centre, axis=1) <= rho]
        Q = Q[np.random.default_rng(2).permutation(len(Q))[:1500]]
        lt = cKDTree(pts[np.linalg.norm(pts - (s.centre - 2 * ((s.centre - c) @ n) * n), axis=1) <= 2 * rho])
        dq = np.sort(np.minimum(lt.query(Q - 2 * np.outer((Q - c) @ n, n), distance_upper_bound=rho)[0], rho))
        # in units of the sample spacing there (the same distance between two samples of one surface), so the test
        # does not depend on how big the piece is: 300 k samples are ≈ 0.1 mm apart on a cuff, 0.05 on a ring
        st = cKDTree(pts[np.linalg.norm(pts - s.centre, axis=1) <= 2 * rho])
        df = np.sort(st.query(Q, k=2)[0][:, 1])
        floor = max(float(df[:int(0.75 * len(df))].mean()), 1e-6) if len(df) else 1e-6
        local = float(dq[:int(0.75 * len(dq))].mean()) / floor if len(dq) else math.inf
        if err > PLANE_ERR * r or gain > PLANE_GAIN or local > EYE_LOCAL:
            plan.notes.append(f"eye {gi}: the head is not bilateral (mirror error {err:.2f} mm, {gain:.2f} of a "
                              f"typical plane, {local:.1f} × the sample spacing around the eye), far eye not inferred")
            continue
        plan.notes.append(f"eye {gi}: head mirror plane fitted locally (ball {r:.1f} mm, error {err:.2f} mm, "
                          f"{gain:.2f} of a typical plane, {local:.1f} × the sample spacing around the eye)")
        plan.head_plane = (c, n)
        _mirror_missing(mesh, pose, plan, spec, (c, n), rgb, groups={gi})
        _onto_plane(mesh, pose, plan, spec, (c, n), s.centre, float(np.clip(HEAD_R[-1] * max(s.size), *HEAD_R_MM)))


ON_PLANE_MM = 0.5  # an unpaired stone this far (or half its width) off a bilateral head's plane is not on its axis


def _onto_plane(mesh, pose, plan: Plan, spec: dict, plane, head, r: float):
    """An unpaired stone on a bilateral head (a nose: its group counts one) lies on the head's mirror plane. The
    photo map can land it on a grazing cheek instead (CB01's onyx nose: 3.8 mm off the plane, read 7.65 × 0.78 mm
    on the jaw side); it moves to the plane's visible surface that projects nearest to where the photo shows it
    (the nearest plane surface when there is no pose), centred on the AI's lump there when there is one."""
    import judge as J
    c, n = plane
    single = {gi for gi, g in stone_groups(spec) if int(g.get("count") or 1) == 1 and g.get("role") != "eye"}
    pts = nrm = None
    for k, st in enumerate(plan.stones):
        off = abs(float((st.centre - c) @ n))
        if st.region.group not in single or np.linalg.norm(st.centre - head) > r:
            continue
        plan.plane_off.append(off)
        if off <= max(ON_PLANE_MM, 0.5 * min(st.size)):
            continue
        if pts is None:
            pts, nrm = J.sample_surface(mesh, 300_000, 29)
        on = (np.abs((pts - c) @ n) <= 0.15) & (np.linalg.norm(pts - head, axis=1) <= r)
        if pose is not None:
            on &= (nrm @ pose.view_dir > 0.1) & pose.visible(pts, ref=pts)
        if not on.any():
            plan.notes.append(f"{st.region.role} {st.region.group}: {off:.1f} mm off the head's plane, no visible "
                              f"plane surface to move it to")
            continue
        cand = pts[on]
        if pose is not None:
            d = np.linalg.norm(pose.project(cand)[0] - pose.project(st.centre[None])[0][0], axis=1)
            if d.min() > max(st.size) * pose.px_per_mm:  # nothing on the plane where the photo shows it: the pose
                plan.notes.append(f"{st.region.role} {st.region.group}: {off:.1f} mm off the head's plane and the "
                                  f"plane is {d.min():.0f} px from it in the photo, left where the photo put it")
                continue
        else:
            d = np.linalg.norm(cand - st.centre, axis=1)
        q = cand[int(np.argmin(d))]
        _, _, tri = trimesh.proximity.closest_point(mesh, q[None])
        nn = mesh.face_normals[tri[0]]
        centre, faces, lump = q, np.array([], int), st.lump
        bb = _bump(mesh, cKDTree(mesh.triangles_center), q, nn, 0.6 * max(st.size) + 0.3)
        if bb is not None and max(bb[3], bb[4]) <= 1.5 * max(st.size) and \
                np.linalg.norm(bb[0] - q) <= 0.5 * max(st.size) and abs(float((bb[0] - c) @ n)) <= ON_PLANE_MM:
            centre, nn, faces, lump = bb[0], bb[1], bb[6], bb[5]
        x = n - (n @ nn) * nn  # the long axis across the face, square to the plane
        x = x / (np.linalg.norm(x) or 1.0)
        plan.stones[k] = StonePlan(st.region, centre, nn, x, st.size, st.measured, lump, faces)
        plan.notes.append(f"{st.region.role} {st.region.group}: unpaired on a bilateral head, moved {off:.1f} mm "
                          f"onto its plane")


def _mirror_missing(mesh, pose, plan: Plan, spec: dict, plane, rgb=None, groups: set | None = None):
    """A group the photo shows fewer of than the DesignSpec counts (one eye turned away from the camera) is
    completed by mirroring the stones found across the figure's plane, when the DesignSpec says the figure is
    mirror-symmetric (or, with `groups`, for those groups on a head fitted as bilateral locally). A mirrored stone
    that would sit where the photo shows plain metal is dropped."""
    if groups is None and spec.get("symmetry") != "mirror":
        return
    c0, nrm = (np.asarray(v, float) for v in plane)
    nrm = nrm / np.linalg.norm(nrm)
    T = np.eye(4)
    T[:3, :3] -= 2 * np.outer(nrm, nrm)
    T[:3, 3] = 2 * (c0 @ nrm) * nrm
    ctx = {}
    for gi, g in stone_groups(spec):
        if groups is not None and gi not in groups:
            continue
        have = [s for s in plan.stones if s.region.group == gi]
        need = int(g.get("count") or 1) - len(have)
        for s in have[:max(0, need)]:
            if np.linalg.norm(_apply(T, s.centre) - s.centre) < max(s.size):  # on the plane: a single central stone
                continue
            _set_mapped(mesh, pose, plan, g, gi, s, mesh, T, rgb, ctx, "mirror", "mirrored from its partner")


def _apply(T: np.ndarray, p: np.ndarray) -> np.ndarray:
    return T[:3, :3] @ p + T[:3, 3]


def _set_mapped(mesh, pose, plan: Plan, g: dict, gi: int, s: StonePlan, src_mesh, T: np.ndarray, rgb, ctx: dict,
                source: str, how: str) -> bool:
    """Stone `s` of `src_mesh`, carried by the rigid map T (a mirror plane, or a pair's registration; it may be
    improper), set on `mesh`: on its metal at the same height above it, centred on the AI's lump when there is one
    of the stone's size, and not where the photo (rgb, through `pose`) shows plain metal."""
    L = T[:3, :3]
    closest, dist, tri = trimesh.proximity.closest_point(mesh, _apply(T, s.centre)[None])
    if dist[0] > 1.0:  # no metal there: the map does not fit this figure
        plan.notes.append(f"{g.get('role')} {gi}: {source} position is {dist[0]:.1f} mm off the metal, not set")
        return False
    if rgb is not None:
        import judge as J
        if "classes" not in ctx:
            ctx["classes"] = colour_classes(rgb, pose.mask)
            ctx["ref"], _ = J.sample_surface(mesh, 250_000, 5)
        if pose.visible(closest, ref=ctx["ref"])[0] and mesh.face_normals[tri[0]] @ pose.view_dir > 0.1:
            u, v = pose.project(closest)[0][0]
            r = max(2, int(0.5 * min(s.size) * pose.px_per_mm))
            win = ctx["classes"][s.region.colour][max(0, int(v) - r):int(v) + r, max(0, int(u) - r):int(u) + r]
            if win.size == 0 or win.mean() < 0.1:
                plan.notes.append(f"{g.get('role')} {gi}: the photo shows metal at the {source} position, not set")
                return False
    nn = mesh.face_normals[tri[0]]
    n = L @ s.normal
    n = n if n @ nn > 0 else nn
    r = Region("stone", s.region.colour, np.zeros((1, 1), bool), 0, (0, 0), (0, 0), 0, 1, gi,
               s.region.role, s.region.shape, s.region.material, s.region.setting, source=source)
    height = float((s.centre - trimesh.proximity.closest_point(src_mesh, s.centre[None])[0][0]) @ s.normal)
    centre, x_axis, faces, why = closest[0] + height * n, L @ s.x_axis, np.array([], int), ""
    # the AI usually modelled the far eye too: centre on its lump when there is one of the stone's size
    tree = cKDTree(mesh.triangles_center)
    bb = _bump(mesh, tree, centre, n, 0.6 * max(s.size) + 0.3)
    if bb is not None and max(bb[3], bb[4]) <= 1.5 * max(s.size) and \
            np.linalg.norm(bb[0] - centre) <= 0.5 * max(s.size):
        centre, n, faces, why = bb[0], bb[1], bb[6], ", centred on the AI's lump"
        x_axis = x_axis - (x_axis @ n) * n
    plan.stones.append(StonePlan(r, centre, n, x_axis, s.size, s.measured, s.lump, faces))
    plan.notes.append(f"{g.get('role')} {gi}: one stone not visible in the photo, {how}{why}")
    return True


# --- 3. Geometry ----------------------------------------------------------------------------------------

def _outline(shape: str, L: float, W: float, n: int = 48) -> np.ndarray:
    s = {"cabochon": "oval", "cabochon_round": "round", "mixed": "oval"}.get(shape, shape)
    return export._outline(s, L, W, n)


def _cs(poly: np.ndarray, grow: float = 0.0) -> m3d.CrossSection:
    poly = np.asarray(poly, float)
    if _signed_area(poly) < 0:
        poly = poly[::-1]
    cs = m3d.CrossSection([poly.tolist()])
    if grow:
        cs = cs.offset(grow, m3d.JoinType.Round, 2.0, 24)
    return cs


def _signed_area(p: np.ndarray) -> float:
    x, y = p[:, 0], p[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def _prism(cs: m3d.CrossSection, z0: float, z1: float, scale_top: float = 1.0) -> m3d.Manifold:
    return m3d.Manifold.extrude(cs, z1 - z0, 0, 0.0, (scale_top, scale_top)).translate((0, 0, z0))


def _place(man: m3d.Manifold, origin, x, y, n) -> m3d.Manifold:
    T = np.eye(4)
    T[:3, 0], T[:3, 1], T[:3, 2], T[:3, 3] = x, y, n, origin
    return seats.place(man, T)


@dataclass
class Result:
    mesh: trimesh.Trimesh
    settings: list
    stones: list               # export.Stone
    inlays: list               # (name, trimesh, {material, area_mm2, volume_mm3, depth, wall})
    report: dict


def _stone_type(region: Region) -> str:
    if region.material not in (*stone_policy.STONE_TYPES, "onyx"):
        raise ValueError(f"unknown stone material {region.material!r} for a {region.colour} stone")
    return region.material


def _policy(st: StonePlan, karat: int) -> dict:
    """stone_policy for a placed stone; onyx (no heat-safe type in the policy) is a setter-set bezel."""
    shape = st.region.shape
    cut = {"cabochon_round": "cabochon"}.get(shape, shape)
    setting = {"collet": "bezel", "flush": "bezel"}.get(st.region.setting, st.region.setting or "bezel")
    stype = _stone_type(st.region)
    if stype == "onyx":
        base, lip = stone_policy._bezel_walls(st.size[1])
        k = stone_policy.karat_scale(karat)
        return {"stone_type": "onyx", "cast_in_place": False, "setting": "bezel" if setting != "prong" else "prong",
                "holder_params": {"bezel_wall_base": round(base * k, 3), "bezel_wall_lip": round(lip * k, 3),
                                  "prong_d": stone_policy._prong_d_rule(st.size[1]) * k, "prong_count": 4},
                "seat_params": {"fit_mm": 0.0, "hole_ratio": 0.45}, "notes": [ONYX["why"]],
                "export_stone": {"material": "onyx", "extra": {"density": ONYX["sg"], "stone_type": ONYX["name"],
                                                               "cast_in_place": False}}}
    return stone_policy.construction_rules(stype, cut, float(st.size[1]), karat, setting)


def _gem_dims(st: StonePlan) -> tuple[str, float, float, float, float]:
    """(export shape, L, W, height above the girdle/base, depth below it) of the stone body."""
    L, W = st.size
    if st.region.shape.startswith("cabochon") or st.region.shape == "cabochon":
        return "cabochon", L, W, CAB_DEPTH * W, 0.0
    shape = st.region.shape
    if shape == "mixed":  # one cut was not read for the group: its own proportions say round or oval
        shape = "round" if L / max(W, 1e-6) < 1.15 else "oval"
    if shape not in export.CUTS or shape in seats.CALIBRATED_CUTS:  # those are held by cad.heads alone: not proven here
        raise ValueError(f"no {st.region.colour} stone of cut {shape!r} can be set in an inlay; known: "
                         f"{sorted(set(export.CUTS) - set(seats.CALIBRATED_CUTS))}")
    table, crown, girdle, pav = export.CUTS[shape]
    return shape, L, W, (crown + girdle / 2) * W, (pav + girdle / 2) * W


def stone_setting(st: StonePlan, karat: int = 18) -> tuple[seats.Setting, export.Stone, dict]:
    """The holder for one placed stone, as a seats.Setting, and its gem body for the 3DM."""
    rules = _policy(st, karat)
    x, y, n = _frame(st.normal, st.x_axis)
    shape, L, W, h_up, h_down = _gem_dims(st)
    hold = rules["holder_params"]
    cip = bool(rules["cast_in_place"])
    setting = rules["setting"]
    fit = float(rules["seat_params"].get("fit_mm", 0.0))
    hole_ratio = float(rules["seat_params"].get("hole_ratio", 0.45))
    outline = _outline(shape, L, W)
    clear = st.lump + LUMP_CLEAR + 0.5
    meta = {"shape": shape, "size": (L, W), "setting": setting, "cast_in_place": cip,
            "stone_type": rules["stone_type"], "source": st.region.source, "notes": list(rules.get("notes", []))}
    if st.region.shape == "mixed":
        meta["notes"].append(f"cut read as mixed: set as {shape} {L:g} x {W:g} mm, check it on the photo")
    if setting == "prong" and shape == "round" and st.region.shape != "cabochon":
        # round faceted stone in prongs: seats.prong_head itself, standing on the cut-back surface
        kw = dict(rules["seats_kwargs"]["prong_head"]) if "seats_kwargs" in rules else {}
        frame = seats.frame_at(st.centre, n, x)
        s = seats.prong_head(L, frame, **kw)
        s.cutters.insert(0, _place(_prism(_cs(outline, hold.get("prong_d", 0.6) + 0.3), 0.0, clear), st.centre, x, y, n))
        seat_frame = s.meta["seat_frame"]
        girdle = seat_frame[:3, 3] + seat_frame[:3, 2] * seats.girdle_level("round", L)
        gem = export.Stone("round", (L,), tuple(girdle), tuple(n), "prong", tuple(x), **_gem_kw(rules))
        meta.update(seat_z=float(seat_frame[:3, 3] @ n - st.centre @ n), prong_d=s.meta["prong_d"])
        return s, gem, meta
    if setting == "prong":
        return _fancy_prongs(st, rules, outline, shape, L, W, h_up, h_down, clear, x, y, n, meta)
    # bezel (cabochons, eyes, onyx): a cup whose lip stands BEZEL_PROUD over the surrounding level
    wall = max(float(hold["bezel_wall_base"]), seats.RULES["collet_base_wall"])
    inside = (h_up / 3.0) if shape == "cabochon" else (W * export.CUTS[shape][2] + 0.15 * h_up)  # BZ-015
    z_seat = BEZEL_PROUD - inside   # girdle (faceted) or base (cabochon) plane
    lump_cut = _prism(_cs(outline, wall + 0.3), 0.0, clear)
    pocket = _prism(_cs(outline, fit), z_seat, clear)
    cutters = [lump_cut, pocket]
    if h_down > 0:  # faceted: the pavilion pocket narrows to the culet hole
        cutters.append(_pavilion_cutter(outline, fit, z_seat, h_down, hole_ratio))
    hole_d = max(0.4, hole_ratio * W)  # light/cleaning hole under the stone (CIP-034 floor 0.4)
    cutters.append(_prism(_cs(_outline("oval", hole_d * L / W, hole_d)), z_seat - h_down - 2.5, z_seat + 1e-3))
    bezel = (_prism(_cs(outline, fit + wall), z_seat - h_down - BEZEL_EMBED, BEZEL_PROUD)
             - _prism(_cs(outline, fit), z_seat, BEZEL_PROUD + 1.0)
             - _prism(_cs(_outline("oval", hole_d * L / W, hole_d)), z_seat - h_down - 3, z_seat + 1))
    if h_down > 0:
        bezel = bezel - _pavilion_cutter(outline, fit, z_seat, h_down, hole_ratio)
    place_ = lambda m: _place(m, st.centre, x, y, n)  # noqa: E731
    s = seats.Setting(kind=f"inlay_{shape}_bezel", stone_d=W, cutters=[place_(c) for c in cutters],
                      retainers=[place_(bezel)])
    gem = export.Stone(shape, (L, W) if shape != "round" else (L,), tuple(st.centre + n * z_seat), tuple(n),
                       "bezel", tuple(x), **_gem_kw(rules))
    meta.update(seat_z=z_seat, wall=wall, inside=round(inside, 3), hole_d=round(hole_d, 3))
    return s, gem, meta


def _gem_kw(rules) -> dict:
    es = rules.get("export_stone") or {}
    return {"material": es.get("material", "diamond"), "extra": dict(es.get("extra") or {})}


def _pavilion_cutter(outline, fit, z_seat, h_down, hole_ratio) -> m3d.Manifold:
    """Pavilion pocket: the girdle outline narrowing to the culet hole over the pavilion depth."""
    k = max(hole_ratio, 0.3)
    return m3d.Manifold.extrude(_cs(outline * k, fit * k), h_down + 1e-3, 0, 0.0, (1 / k, 1 / k)).translate(
        (0, 0, z_seat - h_down))


def _claw_places(shape: str, L: float, W: float, pd: float) -> list[tuple[np.ndarray, np.ndarray]]:
    """(girdle point, outward normal) of each claw: the bench's head for the cut (cad.heads.claw_layout: every point
    and corner held). A cabochon takes the head of its round or oval outline. A single round claw has no V arms to
    reach round a point, so a trillion's three stand on its own tips (heads bears them 0.7 mm off the back two), and
    a wedge, with no head of its own, takes its four corners."""
    from cad import heads
    cut = ("round" if abs(L - W) < 1e-6 else "oval") if shape == "cabochon" else shape
    aim = {"trillion": [(math.cos(a), math.sin(a)) for a in (0.0, 2 * math.pi / 3, 4 * math.pi / 3)],
           "wedge": [(1, 1), (1, -1), (-1, 1), (-1, -1)]}.get(cut)
    if aim is None:
        return [(np.array(c.xy), np.array(c.normal)) for c in heads.claw_layout(cut, L, W, d=pd)]
    o = _outline(shape, L, W, 720)
    q = o / (np.ptp(o, axis=0) if cut == "wedge" else 1.0)
    return [(o[i], o[i] / np.linalg.norm(o[i])) for i in (int(np.argmax(q @ u)) for u in aim)]


def _fancy_prongs(st, rules, outline, shape, L, W, h_up, h_down, clear, x, y, n, meta):
    """A stone of any cut in prongs on a sculpted surface: a shaped seat, a cup under it and prongs on its
    points, corners and shoulders (_claw_places). Cast in place cuts the stone body + fit after the prongs
    (ST-E04, ST-E06), as seats.prong_head does for round stones."""
    hold, seat = rules["holder_params"], rules["seat_params"]
    pd = float(hold.get("prong_d", 0.6))
    cip = bool(rules["cast_in_place"])
    fit = float(seat.get("fit_mm", 0.0))
    hole_ratio = float(seat.get("hole_ratio", 0.45))
    z_seat = max(0.3, h_down * 0.6)  # girdle above the cut-back surface; the pavilion sits in the cup
    cup = _prism(_cs(outline, 0.15), z_seat - h_down - BEZEL_EMBED, z_seat)
    pts = [xy + out * pd / 6 for xy, out in _claw_places(shape, L, W, pd)]  # the claw overlaps the girdle by 1/3 Ø
    tip = h_up + 0.3 if not cip else max(h_up * 0.5, export.CUTS.get(shape, export.CUTS["round"])[2] * W
                                         + float(seat.get("prong_overhang_mm", 0.12)))
    height = max(seats.RULES["prong_height_range"][0], min(seats.RULES["prong_height_range"][1], tip))
    prongs = [seats.place(seats.cq_to_manifold(seats.prong(pd, z_seat + height, z_seat + BEZEL_EMBED + h_down,
                                                            "waisted")),
                          seats._translation(p[0], p[1], 0.0)) for p in pts]
    place_ = lambda m: _place(m, st.centre, x, y, n)  # noqa: E731
    cutters = [_prism(_cs(outline, pd + 0.3), 0.0, clear)]
    post = []
    gem = export.Stone(shape, (L, W), tuple(st.centre + n * z_seat), tuple(n), "prong", tuple(x), **_gem_kw(rules))
    if cip:
        body = export.gem_mesh(export.Stone(shape, (L + 2 * fit, W + 2 * fit), (0, 0, z_seat)))
        post.append(seats.trimesh_to_manifold(body))
    else:
        cutters.append(_pavilion_cutter(outline, fit, z_seat, h_down, hole_ratio))
        cutters.append(_prism(_cs(outline, fit), z_seat, z_seat + 3.0))
    hole_d = max(0.4, hole_ratio * W)
    cutters.append(_prism(_cs(_outline("oval", hole_d * L / W, hole_d)), z_seat - h_down - 3.0, z_seat))
    s = seats.Setting(kind=f"inlay_{shape}_prong", stone_d=W, bases=[place_(cup)], cutters=[place_(c) for c in cutters],
                      retainers=[place_(p) for p in prongs], post_cutters=[place_(c) for c in post])
    meta.update(seat_z=z_seat, prong_d=pd, n_prongs=len(pts), prong_tip=round(z_seat + height, 3))
    return s, gem, meta


# --- inlay cells ----------------------------------------------------------------------------------------

def _clusters(pts: np.ndarray, link: float = 0.3) -> list[np.ndarray]:
    """Connected pieces of a region's samples (samples within `link` mm are joined)."""
    import networkx as nx
    pairs = cKDTree(pts).query_pairs(link, output_type="ndarray")
    g = nx.Graph()
    g.add_nodes_from(range(len(pts)))
    g.add_edges_from(pairs.tolist())
    return [np.array(sorted(c)) for c in nx.connected_components(g)]


def _segments(pts: np.ndarray, max_dev: float = SEGMENT_FLAT, min_pts: int = 60) -> list[np.ndarray]:
    """Split a cluster of samples into pieces that are each flat within max_dev, so each piece gets a flat floor
    at constant depth (a long stripe on a curved body becomes a short run of flat cells)."""
    out, stack = [], [np.arange(len(pts))]
    while stack:
        f = stack.pop()
        p = pts[f]
        c = p.mean(0)
        if len(f) < 4:
            out.append(f)
            continue
        _, _, vt = np.linalg.svd(p - c, full_matrices=False)
        dev = np.abs((p - c) @ vt[-1]).max()
        if dev <= max_dev or len(f) < 2 * min_pts:
            out.append(f)
            continue
        t = (p - c) @ vt[0]
        m = np.median(t)
        stack += [f[t <= m], f[t > m]]
    return out


def _ring_plane(all_pts, all_tree, in_region, c, n, x, y, r_out):
    """Plane of the metal around a cell piece: least squares over the surface samples within r_out that face
    the same way and are not inlay. Returns (level along n at c, plane normal), or (None, n)."""
    idx = np.array(all_tree.query_ball_point(c, r_out))
    if not len(idx):
        return None, n
    idx = idx[~in_region[idx]]
    q = all_pts[0][idx] - c
    h = q @ n
    ok = (all_pts[1][idx] @ n > 0.6) & (np.abs(h) < 1.0)
    if ok.sum() < 10:
        return None, n
    u, v = q[ok] @ x, q[ok] @ y
    A = np.c_[u, v, np.ones(len(u))]
    (a, b, lvl), *_ = np.linalg.lstsq(A, h[ok], rcond=None)
    nn = n - a * x - b * y
    return float(lvl), nn / np.linalg.norm(nn)


RASTER = 0.04  # mm per pixel of a cell outline
SPLAT = 0.12   # mm: half the sample spacing, so neighbouring samples join into one area


def _cell_polys(own: np.ndarray, others: np.ndarray, keep: float, wall: float):
    """Outline(s) of one cell in its plane, as shapely polygons: the region's samples splatted on a raster,
    minus everything closer than `keep` to other cells' samples, smoothed by an opening, traced back to
    polygons. Metal left inside the cell thinner than `wall` (two stripes the photo shows nearly touching) is
    widened to `wall`, never left as a sliver the casting cannot fill."""
    from shapely.geometry import Polygon
    from skimage import measure
    lo = own.min(0) - 0.5
    hi = own.max(0) + 0.5
    shape = tuple(np.ceil((hi - lo) / RASTER).astype(int)[::-1] + 1)
    img = np.zeros(shape, bool)
    ij = np.round((own - lo) / RASTER).astype(int)
    img[ij[:, 1], ij[:, 0]] = True
    r = int(round(SPLAT / RASTER))
    disk = np.hypot(*np.mgrid[-r:r + 1, -r:r + 1]) <= r
    img = ndimage.binary_dilation(img, disk)
    img = ndimage.binary_erosion(img, disk[1:-1, 1:-1] if r > 1 else disk, border_value=0)
    if len(others):
        inside = np.all((others >= lo - keep) & (others <= hi + keep), axis=1)
        if inside.any():
            ob = np.zeros(shape, bool)
            oj = np.clip(np.round((others[inside] - lo) / RASTER).astype(int), 0, np.array(shape[::-1]) - 1)
            ob[oj[:, 1], oj[:, 0]] = True
            img &= ndimage.distance_transform_edt(~ob) * RASTER > keep
    rw = max(1, int(round(wall / 2 / RASTER)))
    dw = np.hypot(*np.mgrid[-rw:rw + 1, -rw:rw + 1]) <= rw
    metal = np.pad(~img, rw + 1, constant_values=True)
    thin = (metal & ~ndimage.binary_opening(metal, dw))[rw + 1:-rw - 1, rw + 1:-rw - 1]
    lab, nt = ndimage.label(thin)
    if nt:  # slivers (not the notches of a ragged edge): ≥ 0.8 mm long at the wall width
        big = np.nonzero(ndimage.sum(thin, lab, range(1, nt + 1)) * RASTER ** 2 > 0.8 * wall)[0] + 1
        if len(big):
            img &= ~ndimage.binary_dilation(np.isin(lab, big), dw)
    img = ndimage.binary_opening(img, iterations=2)
    polys = []
    lab, n = ndimage.label(img)
    for i in range(1, n + 1):
        comp = np.pad(lab == i, 1)
        cs = measure.find_contours(comp.astype(float), 0.5)
        rings = [Polygon(np.c_[c[:, 1] - 1, c[:, 0] - 1] * RASTER + lo) for c in cs if len(c) >= 4]
        rings = [g.buffer(0) for g in rings if g.is_valid or g.buffer(0).area > 0]
        if not rings:
            continue
        rings.sort(key=lambda g: -g.area)
        poly = rings[0]
        for h in rings[1:]:
            if poly.contains(h.representative_point()):
                poly = poly.difference(h)
        polys.append(poly.simplify(0.02))
    return polys


def _off_pits(poly, keys):
    """A point of the cell floor that is not in a key pit (to measure the floor)."""
    from shapely.geometry import Point
    from shapely.ops import unary_union
    free = poly.buffer(-0.05).difference(unary_union([Point(u, v).buffer(KEY["d"] / 2 + 0.12) for u, v in keys])) \
        if keys else poly
    return (free if not free.is_empty else poly).representative_point()


GROOVE_RAYS = 180        # radial profiles around a groove
GROOVE_DROP = 0.5        # a table edge drops ≥ 0.5 mm into the groove within GROOVE_SPAN (engraving: ≤ 0.3)
GROOVE_SPAN = 0.4        # mm
GROOVE_MIN_W = 0.6       # ENGINEERING: a cell narrower than 0.6 leaves no floor inside the 0.2 inset cells keep
GROOVE_FIT_TOL = 0.15    # mm: table-edge samples further than this from the fitted ellipse are dropped


def _profiles(mesh: trimesh.Trimesh, c, x, y, n, p2: np.ndarray) -> np.ndarray:
    """Height along n of the first surface hit from above at each in-plane point p2 (A, F, 2); NaN off the piece."""
    top = float(((mesh.vertices - c) @ n).max()) + 1.0
    org = (c + p2[..., 0, None] * x + p2[..., 1, None] * y + top * n).reshape(-1, 3)
    from trimesh.ray.ray_triangle import RayMeshIntersector
    rmi = RayMeshIntersector(mesh)
    hgt = np.full(len(org), np.nan)
    for i0 in range(0, len(org), 256):  # in chunks: the broad phase of thousands of rays at once exhausts memory
        o = org[i0:i0 + 256]
        loc, ri, _ = rmi.intersects_location(o, np.tile(-n, (len(o), 1)), multiple_hits=False)
        hgt[i0 + ri] = (loc - c) @ n
    return hgt.reshape(p2.shape[:2])


def groove_cell(mesh: trimesh.Trimesh, ip: InlayPlan, rule: dict, px_per_mm: float | None = None,
                why: list | None = None):
    """One continuous champlevé cell along a closed groove (a frame around a signet table, CB13).

    The photo puts the groove only roughly on the mesh (the pose is good to a few tenths of a mm), and a band
    cut where the photo puts it straddles the table edge and leaves slivers. The AI mesh has the groove as a
    trench beside the table: radial profiles across the photo band find the table edge (the sharp drop) at each
    angle; one ellipse through those edges is the groove's inner wall; the cell is the annulus from it outwards,
    as wide as the photo shows (≥ GROOVE_MIN_W), with one flat floor `depth` below the lower of the two
    surrounding levels (table and rim) everywhere. Returns (cutter, fill, info), or None when the mesh has no
    clear edge (the reason is appended to `why`)."""
    why = [] if why is None else why
    from shapely.geometry import Polygon
    P, Nn = ip.points, ip.normals
    c = P.mean(0)
    _, _, vt = np.linalg.svd(P - c, full_matrices=False)
    n = vt[2] * (1.0 if vt[2] @ Nn.mean(0) >= 0 else -1.0)
    x, y, n = _frame(n, vt[0])
    uv = np.c_[(P - c) @ x, (P - c) @ y]
    mu, s = uv.mean(0), 1.0 / max(np.ptp(uv), 1e-6)
    e = _ellipse(_conic((uv - mu) * s))
    if e is None:
        why.append("the photo band is not an ellipse on the mesh")
        return None
    ectr, eax, edir = e[0] / s + mu, e[1] / s, e[2]
    width = max(GROOVE_MIN_W, ip.region.width_px / px_per_mm if px_per_mm else 0.0)
    # radial profiles from 0.7 to 1.35 of the photo ellipse; first hit from above along -n
    ts = np.linspace(0, 2 * np.pi, GROOVE_RAYS, endpoint=False)
    fs = np.linspace(0.7, 1.35, 66)
    rad = np.c_[eax[0] * np.cos(ts), eax[1] * np.sin(ts)] @ edir.T          # (A, 2) in uv
    p2 = ectr + fs[None, :, None] * rad[:, None, :]                           # (A, F, 2)
    hgt = _profiles(mesh, c, x, y, n, p2)
    edges, levels = [], []
    for a in range(len(ts)):
        h = hgt[a]
        r = np.linalg.norm(rad[a])
        step = (fs[1] - fs[0]) * r
        k = max(1, int(round(GROOVE_SPAN / step)))
        d = h[k:] - h[:-k]
        hit = np.nonzero(d <= -GROOVE_DROP)[0]
        if not len(hit):
            continue
        # the first deep drop from the table outwards (the outer edge of the piece drops further, letters less)
        i = int(hit[0] + np.nanargmin(d[hit[0]:hit[0] + k + 1]))
        T = float(np.nanmedian(h[max(0, i - 4):i + 1]))
        win = h[i:i + 3 * k + 1]
        if np.all(np.isnan(win)):
            continue
        v = i + int(np.nanargmin(win))
        mid = (T + h[v]) / 2
        j = next((jj for jj in range(i, v + 1) if h[jj] < mid), v)
        outer = h[v:v + int(round((width + 1.0) / step)) + 1]
        outer = outer[: np.argmax(np.isnan(outer))] if np.isnan(outer).any() else outer
        if not len(outer) or np.isnan(h[j]):
            continue
        edges.append(ectr + fs[j] * rad[a])
        levels.append(min(T, float(np.nanmax(outer))))
    if len(edges) < 0.5 * GROOVE_RAYS:
        why.append(f"a table edge on {len(edges)}/{GROOVE_RAYS} profiles")
        return None
    E, lev = np.array(edges), np.array(levels)
    keep = np.ones(len(E), bool)
    for _ in range(3):
        q = (E[keep] - E[keep].mean(0)) * s
        cc = _conic(q)
        if _ellipse(cc) is None:
            why.append("the table edges are not an ellipse")
            return None
        res = _conic_dist(cc, (E - E[keep].mean(0)) * s) / s
        keep = res < GROOVE_FIT_TOL
        if keep.sum() < 0.5 * GROOVE_RAYS:
            why.append(f"{int(keep.sum())}/{GROOVE_RAYS} table edges on one ellipse")
            return None
    m0 = E[keep].mean(0)
    ie = _ellipse(_conic((E[keep] - m0) * s))
    if ie is None:
        why.append("the table edges are not an ellipse")
        return None
    ictr, iax, idir = ie[0] / s + m0, ie[1] / s, ie[2]
    inner = Polygon(ellipse_points(ictr, iax, idir, 240))
    ring = inner.buffer(width, join_style=1).difference(inner).simplify(0.01)
    # one flat floor: at least `depth` below the surrounding level all round (the AI's table and rim wander by a
    # few tenths, so the cell is a little deeper where they stand higher)
    level = float(np.median(lev[keep]))
    depth = rule["depth"]
    floor = float(np.percentile(lev[keep], 5)) - depth
    cs = m3d.CrossSection([np.asarray(ring.exterior.coords)[:-1].tolist()] +
                          [np.asarray(h.coords)[:-1].tolist() for h in ring.interiors], m3d.FillRule.EvenOdd)
    hi = float(np.nanmax(hgt)) + 0.3
    cutter = _place(_prism(cs, floor, hi), c, x, y, n)
    fill = _place(_prism(cs, floor, level), c, x, y, n)
    probe_uv = ictr + (iax[0] + width / 2) * idir[:, 0]
    info = {"material": ip.region.material or "enamel", "colour": ip.region.colour, "depth": depth, "wall": rule["wall"],
            "area_mm2": float(ring.area), "origin": c + floor * n, "normal": n,
            "probe": c + probe_uv[0] * x + probe_uv[1] * y + level * n, "keys": 0, "groove": True,
            "width_mm": round(width, 3), "edge_share": round(float(keep.sum()) / GROOVE_RAYS, 3),
            "edge_fit_mm": round(float(np.median(res[keep])), 3),
            "depth_below_levels_mm": [round(float(np.percentile(lev[keep] - floor, p)), 3) for p in (5, 50, 95)],
            "axes_mm": [round(float(v), 3) for v in iax], "src": rule["src"]}
    return cutter, fill, info


def inlay_cells(mesh: trimesh.Trimesh, plans: list[InlayPlan],
                px_per_mm: float | None = None) -> tuple[list, list]:
    """Recessed cells (seats.Setting with cutters) and their fill solids (3DM) for every inlay region."""
    import judge as J
    from shapely.geometry import MultiPoint, Point
    from shapely.ops import unary_union
    rules = inlay_rules()
    if not plans:
        return [], []
    ap, an = J.sample_surface(mesh, int(min(3e6, max(2e5, 20 * mesh.area))), 11)
    region_pts = np.vstack([p.points for p in plans])
    in_region = cKDTree(region_pts).query(ap, distance_upper_bound=0.12)[0] < 0.12
    atree = cKDTree(ap)
    pieces = []  # (plan index, cluster id, samples, normals): one cell = one cluster, stepped in flat pieces
    n_cl = 0
    settings, fills = [], []
    for k, ip in enumerate(plans):
        if ip.region.shape == "groove":  # one continuous cell along the groove the mesh has
            mat = ip.region.material or "enamel"
            why: list = []
            g = groove_cell(mesh, ip, rules[mat], px_per_mm, why)
            ip.region.why = "; ".join(why)
            if g is not None:
                cutter, fill, info = g
                settings.append(seats.Setting(kind=f"inlay_cell_{mat}", stone_d=0.0, cutters=[cutter],
                                              meta={**info, "region": k, "cell": n_cl}))
                fills.append((k, n_cl, mat, fill, info["area_mm2"], info["depth"], info["wall"]))
                n_cl += 1
                continue
        for cl in _clusters(ip.points):
            if len(cl) < 20:
                continue
            for seg in _segments(ip.points[cl]):
                idx = cl[seg]
                pieces.append((k, n_cl, ip.points[idx], ip.normals[idx]))
            n_cl += 1
    if not pieces:
        return settings, fills
    owner = np.concatenate([np.full(len(p[2]), p[1]) for p in pieces])
    every = np.vstack([p[2] for p in pieces])
    etree = cKDTree(every)
    for i, (k, cid, pts, nrm) in enumerate(pieces):
        ip = plans[k]
        mat = ip.region.material or "enamel"
        r = rules[mat]
        depth, wall = r["depth"], r["wall"]
        if len(pts) < 20:
            continue
        c = pts.mean(0)
        n = nrm.mean(0)
        n /= np.linalg.norm(n)
        _, _, vt = np.linalg.svd(pts - c, full_matrices=False)
        x, y, n = _frame(n, vt[0])
        ext = float(np.ptp((pts - c) @ x)) / 2
        level, n = _ring_plane((ap, an), atree, in_region, c, n, x, y, ext + 1.5)
        x, y, n = _frame(n, x)
        top = float(((pts - c) @ n).max())
        level = min(top, 0.0 if level is None else level)  # a raised ridge is cut down to the level
        origin = c + level * n
        q = pts - origin
        own = np.stack([q @ x, q @ y], 1)
        # walls: every cell stays a full wall from the other cells' samples, so ≥ `wall` of metal stays between them;
        # the flat pieces of one cell are one channel with a stepped floor (no wall between them)
        near = np.array(etree.query_ball_point(c, ext + wall + 1.0))
        others = np.zeros((0, 2))
        if len(near):
            near = near[owner[near] != cid]
            if len(near):
                near = near[np.abs((every[near] - origin) @ n) < 1.5]
            if len(near):
                op = every[near] - origin
                others = np.stack([op @ x, op @ y], 1)
        # and from the face's own edge: where the surface turns down past the level within the cell's depth (a
        # link's side), so a rim of `wall` frames the plaque instead of a knife edge (CB17's onyx bars: 8 tips)
        na = np.array(atree.query_ball_point(c, ext + wall + 1.0))
        if len(na):
            h = (ap[na] - origin) @ n
            side = na[(np.abs(an[na] @ n) < SIDE_COS) & (h > -(depth + 0.3)) & (h < -0.05)]
            if len(side):
                sp = ap[side] - origin
                others = np.vstack([others, np.stack([sp @ x, sp @ y], 1)])
        polys = _cell_polys(own, others, wall + SPLAT, wall)
        poly = unary_union(polys) if polys else None
        if poly is None:
            continue
        for gpoly in getattr(poly, "geoms", [poly]):
            if gpoly.is_empty or gpoly.area < MIN_CELL_AREA or gpoly.buffer(-0.2).is_empty:
                continue
            rings = [np.asarray(gpoly.exterior.coords)[:-1]] + [np.asarray(h.coords)[:-1] for h in gpoly.interiors]
            cs = m3d.CrossSection([rr.tolist() for rr in rings], m3d.FillRule.EvenOdd)
            cutter = _prism(cs, -depth, (top - level) + 0.3)
            # skim: the AI ridge of the inlay is levelled to the surrounding surface a little beyond the cell,
            # so no rim of it stays standing (above the level only: the walls between cells are not touched)
            if top - level > 0.05:
                cutter = cutter + _prism(cs.offset(SKIM, m3d.JoinType.Round, 2.0, 24), 0.0, (top - level) + 0.3)
            keys = []
            inner = gpoly.buffer(-(KEY["d"] / 2 + 0.25))
            if not inner.is_empty:
                b = inner.bounds
                for u in np.arange(b[0] + KEY["pitch"] / 2, b[2] + 1e-9, KEY["pitch"]):
                    for v in np.arange(b[1] + KEY["pitch"] / 2, b[3] + 1e-9, KEY["pitch"]):
                        if inner.contains(Point(u, v)):
                            keys.append((u, v))
                if not keys:
                    rp = inner.representative_point()
                    keys.append((rp.x, rp.y))
            pits = [m3d.Manifold.cylinder(KEY["depth"] + 0.01, KEY["d"] / 2, KEY["d"] / 2, 16)
                    .translate((u, v, -depth - KEY["depth"])) for u, v in keys]
            place_ = lambda m: _place(m, origin, x, y, n)  # noqa: E731
            fill = place_(_prism(cs, -depth, 0.0))
            settings.append(seats.Setting(kind=f"inlay_cell_{mat}", stone_d=0.0,
                                          cutters=[place_(cutter)] + [place_(pp) for pp in pits],
                                          meta={"material": mat, "depth": depth, "wall": wall,
                                                "area_mm2": float(gpoly.area), "origin": origin, "normal": n,
                                                "probe": origin + (lambda q: q.x * x + q.y * y)(
                                                    _off_pits(gpoly, keys)),
                                                "keys": len(keys), "region": k, "cell": cid, "src": r["src"]}))
            fills.append((k, cid, mat, fill, float(gpoly.area), depth, wall))
    return settings, fills


# --- 4. Build -------------------------------------------------------------------------------------------

def build(mesh: trimesh.Trimesh, plan: Plan, karat: int = 18) -> Result:
    stones, stone_settings, smeta = [], [], []
    for st in plan.stones:
        s, gem, meta = stone_setting(st, karat)
        stone_settings.append(s)
        stones.append(gem)
        smeta.append({**meta, "role": st.region.role, "colour": st.region.colour, "measured": st.measured,
                      "centre": [round(float(v), 3) for v in st.centre], "lump": round(st.lump, 3)})
    cell_settings, fills = inlay_cells(mesh, plan.inlays, plan.px_per_mm)
    settings = stone_settings + cell_settings
    chips = 0
    if settings:  # seats.apply_settings + drop the slivers a cut leaves floating (surface_pave.apply)
        import surface_pave
        out, chips = surface_pave.apply(mesh, settings)
    else:
        out = mesh.copy()
    metal = seats.trimesh_to_manifold(mesh)
    inlays, by_mat = [], {}
    cells: dict[int, list] = {}
    for k, cid, mat, fill, area, depth, wall in fills:  # the flat pieces of one cell → one fill solid
        cells.setdefault(cid, []).append((mat, fill, area, depth, wall, plan.inlays[k].region.colour))
    for cid, parts in sorted(cells.items()):
        mat, _, _, depth, wall, colour = parts[0]
        area = sum(p[2] for p in parts)
        fill = m3d.Manifold.batch_boolean([p[1] for p in parts], m3d.OpType.Add)
        solid = seats.manifold_to_trimesh(fill ^ metal)
        if solid.volume <= 1e-4:
            continue
        inlays.append((f"{mat} cell {len(inlays) + 1}", solid, {"material": mat, "colour": colour,
                                                      "area_mm2": round(area, 3),
                                                      "volume_mm3": round(float(solid.volume), 4),
                                                      "depth": depth, "wall": wall}))
        b = by_mat.setdefault(mat, {"cells": 0, "area_mm2": 0.0, "volume_mm3": 0.0, "depth": depth, "wall": wall})
        b["cells"] += 1
        b["area_mm2"] = round(b["area_mm2"] + area, 3)
        b["volume_mm3"] = round(b["volume_mm3"] + float(solid.volume), 4)
    report = {"stones": smeta, "inlays": by_mat, "missing": plan.missing, "notes": plan.notes, "chips_dropped": chips,
              "cells": [{k: v for k, v in s.meta.items() if k not in ("origin", "normal", "probe")}
                        for s in cell_settings]}
    return Result(out, settings, stones, inlays, report)


def run(mesh: trimesh.Trimesh, rgb: np.ndarray, alpha, spec: dict, karat: int = 18, pose=None, mirror_plane=None,
        baked: bool = True):
    """Photo + DesignSpec + repaired mesh → Result (and the pose and regions, for the record). baked: complete a
    coloured stone group the photo leaves short from the plates on the mesh (engine/baked_stones.py)."""
    import photo_map
    fitted = pose is None
    pose = pose or photo_map.fit_pose(mesh, rgb, alpha)
    regions = detect(rgb, pose.mask, spec)
    plan = place(mesh, pose, regions, spec, mirror_plane, rgb)
    if fitted and plan.plane_off and max(plan.plane_off) > ON_PLANE_MM:
        pose, plan = _plane_tiebreak(mesh, pose, regions, spec, mirror_plane, rgb, plan)
    if baked:  # stones the photo's colour missed, baked into plates (#337)
        import baked_stones
        baked_stones.complete(mesh, spec, plan)
    return build(mesh, plan, karat), pose, regions, plan


POSE_TIE = 0.01  # photo IoU: poses this close are one silhouette (a ring seen from the front or the back)


def _plane_tiebreak(mesh, pose, regions, spec, mirror_plane, rgb, plan):
    """A ring seen from the front and from behind casts nearly the same outline (CB01: IoU 0.9198 against 0.9177),
    and the interior edges do not tell them apart on a pavé head, so the photo's eyes and nose can land on the back
    of the head. On a bilateral head the unpaired stone (the nose) must fall on the head's plane: among the
    silhouette-tied poses, the one that puts it nearest the plane is the photo's (CB01: 0.8 mm against 3.8)."""
    import photo_map
    best = (max(plan.plane_off), pose, plan)
    for alt in pose.alternatives:
        view = tuple(alt["view"])
        if alt.get("photo_iou") is None or alt["photo_iou"] < (pose.photo_iou or 0.0) - POSE_TIE or \
                photo_map._rot_angle(photo_map.J.view_rotation(*view), photo_map.J.view_rotation(*pose.view)) < 25:
            continue
        p2 = photo_map.pose_at(pose, mesh, view)
        plan2 = place(mesh, p2, regions, spec, mirror_plane, rgb)
        if plan2.plane_off and max(plan2.plane_off) < best[0] - ON_PLANE_MM:
            best = (max(plan2.plane_off), p2, plan2)
    if best[1] is not pose:
        best[2].notes.append(f"pose: the silhouette-tied view {best[1].view} puts the unpaired stone "
                             f"{best[0]:.1f} mm off the head's plane, against {max(plan.plane_off):.1f} at "
                             f"{pose.view}; the photo's")
    return best[1], best[2]


# --- several copies in one photo (CB17: a pair of earrings, fused into one object for the pose) ----------------
COPY_MIN = 0.25  # a photo object or mesh body ≥ 25 % of the largest is a copy; smaller ones are specks or loose links
COPY_IOU_TIE = 0.03  # per copy: assignments this close in outline IoU are told apart by interior edges (fit_pose's 0.03)
PAIR_ERR = 0.02  # ENGINEERING: two copies are one design when one registers onto the other (as is or mirrored) with
#                 a trimmed (75 %) mean surface distance ≤ 2 % of its size; calibrated in test_inlays_pair
PAIR_SAMPLES = 20_000
HEAD_FIT = 1.3  # the copy's surface within 1.3 × the donor head's ball takes the head fit (room for the offset)


def copies(spec: dict) -> int:
    return max(1, int((spec.get("view") or {}).get("copies") or 1))


def per_copy(spec: dict, n: int) -> dict:
    """The DesignSpec of one of n copies: the reading counts what the photo shows (a pair's 6 drops = 3 each), so
    group counts are shared out; a face still has two eyes (the reading's eye pair is the eye each head shows)."""
    out = {**spec, "view": {**(spec.get("view") or {}), "copies": 1}, "stones": []}
    for g in spec.get("stones") or []:
        g = dict(g)
        if g.get("role") != "eye" and g.get("count"):
            g["count"] = max(1, math.ceil(int(g["count"]) / n))
        out["stones"].append(g)
    return out


def split_copies(mesh: trimesh.Trimesh, mask: np.ndarray, n: int):
    """The photo's n objects and the mesh's n bodies, or None when either is not n separate pieces (one cast piece,
    a pair touching in the photo). A body under COPY_MIN of the largest joins the nearest copy."""
    lab, k = ndimage.label(mask)
    if k < n:
        return None
    sizes = ndimage.sum(mask, lab, range(1, k + 1))
    big = [i + 1 for i in np.argsort(-sizes) if sizes[i] >= COPY_MIN * sizes.max()]
    if len(big) != n:
        return None
    masks = [lab == i for i in big]
    bodies = mesh.split(only_watertight=False)
    vol = np.array([abs(float(b.volume)) if b.is_watertight else float(b.area) for b in bodies])
    order = np.argsort(-vol)
    main = [int(i) for i in order if vol[i] >= COPY_MIN * vol.max()]
    if len(main) != n:
        return None
    groups = {i: [bodies[i]] for i in main}
    cent = np.array([bodies[i].centroid for i in main])
    for i in order:
        if int(i) not in groups:
            groups[main[int(np.argmin(np.linalg.norm(cent - bodies[i].centroid, axis=1)))]].append(bodies[i])
    parts = [trimesh.util.concatenate(groups[i]) if len(groups[i]) > 1 else groups[i][0] for i in main]
    return parts, masks


def pair_map(src: trimesh.Trimesh, dst: trimesh.Trimesh) -> list[tuple[np.ndarray, float, bool]]:
    """The rigid maps (4 × 4) that lay copy `src` on copy `dst`: a pair of earrings is mirror images (or the same
    piece twice), so both the body and its mirror image are registered (principal axes × 24 turns, then ICP).
    Returns [(T, trimmed mean distance / size, mirrored)], the closer first. Two AI copies differ in detail (CB17's
    fit to 0.8 mm), so this only says whether they are one design; `_head_map` places the eyes."""
    import judge as J
    if str(ROOT / "tools") not in sys.path:
        sys.path.insert(0, str(ROOT / "tools"))
    from score_phase0 import align
    a, _ = J.sample_surface(src, PAIR_SAMPLES, 3)
    b, _ = J.sample_surface(dst, PAIR_SAMPLES, 4)
    tree, size = cKDTree(b), float(np.linalg.norm(dst.extents))
    out = []
    for mirrored in (False, True):
        F = np.diag([-1.0 if mirrored else 1.0, 1.0, 1.0, 1.0])
        F[0, 3] = 2 * a[:, 0].mean() if mirrored else 0.0  # mirror about the body's own centre
        moved, T = align(a @ F[:3, :3].T + F[:3, 3], b)
        d = np.sort(tree.query(moved)[0])
        out.append((T @ F, float(d[:int(0.75 * len(d))].mean()) / size, mirrored))
    return sorted(out, key=lambda t: t[1])


def _head_map(A: np.ndarray, B: np.ndarray, G: np.ndarray, eye: np.ndarray, seen: np.ndarray, r: float):
    """The pair map refined on the head: the donor's surface within r of its eye `eye`, carried by G and moved so
    that eye sits on the seen eye, is fitted (ICP) to the copy's surface around `seen`. Returns (T, the fit's
    trimmed mean distance in units of the sample spacing there: the same measure as `EYE_LOCAL`)."""
    src = A[np.linalg.norm(A - eye, axis=1) <= r]
    dst = B[np.linalg.norm(B - seen, axis=1) <= HEAD_FIT * r]
    if len(src) < 200 or len(dst) < 200:
        return None, math.inf
    src = src[np.random.default_rng(7).permutation(len(src))[:6000]] @ G[:3, :3].T + G[:3, 3]
    T0 = np.eye(4)
    T0[:3, 3] = seen - _apply(G, eye)
    T, moved, _ = trimesh.registration.icp(src, dst, initial=T0, max_iterations=60, scale=False)
    tree = cKDTree(dst)
    d = np.sort(tree.query(moved)[0])
    spacing = max(float(np.mean(tree.query(dst[:2000], k=2)[0][:, 1])), 1e-6)
    return T @ G, float(d[:int(0.75 * len(d))].mean()) / spacing


def _lend_pair(parts, records, spec: dict, rgb) -> None:
    """A copy whose head shows fewer eyes than the face has (copy 2's far eye on CB17: its own head mirrors too
    loosely to infer it) borrows them from a copy that has the full pair, when the two copies register as one
    design (`pair_map`) and the donor's head fits onto this copy's head around its seen eye (`_head_map`, as tight
    as `EYE_LOCAL`). A borrowed stone that lands on an eye the copy already has is that eye, not set again."""
    import judge as J
    groups = [(gi, g) for gi, g in stone_groups(spec) if g.get("role") == "eye" and int(g.get("count") or 1) >= 2]
    for gi, g in groups:
        count = int(g["count"])
        have = [[s for s in pl.stones if s.region.group == gi] for _, _, pl in records]
        donors = sorted((k for k, h in enumerate(have) if len(h) >= count),
                        key=lambda k: -sum(s.region.source == "photo" for s in have[k]))  # seen eyes first
        for k, (pose, _, plan) in enumerate(records):
            if len(have[k]) >= count or not have[k] or not donors:
                continue  # (a copy showing no eye has no head to fit)
            d = donors[0]
            maps = pair_map(parts[d], parts[k])
            if maps[0][1] > PAIR_ERR:
                plan.notes.append(f"eye {gi}: copy {d + 1} does not register onto this copy ({maps[0][1]:.3f} of "
                                  "its size), no eye borrowed")
                continue
            seen = have[k][0]
            A, _ = J.sample_surface(parts[d], 300_000, 5)
            B, _ = J.sample_surface(parts[k], 300_000, 6)
            r = float(np.clip(HEAD_R[0] * max(seen.size), *HEAD_R_MM))
            fits = [(*_head_map(A, B, G, s.centre, seen.centre, r), mirrored, s)
                    for G, _, mirrored in maps for s in have[d]]
            T, local, mirrored, own = min(fits, key=lambda f: f[1])
            if local > EYE_LOCAL:
                plan.notes.append(f"eye {gi}: copy {d + 1}'s head does not fit this copy's ({local:.1f} × the sample "
                                  "spacing), no eye borrowed")
                continue
            off = float(np.linalg.norm(_apply(T, own.centre) - seen.centre))
            kind = "its mirror image" if mirrored else "the same piece"
            plan.notes.append(f"eye {gi}: copy {d + 1}'s head fits this copy's as {kind} ({local:.1f} × the sample "
                              f"spacing; its eye lands {off:.2f} mm from the seen one)")
            if off > max(seen.size):
                plan.notes.append(f"eye {gi}: the fitted eye is not the seen one, no eye borrowed")
                continue
            ctx, need = {}, count - len(have[k])
            for s in have[d]:
                if need <= 0:
                    break
                p = _apply(T, s.centre)
                if any(np.linalg.norm(p - o.centre) < max(o.size) for o in have[k]):
                    continue  # the eye this copy already shows
                if _set_mapped(parts[k], pose, plan, g, gi, s, parts[d], T, rgb, ctx, "pair",
                               f"borrowed from copy {d + 1}"):
                    need -= 1


def run_copies(mesh: trimesh.Trimesh, rgb: np.ndarray, alpha, spec: dict, karat: int = 18):
    """`run` for a photo of n copies (a pair of earrings): each mesh body gets the photo object it matches best
    (its own pose: one pose cannot fit two pieces, CB17's fused pair scored IoU 0.39), and stones and inlays are
    found and cut per copy with `per_copy`'s counts. Returns (Result over all copies, [(pose, regions, plan)]), or
    None when the photo and the mesh do not split into the same number of pieces (then `run` on the whole)."""
    import itertools
    import photo_map
    n = copies(spec)
    if n < 2:
        return None
    mask = photo_map.photo_mask(rgb, alpha)
    split = split_copies(mesh, mask, n)
    if split is None:
        return None
    parts, masks = split
    poses = {(i, j): photo_map.fit_pose(p, rgb, alpha, mask=m) for i, p in enumerate(parts) for j, m in enumerate(masks)}
    # a pair is mirror images: body A turned round has body B's outline, so the outlines tie (synthetic pair: 1.908
    # both ways); among the assignments whose outlines fit about as well, the one whose interior edges agree
    for i, p in enumerate(parts):
        dense = None
        for j in range(n):
            if poses[i, j].edge is None:
                import judge as J
                dense = dense or J.sample_surface(p, 300_000, 1)
                poses[i, j].edge = photo_map.edge_score(poses[i, j], rgb, *dense)
    perms = list(itertools.permutations(range(n)))
    fit = {q: sum(poses[i, j].photo_iou for i, j in enumerate(q)) for q in perms}
    perm = max((q for q in perms if fit[q] >= max(fit.values()) - COPY_IOU_TIE * n),
               key=lambda q: sum(poses[i, j].edge for i, j in enumerate(q)))
    spec1 = per_copy(spec, n)
    records = []
    for i, j in enumerate(perm):
        pose = poses[i, j]
        regions = detect(rgb, pose.mask, spec1)
        records.append((pose, regions, place(parts[i], pose, regions, spec1, None, rgb)))
    _lend_pair(parts, records, spec1, rgb)
    results = [build(p, plan, karat) for p, (_, _, plan) in zip(parts, records)]
    report = {"copies": [], "stones": [], "inlays": {}, "missing": [], "notes": [], "chips_dropped": 0, "cells": []}
    inl = []
    for k, (r, (pose, _, _)) in enumerate(zip(results, records), 1):
        report["copies"].append({"copy": k, "photo_iou": pose.photo_iou, "view": pose.view,
                                 "stones": len(r.stones), "inlays": r.report["inlays"]})
        report["stones"] += [{**s, "copy": k} for s in r.report["stones"]]
        report["missing"] += [{**m, "copy": k} for m in r.report["missing"]]
        report["notes"] += [f"copy {k}: {t}" for t in r.report["notes"]]
        report["chips_dropped"] += r.report["chips_dropped"]
        report["cells"] += [{**c, "copy": k} for c in r.report["cells"]]
        for mat, b in r.report["inlays"].items():
            t = report["inlays"].setdefault(mat, {**b, "cells": 0, "area_mm2": 0.0, "volume_mm3": 0.0})
            t["cells"] += b["cells"]
            t["area_mm2"] = round(t["area_mm2"] + b["area_mm2"], 3)
            t["volume_mm3"] = round(t["volume_mm3"] + b["volume_mm3"], 4)
        inl += [(f"copy {k} {name}", solid, meta) for name, solid, meta in r.inlays]
    out = trimesh.util.concatenate([r.mesh for r in results])
    res = Result(out, sum((r.settings for r in results), []), sum((r.stones for r in results), []), inl, report)
    return res, records
