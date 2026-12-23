"""Self-check for the V claw (cad.heads): one folded wall round a corner, not two wires and a ball.

- at the girdle each claw is one piece, its two faces standing 0.6 to 0.8 mm past the girdle (stones 4 mm up)
- over the crown it thins and ends inside the girdle outline: nothing round stands on the corner
- the stone is held and the ring casts, on the exported STL (setting_proof)
Run: cd engine && PYTHONPATH=. python -P cad/test_v_claw.py"""
import sys
import warnings
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
from matplotlib.path import Path as Poly

from cad import heads as H, setting_proof as SP

warnings.filterwarnings("ignore")

CASES = [("princess", 5.0, 5.0), ("kite", 8.0, 6.0), ("trapezoid", 7.0, 5.0), ("hexagon", 7.0, 6.0)]


def beyond(points, outline) -> np.ndarray:
    """How far each point stands outside the outline polygon (negative: inside)."""
    a, b = outline, np.roll(outline, -1, axis=0)
    ab = b - a
    t = np.clip(((points[:, None] - a) * ab).sum(2) / np.maximum((ab * ab).sum(1), 1e-12), 0, 1)
    d = np.linalg.norm(points[:, None] - (a + t[..., None] * ab), axis=2).min(1)
    return np.where(Poly(outline).contains_points(points), -d, d)


def test_one_folded_wall_at_every_corner():
    for shape, L, W in CASES:
        head = H.claw_head(shape, L, W)
        pr, zg = H.proportions(shape, W), H.girdle_z(shape, W)
        outline = H.outline(shape, L, W).at(0.0)
        pieces = head.shape.slice(zg + pr["girdle"] / 2).decompose()
        assert len(pieces) == head.meta["claws"], (shape, len(pieces), head.meta["claws"])
        for piece in pieces:
            pts = np.vstack(piece.to_polygons())
            # across a face, away from the fold: the points furthest along each arm
            corner = min((np.array(c.xy) for c in H.claw_layout(shape, L, W)), key=lambda q: np.linalg.norm(pts.mean(0) - q))
            far = np.linalg.norm(pts - corner, axis=1)
            # on a face, not at the fold (where the two walls mitre further out): along the girdle past the corner
            arm = pts[(far**2 - np.maximum(beyond(pts, outline), 0) ** 2 > (0.6 * far.max()) ** 2)]
            wall = beyond(arm, outline).max()
            assert 0.58 <= wall <= 0.82, (shape, round(float(wall), 3))
        top = head.shape.bounding_box()[5]
        lip = np.vstack(head.shape.slice(top - 0.05).to_polygons())
        assert beyond(lip, outline).max() < 0.0, (shape, "the tip stands outside the girdle")


def test_held_on_the_exported_ring():
    for shape, L, W in CASES + [("princess", 2.0, 2.0), ("pear", 9.0, 6.0), ("marquise", 8.0, 4.0),
                                ("halfmoon", 8.0, 4.0)]:
        problems = SP.problems(H.claw_head(shape, L, W))
        assert not problems, (shape, L, W, problems[:4])


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name, flush=True)
