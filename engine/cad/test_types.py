"""Self-check for engine/cad/types.py (the full-CAD contract, #288): a synthetic band + head + stone, no network.

    cd engine/cad && uv run python test_types.py
"""
import os
import sys

# first, before any other import: run from engine/cad, engine/cad/types.py would shadow the stdlib `types`
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]

from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ENGINE.parent), str(ENGINE)]  # `from engine.cad import ...` style and the engine modules

import cadquery as cq  # noqa: E402
import numpy as np  # noqa: E402

from cad.types import CHORD_MM, Assembly, Component, Part, Ref, StonePlacement  # noqa: E402

# a band round the finger axis Y (FRAME), a cylinder head on +Z with a seat cut through into the band, a bead on top
R_in, R_out, w = 8.66, 10.16, 2.5
band = cq.Workplane("XZ").circle(R_out).circle(R_in).extrude(w / 2, both=True)
head = cq.Workplane("XY").workplane(offset=R_out - 0.5).circle(1.6).extrude(2.0)
seat = cq.Workplane("XY").workplane(offset=R_out + 0.6).circle(1.0).extrude(3.0)
bead = cq.Workplane("XY").sphere(0.3).translate((1.15, 0, R_out + 1.5))  # on the seat's rim, over the head top
stone = StonePlacement("round", (2.0,), (0, 0, R_out + 1.0), (0, 0, 2.0), "bezel", material="cubic_zirconia")
assert stone.direction == (0.0, 0.0, 1.0) and stone.size_mm == (2.0,)

asm = Assembly().add(Part("band", "shank", band),
                     Part("head", "head", head, stones=[stone], cutters=[seat], retainers=[bead]))
assert stone.part == "head" and asm.stones() == [stone] and asm.by_role("shank")[0].name == "band"
try:
    asm.add(Part("band", "shank", band))
    raise AssertionError("duplicate part names must be refused")
except ValueError:
    pass
for bad in (lambda: Part("x", "blob", band), lambda: StonePlacement("round", (1.0,), (0, 0, 0), (0, 0, 0)),
            lambda: StonePlacement("round", (1.0,), (0, 0, 0), setting="glued")):
    try:
        bad()
        raise AssertionError("invalid input accepted")
    except ValueError:
        pass

m = asm.to_mesh()
assert m.is_watertight and m.body_count == 1, (m.is_watertight, m.body_count)
# cut and retainer order: the seat removed from band + head, then the bead added (it stands over the head top)
assert m.vertices[:, 2].max() > R_out + 1.5 + 0.25, "the bead is kept"
exact = band.union(head).cut(seat).union(bead).val().Volume()
assert abs(m.volume - exact) < 1e-3 * exact, (m.volume, exact)
# production tessellation (#280): every vertex of the bore within CHORD_MM of the exact cylinder
# (the chord error is largest at the midpoints of the edges round the bore)
rv = np.hypot(m.vertices[:, 0], m.vertices[:, 2])
e = m.edges_unique[(np.abs(rv[m.edges_unique]) - R_in < 1e-3).all(1) & (np.abs(rv[m.edges_unique] - R_in) < 1e-3).all(1)]
mid = m.vertices[e].mean(1)
sag = R_in - np.hypot(mid[:, 0], mid[:, 2])
assert len(e) and sag.max() <= CHORD_MM + 2e-4, sag.max()

# export round trip and the Component protocol
ex = asm.export_stones()[0]
assert ex.material == "cubic_zirconia" and ex.extra["part"] == "head"
assert StonePlacement.from_export(ex) == stone


class Solitaire:
    name = "test_solitaire"

    def fit(self, ref, region):
        return {"id_mm": ref.id_mm}

    def build(self, params):
        return [Part("band2", "shank", band)]


assert isinstance(Solitaire(), Component)
assert Solitaire().fit(Ref(spec=None, id_mm=17.32), {}) == {"id_mm": 17.32}
print(f"test_types: OK ({len(m.faces)} faces at chord {CHORD_MM} mm)")
