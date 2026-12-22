"""Self-check for engine/cad/intent.py (track H, #295): synthetic readings and sketches, no network, no Tripo.

    cd engine/cad && uv run python test_intent.py
"""
import os
import sys

# first, before any other import: run from engine/cad, engine/cad/types.py would shadow the stdlib `types`
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]

import json
import math
import warnings
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ENGINE.parent), str(ENGINE)]
warnings.filterwarnings("ignore", category=RuntimeWarning)

import numpy as np  # noqa: E402

import design_spec as D  # noqa: E402
from cad import fit as F  # noqa: E402
from cad import intent as I  # noqa: E402
from cad.types import ROLES, StonePlacement  # noqa: E402

ID = 17.32


def spec(**kw):
    d = {"piece": {"category": "ring", "type": "ring.halo"}, "symmetry": "mirror",
         "shank": {"style": "shank.pave", "profile": "profile.d_shape", "width_class": "thin"},
         "head": {"style": "head.halo", "gallery": "gallery.open", "height_class": "medium"}}
    d.update(kw)
    return D.from_dict(d)


def mirrored(stones, tol=0.05):
    P = np.array([s.position for s in stones])
    Q = P * [-1, 1, 1]
    return all(np.min(np.linalg.norm(P - q, axis=1)) < tol for q in Q)


def min_gap(stones):
    """Smallest (centre distance - half widths) between stones on the same part."""
    best = np.inf
    for i, a in enumerate(stones):
        for b in stones[i + 1:]:
            if a.part == b.part:
                d = np.linalg.norm(np.subtract(a.position, b.position))
                best = min(best, d - (min(a.size_mm) + min(b.size_mm)) / 2)
    return best


def check_common(it):
    assert it.elements and all(e.role in ROLES for e in it.elements), [(e.name, e.role) for e in it.elements]
    names = {e.name for e in it.elements}
    assert all(s.part in names for s in it.stones), {s.part for s in it.stones} - names
    for j in it.joints:
        assert j.a in names and j.b in names, j
    pl = it.placements()
    assert all(isinstance(p, StonePlacement) for p in pl) and len(pl) == len(it.stones)
    assert all(abs(np.linalg.norm(p.direction) - 1) < 1e-6 for p in pl)
    regs = it.regions()
    assert len(regs) == len(it.elements) and sum(len(r["stones"]) for r in regs) == len(it.stones)
    d = json.loads(it.to_json())  # JSON all the way down
    assert d["expect"]["stones"] == len(it.stones)
    assert it.report and all({"element", "photo", "sketch", "intent", "why"} <= set(r) for r in it.report)
    shank = it.element("shank")
    t = np.asarray(shank.path["t"])
    assert t.min() >= 1.0 - 1e-9, t.min()  # the designer floor (CONV §4 shank >= 1.0)
    return d


# 1. halo + bezel centre + pave shoulders (H1-like): every stone placed, halo around the centre, rows mirrored
s1 = spec(stones=[
    {"role": "centre", "shape": "round", "count": 1, "arrangement": "single", "setting": "bezel", "size_rel": 0.47},
    {"role": "halo", "shape": "round", "count": 18, "arrangement": "halo", "setting": "pave", "size_rel": 0.09},
    {"role": "accent", "shape": "round", "count": 14, "arrangement": "row", "setting": "pave", "size_rel": 0.1}])
it = I.design_intent(s1, None, id_mm=ID)
check_common(it)
assert len(it.stones) == 33, len(it.stones)
c = next(s for s in it.stones if s.group == 0)
halo = [s for s in it.stones if s.group == 1]
r = [math.hypot(s.position[0], s.position[1]) for s in halo]
assert max(r) - min(r) < 1e-3 and r[0] > c.size_mm[0] / 2 + min(halo[0].size_mm) / 2, r[:3]
assert min_gap(halo) >= 0.05 - 1e-6, min_gap(halo)  # CONV §3 pitch = stone + 0.05
rows = [s for s in it.stones if s.group == 2]
assert mirrored(rows) and mirrored(halo)
assert min_gap(rows) >= 0.05 - 1e-6
assert all(s.position[2] < c.position[2] for s in rows)  # the rows run down the shoulders
assert it.expect["head_top"] > c.size_mm[0] * I.PAVILION["round"]  # the culet clears the finger
el = it.element("centre_setting")
assert el.template == "head.bezel" and "height" in el.decisions and el.decisions["height"].source
assert it.element("under_gallery").role == "gallery"
assert it.expect["bottom_t"] >= 1.7 and it.element("shank").decisions["bottom_t"].by == "designer"  # CONV §2 classic
assert it.element("shank").params["thickness_bottom"] == it.expect["bottom_t"]

