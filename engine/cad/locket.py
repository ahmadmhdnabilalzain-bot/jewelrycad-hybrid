"""A locket that opens: a case (back half) and a lid (front half) hollowed from the locket outline, three hinge
knuckles on a riveted pin at the left, and a leaf slit out of the case's lip that snaps into a groove in the lid at the
right. Harden the case after any soldering and before polishing.

    it = locket.build(25.0, outline="oval", karat=18)
    it.case, it.lid     the two halves, shut            it.pin, it.bought   the bought hinge pin wire
    locket.failures(it)                                 [] when it shuts, holds, swings open and stays on its pin

Frame: the outline in XY, the front +Z, the parting plane z = 0, the hinge axis along Y. Own choices are marked."""
from __future__ import annotations

from dataclasses import dataclass

import manifold3d as m3d
import numpy as np
import trimesh

import findings as F
import seats
from bench import closures as BC
from cad import pendant_forms as PF
from joints.base import Motion, rivet
from joints.check import OVERLAP_MM3, escape_offset, overlap
import shells

FACE = PF.WALL_MIN  # front and back of the shell
RIM = 1.6           # own choice: side wall of the lid; 0.95 stays behind the catch groove
PLAY = 0.15         # own choice: fit between the halves, cast apart and fitted at the bench
LIP_T = 0.8         # own choice: the case's lip
LIP_H = 1.2         # own choice: how far the lip rises into the lid
ENGAGE = 0.2   # own choice: what the bead catches on; at least bench/closures' 0.1 after polishing
BEAD = PLAY + ENGAGE  # the snap stands this far out of the lip
# The bead stands on a leaf slit out of the lip: an unslit lip is a continuous arc and nothing in it gives. Own choices,
# held to 1.5 t d / L2 under the hardened 18k limit (bench/closures measures it): 0.6 thick, about 7.5 mm to the bead.
LEAF_L, LEAF_T, SLIT = 9.0, 0.6, 0.25
BEAD_IN = 1.2  # the bead's middle from the leaf's free end
BEAD_Z, BEAD_H, BEAD_LEN = 0.8, 0.4, 2.0  # own choices: 0.4 of lid stays under the groove to catch on the bead
BAND = 2 * (LIP_H + 0.2 + FACE)  # side band of the outline: under it the dome stands, the lip and its roof fit
PIN_D, PIN_WALL, KNUCKLES = 0.8, 0.55, 3   # own choices; FCW-073: at least three knuckles. The tube is a bore's wall: 0.5 at least
OPEN_DEG, STEP_DEG = 150.0, 2.5
DUST_MM3 = 0.01
FINE = (900, 90)  # facets round and up the dome: detail edges under the gate's 0.1 mm bar
LAY_MM = 1.0  # own choice: room between the two castings in the file, past the 0.3 clearance rule


@dataclass(frozen=True)
class Locket:
    case: m3d.Manifold
    lid: m3d.Manifold
    pin: m3d.Manifold
    sprung: m3d.Manifold  # the case with the snap pressed flat, for the swing
    pivot: tuple          # a point of the hinge axis
    closure: BC.Closure   # the snap, as bench/closures measures it
    cavity_mm3: float
    bought: tuple


def _lid_turned(it: Locket, deg: float) -> m3d.Manifold:
    x, y, z = it.pivot
    return it.lid.translate([-x, -y, -z]).rotate([0.0, -float(deg), 0.0]).translate([x, y, z])


