"""Hinge (phi = 180) and pin clasp (phi = CLASP_PHI): cuts the closed ring into its two cast halves.

Both joints are the same knuckle stack on a vertical axis (findings.hinge_knuckles, bangle scale: pin 2.0, wall 0.9);
the ball half carries the three knuckles with the ends, the head half the two between them. The hinge axis lies on
the plain tube's outer skin, so all metal inside it parts when the bangle opens and the barrel shows as the ridged
collar at the back. The clasp axis runs through the middle of the tube, so its barrel is hidden: only the pin's
heads show, sunk level with the plain skin.
"""
from __future__ import annotations

from dataclasses import dataclass

import findings as F
import manifold3d as m3d
import numpy as np
from joints.base import HEAD_PLAY, HEAD_T, RIVET_HEAD_OVER, box, cylinder_x, rotation_about, union

import layout as L

KARAT = 18
KNUCKLES = 5
SPLIT_GAP = 0.3       # between the halves' faces
AXIAL_GAP = 0.35      # between neighbouring knuckles, and round each knuckle in the other half
HINGE_LEN = 12.0
HINGE_OUT = float(L.radii(L.HINGE_PHI)[0])  # hinge axis: this far outside the tube's middle line
CLASP_HEAD_T = 0.8    # taller than a peened head: it takes a screwdriver slot
CLASP_LEN = 2 * (float(L.radii(L.CLASP_PHI)[1]) - HEAD_PLAY - CLASP_HEAD_T)  # heads level with the plain skin
SLOT = (0.5, 0.35)    # width, depth
OPEN_DEG = 35.0
MIN_GAP = 0.25
MAX_OVERLAP = 0.01    # mm3
BALL, HEAD = "half_ball", "half_head"


class ClosureError(ValueError):
    """A closure that cannot be cut into this body; the message names the step and the number."""


@dataclass(frozen=True)
class Closure:
    halves: list[tuple[str, m3d.Manifold]]
    pins: list[tuple[str, m3d.Manifold]]  # bought, never cast
    links: list[tuple[str, str]]          # (body the pin is fixed in, pin) and the pair of halves
    bought: list[dict]
    notes: list[str]


@dataclass(frozen=True)
class Stack:
    """One knuckle joint in place. `own`: knuckles to add, `clear`: space to cut out of each half's host."""
    own: dict[str, m3d.Manifold]
    clear: dict[str, m3d.Manifold]
    bore: m3d.Manifold
    pin: m3d.Manifold
    dims: dict


def _bodies(m: m3d.Manifold) -> int:
    """Separate metal bodies. decompose() also returns every sealed cavity, as a shell of negative volume."""
    return sum(part.volume() > 0 for part in m.decompose())


def _axis(phi: float, out_mm: float) -> np.ndarray:
    """Rigid 3 x 4 matrix: local X -> up (the pin), Y -> along the ring, Z -> inwards; origin on the pin's axis."""
    tan, out, up = L.frame(phi)
    return np.column_stack([up, tan, -out, L.centre(phi) + out * out_mm])


def _pin(half_span: float, dims: dict, head_t: float, slot: bool) -> m3d.Manifold:
    """Pin along X with a head outside each end of the stack."""
    reach, head_r = half_span + HEAD_PLAY, (dims["hole"] + RIVET_HEAD_OVER) / 2
    end = reach + head_t
    pin = union([cylinder_x(-reach - 0.01, reach + 0.01, dims["pin"] / 2),
                 cylinder_x(-end, -reach, head_r), cylinder_x(reach, end, head_r)])
    if not slot:
        return pin
    width, depth = SLOT
    cut = box((end - depth, end + 1), (-width / 2, width / 2), (-3, 3))
    return pin - cut - cut.rotate([0, 180, 0])


def _neck(leaf: m3d.Manifold, sign: int, r: float) -> m3d.Manifold:
    """Block from each knuckle inwards into its host, on its own side of the split only."""
    y = sorted((sign * SPLIT_GAP / 2, sign * 0.7 * r))
    spans = [k.bounding_box() for k in leaf.decompose()]
    return union(box((b[0], b[3]), y, (0.0, r + 0.6)) for b in spans)


def _stack(phi: float, out_mm: float, length: float, ball_side: int, head_t: float, slot: bool) -> Stack:
    """ball_side: +1 when the ball half lies towards +phi of this joint, -1 when towards -phi."""
    ka, kb, _ = F.hinge_knuckles(length, KNUCKLES, KARAT, axial_gap=AXIAL_GAP)
    a, b, r = ka.manifold(), kb.manifold(), ka.dims["od"] / 2
    ends = union([cylinder_x(length / 2, 30, r + AXIAL_GAP), cylinder_x(-30, -length / 2, r + AXIAL_GAP)])
    at = _axis(phi, out_mm)
    # knuckle_clearance_cutter adds 0.005 itself: the pocket ends flush with the host's own knuckle
    other = {BALL: F.knuckle_clearance_cutter(kb, AXIAL_GAP - 0.005),
             HEAD: F.knuckle_clearance_cutter(ka, AXIAL_GAP - 0.005)}
    return Stack(own={BALL: (a + _neck(a, ball_side, r)).transform(at),
                      HEAD: (b + _neck(b, -ball_side, r)).transform(at)},
                 clear={k: (v + ends).transform(at) for k, v in other.items()},
                 bore=cylinder_x(-30, 30, ka.dims["hole"] / 2).transform(at),
                 pin=_pin(length / 2, ka.dims, head_t, slot).transform(at), dims=ka.dims)


