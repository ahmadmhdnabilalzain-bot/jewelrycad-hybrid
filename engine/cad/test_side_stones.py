"""Self-check of cad.side_stones (brief 17): a three-stone ring builds as one body with every stone held, at three
ring sizes, for round and fancy cuts; the three culets are level and no two girdles touch. No network.

    cd engine/cad && uv run python test_side_stones.py
"""
import os
import sys

# first, before any other import: run from engine/cad, engine/cad/types.py would shadow the stdlib `types`
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]

import warnings
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ENGINE.parent), str(ENGINE)]
warnings.filterwarnings("ignore", category=RuntimeWarning)

import numpy as np  # noqa: E402

import design_spec as D  # noqa: E402
from cad import intent as I  # noqa: E402
from cad import plan, quality  # noqa: E402
from cad.side_stones import SIDE_GAP_MM  # noqa: E402

CUTS = (("round", "round"), ("oval", "pear"), ("emerald", "baguette"))


def spec(centre: str, side: str) -> "D.DesignSpec":
    stone = {"count": 1, "setting": "prong", "size_rel": 0.36}
    return D.from_dict({
        "piece": {"category": "ring", "type": "ring.solitaire"}, "symmetry": "mirror",
        "shank": {"style": "shank.plain", "profile": "profile.d_shape", "width_class": "medium"},
        "head": {"style": "head.prong_4", "height_class": "medium"},
        "stones": [{**stone, "role": "centre", "shape": centre, "arrangement": "single"},
                   {**stone, "role": "side", "shape": side, "arrangement": "pair", "count": 2, "size_rel": 0.22}]})


def test_three_stone_rings_build_and_hold_every_stone():
    for centre, side in CUTS:
        for us in (4, 7, 12):
            it = I.design_intent(spec(centre, side), None, us_size=us)
            assert not it.missing, f"{centre}+{side} US {us}: {it.missing}"
            heights = [np.linalg.norm(s.position) for s in it.stones]
            apart = min(np.linalg.norm(np.subtract(a.position, b.position)) - (min(a.size_mm) + min(b.size_mm)) / 2
                        for k, a in enumerate(it.stones) for b in it.stones[k + 1:])
            assert apart >= SIDE_GAP_MM - 0.1, f"{centre}+{side} US {us}: girdles {apart:.2f} apart"
            assert heights[1] == heights[2] <= heights[0], f"{centre}+{side} US {us}: side heights {heights}"
            asm, _ = plan.build(it)
            mesh = plan.to_mesh(asm)
            assert mesh.is_watertight and len(mesh.split(only_watertight=False)) == 1, f"{centre}+{side} US {us}: not one body"
            held = quality.stone_checks(asm.union(), asm.stones(), expected=3)
            assert held["pass"], f"{centre}+{side} US {us}: {held['problems']}"
            assert quality.gauge_check(mesh, "ring", 18)["pass"], f"{centre}+{side} US {us}: not castable"
            print(f"  {centre} + 2 {side} US {us}: {mesh.volume:.0f} mm3")


if __name__ == "__main__":
    test_three_stone_rings_build_and_hold_every_stone()
    print("ok test_three_stone_rings_build_and_hold_every_stone")
