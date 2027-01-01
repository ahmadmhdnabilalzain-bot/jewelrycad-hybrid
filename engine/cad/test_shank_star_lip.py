"""Run: PYTHONPATH=engine python -P engine/cad/test_shank_star_lip.py: rg154's row band leaves no fin between a pavé seat
and the band's side. The bright cut over each girdle stopped 0.095 short of the edge and left the band's rounded corner
standing that thin (CI: "wire 0.094"), seen or missed by the gauge as its random samples fell. Measured here on sections
of the metal, across the band at every row stone, no sampling."""
import os
import sys

sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]

import json
from pathlib import Path

import numpy as np

ENGINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ENGINE.parent), str(ENGINE)]

import design_spec as D  # noqa: E402
import seats  # noqa: E402
from cad import intent as I  # noqa: E402
from cad import plan  # noqa: E402

US_SIZES = (4, 7, 12)
RIM_MM = 0.15                                           # the designer's ring: 1.2 of band on a 0.9 stone
LEVELS = (-0.1, -0.05, -0.02, 0.02, 0.05, 0.08, 0.11)   # from the girdle's top, along the stone's axis
ALONG = (-0.55, -0.2, 0.0, 0.2, 0.55)                             # along the row, from the stone's centre


def thinnest_rim(us: int) -> tuple[float, tuple]:
    """The narrowest run of metal met going across the band beyond a row stone's seat: (mm, (stone, along, level, side))."""
    entry = json.loads((ENGINE.parent / "analysis/understanding/readings.json").read_text())["readings"]["rg154"]
    asm, _ = plan.build(I.design_intent(D.from_dict(entry.get("spec", entry)), None, us_size=us))
    mesh = seats.manifold_to_trimesh(asm.union())
    row = [s for s in asm.stones() if s.setting == "pave"]
    assert len(row) >= 9, len(row)
    worst = (np.inf, None)
    y = np.array([0.0, 1.0, 0.0])
    for i, s in enumerate(row):
        c, n = np.array(s.position, float), np.array(s.direction, float)
        t = np.cross(y, n)
        for along in ALONG:
            cut = mesh.section(plane_origin=c + along * t, plane_normal=t)
            lines = [np.c_[(p - c) @ y, (p - c) @ n] for p in cut.discrete]
            a = np.vstack([q[:-1] for q in lines])
            b = np.vstack([q[1:] for q in lines])
            for level in LEVELS:
                hit = (a[:, 1] > level) != (b[:, 1] > level)
                u = a[hit, 0] + (level - a[hit, 1]) / (b[hit, 1] - a[hit, 1]) * (b[hit, 0] - a[hit, 0])
                u = np.sort(u)            # every crossing: dropping a far one would swap metal and air
                for lo, hi in zip(u[::2], u[1::2]):
                    for side, near, far in ((1, lo, hi), (-1, -hi, -lo)):
                        # the run starts inside the row band: the second strip runs 2 mm further out
                        if 0.45 * max(s.size_mm) < near < 0.8 and far - near < worst[0]:
                            worst = (float(far - near), (i, along, level, side))
    return worst


def test_no_fin_between_a_row_seat_and_the_bands_side():
    found = {us: thinnest_rim(us) for us in US_SIZES}
    for us, (mm, at) in found.items():
        print(f"  US {us}: thinnest {mm:.3f} at stone, along, level, side = {at}")
    assert all(mm >= RIM_MM for mm, _ in found.values()), {us: round(mm, 3) for us, (mm, _) in found.items()}


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name, flush=True)
