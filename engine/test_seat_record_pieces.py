"""rg154 and rg173 in both weights: any one stone missing is noticed in the customer's pictures, centre stones included.

    cd engine && PYTHONPATH=$PWD python -P test_seat_record_pieces.py [rg154 rg173]

Each ring is built as its own build.py cuts it (no photo, no sign-off), then every single stone is left out in turn and
the pictures' seat check (`seat_stones.fill`) must refuse; with all stones in it must pass. A record of a seat that is
not cut (a planted fault) must not refuse a true piece.
"""
import importlib.util
import sys
import warnings
from pathlib import Path

import numpy as np

import seat_stones as SS

warnings.filterwarnings("ignore")
PIECES = Path(__file__).resolve().parents[1] / "agent" / "pieces"


def build(name: str, light: bool):
    spec = importlib.util.spec_from_file_location(f"piece_{name}", PIECES / name / "build.py")
    module = sys.modules[spec.name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if name == "rg154":
        metal, stones, _ = module.solid(*module.fit_camera(module.PHOTO_PX)[:2], light)
    else:
        metal, stones = module.solid(module.make_camera(), light)
    return metal, stones


def empty(mesh, stones, seats):
    return SS.fill(mesh, stones, seats=seats, invent=False)[1]["empty_seats"]


def check(name: str, light: bool) -> list[str]:
    what = f"{name} {'light' if light else 'standard'}"
    mesh, stones = build(name, light)
    found = SS.detect_seats(mesh)
    wrong = []
    if n := empty(mesh, stones, found):
        wrong.append(f"{what}: {n} seats read empty with all {len(stones)} stones in")
    missed = [i for i in range(len(stones)) if empty(mesh, stones[:i] + stones[i + 1:], found) < 1]
    if missed:
        wrong.append(f"{what}: a missing stone goes unnoticed for no. {missed} of {len(stones)}")
    # planted: the record names a seat 3 mm over the metal, where none is cut: not borne out, so no refusal
    spec, pose = mesh.metadata["seats"][0]
    lifted = np.array(pose, float)
    lifted[:, 3] += 3.0 * lifted[:, 2]
    planted = mesh.copy()
    planted.metadata["seats"] = [*mesh.metadata["seats"], (spec, lifted)]
    if empty(planted, stones, found):
        wrong.append(f"{what}: a recorded seat that is not cut refuses a true piece")
    print("FAIL" if wrong else "ok  ", what, f"{len(stones)} stones, {len(stones)} left out in turn", *wrong, flush=True)
    return wrong


if __name__ == "__main__":
    wrong = [w for name in (sys.argv[1:] or ("rg154", "rg173")) for light in (False, True) for w in check(name, light)]
    assert not wrong, "\n".join(wrong)
    print("test_seat_record_pieces: OK")
