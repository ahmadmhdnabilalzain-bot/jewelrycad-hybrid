"""How a post earring comes to rest in a real ear: a soft pad of its own thickness, the earring in front of it, the back behind.

    for r in rests(casting, root, along, Back('support back', 10, 3, 0.5)): print(r.line())        # both turning points
    nod = worst(casting, root, along, back).nod_deg

`bench.hanging` turns an earring about the root of its post and knows no ear. Here it turns
  - about the post's own line, as on an axle: no back of any size stops that;
  - over the edge of the hole, its front edge or its rear one (`Rest.at`; the worse counts), until the weight is under it, or
    until the head's back or the back's rim lies on the lobe. A weight pulls further round from the rear edge.
The lobe is a flat pad square to the post's level run. It gives way by SOFT_MM and no more, and does not bend or turn with the
earring; friction is left out. The figures of the ear are choices, and named so in every line that is handed on."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import trimesh

from .hanging import Wear, _about

THICK_MM = 4.0          # own choice, the middle of 3 to 5: no measured thickness found; piercers call a lobe under 4 thin
HALF_MM = 9.5           # hole to the lobe's edge: half of the 18.8 to 20 mm a lobe is long and wide (PubMed 12794488, 12900628)
SOFT_MM = 0.5           # own choice: how deep an edge sinks into the lobe before it holds
PLAY_MM = 0.5           # own choice: how loose the back is pushed on
HOLE_MM = 1.0           # from the hole's middle: what stands inside it is the post
ON_LINE_MM = 0.05       # a weight nearer than this to the post's line turns nothing: a stud stays as it is put in
STEP_DEG = 0.1
GOLD = 0.0155           # g a mm3: 18k yellow


@dataclass(frozen=True)
class Back:
    """A bought back: a disc on the post, its weight in grams."""
    name: str
    across_mm: float
    thick_mm: float
    grams: float


@dataclass(frozen=True)
class Rest:
    at: str                 # front | rear: the edge of the hole it turns over
    nod_deg: float          # + : the face looks down
    roll_deg: float
    about_post_deg: float
    tilt_deg: float         # over the hole's edge
    stop: str               # what holds it there, '' when the weight is under the turning point
    seat_mm: float          # how far from the post's root the lobe's front lies: where the metal beside the post first meets it
    spare_mm: float         # post left over behind the back; under 0 the back does not get on all the way

    def line(self) -> str:
        return (f'nod {self.nod_deg:.1f}, roll {self.roll_deg:.1f} deg over the {self.at} edge of a {THICK_MM:g} mm lobe '
                f'({self.about_post_deg:.1f} about the post, {self.tilt_deg:.1f} over the edge'
                + (f', held by: {self.stop})' if self.stop else ')'))


def rests(casting: trimesh.Trimesh, root, along, back: Back, wear: Wear = Wear(), gold: float = GOLD,
          half_mm: float = HALF_MM) -> tuple[Rest, Rest]:
    """casting: without its post; root: the post's end at the casting; along: the whole post from there, in mm. The post goes
    through the hole and is no obstacle; its weight, under a tenth of a gram, is on the line it turns about and left out."""
    across, up, front = wear.basis()
    root, rear = np.asarray(root, float), np.asarray(along, float)
    rear = rear - (rear @ up) * up                  # the hole runs level; a post that slopes leans in it
    post = float(np.linalg.norm(rear))
    rear /= np.linalg.norm(rear)
    side = np.cross(up, rear)
    head = np.asarray(casting.vertices, float)
    q = head - root
    off = np.hypot(q @ side, q @ up)
    seat = max(0.0, float((q @ rear)[(off > HOLE_MM) & (off < half_mm)].max(initial=0.0)))
    root = root + seat * rear                       # the hoop's own body meets the lobe there, and the lobe comes no further in
    grams = abs(casting.volume) * gold
    mid = THICK_MM + PLAY_MM + back.thick_mm / 2
    weight = (grams * casting.center_mass + back.grams * (root + mid * rear)) / (grams + back.grams)
    a = np.linspace(0, 2 * np.pi, 180, endpoint=False)
    rim = root + (THICK_MM + PLAY_MM) * rear + back.across_mm / 2 * (np.cos(a)[:, None] * side + np.sin(a)[:, None] * up)

    def deep(points) -> np.ndarray:
        """mm of each point inside the pad, from its nearest face or edge; 0 outside it."""
        q = points - root
        d, off = q @ rear, np.hypot(q @ side, q @ up)
        return np.where((off > HOLE_MM) & (off < half_mm), np.clip(np.minimum(np.minimum(d, THICK_MM - d), half_mm - off), 0, None), 0.0)
    out = []
    for at, pivot in (('front', root), ('rear', root + THICK_MM * rear)):
        d = weight - pivot
        spin = _under(d, rear, side, up) if np.hypot(d @ side, d @ up) > ON_LINE_MM else 0.0
        turned = _about(rear, spin, pivot)
        full = _under(turned[:3, :3] @ d, side, rear, up)
        tilt, stop = 0.0, ''
        for step in np.linspace(0, full, max(2, math.ceil(abs(full) / STEP_DEG) + 1)):
            move = _about(side, step, pivot) @ turned
            if deep(_all(move, rim)).max() > SOFT_MM:
                stop = 'back on the lobe'
            elif deep(_all(move, head)).max() > SOFT_MM:
                stop = 'head on the lobe'
            if stop:
                break
            tilt = float(step)
        m = (_about(side, tilt, pivot) @ turned)[:3, :3]
        nod = math.asin(float(np.clip(-(m @ front @ up), -1, 1)))
        roll = math.asin(float(np.clip(m @ across @ up / math.cos(nod), -1, 1)))
        out.append(Rest(at, math.degrees(nod), math.degrees(roll), abs(spin), abs(tilt), stop, seat,
                        post - seat - THICK_MM - PLAY_MM - back.thick_mm))
    return tuple(out)


def worst(*args, **more) -> Rest:
    """How far an earring with a post nods in a real ear, in degrees: the rest (`rests`, same arguments) that leans most."""
    return max(rests(*args, **more), key=lambda r: abs(r.nod_deg))


def _under(d, axis, off, up) -> float:
    """Degrees about `axis` that bring a weight at `d` under the axis; `off` is level and square to it."""
    deg = math.degrees(math.atan2(d @ off, -(d @ up)))
    return deg if abs(_about(axis, deg, np.zeros(3))[:3, :3] @ d @ off) < 1e-6 else -deg


def _all(move, points) -> np.ndarray:
    return points @ move[:3, :3].T + move[:3, 3]
