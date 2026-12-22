"""The customer job's bracelet step (engine/job.py): reading + order -> the built, checked cast metal, from CAD alone
(no 3D sketch, no Tripo credit)."""
from __future__ import annotations

import time

import seats as S

from . import build, read, verify
from .model import Order

ORDER_KEYS = ("length_mm", "wrist_mm", "inner_mm")


def order_from(size) -> Order:
    """The job's size argument -> Order. A ring size (number or {'us': ...}) does not size a bracelet."""
    size = size if isinstance(size, dict) else {}
    return Order(**{k: float(size[k]) for k in ORDER_KEYS if size.get(k) is not None})


def step_bracelet(spec, size, karat: int):
    """((metal trimesh, gems, bought, bodies, stone grading), report). `bodies`: the separate cast bodies the STL
    must hold."""
    t0 = time.time()
    design = read(spec, order_from(size), karat)
    piece = build(design)
    rep = verify(piece, design)
    rep |= {"builder": f"cad.bracelets ({design.kind})", "surface": design.surface,
            "decisions": [" | ".join(d) for d in design.decisions], "not_built": list(design.unbuilt),
            "notes": list(piece.notes), "bought": piece.bought, "seconds": round(time.time() - t0, 1)}
    mesh = S.manifold_to_trimesh(piece.metal())
    return (mesh, list(piece.stones), list(piece.bought), len(piece.parts), rep["stone_grading"]), rep


def step_quality(grading: dict):
    """The builder's stone grading as the job's quality record (verify.cad_stone_seats reads it)."""
    return None, {"stones": grading, "verdict": "pass" if grading["pass"] else "fail"}
