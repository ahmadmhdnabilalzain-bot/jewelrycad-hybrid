"""Earrings: attach the right finding to a repaired mesh and make the pair.

Designer rules: the cast STL is the drop only; hooks, lever-backs, posts, backs and jump rings are bought
(earring122, CONVENTIONS §1, cast_vs_bought.csv CVB-09..11). A drop gets a cast top eye (122: ID 1.6 / wire 0.8;
KOCANLı: flat loop in the piece plane). A stud gets a cast boss with a blind hole for the bought post (Ø0.80,
0.95 at 21k, 1.0 at 22k), on metal or on a bridge bar (cad.earring_post). A hoop stays cast metal: it is opened at the
top for the lobe, and a bought curved ear wire closes it (soldered in one end, tucked into the other). Pairs are
mirrored about the YZ plane (designer sets ship mirrored pairs: 50/51, EE, 20 heads) unless the piece is its own mirror
image; lettering is never mirrored. Both are laid flat side by side, and each earring must be one casting.

    e = make_earring(mesh, finding="french_hook", karat=21)
    e.layout   # [('left', manifold), ('right', manifold)] cast parts, laid out flat
"""

from __future__ import annotations

from dataclasses import dataclass, field

import manifold3d as m3d
import numpy as np
from scipy import ndimage as ndi

import findings as F
import mesh_rays as MR
import pendant as P
from cad import earring_post as EP

PAIR_GAP = 3.0  # mm between the two earrings in the flat layout

MIRROR_LIMIT = 0.05      # SURFACE-20: more than this share of the relief differs from its mirror image: a handed design
HEIGHT_TOL_MM = 0.1      # own choice: front heights closer than this are the same (an AI surface is not smoother)
SCORE_STEP_MM = 0.1      # own choice: grid of the height map; its opening drops differences under 3 cells wide
RELIEF_MIN_SHARE = 0.1   # own choice: a plain face counts as if this share of it were relief (its outline still tells)
HANDED_READINGS = ("none", "polar")  # design_spec.SYMMETRY without a mirror line: the pair faces both ways

HOOP_GAP_MM = 4.5        # own choice over earring_findings.csv lobe_thickness 2.5-3.6: the lobe's room in the hoop
HOOP_SOLDER_MM = 1.0     # findings post_hole_depth: how deep the ear wire is soldered into one end
HOOP_CATCH_MM = 2.0      # own choice: how deep its other end tucks into the hoop
HOOP_SLIP_MM = 0.1       # own choice: the catch hole is this much wider than the wire
HOOP_COLLAR_MM = 0.5     # own choice: metal round both holes (the endless tubes of hoop_endless_tube are thinner)
BODY_MIN_MM3 = 1e-3      # a piece of a boolean under this is a kernel crumb, not a body


@dataclass
class Earring:
    left: m3d.Manifold
    right: m3d.Manifold
    layout: list
    findings: list  # bought findings placed for the 3DM (one set per earring)
    bought: list
    dims: dict
    notes: list = field(default_factory=list)
    repair_report: dict = field(default_factory=dict)
    shift: float = 0.0  # mm the second earring lies along X from the first

    def paired(self, man: m3d.Manifold) -> m3d.Manifold:
        """A solid in the first earring's frame (the bare form it was made from) and its twin on the second."""
        twin = man.mirror([1, 0, 0]) if self.dims["pair"] == "mirror" else man
        return man + twin.translate([self.shift, 0, 0])


def _front_height(tri: np.ndarray) -> np.ndarray:
    """Front (max Z) height over a SCORE_STEP_MM grid of the triangles' own box, nan beside the piece."""
    cross, xy = MR.lattice(tri, SCORE_STEP_MM)
    top = np.full(cross.n_rays, np.nan)
    np.fmax.at(top, cross.ray, cross.dist)
    return top.reshape(len(np.unique(xy[:, 0])), -1)


