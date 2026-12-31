"""Render-quality judge for the customer approval renders (PLAN Phase 3b exit, issue #63; ledger #31: no human
reviewers).

`judge.judge_render_quality` already measures exposure, sharpness, background and framing against ranges taken
from the designers' own studio renders. What those numbers cannot see is whether the picture *looks* like a
catalogue shot: a flat, shadowless lighting, the wrong metal colour, gems missing from their seats, a gem
floating outside the piece, z-fighting stripes or black faces. This module adds:

1. **Deterministic pre-checks** (`precheck`, no vision): resolution ≥ 1200 px on the long side, a non-empty
   frame, clipped highlights, image noise (background and object), and, when the renderer hands over gem and
   metal masks, gem pixels inside the metal silhouette (`gem_containment`). A failed pre-check is a REJECT
   whatever the vision judge says.
2. **A vision rubric** (`RENDER_RUBRIC`, 1–5 per criterion) scored by a pluggable provider, the same pattern as
   the design-match judge (`judge.RecordedVisionProvider` / `judge.AnthropicVisionProvider`, ledger #35:
   recorded Claude-session judgments during development, the API only at launch).
3. **One verdict** (`judge_render`): CATALOGUE / ACCEPTABLE / REJECT. CATALOGUE needs the vision rubric at
   catalogue level AND the calibrated metric ranges; without a vision judgment the best possible verdict is
   ACCEPTABLE, because the metrics alone rate a flat-lit or wrong-metal image as catalogue
   (analysis/RENDER_JUDGE_CALIBRATION.md).

Every threshold is set on the calibration in `analysis/RENDER_JUDGE_CALIBRATION.md`; change one only together
with a re-run of `analysis/render_judge/calibrate.py`.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Protocol, Sequence

import numpy as np
from PIL import Image
from scipy import ndimage

import judge as J
import model_answer

CATALOGUE, ACCEPTABLE, REJECT = "CATALOGUE", "ACCEPTABLE", "REJECT"
VERDICTS = (CATALOGUE, ACCEPTABLE, REJECT)

# ---------------------------------------------------------------------------------------------------------
# Deterministic pre-checks
# ---------------------------------------------------------------------------------------------------------

MIN_LONG_SIDE_PX = 1200  # catalogue images are shown full-screen and zoomed; renders are 2048 px
MIN_OBJECT_SHARE = 0.01  # object pixels / frame: below this the frame is empty (piece lost or far too small)
MAX_CLIP_HIGH = 0.06  # blown object pixels (> 0.98); designer max 0.021, metric range ceiling 0.043. Measurable only
# with an alpha channel (render PNGs are RGBA): on a flat white image blown metal merges into the background
MAX_BG_NOISE = 0.02  # gross-failure guard only: real catalogue renders reach 0.014 (contact shadows of the bangle)
MAX_OBJECT_NOISE = 0.027  # object high-frequency residual (MAD of image − median3): designer renders ≤ 0.023 (fine
# chains), Blender renders ≤ 0.012, grainy degraded copies ≥ 0.031
MIN_GEM_CONTAINED = 0.98  # share of gem pixels on or next to the metal silhouette (a floating gem fails)
GEM_CONTACT_PX = 0.006  # "next to": within this fraction of the long side (prong tips, gaps between claws)


def _rgb_alpha(img) -> tuple[np.ndarray, np.ndarray | None, tuple[int, int]]:
    """RGB in 0..1 (on white where transparent), alpha or None, and the ORIGINAL (w, h)."""
    if isinstance(img, np.ndarray):
        a = img.astype(float) / 255.0 if img.dtype == np.uint8 else img.astype(float)
        if a.ndim == 3 and a.shape[2] == 4:
            rgb, alpha = a[..., :3] * a[..., 3:] + (1 - a[..., 3:]), a[..., 3]
        else:
            rgb, alpha = a[..., :3], None
        return rgb, alpha, (a.shape[1], a.shape[0])
    rgb, alpha = J.load_rgb(img)
    return rgb, alpha, (rgb.shape[1], rgb.shape[0])


def object_noise(rgb: np.ndarray, mask: np.ndarray) -> float:
    """Per-pixel noise on the object: median absolute deviation of (luma − 3×3 median), robust to edges and
    texture. Sampling noise and fireflies raise it; a clean denoised render stays near the designers'."""
    luma = rgb @ np.array([0.2126, 0.7152, 0.0722])
    resid = luma - ndimage.median_filter(luma, size=3)
    inner = ndimage.binary_erosion(mask, iterations=2)
    if inner.sum() < 50:
        return 0.0
    r = resid[inner]
    return float(1.4826 * np.median(np.abs(r - np.median(r))))


SEAT_FILL = 0.4  # a stone covers at least this share of its own seat's opening; a loose one far less of a finger hole


