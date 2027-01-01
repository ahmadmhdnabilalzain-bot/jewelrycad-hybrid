"""The clasp: a pin through the ball. The parasol's button is its head; its post runs down the parasol, through the eye of the
right half's tongue, and screws into a cap sunk in the ball's wrist side. The twin on the museum's view 1 has lost its button and
shows the open hole there. The cap and all that lies inside the ball are not seen: decided here.

Everything is along the ring's own -Y line; r: mm from the middle of the opening. The ball is one casting with the left half.
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
import seats
from bench import rods
from joints.base import rotation_about

import ball
import hinge

POST, PITCH, THREAD_PLAY, PLAY = 1.6, .35, .04, .05         # M1.6 coarse
TOP, FOOT = 43.25, 19.85                                    # under the button; the cap's face on the wrist side
CAP_R, CAP_IN, FLOOR = 2.5, 22.1, .55                       # the cap: radius, how deep it sits, metal before the post's end
SLEEVE = .9                                                 # wall of the tube that leads the post inside the ball
TONGUE_R, TONGUE_T, TONGUE_W, ROOM = 29.3, 2.4, 6.0, .3     # where it stands, its thickness and width, play round it


def along(part: m3d.Manifold) -> m3d.Manifold:
    """A solid drawn on +Z (z = r) laid on the ring's -Y line."""
    return part.rotate([90, 0, 0])


def rod(r: float, lo: float, hi: float, n: int = 96) -> m3d.Manifold:
    return along(m3d.Manifold.cylinder(hi - lo, r, r, n).translate([0, 0, lo]))


def button() -> m3d.Manifold:
    """Read on views 0 and 3: an eight-petalled flower 6.9 across under three steps and a low dome."""
    R = np.array([TOP, 43.7, 44.0, 44.25, 44.9, 45.1, 45.5, 45.7, 46.0, 46.3])
    q = np.array([1.5, 1.6, 2.9, 3.45, 3.3, 2.5, 2.4, 1.5, 1.35, .05])
    k = np.linspace(0, 9, 180)
    r, radius = np.interp(k, range(10), R), np.interp(k, range(10), q)
    a = np.radians(np.arange(0, 360, 1.5))
    rho = radius[:, None] + np.clip((radius - 2.6) / .6, 0, 1)[:, None] * .22 * (np.abs(np.cos(4 * a)) * 2 - 1)
    from shells import _closed
    return _closed(np.stack([rho * np.cos(a), -np.repeat(r[:, None], len(a), 1), rho * np.sin(a)], -1), None, 'button')


def pin_and_cap() -> tuple[m3d.Manifold, m3d.Manifold]:
    """(post with the button, cap): the post goes in from the parasol, the cap is turned on from the wrist."""
    end, smooth = FOOT + FLOOR, TOP + .2 - CAP_IN - .3
    post = rods.threaded_post(POST, TOP + .2, end + .15, PITCH, .61 * PITCH, smooth)
    hole = rods.threaded_post(POST + 2 * THREAD_PLAY, TOP + .2, end, PITCH, .61 * PITCH, smooth)
    post, hole = (along(seats.trimesh_to_manifold(m)) for m in (post, hole))
    cap = rod(CAP_R - .12, FOOT, CAP_IN - PLAY) - hole
    for x in (1.45, -1.45):                                                    # two holes for a pin spanner
        cap = cap - rod(.35, FOOT - 1, FOOT + .8, 32).translate([x, 0, 0])
    return button() + post, cap


def _tongue(grow: float = 0.) -> m3d.Manifold:
    """A plate from inside the right head to the pin, its end round about the pin."""
    w, t = TONGUE_W / 2 + grow, TONGUE_T / 2 + grow
    eye = rod(w, TONGUE_R - t, TONGUE_R + t)
    return eye + m3d.Manifold.cube([11.5, 2 * t, 2 * w]).translate([0, -TONGUE_R - t, -w])


def eye() -> m3d.Manifold:
    return rod(POST / 2 + .1, 20, 42)


def tongue() -> m3d.Manifold:
    return _tongue() - eye()


def way() -> m3d.Manifold:
    """All the room the tongue needs on its way out, as the right half swings on the hinge."""
    grown = _tongue(ROOM)
    turns = [grown.transform(rotation_about((0, hinge.OUT, 0), (0, 0, 1), float(q))) for q in np.arange(0, 16.1, .5)]
    return m3d.Manifold.batch_boolean(turns, m3d.OpType.Add)


def sleeve() -> m3d.Manifold:
    """The metal kept round the post and the cap inside the hollow ball."""
    return rod(POST / 2 + PLAY + SLEEVE, 20, 42.5) + rod(CAP_R + SLEEVE, 19.9, CAP_IN + SLEEVE)


def bores() -> m3d.Manifold:
    return rod(POST / 2 + PLAY, 15, 50) + rod(CAP_R, 15, CAP_IN)


def hub(grow: float = 0.) -> m3d.Manifold:
    """What joins the ball to the left half across their gap: an oval neck, hidden between the two."""
    return m3d.Manifold.cylinder(5.2, 3.4 + grow, 3.4 + grow, 96).scale([1.15, 1, 1]).rotate([0, -90, 0]).translate([-7.0, -28.6, 0])