def build(size: float, thickness: float | None = None, outline: str = "oval", karat: int = 18) -> Locket:
    t = float(thickness) if thickness is not None else round(min(max(0.28 * size, BAND + 0.6), 7.0), 2)
    if t < BAND + 0.4:
        raise ValueError(f"locket: {t} mm deep leaves no room inside, needs {BAND + 0.4:.1f}")
    P = PF._shape(outline, size, max(1.2, 0.2 * t))
    shell = PF._pillow(P, t, BAND, *FINE)
    plan = PF._cs(P)

    def inset(by: float, z0: float, z1: float) -> m3d.Manifold:
        return PF._extrude(PF._offset(plan, -by), z0, z1)

    def hollow(by: float) -> m3d.Manifold:  # the outline's own dome, FACE inside it
        return PF._pillow(PF._loop(PF._offset(plan, -by), "locket inside"), t - 2 * FACE, BAND - 2 * FACE, *FINE)

    deep = t / 2 - FACE
    inner = RIM + PLAY + LIP_T
    half0 = m3d.Manifold.cube([3 * size, 3 * size, t], True)
    cavity = (hollow(RIM) ^ half0.translate([0.0, 0.0, t / 2])) + (hollow(inner) ^ half0.translate([0.0, 0.0, -t / 2 + 0.01]))
    half = m3d.Manifold.cube([3 * size, 3 * size, t], True)
    lid = (shell - cavity) ^ half.translate([0.0, 0.0, t / 2 + PLAY / 2])
    case = (shell - cavity) ^ half.translate([0.0, 0.0, -t / 2 - PLAY / 2])

    # the lip and its snap, on the right; none near the hinge, where the lid turns over it
    xmin, _, xmax, _ = plan.bounds()
    right = m3d.Manifold.cube([3 * size, 3 * size, 3 * size]).translate([xmin + 0.3 * (xmax - xmin), -1.5 * size,
                                                                        -1.5 * size])
    ring = (inset(RIM + PLAY, -deep, LIP_H) - inset(inner, -deep - 1, LIP_H + 1)) ^ right
    lip = ring ^ half.translate([0, 0, t / 2 - 1.0])  # from 1 mm inside the case's wall up into the lid
    far = P[int(np.argmax(P[:, 0]))]

    def beside(length: float, z: float, high: float, grow: float, y: float) -> m3d.Manifold:
        band = inset(RIM + PLAY - grow, z - high / 2, z + high / 2) - inset(RIM + PLAY + 0.3, z - 1, z + 1)
        return band ^ m3d.Manifold.cube([0.4 * size, length, 4 * t], True).translate([float(far[0]), y, 0.0])

    # the leaf: free along the arc from its root to its tip; the bead near the tip
    # never centred above mid height: a heart is widest on a lobe, and above that the outline turns away
    ymid = (plan.bounds()[1] + plan.bounds()[3]) / 2
    centre_y = float(min(far[1], ymid))
    root_y, tip_y = centre_y - LEAF_L / 2, centre_y + LEAF_L / 2
    bead_y = tip_y - BEAD_IN
    zone = m3d.Manifold.cube([0.4 * size, LEAF_L, 4 * t], False).translate([float(far[0]) - 0.3 * size, root_y, -2 * t])
    thinned = (inset(RIM + PLAY + LEAF_T, -PLAY / 2, LIP_H + 1) ^ lip) ^ zone                 # behind the leaf
    if SLIT:
        low = zone ^ m3d.Manifold.cube([3 * size, 3 * size, SLIT], True).translate([0, 0, -PLAY / 2 + SLIT / 2])
        end = m3d.Manifold.cube([0.4 * size, SLIT, 4 * t], False).translate(
            [float(far[0]) - 0.3 * size, tip_y, -PLAY / 2])
        lip = lip - thinned - (low + end)
    else:
        lip = lip - thinned

    sprung = case + lip
    sprung = case + lip
    bead = beside(BEAD_LEN, BEAD_Z, BEAD_H, BEAD, bead_y)
    case = sprung + bead
    lid = lid - beside(BEAD_LEN + 0.4, BEAD_Z, BEAD_H + 0.2, BEAD + 0.1, bead_y)
    # a nail's notch under the lid's edge, to lift it
    lid = lid - m3d.Manifold.cylinder(0.4, 1.6, 1.6, 64, True).translate([float(far[0]) + 1.2, float(far[1]), 0.2])

    length = max(4.5, 0.3 * size)
    leaf_a, leaf_b, pin = F.hinge_knuckles(length, KNUCKLES, karat, pin=PIN_D, wall=PIN_WALL)
    od, hole, d_pin = leaf_a.dims["od"], leaf_a.dims["hole"], leaf_a.dims["pin"]
    left = P[int(np.argmin(P[:, 0]))]
    pivot = (float(left[0]) - od / 2 + 0.4, float(left[1]), 0.0)

    def placed(solid: m3d.Manifold) -> m3d.Manifold:
        return solid.rotate([0.0, 0.0, 90.0]).translate(list(pivot))

    bore = m3d.Manifold.cylinder(length + 2, hole / 2 + 0.01, hole / 2 + 0.01, 96, True)
    bore = bore.rotate([90.0, 0.0, 0.0]).translate(list(pivot))  # cut once, after the knuckles: no slivers
    halves = []
    for body, own, other, z in ((case, leaf_a, leaf_b, (-od / 2, -PLAY / 2)), (lid, leaf_b, leaf_a, (PLAY / 2, od / 2))):
        knuckles = own.manifold()
        webs = []
        for k in knuckles.decompose():
            bb = k.bounding_box()
            web = m3d.Manifold.cube([1.6 + od / 2 - 0.4, bb[3] - bb[0], z[1] - z[0]])
            webs.append(web.translate([pivot[0], pivot[1] + bb[0], z[0]]))
        body = m3d.Manifold.batch_boolean([body, *webs], m3d.OpType.Add)
        body = body - placed(F.knuckle_clearance_cutter(other)) + placed(knuckles) - bore
        pieces = sorted(body.decompose(), key=lambda m: m.volume(), reverse=True)
        if any(m.volume() > DUST_MM3 for m in pieces[1:]):  # never drop a knuckle that does not reach its half
            raise ValueError(f"locket: a {size:g} mm {outline} half comes apart into {len(pieces)} bodies")
        halves.append(pieces[0])
    sprung = halves[0] - (bead - lip)
    lo, hi = np.reshape(max((bead - lip).decompose(), key=lambda m: m.volume()).bounding_box(), (2, 3))

    def middle(y: float) -> float:  # x of the leaf's middle line at this y
        cs = PF._offset(plan, -(RIM + PLAY + LEAF_T / 2))
        return float((cs ^ m3d.CrossSection.square([3 * size, 0.02], True).translate([0.0, y])).bounds()[2])

    z = (-PLAY / 2 + SLIT + LIP_H) / 2
    root = (middle(root_y + 0.1), root_y + 0.1, z)
    snap = BC.Closure(
        "snap", ("case",), path=(Motion("rotate", (0.0, 1.0, 0.0), 0.0, 30.0, pivot),), holds="undercut",
        catch=(tuple(map(float, lo - [0.0, 0.2, 0.2])), tuple(map(float, hi + [0.1, 0.2, 0.2]))),
        spring=BC.Spring("case", root, (middle(tip_y - 0.2), tip_y - 0.2, z), (-1.0, 0.0, 0.0), state="hardened",
                         steps=("solder", "harden", "polish"),
                         size=(round(bead_y - root[1], 2), LEAF_T)))
    riveted = placed(rivet(length / 2, hole, d_pin))
    return Locket(halves[0], halves[1], riveted, sprung, pivot, snap, float((cavity ^ shell).volume()), (pin.bought,))