def _seat_openings(gem_mask: np.ndarray, metal_mask: np.ndarray) -> np.ndarray:
    """The holes of the metal silhouette that a stone fills (`SEAT_FILL`): seats, not finger holes."""
    holes, n = ndimage.label(ndimage.binary_fill_holes(metal_mask) & ~metal_mask)
    if n == 0:
        return np.zeros_like(metal_mask)
    filled = ndimage.mean(gem_mask, holes, np.arange(1, n + 1))
    return np.isin(holes, 1 + np.nonzero(filled >= SEAT_FILL)[0])


def gem_containment(gem_mask: np.ndarray, metal_mask: np.ndarray, contact_px: float | None = None) -> float:
    """Share of gem pixels that belong to a held gem: on the metal silhouette, or part of a gem (connected gem region)
    that touches the metal within `contact_px`. A gem floating outside the piece or inside the finger hole (lost seat,
    wrong pose) lowers it; set gems in their seats and claws stay at ~1, also between two prongs, where the stone is
    open to the top (#162), and a stone that fills the opening it lies in. A larger hole is not metal: filling the whole
    silhouette counted a stone hanging in the finger hole as seated (RENDER-03). A gem in front of the metal looks held in any picture; its seat is measured in 3D
    (engine/final_check.py)."""
    gem_mask, metal_mask = gem_mask.astype(bool), metal_mask.astype(bool)
    if gem_mask.sum() == 0:
        return 1.0
    if contact_px is None:
        contact_px = GEM_CONTACT_PX * max(gem_mask.shape)
    holding = metal_mask | _seat_openings(gem_mask, metal_mask)
    near = ndimage.binary_dilation(holding, iterations=max(1, int(round(contact_px))))
    lab, n = ndimage.label(gem_mask)
    touching = np.unique(lab[near & gem_mask])
    seated = np.isin(lab, touching[touching > 0])
    return float((gem_mask & (near | seated)).sum() / gem_mask.sum())


@dataclass
class PreCheck:
    passed: bool
    failures: list
    values: dict


def precheck(img, gem_mask: np.ndarray | None = None, metal_mask: np.ndarray | None = None) -> PreCheck:
    """Hard, vision-free checks. Masks (booleans, the image's size) come from the renderer's object passes."""
    rgb, alpha, (w0, h0) = _rgb_alpha(img)
    vals, fails = {"long_side_px": max(w0, h0)}, []
    if max(w0, h0) < MIN_LONG_SIDE_PX:
        fails.append(f"resolution {max(w0, h0)} px < {MIN_LONG_SIDE_PX}")
    m = J.render_quality_metrics(rgb if isinstance(img, np.ndarray) else img)
    mask = J.object_mask(rgb, alpha)
    vals["object_share"] = round(float(mask.mean()), 4)
    if m.get("empty") or mask.mean() < MIN_OBJECT_SHARE:
        fails.append(f"empty frame (object {mask.mean():.3%} of the frame)")
        return PreCheck(False, fails, vals)
    vals["clip_high"], vals["bg_noise"] = round(m["clip_high"], 4), round(m["bg_noise"], 4)
    vals["object_noise"] = round(object_noise(rgb, mask), 4)
    if m["clip_high"] > MAX_CLIP_HIGH:
        fails.append(f"clipped highlights {m['clip_high']:.3f} > {MAX_CLIP_HIGH}")
    if m["bg_noise"] > MAX_BG_NOISE:
        fails.append(f"background noise {m['bg_noise']:.4f} > {MAX_BG_NOISE}")
    if vals["object_noise"] > MAX_OBJECT_NOISE:
        fails.append(f"object noise {vals['object_noise']:.4f} > {MAX_OBJECT_NOISE}")
    if gem_mask is not None and metal_mask is not None:
        c = gem_containment(gem_mask, metal_mask)
        vals["gem_contained"] = round(c, 4)
        if c < MIN_GEM_CONTAINED:
            fails.append(f"gem pixels outside the metal silhouette: {1 - c:.1%}")
    vals["metrics"] = {k: round(v, 4) for k, v in m.items()}
    return PreCheck(not fails, fails, vals)


# ---------------------------------------------------------------------------------------------------------
# The catalogue bar of #194 (ledger #52-#54)
# ---------------------------------------------------------------------------------------------------------

