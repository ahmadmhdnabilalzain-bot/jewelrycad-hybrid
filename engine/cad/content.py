"""Design content: is everything the reading asks for actually built, and built big enough? (Phase 0 step 0.4,
ledger #66; analysis/CONTENT_GATE.md)

The quality gate (engine/cad/quality.py) graded finish, gauges, stones, edges and provenance, but never whether the
design was built: agent 15 (analysis/designer_vs_ours/README.md) put a plain band with one outline wire in place of
the designer's filigree sunflower and of 011's petal lattice, and every check passed. This module reads what the
reading (understand.py's DesignSpec) implies and measures it on the built metal:

    stones   the reading's stones: the set stones (every non-pavé group: a centre, a cluster, side stones) exactly,
             the pavé groups' total within STONES['pave_lo'] .. STONES['pave_hi'] of the reading (a reader counts
             melee by eye). The placements are parted by size (a halo's melee are set with prongs, so the setting
             name does not tell them apart): the widest jump in their sorted sizes. Graded only when the piece carries stone placements (a CAD build always does; a designer STL
             carries none).
    fine     filigree, granulation and lattice (techniques FINE): the metal must be fine where the design
             is. A ring: the head's `surface_density` (its surface area over its footprint seen from above: wire
             and lattice carry several mm² of surface per mm² of footprint, an outline wire on posts a fraction of
             one) must reach CONTENT['fine_density']. Another piece: its `specific_surface` (area / volume, 1/mm: a
             wire of diameter d reads 4/d, a plate of thickness t about 2/t) must reach CONTENT['fine_ss'].
    motif    a motif, figurative or openwork head, relief or a pavé field (MOTIF): the head region must carry built
             metal: `surface_density` >= CONTENT['motif_density'].
    built    with the build's own claims (`claims`, a full-CAD job): every head style, band style, section, motif and
             technique the reading names must be answered by an element with metal in the piece (cad.coverage). The
             density bars above cannot tell a signet from the bare band built in its place: a band's own top meets them.
    sketch   with the job's sketch (the Tripo reference, never delivered): the built head carries at least
             CONTENT['sketch_area'] of the sketch's own head surface (a head region the sketch fills and the build
             leaves empty is missing content).

The sketch is brought to the build's size by their finger holes' equal-area diameters (`hole_mm`): the diameter of a
circle with the area of the hole's outline seen along the finger axis. A sketch's hole is often oval (rg173's, about
24.7 x 18.8 mm), and its inscribed circle would understate it and overstate the sketch's head. A round hole
(circularity >= ROUND_HOLE) reads its inscribed diameter, `bore_mm`, unchanged.

The head region of a ring is the metal above the top of the finger hole (the bore found by judge.find_bore, the
head direction by judge.canonical_frame): the same frame for a designer file, our build and the sketch, whatever
their pose. A piece with no bore (a pendant, an earring, a bracelet) is graded on the whole piece, seen along its
thinnest axis.

Every threshold was calibrated on the 47 proven designer files (each must pass) with the readings recorded for the
training pairs, and on agent 15's builds (each must fail): analysis/content/calibrate.py, CONTENT_GATE.md.

    m = measures(mesh)                          # geometry only (cached by the caller)
    need = requirements(spec)                   # what the reading asks for
    rep = check(mesh, stones, spec, sketch=None, measured=m)  # {'pass', 'graded', 'failing', 'rejects', ...}
"""
from __future__ import annotations

import math

import numpy as np
import trimesh

from cad import coverage
from design_spec import from_dict

# techniques (engine/knowledge techniques.yaml keys) that make metal fine where they are
# (a twisted rope is not: EE1/EE2 carry a 1-2 mm rope on a solid bangle)
FINE = ("filigree", "granulation", "openwork.lattice", "lattice", "cannetille")
# what puts built metal in the head region: a motif, an ornament, a figure, a relief, an openwork frame, a pavé field
MOTIF_TECH = ("openwork.motif_frame", "relief", "engraving.relief", "repousse", "texture.scale", "pave")
MOTIF_HEADS = ("head.figurative", "head.none_openwork", "head.flower_cluster", "head.dome_pave", "head.cluster",
               "head.signet_table", "head.basket", "head.crown")
