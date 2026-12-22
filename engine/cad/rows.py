"""Rows of stones on a band: where each stone of a counted row sits, on any band the shank library sweeps.

The count is the reading's and is never changed here. `lay` spreads it exactly: over the carriers (a split shank's
arms), the rows side by side, and the two shoulders, or from the middle of the head when no head stands there (an odd
count puts one stone at the top, the rest in pairs), or all the way round (a full eternity). When the read size does
not fit the count on the arc the row may use, `lay` returns the pitch that does and the caller sizes the stone to it
(the photo's count is sure, its melee size is the weak number: UNDERSTANDING_CALIBRATION §3).

Angles are degrees from the head, positive towards +X. Ring frame (cad.types.FRAME), mm.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from cad.types import PlanGap

DOME_OVER_T = 0.55       # a D / court band's dome over its thickness (H6's built section: 0.15 mm down at 0.6 of a
#                          1.36 half width, 0.6 at 1.2, on T 2.3)
SHOULDER_END_DEG = 150.0  # a row beside a head never runs further round: the back stays a sizing segment (CONV §2)
CENTRED_END_DEG = 105.0   # a headless row across the top: a half eternity (adcad323's row covers the upper half)
_STEP_DEG = 0.05


def radial(theta_deg: float) -> np.ndarray:
    a = math.radians(theta_deg)
    return np.array([math.sin(a), 0.0, math.cos(a)])


@dataclass(frozen=True)
class Track:
    """The line a row runs on: a band's (or an arm's) top, `offset` off its centre line along the finger."""
    path: dict             # theta, w, t, y, r_in; mirror True | False | "anti" (cad.shanks)
    offset: float = 0.0
    domed: bool = False    # a D / court profile: off-centre stones sit lower and tilt out
    lift: float = 0.0      # the girdle over (+) or under (-) the band's top

    def _at(self, key: str, a: float) -> float:
        th = np.asarray(self.path["theta"], float)
        v = np.asarray(self.path[key], float)
        if self.path.get("mirror") is False:  # one strand sampled once round: a side past its first end is its other
            x = next((q for q in (a, a + 360.0, a - 360.0) if th[0] - 1e-6 <= q <= th[-1] + 1e-6), a)  # pass
            return float(np.interp(x, th, v))
        sign = -1.0 if key == "y" and a < 0 and self.path.get("mirror") == "anti" else 1.0
        return sign * float(np.interp(abs(a), th, v))

    def _dome(self, a: float) -> tuple[float, float]:
        """(drop, tilt) of the band's top at the row's offset: the ellipse of the built D section."""
        if not self.domed or abs(self.offset) < 1e-9:
            return 0.0, 0.0
        w = max(self._at("w", a), 1e-6)
        u = min(0.95, abs(2 * self.offset / w))
        z = math.sqrt(1 - u * u)
        h = DOME_OVER_T * self._at("t", a)
        return h * (1 - z), math.copysign(math.atan(4 * h * abs(self.offset) / w ** 2 / z), self.offset)

    def point(self, a: float) -> np.ndarray:
        drop, _ = self._dome(a)
        r = self._at("r_in", a) + self._at("t", a) - drop + self.lift
        return radial(a) * r + np.array([0.0, self._at("y", a) + self.offset, 0.0])

    def normal(self, a: float) -> np.ndarray:
        _, tilt = self._dome(a)
        return radial(a) * math.cos(tilt) + np.array([0.0, math.sin(tilt), 0.0])


def _positive(name: str, value: float) -> None:
    """A size read off a photo is refused by name when it is no positive finite number: every march steps by it."""
    if not (math.isfinite(value) and value > 0):
        raise PlanGap(f"a row of stones: its {name} is {value} mm, not a positive length")


def split(n: int, k: int) -> list[int]:
    """n shared over k places as evenly as whole stones allow, the first places taking the extra ones."""
    return [n // k + (i < n % k) for i in range(k)]


def _march(track: Track, first: float, n: int, pitch: float, sign: float, limit: float) -> list[float]:
    """n angles from `first` outward, each one pitch (chord) from the last on the band's own curve; it stops past
    `limit`, short of n."""
    out, a, prev = [], first, None
    for _ in range(n):
        # past the limit the row is over: a pitch wider than the band is never reached by any chord of it
        while prev is not None and a <= limit + 1e-6 and np.linalg.norm(track.point(sign * a) - prev) < pitch:
            a += _STEP_DEG
        if a > limit + 1e-6:
            return out
        out.append(sign * a)
        prev = track.point(sign * a)
    return out


def _shoulders(track: Track, n: int, pitch: float, start: float, limit: float) -> list[float]:
    right, left = split(n, 2)
    return _march(track, start, right, pitch, 1.0, limit) + _march(track, start, left, pitch, -1.0, limit)


def _centred(track: Track, n: int, pitch: float, limit: float) -> list[float]:
    """One run through the top: an odd count has a stone at 0 deg, an even one straddles it."""
    r = float(np.linalg.norm(track.point(0.0) * [1, 0, 1]))
    half = math.degrees(math.asin(min(1.0, pitch / 2 / r)))
    first = 2 * half if n % 2 else half
    side = [_march(track, first, n // 2, pitch, s, limit) for s in (1.0, -1.0)]
    return ([0.0] if n % 2 else []) + side[0] + side[1]


def _round(track: Track, n: int) -> list[float]:
    """n stones equally spaced all the way round."""
    return [360.0 * i / n - (360.0 if i > n / 2 else 0.0) for i in range(n)]


def round_pitch(track: Track, n: int) -> float:
    """The chord between neighbours of a full eternity at its smallest."""
    P = np.array([track.point(a) for a in _round(track, n)])
    return float(np.linalg.norm(P - np.roll(P, 1, axis=0), axis=1).min()) if n > 1 else math.inf


def lay(track: Track, n: int, pitch: float, *, start: float | None = None, full: bool = False,
        limit: float | None = None) -> list[float]:
    """The angles of n stones at `pitch`. start: the first stone beside a head (None: no head, the row runs through
    the top); full: all the way round. Fewer than n only when the arc up to `limit` is used up."""
    _positive("pitch", pitch)
    if n < 1:
        return []
    if full:
        return _round(track, n) if round_pitch(track, n) >= pitch - 1e-6 else []
    if start is None:
        return _centred(track, n, pitch, limit or CENTRED_END_DEG)
    return _shoulders(track, n, pitch, start, limit or SHOULDER_END_DEG)


def fitting_pitch(track: Track, n: int, pitch: float, least: float, **where) -> float:
    """The largest pitch <= `pitch` (and >= `least`) at which the whole count fits the row's arc; `least` when none."""
    _positive("pitch", pitch)
    _positive("least pitch", least)
    if where.get("full"):
        return max(least, min(pitch, round_pitch(track, n)))
    if len(lay(track, n, pitch, **where)) == n:
        return pitch
    lo, hi = least, min(pitch, 2 * float(np.linalg.norm(track.point(0.0))))  # no chord is longer than the band is across
    if len(lay(track, n, lo, **where)) < n:
        return least
    while hi - lo > 0.005:
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if len(lay(track, n, mid, **where)) == n else (lo, mid)
    return lo