# The founder on renders-gold-v1 (2026-10-21): "the quality itself feels low", "as if it's very small resolution",
# "the mermaid render has many gaps". The bar a render must now clear, measured, before the vision rubric:
# - resolution: 3000 px or more on the long side, and the piece itself at least 2500 px across (the gold-v1 mermaid
#   was 2048 px with the piece 19 % of the frame);
# - framing: the piece's box fills at least 60 % of the frame;
# - a sculpted, contrasty metal (a dark studio with softboxes), not a washed, high-key flat gold: the mean luminance
#   on the piece in 0.45-0.70 (gold-v1 mermaid: 0.765), its p98-p2 range at least 0.75 (gold-v1: 0.675) and at most
#   20 % of it in near-white highlights (gold-v1: 27 %);
# - no seat left empty (`seat_check`).
# Ranges for `judge.judge_render_quality`, set on the catalogue-studio renders of #194 against the gold-v1 set (see
# analysis/REBUILD_RESULTS.md); they replace the high-key ranges for renders made in that studio.
CATALOGUE_MIN_LONG_SIDE_PX = 3000
CATALOGUE_MIN_PIECE_PX = 2500
CATALOGUE_MIN_FILL = 0.6
CATALOGUE_RANGES = {
    "object_luma": (0.45, 0.70),
    "clip_high": (0.0, 0.03),
    "clip_low": (0.0, 0.01),
    "dynamic_range": (0.75, 1.0),
    "sharpness": (0.15, 0.60),
    "bg_noise": (0.0, 0.0163),
    "bg_clutter": (0.0, 0.0038),
    "fill": (CATALOGUE_MIN_FILL, 0.95),
    "edge_touch": (0.0, 0.0196),
    "center_offset": (0.0, 0.08),
    "highlight": (0.01, 0.20),
    "saturation": (0.20, 0.65),
}
NEUTRAL_SATURATION = (0.0, 0.12)  # white gold (rhodium), platinum, silver


def catalogue_ranges(neutral: bool = False) -> dict:
    r = dict(CATALOGUE_RANGES)
    if neutral:
        r["saturation"] = NEUTRAL_SATURATION
    return r


def catalogue_precheck(img) -> PreCheck:
    """The resolution and framing part of the #194 bar: long side, the piece's own size in pixels, its fill."""
    rgb, alpha, (w0, h0) = _rgb_alpha(img)
    mask = J.object_mask(rgb, alpha)
    vals, fails = {"long_side_px": max(w0, h0)}, []
    ys, xs = np.nonzero(mask)
    if len(ys) == 0:
        return PreCheck(False, ["empty frame"], vals)
    piece = int(max(np.ptp(xs), np.ptp(ys)) + 1)
    fill = float((np.ptp(xs) + 1) * (np.ptp(ys) + 1) / (w0 * h0))
    vals.update(piece_px=piece, fill=round(fill, 4), object_share=round(float(mask.mean()), 4))
    if max(w0, h0) < CATALOGUE_MIN_LONG_SIDE_PX:
        fails.append(f"resolution {max(w0, h0)} px < {CATALOGUE_MIN_LONG_SIDE_PX}")
    if piece < CATALOGUE_MIN_PIECE_PX:
        fails.append(f"piece {piece} px across < {CATALOGUE_MIN_PIECE_PX}")
    if fill < CATALOGUE_MIN_FILL:
        fails.append(f"piece fills {fill:.0%} of the frame < {CATALOGUE_MIN_FILL:.0%}")
    return PreCheck(not fails, fails, vals)


def seat_check(seats_found: int, stones_placed: int, empty_seats: int, with_stones: bool = True,
               faults=()) -> PreCheck:
    """Founder, 2026-10-21: an empty seat renders as a gap. Seats found on the mesh vs stones placed in them: any
    empty seat in the with-stones option is not catalogue. The metal-only option shows its seats empty by design."""
    vals = {"seats_found": seats_found, "stones_placed": stones_placed, "empty_seats": empty_seats}
    said = [f"{empty_seats} of {seats_found} seats have no stone"] if empty_seats > 0 else []
    if with_stones and (said or faults):
        return PreCheck(False, said + list(faults), vals)
    return PreCheck(True, [], vals)


# ---------------------------------------------------------------------------------------------------------
# Vision rubric
# ---------------------------------------------------------------------------------------------------------

RENDER_CRITERIA = ("metal_realism", "gem_realism", "lighting", "background", "framing", "sharpness",
                   "artefacts")
RENDER_RUBRIC_VERSION = 1

