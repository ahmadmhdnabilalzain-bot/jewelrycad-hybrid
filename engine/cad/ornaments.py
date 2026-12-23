"""Ornaments library (FULL-CAD track E, issue #292; analysis/FULL_CAD.md): the decorative elements a designer adds
from a Matrix Gold / Rhino library, built here as exact CadQuery (OCC) solids at the designers' gauges.

Every builder is parametric and deterministic, takes mm, and returns a `Part` (role "ornament") whose `shape` is a
closed, valid OCC solid; `meta` records the gauges used, where they come from and any spec-sheet note. Paths are
3-D point lists (a ring's canonical frame or any other); a closed path is periodic (a bezel rim, a band edge).

    wire(path, d)                          round wire swept along a path (the base of every other wire ornament)
    rope(path, strand_d, strands=2)        twisted strands fused into a rope (sunflower rope, W2's shank)
    twisted(path, side)                    a square wire twisted along the path (a cable twist)
    wheat(path, grain_l)                   a wheat / foxtail ear: paired grains in a chevron along the path
    milgrain(path, bead_d)                 even beads on an edge (bead < 0.4: a spec-sheet note, never geometry)
    granules(points, d) / granule_pyramid  granulation (0.48 granules: the sunflower's, measured)
    scroll(...) / s_scroll(...)            filigree C- and S-scrolls (log spirals, turns ≥ wire + 0.35 apart)
    filigree_panel(outline, ...)           an outline frame filled with C-scrolls touching the frame
    leaf(...) / petal(...) / flower(...)   lofted blades (cupped, curled, blunted tip, optional midrib); flowers
    lattice_panel(outline, pattern, ...)   lattice / openwork wires clipped to an outline, in a frame
    engrave(solid, curves, normal, ...)    a V graver cut along curves into a solid (no undercut)
    textured_mesh(mesh, layers)            textures (hammered, florentine, …) on the tessellation: engine/texture.py

Gauges (CONVENTIONS §3–§4, knowledge/expert/design_vocabulary/techniques.yaml; the designer floor wins, ledger #23):
infill 0.25–0.30 → outline 0.6–0.65 → frame 1.2–1.7; milgrain modelled from 0.4 (cad default 0.5, pitch = bead);
granules 0.48 at pitch 1.05 d (the sunflower's 0.50); rope strands 0.5–0.8 at a helix pitch of 3–4 strand Ø, fused 0.10–0.15 d; webs between
two cut or wire strokes ≥ 0.35; a pavé / blade skin ≥ 0.6, a blade tip blunted to 0.3 half-width.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import cadquery as cq
import numpy as np
import trimesh

ENGINE = Path(__file__).resolve().parents[1]
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))

from cad.types import Part, PlanGap  # noqa: E402

# --- Gauges ----------------------------------------------------------------------------------------------------

GAUGE = {
    "floor": 0.25,          # filigree / lattice wire the designers ship (engine floor)
    "infill": 0.27,         # CONVENTIONS §4 infill 0.25–0.30; within 10 % of every designer file: 011 / TAKIM 6
    #                         0.246, KOCANLi 0.299 (castability wire p50, analysis/ORNAMENTS.md §4)
    "outline": 0.62,        # 0.60–0.65
    "frame": 1.4,           # 1.2–1.7
    "web": 0.35,            # metal between two strokes (engraving.relief_cast web_min)
    "milgrain_model": 0.4,  # below: hand milgrain after casting, not geometry
    "milgrain": 0.5,        # cad default bead
    "milgrain_overlap": 0.05,  # beads overlap so the row casts as one (a touching row meets only at points)
    "granule": 0.48,        # the sunflower's dome granules touch at a 0.498 pitch (measured, ORNAMENTS.md §4; the pairs
    #                         note's "about 0.6" was read off the photo): 0.48 at pitch 1.05 d = 0.504
    "granule_pitch": 1.05,  # × d
    "rope_strand": (0.5, 0.8),
    "rope_pitch": (3.0, 4.0),   # × strand d
    "rope_fuse": 0.12,          # × strand d (0.10–0.15)
    "skin": 0.6,                # blade / pavé skin
    "tip": 0.3,                 # blade tip half-width (a sharp point casts as a weak prong)
    "engrave_depth": (0.15, 0.50),
    "engrave_width": (0.25, 0.50),
}
SOURCE = "CONVENTIONS §3–§4; techniques.yaml milgrain / filigree / granulation / twisted_wire.rope"


def _part(name: str, shape, **meta) -> Part:
    p = Part(name=name, role="ornament", shape=shape)
    try:
        p.meta = dict(meta, source=meta.get("source", SOURCE))
    except Exception:  # a frozen Part from track A: meta travels as an attribute
        object.__setattr__(p, "meta", dict(meta))
    return p


# --- Path helpers ----------------------------------------------------------------------------------------------

def _pts(path) -> np.ndarray:
    P = np.asarray(path, float)
    if P.ndim != 2 or P.shape[1] not in (2, 3) or len(P) < 2:
        raise ValueError("a path is a list of ≥ 2 points (x, y[, z])")
    return np.c_[P, np.zeros(len(P))] if P.shape[1] == 2 else P


def resample(path, step: float, closed: bool = False) -> np.ndarray:
    """Points `step` apart (arc length) along a polyline; a closed path wraps."""
    P = _pts(path)
    if closed:
        P = np.vstack([P, P[:1]])
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    L = np.r_[0, np.cumsum(seg)]
    n = max(2, int(round(L[-1] / step)) + (0 if closed else 1))
    s = np.linspace(0, L[-1], n, endpoint=not closed)
    return np.stack([np.interp(s, L, P[:, k]) for k in range(3)], 1)


def length(path, closed: bool = False) -> float:
    P = _pts(path)
    if closed:
        P = np.vstack([P, P[:1]])
    return float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum())


def frames(P: np.ndarray, closed: bool = False, up=None):
    """Rotation-minimising frames (tangent T, normal N, binormal B) along points P (parallel transport); N starts
    perpendicular to T, towards `up` when given."""
    if closed:
        T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    else:
        T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    a = np.asarray(up, float) if up is not None else (np.array([0, 0, 1.0]) if abs(T[0, 2]) < 0.9 else
                                                       np.array([1.0, 0, 0]))
    N = np.zeros_like(P)
    n = a - (a @ T[0]) * T[0]
    N[0] = n / np.linalg.norm(n)
    for i in range(1, len(P)):
        v = N[i - 1] - (N[i - 1] @ T[i]) * T[i]
        N[i] = v / np.linalg.norm(v)
    B = np.cross(T, N)
    return T, N, B


def _vec(p) -> cq.Vector:
    return cq.Vector(float(p[0]), float(p[1]), float(p[2]))


def _spline(P: np.ndarray, closed: bool) -> cq.Wire:
    """A smooth wire through P; a straight run is a line (OCC's pipe sweep fails on a spline through collinear
    points)."""
    if not closed and len(P) >= 2:
        a, b = P[0], P[-1]
        ab = b - a
        L = np.linalg.norm(ab)
        if L > 1e-9:
            off = np.linalg.norm(np.cross(P - a, ab / L), axis=1).max()
            if off < 1e-4 * max(1.0, L):
                return cq.Wire.makePolygon([_vec(a), _vec(b)])
    e = cq.Edge.makeSpline([_vec(p) for p in P], periodic=closed)
    if not closed:
        return cq.Wire.assembleEdges([e])
    # a closed spine as two edges of the one periodic curve: a sweep along a single periodic edge reads valid
    # alone but turns inside out in booleans (an oval frame vanished from its filigree panel)
    from OCP.BRep import BRep_Tool
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    c = BRep_Tool.Curve_s(e.wrapped, 0.0, 0.0)
    u0, u1 = c.FirstParameter(), c.LastParameter()
    um = 0.5 * (u0 + u1)
    return cq.Wire.assembleEdges([cq.Edge(BRepBuilderAPI_MakeEdge(c, a, b).Edge()) for a, b in ((u0, um), (um, u1))])


def _ball(r: float, c) -> cq.Solid:
    """A whole sphere (cq.Solid.makeSphere's default angles make a hemisphere)."""
    return cq.Solid.makeSphere(r, _vec(c), angleDegrees1=-90, angleDegrees2=90)


def _union(shapes):
    shapes = [s for s in shapes if s is not None]
    if not shapes:
        raise ValueError("nothing to union")
    out = shapes[0]
    if len(shapes) > 1:   # a small fuzzy tolerance: tangent contacts (a scroll touching its frame) fuse cleanly
        out = out.fuse(*shapes[1:], glue=False, tol=1e-4).clean()
        big = max(sh.Volume() for sh in shapes)
        # OCC's batch fuse can fail where pairwise fuses do not, or silently lose an input (a whole oval frame)
        if not (out.isValid() and out.Solids() and out.Volume() > 0.99 * big):
            out = shapes[0]
            for sh in shapes[1:]:
                out = out.fuse(sh, glue=False, tol=1e-4).clean()
    return out


def _attached(shape, name: str):
    """The piece that holds the frame (the largest solid) and how many loose fragments were dropped: a fragment
    that touches nothing would cast loose."""
    solids = shape.Solids()
    if len(solids) <= 1:
        return _solid(shape), 0
    return max(solids, key=lambda q: q.Volume()), len(solids) - 1


def _solid(shape):
    """The one solid of a shape (a compound of one solid is unwrapped)."""
    if isinstance(shape, cq.Workplane):
        shape = shape.val()
    solids = shape.Solids()
    if len(solids) == 1:
        return solids[0]
    return shape


# --- Wires -----------------------------------------------------------------------------------------------------

def wire(path, d: float, closed: bool = False, step: float | None = None, name: str = "wire") -> Part:
    """Round wire of diameter `d` swept along a path (a smooth spline through the points); open ends are flat."""
    if d < GAUGE["floor"] - 1e-9:
        raise ValueError(f"wire Ø{d} is under the designers' floor {GAUGE['floor']}")
    P = resample(path, step or max(d, 0.2), closed)
    s = _sweep_circle(P, d, closed)
    # an open wire ends flat, as a cut wire does: a ball fused on the end leaves a seam OCC does not sew, and the
    # end runs into the part it joins in an assembly anyway
    return _part(name, _solid(s), d=d, length_mm=round(length(path, closed), 3), closed=closed)


def _sweep_circle(P: np.ndarray, d: float, closed: bool):
    """A circle of Ø d swept along a spline through P; a closed path whose periodic sweep OCC refuses (a tight
    helix) is swept as two overlapping open halves and fused."""
    try:
        spine = _spline(P, closed)
        prof = cq.Wire.makeCircle(d / 2, spine.positionAt(0), spine.tangentAt(0))
        s = cq.Solid.sweep(prof, [], spine, makeSolid=True, isFrenet=False, transitionMode="right")
        if s.isValid() and s.Volume() > 0:
            return s
    except Exception:
        if not closed:
            raise
    n = len(P)
    k = max(2, n // 20)
    a = P[: n // 2 + k + 1]
    b = np.vstack([P[n // 2 - k:], P[: k + 1]])
    out = []
    for q in (a, b):
        sp = _spline(q, False)
        prof = cq.Wire.makeCircle(d / 2, sp.positionAt(0), sp.tangentAt(0))
        out.append(cq.Solid.sweep(prof, [], sp, makeSolid=True, isFrenet=False, transitionMode="right"))
    return _union(out)


def frame_wire(outline, d: float, name: str = "frame") -> Part:
    """A closed frame along an XY outline: swept as a smooth spline when the outline has no corner (> 30° turn),
    else as straight bars with round joints (polywire)."""
    O = _pts(outline)
    v = np.roll(O, -1, 0) - O
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    turn = np.degrees(np.arccos(np.clip(np.einsum("ij,ij->i", v, np.roll(v, 1, 0)), -1, 1)))
    if turn.max() > 30.0:
        return polywire(O, d, closed=True, name=name)
    return wire(O, d, closed=True, name=name)


def polywire(points, d: float, closed: bool = False, name: str = "polywire") -> Part:
    """Straight wire segments with rounded joints (a circle swept along the polyline, 'round' transitions), flat
    ends: polygon frames and bars, exact and robust at sharp corners where a spline would fold."""
    if d < GAUGE["floor"] - 1e-9:
        raise ValueError(f"wire Ø{d} is under the designers' floor {GAUGE['floor']}")
    P = _pts(points)
    keep = np.r_[True, np.linalg.norm(np.diff(P, axis=0), axis=1) > 1e-6]
    P = P[keep]
    w = cq.Wire.makePolygon([_vec(p) for p in P], close=closed)
    prof = cq.Wire.makeCircle(d / 2, w.positionAt(0), w.tangentAt(0))
    s = cq.Solid.sweep(prof, [], w, makeSolid=True, transitionMode="round")
    return _part(name, _solid(s), d=d, segments=len(P) - (0 if closed else 1))


def rope_section(strands: int, strand_d: float, fuse: float, n: int = 12):
    """The rope's cross-section: `strands` circles of Ø strand_d round the axis, each sunk `fuse` into its
    neighbours, the neck between them filleted 0.1 strand Ø (the solder line of a fused rope: a sharp cusp creases
    the loft), as one outline of n points per strand, evenly spaced, the same on every strand.
    Returns (xy, rho: the strand centres' radius)."""
    from shapely.geometry import Point
    from shapely.ops import unary_union
    k = strands
    rho = (strand_d - fuse) / (2 * math.sin(math.pi / k)) if k > 2 else (strand_d - fuse) / 2
    poly = unary_union([Point(rho * math.cos(2 * math.pi * i / k), rho * math.sin(2 * math.pi * i / k)).buffer(strand_d / 2, 64)
                        for i in range(k)])
    r = 0.1 * strand_d
    poly = poly.buffer(r, 64).buffer(-r, 64)
    ring = poly.exterior
    # start on the line through strand 0's centre, so the k lobes are sampled alike
    s0 = ring.project(Point(rho + strand_d, 0))
    L = ring.length
    c = np.array([ring.interpolate((s0 + t) % L).coords[0] for t in np.linspace(0, L, n * k, endpoint=False)])
    return c, rho


ROPE_CAPS = ((0.5, 0.1), (0.8, 0.1), (0.8, 0.2))   # a rope's end collar: (length, proud of the cut), tried in order


def _closes(shape) -> bool:
    """One valid solid whose export tessellation is a closed manifold (what the assembly needs)."""
    import seats
    if not (shape.isValid() and len(shape.Solids()) == 1):
        return False
    try:
        seats.cq_to_manifold(shape, 0.005, math.radians(5))
        return True
    except Exception:  # noqa: BLE001 - OCC / the converter refuse in their own ways
        return False


def rope(path, strand_d: float = 0.6, strands: int = 2, pitch: float | None = None, closed: bool = False,
         up=None, ends: str = "cap", name: str = "rope") -> Part:
    """Strands of Ø`strand_d` twisted round the path at a helix pitch of 3.5 strand Ø (3–4), each strand sunk
    0.12 strand Ø into its neighbours so the rope casts as one wire (techniques.yaml twisted_wire.rope). Built as
    the fused strands' section lofted as it turns along the path: one exact solid (fusing k helical sweeps in OCC
    took 11 min for 8 mm and left 16 pieces). An open rope's ends: "cap" (default), a collar a jeweller crimps on
    a cut rope (the square cut through the helices leaves acute wedges of 0.15 mm, under the 0.18 floor: E2),
    0.5-0.8 long and 0.1-0.2 proud of the cut;
    "cut": square, as cut."""
    lo, hi = GAUGE["rope_strand"]
    if strand_d < GAUGE["floor"]:
        raise ValueError(f"rope strand Ø{strand_d} under the floor {GAUGE['floor']}")
    if strands < 2:
        raise ValueError("a rope has ≥ 2 strands")
    pitch = pitch or 3.5 * strand_d
    fuse = GAUGE["rope_fuse"] * strand_d
    xy, rho = rope_section(strands, strand_d, fuse)
    P = resample(path, pitch / 6, closed)
    if not closed:   # a smooth loft overshoots near its free ends (to 2.5× the radius): loft a pitch further, trim
        ends_ = [(P[0], P[0] - P[1]), (P[-1], P[-1] - P[-2])]
        ends_ = [(e, t / np.linalg.norm(t)) for e, t in ends_]
        k = 6
        P = np.vstack([ends_[0][0] + np.outer(np.arange(k, 0, -1) * pitch / 6, ends_[0][1]), P,
                       ends_[1][0] + np.outer(np.arange(1, k + 1) * pitch / 6, ends_[1][1])])
    T, N, B = frames(P, closed, up)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    twists = None
    if closed:   # a whole number of twists, so the section meets itself
        L = s[-1] + np.linalg.norm(P[0] - P[-1])
        twists = max(1, round(L / pitch))
        pitch = L / twists
    secs = []
    for i in range(len(P)):
        a = 2 * math.pi * s[i] / pitch
        u = math.cos(a) * N[i] + math.sin(a) * B[i]
        v = -math.sin(a) * N[i] + math.cos(a) * B[i]
        secs.append(cq.Wire.assembleEdges([cq.Edge.makeSpline([_vec(P[i] + x * u + y * v) for x, y in xy],
                                                              periodic=True)]))
    if closed:
        secs.append(secs[0])
    shape = cq.Solid.makeLoft(secs, ruled=False)
    if not closed:   # cut square at the true ends, as a cut rope is
        R = 4 * (rho + strand_d) + 2 * pitch
        for e, t in ends_:
            shape = shape.cut(cq.Solid.makeCylinder(R, 2 * pitch + 1.0, _vec(e), _vec(t))).clean()
    # an open rope ends flat, as a cut rope does (balls fused onto the lofted end caps make an invalid solid), or in
    # a collar over the cut: the overall Ø + 0.1, ROPE_CAPS long
    cap_note = None
    if not closed and ends == "cap":
        rc = rho + strand_d / 2 + 0.05
        # the collar stands proud of the cut: flush with the rope's cut face, OCC dropped or mis-sewed the fuse (W2's
        # arm). Each size is kept only if it tessellates closed; else the rope stays cut, and says so
        for L, over in ROPE_CAPS:
            capped = _union([shape] + [cq.Solid.makeCylinder(rc, L + over, _vec(e - t * L), _vec(t)) for e, t in ends_])
            if _closes(capped):
                shape = capped
                break
        else:
            cap_note = "end collars refused by OCC: cut ends (0.15 wedges at the cut)"
    return _part(name, _solid(shape), ends=ends if cap_note is None else "cut", note=cap_note, strand_d=strand_d, strands=strands, pitch_mm=round(pitch, 4),
                 overall_d=round(2 * rho + strand_d, 4), fuse_mm=round(fuse, 3), in_designer_range=lo <= strand_d <= hi,
                 twists=twists)


def _square(c, n1, n2, a: float, ang: float) -> cq.Wire:
    ca, sa = math.cos(ang), math.sin(ang)
    u, v = ca * n1 + sa * n2, -sa * n1 + ca * n2
    h = a / 2
    corners = [c + h * (su * u + sv * v) for su, sv in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    return cq.Wire.makePolygon([_vec(p) for p in corners], close=True)


def twisted(path, side: float = 0.6, pitch: float | None = None, closed: bool = False, up=None,
            name: str = "twisted") -> Part:
    """A square wire `side` wide twisted along the path, one turn every `pitch` (default 4 × side): the edges
    run as four helices, a cable twist (lofted through square sections, exact)."""
    if side < GAUGE["floor"]:
        raise ValueError(f"twisted wire {side} under the floor {GAUGE['floor']}")
    pitch = pitch or 4.0 * side
    P = resample(path, pitch / 8, closed)
    T, N, B = frames(P, closed, up)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    if closed:
        L = s[-1] + np.linalg.norm(P[0] - P[-1])
        pitch = L / max(1, round(4 * L / pitch)) * 4    # a whole number of quarter turns: the square meets itself
    secs = [_square(P[i], N[i], B[i], side, 2 * math.pi * s[i] / pitch) for i in range(len(P))]
    if closed:
        secs.append(secs[0])
    shape = cq.Solid.makeLoft(secs, ruled=False)
    return _part(name, _solid(shape), side=side, pitch_mm=round(pitch, 4))


def _grain(c, axis, l: float, w: float):
    """An ellipsoidal grain l long, w wide, along `axis`, centred at c (a scaled sphere: exact B-spline)."""
    e = _ball(1.0, (0, 0, 0)).transformGeometry(cq.Matrix([[w / 2, 0, 0, 0], [0, w / 2, 0, 0], [0, 0, l / 2, 0]]))
    z = np.array([0, 0, 1.0])
    a = np.asarray(axis, float) / np.linalg.norm(axis)
    v = np.cross(z, a)
    ang = math.degrees(math.atan2(np.linalg.norm(v), z @ a))
    if np.linalg.norm(v) > 1e-9:
        e = e.rotate(cq.Vector(0, 0, 0), _vec(v), ang)
    elif z @ a < 0:
        e = e.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), 180)
    return e.translate(_vec(c))


def wheat(path, grain_l: float = 1.2, grain_w: float = 0.55, angle_deg: float = 35.0, closed: bool = False,
          up=None, name: str = "wheat") -> Part:
    """A wheat ear: grains `grain_l` × `grain_w` in pairs either side of the path, leaning `angle_deg` forward,
    every 0.55 grain_l, on a core wire, so it reads as a foxtail / wheat braid and casts as one piece."""
    if grain_w < 2 * GAUGE["floor"]:
        raise ValueError("a wheat grain under 0.5 mm wide does not cast as a grain")
    step = 0.55 * grain_l
    P = resample(path, step, closed)
    T, N, B = frames(P, closed, up)
    a = math.radians(angle_deg)
    off = 0.3 * grain_w
    grains = []
    for i in range(len(P)):
        for sgn in (1, -1):
            ax = math.cos(a) * T[i] + sgn * math.sin(a) * B[i]
            grains.append(_grain(P[i] + sgn * off * B[i] + 0.15 * grain_w * N[i] + 0.35 * grain_l * ax, ax,
                                 grain_l, grain_w))
    core = wire(P, max(GAUGE["floor"], 0.6 * grain_w), closed=closed).shape
    shape = _solid(_union([core] + grains))
    return _part(name, shape, grain_l=grain_l, grain_w=grain_w, angle_deg=angle_deg, grains=len(grains))


# --- Beads -----------------------------------------------------------------------------------------------------

def milgrain(path, bead_d: float = GAUGE["milgrain"], closed: bool = True, pitch: float | None = None,
             sink: float = 0.3, normal=None, name: str = "milgrain") -> Part:
    """Even beads Ø`bead_d` along an edge, one every `pitch` (default = bead: touching), each sunk `sink` × bead
    into the edge it sits on (along -`normal`, per point or one vector). Under 0.4 the beads are never modelled:
    the Part has no shape and its note goes on the spec sheet ('hand milgrain after casting')."""
    if bead_d < GAUGE["milgrain_model"]:
        return _part(name, None, bead_d=bead_d,
                     note=f"hand milgrain Ø{bead_d:.2f} after casting (under {GAUGE['milgrain_model']} it is not modelled)")
    pitch = pitch or bead_d - GAUGE["milgrain_overlap"]   # techniques.yaml: pitch = bead, overlap 0.05 (fused)
    L = length(path, closed)
    n = max(2, int(round(L / pitch)) if closed else math.ceil(L / pitch - 1e-9) + 1)
    step = L / n if closed else L / (n - 1)  # an open run ends on the path's end with every pair still touching
    P = resample(path, step, closed)[: n if closed else None]
    nv = np.zeros_like(P) if normal is None else np.broadcast_to(np.asarray(normal, float), P.shape)
    C = P - sink * bead_d * nv
    beads = [_ball(bead_d / 2, c) for c in C]
    used = step
    if used > bead_d - 0.01:
        raise ValueError(f"milgrain pitch {used:.3f} leaves Ø{bead_d} beads unfused")
    return _part(name, _union(beads), bead_d=bead_d, pitch_mm=round(used, 4), beads=len(beads),
                 pitch_cv=0.0)


def granules(points, d: float = GAUGE["granule"], name: str = "granules") -> Part:
    """Granulation: spheres Ø`d` at the given points (a cast granule under 0.4 does not form)."""
    if d < GAUGE["milgrain_model"]:
        raise ValueError(f"granule Ø{d}: fused granulation under 0.4 is not castable")
    pts = _pts(points)
    return _part(name, _union([_ball(d / 2, p) for p in pts]), d=d, granules=len(pts))


def granule_pyramid(rows: int = 4, d: float = GAUGE["granule"], centre=(0, 0, 0), plate: float | None = 0.4,
                    name: str = "granule_pyramid") -> Part:
    """The Etruscan triangle: `rows` rows of granules, each row one fewer, packed at 1.05 d, on a backing plate
    `plate` thick (the granules sunk 0.3 d into it, so they cast as one piece; None: the granules alone, for a
    surface the caller fuses them to)."""
    p = GAUGE["granule_pitch"] * d
    pts = []
    for r in range(rows):
        k = rows - r
        y = r * p * math.sqrt(3) / 2
        for i in range(k):
            pts.append((centre[0] + (i - (k - 1) / 2) * p, centre[1] + y, centre[2]))
    part = granules(pts, d, name)
    if plate:
        from shapely.geometry import MultiPoint
        hull = MultiPoint([q[:2] for q in pts]).convex_hull.buffer(0.5 * d, 16)
        xy = np.asarray(hull.exterior.coords)[:-1]
        z0 = centre[2] - 0.2 * d - plate
        base = cq.Workplane("XY", origin=(0, 0, z0)).polyline([tuple(q) for q in xy]).close().extrude(plate).val()
        part.shape = _solid(_union([part.shape, base]))
        part.meta["plate_mm"] = plate
    return part


# --- Filigree --------------------------------------------------------------------------------------------------

def scroll_curve(r0: float, wire_d: float, turns: float = 1.25, step: float = 0.05, web: float = GAUGE["web"]):
    """A C-scroll centreline (log spiral from radius r0 inwards) in the XY plane, turns spaced wire_d + web apart,
    stopping before the eye closes. Returns (points, info)."""
    sep = wire_d + web
    if r0 < 1.2 * sep:
        raise ValueError(f"a scroll of radius {r0} cannot keep {web} webs between {wire_d} turns")
    b = -math.log(1 - sep / r0) / (2 * math.pi)
    phi = np.arange(0, turns * 2 * math.pi, step / r0)
    r = r0 * np.exp(-b * phi)
    keep = r >= 0.5 * sep + wire_d / 2
    phi, r = phi[keep], r[keep]
    P = np.stack([r * np.cos(phi), r * np.sin(phi), np.zeros_like(r)], 1)
    return P, {"r0": r0, "turn_sep_mm": round(sep, 3), "turns": round(float(phi[-1] / (2 * math.pi)), 3)}


def scroll(r0: float = 1.6, wire_d: float = GAUGE["infill"], turns: float = 1.25, flat: bool = False,
           name: str = "scroll") -> Part:
    """A filigree C-scroll of Ø`wire_d` wire (round, or `flat`: 1 × 2 aspect, the flattened filigree wire)."""
    P, info = scroll_curve(r0, wire_d, turns)
    if not flat:
        part = wire(P, wire_d, step=0.08, name=name)
    else:
        spine = _spline(resample(P, 0.08), False)
        t0, p0 = spine.tangentAt(0), spine.positionAt(0)
        w, h = 2 * wire_d, wire_d
        pl = cq.Plane(origin=p0, xDir=cq.Vector(0, 0, 1).cross(t0), normal=t0)
        prof = cq.Workplane(pl).rect(h, w).wires().val()
        s = cq.Solid.sweep(prof, [], spine, makeSolid=True, isFrenet=False)   # a fixed binormal makes a 0-volume sweep
        part = _part(name, _solid(s))
    part.meta.update(info, wire_d=wire_d, flat=flat)
    return part


def s_scroll(r0: float = 1.4, wire_d: float = GAUGE["infill"], turns: float = 1.1, name: str = "s_scroll") -> Part:
    """Two opposed C-scrolls joined by an S stroke (the classic filigree S)."""
    P, info = scroll_curve(r0, wire_d, turns)
    A = P[::-1] - [r0, 0, 0]       # the first curl (centre (−r0, 0)), run from its eye out to the origin
    Bq = -P + [r0, 0, 0]           # the second, point-symmetric (centre (r0, 0)), from the origin in to its eye
    S = np.vstack([A, Bq[1:]])     # both pass the origin heading −y: one smooth S
    part = wire(S, wire_d, step=0.08, name=name)
    part.meta.update(info, wire_d=wire_d)
    return part


def filigree_panel(outline, frame_d: float = GAUGE["outline"], infill_d: float = GAUGE["infill"],
                   scroll_r: float | None = None, fill: str = "graded", name: str = "filigree_panel") -> Part:
    """An outline frame (Ø`frame_d`, closed, in the XY plane) filled with C-scrolls so the panel casts as one piece.
    fill "graded" (default): a designer's fill, large scrolls first and smaller ones in the gaps, down to the
    smallest scroll that keeps its webs, each turned so its tail runs into the frame or a scroll already placed
    (graded_fill); "hex": equal scrolls on a hex packing, each stemmed to the frame (the first library version,
    which read sparse: 4 scrolls in a 10 × 7 panel)."""
    from shapely.geometry import Point, Polygon
    O = _pts(outline)[:, :2]
    poly = Polygon(O)
    if fill == "graded":
        return graded_fill(O, frame_d, infill_d, scroll_r, name)
    inner = poly.buffer(-frame_d / 2)        # the scrolls' outer turns run into the frame's wire: joined, not tangent
    if inner.is_empty:
        raise ValueError("the outline is too small for a frame and infill")
    r0 = scroll_r or max(1.0, min(2.0, 0.22 * math.sqrt(inner.area)))
    pitch = 2 * r0
    minx, miny, maxx, maxy = inner.bounds
    shapes = [frame_wire(np.c_[O, np.zeros(len(O))], frame_d).shape]
    placed = 0
    for j, y in enumerate(np.arange(miny + r0, maxy, pitch * math.sqrt(3) / 2)):
        for x in np.arange(minx + r0 + (r0 if j % 2 else 0), maxx, pitch):
            c = Point(x, y)
            if not inner.buffer(-r0 + infill_d).contains(c):
                continue
            P, _ = scroll_curve(r0 + infill_d, infill_d)           # the outer turn overlaps its neighbours by a wire Ø
            ang = (placed * 2.399963) % (2 * math.pi)               # golden-angle turns: no visible repeat
            R = np.array([[math.cos(ang), -math.sin(ang), 0], [math.sin(ang), math.cos(ang), 0], [0, 0, 1]])
            Q = P @ R.T + [x, y, 0]
            # the stem: the scroll's outer end runs on to the frame (filigree scrolls are held by the frame)
            from shapely.ops import nearest_points
            tip = Point(Q[0, :2])
            hit = np.asarray(nearest_points(poly.exterior, tip)[0].coords[0])
            dvec = hit - Q[0, :2]
            u = dvec / max(np.linalg.norm(dvec), 1e-9)
            shapes.append(wire(Q, infill_d, step=0.08).shape)
            # a straight bar from inside the scroll's first stretch to the frame's centreline: crossing surfaces
            stem = np.array([Q[0, :2] - u * infill_d, hit + u * frame_d / 4])
            if np.linalg.norm(stem[1] - stem[0]) > infill_d:
                shapes.append(polywire(np.c_[stem, np.zeros(2)], infill_d).shape)
            placed += 1
    u, dropped = _attached(_union(shapes), name)
    return _part(name, u, frame_d=frame_d, infill_d=infill_d, scrolls=placed - dropped, scroll_r=round(r0, 3),
                 scrolls_dropped=dropped)


FILIGREE_GRID = 0.15   # candidate centres for the graded fill, mm
FILIGREE_SIZES = 5     # scroll radii from the largest to the smallest that keeps its webs


def graded_fill(O: np.ndarray, frame_d: float, infill_d: float, scroll_r: float | None = None,
                name: str = "filigree_panel") -> Part:
    """Graded filigree: C-scrolls packed into the frame largest first (each size placed where it fits most
    snugly, outer turns overlapping a wire Ø with whatever they touch), then each turned so its tail points at the
    nearest frame or scroll already placed and joined to it by a short stem: every scroll hangs from the frame
    through a chain of scrolls, and the panel casts as one piece. Webs between turns stay ≥ 0.35."""
    from shapely.geometry import Point, Polygon
    from shapely.ops import nearest_points
    poly = Polygon(O)
    inner = poly.buffer(-frame_d / 2)
    if inner.is_empty:
        raise ValueError("the outline is too small for a frame and infill")
    sep = infill_d + GAUGE["web"]
    r_min = 1.25 * sep + infill_d / 2
    r_max = scroll_r or max(r_min, min(1.6, 0.15 * math.sqrt(inner.area)))  # a designer fills with ~1-1.5 mm scrolls
    radii = np.geomspace(r_max, r_min, FILIGREE_SIZES) if r_max > r_min else np.array([r_min])
    minx, miny, maxx, maxy = inner.bounds
    gx, gy = np.meshgrid(np.arange(minx, maxx, FILIGREE_GRID), np.arange(miny, maxy, FILIGREE_GRID))
    G = np.c_[gx.ravel(), gy.ravel()]
    edge = inner.exterior
    dist_edge = np.array([edge.distance(Point(p)) for p in G])
    inside = np.array([inner.contains(Point(p)) for p in G])
    placed = []   # (centre, r)
    # a C-scroll's outer turn closes in by one turn spacing as it goes round, so its circles may overlap by part of
    # that (0.35 of it: at 0.5 some turns crossed and OCC's fuse over-counted the volume 3.5 %)
    lap = infill_d + 0.35 * sep
    for r in radii:
        rc = r + infill_d / 2                      # the outer turn's outer edge
        while True:
            ok = inside & (dist_edge >= rc - lap)
            slack = dist_edge - (rc - lap)
            for c, rj in placed:
                dd = np.linalg.norm(G - c, axis=1) - (rc + rj - lap)
                ok &= dd >= 0
                slack = np.minimum(slack, dd)
            if not ok.any():
                break
            i = int(np.argmin(np.where(ok, slack, np.inf)))
            placed.append((G[i].copy(), rc))
    shapes = [frame_wire(np.c_[O, np.zeros(len(O))], frame_d).shape]
    curves = []   # every curve placed so far (frame centreline first), for the stems
    Ofine = resample(np.c_[O, np.zeros(len(O))], 0.05, closed=True)[:, :2]
    targets = [Ofine]
    # stems and turns: scrolls nearest the frame first, so each one hangs from something already held
    order = sorted(range(len(placed)), key=lambda k: edge.distance(Point(placed[k][0])) - placed[k][1])
    for k in order:
        c, rc = placed[k]
        r0 = rc - infill_d / 2
        T = np.vstack(targets)
        d_t = np.linalg.norm(T - c, axis=1)
        hit = T[int(np.argmin(np.abs(d_t - r0)))]     # the nearest held metal at the outer turn's reach
        u = hit - c
        u /= max(np.linalg.norm(u), 1e-9)
        ang = math.atan2(u[1], u[0])
        P, _ = scroll_curve(r0, infill_d)
        R = np.array([[math.cos(ang), -math.sin(ang), 0], [math.sin(ang), math.cos(ang), 0], [0, 0, 1]])
        Q = P @ R.T + [c[0], c[1], 0]
        shapes.append(wire(Q, infill_d, step=0.08).shape)
        gap = np.linalg.norm(hit - Q[0, :2])
        if gap > 0.5 * infill_d:   # a short stem from the tail into the metal it hangs from (crossing surfaces)
            v = (hit - Q[0, :2]) / gap
            stem = np.array([Q[0, :2] - v * infill_d, hit + v * infill_d / 2])
            shapes.append(polywire(np.c_[stem, np.zeros(2)], infill_d).shape)
        targets.append(Q[:, :2])
    u, dropped = _attached(_union(shapes), name)
    return _part(name, u, frame_d=frame_d, infill_d=infill_d, scrolls=len(placed) - dropped, fill="graded",
                 scroll_r=[round(float(r), 3) for r in radii], scrolls_dropped=dropped,
                 sizes_used=sorted({round(float(r - infill_d / 2), 3) for _, r in placed}, reverse=True))


# --- Blades: leaves, petals, flowers -----------------------------------------------------------------------------

def blade_outline(x: np.ndarray, width: float, p: float = 0.75) -> np.ndarray:
    """Half-width of a leaf / petal at stations x ∈ [0, 1] (petals.outline's vesica with fuller shoulders), never
    under the blunted tip."""
    w = 0.5 * width * np.sin(np.pi * np.clip(x, 0, 1)) ** p
    return np.maximum(w, GAUGE["tip"] * (x > 0.5) + 0.0)


def leaf(length_mm: float = 6.0, width: float = 3.0, thickness: float = GAUGE["skin"], cup: float = 0.35,
         curl: float = 0.5, midrib: bool = True, sections: int = 14, name: str = "leaf") -> Part:
    """A blade along +X from the origin: cupped across (`cup` mm at the edges), curling up `curl` mm toward the
    tip, `thickness` ≥ the 0.6 skin, the tip blunted to 0.3 half-width; with a raised midrib (outline-gauge wire
    half sunk) when `midrib`. Lofted through cross-sections: exact and smooth."""
    if thickness < GAUGE["skin"] - 1e-9:
        raise ValueError(f"a blade under the {GAUGE['skin']} skin does not fill")
    xs = np.linspace(0.04, 0.98, sections)
    secs = []
    hw_max = 0.5 * width
    for x in xs:
        hw = max(float(blade_outline(np.array([x]), width)[0]), GAUGE["tip"])
        # the cup scales with the blade's width: a full cup over the 0.3 tip folds it into a sharp V (it read as
        # crumpled foil); the section's edges are rounded (half-circle ends at the full skin)
        t2 = thickness / 2
        ry = min(t2, 0.5 * hw)                      # the rounded edge's half-width across
        y = np.linspace(-(hw - ry), hw - ry, 19)
        zc = cup * (hw / hw_max) * (y / hw) ** 2 + curl * x ** 2
        X = x * length_mm
        ang = np.linspace(np.pi / 2, -np.pi / 2, 9)[1:-1]
        top = np.c_[np.full_like(y, X), y, zc + t2]
        bot = np.c_[np.full_like(y, X), y[::-1], zc[::-1] - t2]
        r_end = np.c_[np.full_like(ang, X), y[-1] + ry * np.cos(ang), zc[-1] + t2 * np.sin(ang)]
        l_end = np.c_[np.full_like(ang, X), y[0] - ry * np.cos(ang), zc[0] - t2 * np.sin(ang)]
        pts = np.vstack([top, r_end, bot, l_end])
        secs.append(cq.Wire.makePolygon([_vec(p) for p in pts], close=True))
    shape = cq.Solid.makeLoft(secs, ruled=False)
    parts = [shape]
    if midrib:
        xm = np.linspace(0.06, 0.9, 20)
        rib = np.c_[xm * length_mm, np.zeros_like(xm), curl * xm ** 2 + thickness / 2]
        parts.append(wire(rib, GAUGE["outline"] * 0.6 if thickness < 1 else GAUGE["outline"]).shape)
    return _part(name, _solid(_union(parts)), length_mm=length_mm, width=width, thickness=thickness, cup=cup,
                 curl=curl, midrib=midrib)


def petal(length_mm: float = 4.0, width: float = 2.6, thickness: float = GAUGE["skin"], cup: float = 0.5,
          curl: float = 0.6, name: str = "petal") -> Part:
    """A petal: a fuller, more cupped blade without a midrib."""
    return leaf(length_mm, width, thickness, cup, curl, midrib=False, name=name)


FLOWER_INNER = 0.3   # an inner ring is this much shorter per layer (0.25 crowded the outer tips: ORNAMENTS.md §2)


def flower(n_petals: int = 5, petal_l: float = 4.0, petal_w: float = 2.6, tilt_deg: float = 20.0,
           hub_d: float = 2.0, centre_bead: bool = True, layers: int = 1, name: str = "flower") -> Part:
    """A flower: `n_petals` petals round +Z on a hub, tilted up `tilt_deg`, in `layers` staggered rings (each
    inner ring shorter and steeper, ≥ 0.3 apart), with a domed centre bead (or a seat for a stone: centre_bead
    False leaves the hub flat for track B's head)."""
    shapes = [cq.Solid.makeCylinder(hub_d / 2, 0.8, cq.Vector(0, 0, -0.4))]
    for L in range(layers):
        k = 1 - FLOWER_INNER * L   # each inner ring shorter, so its tips stop well inside the outer ring's
        pt = petal(petal_l * k, petal_w * k).shape
        for i in range(n_petals):
            ang = 360.0 * (i + 0.5 * L) / n_petals
            s = pt.translate(cq.Vector(hub_d / 2 - 0.4, 0, 0.3 * L))
            s = s.rotate(cq.Vector(hub_d / 2 - 0.4, 0, 0.3 * L), cq.Vector(hub_d / 2 - 0.4, 1, 0.3 * L),
                         -(tilt_deg + 15 * L))
            shapes.append(s.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), ang))
    if centre_bead:
        shapes.append(cq.Solid.makeSphere(0.45 * hub_d, cq.Vector(0, 0, 0.4), angleDegrees1=0,
                                          angleDegrees2=90))
    return _part(name, _solid(_union(shapes)), petals=n_petals, layers=layers, petal_l=petal_l, petal_w=petal_w,
                 hub_d=hub_d)


# a flower of stones (W1: five petals, each a line of stones, round a centre stone): the metal under them
STONE_FLOWER = {
    "cup_wall": 0.3,    # a stone's cup wall at the girdle (CONV §4: 0.25-0.35 for melee cups)
    "tip_mm": 0.35,     # a petal's point beyond its last cup: W1's star flowers, ~6 mm across
    "tip_r": 0.12,      # the point's radius (castable tip, CONV §4 floor 0.2 Ø)
    "cup_depth": 0.75,  # the blade under the girdles, reaching ~0.3 into the row it sits on (stone 0.3 above it);
    #                     1.2 stood the flower on blocky posts (track H's judge, #374)
    "taper_deg": 35.0,  # a petal's sides slope in under its girdles: the flower sits down onto the wire
    "petal_gap_deg": 20.0,  # stones whose directions from the centre differ more than this are different petals
    "smooth_sharp_deg": 60.0,  # a petal hull's edges sharper than this (its rim) stay sharp when it is smoothed
    "smooth_refine": 3,        # each hull triangle into 9 (refining to the 0.005 chord took W1 past 14 GB in castfix)
}


def stone_flower(stones: list, centre, name: str = "flower"):
    """A flower of stones: each petal one smooth lofted blade under its line of stones (the hull of a tapered cup
    under each girdle and the point the petal is drawn out to, away from the centre: the photo's star), the centre
    stone in its own tapered cup; the plan's seats cut each stone's bearing and light hole through the metal.
    Separate vertical cups read as stacked tubes at 100 % (W1's proof). stones: intent dicts (shape, size_mm,
    position = girdle centre, direction). Built in manifold3d (OCC's union of tangent cups did not always close).
    Returns a Part (role ornament, manifold3d shape)."""
    import manifold3d as m3d

    from cad import heads as H
    from cad.plan import stone_frame
    if not stones:
        raise ValueError(f"{name}: a flower without its stones")
    c = np.asarray(centre, float)
    P = np.array([s_["position"] for s_ in stones], float)
    far = float(np.linalg.norm(P - c, axis=1).max())
    seg = 64
    F = STONE_FLOWER
    nf = np.mean([np.asarray(s_.get("direction") or [0, 0, 1], float) for s_ in stones], axis=0)
    nf /= np.linalg.norm(nf)
    e1 = np.cross(nf, [1.0, 0, 0] if abs(nf[0]) < 0.9 else [0, 1.0, 0])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(nf, e1)
    groups: dict = {}
    ang = {}
    for k, q in enumerate(P):
        v = q - c - nf * float((q - c) @ nf)
        if np.linalg.norm(v) < 0.35 * far:
            groups.setdefault("centre", []).append(k)
        else:
            ang[k] = math.degrees(math.atan2(v @ e2, v @ e1)) % 360
    order = sorted(ang, key=ang.get)   # petals: runs of stones whose directions from the centre are close
    g = 0
    for a, b in zip(order, order[1:] + order[:1]):
        groups.setdefault(g, []).append(a)
        if (ang[b] - ang[a]) % 360 > STONE_FLOWER["petal_gap_deg"]:
            g += 1
    if len(order) > 1 and g > 0 and (ang[order[0]] - ang[order[-1]]) % 360 <= STONE_FLOWER["petal_gap_deg"]:
        groups.setdefault(0, []).extend(groups.pop(g, []))   # the run that wraps past 0°
    shapes = []
    for key, idx in groups.items():
        pieces = []
        for k in idx:
            s_ = stones[k]
            q = P[k]
            n = np.asarray(s_.get("direction") or [0, 0, 1], float)
            n /= np.linalg.norm(n)
            dd = min(s_["size_mm"])
            zl = H.girdle_z(s_["shape"], dd) + H.proportions(s_["shape"], dd)["girdle"] / 2
            M = stone_frame(q, n, None, (0.0, 0.0, zl))  # the stone's seat frame: girdle at z = zl, table +z
            z_top = zl + 0.12  # the rim just over the girdle: the beads close it over the crown
            h = F["cup_depth"]
            r_top = dd / 2 + F["cup_wall"]
            r_bot = max(0.35 * dd, r_top - h * math.tan(math.radians(F["taper_deg"])))
            cup = m3d.Manifold.cylinder(h, r_bot, r_top, seg).translate([0, 0, z_top - h])
            pieces.append(cup.transform(M[:3].tolist()))
            v = q - c
            v -= n * float(v @ n)
            if key != "centre" and np.linalg.norm(v) > far - 0.1:   # the petal's point beyond its last stone
                v /= np.linalg.norm(v)
                base = q - n * (h * 0.5 - (z_top - zl))
                cone = m3d.Manifold.cylinder(dd / 2 + F["tip_mm"], 0.42 * dd, F["tip_r"], seg)
                pieces.append(cone.transform(stone_frame(base, v)[:3].tolist()))
        if key != "centre":   # the hull's long flat facets showed as fan-like reflections at 100 % (W1's proof):
            # smoothed between its sharp rim edges and refined to the export chord, the blade's sides read as one surface
            hull = m3d.Manifold.batch_hull(pieces)
            shapes.append(hull.smooth_out(STONE_FLOWER["smooth_sharp_deg"], 0.0).refine(STONE_FLOWER["smooth_refine"]))
        else:
            shapes.append(m3d.Manifold.batch_boolean(pieces, m3d.OpType.Add))
    out = m3d.Manifold.batch_boolean(shapes, m3d.OpType.Add)
    return _part(name, out, cups=len(stones), petals=len([k for k in groups if k != "centre"]),
                 stone_mm=min(stones[0]["size_mm"]), cup_wall=F["cup_wall"],
                 source="W1's star flowers; CONV §4 melee cups 0.25-0.35")


# --- Lattice ---------------------------------------------------------------------------------------------------

def lattice_panel(outline, pattern: str = "diamond", cell: float = 2.0, wire_d: float = GAUGE["infill"],
                  frame_d: float = GAUGE["outline"], name: str = "lattice_panel") -> Part:
    """Openwork: lattice.PATTERNS curves (diamond, grid, hex, flower_of_life, scales, hatch) of Ø`wire_d` clipped
    to a closed XY outline, in an outline-gauge frame; every opening ≥ 0.5 (castability.hole_min). Built as a
    graph: each bar once (neighbouring cells share edges; coincident wires do not fuse), a solder bead 1.2 × the
    wire at every node, so bars meet in crossing surfaces, and every bar run into the frame."""
    import lattice as LT
    from shapely.geometry import LineString, Polygon
    O = _pts(outline)[:, :2]
    poly = Polygon(O)
    lo, hi = np.array(poly.bounds[:2]), np.array(poly.bounds[2:])
    if cell - wire_d < 0.5:
        raise ValueError("lattice openings under 0.5 mm do not cast open")
    curves, _ = LT.PATTERNS[pattern](lo, hi, cell)
    clip = poly.buffer(-frame_d / 2)
    inside = clip.buffer(-1e-3)
    key = lambda p: (round(float(p[0]), 4), round(float(p[1]), 4))  # noqa: E731
    from shapely.geometry import Point
    from shapely.ops import unary_union
    lines = []
    for q in curves:
        q = np.atleast_2d(np.asarray(q, float))
        if q.shape[0] >= 2:
            lines.append(LineString(q[:, :2]).simplify(1e-4))   # collinear samples → one bar
    # noded linework: every bar split at every shared point and crossing, so a bar shared by two cells exists once
    net = unary_union(lines).intersection(clip)
    edges, nodes, deg = {}, {}, {}
    for g in getattr(net, "geoms", [net]):
        if g.is_empty or g.geom_type != "LineString":
            continue
        c = np.asarray(g.coords)
        for p0, p1 in zip(c[:-1], c[1:]):
            if np.linalg.norm(p1 - p0) < 1e-6:
                continue
            k = tuple(sorted((key(p0), key(p1))))
            if k in edges:
                continue
            edges[k] = [p0.copy(), p1.copy()]
            for p in (p0, p1):
                nodes[key(p)] = p
                deg[key(p)] = deg.get(key(p), 0) + 1
    for e in edges.values():   # a bar ending on the clip line runs on into the frame
        for i, j in ((0, 1), (1, 0)):
            if not inside.contains(Point(e[i])):
                d = e[i] - e[j]
                e[i] = e[i] + d / np.linalg.norm(d) * frame_d / 2
    edges = {k: v for k, v in edges.items() if np.linalg.norm(v[1] - v[0]) >= 2 * wire_d}
    shapes = [frame_wire(np.c_[O, np.zeros(len(O))], frame_d).shape]
    for p0, p1 in edges.values():
        v = np.r_[p1 - p0, 0.0]
        L = float(np.linalg.norm(v))
        shapes.append(cq.Solid.makeCylinder(wire_d / 2, L, _vec(np.r_[p0, 0.0]), _vec(v / L)))
    inner = [p for k, p in nodes.items() if inside.contains(Point(p)) and deg.get(k, 0) >= 2]
    shapes += [_ball(0.6 * wire_d, np.r_[p, 0.0]) for p in inner]
    u, dropped = _attached(_union(shapes), name)
    return _part(name, u, pattern=pattern, cell=cell, wire_d=wire_d, frame_d=frame_d,
                 wires=len(edges), nodes=len(inner), fragments_dropped=dropped)


# --- Engraving -------------------------------------------------------------------------------------------------

def engrave(solid, curves, normal=(0, 0, 1), width: float = 0.30, depth: float = 0.25, clear: float = 0.1,
            name: str = "engraved"):
    """Cut V grooves (a graver's section: `width` at the surface, `depth` deep, aspect ≤ 1) along curves lying on
    a face whose outward normal is `normal`; the cutter rises `clear` above the curve so it clears the surface.
    Returns a Part with the cut solid."""
    w0, w1 = GAUGE["engrave_width"]
    d0, d1 = GAUGE["engrave_depth"]
    asked = (width, depth)
    width = float(np.clip(width, w0, w1))
    depth = float(np.clip(depth, d0, min(d1, width)))
    note = None if (width, depth) == asked else (f'engraving asked {asked[0]:g} x {asked[1]:g} mm (width {asked[0]:g}, '
                                                 f'depth {asked[1]:g}), cut {width:g} x {depth:g}: graver limits')
    n = np.asarray(normal, float) / np.linalg.norm(normal)
    if isinstance(solid, Part):
        solid = solid.shape
    out = solid
    cutters = failed = 0
    for c in curves:
        P = resample(c, 0.1)
        spine = _spline(P, False)
        t = np.asarray(spine.tangentAt(0).toTuple())
        b = np.cross(t, n)
        b /= np.linalg.norm(b)
        p0 = np.asarray(spine.positionAt(0).toTuple())
        # the V's flanks pass through (±width/2, 0): extend them to the clearance height
        k = (depth + clear) / depth
        tri = [p0 - depth * n, p0 - depth * n + k * (b * width / 2 + depth * n),
               p0 - depth * n + k * (-b * width / 2 + depth * n)]
        prof = cq.Wire.makePolygon([_vec(p) for p in tri], close=True)
        try:   # an auxiliary spine (the curve lifted along the face normal) keeps the V upright along the curve
            cut = cq.Solid.sweep(prof, [], spine, makeSolid=True, mode=_spline(P + n, False))
        except Exception:   # a curl tighter than the cutter's half-width: reported, never a broken cut
            failed += 1
            continue
        out = out.cut(cut)
        cutters += 1
    return _part(name, _solid(out.clean()), width=width, depth=depth, strokes=cutters, strokes_refused=failed,
                 **({'note': note} if note else {}))


# --- Textures (on the tessellation) -------------------------------------------------------------------------------

def to_mesh(shape, chord: float = 0.005, angle_deg: float = 5.0) -> trimesh.Trimesh:
    """A closed triangle mesh of an OCC shape at the export chord (FULL_CAD: chord ≤ 0.005 mm)."""
    if isinstance(shape, Part):
        shape = shape.shape
    v, f = shape.tessellate(chord, math.radians(angle_deg))
    m = trimesh.Trimesh(np.array([p.toTuple() for p in v]), np.array(f), process=False)
    # OCC meshes each face on its own: the seam vertices agree only to ~1e-9, so merge them at 1e-8 mm (coarser
    # merging collapses the finest triangles of a tight sweep and opens it)
    m.merge_vertices(digits_vertex=8)
    m.update_faces(m.nondegenerate_faces())
    m.remove_unreferenced_vertices()
    if m.volume < 0:
        m.invert()
    if not m.is_watertight:   # a pinhole left where OCC's face meshes meet: filled exactly first
        f = m.copy()
        trimesh.repair.fill_holes(f)
        if f.is_watertight and abs(f.volume / m.volume - 1) < 1e-4:
            f.metadata["holes_filled"] = True
            return f
    if not m.is_watertight:   # a near-tangent contact in a fused panel (two scroll tubes crossing at a shallow
        # angle) tessellates as non-manifold edges: the project's watertight repair closes it (volume kept)
        import repair as RP
        r, _ = RP.repair(m, floor=False, max_faces=max(500_000, len(m.faces)))
        if r.is_watertight and abs(r.volume / m.volume - 1) < 0.01:
            r.metadata["repaired"] = True
            return r
    return m


def textured_mesh(mesh, layers, ring: bool = True, **kw):
    """Textures (hammered, florentine, rigato, bark, diamond-cut, scale, fur; engraving grooves and scrolls) are a
    surface layer on the exact form: engine/texture.py on its tessellation (castable, bore exact). Returns
    (mesh, report)."""
    import texture as TX
    if not isinstance(mesh, trimesh.Trimesh):
        mesh = to_mesh(mesh)
    return TX.apply_layers(mesh, layers, ring=ring, **kw)


# --- Butterfly: plate-walled wings (H3) ---------------------------------------------------------------------------
#
# A designer's butterfly head is not a wire outline: each wing is a PLATE WALL, an outline strip standing on edge
# (0.8-1.0 thick, a few mm tall, like a bezel wall bent to the wing's outline), the pavé wings wider to carry their
# stones (stone + 2 × the 0.40 pavé plate floor), a slim body between the wing roots, and the whole bent round the
# finger. The band's two ends rise into two diagonally opposite wings (a bypass), so no band crosses under it.

BUTTERFLY = {
    "wall": 0.9,            # a plain wing's wall (0.8-1.0; a bezel wall stood on its edge)
    "pave_plate": 0.40,     # metal each side of a pavé stone's girdle (E2: pavé plate floor 0.40)
    "pave_drop": 0.35,      # a pavé wall stands this much lower than a plain one: its stones bring it level
    "body_w": 1.4,          # the body between the wing roots
    "root_clear": 1.4,      # no stone within this arc length of a wing's root (where the wings meet the body)
    "pitch_gap": 0.12,      # pavé pitch = stone + this (CONV §3: pitch ≥ 1.05 × the stone)
    "girdle_below_top": 0.06,  # a pavé stone's girdle centre under the wall top (the crown stands proud)
    "pave_min_mm": 0.8,     # the smallest pavé stone the head steps down to, to carry the reading's count
    "pave_max_mm": 3.0,     # the largest calibrated melee (seats.MELEE_MM): a larger read size steps down from here
    "base_above_finger": 0.6,  # the wall's foot over the finger (inside the band's 1.0, so the band ends fuse)
    "refine_mm": 0.25,      # edge length before bending: sagitta 0.25² / (8 R) < 0.001 mm on a ring
    "half_span": 5.6,       # H3: the butterfly ~0.6 of the ring's outside across (7.5 spanned the whole top)
    "wall_h_max": 2.2,      # a wing's wall stands at most this tall (2.8 read as a slab; the photo ~2 × the wall)
    "open_k": 0.85,         # the band stops this many half spans (as arc) from the top, under the wings: the wings
    #                         spread over it and its ends rise into them (1.15 left a keyhole under a tilted butterfly)
    "tilt_deg": 25.0,       # in a ring the butterfly sits into the band at this angle about the band's direction
    #                         (H3: flat read as lying down, 50° as a pendant on a stem; the photo's sits at ~20-30°)
}
POSE_TILT = {"lies": 0.0, "tilted": 25.0, "upright": 50.0}   # the photo-vs-CAD judge's motif_pose → tilt_deg
# a wing per (side, which): root on the body, axis angle from +X (deg), length and width as fractions of the
# butterfly's half span; the -X side mirrors these
WINGS = {
    "fore": {"root": (0.35, 0.6), "angle": 38.0, "length": 1.07, "width": 0.80},
    "hind": {"root": (0.35, -0.5), "angle": -50.0, "length": 0.85, "width": 0.68},
}
# widths: a pavé wall (stone + 0.8) in a narrower wing left a 1 x 1.75 opening that read as an empty seat, not
# openwork (H3's render gate); the photo's loops are open hearts and teardrops


def wing_loop(length_mm: float, width: float, angle_deg: float = 0.0, root=(0.0, 0.0), n: int = 160) -> np.ndarray:
    """A wing's centre line: a closed teardrop from its root (a point where the wings meet the body) out along
    `angle_deg`, `length_mm` long, `width` at its widest (two thirds of the way out), round at the tip. (n, 2)."""
    t = np.linspace(0.0, 2 * np.pi, n, endpoint=False)
    s = (1 - np.cos(t)) / 2
    across = np.sin(t) * np.sin(t / 2)
    across = across / np.abs(across).max() * width / 2
    a = math.radians(angle_deg)
    u, v = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
    return np.asarray(root, float) + np.outer(length_mm * s, u) + np.outer(across, v)


def _loop_resample(xy: np.ndarray, step: float) -> np.ndarray:
    seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[xy, xy[:1]], axis=0), axis=1))]
    n = max(16, int(seg[-1] / step))
    u = np.linspace(0, seg[-1], n, endpoint=False)
    return np.c_[np.interp(u, seg, np.r_[xy[:, 0], xy[:1, 0]]), np.interp(u, seg, np.r_[xy[:, 1], xy[:1, 1]])]