def shut(mesh: trimesh.Trimesh, dz: float) -> trimesh.Trimesh:
    """The delivered castings put back together for the pictures and the length checks: the lid, laid `dz` in front
    of the case in the file for the caster, moved home."""
    bodies = sorted(shells.split(mesh), key=lambda m: m.bounds[:, 2].sum())
    if len(bodies) != 2:
        raise ValueError(f"locket.shut: {len(bodies)} bodies, expected the case and the lid")
    case, lid = bodies
    record = mesh.metadata.get('seats') or []
    if record:                                    # a seat goes home with the half it is cut in
        at = [pose[:, 3] for _, pose in record]
        on_lid = trimesh.proximity.closest_point(lid, at)[1] < trimesh.proximity.closest_point(case, at)[1]
        record = [(spec, pose - np.outer([0, 0, dz], [0, 0, 0, 1]) if moves else pose)
                  for (spec, pose), moves in zip(record, on_lid)]
    lid.apply_translation([0.0, 0.0, -dz])
    shut_ = trimesh.util.concatenate([case, lid])
    shut_.metadata['seats'] = record
    return shut_


def closing_failures(mesh: trimesh.Trimesh, dz: float) -> list[str]:
    """The delivered file's two castings put back together (shut): the lid must meet the case and not pass into it."""
    if dz <= 0:
        return ["locket: no shut_mm (how far in +Z the lid was laid from the case), so it cannot be checked shut"]
    try:
        case, lid = (seats.trimesh_to_manifold(b) for b in shells.split(shut(mesh.copy(), dz)))
    except ValueError:
        return [f"locket: moved back {dz:.2f} mm, the lid does not shut: they are not two clean castings, they overlap"]
    if overlap(case, lid) > OVERLAP_MM3:
        return [f"locket: moved back {dz:.2f} mm, lid and case overlap by {overlap(case, lid):.2f} mm3"]
    # rim on rim: the lip reaches up into the lid, so the smallest gap between the two says nothing about it
    open_mm = _rim(lid, -1.0) - _rim(case, 1.0)
    return [] if open_mm <= PLAY + 0.05 else [f"locket: moved back {dz:.2f} mm, the lid does not shut: {open_mm:.2f} mm open"]


def _rim(half: m3d.Manifold, up: float) -> float:
    """The height of a half's rim: its widest flat face looking up (up = 1) or down (-1)."""
    m = seats.manifold_to_trimesh(half)
    flat = m.face_normals[:, 2] * up > 0.9999
    z = np.round(m.triangles_center[flat, 2], 2)
    levels, which = np.unique(z, return_inverse=True)
    return float(levels[np.bincount(which, m.area_faces[flat]).argmax()])


def failures(it: Locket) -> list[str]:
    """Everything wrong with the shut locket, its snap, its swing and its pin; [] when it works."""
    out = []
    gap = it.case.min_gap(it.lid, 1.0)
    if overlap(it.case, it.lid) > OVERLAP_MM3 or gap < PLAY - 0.05 - 1e-4:
        out.append(f"locket play: {gap:.3f} mm between the shut halves, needs {PLAY - 0.05:.2f}")
    if all(overlap(it.case, _lid_turned(it, d)) <= OVERLAP_MM3 for d in np.arange(0.5, 8.0, 0.5)):
        out.append("locket catch: nothing holds the lid shut")
    for deg in np.arange(0.0, OPEN_DEG + STEP_DEG, STEP_DEG):
        hit = overlap(it.sprung + it.pin, _lid_turned(it, float(deg)))
        if hit > OVERLAP_MM3:
            out.append(f"locket swing: the lid runs into the case at {deg:g} deg by {hit:.3f} mm3")
            break
    if it.pin.is_empty() or escape_offset(it.sprung + it.pin, it.lid, tilts=False) is not None:
        out.append("locket pin: the lid comes off its hinge")
    return out


__all__ = ["Locket", "build", "failures", "shut", "LAY_MM", "PLAY", "OPEN_DEG"]
