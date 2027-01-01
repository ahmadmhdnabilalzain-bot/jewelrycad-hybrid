"""Run: uv run python engine/test_pave_held.py  (offline, about two minutes)

Every stone of a paved surface passes the piece's own stone gate (cad.quality.stone_checks): its point stands free, its
pavilion rests on the seat and beads hold it. Flat, domed, waved, saddle and tightly rolled fields, one size or with
smaller stones in the gaps; then the builders that place their own round stones (links, drops).
"""
import numpy as np
import trimesh

import export
import parts
import seats
import surface_pave as sp
from cad import quality as Q


def sheet(height, nu=161, nv=129, thick=1.6) -> trimesh.Trimesh:
    """A closed 10 x 8 sheet whose top is height(x, y)."""
    u, v = np.meshgrid(np.linspace(-5, 5, nu), np.linspace(-4, 4, nv), indexing="ij")
    z = height(u, v) * np.ones_like(u)
    top = np.stack([u, v, z], -1).reshape(-1, 3)
    i = np.arange(nu * nv).reshape(nu, nv)
    a, b, c, d = i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel()
    f = np.concatenate([np.c_[a, b, c], np.c_[a, c, d]])
    loop = np.concatenate([i[:, 0], i[-1, 1:], i[::-1, -1][1:], i[0, ::-1][1:-1]])
    nxt, n = np.roll(loop, -1), nu * nv
    side = np.concatenate([np.c_[nxt, loop, loop + n], np.c_[nxt, loop + n, nxt + n]])
    m = trimesh.Trimesh(np.concatenate([top, top - [0, 0, thick]]), np.concatenate([f, f[:, ::-1] + n, side]), process=False)
    assert m.is_watertight and m.volume > 0
    return m


FIELDS = {
    "flat": lambda x, y: 0 * x,
    "dome": lambda x, y: -(x * x / 18 + y * y / 14),
    "wave": lambda x, y: -(x * x / 18 + y * y / 14) + 0.25 * np.sin(0.9 * x) * np.cos(0.8 * y),
    "saddle": lambda x, y: x * x / 20 - y * y / 16,
    "rolled": lambda x, y: np.sqrt(np.maximum(25 - y * y, 1.0)) - 5,
}


def gate(name, metal, stones):
    g = Q.stone_checks(metal, stones, expected=len(stones))
    assert g["pass"], f"{name}: {len(g['problems'])} problems of {len(stones)} stones, {g['problems'][:4]}"


for name, height in FIELDS.items():
    m = sheet(height)
    c = m.triangles_center
    mask = (np.abs(c[:, 0]) < 3.6) & (np.abs(c[:, 1]) < 2.8) & (m.face_normals[:, 2] > 0.5)
    for d, fill in ((0.8, ()), (1.0, ()), (1.3, None)):
        st = sp.surface_pave(sp.SurfaceRegion(m, mask), d, skin=0.8, seat_depth=0.0, fill_sizes=fill)
        rep = st.meta["report"]
        assert min(st.meta["beads_per_stone"]) >= sp.HELD_BY, rep
        assert rep["stones"] >= 12 and rep["left_out_unheld"] <= 0.1 * rep["stones"], rep
        metal, _ = sp.apply(m, [st])
        stones = [export.Stone("round", (float(s),), tuple(f[:3, 3] + f[:3, 2] * seats.girdle_level("round", s, kind=k)),
                               tuple(f[:3, 2]), "pave") for s, f, k in st.stones]
        gate(f"{name} {d}", seats.trimesh_to_manifold(metal), stones)
        print(f"ok {name}, {d} mm: {rep['stones']} stones {rep['sizes']}, left out {rep['left_out_unheld']}, "
              f"beads per stone {rep['beads_per_stone']}")

for part in (parts.pave_link(14.0, 8.0, karat=18), parts.pave_drop(karat=18)):
    gate(part.name, part.man, part.stones)
    print(f"ok {part.name}: {len(part.stones)} stones")

for width in (2.4, 2.6, 3.2, 4.0):  # a slanted outline's lowest corner is beside its bottom eye, not over it
    link = parts.pave_link(14.0, width, karat=18)
    n = len(parts.solid_bodies(link.man))
    assert n == 1, f"pavé link {width} mm wide: {n} bodies, an eye hangs free"
    print(f"ok pavé link {width} mm wide: one body")
