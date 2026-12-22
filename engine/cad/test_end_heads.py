"""Self-check for engine/cad/end_heads.py: a head on each end of a bypass band (toi et moi).

- tube, disc and claw heads in every pairing the shop orders: one closed body, every stone in its seat and held
  (quality.stone_checks measures the finished metal), the two heads' stones apart, the finger hole clear
- a 1 + 6 cluster is held by the designer's 6 + 6 beads (pairs/rg173)
- the recorded reading `rg173` builds whole at US 4, 7 and 12, castable; a ring that is no toi et moi is left alone
Run: cd engine && uv run python cad/test_end_heads.py"""
import json
import warnings
from pathlib import Path

import numpy as np

from cad import end_heads as EH, heads as H, intent as I, plan as P, quality as Q
from cad.types import Assembly, Part, PlanGap

warnings.filterwarnings("ignore")
ID = 17.32
READINGS = json.loads((Path(__file__).resolve().parents[2] / "analysis" / "understanding" / "readings.json").read_text())["readings"]


def rosette(d: float, n: int = 7) -> tuple:
    return tuple(tuple(p) for p in I.cluster_slots(n, d, d)[0].tolist())


def one(kind, shape, L, W):
    return EH.HeadSpec(kind, shape, L, W)


PAIRS = {
    "disc + tube": (EH.HeadSpec("disc", "round", 1.1, 1.1, rosette(1.1)), one("bezel", "round", 1.4, 1.4)),
    "two rounds in claws": (one("claw", "round", 5.0, 5.0), one("claw", "round", 5.0, 5.0)),
    "pear and round in claws": (one("claw", "pear", 7.0, 5.0), one("claw", "round", 4.5, 4.5)),
    "oval and emerald in tubes": (one("bezel", "oval", 7.0, 5.0), one("bezel", "emerald", 6.0, 4.0)),
    "princess claws + small tube": (one("claw", "princess", 4.0, 4.0), one("bezel", "round", 2.0, 2.0)),
    "two discs": (EH.HeadSpec("disc", "round", 1.5, 1.5, rosette(1.5)), EH.HeadSpec("disc", "round", 1.2, 1.2, rosette(1.2))),
}


def ring(specs, id_mm=ID):
    lay = EH.layout(*specs, id_mm, 18)
    path = {"theta": [0, 90, 180], "w": [1.6] * 3, "t": [1.4] * 3}
    asm = Assembly(meta={"intent": {"id_mm": id_mm}})
    asm.add(Part("shank", "shank", P._tube(EH.strand(lay, path), "d", 0.15)[0]),
            EH.build("end_a", lay, 0, 18), EH.build("end_b", lay, 1, 18))
    return lay, asm, P.union(asm)


def test_every_pairing():
    for what, specs in PAIRS.items():
        lay, asm, metal = ring(specs)
        n = sum(len(s.slots) for s in specs)
        rep = Q.stone_checks(metal, asm.stones(), expected=n)
        assert rep["pass"], (what, rep["problems"][:4])
        assert sum(b.volume() > 1e-3 for b in metal.decompose()) == 1, what
        laid = np.array([p for k in (0, 1) for p, _ in EH.stones(lay, k)])
        assert np.allclose(laid, [s.position for s in asm.stones()], atol=1e-6), what  # the intent's stones are the build's


def test_designer_beads():
    P7 = np.array(rosette(1.0))
    b = H.gap_beads(P7, 1.0, 0.55, 0.12)
    r = np.sort(np.linalg.norm(b, axis=1))
    assert len(b) == 12 and np.ptp(r[:6]) < 1e-6 and np.ptp(r[6:]) < 1e-6 and r[0] < 1.0 < r[6], r
    held = (np.linalg.norm(P7[:, None] - b[None], axis=2) < (1.0 + 0.55) / 2).sum(1)
    assert held.min() >= 3, held  # every stone on three sides or more
    assert len(H.gap_beads(np.array([[0.0, 0.0]]), 1.0, 0.5, 0.1)) == 4  # a stone alone: four of its own


def test_recorded_ring():
    import castability as CA
    import design_spec as D
    for us in (4, 7, 12):
        it = I.design_intent(D.from_dict(READINGS["rg173"]["spec"]), None, us_size=us, karat=18)
        assert not it.missing, it.missing
        asm, info = P.build(it)
        assert len(asm.stones()) == 8 == it.expected_stones, len(asm.stones())
        assert {"head.style", "shank.style", "technique:setting.bezel_tube"} <= set(info["claims"]), info["claims"]
        rep = Q.stone_checks(P.union(asm), asm.stones(), expected=8)
        assert rep["pass"], (us, rep["problems"][:3])
        cast, _ = CA.analyse(np.asarray(P.to_mesh(asm).triangles), kind="ring", karat=18)
        assert cast["verdict"] != "fail", (us, {k: c for k, c in cast["checks"].items() if c["verdict"] == "fail"})


def test_other_rings_are_left_alone():
    import design_spec as D
    for name, r in READINGS.items():
        if r["spec"]["piece"]["category"] == "ring" and name != "rg173":
            assert not I.end_head_groups(D.from_dict(r["spec"])), name


def test_unknown_head_is_a_gap():
    try:
        EH.layout(one("tension", "round", 5.0, 5.0), one("claw", "round", 5.0, 5.0), ID, 18)
    except PlanGap as e:
        assert "tension" in str(e)
    else:
        raise AssertionError("a head nobody builds was laid out")


if __name__ == "__main__":
    test_unknown_head_is_a_gap()
    test_other_rings_are_left_alone()
    test_designer_beads()
    test_every_pairing()
    test_recorded_ring()
    print("end heads: tube, disc and claw heads in every pairing; rg173 builds at US 4, 7, 12: OK")