# 2. a counted halo that does not fit at the read melee size: the count stays, the melee shrinks
s2 = spec(stones=[
    {"role": "centre", "shape": "cushion", "count": 1, "arrangement": "single", "setting": "prong", "size_rel": 0.45,
     "prongs": 4},
    {"role": "halo", "shape": "round", "count": 26, "arrangement": "halo", "setting": "pave", "size_rel": 0.08}])
it = I.design_intent(s2, None, id_mm=ID)
check_common(it)
halo = [s for s in it.stones if s.part == "halo"]
assert len(halo) == 26 and min_gap(halo) >= 0.05 - 1e-6, min_gap(halo)
assert it.element("halo").decisions["melee"].by == "rule"
cushion = next(s for s in it.stones if s.group == 0)
assert cushion.size_mm[0] > cushion.size_mm[1] and cushion.x_axis == (0.0, 1.0, 0.0)  # long axis along the finger

# 3. a 10-oval cocktail cluster on a split rope shank (W2-like), with a sketch whose stones are 1.8x the reading
#    and 3 of 10 missing: the layout follows the sketch's orientation, the count is the reading's, the cluster is
#    mirror symmetric, the stones do not overlap, and the statement head gets the cocktail shank
s3 = D.from_dict({"piece": {"category": "ring", "type": "ring.cluster", "subtypes": ["ring.cocktail"]},
                  "symmetry": "mirror", "techniques": ["twisted_wire.rope"],
                  "shank": {"style": "shank.split", "profile": "profile.d_shape", "width_class": "medium", "open": True},
                  "head": {"style": "head.cluster", "gallery": "gallery.open", "height_class": "medium"},
                  "stones": [{"role": "side", "shape": "oval", "count": 10, "arrangement": "cluster", "setting": "prong",
                              "size_rel": 0.22, "prongs": 4}]})
k = 1.8
slots, _ = I.cluster_slots(10, 5.0, 4.0)
rot = np.array([[0, 1], [-1, 0]])  # the sketch's cluster lies ACROSS the finger (long axis X)
sk = (slots @ rot.T) * k
kept = [0, 1, 2, 3, 4, 5, 6]
pts, _, _ = F.samples(__import__("trimesh").creation.annulus(ID / 2, ID / 2 + 1.6, 2.4,
                                                             transform=__import__("trimesh").transformations.rotation_matrix(math.pi / 2, [1, 0, 0])))
prof = F.profile(pts, ID)
fake = F.Fit(ID, prof, F.Head(60, 60, 9.0, 30.0, 22.0, 1.6),
             [F.Arm(+1, [170.0, 120.0, 70.0, 40.0], [0, 0, 1.5, 2.0], [2, 2, 1, 1], [1.6] * 4, [9.5] * 4),
              F.Arm(+1, [70.0, 40.0], [-1.5, -2.0], [1, 1], [1.6] * 2, [9.5] * 2)],
             {}, {"x": 0.99, "y": 0.8},
             [F.StoneFit("oval", (5.0 * k, 4.0 * k), (sk[i, 0], sk[i, 1], 15.0), (0, 0, 1), None, "dome", 0.9, 0)
              for i in kept], stone_scale=k)