def stacks() -> tuple[Stack, Stack]:
    """(hinge, clasp) in place."""
    return (_stack(L.HINGE_PHI, HINGE_OUT, HINGE_LEN, 1, HEAD_T, slot=False),
            _stack(L.CLASP_PHI, 0.0, CLASP_LEN, -1, CLASP_HEAD_T, slot=True))


def _wedge(grow: float) -> m3d.Manifold:
    """All space from CLASP_PHI round to HINGE_PHI, its two cut faces moved outwards by `grow`."""
    space = m3d.Manifold.cube([300, 300, 300], True)
    for phi, sign in ((L.CLASP_PHI, 1.0), (L.HINGE_PHI, -1.0)):
        normal = sign * L.frame(phi)[0]
        space = space.trim_by_plane(normal.tolist(), float(normal @ L.centre(phi)) - grow)
    return space


def _half(name: str, host: m3d.Manifold, joints: tuple[Stack, Stack]) -> m3d.Manifold:
    """The host cleared for the other half's knuckles, with its own knuckles fused in and bored."""
    out = host - union(s.clear[name] for s in joints) + union(s.own[name] for s in joints)
    out = out - union(s.bore for s in joints)
    if _bodies(out) != 1:
        raise ClosureError(f"{name}: {_bodies(out)} bodies after fusing the knuckles, expected 1")
    return out


def _bought(item: str, length: float, stack: Stack, head_t: float, note: str) -> dict:
    d, head = stack.dims["pin"], stack.dims["hole"] + RIVET_HEAD_OVER
    return {"item": item, "spec": f"Ø{d:.2f} × {length + 2 * HEAD_PLAY:.1f} mm between heads Ø{head:.2f} × {head_t}, "
            f"hard {KARAT}k", "karat": KARAT, "qty": 1, "note": note}


def head_side() -> m3d.Manifold:
    """The space of the head half beyond the front split: what is added to it after the split is cut to this."""
    return _wedge(-SPLIT_GAP / 2)


def split(body: m3d.Manifold) -> Closure:
    if _bodies(body) != 1:
        raise ClosureError(f"the body must be one closed ring, got {_bodies(body)} bodies")
    hinge, clasp = joints = stacks()
    halves = [(BALL, _half(BALL, body - _wedge(SPLIT_GAP / 2), joints)),
              (HEAD, _half(HEAD, body ^ _wedge(-SPLIT_GAP / 2), joints))]
    return Closure(
        halves=halves, pins=[("hinge_pin", hinge.pin), ("clasp_pin", clasp.pin)],
        links=[(BALL, "hinge_pin"), (BALL, "clasp_pin"), (BALL, HEAD)],
        bought=[_bought("hinge pin", HINGE_LEN, hinge, HEAD_T, "riveted at the bench: peen both ends"),
                _bought("clasp screw pin", CLASP_LEN, clasp, CLASP_HEAD_T,
                        "two parts: slotted post with a screwed-on slotted end cap; unscrew the cap to open")],
        notes=[f"hinge and clasp: {KNUCKLES} knuckles Ø{hinge.dims['od']:.2f}, wall {hinge.dims['wall']:.2f}, "
               f"gaps {SPLIT_GAP}-{AXIAL_GAP} mm",
               "to open: unscrew the clasp pin's lower cap, draw the pin upwards, swing the head half outwards"])


def failures(c: Closure) -> list[str]:
    out = [f"{n}: {_bodies(m)} bodies, status {m.status()}" for n, m in c.halves
           if m.status() != m3d.Error.NoError or _bodies(m) != 1]
    solids = [*c.halves, *c.pins]
    for i, (na, a) in enumerate(solids):
        for nb, b in solids[i + 1:]:
            if (v := (a ^ b).volume()) >= MAX_OVERLAP:
                out.append(f"overlap: {na} and {nb} share {v:.3f} mm3")
    ball, head = dict(c.halves)[BALL], dict(c.halves)[HEAD]
    if (gap := ball.min_gap(head, 1.0)) < MIN_GAP:
        out.append(f"gap: {BALL} to {HEAD} {gap:.3f} < {MIN_GAP} mm")
    origin = _axis(L.HINGE_PHI, HINGE_OUT)[:, 3]
    for deg in np.arange(0.0, OPEN_DEG + 0.1, 1.0):
        v = (head.transform(rotation_about(origin, (0, 0, 1), deg)) ^ ball).volume()
        if v >= MAX_OVERLAP:
            out.append(f"opening: the halves collide at {deg:.0f} deg ({v:.3f} mm3)")
    return out