def _rank(track: Track, a: float, sign: float, d: float, most: int, wall: float, gap: float) -> list[Track]:
    """The lanes of one rank at angle a: as many stones side by side as the band's width there takes (`most` at
    most), centred on the track."""
    room = track._at("w", sign * a) - 2 * wall + gap
    k = min(most, int(room // (d + gap)))
    return [Track(track.path, track.offset + (i - (k - 1) / 2) * (d + gap), track.domed, track.lift) for i in range(k)]


def field(track: Track, groups: list[tuple[int, float]], start: float, *, wall: float, gap: float, add: float,
          limit: float = SHOULDER_END_DEG) -> list[list[tuple[float, Track]]]:
    """Several groups of stones sharing one band beside a head: per group (count, stone) the (angle, lane) of each
    stone, both shoulders. The groups follow each other from the head outward, in rank after rank across the band,
    each rank as wide as the band is there and no girdle within `add` of another. A group comes up short only when
    the arc up to `limit` is used up."""
    out: list[list] = [[] for _ in groups]
    for side, sign in enumerate((1.0, -1.0)):
        a, placed = start, []  # placed: the last ranks' (point, stone)
        for g, (n, d) in enumerate(groups):
            _positive("stone", d)
            left = split(n, 2)[side]
            while left and a <= limit + 1e-6:
                rank = _rank(track, a, sign, d, left, wall, gap)
                if rank and all(np.linalg.norm(t.point(sign * a) - q) >= (d + dq) / 2 + add
                                for t in rank for q, dq in placed):
                    out[g] += [(sign * a, t) for t in rank]
                    left -= len(rank)
                    placed = [p for p in placed if np.linalg.norm(p[0] - track.point(sign * a)) < 3 * d + 2]
                    placed += [(t.point(sign * a), d) for t in rank]
                else:
                    a += _STEP_DEG
    return out
