"""Three true pieces the pictures refused (a collet on a flat block, the end of a channel, flush stones seen from
behind) pass; each with a really bare seat that no record names is still refused. Run: python -P test_seat_false_reads.py"""
import warnings

import manifold3d as m3d
import numpy as np

import repair
import seat_stones as SS
import seats as S
import test_seat_record_library as T
from bench.part_library import flush

warnings.filterwarnings("ignore")


def empty(mesh, stones) -> int:
    return SS.fill(mesh, stones, invent=False)[1]["empty_seats"]


def bare_seat(mesh, at, out, d=2.0, depth=3.0):
    """The piece with one more seat cut at `at` on the face with normal `out`, which its record does not name."""
    cut = repair.to_manifold(mesh) - flush._seat(d, depth).transform(flush._frame(np.asarray(at, float),
                                                                                  np.asarray(out, float)))
    twin = S.manifold_to_trimesh(cut)
    twin.metadata["seats"] = mesh.metadata["seats"]
    return twin


def channel_end(mesh, stones):
    """On the face, one stone's spacing past the last stone of the row."""
    a, b = (np.asarray(s.position, float) for s in stones[-2:])
    out = np.asarray(stones[-1].direction, float)
    step = b - a
    return b + step / np.linalg.norm(step) * 3.0, out


wrong = []
for name in ("collet", "line_channel", "flush"):
    mesh, stones = T.CASES[name]()
    if got := empty(mesh, stones):
        wrong.append(f"{name}: the true piece reads {got} empty seats")
    if name == "collet":
        twins = {"a seat beside the tube": bare_seat(mesh, (4.5, 0.0, 0.0), (0, 0, 1))}
    elif name == "flush":
        twins = {"a seat in the face between stones and edge": bare_seat(mesh, (-2.0, 1.6, 0.0), (0, 0, 1), d=1.5),
                 "a seat in the back, behind a stone's light hole": bare_seat(mesh, (0.0, 0.0, -3.0), (0, 0, -1))}
    else:
        metal = mesh.copy()
        hi = mesh.bounds[1]
        twins = {}
        at, out = channel_end(mesh, stones)
        plate = S.manifold_to_trimesh(repair.to_manifold(metal) + repair.to_manifold(
            T.block(4.0, 4.0, 2.0)).translate(tuple(float(v) for v in at - 0.05 * out)))
        plate.metadata["seats"] = mesh.metadata["seats"]
        twins["a seat past the last stone"] = bare_seat(plate, at - 0.05 * out, out, depth=2.0)
    for what, twin in twins.items():
        if not empty(twin, stones):
            wrong.append(f"{name}: {what} goes unnoticed")
    print(name, "checked", flush=True)
# a flat-bottomed pocket is cut into the face, so the reader still reports it on a piece with a record
pocket = m3d.Manifold.cylinder(0.8, 1.0, circular_segments=96).translate((0, 0, -0.8))
cut = S.manifold_to_trimesh(repair.to_manifold(T.block(14, 10, 3)) - pocket)
for record in (T.CASES["flush"]()[0].metadata["seats"], ()):
    cut.metadata["seats"] = record
    if not any(np.linalg.norm(s.position[:2]) < 0.6 for s in SS.detect_seats(cut)):
        wrong.append(f"a flat-bottomed pocket is not read ({'with' if record else 'without'} a record)")
assert not wrong, "\n".join(wrong)
print("test_seat_false_reads: OK")
