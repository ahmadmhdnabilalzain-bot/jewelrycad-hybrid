"""The skin of a turned piece (a tube bangle, a bombé band, a dome) as a chart that ornament is drawn on.

    skin = tube(bore_r=30.0, section_r=4.0)                 # a bangle of round section; `Skin(profile)` for any other
    line = skin.line([(-6, 0), (0, 1.5), (6, 0)])           # (s, v) mm → points on the skin and its outward normals
    line = skin.traced(cam, pixels)                         # the same, traced on the photo
    part = skin.section(-10, 10)                            # that length of the piece as one closed solid

The piece is turned about +Y (the finger or wrist axis), as `trace.Finger`: s = mm of arc from +Z towards +X, measured at
the outermost radius `r`; v = mm along the section, from its outermost point towards +Y; h = mm outwards from the skin.
A line comes back as `clay.Line`, so every tool that takes one (bench.soldered, bench.chasing, clay.engrave) also takes a
line traced on clay.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import manifold3d as m3d
import numpy as np
from scipy.interpolate import splev, splprep

from .clay import Line
from .trace import to_chart

LINE_STEP_MM = 0.04        # spacing of a line's points: a 0.3 mm wire or cut stays round
FACET_MM = 0.09            # facet of `section`: under the printer's 0.1 mm detail edge
HIT_MM = 1e-4              # a ray this near the skin has hit it
HIT_STEPS = 400


@dataclass(frozen=True, eq=False)
class Skin:
    """profile: (radius from the axis, y) points of the section, in order from the -Y side to the +Y side over the
    outside; closed: the last point joins the first (a tube). Fine enough that its chords do not show (see `tube`)."""
    profile: np.ndarray
    closed: bool = False
    r: float = field(init=False)          # outermost radius: where s is measured
    _at: np.ndarray = field(init=False, repr=False)      # v of each profile point
    _normals: np.ndarray = field(init=False, repr=False)  # outward (radial, y) normal of each profile point

    def __post_init__(self) -> None:
        p = np.asarray(self.profile, float)
        if p.ndim != 2 or p.shape[1] != 2 or len(p) < 3:
            raise ValueError('skin: the profile is at least three (radius, y) points')
        if (p[:, 0] <= 0).any():
            raise ValueError('skin: every radius of the profile must be over 0')
        ring = np.vstack([p, p[:1]]) if self.closed else p
        along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(ring, axis=0), axis=1))]
        if (np.diff(along) <= 0).any():
            raise ValueError('skin: two profile points coincide')
        tangent = np.gradient(ring, along, axis=0)
        if self.closed:                                   # the joint takes its direction from both sides
            tangent[0] = tangent[-1] = ring[1] - ring[-2]
        normals = np.stack([tangent[:, 1], -tangent[:, 0]], 1)
        normals /= np.linalg.norm(normals, axis=1, keepdims=True)
        outer = int(p[:, 0].argmax())
        for name, value in (('profile', ring), ('r', float(p[outer, 0])), ('_at', along - along[outer]),
                            ('_normals', normals)):
            object.__setattr__(self, name, value)

    @property
    def girth(self) -> float:
        """mm round the piece at the outermost radius: s repeats after this."""
        return 2 * np.pi * self.r

    def _section_at(self, v) -> tuple[np.ndarray, np.ndarray]:
        """(radius, y) and its outward normal at v."""
        v = np.asarray(v, float)
        first, last = self._at[0], self._at[-1]
        if self.closed:
            v = (v - first) % (last - first) + first
        elif v.size and (v.min() < first - 1e-9 or v.max() > last + 1e-9):
            raise ValueError(f'skin: v {v.min():.2f}..{v.max():.2f} mm leaves the section ({first:.2f}..{last:.2f})')
        point = np.stack([np.interp(v, self._at, self.profile[:, k]) for k in range(2)], -1)
        normal = np.stack([np.interp(v, self._at, self._normals[:, k]) for k in range(2)], -1)
        return point, normal / np.linalg.norm(normal, axis=-1, keepdims=True)

    def place(self, s, v, h=0.0) -> np.ndarray:
        s, v, h = np.broadcast_arrays(*(np.asarray(q, float) for q in (s, v, h)))
        point, normal = self._section_at(v)
        radius, y = point[..., 0] + h * normal[..., 0], point[..., 1] + h * normal[..., 1]
        a = s / self.r
        return np.stack([radius * np.sin(a), y, radius * np.cos(a)], -1)

    def normal(self, s, v) -> np.ndarray:
        s, v = np.broadcast_arrays(np.asarray(s, float), np.asarray(v, float))
        _, normal = self._section_at(v)
        a = s / self.r
        return np.stack([normal[..., 0] * np.sin(a), normal[..., 1], normal[..., 0] * np.cos(a)], -1)

    def _nearest(self, q: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """For (radius, y) points: the distance to the profile and the v of the nearest place on it."""
        a, b = self.profile[:-1], self.profile[1:]
        span = b - a
        flat = q.reshape(-1, 2)
        dist, at = np.empty(len(flat)), np.empty(len(flat))
        for i in range(0, len(flat), 2048):              # in blocks: points x chords
            rel = flat[i:i + 2048, None] - a
            t = np.clip((rel * span).sum(-1) / (span * span).sum(-1), 0, 1)
            off = np.linalg.norm(rel - t[..., None] * span, axis=-1)
            k = off.argmin(1)
            rows = np.arange(len(k))
            dist[i:i + 2048] = off[rows, k]
            at[i:i + 2048] = self._at[k] + t[rows, k] * (self._at[k + 1] - self._at[k])
        return dist.reshape(q.shape[:-1]), at.reshape(q.shape[:-1])

    def read(self, points) -> np.ndarray:
        """(s, v, h) of points near the skin."""
        p = np.asarray(points, float)
        q = np.stack([np.hypot(p[..., 0], p[..., 2]), p[..., 1]], -1)
        dist, v = self._nearest(q)
        foot, normal = self._section_at(v)
        side = np.sign(((q - foot) * normal).sum(-1))
        return np.stack([np.arctan2(p[..., 0], p[..., 2]) * self.r, v, side * dist], -1)

    def hit(self, origin, dirs) -> np.ndarray:
        """Where rays from outside first meet the skin; NaN where they pass it."""
        dirs = np.asarray(dirs, float)
        flat = dirs.reshape(-1, 3) / np.linalg.norm(dirs.reshape(-1, 3), axis=1, keepdims=True)
        origin = np.asarray(origin, float)
        reach = np.hypot(self.r, np.abs(self.profile[:, 1]).max()) + 1.0       # a ball round the whole skin
        along = flat @ -origin
        start = np.maximum(along - reach, 0)
        out = np.full_like(flat, np.nan)
        live = np.arange(len(flat))
        t = start.copy()
        for _ in range(HIT_STEPS):
            p = origin + flat[live] * t[live, None]
            dist, _ = self._nearest(np.stack([np.hypot(p[:, 0], p[:, 2]), p[:, 1]], -1))
            done = dist < HIT_MM
            out[live[done]] = p[done]
            t[live] += dist
            live = live[~done & (t[live] < along[live] + reach)]
            if not len(live):
                break
        return out.reshape(dirs.shape)

    def line(self, points, closed: bool = False, step: float = LINE_STEP_MM) -> Line:
        """A smooth line on the skin through the (s, v) points."""
        p = np.asarray(points, float)
        if p.ndim != 2 or p.shape[1] != 2 or len(p) < (3 if closed else 2):
            raise ValueError('skin.line: 2 or more (s, v) points, a closed line 3')
        if closed:
            p = np.vstack([p, p[:1]])
        rough = np.linalg.norm(np.diff(p, axis=0), axis=1)
        if (rough <= 0).any():
            raise ValueError('skin.line: two points coincide')
        tck, _ = splprep(p.T, s=0, k=min(3, len(p) - 1), per=closed)
        dense = np.stack(splev(np.linspace(0, 1, max(int(4 * rough.sum() / step), 50)), tck), 1)
        walked = np.r_[0, np.cumsum(np.linalg.norm(np.diff(self.place(dense[:, 0], dense[:, 1]), axis=0), axis=1))]
        even = np.linspace(0, walked[-1], max(int(np.ceil(walked[-1] / step)) + 1, 8))
        s, v = (np.interp(even, walked, dense[:, k]) for k in range(2))
        return Line(self.place(s, v), self.normal(s, v), closed)

    def traced(self, cam, pixels, closed: bool = False) -> Line:
        """A line traced on the photo. For a line that crosses the back of the piece, give (s, v) to `line` instead."""
        points = to_chart(cam, self, pixels)
        turn = self.girth
        points[:, 0] = np.unwrap(points[:, 0], period=turn)       # a line over the back seam stays one line
        return self.line(points, closed)

    def section(self, s0: float, s1: float, facet: float = FACET_MM) -> m3d.Manifold:
        """The piece from s0 to s1 as one closed solid with flat cut ends; a whole turn when s1 - s0 = girth. A closed
        profile gives a solid tube; an open one is closed straight from its last point back to its first."""
        if not 0 < s1 - s0 <= self.girth + 1e-6:
            raise ValueError(f'skin.section: {s0}..{s1} mm is not a length of at most one turn ({self.girth:.1f} mm)')
        ring = self.profile[:-1] if self.closed else self.profile
        loop = np.vstack([ring, ring[:1]])
        along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(loop, axis=0), axis=1))]
        fine = np.arange(int(np.ceil(along[-1] / facet))) * (along[-1] / np.ceil(along[-1] / facet))
        loop = np.stack([np.interp(fine, along, loop[:, k]) for k in range(2)], 1)
        turn = 360.0 * (s1 - s0) / self.girth
        steps = max(int(np.ceil((s1 - s0) / facet)), 8)
        x, y = loop[:, 0], loop[:, 1]
        if (x * np.roll(y, -1) - np.roll(x, -1) * y).sum() < 0:
            loop = loop[::-1]                                        # revolve wants it counter-clockwise
        solid = m3d.Manifold.revolve(m3d.CrossSection([loop.tolist()]), steps if turn < 360 - 1e-6 else steps + 1, turn)
        # revolve gives (x cos t, x sin t, y); the chart wants (x sin, y, x cos) of the angle from s0 on
        a = s0 / self.r
        solid = solid.transform(np.array([[np.sin(a), np.cos(a), 0, 0], [0, 0, 1, 0], [np.cos(a), -np.sin(a), 0, 0]]))
        if solid.status() != m3d.Error.NoError or solid.volume() <= 0:
            raise ValueError('skin.section: the profile does not turn into a closed solid; does it cross itself?')
        return solid


def tube(bore_r: float, section_r: float) -> Skin:
    """A bangle of round section: `bore_r` to the inside of the metal, `section_r` of the tube."""
    if not (bore_r > 0 and section_r > 0):
        raise ValueError('tube: bore radius and section radius must be over 0 mm')
    a = np.linspace(0, 2 * np.pi, max(int(np.ceil(2 * np.pi * section_r / FACET_MM)), 64), endpoint=False) - np.pi
    centre = bore_r + section_r
    return Skin(np.stack([centre + section_r * np.cos(a), section_r * np.sin(a)], 1), closed=True)
