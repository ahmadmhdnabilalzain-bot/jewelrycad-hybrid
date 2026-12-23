"""fit_ring on hard photos: finger hole not cut out, ring nearly side-on, band partly hidden, head over the band.

    uv run python engine/bench/test_camera.py [cut-outs]     # no Blender, no network; one fit takes about a minute

cut-outs: a folder with job_<name>/input/preprocessed.png, for the real photos (they are not in the repository).

Each case is a solid ring seen by a camera we know. Its outline is damaged as the photo's would be, its edges are clicked
with a jeweller's error (CLICK_ERROR_PX), and the found camera is held against the true one.
"""
from __future__ import annotations

import sys
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.spatial import ConvexHull

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import camera, look, trace, wires

BORE = 17.35
SIZE = 900                       # px of the photo
SCALE = 36.0                     # px per mm
CLICK_ERROR_PX = 2.0             # spread of a click round the edge it is meant for
HEAD_MM = 3.0                    # the head stands this far off the band


@dataclass(frozen=True)
class Shot:
    """A ring in front of a known camera, and what its photo shows."""
    cam: camera.Camera
    band: wires.RingBand
    mask: np.ndarray

    @property
    def r_out(self) -> float:
        return BORE / 2 + self.band.thickness

    def head(self) -> np.ndarray:
        """Foot and top of the head, px."""
        return self.cam.project(np.array([[0, 0, self.r_out], [0, 0, self.r_out + HEAD_MM]]))[0]

    def rim(self, degrees) -> np.ndarray:
        """Clicks on the finger hole's nearer rim, by the angle round the finger from the head."""
        a = np.radians(np.asarray(degrees, float))
        y = np.sign(self.cam.towards_viewer[1]) * self.band.width / 2
        return _clicked(self.cam.project(np.stack([BORE / 2 * np.sin(a), np.full_like(a, y), BORE / 2 * np.cos(a)], -1))[0])

    def outside(self, degrees) -> np.ndarray:
        """Clicks where rays from the ring's middle, at these screen angles, leave the bare band's outline."""
        q = self.cam.project(ring(self.band).vertices)[0]
        line = q[ConvexHull(q).vertices]
        a, d = line, np.roll(line, -1, 0) - line
        middle = self.cam.project(np.zeros(3))[0]
        out = []
        for u in np.stack([np.cos(np.radians(degrees)), -np.sin(np.radians(degrees))], -1):
            along, across = (a - middle) @ u, (a - middle) @ [-u[1], u[0]]
            step = d @ [-u[1], u[0]]
            with np.errstate(divide='ignore', invalid='ignore'):
                t = -across / step
            hit = (t >= 0) & (t < 1)
            out.append(middle + u * (along + t * (d @ u))[hit].max())
        return _clicked(np.array(out))


_rings: dict = {}


def ring(band: wires.RingBand) -> trimesh.Trimesh:
    if band not in _rings:
        _rings[band] = wires.solid(trace.Finger(10.0), [], band, step=0.1)
    return _rings[band]


def _clicked(px: np.ndarray) -> np.ndarray:
    return px + np.random.default_rng(len(px)).normal(0, CLICK_ERROR_PX, px.shape)


def shot(tilt_deg: float, width: float, thickness: float = 1.5, az: float = 1.9, phase: float = 0.6, head_radius: float = 0.0) -> Shot:
    """The ring's outline is exact to a pixel; a head is a disc of this radius, HEAD_MM over the band."""
    cam = camera.Camera(camera._rotation(np.radians(tilt_deg), az, phase), 260.0, 260 * SCALE, 460.0, 440.0, SIZE, SIZE)
    band = wires.RingBand(BORE, width=width, thickness=thickness)
    # the bore of a RingBand is cut afterwards (wires.finger_hole): moving its inner skin out to the bore is that cut
    mesh = ring(band).copy()
    r = np.hypot(mesh.vertices[:, 0], mesh.vertices[:, 2])
    mesh.vertices[:, [0, 2]] *= np.maximum(1, BORE / 2 / r)[:, None]
    if head_radius:
        head = trimesh.creation.cylinder(head_radius, HEAD_MM + 1, sections=60)
        head.apply_translation([0, 0, BORE / 2 + thickness + HEAD_MM / 2 - 0.5])
        mesh = trimesh.util.concatenate([mesh, head])
    return Shot(cam, band, look.silhouette(cam, mesh, SIZE))


