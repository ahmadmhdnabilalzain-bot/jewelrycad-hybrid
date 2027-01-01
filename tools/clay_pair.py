"""A piece as matt clay beside its photo, through the photo's own camera: form against form, without gold's reflections.

    python tools/clay_pair.py ring008 photo.png out.png 30 160 180 290              # photo px: photo | clay | stripes
    python tools/clay_pair.py scrollband photo.png out.png 1.9 -3.3 6.5 3.3 --flat  # mm along and across the band, both unrolled

--flat needs the piece's own `FIELD` (trace.Finger); the picture then carries a grid of half a millimetre. --light draws the
lighter version, --set the piece with its claws closed, --raking a low lamp. A pair holds the photo: one without a licence is not committed."""
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

import numba
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'tools')]
import preprocess
from bench import trace
from bench.piece import as_photographed

FLAT_UP = 0.3               # mm over the field that both pictures are unrolled at: about the middle of a low relief
LIGHT = np.array([0.5, 0.3, 0.2])
RAKING = (2.2, 0.6, -0.2)   # --raking: the lamp low over the surface, every ridge and valley shows
BANDS = np.array([0.5, 0.7, 0.5]), 7


@numba.njit(cache=True)
def _fill(x, y, z, shape):
    """Which face is nearest at each pixel, -1 for none. x, y, z: per face its three corners, in pixels and mm of depth."""
    near, face = np.full(shape, np.inf), np.full(shape, -1)
    for i in range(len(x)):
        (x0, x1, x2), (y0, y1, y2) = x[i], y[i]
        a = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if a == 0:
            continue
        for r in range(max(0, int(np.ceil(min(y0, y1, y2)))), min(shape[0] - 1, int(np.floor(max(y0, y1, y2)))) + 1):
            for c in range(max(0, int(np.ceil(min(x0, x1, x2)))), min(shape[1] - 1, int(np.floor(max(x0, x1, x2)))) + 1):
                u = ((c - x0) * (y2 - y0) - (x2 - x0) * (r - y0)) / a
                w = ((x1 - x0) * (r - y0) - (c - x0) * (y1 - y0)) / a
                if u < -1e-9 or w < -1e-9 or u + w > 1 + 1e-9:
                    continue
                d = z[i, 0] + u * (z[i, 1] - z[i, 0]) + w * (z[i, 2] - z[i, 0])
                if d < near[r, c]:
                    near[r, c], face[r, c] = d, i
    return face


def drawn(metal, cam, to_picture, shape) -> tuple[Image.Image, Image.Image]:
    """(clay, stripes). to_picture: photo px -> px of this picture."""
    corners, faces = np.asarray(metal.vertices), np.asarray(metal.faces)
    uv = np.asarray(cam.project(corners)[0])
    eye, rays = cam.rays(uv)
    at = to_picture(uv)
    faces = faces[np.isfinite(at[faces]).all((1, 2))]
    deep = ((corners - eye) * rays).sum(1)
    face = _fill(at[faces][..., 0], at[faces][..., 1], deep[faces], shape)
    t = corners[faces]
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-15)[:, None]
    back = -rays.mean(0) / np.linalg.norm(rays.mean(0))
    lamp = (back + LIGHT) / np.linalg.norm(back + LIGHT)
    stripe = np.floor((2 * (n @ back)[:, None] * n - back) @ BANDS[0] * BANDS[1]) % 2
    pictures = []
    for tone in (40 + 205 * np.clip(n @ lamp, 0, 1), 40 + 190 * stripe):
        grey = np.where(face >= 0, tone[face], 255).astype(np.uint8)
        pictures.append(Image.fromarray(np.repeat(grey[..., None], 3, 2)))
    return tuple(pictures)


def crop(photo, metal, cam, box, scale: int = 6) -> list[Image.Image]:
    x0, y0, x1, y1 = box
    size = int((x1 - x0) * scale), int((y1 - y0) * scale)
    to = lambda uv: (uv - [x0, y0] + 0.5) * scale - 0.5
    return [preprocess.open_photo(photo).convert('RGB').crop(tuple(int(b) for b in box)).resize(size, Image.Resampling.BICUBIC),
            *drawn(metal, cam, to, size[::-1])]


def flat(photo, metal, cam, field, box, scale: int = 210) -> list[Image.Image]:
    """Each pixel stands for the place that the camera sees through it on the cylinder FLAT_UP over the field."""
    s0, v0, s1, v1 = box
    s, v = np.meshgrid(np.arange(s0, s1, 1 / scale), np.arange(v1, v0, -1 / scale))
    seen = Image.fromarray(trace.sampled(photo, np.asarray(cam.project(field.place(s, v, FLAT_UP))[0]), 3))
    over = trace.Finger(field.r + FLAT_UP)

    def to(uv):
        q = over.read(over.hit(*cam.rays(uv)))
        return np.stack([(q[:, 0] * field.r / over.r - s0) * scale, (v1 - q[:, 1]) * scale], -1)
    return [trace.mm_grid(im, (s0, s1), (v0, v1), scale, 0.5) for im in (seen, drawn(metal, cam, to, s.shape)[0])]


def main() -> int:
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument('piece')
    ask.add_argument('photo')
    ask.add_argument('out')
    ask.add_argument('box', nargs=4, type=float)
    for flag in ('--flat', '--light', '--set', '--raking'):
        ask.add_argument(flag, action='store_true')
    a = ask.parse_args()
    if a.raking:
        LIGHT[:] = RAKING
    place = ROOT / 'agent/pieces' / a.piece / 'build.py'
    sys.path.insert(0, str(place.parent))
    spec = importlib.util.spec_from_file_location('build', place)
    build = importlib.util.module_from_spec(spec)
    sys.modules['build'] = build
    spec.loader.exec_module(build)
    piece = build.build(a.photo, light=a.light)
    metal = piece.as_set if a.set else as_photographed(piece).metal
    row = flat(a.photo, metal, piece.camera, build.FIELD, a.box) if a.flat else crop(a.photo, metal, piece.camera, a.box)
    w, h = row[0].size
    sheet = Image.new('RGB', (len(row) * (w + 8) - 8, h), 'red')
    for i, im in enumerate(row):
        sheet.paste(im, (i * (w + 8), 0))
    sheet.save(a.out)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
