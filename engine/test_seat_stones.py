"""Self-check for engine/seat_stones.py (#194): seats found on engine-built seats of known stones.

    cd engine && uv run python test_seat_stones.py
"""
import dataclasses
import warnings

import manifold3d as m3d
import numpy as np

import render as R
import render_judge as RJ
import seat_stones as SS
import seats as S
import shank

warnings.filterwarnings("ignore")


def nearest(found, stone):
    P = np.array([f.position for f in found])
    j = int(np.argmin(np.linalg.norm(P - np.asarray(stone.position), axis=1)))
    return found[j], float(np.linalg.norm(P[j] - np.asarray(stone.position)))


# --- pavé on a band: two fields of known melee (1.0 and 1.5 mm) on opposite sides ------------------------------
band = shank.make_shank(17.3, "classic", width_bottom=6, thickness_bottom=2.2, width_top=6, thickness_top=2.2)
R0 = 17.3 / 2 + 2.2
fr = np.eye(4)
fr[:3, :3] = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]]).T
sets = [S.pave_field(S.SurfacePatch("cylinder", fr, size_u=10, size_v=4.5, radius=R0), 1.0),
        S.pave_field(S.SurfacePatch("cylinder", fr @ np.diag([-1, -1, 1, 1]), size_u=10, size_v=4.5, radius=R0), 1.5)]
ring = S.apply_settings(band, sets)
truth = [R.stone_from_solid(g) for g in S.stone_solids(sets)]
found = SS.detect_seats(ring, claws=False, votes=False)
assert len(found) == len(truth), (len(found), len(truth))
for t in truth:
    f, dist = nearest(found, t)
    d = t.dims[0]
    assert dist < 0.15 * d, (d, dist)
    assert abs(f.d / d - 1) < 0.12, (d, f.d)
    assert float(f.normal @ np.asarray(t.direction)) > 0.97
print(f"pavé: {len(found)}/{len(truth)} seats, sizes within 12 %, girdles within 0.15 x stone")

# placed stones cover every seat; an empty seat is counted
stones, rep = SS.fill(ring, truth, seats=found)
assert rep["empty_seats"] == 0 and rep["seats_found"] == len(truth) and rep["source"] == "placements", rep
stones, rep = SS.fill(ring, truth[:-3], seats=found)
assert rep["empty_seats"] == 3, rep
# a hole in the middle of the field is as empty as one at its end: tight girdles around it do not make it a gap
stones, rep = SS.fill(ring, truth[:20] + truth[23:], seats=found)
assert rep["empty_seats"] == 3, rep
stones, rep = SS.fill(ring, [], seats=found)  # a designer STL: one stone per seat
assert rep["source"] == "detected" and len(stones) == len(found) and rep["empty_seats"] == 0
stones, rep = SS.fill(ring, [], seats=found, invent=False)  # a job's own render never invents stones (#285)
assert not stones and rep["empty_seats"] == len(found) and rep["source"] == "none", rep

# --- a piece's own seat record names its seats (piece-2 fault 12): a hole found by shape is none ----------------
field = S.pave_field(S.SurfacePatch("cylinder", fr, size_u=6, size_v=2.0, radius=R0), 1.0)
own = S.apply_settings(band, [field])
set_in = [R.stone_from_solid(g) for g in S.stone_solids([field])]
pit = S.cq_to_manifold(S.round_seat_cutter(1.5, 3.0, hole_ratio=None)).transform(
    S.frame_at([0, 0, -R0 + 0.1], [0, 0, -1], [1, 0, 0])[:3])                  # a pit no record names, on the far side