# calibrated in analysis/content/calibrate.py (CONTENT_GATE.md §2): each bar sits under the lowest designer file that
# carries the content (the 47 proven files with their readings), and over agent 15's builds of it
CONTENT = {
    # rings with filigree / lattice / granulation: designer min 2.63 (R46, a filigree basket on a heavy shank; 011
    # 5.42, 1.stl 5.57, TAKIM 6 R 3.91); agent 15's sunflower 1.26, its 011 0.44
    "fine_density": 1.9,
    # other pieces with filigree / lattice, 1/mm: designer min 5.08 (KOCANLi; 122 8.35, TAKIM 6 9.37, 5 (7) 7.81); a
    # plain band reads 1.4-2.9 (Stark 1.44-1.76, agent 15's builds 2.42 and 2.71)
    "fine_ss": 3.6,
    # a motif, relief, figure or pavé field: designer min 1.38 (Ring008A1's pavé eye; KOCANLi 1.58, scroll band
    # 1.87); agent 15's 011 0.44 (an outline wire 40 mm across on posts)
    "motif_density": 1.2,
    # built head surface / the sketch's (at the build's hole): the 7 CAD samples read 0.50 (H6) to 1.88 (H3); no
    # agent-15 build had a sketch (cache misses), so this bar is the least calibrated: a backstop (CONTENT_GATE §2)
    "sketch_area": 0.35,
}
STONES = {"pave_lo": 0.75, "pave_hi": 1.34, "size_gap": 1.6}
PAVE = ("pave", "micro_pave", "bead", "grain")
PX_MM = 0.2                  # footprint raster
# judge.find_bore's circularity (inscribed circle area / hole area) of a round hole on its raster: a plain band reads
# 0.991-0.998, never 1
ROUND_HOLE = 0.99
SAMPLES_PER_MM2 = 60         # surface samples for the frame and the footprint (capped below)
MAX_SAMPLES = 1_500_000


def _get(o, k, default=None):
    if o is None:
        return default
    if isinstance(o, dict):
        return o.get(k, default)
    return getattr(o, k, default)


def _spec(spec):
    """A DesignSpec, its dict, or a readings.json entry ({'spec': {...}})."""
    if isinstance(spec, dict) and "spec" in spec and "piece" not in spec:
        return spec["spec"]
    return spec


def requirements(spec) -> dict:
    """What the reading asks for: {'stones': {'exact': n, 'pave': n}, 'fine': [techniques], 'motif': [why]}."""
    s = _spec(spec)
    if s is None:
        return {"stones": None, "fine": [], "motif": [], "ring": None}
    tech = [str(t) for t in (_get(s, "techniques") or [])]
    motifs = [str(m) for m in (_get(s, "motifs") or [])]
    head = _get(_get(s, "head"), "style")
    exact = pave = 0
    for g in _get(s, "stones") or []:
        n = int(_get(g, "count") or 0)
        if str(_get(g, "setting") or "") in PAVE:
            pave += n
        else:
            exact += n
    fine = [t for t in tech if any(t == f or t.startswith(f + ".") or t.startswith(f + "_") for f in FINE)]
    motif = [f"motif {m}" for m in motifs] + [f"technique {t}" for t in tech
                                              if any(t.startswith(p) for p in MOTIF_TECH)]
    if head in MOTIF_HEADS:
        motif.append(f"head {head}")
    cat = _get(_get(s, "piece"), "category")
    return {"stones": {"exact": exact, "pave": pave}, "fine": fine, "motif": motif,
            "ring": None if cat is None else cat == "ring"}


def _samples(mesh: trimesh.Trimesh, n: int, seed: int = 0) -> np.ndarray:
    return np.asarray(trimesh.sample.sample_surface(mesh, n, seed=seed)[0])


def ring_frame(mesh: trimesh.Trimesh, pts: np.ndarray | None = None) -> dict | None:
    """{'R': rows x, y (head), z (finger axis), 'centre', 'radius' (inscribed), 'hole_radius' (equal area)} of a
    ring, or None (no bore: not a ring)."""
    import judge as J
    P = pts if pts is not None else _samples(mesh, 120_000)
    bore = J.find_bore(P)
    if bore is None or bore.get("open") and bore.get("coverage", 0) < 0.8:
        return None
    R = J.canonical_frame(P, bore)
    r = float(bore["radius"])
    return {"R": R, "centre": np.asarray(bore["center"], float), "radius": r,
            "hole_radius": r * math.sqrt(max(1.0, ROUND_HOLE / bore["circularity"]))}


def _footprint(p2: np.ndarray, px: float = PX_MM):
    """(hull area mm², occupied area mm²) of 2-D points: the closed occupancy raster, and the convex hull of each of
    its islands, summed (a necklace's stations laid apart, 50 / 51, are each their own footprint, not the empty
    space between them; a ring head's outline wire is one island whose hull is everything it encloses)."""
    from scipy import ndimage
    from skimage.morphology import convex_hull_image
    if len(p2) < 10:
        return 0.0, 0.0
    lo = p2.min(0) - 2 * px
    ij = np.floor((p2 - lo) / px).astype(int)
    occ = np.zeros(tuple(ij.max(0)[::-1] + 3), bool)
    occ[ij[:, 1], ij[:, 0]] = True
    occ = ndimage.binary_closing(occ, iterations=1)
    lab, n = ndimage.label(occ, structure=np.ones((3, 3)))
    hull = 0
    for k, sl in enumerate(ndimage.find_objects(lab), 1):
        hull += int(convex_hull_image(lab[sl] == k).sum())
    return float(hull) * px * px, float(occ.sum()) * px * px