it = I.design_intent(s3, fake, id_mm=ID)
d = check_common(it)
cl = [s for s in it.stones if s.part == "cluster"]
assert len(cl) == 10 and all(s.source == "sketch+designer" for s in cl)
P = np.array([s.position[:2] for s in cl])
assert np.ptp(P[:, 0]) > np.ptp(P[:, 1]), np.ptp(P, axis=0)  # oriented like the sketch: across the finger
assert mirrored(cl, tol=1e-6)
slots0, _ = I.cluster_slots(10, 5.0, 4.0)
d0 = np.linalg.norm(slots0[:, None] - slots0[None], axis=2)
d1 = np.linalg.norm(P[:, None] - P[None], axis=2)
assert np.min(d1 + np.eye(10) * 99) >= np.min(d0 + np.eye(10) * 99) - 1e-3  # never closer than the designer packs
assert it.expect["bottom_w"] >= 3.0 and it.report[0]["element"] == "archetype"  # cocktail shank, not a wire
assert it.expect["arms"] == 2 and it.element("shank").decisions["fork_deg"].by == "sketch"
assert any(e.template == "ornament.rope" for e in it.elements)
arm = it.element("arm_1")
fork = it.element("shank").params["fork_deg"]
y = dict(zip(arm.path["theta"], arm.path["y"]))
assert y[180] == 0.0 and abs(y[0]) > 0.5 and all(v == 0.0 for a, v in y.items() if a >= fork)

# 3b. a packed cluster (W2, H2): the stones touch, edge to edge, in a marquise outline, mirror symmetric across the
#     finger; the reading's "along the finger" lays it along the finger whatever the sketch says
import manifold3d as m3d  # noqa: E402
import seats  # noqa: E402

for n, shape, L_, W_, ax in ((10, "oval", 5.0, 4.0, "v"), (8, "round", 1.4, 1.4, "u"), (9, "round", 1.4, 1.4, "u"),
                             (12, "oval", 5.0, 4.0, "v"), (14, "oval", 4.0, 3.0, "u")):
    sl, how = I.cluster_slots(n, L_, W_, long_axis=ax, mirror=True)
    o = seats.stone_outline(shape, L_, W_, 240)[:, ::-1]  # L along v
    polys = [m3d.CrossSection([(o + p).tolist()]) for p in sl]
    assert len(sl) == n, how
    assert max((polys[a] ^ polys[b]).area() for a in range(n) for b in range(a + 1, n)) < 1e-6, how  # no overlap
    near = [min(np.linalg.norm((o + sl[a])[:, None] - (o + sl[b])[None], axis=2).min() for b in range(n) if b != a)
            for a in range(n)]
    assert max(near) < 0.08, (how, near)  # every stone touches a neighbour (0.06 gap): no gaps in the cluster
    span = np.ptp(sl, axis=0) + [W_, L_]
    assert (span[1] > span[0]) if ax == "v" else (span[0] > span[1]), (how, span)  # long along the asked axis
    assert sorted(np.round(sl[:, 0], 6).tolist()) == sorted(np.round(-sl[:, 0], 6).tolist()), how  # mirror (u = 0)
s3w = D.from_dict({**s3.to_dict(), "notes": "ovals tightly packed in an elongated diamond outline along the finger"})
it = I.design_intent(s3w, fake, id_mm=ID)
P = np.array([s.position[:2] for s in it.stones if s.part == "cluster"])
assert np.ptp(P[:, 1]) > np.ptp(P[:, 0]), np.ptp(P, axis=0)  # the reading's words over the sketch's turn
assert "along the finger" in it.element("cluster").decisions["layout"].decided

# 4. the reader's words carry what the spec has no field for
s4 = D.from_dict({"piece": {"category": "ring", "type": "ring.fashion.motif", "subtypes": ["ring.bypass"]},
                  "notes": "Wide open wrap ring: four thin pave bands spiralling around the finger",
                  "shank": {"style": "shank.split", "width_class": "wide", "open": True},
                  "head": {"style": "head.none_openwork"}, "motifs": ["custom:five_petal_flower"], "openwork": True,
                  "symmetry": "none",
                  "stones": [{"role": "accent", "shape": "round", "count": 40, "arrangement": "row", "setting": "pave",
                              "size_rel": 0.07},
                             {"role": "accent", "shape": "round", "count": 12, "arrangement": "cluster",
                              "setting": "pave", "size_rel": 0.07, "setting_detail": "2 flowers"}]})
