"""uv run python -P engine/cad/test_fitting_signoff.py: a plain pair with each bought fitting that hangs or stands on
a cast seat, signed off as a finished piece: drops on lever backs (the cast eye), studs on omega backs (the boss)."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import design_spec as D  # noqa: E402
import seats  # noqa: E402
from bench import checklist, versions  # noqa: E402
from bench.piece import Piece  # noqa: E402
from cad import earring_build as EBU, intent as I  # noqa: E402


def plain_pair(piece_type: str, fitting: str) -> Piece:
    spec = D.from_dict({"piece": {"category": "earring", "type": piece_type}, "stones": [], "motifs": [],
                        "findings": [{"type": fitting}], "notes": ""})
    d = I.design_intent(spec, None, karat=18)
    [e] = [{"name": x.name, "template": x.template, "params": dict(x.params)} for x in d.elements]
    left, right = EBU.pair(EBU.one_earring(e, 18))
    items = [*left, *right]
    metal = trimesh.util.concatenate([seats.manifold_to_trimesh(i.solid) for i in items])
    box = items[0].solid.bounding_box()
    order = checklist.Order("earrings", bodies=2, design=fitting.split(".")[-1], length_mm=round(box[4] - box[1], 2))
    return Piece(metal, [], order, camera=None, photo_stones=[])


def signed(piece_type: str, fitting: str) -> None:
    rep = versions.standard(plain_pair(piece_type, fitting), tempfile.mkdtemp())
    assert rep["castable"], rep["failing"]


def test_drops_on_lever_backs_pass_the_sign_off():
    signed("earring.drop", "finding.lever_back")


def test_studs_on_omega_backs_pass_the_sign_off():
    signed("earring.stud", "finding.omega")


if __name__ == "__main__":
    for test in (test_drops_on_lever_backs_pass_the_sign_off, test_studs_on_omega_backs_pass_the_sign_off):
        test()
        print("ok", test.__name__)