RENDER_RUBRIC = """\
You are the render-quality judge of a jewelry design service. A customer approves this image before the piece
is cast, and it must look like a jewelry catalogue photograph: the white, high-key studio style of a
professional jewelry designer's product renders. You judge IMAGE QUALITY only, not whether you like the design.

You are told the METAL that was ordered (e.g. "18k yellow gold", "18k white gold", "platinum") and whether the
piece has stones. Score each criterion 1-5:

metal_realism  5 = reads unmistakably as polished cast metal OF THE ORDERED COLOUR: bright specular highlights,
                   dark reflections that follow the form, crisp edges between them.
               4 = clearly metal of the right colour; reflections a little simple.
               3 = metal, but dull, plastic-like, or the colour is off (gold too green/orange, white metal
                   tinted).
               2 = looks painted/matte or grey; or a DIFFERENT metal from the one ordered (yellow vs white vs
                   rose).
               1 = not readable as metal.
gem_realism    stones present: 5 = brilliant, faceted, light return and fire, sitting in their seats; 4 = clear
                   gems, slightly dark; 3 = grey/glassy but readable; 2 = flat, opaque, or some stones visibly
                   MISSING from empty seats/prongs; 1 = gems absent, floating, or broken.
               no stones in the piece: null (and empty seats/prongs then count against artefacts).
lighting       5 = studio light: soft key, fill and rim; shape modelled by light and shadow; highlights on the
                   edges; 4 = good, slightly flat or slightly hot; 3 = FLAT (little shading, low contrast) or
                   too dark/too bright; 2 = shape hard to read; 1 = black or blown out.
background     5 = clean white/very light seamless studio background, at most a soft contact shadow;
                   3 = visible gradient banding, stray marks, grey cast; 1 = cluttered, dark or noisy.
framing        5 = the whole piece in frame, centred, filling a sensible part of the frame, a hero angle;
                   3 = small, off-centre or an awkward angle; 1 = CROPPED (part of the piece cut off) or lost.
sharpness      5 = crisp edges and fine detail; 3 = soft, slightly blurred or grainy; 1 = blurred or noisy.
artefacts      5 = none; 4 = a tiny flaw only seen when zoomed; 3 = a visible flaw (small hole, faceting on a
                   smooth surface, a seam); 2 = obvious flaw: black/inverted faces, z-fighting stripes,
                   holes, floating parts, a gem outside the piece, debris, a support plate; 1 = broken image.

Then give verdict CATALOGUE (fit for a catalogue page as is), ACCEPTABLE (fit to show the customer, not
catalogue quality) or REJECT (must not be shown), a short reason, and list the defects you see.

Return JSON: {"metal_realism": 1-5, "gem_realism": 1-5 or null, "lighting": 1-5, "background": 1-5,
"framing": 1-5, "sharpness": 1-5, "artefacts": 1-5, "verdict": "CATALOGUE|ACCEPTABLE|REJECT",
"reason": "...", "defects": ["..."]}
"""

_S15 = {"type": "integer", "enum": [1, 2, 3, 4, 5]}
RENDER_RUBRIC_JSON_SCHEMA = {
    "type": "object",
    "properties": {**{k: _S15 for k in RENDER_CRITERIA},
                   "gem_realism": {"anyOf": [_S15, {"type": "null"}]},
                   "verdict": {"type": "string", "enum": list(VERDICTS)},
                   "reason": {"type": "string"},
                   "defects": {"type": "array", "items": {"type": "string"}}},
    "required": [*RENDER_CRITERIA, "verdict", "reason", "defects"],
    "additionalProperties": False,
}

# Calibrated on analysis/RENDER_JUDGE_CALIBRATION.md (designer studio renders vs degraded copies):
CATALOGUE_MIN = 4  # every criterion at least this for CATALOGUE
CATALOGUE_MEAN = 4.3  # and the mean at least this
REJECT_AT = 2  # any criterion at or below this → REJECT


@dataclass
class RenderJudgment:
    scores: dict  # criterion → 1..5, gem_realism may be None (no stones)
    verdict: str  # the judge's own overall call (recorded; the engine decides by `render_rubric_verdict`)
    reason: str = ""
    defects: list = field(default_factory=list)
    provider: str = ""

    @property
    def used(self) -> dict:
        return {k: v for k, v in self.scores.items() if v is not None}

    @property
    def mean(self) -> float:
        u = self.used
        return sum(u.values()) / len(u)


def parse_render_judgment(data: dict, provider: str = "") -> RenderJudgment:
    scores = {}
    for k in RENDER_CRITERIA:
        v = data.get(k)
        if v is None and k == "gem_realism":
            scores[k] = None
            continue
        if v is None:
            raise ValueError(f"missing {k}")
        v = int(v)
        if not 1 <= v <= 5:
            raise ValueError(f"{k}={v} outside 1..5")
        scores[k] = v
    verdict = data.get("verdict", "")
    if verdict not in VERDICTS:
        raise ValueError(f"bad verdict {verdict!r}")
    return RenderJudgment(scores, verdict, data.get("reason", ""), list(data.get("defects") or []), provider)


def render_rubric_verdict(j: RenderJudgment) -> str:
    """Deterministic verdict from the scores, so every provider is held to the same calibrated standard."""
    u = j.used
    if min(u.values()) <= REJECT_AT:
        return REJECT
    if min(u.values()) >= CATALOGUE_MIN and j.mean >= CATALOGUE_MEAN:
        return CATALOGUE
    return ACCEPTABLE


class RenderVisionProvider(Protocol):
    name: str

    def judge_render(self, image: Image.Image, metal: str, has_stones: bool,
                     key: str | None = None) -> RenderJudgment: ...


class RecordedRenderProvider:
    """Replays render judgments recorded as data ({key: {criterion: score, ..., verdict, reason, defects}},
    optionally under "judgments"). Calibration, offline tests and audits."""

    def __init__(self, path_or_dict, name: str = "recorded"):
        self.name = name
        if isinstance(path_or_dict, dict):
            data = path_or_dict
        else:
            with open(path_or_dict, encoding="utf-8") as f:
                data = json.load(f)
        self.data = data.get("judgments", data)

    def judge_render(self, image, metal: str = "", has_stones: bool = False, key: str | None = None):
        if key not in self.data:
            raise KeyError(f"no recorded render judgment for {key!r}")
        rec = self.data[key]
        return parse_render_judgment(rec, rec.get("judge", self.name))