def _wall(xy: np.ndarray, t: float, h: float):
    """A plate wall: the closed centre line offset ±t/2 (round joins) and extruded h (manifold3d)."""
    import manifold3d as m3d
    cs = m3d.CrossSection([xy[::-1] if _signed_area(xy) < 0 else xy])
    ring = cs.offset(t / 2, m3d.JoinType.Round, 2.0, 96) - cs.offset(-t / 2, m3d.JoinType.Round, 2.0, 96)
    return m3d.Manifold.extrude(ring, h)


def _signed_area(xy: np.ndarray) -> float:
    x, y = xy[:, 0], xy[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def pave_on_loop(xy: np.ndarray, stone_d: float, z: float, root_clear: float = BUTTERFLY["root_clear"],
                 gap: float = BUTTERFLY["pitch_gap"], clear=None, most: int | None = None) -> np.ndarray:
    """Stones evenly round a closed loop that starts and ends at its root (xy[0]), leaving `root_clear` of arc free
    at each end (where the wing meets the body), and more where clear(xy) < 0 (a stone there would cut into the body:
    H3's 100 % crop): (n, 3) girdle centres at height z, pitch ≥ stone + gap."""
    seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[xy, xy[:1]], axis=0), axis=1))]
    L = seg[-1]
    a0 = a1 = root_clear
    if clear is not None:
        ok = np.asarray(clear(xy)) >= 0
        n = len(xy)
        i = next((k for k in range(n) if ok[k]), 0)                      # from the root forward
        j = next((k for k in range(n - 1, -1, -1) if ok[k]), n - 1)      # and back from the root
        a0, a1 = max(a0, seg[i]), max(a1, L - seg[j])
    avail = L - a0 - a1
    pitch = stone_d + gap
    n = min(int(avail // pitch) + 1, most if most is not None else 10 ** 6)
    if n < 1:
        return np.zeros((0, 3))
    pitch = avail / max(n - 1, 1) if n > 1 else 0.0   # spread evenly over the free arc (one size, one pitch)
    pitch = max(pitch, stone_d + gap)
    s = a0 + (avail - pitch * (n - 1)) / 2 + pitch * np.arange(n)
    x = np.interp(s, seg, np.r_[xy[:, 0], xy[:1, 0]])
    y = np.interp(s, seg, np.r_[xy[:, 1], xy[:1, 1]])
    return np.c_[x, y, np.full(n, z)]


PAVE_WINGS = ("+fore", "+hind")  # one side's two wings carry the stones (H3: "one wing outlined with micro-pave")


def _butterfly_body(half_span: float) -> tuple[float, float]:
    """The body's axis along y (its end spheres' centres)."""
    return -0.45 * half_span, 0.48 * half_span


def butterfly_loops(half_span: float) -> dict[str, np.ndarray]:
    """The four wings' centre lines, flat: {"+fore": (n, 2), ...}, each from its root, counter-clockwise."""
    loops = {}
    for side in (1, -1):
        for which, w in WINGS.items():
            xy = wing_loop(w["length"] * half_span, w["width"] * half_span, w["angle"], (w["root"][0], w["root"][1]))
            xy = _loop_resample(xy * [side, 1], 0.12)
            if side < 0:
                xy = np.r_[xy[:1], xy[1:][::-1]]
            loops[f"{'+' if side > 0 else '-'}{which}"] = xy
    return loops


def wing_pave(xy: np.ndarray, half_span: float, stone_d: float, z: float, most: int | None = None) -> np.ndarray:
    """The stones along one wing's wall top, clear of the body (at most `most`, spread over the same run)."""
    y0, y1 = _butterfly_body(half_span)
    by, bh = (y0 + y1) / 2, (y1 - y0) / 2

    def clear(q):
        return (np.hypot(q[:, 0], np.maximum(0, np.abs(q[:, 1] - by) - bh)) - BUTTERFLY["body_w"] / 2 * 1.15
                - stone_d / 2 - 0.1)
    return pave_on_loop(xy, stone_d, z, clear=clear, most=most)


def butterfly_pave(count: int, stone_d: float, half_span: float = BUTTERFLY["half_span"],
                   wings=PAVE_WINGS) -> tuple[float, dict[str, int], np.ndarray]:
    """The melee size that carries `count` stones on the pave wings, stepping down from `stone_d` to pave_min_mm (the
    count is what the photo shows), how many each wing carries, and the stones' flat (x, y): fewer than `count` when
    even the smallest do not fit."""
    if not (math.isfinite(stone_d) and stone_d > 0):
        raise PlanGap(f"butterfly pave: a stone of {stone_d} mm")
    if count < 0:
        raise PlanGap(f"butterfly pave: a count of {count} stones")
    loops = butterfly_loops(half_span)
    stone_d = min(stone_d, BUTTERFLY["pave_max_mm"])
    while True:
        share = {w: len(wing_pave(loops[w], half_span, stone_d, 0.0)) for w in wings}
        if sum(share.values()) >= count or stone_d - 0.025 < BUTTERFLY["pave_min_mm"] - 1e-9:
            break
        stone_d = round(stone_d - 0.025, 3)
    while sum(share.values()) > count:
        share[max(share, key=share.get)] -= 1
    pts = [wing_pave(loops[w], half_span, stone_d, 0.0, n)[:, :2] for w, n in share.items() if n]
    return stone_d, share, np.vstack(pts) if pts else np.zeros((0, 2))


def butterfly(half_span: float = BUTTERFLY["half_span"], wall_h: float = BUTTERFLY["wall_h_max"],
              wall_t: float = BUTTERFLY["wall"], stone_d: float = 1.0,
              pave: dict[str, int] | None = None, bend_r: float | None = None, tilt_deg: float = 0.0,
              name: str = "butterfly"):
    """A butterfly of plate-walled wings in its own frame (x across the wings, y along the body, z up from the
    walls' foot): four teardrop wings rooted on a slim body, the `pave` wings ({"+fore": stones, ...}; default: as
    many as the PAVE_WINGS hold) wider and carrying stones on their wall tops. bend_r: the foot's radius round the finger (x → angle x / bend_r about the
    Y axis, z → radius): the ring frame, head on +Z. tilt_deg (with bend_r): the butterfly stands up instead of
    bending, turned about the band's direction (X) on its hindmost point by this angle, so its fore wings rise over
    the band and its hind wings sit on it (H3: "an UPRIGHT butterfly"). Returns (Part with a manifold3d shape,
    stones: list of dicts with position / direction in the same frame, wing loops: {key: (n, 2)} flat)."""
    import manifold3d as m3d
    if wall_t < 0.8 - 1e-9:
        raise ValueError(f"a plate wall under 0.8 ({wall_t}) is a wire, not a wall")
    t_pave = stone_d + 2 * BUTTERFLY["pave_plate"]
    loops, solids, flat_stones = {}, [], []
    pave = dict.fromkeys(PAVE_WINGS) if pave is None else pave
    y0, y1 = _butterfly_body(half_span)
    for key, xy in butterfly_loops(half_span).items():
        loops[key] = xy
        if key in pave:
            h = wall_h - BUTTERFLY["pave_drop"]
            solids.append(_wall(xy, t_pave, h))
            flat_stones += [(p, key) for p in wing_pave(xy, half_span, stone_d, h - BUTTERFLY["girdle_below_top"],
                                                             pave[key])]
        else:
            solids.append(_wall(xy, wall_t, wall_h))
    # the body: a slim rounded slab along y between the roots, its head end fuller
    bw = BUTTERFLY["body_w"] / 2
    body = m3d.Manifold.batch_hull([m3d.Manifold.sphere(r, 48).translate([0, y, z])
                                    for y, z, r in ((y0, bw, bw * 0.8), (y1, bw, bw * 1.15),
                                                    (y0, wall_h - bw * 0.6, bw * 0.8), (y1, wall_h - bw * 0.4, bw * 1.15))])
    solids.append(body.trim_by_plane([0, 0, 1], 0.0))
    shape = m3d.Manifold.batch_boolean(solids, m3d.OpType.Add)
    stones = []
    # the pivot is the hindmost wall's outer face, not its centre line: pivoting on the line dipped half the wall
    # (0.9) below the foot when stood up, into the finger's clearance
    y_pivot = float(min(v[:, 1].min() for v in loops.values())) - max(t_pave, wall_t) / 2
    y_top = float(max(v[:, 1].max() for v in loops.values()))
    # stood up, its footprint centred over the band's centre line
    y_shift = -(y_top - y_pivot) * math.cos(math.radians(tilt_deg)) / 2 - y_pivot if tilt_deg else 0.0
    place = butterfly_placer(bend_r, tilt_deg, y_pivot, y_shift)
    if bend_r and not tilt_deg:
        shape = bend(shape.refine_to_length(BUTTERFLY["refine_mm"]), bend_r)
    elif bend_r:
        shape = shape.warp_batch(lambda v: place(np.asarray(v))[0])
    for p, key in flat_stones:
        q, n = place(p) if bend_r else (p, np.array([0.0, 0.0, 1.0]))
        stones.append({"shape": "round", "size_mm": [stone_d], "position": [float(v) for v in q],
                       "direction": [float(v) for v in n], "setting": "pave", "part": name, "wing": key})
    meta = {"half_span": half_span, "wall_h": wall_h, "wall_t": wall_t, "pave_wall_t": round(t_pave, 3),
            "pave": list(pave), "stones": len(stones), "bend_r": bend_r, "tilt_deg": tilt_deg, "y_pivot": y_pivot,
            "y_shift": y_shift,
            "loops_mm": {k: round(float(np.sum(np.linalg.norm(np.diff(np.r_[v, v[:1]], axis=0), axis=1))), 2)
                         for k, v in loops.items()},
            "source": "plate-walled wings: H3 photo (judge 2026-10-27), wall 0.8-1.0 as a bezel wall (CONV §3), "
                      "pavé plate 0.40 (track E bar E2)"}
    return _part(name, shape, **meta), stones, loops


def butterfly_placer(R: float | None, tilt_deg: float, y_pivot: float, y_shift: float = 0.0):
    """The butterfly's flat frame → the ring frame: bent round the finger on a foot of radius R (tilt 0), or turned
    up about X by tilt_deg on the line y = y_pivot, z = 0 and set on the ring's top at radius R. Returns place(P) →
    (points, normals) for one point or an (n, 3) array."""
    a = math.radians(tilt_deg)

    def place(P):
        P = np.asarray(P, float)
        one = P.ndim == 1
        P = np.atleast_2d(P)
        if not tilt_deg:
            q = [bend_point(p, R) for p in P]
            Q, N = np.array([x[0] for x in q]), np.array([x[1] for x in q])
        else:
            dy = P[:, 1] - y_pivot
            Q = np.c_[P[:, 0], y_pivot + y_shift + dy * math.cos(a) - P[:, 2] * math.sin(a),
                      R + dy * math.sin(a) + P[:, 2] * math.cos(a)]
            N = np.tile([0.0, -math.sin(a), math.cos(a)], (len(P), 1))
        return (Q[0], N[0]) if one else (Q, N)
    return place


def bend_point(p, R: float):
    """(x, y, z) of the flat frame → the ring frame (finger Y, head +Z) on a foot of radius R; and the radial
    direction there."""
    a = p[0] / R
    r = R + p[2]
    return np.array([r * math.sin(a), p[1], r * math.cos(a)]), np.array([math.sin(a), 0.0, math.cos(a)])


def bend(shape, R: float):
    """A manifold3d solid of the flat frame bent round the finger (x → angle x / R about Y, z → radius R + z)."""
    def f(v):
        a = v[:, 0] / R
        r = R + v[:, 2]
        return np.c_[r * np.sin(a), v[:, 1], r * np.cos(a)]
    return shape.warp_batch(lambda v: f(np.asarray(v)))


def butterfly_open_deg(id_mm: float, half_span: float = BUTTERFLY["half_span"]) -> float:
    """Where the band stops on each side of a butterfly head (degrees from the top): just past the wing tips, so
    each end visibly curves up into its wing and the two pass each other (a bypass, H3)."""
    R = id_mm / 2 + BUTTERFLY["base_above_finger"]
    return round(math.degrees(BUTTERFLY["open_k"] * half_span / R), 2)


def band_riser(P: np.ndarray, w: float, t: float, profile: str = "d", edge: float = 0.1):
    """The band carried on past its end along P (the section's centre line, ring frame), as a manifold3d tube: the
    shank library's own section (cad.shanks._profile_points, sampled every 0.05; its inner edge on the line
    P - t/2 radially), set at the band's end exactly as the band's sweep sets it (cad.shanks._frames), carried
    along P on rotation-minimising frames every 0.1 and capped. No step at the band's end (a round riser, then a
    rounded rectangle, left the end face proud: H3 rounds 3 and 4); built as a mesh because OCC tessellated swept
    risers of the new 3°-facet D section into 0.9-1.7 M slivers (a crumpled joint on H3's sheet)."""
    import manifold3d as m3d

    from cad import shanks as SH
    from cad.plan import SHANK_TO_RING
    P = resample(P, 0.1)
    rad = P * [1, 0, 1]
    rad /= np.linalg.norm(rad, axis=1, keepdims=True)
    inner = P - rad * t / 2
    L = np.c_[inner[:, 0], inner[:, 2], -inner[:, 1]]          # ring → the shank library's frame (finger Z, head +Y)
    _, r0, _ = SH._frames(L)
    T, N, B = frames(L, up=r0[0])                              # N starts radial, B = T x N along the finger
    poly, _ = SH._profile_points(w, t, profile, edge)
    Q = resample(np.c_[np.asarray(poly, float), np.zeros(len(poly))], 0.05, closed=True)[:, :2]
    k, n = len(Q), len(L)
    V = (L[:, None, :] + N[:, None, :] * Q[None, :, 0:1] + B[:, None, :] * Q[None, :, 1:2]).reshape(-1, 3)
    faces = []
    for i in range(n - 1):
        for j in range(k):
            a, b, c, d = i * k + j, i * k + (j + 1) % k, (i + 1) * k + j, (i + 1) * k + (j + 1) % k
            faces += [(a, c, b), (b, c, d)]
    c0, c1 = len(V), len(V) + 1
    V = np.vstack([V, L[0] + N[0] * Q[:, 0].mean() + B[0] * Q[:, 1].mean(),
                   L[-1] + N[-1] * Q[:, 0].mean() + B[-1] * Q[:, 1].mean()])
    faces += [(c0, (j + 1) % k, j) for j in range(k)] + [(c1, (n - 1) * k + j, (n - 1) * k + (j + 1) % k) for j in range(k)]
    F = np.asarray(faces, np.int64)
    V = (np.c_[V, np.ones(len(V))] @ SHANK_TO_RING.T)[:, :3]
    tm = trimesh.Trimesh(V, F, process=False)
    trimesh.repair.fix_winding(tm)       # the caps' fans wound to agree with the tube's quads
    if tm.volume < 0:
        tm.invert()
    out = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(tm.vertices, np.float32),
                                tri_verts=np.asarray(tm.faces, np.uint32)))
    if out.status().name != "NoError" or out.volume() <= 0:
        raise ValueError(f"band_riser: not a solid ({out.status()})")
    return out


