"""Is this the face in the photo? Landmarks, creases and planes of a build, measured through the photo's camera.

    seen = figure.see(cam, trimesh.util.concatenate([metal, *fills, *stones]))   # what the eye sees: enamel is no groove
    rep = check(cam, seen, marks={'nose tip': Mark((212, 330), at=(x, y, z))},
                creases={'mouth': Crease(mouth_px)}, planes={'cheek': cheek_px})
    print(table(rep)); overlay(photo, rep).save('face.png')

`figure.compare_lines` asks how near any line of the build is, so a build covered in ripples passes. Here a crease counts
only where the surface turns or steps ACROSS the traced line, sharply enough, and `chance` says how often the same is
found 2.5 mm beside it: a crease share means something only when it is well above its chance.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

from .figure import Seen, _dense
from .trace import _photo

MARK_MM = 0.4            # a landmark farther than this from the photo's is another face
CREASE_MM = 0.35         # ... and so is a crease
FLAT_MM = 0.12           # rms of a plane's depth from a flat one
FOUND = 0.8              # share of a traced crease that must be on the build
REACH_MM = 1.2           # how far beside the traced line a crease is looked for
WIDTH_MM = 0.3           # the surface's turn is read over this width
TURN_DEG = 28.0          # ... and must be at least this: a radius under 0.6 mm reads as a line, a wider one as a swell
STEP_MM = 0.2            # or the depth steps by this much over the same width (a lid, a lip, the outline)
CHANCE_MM = 2.5          # the line is moved this far (past its own reach) to see what an unrelated place gives
HIDDEN_MM = 0.25         # a landmark this far behind or before what the lens sees is not on the build's surface


@dataclass(frozen=True)
class Mark:
    """A landmark: its pixel on the photo and the point of the build that is meant to be it (mm, piece frame)."""
    px: tuple[float, float]
    at: tuple[float, float, float]
    tol_mm: float = MARK_MM


@dataclass(frozen=True)
class Crease:
    """A line traced on the photo (pixels) and how sharp the photo shows it."""
    px: object
    turn_deg: float = TURN_DEG
    tol_mm: float = CREASE_MM


def check(cam, seen: Seen, marks: dict | None = None, creases: dict | None = None, planes: dict | None = None) -> dict:
    """marks: name → Mark; creases: name → Crease; planes: name → polygon in photo pixels, or (polygon, tol_mm).
    Every entry of the result has `ok`; `failing` lists the ones that are not, worst kind first."""
    if not (marks or creases or planes):
        raise ValueError('nothing to check: give marks, creases or planes')
    rep = dict(marks={n: _mark(cam, seen, m) for n, m in (marks or {}).items()},
               creases={n: _crease(cam, seen, c) for n, c in (creases or {}).items()},
               planes={n: _plane(cam, seen, p) for n, p in (planes or {}).items()})
    rep['failing'] = [f'{kind[:-1]} {name}' for kind in ('marks', 'creases', 'planes')
                      for name, v in rep[kind].items() if not v['ok']]
    return rep


def table(rep: dict) -> str:
    """One line per landmark, crease and plane: what a builder reads after each change."""
    out = [f"{'ok ' if v['ok'] else 'OFF'} mark   {n}: {v['miss_mm']:.2f} mm{'' if v['visible'] else ', hidden'}"
           for n, v in rep['marks'].items()]
    for n, v in rep['creases'].items():
        off = 'not there' if v['p50_mm'] is None else f"off {v['p50_mm']:.2f} / {v['p90_mm']:.2f} mm, turn {v['turn_deg']:.0f} deg"
        out.append(f"{'ok ' if v['ok'] else 'OFF'} crease {n}: {v['found']:.0%} found (chance {v['chance']:.0%}), {off}")
    out += [f"{'ok ' if v['ok'] else 'OFF'} plane  {n}: rms {v['rms_mm']:.2f} mm" for n, v in rep['planes'].items()]
    return '\n'.join(out)


def overlay(photo, rep: dict, k: float = 2.0) -> Image.Image:
    """The photo with the findings: traced creases green where the build has them and red where not, a blue dot where the
    build's crease really runs; each landmark as traced (green or red) with a line to where the build has it."""
    im = _photo(photo)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.BICUBIC).convert('RGB')
    draw = ImageDraw.Draw(im)

    def dot(p, colour, r=2.5):
        x, y = np.asarray(p, float) * k
        draw.ellipse([x - r, y - r, x + r, y + r], fill=colour)
    for v in rep['creases'].values():
        for p, hit in zip(v['samples_px'], v['built_px']):
            dot(p, (0, 170, 0) if hit is not None else (230, 0, 0))
            if hit is not None:
                dot(hit, (30, 60, 255), 1.5)
    for v in rep['marks'].values():
        colour = (0, 170, 0) if v['ok'] else (230, 0, 0)
        draw.line([*(np.asarray(v['px'], float) * k), *(np.asarray(v['built_px'], float) * k)], fill=colour, width=2)
        dot(v['px'], colour, 5)
    return im


# ---------------------------------------------------------------- the three measures

def _mark(cam, seen: Seen, mark: Mark) -> dict:
    u, z = cam.project(np.asarray(mark.at, float))
    miss = float(np.linalg.norm(u - mark.px) / cam.px_per_mm)
    i, j = np.floor(u[::-1] * seen.k).astype(int)
    near = seen.depth[max(i - 1, 0):i + 2, max(j - 1, 0):j + 2]
    visible = bool((np.abs(near - z) < HIDDEN_MM).any())          # on what the lens sees: neither under it nor in air
    return dict(miss_mm=round(miss, 3), visible=visible, ok=visible and miss <= mark.tol_mm,
                px=tuple(map(float, mark.px)), built_px=tuple(map(float, u)))


