"""Run: uv run python engine/test_job_halo.py  (offline, synthetic, under a minute)

The seats step's halo ring (job._halo_seats, #144): a halo row read round a cut centre gets its own seats. On a
flat head plate the n melee are seated on one ring round the centre axis, at least HALO_GAP apart and clear of
the centre girdle, each cut into the metal (the piece stays one closed solid). A plate too small to hold the
ring, a centre that does not face up or is not round, gives no ring;
round a bezel-set centre the ring stands off the bezel wall.
"""
import math

import manifold3d as m3d
import numpy as np
import trimesh

import export
import job
import seats
import stone_policy as S


def plate(r, h=1.5, seg=128):
    m = m3d.Manifold.cylinder(h, r, r, seg).to_mesh()
    return trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts, process=True)


def centre_at(d, top=1.5, z=(0.0, 0.0, 1.0)):
    frame = seats.frame_at(np.array([0.0, 0.0, top - S.crown_height('cz', d)]), np.array(z), np.array([0.0, 1.0, 0]))
    return {'shape': 'round', 'size_mm': (d, d), 'seat_frame': frame}


c, w, n = 2.1, 1.0, 10
head = plate(3.0)
got = job._halo_seats(seats, S, export, head, centre_at(c), w, n, 'cz', 18)
assert got is not None, "a 6 mm plate holds the halo ring"
out, gems, row, sets = got
assert len(sets) == n
assert len(gems) == n, len(gems)
P = np.array([g.position for g in gems])
r = np.linalg.norm(P[:, :2], axis=1)
m = row['size_mm'][0]
R = max((c + m) / 2 + job.HALO_GAP, (m + job.HALO_GAP) / (2 * math.sin(math.pi / n)))
assert np.allclose(r, R, atol=1e-6), (r, R)
gaps = [np.linalg.norm(P[k, :2] - P[(k + 1) % n, :2]) - m for k in range(n)]
assert min(gaps) >= job.HALO_GAP - 1e-6, gaps
assert R - m / 2 >= c / 2 + job.HALO_GAP - 1e-6, "clear of the centre girdle"
assert job.solid_ok(out) and out.volume < head.volume - 0.05 * n, (head.volume, out.volume)
assert row['seat'].startswith(f'{n} seats cut on a ring'), row
print(f"halo ring: {n} x {m} mm on r {R:.3f}, min gap {min(gaps):.3f}, metal {head.volume - out.volume:.2f} mm3 cut")

assert job._halo_seats(seats, S, export, plate(1.2), centre_at(c), w, n, 'cz', 18) is None, "no metal under the ring"
assert job._halo_seats(seats, S, export, head, centre_at(c, z=(1.0, 0, 0)), w, n, 'cz', 18) is None, "head not up"
oval = centre_at(c) | {'shape': 'oval', 'size_mm': (3.0, 2.1)}
assert job._halo_seats(seats, S, export, head, oval, w, n, 'cz', 18) is None, "an oval's halo is not a circle"
# round a bezel-set centre the ring stands off the bezel wall too
_, gb, rb, _ = job._halo_seats(seats, S, export, head, centre_at(c), w, n, 'cz', 18, wall=0.45)
rb_r = np.linalg.norm(np.array(gb[0].position)[:2])
assert rb_r - rb['size_mm'][0] / 2 >= c / 2 + 0.45 + job.HALO_GAP - 1e-6, rb_r
print("job halo: all checks passed")