assert I.reading_count(s4) == 4
it = I.design_intent(s4, None, id_mm=ID)
check_common(it)
# the founder's review of W1 (this reading): "5 petals over 5 lines. Spiral design", "each line is one petal": one wire
# of 4 turns shows 5 lines across the front, a flower on every line, each petal a line of 3 stones (+ 1 centre)
assert it.expect["arms"] == 4 and len([e for e in it.elements if e.name.startswith("arm_")]) == 5
assert all((e.params or {}).get("layout") == "spiral" for e in it.elements if e.name.startswith("arm_"))
assert len([e for e in it.elements if e.template == "ornament.flower"]) == 5
assert sum(s.part.startswith("flower") for s in it.stones) == 5 * (1 + 5 * 3)

# 5. outline pave never overlaps: the outline holds what it holds
s5 = D.from_dict({"piece": {"category": "ring", "type": "ring.fashion.motif"}, "motifs": ["custom:butterfly"],
                  "shank": {"style": "shank.plain", "width_class": "thin"}, "head": {"style": "head.none_openwork"},
                  "openwork": True, "symmetry": "none",
                  "stones": [{"role": "accent", "shape": "round", "count": 60, "arrangement": "outline",
                              "setting": "pave", "size_rel": 0.06}]})
it = I.design_intent(s5, None, id_mm=ID)
check_common(it)
ol = [s for s in it.stones if s.part == "motif"]
assert 0 < len(ol) < 60 and min_gap(ol) >= 0.05 - 1e-3, (len(ol), min_gap(ol))

# 6. the learned curves: a reverse-taper archetype widens toward the head, a fashion wire narrows
cur = I.curve_template("solitaire_flat_band")
assert cur["w_rel"][0] > cur["w_rel"][-1] and abs(cur["w_rel"][-1] - 1) < 0.15, cur
cur = I.curve_template("fashion_thin")
assert cur["w_rel"][0] < 1.0, cur

# 7. round 1's lessons (DESIGN_INTENT.md): a sketch band inside the designer's range and a sketch head height inside
#    the training rings' range win (above it, the training rings' highest: the blind files feed no rule); a Tripo spike (head 0.95 x ID) does not; the culet floor always holds
import trimesh  # noqa: E402
ann = trimesh.creation.annulus(ID / 2, ID / 2 + 2.3, 3.0, transform=trimesh.transformations.rotation_matrix(math.pi / 2, [1, 0, 0]))
pts7, _, _ = F.samples(ann)
prof7 = F.profile(pts7, ID)
cap7 = I.train_top_max("solitaire_flat_band", s1) * ID  # the training rings' highest head (rings.json)
for top, want in ((6.9, 6.9), (10.2, cap7), (0.95 * ID, None)):
    f7 = F.Fit(ID, prof7, F.Head(40, 40, top, 12.0, 12.0, 2.3), [], {}, {"x": 1.0, "y": 1.0}, [], stone_scale=1.0)
    it = I.design_intent(s1, f7, id_mm=ID)
    check_common(it)
    assert abs(it.expect["bottom_w"] - 3.0) < 0.1 and it.element("shank").decisions["bottom_w_sketch"].by == "sketch"
    assert it.expect["bottom_t"] >= 1.7  # the solitaire floor is not undone by a thinner sketch
    h = it.element("centre_setting").decisions["height"]
    if want:  # a sketch head inside the training range wins; above it, the training rings' highest
        assert abs(it.expect["head_top"] - want) < 0.05 and h.by == ("sketch" if top <= cap7 else "designer"), \
            (it.expect, h)
    else:
        assert h.by == "designer" and it.expect["head_top"] < 0.85 * ID, (it.expect, h)
    c = next(s_ for s_ in it.stones if s_.group == 0)
    assert c.position[2] - ID / 2 - I.PAVILION["round"] * c.size_mm[0] >= 0.8 + 1.7 / 2 - 1e-6  # culet clears