own_pit = S.manifold_to_trimesh(S.trimesh_to_manifold(own) - pit)
own_pit.metadata["seats"] = own.metadata["seats"]
assert len(SS.detect_seats(own_pit, claws=False, votes=False)) > len(set_in), "the planted pit must look like a seat"
stones, rep = SS.fill(own_pit, set_in)
assert rep["seats_found"] == len(set_in) and rep["empty_seats"] == 0, rep
stones, rep = SS.fill(own_pit, set_in[1:])                                     # a recorded seat left empty: refused
assert rep["empty_seats"] == 1 and not RJ.seat_check(rep["seats_found"], rep["stones_placed"], rep["empty_seats"]).passed, rep
own_pit.metadata["seats"] = own_pit.metadata["seats"] * 2                      # a seat cut twice is one seat
stones, rep = SS.fill(own_pit, set_in)
assert rep["seats_found"] == len(set_in), rep
del own_pit.metadata["seats"]                                                  # no record: found by shape, as before
stones, rep = SS.fill(own_pit, set_in)
assert rep["seats_found"] > len(set_in) and rep["empty_seats"] >= 1, rep
# a big recorded seat among small stones is no "opening of the design", and a big stone beside an empty one covers nothing
big = S.prong_head(2.0, S.frame_at([0, 0, -R0 + 0.3], [0, 0, -1], [1, 0, 0]), n_prongs=3)
two = S.apply_settings(band, [field, big])
all_in = [R.stone_from_solid(g) for g in S.stone_solids([field, big])]
stones, rep = SS.fill(two, all_in)
assert rep["seats_found"] == len(all_in) and rep["empty_seats"] == 0, rep
stones, rep = SS.fill(two, [t for t in all_in if t.dims[0] < 1.5])
assert rep["empty_seats"] == 1 and rep["openings"] == 0, rep
for k in range(len(all_in)):                                                  # whichever one stone is left out
    stones, rep = SS.fill(two, all_in[:k] + all_in[k + 1:])
    assert rep["empty_seats"] == 1, (k, all_in[k].dims, rep)

print(f"record: {len(set_in)} recorded seats, an unrecorded pit is none, a recorded one left empty refuses")

# --- claw heads: a 6-prong 3.0 on the shoulder, a 4-prong 6.5 on a halo ---------------------------------------
band = shank.make_shank(17.3, "classic", width_bottom=2.6, thickness_bottom=1.8, width_top=4, thickness_top=2.0)
R1 = 17.3 / 2 + 2.0
top = S.frame_at([0, 0, R1 - 0.1], [0, 0, 1], [1, 0, 0])
side = S.frame_at([R1 * np.sin(1.2), 0, R1 * np.cos(1.2) - 0.05], [np.sin(1.2), 0, np.cos(1.2)], [0, 1, 0])
sets = [S.halo_head(6.5, 1.3, top, centre_prongs=4), S.prong_head(3.0, side, n_prongs=6)]
ring = S.apply_settings(band, sets)
truth = [R.stone_from_solid(g) for g in S.stone_solids(sets)]
found = SS.detect_seats(ring)
for d in (6.5, 3.0):
    t = next(t for t in truth if abs(t.dims[0] - d) < 1e-6)
    f, dist = nearest(found, t)
    assert f.kind == "claw" and abs(f.d / d - 1) < 0.06 and dist < 0.1 * d, (d, f.to_json(), dist)
    assert float(f.normal @ np.asarray(t.direction)) > 0.98
halo = [t for t in truth if abs(t.dims[0] - 1.3) < 1e-6]
hit = sum(nearest(found, t)[1] < 0.5 * 1.3 for t in halo)
assert hit >= 0.8 * len(halo), (hit, len(halo))
print(f"claws: 6.5 and 3.0 centres found by their claws, halo {hit}/{len(halo)}")
# a claw circle through a pavé cell's corner beads spans its neighbours: dropped; a claw with its own cup and a larger
# opening across its head stays (the mermaid's scales, rg154's 1.8 claw-set centre; #194)
z = np.array([0.0, 0.0, 1.0])
mk = lambda kind, x, d: SS.Seat(kind, np.array([x, 0.0, 0.0]), z, d, None, None, score=1.0, info={})  # noqa: E731
bead_ring = [mk("claw", 0.0, 3.0), mk("cut", 0.1, 1.0), mk("cut", 1.6, 1.0)]
assert [s.kind for s in SS._no_overlap(bead_ring)] == ["cut", "cut"]
claw_head = [mk("claw", 0.0, 1.8), mk("cut", 0.05, 1.2), mk("cut", 0.9, 3.2)]
assert [s.kind for s in SS._no_overlap(claw_head)] == ["claw", "cut", "cut"]
print("test_seat_stones: OK")