def mirror_score(man: m3d.Manifold) -> float:
    """How handed the piece is: the area of its front that differs from the front of its mirror image about its own
    YZ mid-plane, as a share of the relief (what stands off the main face level). 0 = its own mirror image."""
    tri = np.asarray(P.to_trimesh(man).triangles, float)
    flipped = tri[:, ::-1].copy()
    flipped[:, :, 0] = tri[:, :, 0].min() + tri[:, :, 0].max() - flipped[:, :, 0]
    own, other = _front_height(tri), _front_height(flipped)
    here, there = np.isfinite(own), np.isfinite(other)
    outline = here != there
    differs = outline | (here & there & (np.abs(np.nan_to_num(own) - np.nan_to_num(other)) > HEIGHT_TOL_MM))
    differs = ndi.binary_opening(np.pad(differs, 1), np.ones((3, 3), bool))
    levels = np.round(own[here] / HEIGHT_TOL_MM).astype(int)
    level = np.bincount(levels - levels.min()).argmax() + levels.min()
    relief = outline.sum() + (np.abs(own[here] / HEIGHT_TOL_MM - level) > 1).sum()
    return float(differs.sum() / max(relief, RELIEF_MIN_SHARE * here.sum()))


def one_casting(man: m3d.Manifold, step: str) -> m3d.Manifold:
    """`man`, or a ValueError naming the step when it is not one solid."""
    bodies = sorted((v for v in (p.volume() for p in man.decompose()) if v > BODY_MIN_MM3), reverse=True)
    if len(bodies) != 1:
        raise ValueError(f"earring {step}: {len(bodies)} bodies instead of 1, volumes "
                         f"{[round(v, 3) for v in bodies[:5]]} mm³")
    return man


# ---------------------------------------------------------------- the hoop

def _hoop_centre(man: m3d.Manifold) -> np.ndarray:
    """(x, y) of the middle of the hoop's opening, seen from the front."""
    outline = man.project()
    holes = [m3d.CrossSection([p[::-1]]) for p in outline.to_polygons()
             if m3d.CrossSection([p]).area() <= 0]
    if not holes:
        raise ValueError("earring hoop: no opening through the piece from the front: it is not a closed hoop in the "
                         "XY plane")
    x0, y0, x1, y1 = max(holes, key=lambda h: h.area()).bounds()
    if x1 - x0 < HOOP_GAP_MM:
        raise ValueError(f"earring hoop: its opening is {x1 - x0:.1f} mm wide, an ear needs {HOOP_GAP_MM}")
    return np.array([(x0 + x1) / 2, (y0 + y1) / 2])


def _on_axis(man: m3d.Manifold, centre: np.ndarray, deg: float) -> m3d.Manifold:
    """The piece with its opening's middle at the origin and the direction `deg` clockwise from the top turned to +Y."""
    return man.translate([-float(centre[0]), -float(centre[1]), 0.0]).rotate([0.0, 0.0, float(deg)])


def _section(man: m3d.Manifold, centre: np.ndarray, deg: float) -> tuple[float, float, float]:
    """(inner radius, middle radius, middle z) of the hoop's metal at `deg` clockwise from the top."""
    cut = _on_axis(man, centre, deg).rotate([0.0, -90.0, 0.0]).slice(0.0)  # (x, y, z) -> (-z, y, x)
    x0, y0, x1, y1 = cut.bounds() if not cut.is_empty() else (0.0, 0.0, 0.0, 0.0)
    cut = cut ^ m3d.CrossSection.square([x1 - x0 + 2.0, max(y1, 0.0) + 2.0]).translate([x0 - 1.0, 0.0])
    if cut.is_empty():
        raise ValueError(f"earring hoop: no metal {deg:.0f} deg from its top")
    x0, y0, x1, y1 = cut.bounds()
    return y0, (y0 + y1) / 2, -(x0 + x1) / 2


def _tube(man: m3d.Manifold, centre: np.ndarray, deg0: float, deg1: float, d: float) -> m3d.Manifold:
    """A round bar along the middle of the hoop's metal, from deg0 to deg1 clockwise from the top."""
    points = []
    for deg in np.linspace(deg0, deg1, max(4, int(abs(deg1 - deg0) / 5) + 1)):
        _, r, z = _section(man, centre, deg)
        points.append((centre[0] + r * np.sin(np.radians(deg)), centre[1] + r * np.cos(np.radians(deg)), z))
    return F.wire_path(points, d)


