"""Run: uv run python engine/test_gate_reading.py. The stone gate reads the same metal the same way: a paved dome cut
with its through-holes 0 or 0.02 mm past (the same cavity, so the same metal) gives every stone the same verdict, and a bead short of its reach is never credited."""
import numpy as np
import trimesh

import export
import seats
import surface_pave as sp
from cad import quality as Q

u, v = np.meshgrid(np.linspace(-5, 5, 161), np.linspace(-4, 4, 129), indexing="ij")
top = np.stack([u, v, -(u * u / 18 + v * v / 14)], -1).reshape(-1, 3)
i = np.arange(u.size).reshape(u.shape)
a, b, c, d = i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel()
f = np.concatenate([np.c_[a, b, c], np.c_[a, c, d]])
loop = np.concatenate([i[:, 0], i[-1, 1:], i[::-1, -1][1:], i[0, ::-1][1:-1]])
nxt, n = np.roll(loop, -1), u.size
side = np.concatenate([np.c_[nxt, loop, loop + n], np.c_[nxt, loop + n, nxt + n]])
dome = trimesh.Trimesh(np.concatenate([top, top - [0, 0, 1.6]]), np.concatenate([f, f[:, ::-1] + n, side]), process=False)
mask = (np.abs(dome.triangles_center[:, 0]) < 3.6) & (np.abs(dome.triangles_center[:, 1]) < 2.8) & (dome.face_normals[:, 2] > 0.5)

read = []
for past in (0.0, 0.02):
    seats.HOLE_PAST = past
    seats._cached.cache_clear()
    st = sp.surface_pave(sp.SurfaceRegion(dome, mask), 0.8, skin=0.8, seat_depth=0.0, fill_sizes=())
    metal = seats.trimesh_to_manifold(sp.apply(dome, [st])[0])
    stones = [export.Stone("round", (float(s),), tuple(x[:3, 3] + x[:3, 2] * seats.girdle_level("round", s, kind=k)),
                           tuple(x[:3, 2]), "pave") for s, x, k in st.stones]
    read.append([r["retained"] for r in Q.stone_checks(metal, stones)["rows"]])
    print(f"hole past {past}: {sum(read[-1])} of {len(stones)} retained, metal {metal.volume():.4f} mm3", flush=True)
assert read[0] == read[1], [k for k, (x, y) in enumerate(zip(*read)) if x != y]

# one bead by one 0.8 stone, turned in 1° steps and moved 0.005: 0.012 short of the 0.06 reach is always refused,
# 0.012 past it always credited
D, BD = 0.8, 0.35
pin = seats._cached("bead", BD, seats.pave_bead_height(D), seats.RULES["bead_embed"], tess=seats.bead_tess(BD))
stone = export.Stone("round", (D,), (0, 0, seats.girdle_level("round", D, kind="seat")), (0, 0, 1), "pave")
for over, credited in ((0.048, False), (0.072, True)):
    pin_at = seats.place(pin, seats.frame_at(np.array([D / 2 + BD / 2 - over, 0, 0.0]), np.array([0, 0, 1.0])))
    seen = {Q.stone_checks(pin_at.rotate([0, 0, k + 0.37]).translate([0.005 * (k % 2), 0, 0]),
                           [stone])["rows"][0]["hold_gap_deg"] < 360 for k in range(0, 60)}
    assert seen == {credited}, f"a bead {over} over the girdle: credited {seen}"
print("test_gate_reading: OK")
