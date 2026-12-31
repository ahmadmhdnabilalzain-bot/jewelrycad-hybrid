"""uv run python -P engine/cad/test_fitting_signoff.py: a plain pair with each bought fitting that hangs or stands on
a cast seat, signed off as a finished piece: drops on lever backs (the cast eye), studs on omega backs (the boss), and
each refused with that cast part thinned. Their hinges are in the bought parts (test_joints_worn turns them), so there
is no knuckle of ours to thin and no jam of ours to plant."""
from __future__ import annotations

import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import manifold3d as m3d
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import design_spec as D  # noqa: E402
import seats  # noqa: E402
from bench import checklist, versions  # noqa: E402
from bench.piece import Piece  # noqa: E402
from cad import earring_build as EBU, intent as I  # noqa: E402


def plain_pair(piece_type: str, fitting: str, shave=None) -> Piece:
    spec = D.from_dict({"piece": {"category": "earring", "type": piece_type}, "stones": [], "motifs": [],
                        "findings": [{"type": fitting}], "notes": ""})
    d = I.design_intent(spec, None, karat=18)
    [e] = [{"name": x.name, "template": x.template, "params": dict(x.params)} for x in d.elements]
    left, right = EBU.pair(EBU.one_earring(e, 18))
    items = [*left, *right]
    solids = [i.solid for i in items]
    if shave:
        solids[0] = solids[0] - shave(solids[0].bounding_box())      # the left casting only
    metal = trimesh.util.concatenate([seats.manifold_to_trimesh(s) for s in solids])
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


def refused(piece: Piece) -> list:
    rep = versions.standard(piece, tempfile.mkdtemp())
    assert not rep["castable"], "a part thinned to a skin was signed"
    return rep["failing"]


def test_a_lever_back_eye_thinned_to_a_skin_is_refused():
    def shave(box):    # the front of the eye's top: 0.1 mm of its wire is left
        return m3d.Manifold.cube([box[3] - box[0], 1.2, 1.0]).translate([box[0], box[4] - 1.2, -0.2])

    failing = refused(plain_pair("earring.drop", "finding.lever_back", shave))
    assert any(f.startswith("casting: thickness") for f in failing), failing


def test_an_omega_post_boss_thinned_to_a_skin_is_refused():
    def shave(box):    # round the post's bore: 0.1 mm of boss is left
        ring = m3d.Manifold.cylinder(1.0, 1.6, 1.6, 96) - m3d.Manifold.cylinder(1.0, 0.66, 0.66, 96)
        return ring.translate([(box[0] + box[3]) / 2, (box[1] + box[4]) / 2, box[2] - 0.1])

    failing = refused(plain_pair("earring.stud", "finding.omega", shave))
    assert any(f.startswith("casting: thickness") for f in failing), failing


def test_an_omega_post_boss_with_a_quarter_millimetre_wall_is_refused():
    def shave(box):    # round the post's bore (1.1 wide, 1.0 deep): 0.25 mm of boss is left
        ring = m3d.Manifold.cylinder(1.0, 1.6, 1.6, 96) - m3d.Manifold.cylinder(1.0, 0.8, 0.8, 96)
        return ring.translate([(box[0] + box[3]) / 2, (box[1] + box[4]) / 2, box[2] - 0.1])

    failing = refused(plain_pair("earring.stud", "finding.omega", shave))
    assert any("wall of a bore" in f or f.startswith("wall.hollow") for f in failing), failing


if __name__ == "__main__":
    for test in (test_drops_on_lever_backs_pass_the_sign_off, test_studs_on_omega_backs_pass_the_sign_off,
                 test_a_lever_back_eye_thinned_to_a_skin_is_refused,
                 test_an_omega_post_boss_thinned_to_a_skin_is_refused,
                 test_an_omega_post_boss_with_a_quarter_millimetre_wall_is_refused):
        test()
        print("ok", test.__name__)