@dataclass(frozen=True)
class HoopClosure:
    metal: m3d.Manifold
    wire: m3d.Manifold  # bought
    bought: dict
    dims: dict


def hoop_closure(man: m3d.Manifold, karat: int = 18) -> HoopClosure:
    """The hoop opened at the top for the lobe, with a hole in each end for the bought curved ear wire: soldered at
    -X, tucked in by the wearer at +X. Each hole has HOOP_COLLAR_MM of metal round it."""
    centre, d = _hoop_centre(man), F.ear_post(karat).dims["d"]
    r_in, r, _ = _section(man, centre, 0.0)
    half = float(np.degrees(np.arcsin(min(HOOP_GAP_MM / 2 / r_in, 1.0))))
    solder, catch = (float(np.degrees(depth / r)) for depth in (HOOP_SOLDER_MM, HOOP_CATCH_MM))
    holes = [_tube(man, centre, -half - solder, -half + 1.0, d + 0.05),  # + 0.05: findings.post_seat
             _tube(man, centre, half - 1.0, half + catch, d + HOOP_SLIP_MM)]
    collar = d + HOOP_SLIP_MM + 2 * HOOP_COLLAR_MM
    collars = [_tube(man, centre, -half - solder, -half, collar), _tube(man, centre, half, half + catch, collar)]
    x0, y0, z0, x1, y1, z1 = man.bounding_box()
    far = 2 * max(x1 - x0, y1 - y0)
    side = [far * np.sin(np.radians(half)), far * np.cos(np.radians(half))]
    gap = m3d.CrossSection([[(0.0, 0.0), (side[0], side[1]), (-side[0], side[1])]]).extrude(z1 - z0 + 4 * collar)
    gap = gap.translate([float(centre[0]), float(centre[1]), z0 - 2 * collar])
    metal = one_casting(m3d.Manifold.batch_boolean([man, *collars], m3d.OpType.Add)
                        - m3d.Manifold.batch_boolean([gap, *holes], m3d.OpType.Add), "hoop opening")
    wire = _tube(man, centre, -half - solder + 0.5 * np.degrees(d / r), half + catch - np.degrees(d / r), d)
    length = float(np.radians(2 * half + solder + catch) * r)
    bought = {"item": "hoop ear wire (curved to the hoop)", "karat": karat, "qty": 1,
              "spec": f"Ø{d:.2f} × {length:.0f} mm, hard {karat}k, soldered in one end, tucks {HOOP_CATCH_MM:.0f} mm "
                      "into the other"}
    dims = {"inner_mm": round(2 * r_in, 2), "gap_mm": HOOP_GAP_MM, "wire_d": d, "catch_mm": HOOP_CATCH_MM,
            "metal_kept": round(metal.volume() / man.volume(), 3)}
    return HoopClosure(metal, wire, bought, dims)


# ---------------------------------------------------------------- the pair

def _pair_mode(pair: str, score: float, symmetry: str | None, lettered: bool, notes: list) -> str:
    """'mirror' or 'copy' for the second earring."""
    if pair not in ("auto", "mirror", "copy"):
        raise ValueError(f"earring pair: unknown mode {pair!r}")
    handed = symmetry in HANDED_READINGS or score > MIRROR_LIMIT
    if pair != "auto":
        return pair
    if lettered and handed:
        notes.append(f"pair: both earrings face the same way (mirror score {score:.2f}): the lettering is one with the "
                     "sketched body and a mirror image would reverse it")
    return "mirror" if handed and not lettered else "copy"


def _with_text(man: m3d.Manifold, text: m3d.Manifold | None, mirrored: bool) -> m3d.Manifold:
    """The earring with its raised lettering, readable: on a mirrored body it moves to the mirrored place, unreversed."""
    if text is None:
        return man
    x0, x1 = np.asarray(text.bounding_box())[[0, 3]]
    return man + (text.translate([-float(x0 + x1), 0.0, 0.0]) if mirrored else text)