# the gap between touching stones is not an empty seat (H2's leaf: a 0.7 pit between 1.4 stones, 0.8 from their
# centres); a pit as large as its neighbours is (#296)
_n = np.array([0, 0, 1.0])
_two = [R.Stone("round", (1.4,), (-0.7, 0, 0), (0, 0, 1), "pave"), R.Stone("round", (1.4,), (0.7, 0, 0), (0, 0, 1), "pave")]
_gap = SS.Seat("cut", np.array([0.0, 0.4, 0.0]), _n, 0.7)
assert SS.match(_two, [_gap]) == ([], []), "a gap between touching stones is no seat"
_seat = SS.Seat("cut", np.array([0.0, 1.25, 0.0]), _n, 1.4)
assert SS.match(_two, [_seat]) == ([], [0]), "a stone-sized pit beside them is an empty seat"
# a pavé stone set below the pit's rim covers it; a pit centred inside a placed girdle is that stone's seat; a stone
# across the band (far below along the normal) covers nothing (#348, pavedome)
_one = [R.Stone("round", (0.8,), (0.0, 0.0, -0.42), (0, 0, 1), "pave")]
assert SS.match(_one, [SS.Seat("cut", np.array([0.03, 0.0, 0.0]), _n, 0.873)]) == ([0], [])
assert SS.match(_one, [SS.Seat("cut", np.array([0.394, 0.0, 0.19]), _n, 0.607)]) == ([], [])
assert SS.match(_one, [SS.Seat("cut", np.array([0.402, 0.0, 0.19]), _n, 0.614)]) == ([], [])
_far = [R.Stone("round", (0.8,), (0.0, 0.0, -18.0), (0, 0, -1), "pave")]
assert SS.match(_far, [SS.Seat("cut", np.array([0.0, 0.0, 0.0]), _n, 0.8)]) == ([], [0])
assert SS.match(_one, [SS.Seat("cut", np.array([1.0, 0.0, 0.0]), _n, 0.8)]) == ([], [0]), "a pitch away: empty"
# a claw reading ringed by pavé stones is their beads round a gap (pavedome's tile slit); a 6.5 claw seat ringed by a
# pavé halo is a missing centre stone (#348)
_pave = [R.Stone("round", (0.8,), (x, y, -0.4), (0, 0, 1), "pave") for x, y in ((-1.1, 0.5), (-1.1, -0.5), (1.1, 0.5), (1.1, -0.5))]
_slit = SS.Seat("claw", np.array([0.0, 0.0, 0.0]), _n, 1.23)
assert SS.bead_gap(_slit, _pave) and not SS.bead_gap(_slit, [dataclasses.replace(_pave[0], setting="prong")] + _pave[1:])
_halo = [R.Stone("round", (1.3,), (4.0 * np.cos(a), 4.0 * np.sin(a), 0), (0, 0, 1), "pave") for a in np.linspace(0, 6, 12)]
assert not SS.bead_gap(SS.Seat("claw", np.zeros(3), _n, 6.5), _halo)
print("gap vs empty seat: OK")


# a window is open right through and has nothing to sit a stone on: no seat (glbr0031's link windows read as empty
# seats, so the job's pictures were refused). A drilled seat whose stone is missing stays an empty seat.
def rounded(w, length, r, z):
    out = []
    for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        for a in np.linspace(0, np.pi / 2, 9):
            c, s = (np.cos(a), np.sin(a)) if sx * sy > 0 else (np.sin(a), np.cos(a))
            out.append([sx * (w / 2 - r + r * c), sy * (length / 2 - r + r * s), z])
    return out


def window_plate(w, length, r, chamfer, t):
    hull = m3d.Manifold.hull_points
    body = hull(rounded(w + 2, length + 2, 0.6, -t) + rounded(w + 2, length + 2, 0.6, -chamfer)
                + rounded(w + 2 - 2 * chamfer, length + 2 - 2 * chamfer, 0.6 - chamfer / 2, 0))
    lip = rounded(w + 2 * chamfer, length + 2 * chamfer, r + chamfer, 0.001)
    cut = hull(rounded(w, length, r, -t - 1) + rounded(w, length, r, -chamfer) + lip)
    return S.manifold_to_trimesh(body - cut - hull(lip + rounded(w + 2 * chamfer, length + 2 * chamfer, r + chamfer, 1)))


found = SS.detect_seats(window_plate(1.2, 2.4, 0.6, 0.15, 1.0))
assert not found, [s.to_json() for s in found]
for hole in (0.5, 0.7):
    cutter = S.cq_to_manifold(S.round_seat_cutter(2.0, 3.0, hole))
    plate = m3d.Manifold.cube([10, 5, 1.4], True).translate([0, 0, -0.7])
    for x in (-2.6, 0, 2.6):
        plate -= cutter.translate([x, 0, 0])
    found = SS.detect_seats(S.manifold_to_trimesh(plate))
    _, rep = SS.fill(S.manifold_to_trimesh(plate), [], seats=found, invent=False)
    seats = [s for s in found if abs(s.d / 2.0 - 1) < 0.12]
    assert len(seats) == 3 and rep["empty_seats"] == len(found), (hole, [s.to_json() for s in found])
print("window vs empty seat: OK")