def measures(mesh: trimesh.Trimesh, frame: dict | None = None, seed: int = 0, ring: bool | None = None) -> dict:
    """Geometry the content check reads, from the mesh alone: area, volume, specific surface, and the head region's
    surface, footprint, surface density and coverage (rings: above the bore; other pieces: all of it, seen along
    the thinnest axis). ring: the reading's word (False: never look for a bore, e.g. an earring's hoop)."""
    area = float(mesh.area)
    vol = abs(float(mesh.volume))
    n = int(np.clip(area * SAMPLES_PER_MM2, 20_000, MAX_SAMPLES))
    P = _samples(mesh, n, seed)
    fr = frame if frame is not None else None if ring is False else ring_frame(mesh, P[:: max(1, len(P) // 120_000)])
    out = {"area_mm2": round(area, 1), "volume_mm3": round(vol, 1), "extent_mm": round(float(max(mesh.extents)), 3),
           "specific_surface": round(area / vol, 3) if vol > 1e-6 else None, "ring": fr is not None}
    C = mesh.triangles_center
    if fr is not None:
        q = (P - fr["centre"]) @ fr["R"].T
        qc = (C - fr["centre"]) @ fr["R"].T
        top = fr["radius"]
        sel, selc = q[:, 1] > top, qc[:, 1] > top
        p2 = q[sel][:, [0, 2]]
        out["bore_mm"] = round(2 * fr["radius"], 2)
        out["hole_mm"] = round(2 * fr["hole_radius"], 2)
    else:
        from judge import _pca_frame
        c, vt = _pca_frame(P[:: max(1, len(P) // 50_000)])
        selc = np.ones(len(C), bool)
        p2 = (P - c) @ vt[:2].T
    head_area = float(mesh.area_faces[selc].sum())
    hull, occ = _footprint(p2)
    out |= {"head_area_mm2": round(head_area, 1), "head_hull_mm2": round(hull, 1),
            "surface_density": round(head_area / hull, 3) if hull > 0 else None,
            "coverage": round(occ / hull, 3) if hull > 0 else None}
    return out


def _size(s) -> float:
    v = _get(s, "size_mm")
    if v is None:
        v = _get(s, "dims")
    return float(max(np.atleast_1d(v))) if v is not None else 0.0


def _stone_rows(stones, exact_want: int, pave_want: int):
    """(set stones, melee) among the placements, by size: the widest jump in the sorted sizes (over
    STONES['size_gap'] x) parts the set stones from the melee; with no such jump they are all one kind: what the
    reading has only one of, else melee (a centre the size of the melee is not the centre the reading saw)."""
    sizes = sorted((_size(s) for s in stones or ()), reverse=True)
    if not sizes:
        return 0, 0
    if not exact_want or not pave_want:
        return (len(sizes), 0) if exact_want or not pave_want else (0, len(sizes))
    r = [a / b for a, b in zip(sizes, sizes[1:]) if b > 0]
    if not r or max(r) < STONES["size_gap"]:
        return 0, len(sizes)
    k = int(np.argmax(r)) + 1
    return k, len(sizes) - k


def check(mesh: trimesh.Trimesh, stones=None, spec=None, *, sketch: trimesh.Trimesh | None = None,
          measured: dict | None = None, sketch_measured: dict | None = None, rules: dict = CONTENT,
          stone_rules: dict = STONES, claims: list[str] | None = None) -> dict:
    """The design-content check. stones: the placements (None: the piece carries none, e.g. a designer STL: the
    stone count is not graded); spec: the reading (None: nothing to grade against); sketch: the job's reference
    mesh; claims: the reading's fields the build answers (cad.plan's report; None: not a CAD build).
    {'pass', 'graded', 'failing', 'rejects', 'measured', 'needs'}."""
    from cad.quality import reject
    need = requirements(spec)
    if spec is None:
        return {"pass": True, "graded": False, "why": "no reading", "needs": need, "failing": [], "rejects": []}
    m = measured if measured is not None else measures(mesh, ring=need["ring"])
    failing, rejects, graded = [], [], []
    st = need["stones"]
    if stones is not None and st is not None:
        graded.append("stones")
        exact, pave = _stone_rows(stones, st["exact"], st["pave"])
        lo, hi = stone_rules["pave_lo"] * st["pave"], stone_rules["pave_hi"] * st["pave"]
        if exact != st["exact"]:
            failing.append(f"stones: {exact} set stones (centre, cluster, side) vs the reading's {st['exact']}")
            rejects.append(reject("content", "set stones vs the reading", None, exact, st["exact"]))
        if st["pave"] and not lo <= pave <= hi:
            failing.append(f"pavé: {pave} stones vs the reading's {st['pave']} (allowed {math.ceil(lo)}-"
                           f"{math.floor(hi)})")
            rejects.append(reject("content", "pavé field: stones vs the reading", None, pave,
                                  f"{math.ceil(lo)}-{math.floor(hi)}"))
        elif not st["pave"] and pave:
            failing.append(f"pavé: {pave} stones where the reading has none")
            rejects.append(reject("content", "pavé stones the reading does not have", None, pave, 0))
    if claims is not None:
        graded.append("built")
        for ask in coverage.asks(spec if not isinstance(spec, dict) else from_dict(_spec(spec))):
            if ask.key not in claims:
                failing.append(f"not built: {ask.key} = {ask.what}")
                rejects.append(reject("content", f"{ask.key} = {ask.what}", None, "not built", "built"))
    ss, dens = m.get("specific_surface"), m.get("surface_density")
    if need["fine"]:
        # a ring: its head must be dense with metal (a filigree head on a heavy shank, R46, dilutes the whole piece's
        # specific surface below a plain band's); another piece: the whole of it must be fine
        graded.append("fine")
        what = ", ".join(need["fine"])
        if m.get("ring"):
            if dens is None or dens < rules["fine_density"]:
                failing.append(f"fine metal ({what}): head surface density {dens} < {rules['fine_density']} (the "
                               f"filigree / lattice is not built)")
                rejects.append(reject("content", f"fine metal for {what}: head surface / footprint", "head region",
                                      dens, rules["fine_density"]))
        elif ss is None or ss < rules["fine_ss"]:
            failing.append(f"fine metal ({what}): specific surface {ss} /mm < {rules['fine_ss']} (the filigree / "
                           f"lattice is not built)")
            rejects.append(reject("content", f"fine metal for {what}: specific surface", None, ss, rules["fine_ss"],
                                  " /mm"))
    if need["motif"]:
        graded.append("motif")
        if dens is None or dens < rules["motif_density"]:
            what = ", ".join(need["motif"][:3])
            failing.append(f"motif ({what}): head surface density {dens} < {rules['motif_density']} (the head "
                           f"region is nearly empty)")
            rejects.append(reject("content", f"motif / ornament ({what}): head surface / footprint", "head region",
                                  dens, rules["motif_density"]))
    sm = None
    if sketch is not None or sketch_measured is not None:
        sm = sketch_measured if sketch_measured is not None else measures(sketch)
        if sm.get("head_area_mm2"):
            graded.append("sketch")
            # the sketch at the build's size: a Tripo sketch comes at its nominal scale, the job sizes it by its hole.
            # A bore found on an open sketch can be a small gap (W1's spiral: 5.2 mm in a 22 mm sketch, against the
            # build's 17 mm in 25): when the sketch's bore-to-size ratio is off the build's by over a third, the
            # overall size scales it instead
            k_ext = (m["extent_mm"] / sm["extent_mm"]) ** 2 if m.get("extent_mm") and sm.get("extent_mm") else 1.0
            k = k_ext
            if m.get("hole_mm") and sm.get("hole_mm") and m.get("extent_mm") and sm.get("extent_mm"):
                rel = (sm["hole_mm"] / sm["extent_mm"]) / (m["hole_mm"] / m["extent_mm"])
                if abs(rel - 1) <= 1 / 3:
                    k = (m["hole_mm"] / sm["hole_mm"]) ** 2
            ratio = round(m["head_area_mm2"] / (k * sm["head_area_mm2"]), 3)
            m = m | {"vs_sketch_head_area": ratio, "sketch_head_area_mm2": round(k * sm["head_area_mm2"], 1)}
            if ratio < rules["sketch_area"]:
                failing.append(f"head surface {m['head_area_mm2']} mm² is {ratio:g} of the sketch's "
                               f"{m['sketch_head_area_mm2']} mm² (< {rules['sketch_area']})")
                rejects.append(reject("content", "head surface vs the sketch's", "head region", ratio,
                                      rules["sketch_area"]))
    return {"pass": not failing, "graded": bool(graded), "grades": graded, "failing": failing, "rejects": rejects,
            "measured": m, "needs": need, **({"sketch_measured": sm} if sm is not None else {})}