def make_earring(mesh, finding: str = "french_hook", pair: str = "auto", karat: int = 18, repair: bool = True,
                 symmetry: str | None = None, lettered: bool = False, text: m3d.Manifold | None = None) -> Earring:
    """finding: 'french_hook' | 'lever_back' | 'drop_eye' (eye only, the customer adds a wire) | 'post' | 'hoop' | 'none'.
    pair: 'mirror' (left = mirror of right), 'copy' (two identical), 'auto': mirror when the reading (`symmetry`,
    DesignSpec.symmetry) or the front itself (mirror_score) has no mirror line, else a copy, which is then the same
    thing and keeps the mesh exact.
    Lettering is never reversed. text: raised letters as their own solid on the piece's front, laid on both earrings
    after the body is mirrored. lettered: the letters are part of `mesh` and cannot be told apart: auto copies."""
    if isinstance(mesh, m3d.Manifold):
        man, rep = mesh, {"path": "manifold input"}
    else:
        man, rep = P.repaired(mesh) if repair else (P.S.trimesh_to_manifold(mesh), {})
    if lettered and pair == "mirror":
        raise ValueError("earring pair: a mirrored copy would reverse the lettering in this body: pass it as `text`")
    placed, bought, notes, dims = [], [], [], {}
    score = mirror_score(man)
    mode = _pair_mode(pair, score, symmetry, lettered, notes)
    if finding in ("french_hook", "lever_back", "drop_eye"):
        ap = P.attachment_point(man)
        x, y, zm = ap["x_mid"], ap["height"], (ap["z_back"] + ap["z_front"]) / 2
        eye = F.drop_eye(karat=karat)
        man = P.attach(man, eye.manifold(), (x, y - P.EMBED, zm))
        dims["drop_eye"] = eye.dims
        if finding != "drop_eye":
            w = F.french_hook(karat) if finding == "french_hook" else F.lever_back(karat)
            # the wire's loop threads the eye: loop centre on the eye's top wire
            top = y - P.EMBED + eye.dims["id"] + eye.dims["wire"] * 1.25
            placed.append((w.name, w.manifold().translate([x, top, zm])))
            bought.append(w.bought)
            notes += w.notes
            dims[finding] = w.dims
    elif finding == "post":
        seat = EP.post_seat(man, karat)
        man = seat.metal
        placed.append(("ear post", seat.post))
        bought += seat.bought
        dims["post_seat"] = F.post_seat(karat).dims | {"at": np.round(seat.anchor, 3).tolist(),
                                                       "bearing": round(seat.bearing, 3)}
        dims["ear_post"] = F.ear_post(karat).dims
        notes += seat.report
    elif finding == "hoop":
        closed = hoop_closure(man, karat)
        man = closed.metal
        placed.append(("hoop ear wire", closed.wire))
        bought.append(closed.bought)
        dims["hoop"] = closed.dims
    elif finding != "none":
        raise ValueError(f"unknown earring finding {finding!r}")
    other = _with_text(man.mirror([1, 0, 0]) if mode == "mirror" else man, text, mode == "mirror")
    man = one_casting(_with_text(man, text, False), finding)
    other = one_casting(other, f"{finding}, second of the pair")
    bb, ob = man.bounding_box(), other.bounding_box()
    shift = (bb[3] - ob[0]) + PAIR_GAP
    right = other.translate([shift, 0, 0])
    layout = [("earring_1", man), ("earring_2", right)]
    findings_pair = placed + [(n + " (2)", (m.mirror([1, 0, 0]) if mode == "mirror" else m).translate([shift, 0, 0]))
                              for n, m in placed]
    for b in bought:
        b["qty"] = 2
    dims.update({"finding": finding, "pair": mode, "mirror_score": round(score, 4), "karat": karat,
                 "volume_mm3_each": round(man.volume(), 2), "volume_mm3": round(2 * man.volume(), 2),
                 "weight_g_pair": F.weight_g(2 * man.volume(), karat),
                 "pair_gap": round(F.min_gap(man, right, PAIR_GAP + 1), 3)})
    return Earring(man, right, layout, findings_pair, bought, dims, notes, rep, float(shift))
