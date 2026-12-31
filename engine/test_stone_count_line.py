"""A piece with fewer stones than the reading, inside the count tolerance, keeps its pictures and says so; an empty seat,
a named stone that is not built and a count outside the tolerance still refuse. Run: python -P test_stone_count_line.py"""
import json
import tempfile
import warnings

import manifold3d as m3d

import export
import final_check as F
import seat_stones as SS
import seats as S
from bench import checklist
from cad import heads as H
from test_seat_record import cylinder, on_band

warnings.filterwarnings("ignore")

# the line, and the sign-off's own tolerance (10 % up to 20 stones)
assert F.count_line(9, 10) == "9 stones built, 10 read off the photo"
assert F.count_line(10, 10) is None and F.count_line(8, 10) is None and F.count_line(5, 6) is None

# pictures: inside the tolerance no refusal, and the record says so; outside it a fault
mesh, stones = on_band(S.channel_head(1.3, 10, cylinder()))
assert len(stones) == 10, len(stones)
for read, told in ((10, None), (11, "10 stones built, 11 read off the photo")):
    rep = SS.fill(mesh, stones, seats=[], photo_stones=read)[1]
    assert not rep.get("faults") and not rep["empty_seats"] and rep.get("count_line") == told, (read, rep)
for read in (12, 8):
    rep = SS.fill(mesh, stones, seats=[], photo_stones=read)[1]
    assert any("photo" in f for f in rep["faults"]) and "count_line" not in rep, (read, rep)

# an empty seat refuses although the count is inside the tolerance
for i in range(len(stones)):
    rep = SS.fill(mesh, stones[:i] + stones[i + 1:], seats=[], photo_stones=10)[1]
    assert rep["empty_seats"] >= 1, (i, rep)

# a stone the reading names by its place (the centre) and that is not built refuses, count inside the tolerance or not
melee = [export.Stone("round", (1.3,), (1.6 * k, 0.0, 1.0)) for k in range(10)]
read = [F.ReadStones("centre", "round", 1, 6.0), F.ReadStones("accent", "round", 10, 1.3)]
said = {r.name: r.status for r in F.check_stones(S.manifold_to_trimesh(m3d.Manifold.cube((20, 4, 2), True)), melee, read)}
assert said["stones.count"] == F.WARN and said["stones.main"] == F.FAIL, said

# the sign-off puts the line in its notes (the judges read those) and among the bench's remarks, printed on the sheet
plate = S.manifold_to_trimesh(m3d.Manifold.cube((20, 4, 2), True))
nine = [export.Stone("round", (1.3,), (1.6 * k - 6.4, 0.0, 1.0), setting="pave", material="cz") for k in range(9)]
line = "stones: 9 stones built, 10 read off the photo"
with tempfile.TemporaryDirectory() as d:
    rep = checklist.sign_off(plate, nine, checklist.Order("pendant", length_mm=20), d,
                             photo_stones=[F.ReadStones("accent", "round", 10, 1.3)])
    assert line in rep["notes"] and line in rep["remarks"], (rep["notes"], rep["remarks"])
    assert line in " ".join(F.pdf_text(rep["files"]["pdf"]).split()), F.pdf_text(rep["files"]["pdf"])[-2000:]
    assert json.loads(open(f"{d}/sign_off.json").read())["notes"] == rep["notes"]

print("test_stone_count_line: OK")
