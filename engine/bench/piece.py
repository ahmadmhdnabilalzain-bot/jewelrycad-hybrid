"""The contract between a hand-built piece and the exam (analysis/proof_plan/20_agent.md, tools/bench_exam.py).

agent/pieces/<id>/build.py defines

    def build(photo: Path) -> Piece

from the photo alone: it writes nothing, renders nothing and reads no file of its own apart from the photo and code.
"""
from __future__ import annotations

from dataclasses import dataclass

import trimesh

import export
import final_check

from .camera import Camera
from .checklist import Order


@dataclass(frozen=True)
class Piece:
    metal: trimesh.Trimesh                  # the finished casting(s), finger hole and seats cut, no stones in it
    stones: list[export.Stone]
    order: Order                            # order.design is the piece's id
    camera: Camera                          # the camera every comparison with the photo used
    # counted on the PHOTO, never taken from `stones`: [final_check.ReadStones(role, shape, count, size)], [] for none
    photo_stones: list[final_check.ReadStones]
    findings: tuple = ()                    # bought parts in place, (name, trimesh): 3DM only, never in the STL
    assembly: object = None                 # a bracelet's linked bodies (cad.bracelets.model.Piece); metal = its parts
