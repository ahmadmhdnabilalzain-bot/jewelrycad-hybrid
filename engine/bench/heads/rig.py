"""Where a head stands and how its template is bent to the photo. Every point of a species' tables goes through one Rig.

A species is written in its own frame, mm: x forward, y its left, z up, from the middle of the brow. Its `landmarks` are the
places a builder can name on a photo (`nose`, `browL`, `browR`, ...; a name ending L or R is one of a pair). A Rig turns
table points into piece coordinates: mirrored to the right side if asked, bent so that the clicked landmarks fall on their
pixels, then turned, sized and placed.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace

import numpy as np
from scipy.interpolate import RBFInterpolator

from .. import figure, forms
from .skin import Skin

FAR_CLICK = 0.35        # of the head's length: a click that asks a landmark to move more than this is a wrong click
CREST = 0.16            # blend of a plane cut: 0.14 mm of radius where the planes stand square
MIRROR = np.array([1.0, -1.0, 1.0])


@dataclass(frozen=True)
class Species:
    """name; landmarks {name: (x, y, z)}; box (low corner, high corner) round all of it; forms(rig) -> strokes."""
    name: str
    landmarks: Mapping[str, tuple]
    box: tuple
    forms: Callable[['Rig'], tuple]
    line_names: tuple = ()      # the traced lines `forms` reads (`trace`); `fit` refuses any other

    @property
    def length(self) -> float:
        return float(self.box[1][0] - self.box[0][0])


def twin(name: str) -> str | None:
    """browL <-> browR; a midline name has none."""
    return name[:-1] + {'L': 'R', 'R': 'L'}[name[-1]] if name[-1] in 'LR' else None


@dataclass(frozen=True)
class Rig:
    species: Species
    place: figure.Pose
    moved: Mapping[str, tuple] = field(default_factory=dict)    # landmark -> how far the template was bent there, mm
    side: int = 1                                               # -1: the tables' left side, mirrored to the right
    cam: object = None                                          # the photo's camera, when the head was fitted to one
    lines: Mapping[str, list] = field(default_factory=dict)     # lines the builder traced on the photo, px, by name

    def mirrored(self) -> 'Rig':
        return replace(self, side=-self.side)

    @property
    def sides(self) -> tuple['Rig', 'Rig']:
        return self, self.mirrored()

    def size(self, mm):
        """A thickness, radius or blend of the tables at this head's size."""
        return np.asarray(mm, float) * self.place.scale if np.ndim(mm) else float(mm) * self.place.scale

    def bend(self, local: np.ndarray) -> np.ndarray:
        """Table points moved as the clicked landmarks ask: each takes its own move, points between them a share."""
        if not self.moved:
            return local
        names = list(self.species.landmarks)
        at = np.array([self.species.landmarks[n] for n in names], float)
        by = np.array([self.moved.get(n, (0, 0, 0)) for n in names], float)
        field_ = RBFInterpolator(at, by, kernel='linear', degree=0, smoothing=1e-6)
        return local + field_(local.reshape(-1, 3)).reshape(local.shape)

    def at(self, points) -> np.ndarray:
        """Table points → piece coordinates."""
        local = np.asarray(points, float) * (MIRROR if self.side < 0 else 1)
        return self.place(self.bend(np.atleast_2d(local))).reshape(local.shape)

    def way(self, direction) -> np.ndarray:
        """A table direction → piece coordinates (turned and mirrored, not bent)."""
        return (np.asarray(direction, float) * (MIRROR if self.side < 0 else 1)) @ self.place.axes

    @property
    def box(self) -> list:
        lo, hi = np.asarray(self.species.box, float)
        lo, hi = np.minimum(lo, lo * MIRROR), np.maximum(hi, hi * MIRROR)
        p = self.at([(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        pad = 0.1 * self.size(self.species.length)
        return [p.min(0) - pad, p.max(0) + pad]

    # ---- forms from table points

    def plane(self, point, out) -> tuple:
        """(point, outward direction) in piece coordinates, bent with the template."""
        point, out = np.asarray(point, float), np.asarray(out, float) / np.linalg.norm(out)
        u = np.cross(out, [0, 0, 1] if abs(out[2]) < 0.9 else [1, 0, 0])
        u /= np.linalg.norm(u)
        p, a, b = self.at([point, point + 0.3 * u, point + 0.3 * np.cross(out, u)])
        normal = np.cross(a - p, b - p)
        normal /= np.linalg.norm(normal)
        return tuple(p), tuple(normal if normal @ self.way(out) > 0 else -normal)

    def faces(self, planes, edge: float) -> forms.Facets:
        """The cell behind several planes, closed by the head's box."""
        return forms.Facets([self.plane(p, out) for p, out in planes], self.size(edge), self.box)

    def facets(self, corners, edge: float) -> forms.Facets:
        """The cell between corner points. A bend moves it as one (its best affine fit over the corners): flat faces
        stay flat, or the cell would break into slivers, more faces than a faceted form holds."""
        local = np.asarray(corners, float) * (MIRROR if self.side < 0 else 1)
        rows = np.c_[local, np.ones(len(local))]
        affine, *_ = np.linalg.lstsq(rows, self.bend(local), rcond=None)
        return forms.Facets.around(self.place(rows @ affine), self.size(edge))

    def block(self, corners, edge: float) -> forms.Facets:
        """A cell across the middle of the head, from the corners of one side."""
        return self.facets(np.vstack([corners, np.asarray(corners, float) * MIRROR]), edge)

    def cut(self, point, out, blend: float = CREST) -> forms.Stroke:
        """Everything beyond a plane taken off, leaving an edge."""
        point, out = self.plane(point, out)
        return forms.Stroke(forms.Half(point, tuple(-np.array(out)), self.box), 'cut', self.size(blend))

    def local(self, points) -> np.ndarray:
        """Piece coordinates → table points (the inverse of `at`, the bend taken off where it lands)."""
        q = (np.asarray(points, float) - self.place.origin) @ self.place.axes.T / self.place.scale
        q = q - (self.bend(np.atleast_2d(q)).reshape(q.shape) - q)
        return q * (MIRROR if self.side < 0 else 1)

    def on(self, form, points) -> np.ndarray:
        """Table points laid on a Skin, along its radius."""
        return self.local(form.on(self.at(points)))

    def trace(self, name: str, default, over=(), lift: float = 0.0) -> np.ndarray:
        """A line of the face in table points: where the builder traced it on the photo (`lines[name]`, px, laid on the
        strokes `over`), else the species' own."""
        if name not in self.lines:
            return np.asarray(default, float)
        return self.local(figure.on_surface(self.cam, over, self.lines[name], lift=lift, beside=True))

    def skin(self, centre, points) -> Skin:
        """A smooth form through the points of the left side and their mirror images."""
        p = np.asarray(points, float)
        p = np.vstack([p, p[p[:, 1] > 0] * MIRROR])
        return Skin(tuple(self.at(centre)), self.at(p))

    def limb(self, points, half, side=(0, 0, 1), power: float = 2.0) -> forms.Limb:
        return forms.Limb(self.at(points), self.size(half), self.way(side), power)

    def ball(self, centre, half, axes=None, power: float = 2.0) -> forms.Ball:
        """A mass with its half sizes along `axes` (rows, table directions; the head's x, y, z when not given)."""
        rows = np.array([self.way(a) for a in (np.eye(3) if axes is None else axes)])
        return forms.Ball(tuple(self.at(centre)), tuple(self.size(half)), rows, power)

    def add(self, form, blend: float = 0.1) -> forms.Stroke:
        return forms.Stroke(form, 'add', self.size(blend))

    def carve(self, form, blend: float = 0.08) -> forms.Stroke:
        return forms.Stroke(form, 'cut', self.size(blend))


# ---------------------------------------------------------------- standing a head

def stand(species: Species, at, forward, up, length_mm: float) -> Rig:
    """A head on the end of a tube or shank, without a photo to fit: `at` is its brow, `length_mm` its front-to-back size."""
    x = np.asarray(forward, float)
    z = np.asarray(up, float) - x * np.dot(up, x) / np.dot(x, x)
    if length_mm <= 0 or np.linalg.norm(x) < 1e-9 or np.linalg.norm(z) < 1e-6:
        raise ValueError(f'{species.name}: a head needs a length above 0 and `up` not along `forward`')
    x, z = x / np.linalg.norm(x), z / np.linalg.norm(z)
    pose = figure.Pose(np.asarray(at, float), np.stack([x, np.cross(z, x), z]), length_mm / species.length, {})
    return Rig(species, pose)


def fit(species: Species, cam, pixels: Mapping[str, tuple], near, scale=(0.3, 12.0), start=(0.0, 0.0, 0.0),
        bend: bool = True, lines: Mapping[str, list] | None = None, *, outline) -> Rig:
    """The head whose landmarks fall on the photo's `pixels` (5 at least): turn, size and place first, then, with `bend`,
    each clicked landmark moved across its line of sight onto its pixel. A hidden twin takes the mirrored move.
    lines: lines of the face traced on the photo, by the names the species' `trace` calls read.
    outline: the head's outline traced on the photo (a polygon in pixels, or its mask). The fitted head is held against
    it and refused when its proportions are not the photo's (`fit_photo.head_miss`): clicks alone cannot show that.
    near, start: as figure.pose takes them."""
    unknown = sorted(set(pixels) - set(species.landmarks))
    if unknown:
        raise ValueError(f'{species.name} has no landmark {unknown}; it has {sorted(species.landmarks)}')
    if unread := sorted(set(lines or {}) - set(species.line_names)):
        raise ValueError(f'{species.name} does not read the traced line {unread}; it reads {sorted(species.line_names) or "none"}')
    pose = figure.pose(cam, dict(species.landmarks), dict(pixels), near, scale=scale, start=start)
    from .. import fit_photo                                    # it reads heads itself: imported where it is used
    mask = np.asarray(outline) if np.asarray(outline).dtype == bool else fit_photo.outline(cam, outline)

    def held(rig: Rig) -> Rig:
        fit_photo.head_miss(rig, mask, strict=True)
        return rig
    if not bend:
        return held(Rig(species, pose, cam=cam, lines=dict(lines or {})))
    moved = {}
    for name, pixel in pixels.items():
        table = np.asarray(species.landmarks[name], float)
        lens, ray = cam.rays(np.asarray(pixel, float))
        posed = pose(table)
        target = lens + ray * np.dot(posed - lens, ray)
        move = (target - posed) @ pose.axes.T / pose.scale
        if np.linalg.norm(move) > FAR_CLICK * species.length:
            raise ValueError(f'{species.name} landmark {name} at pixel {tuple(pixel)} is {np.linalg.norm(move):.2f} mm '
                             f'from where the other clicks put it: check the click, or the side (L is the animal\'s left)')
        moved[name] = tuple(move)
    for name, move in list(moved.items()):
        other = twin(name)
        if other and other in species.landmarks and other not in moved:
            moved[other] = tuple(np.asarray(move) * MIRROR)
    return held(Rig(species, pose, moved, cam=cam, lines=dict(lines or {})))