def errors(true: camera.Camera, found: camera.Camera) -> dict:
    """Finger axis and head direction off by degrees, scale off by per cent. +Y and -Y are the same finger axis."""
    turn = np.sign(found.rot[:, 1] @ true.rot[:, 1])
    axis, head = (float(np.degrees(np.arccos(np.clip(found.rot[:, k] @ true.rot[:, k] * s, -1, 1)))) for k, s in ((1, turn), (2, 1)))
    return {'axis_deg': round(axis, 2), 'head_deg': round(head, 2), 'scale_pct': round(100 * (found.px_per_mm / true.px_per_mm - 1), 2)}


def report(name: str, s: Shot, cams: list[camera.Camera]) -> dict:
    e = errors(s.cam, cams[0])
    print(f'   {name}: {e} | overlap {cams[0].overlap} | {cams[0].band} | other reading {errors(s.cam, cams[1])} {cams[1].overlap}', flush=True)
    return e


def _limits(name: str, s: Shot, cams: list[camera.Camera], axis: float, head: float, scale: float) -> None:
    e = report(name, s, cams)
    assert len(cams) == 2, 'both readings are asked for'
    assert cams[0].overlap >= camera.MIN_OVERLAP, cams[0].overlap
    assert e['axis_deg'] < axis and e['head_deg'] < head and abs(e['scale_pct']) < scale, e


def _refused(words: str, call: Callable) -> None:
    try:
        call()
    except ValueError as e:
        assert words in str(e), e
    else:
        raise AssertionError(f'accepted, though: {words}')


ROUND = np.arange(0, 360, 45)


def test_hole_not_cut_out():
    s = shot(54, 2.0)
    mask = ndi.binary_fill_holes(s.mask)
    _refused('inner_px', lambda: camera.fit_ring(mask, BORE, *s.head()))
    _limits('hole filled', s, camera.fit_ring(mask, BORE, *s.head(), inner_px=s.rim(ROUND), outer_px=s.outside(ROUND)), 1.5, 2.5, 2)


def test_nearly_side_on():
    s = shot(80, 4.0)
    _refused('inner_px', lambda: camera.fit_ring(s.mask, BORE, *s.head()))
    _limits('80 degrees', s, camera.fit_ring(s.mask, BORE, *s.head(), inner_px=s.rim(ROUND), outer_px=s.outside(ROUND)), 1.5, 2.5, 2)


def test_side_on_needs_the_thickness():
    s = shot(88, 4.0)
    clicks = {'inner_px': s.rim(ROUND), 'outer_px': s.outside(ROUND)}
    _refused('thickness_mm', lambda: camera.fit_ring(s.mask, BORE, *s.head(), **clicks))
    _limits('88 degrees, thickness given', s, camera.fit_ring(s.mask, BORE, *s.head(), **clicks, thickness_mm=1.5), 1.5, 2.5, 2)


def test_half_the_band_hidden():
    s = shot(54, 2.5)
    cut = SIZE // 2
    mask = s.mask.copy()
    mask[cut:] = False
    seen = [q[q[:, 1] < cut - 10] for q in (s.rim(np.arange(0, 360, 40)), s.outside(np.arange(0, 360, 40)))]
    box = (0, cut - 3, SIZE, SIZE)
    _refused('inner_px', lambda: camera.fit_ring(mask, BORE, *s.head(), ignore=[box]))
    # the head's foot lies in the hidden half: which way the head stands was found to 6.7 degrees, the finger axis to 0.5
    _limits('lower half hidden', s, camera.fit_ring(mask, BORE, *s.head(), ignore=[box], inner_px=seen[0], outer_px=seen[1]),
            3, 8, 4)


def test_head_over_the_band():
    s = shot(54, 2.5, head_radius=6.0)
    a = np.linspace(0, 2 * np.pi, 40)
    disc = np.concatenate([np.stack([6 * np.cos(a), 6 * np.sin(a), np.full_like(a, z)], 1) for z in (s.r_out - .5, s.r_out + HEAD_MM)])
    q = s.cam.project(disc)[0]
    box = (*q.min(0), *q.max(0))                    # it reaches over the photo's edge
    bare = [p[~((p > q.min(0)) & (p < q.max(0))).all(1)] for p in (s.rim(np.arange(0, 360, 40)), s.outside(np.arange(0, 360, 40)))]
    _limits('head over the band', s, camera.fit_ring(s.mask, BORE, *s.head(), ignore=[box], inner_px=bare[0], outer_px=bare[1]), 1.5, 5, 2)