def run_end_beads(stones: list) -> list:
    """The two beads beyond each end of a pavé run (one run per wing): the shared-bead pair the plan's seat_stones
    puts between neighbours, placed for a virtual neighbour one pitch past the end stone, so the end stone is held
    by four beads like the rest (its outer side was bare: H3's 100 % crop). cad.plan's bead geometry and lift."""
    import cadquery as cq

    import seats
    from cad import plan as PL
    out = []
    runs = {}
    for s_ in stones:
        runs.setdefault(s_.get("wing"), []).append(s_)
    allP = np.array([s_["position"] for s_ in stones], float)
    for wing, run in runs.items():
        if len(run) < 2:
            continue
        P = np.array([s_["position"] for s_ in run], float)
        Nn = np.array([s_["direction"] for s_ in run], float)
        others = allP[[s_.get("wing") != wing for s_ in stones]]
        for i, j in ((0, 1), (len(run) - 1, len(run) - 2)):
            dm = min(run[i]["size_mm"])
            # another run's stone within bead reach: seat_stones already shares beads between the two (more here
            # crowded the corner where the two runs meet beside the body: H3's final crop)
            if len(others) and np.linalg.norm(others - P[i], axis=1).min() < dm + PL.BEAD_REACH_MM:
                continue
            bd = seats.bead_diameter(dm)
            v = P[i] - P[j]
            mid = P[i] + v / 2                       # half a pitch past the end stone
            n = Nn[i] / np.linalg.norm(Nn[i])
            side = np.cross(n, v)
            side /= np.linalg.norm(side)
            off = 0.5 * np.sqrt(max((dm / 2 + bd / 2) ** 2 - (np.linalg.norm(v) / 2) ** 2, 0.0))
            for sgn in (1, -1):
                M = PL.stone_frame(mid + sgn * (off + 0.05) * side, n)
                # a short stem: near a wing's root the wall under the end bead is shallow (a 1.2 stem poked out)
                bead = cq.Workplane("XY").sphere(bd / 2).union(cq.Workplane("XY").circle(0.6 * bd / 2).extrude(-0.6))
                out.append(PL._moved(bead.translate((0, 0, PL.BEAD_LIFT * dm)), M))
    return out