class AnthropicRenderProvider:
    """Production provider: Claude through the Anthropic API with RENDER_RUBRIC and a JSON-schema output. Needs
    ANTHROPIC_API_KEY at launch (ledger #35); `anthropic` is imported lazily."""

    def __init__(self, model: str = "claude-opus-5-6", effort: str = "high", client=None):
        self.model, self.effort, self.name = model, effort, f"anthropic:{model}"
        self._client = client

    def build_request(self, image: Image.Image, metal: str, has_stones: bool) -> dict:
        content = [{"type": "text", "text": f"Ordered metal: {metal}. Stones in the piece: "
                                            f"{'yes' if has_stones else 'no'}."},
                   {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                "data": J._png_b64(image, 1568)}},
                   {"type": "text", "text": "Score this render with the rubric."}]
        return {"model": self.model, "max_tokens": 8000, "system": RENDER_RUBRIC,
                "thinking": {"type": "adaptive"},
                "output_config": {"effort": self.effort,
                                  "format": {"type": "json_schema", "schema": RENDER_RUBRIC_JSON_SCHEMA}},
                "messages": [{"role": "user", "content": content}]}

    def judge_render(self, image, metal: str, has_stones: bool, key: str | None = None) -> RenderJudgment:
        if self._client is None:
            import anthropic
            self._client = anthropic.Anthropic()

        def create(**request):
            resp = self._client.messages.create(**request)
            if usage := os.environ.get('JOB_PICTURE_USAGE'):               # engine/job_cost.py: paid for, whatever it says
                with open(usage, 'a', encoding='utf-8') as f:
                    f.write(json.dumps(resp.usage.model_dump()) + '\n')
            return resp

        return model_answer.ask(create, self.build_request(image, metal, has_stones),
                                lambda text: parse_render_judgment(json.loads(text), self.name), "render judge")[0]


# ---------------------------------------------------------------------------------------------------------
# Combined verdict
# ---------------------------------------------------------------------------------------------------------


@dataclass
class RenderVerdict:
    verdict: str  # CATALOGUE / ACCEPTABLE / REJECT
    reasons: list
    signals: dict


def judge_render(img, vision: RenderJudgment | None = None, ranges: dict | None = None,
                 gem_mask: np.ndarray | None = None, metal_mask: np.ndarray | None = None) -> RenderVerdict:
    """One verdict for one render.
    - a failed pre-check → REJECT;
    - the vision rubric decides when present; CATALOGUE also needs the calibrated metric ranges
      (`ranges`, default `judge.RENDER_RANGES`; pass `render.judge_ranges(metal)[0]` for metal-aware ranges),
      otherwise it is capped at ACCEPTABLE;
    - without vision: metrics in range → ACCEPTABLE (never CATALOGUE), out of range → REJECT."""
    if isinstance(img, np.ndarray) and img.ndim == 3 and img.shape[2] == 4:  # RGBA array → RGB on white
        img = (_rgb_alpha(img)[0] * 255).round().astype(np.uint8)
    pc = precheck(img, gem_mask, metal_mask)
    sig: dict = {"precheck": {"passed": pc.passed, "failures": pc.failures, "values": pc.values}}
    if not pc.passed:
        return RenderVerdict(REJECT, list(pc.failures), sig)
    q = J.judge_render_quality(img, J.RENDER_RANGES if ranges is None else ranges)
    sig["metrics"] = {"verdict": q.verdict, "failures": q.failures}
    if vision is None:
        if q.verdict == "catalogue":
            return RenderVerdict(ACCEPTABLE, ["no vision judgment: metrics alone cannot certify catalogue"], sig)
        return RenderVerdict(REJECT, list(q.failures), sig)
    v = render_rubric_verdict(vision)
    sig["vision"] = {"verdict": v, "own_verdict": vision.verdict, "scores": vision.scores,
                     "mean": round(vision.mean, 3), "defects": vision.defects, "provider": vision.provider}
    reasons = [f"{k}={s}" for k, s in vision.used.items() if s < CATALOGUE_MIN] + list(vision.defects)
    if v == CATALOGUE and q.verdict != "catalogue":
        return RenderVerdict(ACCEPTABLE, reasons + q.failures, sig)
    return RenderVerdict(v, reasons, sig)


def design_render_verdict(view_verdicts: Sequence[RenderVerdict]) -> str:
    """A design's render verdict. REJECT views are never offered to the customer (render_job drops them), so:
    - CATALOGUE when the hero (first) view is CATALOGUE and at least 75 % of ALL its views are CATALOGUE
      (render.design_verdict's rule);
    - ACCEPTABLE when at least one view can be offered but the catalogue bar is missed;
    - REJECT when no view can be offered."""
    vs = [x.verdict for x in view_verdicts]
    if not vs or all(v == REJECT for v in vs):
        return REJECT
    if vs[0] == CATALOGUE and vs.count(CATALOGUE) >= 0.75 * len(vs):
        return CATALOGUE
    return ACCEPTABLE