# 8. track H bar: the melee rule (a halo / pave row read too large is sized by the designers' caps) and the hidden
#    sides (back, underside, gallery specified; every element joined to the band; every surface crisp or flowing)
s8 = spec(stones=[
    {"role": "centre", "shape": "round", "count": 1, "arrangement": "single", "setting": "bezel", "size_rel": 0.47},
    {"role": "halo", "shape": "round", "count": 18, "arrangement": "halo", "setting": "pave", "size_rel": 0.09},
    {"role": "accent", "shape": "round", "count": 14, "arrangement": "row", "setting": "pave", "size_rel": 0.10}])
it = I.design_intent(s8, None, id_mm=ID)
check_common(it)
for part in ("halo", "shank"):
    d = {s_.size_mm[0] for s_ in it.stones if s_.part == part}
    assert d and max(d) <= I.MELEE_OVER_ID * ID + 0.05, (part, d)  # read 1.56 / 1.73, capped at 0.07 x ID
s8b = spec(stones=[dict(s8.stones[0].__dict__), {**s8.stones[1].__dict__, "confidence": 0.9}])
assert {s_.size_mm[0] for s_ in I.design_intent(s8b, None, id_mm=ID).stones if s_.part == "halo"} == {1.6}  # sure: kept
assert {"back", "underside", "gallery", "joins"} <= set(it.sides) and it.sides["back"]["plain"]
names = {e.name for e in it.elements}
reach, todo = {"shank"}, ["shank"]
while todo:
    n = todo.pop()
    for j in it.joints:
        for a, b in ((j.a, j.b), (j.b, j.a)):
            if a == n and b not in reach:
                reach.add(b)
                todo.append(b)
assert reach == names, (names - reach)
assert all(e.surface["character"] in ("crisp", "flowing") for e in it.elements)
assert it.element("halo").surface["character"] == "crisp" and it.element("shank").surface["character"] == "flowing"

# 9. a kite-set princess (DesignSpec orientation): the centre turned 45 deg about its table normal, its halo with it
s9 = spec(stones=[
    {"role": "centre", "shape": "princess", "count": 1, "arrangement": "single", "setting": "prong", "size_rel": 0.4,
     "prongs": 4, "orientation": "kite"},
    {"role": "halo", "shape": "round", "count": 24, "arrangement": "halo", "setting": "pave", "size_rel": 0.07}])
it = I.design_intent(s9, None, id_mm=ID)
check_common(it)
c9 = next(s_ for s_ in it.stones if s_.group == 0)
assert c9.x_axis and abs(abs(c9.x_axis[0]) - abs(c9.x_axis[1])) < 1e-6, c9.x_axis
assert it.element("centre_setting").decisions["orientation"].decided == "kite"
h9 = np.array([s_.position[:2] for s_ in it.stones if s_.part == "halo"])
far = h9[np.argmax(np.linalg.norm(h9, axis=1))]  # the halo's corners now lie on the diagonals of the turned square
assert abs(abs(far[0]) - abs(far[1])) > 0.5 * np.linalg.norm(far), far  # i.e. near the axes, not the 45 deg lines
s9b = spec(stones=[dict(s9.stones[0].__dict__, orientation=None), dict(s9.stones[1].__dict__)])
assert next(s_ for s_ in I.design_intent(s9b, None, id_mm=ID).stones if s_.group == 0).x_axis is None

# a cut without the bench rule's claw count takes the nearest the trade makes: a trillion's halo centre asked no head
for cut, claws in (("trillion", 3), ("heart", 3), ("round", 4)):
    g = D.StoneGroup(role="centre", shape=cut, count=1, arrangement="single", setting="prong")
    assert I.claw_params(g, "head.halo", 4)["prongs"] == claws, cut
g = D.StoneGroup(role="centre", shape="trillion", count=1, arrangement="single", setting="prong", prongs=6)
assert I.claw_params(g, None, 4)["prongs"] == 6  # the photo's count wins

print("test_intent: all checks passed")