def butterfly_head(d: dict, e: dict):
    """The plan's butterfly (template ornament.butterfly): the wings bent round the finger at the intent's height,
    their pavé replacing the sketch's stones, and the band's two ends (it stops at head_open_deg each side) rising
    into two diagonally opposite wings, so it reads as a bypass. Returns (Part, stones as intent dicts)."""
    p = e.get("params") or {}
    sh = next(x for x in d["elements"] if x["name"] == "shank")
    from cad.plan import _head_end, band_section
    path = _head_end(sh["path"], sh["params"])   # the band's section as the plan sweeps it (smoothed, head end)
    th = np.asarray(path["theta"], float)
    r0 = d["id_mm"] / 2
    R = r0 + BUTTERFLY["base_above_finger"]
    top = float(p.get("top_above_finger") or 3.4)
    half = float(p.get("half_span") or BUTTERFLY["half_span"])
    st = [s for s in d.get("stones", []) if s.get("part") == e["name"]]
    stone_d = float(np.median([min(s["size_mm"]) for s in st])) if st else 1.0
    wall_h = min(top - BUTTERFLY["base_above_finger"], BUTTERFLY["wall_h_max"])
    tilt = float(p.get("tilt_deg", BUTTERFLY["tilt_deg"]))
    stone_d, share, _ = butterfly_pave(len(st), stone_d, half, tuple(p.get("pave_wings") or PAVE_WINGS))
    part, stones, loops = butterfly(half, wall_h, stone_d=stone_d, pave=share, bend_r=R, tilt_deg=tilt, name=e["name"])
    place = butterfly_placer(R, tilt, part.meta["y_pivot"], part.meta["y_shift"])
    op = float(sh["params"].get("head_open_deg") or butterfly_open_deg(d["id_mm"], half))
    risers = []
    # the band's ends rise into two diagonally opposite wings, so they pass each other (a bypass): stood up, one
    # end into a lower wing at the front and the other on up into the upper wing behind it (both ends into the two
    # lower wings sat the butterfly on them like a pendant on a bail: H3 round 7)
    targets = ((1, "+hind"), (-1, "-fore"))
    for sgn, wing in targets:
        a_end = math.radians(op + 0.3)     # just inside the band's end (0.05 mm): same section, same tangent
        t_end = float(np.interp(op, th, path["t"]))
        y_end = float(np.interp(op, th, path["y"])) * (-1 if sgn < 0 and path.get("mirror") == "anti" else 1)
        r_end = float(np.interp(op, th, path["r_in"])) + t_end / 2
        A = np.array([sgn * r_end * math.sin(a_end), y_end, r_end * math.cos(a_end)])
        xy = loops[wing]
        W, _ = place(np.c_[xy, np.full(len(xy), 0.45 * wall_h)])
        B = W[int(np.argmin(np.linalg.norm(W - A, axis=1)))]   # the wing's nearest point, half way up its wall
        tA = np.array([-sgn * math.cos(a_end), 0.0, math.sin(a_end)])   # along the band, toward the top
        L = float(np.linalg.norm(B - A))
        tB = (B - A) / L
        s = np.linspace(0, 1, 24)[:, None]
        h00, h10, h01, h11 = 2 * s**3 - 3 * s**2 + 1, s**3 - 2 * s**2 + s, -2 * s**3 + 3 * s**2, s**3 - s**2
        P = h00 * A + h10 * L * tA + h01 * B + h11 * L * tB
        w_end = float(np.interp(op, th, path["w"]))
        prof = band_section(sh["params"].get("profile"))
        risers.append(band_riser(P, w_end, t_end, prof, float(sh["params"].get("edge_round") or 0.12)))
    import seats
    import manifold3d as m3d
    shape = m3d.Manifold.batch_boolean([part.shape] + [r if isinstance(r, m3d.Manifold) else
                                                       seats.cq_to_manifold(r, 0.005, math.radians(5)) for r in risers],
                                       m3d.OpType.Add)
    out = _part(e["name"], shape, **dict(part.meta, open_deg=op, risers=[w for _, w in targets]))
    out.retainers = run_end_beads(stones)
    try:
        out.role = "ornament"
    except Exception:  # pragma: no cover
        pass
    return out, stones