# ---------------------------------------------------------------------------------------------------------
# The Matrix Gold / Rhino bar (#296): the LOOK of a catalogue jewellery render, measured the same way on our
# renders and on public Matrix Gold / Rhino + V-Ray / KeyShot renders (analysis/render_library/, reference only)
# ---------------------------------------------------------------------------------------------------------

def _hsv(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    mx, mn = rgb.max(-1), rgb.min(-1)
    d = mx - mn
    s = np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0.0)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    dd = np.maximum(d, 1e-6)
    h = np.where(mx == r, ((g - b) / dd) % 6, np.where(mx == g, (b - r) / dd + 2, (r - g) / dd + 4)) * 60.0
    return h, s, mx


OUTLINE_STEP = 0.02  # colour step (largest channel) across the piece's edge that an eye still sees


def outline_visible(rgb: np.ndarray, mask: np.ndarray) -> float:
    """Share of the piece's outline where the picture really changes from just outside to just inside it. A blank frame
    with a perfect object mask has none."""
    r = max(2, mask.shape[1] // 256)
    inner, outer = ndimage.binary_erosion(mask, iterations=r), ndimage.binary_dilation(mask, iterations=r)
    edge = mask & ~ndimage.binary_erosion(mask)
    if not edge.any():
        return 0.0

    def nearest(where):
        return ndimage.distance_transform_edt(~where, return_distances=False, return_indices=True)
    i, o = nearest(inner), nearest(~outer)
    ys, xs = np.nonzero(edge)
    a, b = rgb[i[0][ys, xs], i[1][ys, xs]], rgb[o[0][ys, xs], o[1][ys, xs]]
    return float((np.abs(a - b).max(-1) > OUTLINE_STEP).mean())


DARK_FLAT_V = 0.55  # polished metal under this value reads olive or brown, not as its metal (the metals' hue holds)
DARK_FLAT_SLOPE = 0.002  # value per pixel at DARK_FLAT_PX: under it the tone is one even face, not a reflection's edge
DARK_FLAT_PX = 512  # the long side it is measured at, so a picture's size does not change what is "even"


def dark_flat(val: np.ndarray, metal: np.ndarray) -> float:
    """Share of the metal that is dark AND one even tone: a flat polished face that mirrors a gap in the studio's light.
    A dark reflection on a curved surface runs into light and does not count."""
    scale = DARK_FLAT_PX / max(val.shape)
    size = (round(val.shape[1] * scale), round(val.shape[0] * scale))
    if scale < 1:
        val = np.asarray(Image.fromarray(val.astype(np.float32), "F").resize(size, Image.BOX))
        metal = np.asarray(Image.fromarray(metal.astype(np.float32), "F").resize(size, Image.BOX)) > 0.5
    if not metal.any():
        return 0.0
    slope = np.hypot(*np.gradient(ndimage.gaussian_filter(val.astype(float), 1.0)))
    even = ndimage.binary_opening((val < DARK_FLAT_V) & (slope < DARK_FLAT_SLOPE) & metal, iterations=2)
    return float(even.sum() / metal.sum())


def look_metrics(img, mask: np.ndarray | None = None, neutral: bool = False, metal: np.ndarray | None = None) -> dict:
    """What makes a render read as a Matrix Gold / V-Ray catalogue shot, as numbers:
    - fill_side: the piece's box over the frame on its tighter side (the piece fills 70-80 %);
    - bg_level / bg_spread: the background's median luma and its 5-95 % spread (light grey-white, seamless);
    - metal_hue / metal_sat: median hue (deg) and saturation of the metal's mid-tones (V 0.35-0.85): rich gold,
      not khaki or lemon (yellow and rose only);
    - metal_contrast: V range p5-p95 on the metal; dark_share / bright_share: metal at V < 0.35 / > 0.9 (the
      dark and white bands of polished metal in a softbox studio);
    - dark_flat: metal that is dark and one even tone (`dark_flat`);
    - shadow: how much the contact shadow darkens the background just under the piece (0 = none);
    - noise: the object's high-frequency residual (grain);
    - outline: the share of the piece's outline the picture shows.
    `metal`: the pixels where the renderer saw metal. The metal is then measured on all of them, whatever their colour;
    without it (reference photos) it is guessed by saturation, and black or grey pixels drop out of the measure."""
    rgb, alpha, (w0, h0) = _rgb_alpha(img)
    m = J.object_mask(rgb, alpha) if mask is None else np.asarray(mask, bool)
    if m.shape != rgb.shape[:2]:
        m = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize(rgb.shape[1::-1]), bool)
    out = {}
    ys, xs = np.nonzero(m)
    if len(ys) == 0:
        return {"empty": True}
    h, w = m.shape
    out["fill_side"] = round(float(max(np.ptp(xs) / w, np.ptp(ys) / h)), 4)
    y = rgb @ np.array([0.2126, 0.7152, 0.0722])
    bgm = ~ndimage.binary_dilation(m, iterations=max(2, w // 100))
    if bgm.any():
        out["bg_level"] = round(float(np.median(y[bgm])), 4)
        lo, hi = np.percentile(y[bgm], [5, 95])
        out["bg_spread"] = round(float(hi - lo), 4)
        # contact shadow: the darkest background band just under the piece's bottom
        y1 = ys.max()
        band = bgm[min(h - 1, y1 - h // 40): min(h, y1 + h // 25), xs.min(): xs.max() + 1]
        yb = y[min(h - 1, y1 - h // 40): min(h, y1 + h // 25), xs.min(): xs.max() + 1][band]
        out["shadow"] = round(float(out["bg_level"] - np.percentile(yb, 5)), 4) if yb.size > 20 else 0.0
    hue, sat, val = _hsv(rgb)
    if metal is None:
        metal = m & ((sat > 0.18) if not neutral else (sat < 0.25))
    else:  # one pixel in from the edge, where the metal mixes with the background and the stones
        out["outline"] = round(outline_visible(rgb, m), 4)
        metal = ndimage.binary_erosion(np.asarray(metal, bool), iterations=1)
    if metal.sum() > 50:
        v = val[metal]
        mid = (v > 0.35) & (v < 0.85)
        if mid.sum() > 20:
            out["metal_hue"] = round(float(np.median(hue[metal][mid])), 2)
            out["metal_sat"] = round(float(np.median(sat[metal][mid])), 4)
        p5, p95 = np.percentile(v, [5, 95])
        out["metal_contrast"] = round(float(p95 - p5), 4)
        out["dark_share"] = round(float((v < 0.35).mean()), 4)
        out["bright_share"] = round(float((v > 0.9).mean()), 4)
        out["dark_flat"] = round(dark_flat(val, metal), 4)
    out["noise"] = round(object_noise(rgb, m), 4)
    return out


# Ranges a catalogue render's look must fall in. Set from the public Matrix Gold / Rhino + V-Ray / KeyShot ring
# renders measured by analysis/render_library/calibrate_refs.py (min-max of the references, widened by the
# margin recorded there); until a calibration run is recorded they are the provisional values below, read off the
# trade's catalogue look (white seamless background, rich gold, dark and white bands, a soft contact shadow).
MATRIX_RANGES = {
    "fill_side": (0.62, 0.92),
    "bg_level": (0.86, 1.0),
    "metal_hue": (30.0, 46.0),
    "metal_sat": (0.42, 0.80),
    "metal_contrast": (0.45, 1.0),
    "dark_share": (0.04, 0.55),
    "bright_share": (0.01, 0.40),
    "noise": (0.0, 0.02),
}
MATRIX_RANGES_ROSE = {**MATRIX_RANGES, "metal_hue": (10.0, 32.0), "metal_sat": (0.30, 0.75)}
MATRIX_SKIP_NEUTRAL = ("metal_hue", "metal_sat")  # white gold: colour bounds do not apply


# Which bounds BLOCK a render. Only fill and background used to: a black, a flat, a noisy and a wrongly coloured render
# all passed (RENDER-02). These are the wide limits of what is still a picture of the ordered metal, set between every
# correct render of the #296 studio measured in analysis/RENDER_CHECK.md and the planted failures of
# test_render_check.py; the catalogue look (MATRIX_RANGES) stays an advisory until its reference calibration (#340).
MATRIX_BLOCKING = {"fill_side", "bg_level"}
MATRIX_LIMITS = {
    "dark_share": (0.0, 0.40),  # black or unlit metal (correct pictures measured: 0.37 at most)
    "metal_contrast": (0.12, 1.0),  # flat, reflectionless metal; a plate that faces the lens is calm, never even
    "noise": (0.0, 0.02),  # grain
    # a dark, even face: 0.07 to 0.18 on the pictures that showed it (gold read as olive-brown), 0.023 at most on good
    # ones (analysis/RENDER_CHECK.md)
    "dark_flat": (0.0, 0.045),
    "outline": (0.60, 1.0),  # the piece is not in the picture
}
# degrees; disjoint, so one gold never passes as the other: the reddest yellow (22k) reads 37.0, the yellowest rose
# (22k) 31.0
MATRIX_HUE = {"yellow": (34.0, 50.0), "rose": (8.0, 34.0)}
MATRIX_SAT_FLOOR = {"yellow": 0.35, "rose": 0.25}
WHITE_SAT_MAX = 0.12  # rhodium white: any more colour is another metal
# Each stone group of a view, on its own pixels, against the look it was ordered with (RJ-08). Floors are set well
# under every library stone and real piece measured (analysis/RENDER_CHECK.md) and above a black, grey or pink one.
STONE_MIN_PX = 30  # fewer pixels say nothing about a colour
STONE_HUE_TOL = 30.0  # degrees from the library colour
STONE_MIN_SAT = 0.04  # a coloured stone that reads grey
STONE_NEUTRAL_MAX_SAT = 0.25  # a white, grey or black stone that reads coloured (pink)
STONE_MIN_V = 0.15  # painted black
STONE_CLEAR_MIN_V = 0.45  # a colourless transparent stone that reads grey
STONE_MIN_SPREAD = 0.07  # V p95-p5: no facet and no highlight, one flat paint
STONE_CLEAR_MIN_SPREAD = 0.10  # a colourless cut stone is never that even
STONE_BLACK_V = 0.1
STONE_BLACK_MAX = 0.10  # colourless transparent: share of the group's pixels that are black
STONE_BLACK_ONE_MAX = 0.25  # the same of one stone (or one touching group): the medians do not see it


def stone_failures(rgb: np.ndarray, mask: np.ndarray, look: dict) -> list[str]:
    """rgb (0-1) inside `mask` against `look` (bench.finish.material of the stone). Judged per stone group: one grey or
    wrongly coloured stone among many of its kind does not move the medians; a black clear one is counted by itself."""
    if mask.sum() < STONE_MIN_PX:
        return []
    hue, sat, val = (x[mask] for x in _hsv(rgb))
    linear = np.array(look["Base Color"][:3])
    srgb = np.where(linear <= 0.0031308, 12.92 * linear, 1.055 * linear ** (1 / 2.4) - 0.055)
    want_hue, want_sat, want_v = (float(x[0, 0]) for x in _hsv(srgb[None, None]))
    clear, dark = "Transmission Weight" in look, want_v < 0.2
    coloured = want_sat >= 0.075 and not dark
    s, v = float(np.median(sat)), float(np.median(val))
    spread = float(np.percentile(val, 95) - np.percentile(val, 5))
    fails = []
    if coloured:
        angle = np.deg2rad(hue)
        off = (np.rad2deg(np.arctan2(np.sin(angle).mean(), np.cos(angle).mean())) - want_hue + 180) % 360 - 180
        if s < STONE_MIN_SAT:
            fails.append(f"grey: saturation {s:.2f} < {STONE_MIN_SAT}")
        elif abs(off) > STONE_HUE_TOL:
            fails.append(f"hue {off:+.0f} degrees from its colour")
    elif s > STONE_NEUTRAL_MAX_SAT:
        fails.append(f"coloured: saturation {s:.2f} > {STONE_NEUTRAL_MAX_SAT}")
    floor = STONE_CLEAR_MIN_V if clear and not coloured else STONE_MIN_V
    if not dark and v < floor:
        fails.append(f"black or unlit: value {v:.2f} < {floor}")
    least = STONE_CLEAR_MIN_SPREAD if clear and not coloured and not dark else STONE_MIN_SPREAD
    if (clear or dark) and spread < least:
        fails.append(f"flat: value spread {spread:.2f} < {least}")
    if clear and not coloured and not dark:
        black = rgb.max(-1) < STONE_BLACK_V
        groups, n = ndimage.label(mask)
        one = max((float(black[groups == i].mean()) for i in range(1, n + 1) if (groups == i).sum() > STONE_MIN_PX),
                  default=0.0)
        if black[mask].mean() > STONE_BLACK_MAX or one > STONE_BLACK_ONE_MAX:
            fails.append(f"black in part: {float(black[mask].mean()):.2f} of all, {one:.2f} of one")
    return fails


def _blocking(metrics: dict, colour: str) -> list[str]:
    fails = []
    limits = dict(MATRIX_LIMITS)
    if colour in MATRIX_HUE:
        limits |= {"metal_hue": MATRIX_HUE[colour], "metal_sat": (MATRIX_SAT_FLOOR[colour], 1.0)}
    else:
        limits["metal_sat"] = (0.0, WHITE_SAT_MAX)
    for k, (lo, hi) in limits.items():
        v = metrics.get(k)
        if v is None and k in ("metal_hue", "metal_sat"):
            fails.append(f"no {colour} gold colour on the piece (no metal mid-tones)")
        elif v is not None and not lo <= v <= hi:
            fails.append(f"{k} {v} outside [{lo}, {hi}] for {colour} gold")
    return list(dict.fromkeys(fails))


def matrix_check(metrics: dict, colour: str = "yellow") -> PreCheck:
    """The look metrics of one view. failures: outside the limits of a picture of the ordered metal (`_blocking`, and
    MATRIX_BLOCKING of the catalogue look); values['advisories']: outside the rest of MATRIX_RANGES (rose: its
    hue/saturation; white: no colour bounds)."""
    if metrics.get("empty"):
        return PreCheck(False, ["empty frame: no piece in the picture"], dict(metrics) | {"advisories": []})
    rng = MATRIX_RANGES_ROSE if colour == "rose" else MATRIX_RANGES
    fails, adv = _blocking(metrics, colour), []
    blocked = {f.split(" ")[0] for f in fails}
    for k, (lo, hi) in rng.items():
        if k in blocked or (colour == "white" and k in MATRIX_SKIP_NEUTRAL):
            continue
        v = metrics.get(k)
        if v is None or lo <= v <= hi:
            continue
        msg = f"{k} {v} outside [{lo}, {hi}]"
        (fails if k in MATRIX_BLOCKING else adv).append(msg)
    return PreCheck(not fails, fails, dict(metrics) | {"advisories": adv})
