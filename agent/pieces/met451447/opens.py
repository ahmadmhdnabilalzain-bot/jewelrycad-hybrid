"""Does the met451447 armlet open, and does it stay shut? Worn, each pin is pulled out along its axis: it must be stopped. Turned
to its keyways, it must come out without touching. Then the right half is turned about the rear pin, degree by degree.

    python agent/pieces/met451447/opens.py [light]      # from the repository's root; about 3 minutes and 5 GB
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2] / 'engine'), str(HERE)]

import build as armlet
import clasp
import frame
import hoop

TOUCH = 1e-3                    # mm3 of overlap that is a rounding error
OUT_MM = (.6, 1.5, 3, 6, 12, 20, 30, 45)                  # how far a pin is drawn


def line(place, foot, way) -> tuple[np.ndarray, np.ndarray]:
    """An axis in the finished piece: a point of it and its direction, read off a marker that is placed like the part."""
    a, b = (np.asarray(place(m3d.Manifold.sphere(.01, 32).translate(tuple(np.asarray(foot, float) + k * np.asarray(way)))).bounding_box())
            for k in (0, 10))
    a, b = (a[:3] + a[3:]) / 2, (b[:3] + b[3:]) / 2
    return a, (b - a) / np.linalg.norm(b - a)


def turned(solid: m3d.Manifold, axis, degrees: float, along: float = 0.0) -> m3d.Manifold:
    at, way = axis
    r = Rotation.from_rotvec(np.radians(degrees) * way).as_matrix()
    return solid.transform(np.column_stack([r, at - r @ at + along * way]))


def pin_report(pin, halves, axis, out: int, key_deg: float) -> dict:
    met = [(turned(pin, axis, 0, out * d) ^ h).volume() for d in OUT_MM[:2] for h in halves]
    free = [(turned(pin, axis, key_deg, out * d) ^ h).volume() for d in OUT_MM for h in halves]
    turn = [(turned(pin, axis, a) ^ h).volume() for a in np.linspace(0, key_deg, 7) for h in halves]
    return {'worn, touches mm3': round(sum((pin ^ h).volume() for h in halves), 4), 'worn, pulled: stopped': max(met) > TOUCH,
            f'turns {key_deg:.0f} degrees to its keyway, meets at most mm3 (the front one: its leaf springs over the rib)': round(max(turn), 4),
            'free to turn in wear, degrees': [next((w * a for a in range(1, 181) if sum((turned(pin, axis, w * a) ^ h).volume() for h in halves) > TOUCH), None)
                                              for w in (-1, 1)],
            'then drawn out, meets at most mm3': round(max(free), 4)}


def main(light: bool) -> None:
    cast = dict(armlet.castings_apart(light))
    left, right = cast['left'], cast['right']
    front = line(lambda m: armlet._tilted(clasp.HINGE.place(m)), (0, 0, 0), (0, 0, 1))
    rear = line(hoop._on_pin, (0, 0, 0), (0, 1, 0))
    print('halves run into each other, closed, mm3:', round((left ^ right).volume(), 4), flush=True)
    print('front pin', pin_report(cast['pin_front'], (left, right), front, 1, 90), flush=True)
    print('rear pin', pin_report(cast['pin_rear'], (left, right), rear, -1, 180), flush=True)
    opened, both = 0, m3d.Manifold.batch_boolean([left, cast['pin_rear']], m3d.OpType.Add)
    way = min((1, -1), key=lambda w: (turned(right, rear, w) ^ both).volume())
    for a in (1, 3, 6, 10, 15, 20, *range(22, 76)):
        if (turned(right, rear, way * a) ^ both).volume() > TOUCH:
            print('touches at degrees', a, flush=True)
            break
        opened = a
    # the mouth: the narrowest place between the two clasp halves, from point to point
    ends = [np.asarray(h.to_mesh().vert_properties)[:, :3] for h in (left, turned(right, rear, way * opened))]
    low = frame.hoop_point(frame.CLASP_DEG)[2] - 12
    ends = [ends[0][ends[0][:, 2] > low], ends[1][np.asarray(right.to_mesh().vert_properties)[:, 2] > low]]
    print('opens to degrees', opened, '| mouth mm', round(float(cKDTree(ends[0]).query(ends[1][::7])[0].min()), 1), flush=True)


if __name__ == '__main__':
    main('light' in sys.argv)