def test_bad_hints_are_refused_by_name():
    s = shot(54, 2.0)
    rim, out = s.rim(ROUND), s.outside(ROUND)

    def fit(**hints):
        return lambda: camera.fit_ring(s.mask, BORE, *s.head(), **hints)
    _refused('are needed: add some', fit(inner_px=rim[:4]))
    _refused('thickness_mm', fit(outer_px=out))
    _refused('outside the photo', fit(inner_px=rim + SIZE))
    _refused('covers nothing', fit(ignore=[(300, 200, 100, 400)]))
    _refused('whole piece', fit(ignore=[(0, 0, SIZE, SIZE)]))
    _refused('0.4 to 8 mm', fit(thickness_mm=15))


def test_a_camera_that_does_not_fit_the_outline_is_refused():
    im = Image.new('L', (900, 900))                  # a ring face whose ornament hole is larger than the finger hole
    d = ImageDraw.Draw(im)
    for box, fill in (((200, 330, 700, 830), 255), ((330, 460, 570, 700), 0), ((200, 40, 700, 420), 255), ((290, 90, 610, 360), 0)):
        d.ellipse(box, fill=fill)
    mask = np.asarray(im) > 127
    _refused('overlaps the outline', lambda: camera.fit_ring(mask, BORE, (450, 335), (450, 60)))
    assert camera.fit_ring(mask, BORE, (450, 335), (450, 60), accept_low=True)[0].overlap < camera.MIN_OVERLAP


@dataclass(frozen=True)
class Real:
    """A photo with the designer's own band (analysis/pairs) and the hints read off it by eye, px."""
    name: str
    bore: float
    width: float                                    # mm of the shank
    foot: tuple[int, int]
    top: tuple[int, int]
    ignore: list
    inner: list
    outer: list


PHOTOS = [
    Real('scrollband', 18.94, 9.0, (305, 190), (290, 155), [(60, 395, 145, 520), (455, 105, 535, 195)],
         [(240, 397), (280, 360), (320, 329), (360, 304), (440, 251), (520, 225), (557, 242), (542, 297), (457, 395),
          (400, 447), (340, 492), (280, 522), (200, 544), (172, 510), (180, 485)],
         [(42, 350), (80, 260), (133, 193), (227, 120), (320, 75), (400, 59), (574, 240), (320, 510), (240, 549), (195, 558)]),
    Real('fivestone', 17.33, 2.8, (510, 265), (500, 232), [(255, 60, 725, 480), (700, 120, 800, 205)],
         [(755, 202), (780, 235), (762, 330), (710, 440), (630, 575), (540, 695), (440, 780), (350, 840), (300, 848),
          (272, 822), (267, 775), (300, 660), (350, 575)], []),
]


def check_photo(folder: Path, r: Real) -> None:
    photo = folder / f'job_{r.name}/input/preprocessed.png'
    cam = camera.fit_ring(camera.photo_mask(photo), r.bore, r.foot, r.top, ignore=r.ignore, inner_px=r.inner, outer_px=r.outer)[0]
    print(f'   {r.name}: overlap {cam.overlap} | {cam.band} | designer\'s width {r.width}', flush=True)
    assert cam.overlap >= camera.MIN_OVERLAP and cam.band['click_miss_mm'] < 0.3, cam.band
    assert abs(cam.band['width_mm'] / r.width - 1) < 0.15, cam.band


if __name__ == '__main__':
    jobs = [(n, f, ()) for n, f in list(globals().items()) if n.startswith('test_') and callable(f)]
    if len(sys.argv) > 1:
        jobs += [(r.name, check_photo, (Path(sys.argv[1]), r)) for r in PHOTOS]
    with ProcessPoolExecutor(3) as pool:
        for name, done in [(n, pool.submit(f, *a)) for n, f, a in jobs]:
            done.result()
            print('ok', name, flush=True)
    print(f'{len(jobs)} tests passed' + ('' if len(sys.argv) > 1 else '; real photos NOT tested: give the cut-outs folder'))