def _sample(seen: Seen, px: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Depth (NaN: nothing) and normal at photo pixels, of any shape."""
    at = np.moveaxis(px * seen.k, -1, 0)[::-1] - 0.5
    hole = ndi.map_coordinates((~np.isfinite(seen.depth)).astype(float), at, order=0, mode='nearest') > 0.5
    z = ndi.map_coordinates(np.nan_to_num(seen.depth), at, order=0, mode='nearest')
    n = np.stack([ndi.map_coordinates(seen.normal[..., c], at, order=0, mode='nearest') for c in range(3)], -1)
    return np.where(hole, np.nan, z), n


def _across(cam, seen: Seen, px: np.ndarray, normal: np.ndarray, turn_deg: float) -> tuple[np.ndarray, np.ndarray]:
    """For each sample of a line, the offset (px, signed, along the line's normal) of the nearest crease of the build
    (NaN: none within reach) and how sharply the surface turns there (deg)."""
    half = WIDTH_MM / 2 * cam.px_per_mm
    step = 1 / seen.k
    offsets = np.arange(-REACH_MM * cam.px_per_mm, REACH_MM * cam.px_per_mm + step / 2, step)
    at = px[:, None] + normal[:, None] * offsets[None, :, None]
    (za2, _), (za, na), (zb, nb), (zb2, _) = (_sample(seen, at + s * half * normal[:, None]) for s in (-3, -1, 1, 3))
    turn = np.degrees(np.arccos(np.clip((na * nb).sum(-1), -1, 1)))
    on_a, on_b = np.isfinite(za), np.isfinite(zb)
    turn = np.where(on_a & on_b, turn, 0.0)
    # a step is more than the slope on both sides: a flank seen at a slant falls evenly and is no line
    slope = np.fmax(np.abs(za - za2), np.abs(zb2 - zb))
    jump = np.abs(zb - za) - np.nan_to_num(slope) > STEP_MM
    turn = np.where(jump | (on_a != on_b), np.maximum(turn, 90.0), turn)
    strong = turn >= turn_deg
    # a crease is the middle of a run of strong samples, not its near edge
    mid = np.full(strong.shape, np.inf)
    for row, line in enumerate(strong):
        runs, n = ndi.label(line)
        for r in range(1, n + 1):
            i = np.flatnonzero(runs == r)
            w = turn[row, i] - turn_deg + 1e-6
            best = int(round(float((i * w).sum() / w.sum())))
            mid[row, best] = abs(offsets[best])
    pick = mid.argmin(1)
    rows = np.arange(len(px))
    found = np.isfinite(mid[rows, pick])
    return np.where(found, offsets[pick], np.nan), np.where(found, turn[rows, pick], np.nan)


def _crease(cam, seen: Seen, crease: Crease) -> dict:
    px = np.asarray(crease.px, float)
    if px.ndim != 2 or len(px) < 2:
        raise ValueError(f'a crease needs two points or more, got shape {px.shape}')
    q = _dense(px, 2.0)
    t = np.gradient(q, axis=0)
    normal = np.stack([-t[:, 1], t[:, 0]], 1) / np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    off, turn = _across(cam, seen, q, normal, crease.turn_deg)
    ppm = cam.px_per_mm
    hit = np.isfinite(off)
    beside = [np.isfinite(_across(cam, seen, q + s * CHANCE_MM * ppm * normal, normal, crease.turn_deg)[0]).mean()
              for s in (-1, 1)]
    mm = np.abs(off[hit]) / ppm
    out = dict(found=round(float(hit.mean()), 3), chance=round(float(np.mean(beside)), 3),
               p50_mm=round(float(np.median(mm)), 3) if hit.any() else None,
               p90_mm=round(float(np.percentile(mm, 90)), 3) if hit.any() else None,
               turn_deg=round(float(np.median(turn[hit])), 1) if hit.any() else None,
               samples_px=q, built_px=[p + o * n if h else None for p, o, n, h in zip(q, off, normal, hit)])
    out['ok'] = bool(out['found'] >= FOUND and out['p90_mm'] <= crease.tol_mm)
    return out


def _plane(cam, seen: Seen, spec) -> dict:
    polygon, tol = spec if isinstance(spec, tuple) else (spec, FLAT_MM)
    if len(polygon) < 3:
        raise ValueError(f'a plane needs three corners, got {len(polygon)}')
    mask = Image.new('1', seen.depth.shape[::-1], 0)
    ImageDraw.Draw(mask).polygon([tuple(p) for p in np.asarray(polygon, float) * seen.k], fill=1)
    i, j = np.nonzero(np.asarray(mask) & np.isfinite(seen.depth))
    if len(i) < 20:
        raise ValueError('the build shows nothing inside this outline')
    ppm = cam.px_per_mm * seen.k
    a = np.c_[j / ppm, i / ppm, np.ones(len(i))]
    z = seen.depth[i, j]
    rms = float(np.sqrt(np.mean((a @ np.linalg.lstsq(a, z, rcond=None)[0] - z) ** 2)))
    return dict(rms_mm=round(rms, 3), ok=rms <= tol)
