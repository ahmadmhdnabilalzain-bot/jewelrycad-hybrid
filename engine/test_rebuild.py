"""Self-check for engine/rebuild.py (#194): recognize-and-rebuild from the recorded readings, at 0 Tripo credits.

    cd engine && uv run python test_rebuild.py
"""
import sys
import warnings
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import export  # noqa: E402
import judge as J  # noqa: E402
import rebuild as RB  # noqa: E402
import recommend  # noqa: E402
import render as R  # noqa: E402
import seats as S  # noqa: E402
import shank  # noqa: E402
import understand  # noqa: E402

warnings.filterwarnings("ignore")

# --- plan: which readings the blocks cover ----------------------------------------------------------------------
g = lambda role, setting, count=1, shape="round", arr=None: NS(role=role, setting=setting, count=count,  # noqa: E731
                                                               shape=shape, arrangement=arr)
ring = lambda stones, style="shank.plain", **kw: NS(piece=NS(category="ring"), stones=stones,  # noqa: E731
                                                     shank=NS(style=style, open=False, profile="profile.flat"),
                                                     head=NS(style=None), openwork=kw.get("openwork", False),
                                                     motifs=kw.get("motifs", []))
assert RB.plan(ring([g("centre", "bezel"), g("halo", "pave", 18, arr="halo")]))["head"] == "halo"
assert RB.plan(ring([g("centre", "prong", shape="princess"), g("accent", "pave", 20, arr="row")]))["covered"]
assert not RB.plan(ring([g("centre", "prong")], style="shank.bypass"))["covered"]
_leaf = ring([g("centre", "prong", 8, arr="cluster")], style="shank.bypass", openwork=True, motifs=["custom:leaf"])
assert RB.plan(_leaf)["head"] == "leaf" and RB.plan(_leaf)["covered"]  # H2: a bypass round a leaf cluster
assert not RB.plan(ring([g("centre", "prong", 8, arr="cluster")], style="shank.bypass",
                        motifs=["custom:butterfly"]))["covered"]
assert RB.plan(ring([g("accent", "pave", 22, arr="outline")], openwork=True,
                    motifs=["custom:butterfly"]))["head"] == "butterfly"  # H3: an outlined openwork butterfly
assert not RB.plan(ring([g("accent", "pave", 22, arr="outline")], openwork=True, motifs=["custom:dragon"]))["covered"]

# --- H1 (halo + bezel + shoulder pavé), H6 (princess on claws + pavé) and H2 (bypass leaf) from their readings --
# H2: 8 read + a stone at each tip; H3: the outlined wings' run at the pavé pitch (22 read)
for key, n_stones in (("H1", 1 + 18 + 14), ("H6", 1 + 20), ("H2", 8 + 2), ("H3", 19)):
    spec = understand.understand(None, key=key, provider=None)
    rec = recommend.recommend(spec, karat=18, us_size=7)
    target = float(rec.size["id_mm"])
    metal, gems, rows, rep = RB.rebuild(None, spec, rec, 18, target, "cubic_zirconia")
    assert rep["plan"]["covered"] and len(gems) == n_stones, (key, len(gems), rep["plan"])
    id_mm = shank.measure_id(metal)  # once per ring: ~30 s on a 1M-face mesh
    assert abs(id_mm - target) < 0.02, (key, id_mm)
    man = S.trimesh_to_manifold(metal)
    assert man.status().name == "NoError" and man.volume() > 0 and len(man.decompose()) == 1, key
    # no sheets that only touch (run 14: thousands of pinch edges, sealed by export with 1 mm balls on H1-H3); a few
    # micro-edges are fused by export's 0.12 mm rods
    assert len(export.pinch_edges(metal)) <= 10, (key, len(export.pinch_edges(metal)))
    # every stone free in its seat: a stone buried in metal (a membrane, a pavilion through the seat) renders black
    # (the centre and an even spread of the rest: every stone costs a boolean against the whole ring, and CI has a
    # 45 minute budget for the suite)
    for st in [gems[0]] + gems[1::max(1, (len(gems) - 1) // 8)]:
        gem = S.trimesh_to_manifold(R.stone_render_mesh(st))
        # beads and claws grip the girdle (a rail bead reaches 0.43 × stone in, seats RULES bead_rail_offset): ~7-9 %
        assert (gem ^ man).volume() < 0.10 * gem.volume(), (key, st)
    seats = J.pave_seat_layout(J.sample_surface(metal, J.SEAT_POINTS)[0])
    pave = sum(int(x.count) for x in spec.stones if x.setting == "pave")
    assert seats["count"] >= pave / 3, (key, seats, pave)  # judge.pave_seat_layout's floor: real seats, not bumps
    print(f"{key}: {len(gems)} stones, ID {id_mm:.3f} / {target:.3f}, {seats['count']} seat pits "
          f"for {pave} pavé stones, {rep['faces']} faces")

# --- smooth_sculpt: noise removed, the bore and the volume kept ---------------------------------------------------
m = trimesh.creation.icosphere(4, 5.0)
rng = np.random.default_rng(0)
noisy = m.copy()
noisy.vertices += rng.normal(0, 0.05, noisy.vertices.shape)
fixed = noisy.vertices[:, 2] < -4.0
out = RB.smooth_sculpt(noisy, fixed=fixed)
assert np.allclose(out.vertices[fixed], noisy.vertices[fixed])
assert abs(out.volume / noisy.volume - 1) < 0.01
r = np.linalg.norm(out.vertices, axis=1)
assert r[~fixed].std() < 0.6 * np.linalg.norm(noisy.vertices, axis=1)[~fixed].std(), "the noise is smoothed"
print("test_rebuild: OK")
