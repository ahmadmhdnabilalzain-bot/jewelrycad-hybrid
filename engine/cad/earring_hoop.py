"""Hoops and huggies, climbers and ear cuffs: bands bent in the XY plane round the origin, stones outward.

A hoop keeps its hoop as cast metal (SURFACE-21). It opens at the top: a hinge (findings.hinge_knuckles) carries a
bought drawn-wire post across the gap, and its end snaps into a round pocket in the other end of the hoop.

What holds it shut depends on how long the post is. Where 1.5 t d / L2 keeps it under the yield of drawn wire (a hoop of
about 18 mm outside and up), the post itself is the spring: it is pressed sideways past a nib NIB high on one wall of an
open slot and drops behind it, and is laser welded into its arm so no heat softens it. Shorter, the pocket keeps the
neck SNAP_MM narrower than the wire: nothing there gives by a measure, so no snap is declared for it.

    casting 'name'       the band, hinge leaf A, the catch
    casting 'name_arm'   hinge leaf B with its stub, to which the bought wire is soldered

Angles are measured from +X, counter-clockwise; the gap is centred on +Y."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import manifold3d as m3d
import numpy as np

import findings as F
import joints.base as J
import seats
from bench import closures as BC
from cad import earring_bodies as EB
from cad.earring_item import Item, Made, one_body, seated
from cad import earring_fit as FIT
from cad.types import PlanGap
from joints import catches as JC
from joints import rings as JR

PIN_D = 0.6          # own choice: hinge pin of a huggie; findings.hinge_knuckles keeps its hole and wall rules
PIN_WALL = 0.55      # own choice: knuckle wall; the tube is a bore's wall, 0.5 at least
KNUCKLES = 3         # FCW-073: at least three
WIRE_D = 0.8         # the hinged post: drawn wire (findings ear_post 0.80), never cast (CVB-09)
STUB_WALL = 0.55     # own choice: the arm's metal round the soldered post, a bore's wall as well
EYE_EMBED = 0.5      # a drop eye overlaps the band this much, as parts.bottom_eyes
SNAP_MM = J.MIN_ENGAGE  # the catch neck is this much narrower than the wire: finishing widens it by J.FINISH_LOSS
CATCH_WALL = 0.5     # metal round the catch pocket
NIB = 0.13           # own choice: what the sprung post catches behind; at least bench/closures' 0.1
NIB_AT, NIB_HALF = 0.55, 0.15  # the nib's crest from the seated post's middle, toward the mouth, and its half base
SWEEP = 2.6          # how far in from the seated post the slot is carried
FIT_SIZE = (2.0, 1.4, 1.4)  # the bought click catch, declared (knowledge/open_questions hoop_click_fitting): along the
                            # post, toward the ear, across
FIT_PLAY = 0.01      # its seat over it, a side
GAP_DEG = 70.0       # own choice: opening of a hoop
CUFF_GAP_DEG = 100.0 # own choice: opening of an ear cuff, to slide over the rim
LEAF_MM = 1.0        # hinge leaf beyond its own knuckles
CLEAR_MM = 0.35      # over CONVENTIONS §5: moving metal stands this far apart


@dataclass(frozen=True)
class Hinge:
    od: float
    hole: float
    width: float      # along the pin (the hoop's width)


def hinge_size(karat: int) -> Hinge:
    pin = F.karat_value(PIN_D, "flat", karat)
    hole = pin + F.RULES["hinge_hole"] - F.RULES["hinge_pin"]
    od = hole + 2 * F.karat_value(PIN_WALL, "flat", karat)
    width = math.ceil((KNUCKLES * od / 2 + (KNUCKLES - 1) * F.MIN_CLEARANCE) * 20 + 1) / 20
    return Hinge(od, hole, width)


def arc(r_in: float, r_out: float, width: float, start: float, end: float) -> m3d.Manifold:
    """A band from angle `start` to `end` (degrees), `width` along Z, centred on z = 0."""
    angles = np.radians(np.linspace(start, end, max(8, int(abs(end - start) / 2))))
    ring = [(r_out * math.cos(a), r_out * math.sin(a)) for a in angles]
    ring += [(r_in * math.cos(a), r_in * math.sin(a)) for a in angles[::-1]]
    return m3d.CrossSection([ring]).extrude(float(width)).translate([0.0, 0.0, -width / 2])


def _at(r: float, deg: float) -> np.ndarray:
    a = math.radians(deg)
    return np.array([r * math.cos(a), r * math.sin(a), 0.0])


def band_stones(r_out: float, start: float, end: float, p: dict) -> list[dict]:
    """Melee on the outer face of a band, evenly from start to end, facing out."""
    count, d = int(p.get("field_count") or 0), float(p.get("melee_mm") or 0.0)
    if not count:
        return []
    if d > float(p["width"]) - 0.4:
        raise PlanGap(f"band stones: {d} mm melee does not fit a {p['width']:.2f} mm wide band")
    step = (end - start) / count
    if math.radians(abs(step)) * r_out < d + 0.1:
        raise PlanGap(f"band stones: {count} x {d} mm do not fit along {abs(end - start):.0f}° of radius {r_out:.1f}")
    lift = seats.girdle_level("round", d)
    out = []
    for i in range(count):
        a = start + (i + 0.5) * step
        n = _at(1.0, a)
        out.append({"shape": "round", "size_mm": (d,), "position": tuple(_at(r_out + lift, a)), "direction": tuple(n),
                    "setting": "pave", "x_axis": (-n[1], n[0], 0.0)})
    return out


def _hinge_frame(at: np.ndarray, u: np.ndarray) -> list:
    """Hinge coordinates (pin along x, leaf B toward +y) -> the hoop: pin along Z at `at`, leaf B along u."""
    x = np.array([0.0, 0.0, 1.0])
    return np.column_stack([x, u, np.cross(x, u), at]).tolist()


def _leaves(h: Hinge, karat: int) -> tuple[m3d.Manifold, m3d.Manifold, dict, list]:
    """Both hinge leaves in hinge coordinates, each its knuckles, webs and a short plate, plus the bought pin."""
    a, b, pin = F.hinge_knuckles(h.width, KNUCKLES, karat, pin=PIN_D, wall=PIN_WALL)
    t = min(h.od, F.karat_value(1.0, "flat", karat))
    start = h.od / 2 + CLEAR_MM
    bore = m3d.Manifold.cylinder(3 * h.width, h.hole / 2, h.hole / 2, 96, True).rotate([0.0, 90.0, 0.0])
    halves = []
    for own, sign in ((a, -1), (b, 1)):
        knuckles = own.manifold()
        y0, y1 = sorted((sign * start, sign * (start + LEAF_MM)))
        plate = m3d.Manifold.cube([h.width, y1 - y0, t]).translate([-h.width / 2, y0, -t / 2])
        webs = []
        for k in knuckles.decompose():
            bb = k.bounding_box()
            w0, w1 = sorted((sign * (h.hole / 2 + 0.1), sign * (start + 0.1)))
            webs.append(m3d.Manifold.cube([bb[3] - bb[0], w1 - w0, t]).translate([bb[0], w0, -t / 2]))
        halves.append(m3d.Manifold.batch_boolean([plate, *webs], m3d.OpType.Add) - bore + knuckles)
    return halves[0], halves[1], pin.bought, [start, t]


def _rod(p0, p1, d: float) -> m3d.Manifold:
    ball = m3d.Manifold.sphere(d / 2, 96)  # coarser reads as facets on the cast stub
    return m3d.Manifold.batch_hull([ball.translate([float(v) for v in p0]), ball.translate([float(v) for v in p1])])


def _sleeve(p0, p1, d: float) -> m3d.Manifold:
    """A flat-ended round bar from p0 to p1, both in the hoop's plane."""
    along = p1 - p0
    length = float(np.linalg.norm(along))
    x = along / length
    y = np.array([-x[1], x[0], 0.0])
    bar = m3d.Manifold.cylinder(length, d / 2, d / 2, 96).rotate([0.0, 90.0, 0.0])
    return bar.transform(np.column_stack([x, y, [0.0, 0.0, 1.0], p0]).tolist())


def _catch(at: np.ndarray, u: np.ndarray, width: float) -> tuple[m3d.Manifold, m3d.Manifold]:
    """(the catch block at `at`, the cut in it): a round pocket along u, its neck open toward the hoop's centre."""
    r = WIRE_D / 2 + CATCH_WALL
    block = m3d.Manifold.cylinder(float(width), r, r, 96, True).translate([float(v) for v in at])
    reach = 2 * r
    pocket = _rod(at - u * reach, at + u * reach, WIRE_D + 0.02)
    side = np.cross(u, -at)
    side /= np.linalg.norm(side)
    inward = np.cross(side, u)  # square to u: a skewed frame narrows the neck
    neck = m3d.Manifold.cube([2 * reach, r + 0.2, WIRE_D - SNAP_MM], False).translate(
        [-reach, 0.0, -(WIRE_D - SNAP_MM) / 2])
    wide = WIRE_D + 0.1
    past = m3d.Manifold.cube([2 * reach, SWEEP - r, wide], False).translate([-reach, r, -wide / 2])
    frame = np.column_stack([u, inward, side, at]).tolist()
    # beyond the block the post is free of the neck, and its tip would still clip the band's end: the band is opened
    return block, pocket + neck.transform(frame) + past.transform(frame)


def _click(at: np.ndarray, u: np.ndarray) -> tuple[m3d.Manifold, m3d.Manifold, m3d.Manifold]:
    """(the block at `at`, the cut in it, the bought catch) for a post too short to spring: a seat open toward the
    hoop's centre holds the catch on five sides, and the post has its own way through the wall it enters by."""
    side = np.cross(u, -at)
    side /= np.linalg.norm(side)
    inward = np.cross(side, u)
    frame = np.column_stack([u, inward, side, at]).tolist()
    half = np.array(FIT_SIZE) / 2
    wide = half + FIT_PLAY

    def box(low, high):
        return m3d.Manifold.cube([float(v) for v in np.subtract(high, low)]).translate([float(v) for v in low])

    block = box((-half[0] - CATCH_WALL, -half[1] - CATCH_WALL, -half[2] - CATCH_WALL - 0.05),
                (half[0] + CATCH_WALL, half[1], half[2] + CATCH_WALL + 0.05))
    way = WIRE_D / 2 + 0.05
    cut = box((-wide[0], -wide[1], -wide[2]), (wide[0], SWEEP + 1.0, wide[2])) \
        + box((-half[0] - 1.5, -way, -way), (-half[0], SWEEP, way))
    _, mouth = _catch(at, u, 1.0)  # the maker's catch: a round pocket, its neck SNAP_MM under the wire
    return block.transform(frame), cut.transform(frame), box(-half, half).transform(frame) - mouth


def _notch(at: np.ndarray, u: np.ndarray, width: float) -> tuple[m3d.Manifold, m3d.Manifold]:
    """(the catch block at `at`, the cut in it) for a post that springs: a slot along u open toward the hoop's centre,
    a nib on one wall near the mouth, and NIB of room behind the post on the other side. In the slot's own frame the
    third axis is `side` (world -Z for a gap centred on +Y), and the nib stands on the +side wall."""
    wall = WIRE_D / 2 + 0.01
    r = WIRE_D / 2 + CATCH_WALL + 0.1  # the slot's flat wall and its play leave CATCH_WALL of metal outside them
    block = m3d.Manifold.cylinder(float(width), r, r, 96, True).translate([float(v) for v in at])
    side = np.cross(u, -at)
    side /= np.linalg.norm(side)
    inward = np.cross(side, u)
    reach = 2 * r
    frame = np.column_stack([u, inward, side, at]).tolist()
    low = -(WIRE_D / 2 + NIB + 0.04)
    # on toward the centre past the band: the post leaves square to its own line, not along the radius, and its tip
    # would otherwise clip the band's end a few degrees open
    slot = m3d.Manifold.cube([2 * reach, SWEEP + wall, wall - low]).translate([-reach, -wall, low])
    if NIB:
        root = wall + 0.1     # rooted in the wall: a nib that only touches it is a crumb of its own, and is dropped
        crest = m3d.CrossSection([[(NIB_AT - NIB_HALF, root), (NIB_AT - NIB_HALF, wall), (NIB_AT, WIRE_D / 2 - NIB),
                                   (NIB_AT + NIB_HALF, wall), (NIB_AT + NIB_HALF, root)]])
        # drawn in (toward the mouth, side), 0.8 along u: all of it inside the declared catch
        nib = crest.extrude(0.8).transform([[0, 0, 1, -0.4], [1, 0, 0, 0], [0, 1, 0, 0]])
        slot -= nib
    return block, slot.transform(frame)


@dataclass(frozen=True)
class Closure:
    """The hoop's opening, as built: what a test needs to swing the arm."""
    pivot: np.ndarray
    axis: tuple
    wire: m3d.Manifold
    root: np.ndarray   # where the post leaves its arm
    catch: np.ndarray  # the post's middle in the notch
    sprung: bool       # the post is long enough to be the spring
    pin: m3d.Manifold  # the bought hinge pin, riveted
    karat: int
    click: m3d.Manifold | None  # the bought catch in its seat, where the post is too short to spring

    def declared(self, arm: str, post: str, moved=(0.0, 0.0, 0.0), click: str = "catch") -> list:
        """bench/closures' declaration of what shuts these two bodies, the earring moved by `moved`: the sprung post's
        snap, or the bought catch (its body named `click`)."""
        go = np.asarray(moved, float)
        catch, root, pivot = self.catch + go, self.root + go, self.pivot + go
        swing = (J.Motion("rotate", (0.0, 0.0, -1.0), 0.0, 30.0, tuple(map(float, pivot))),)
        if not self.sprung:
            u = (catch - pivot) / np.linalg.norm(catch - pivot)
            inward = np.cross(np.cross(u, -self.catch), u)
            inward /= np.linalg.norm(inward)
            squeezed = _rod(root - u * 0.6, catch + u * 0.5, WIRE_D - SNAP_MM - 0.02)  # as it goes through the neck
            finger = root - u * 0.3 - inward * (WIRE_D / 2 + STUB_WALL)
            return [BC.Closure("catch", (arm, post), path=swing, holds="bought", pressed=((post, squeezed),),
                               touch=(tuple(map(float, finger)), tuple(map(float, -inward))),
                               fitting=BC.Fitting(click, "hoop click catch", FIT_SIZE, f"{self.karat}k gold",
                                                  tuple(map(float, inward))))]
        box = (tuple(map(float, catch - (0.6, 0.7, 0.6))), tuple(map(float, catch + (0.9, 0.7, 0.6))))
        spring = BC.Spring(post, tuple(map(float, root)), tuple(map(float, catch)), (0.0, 0.0, 1.0),
                           state="cold worked", steps=("laser", "polish"))
        return [BC.Closure("snap", (arm, post), path=swing, holds="undercut", catch=box, spring=spring)]


def hoop_parts(name: str, p: dict, karat: int) -> tuple[list, Closure, list, list]:
    """(castings, closure, bought parts, report) of one hoop."""
    h = hinge_size(karat)
    width = max(float(p["width"]), h.width)
    thick = max(float(p["thick"]), h.od + 0.1)
    r_in = float(p["inner_d"]) / 2
    r = r_in + thick / 2
    hinge_at, catch_at = 90.0 + GAP_DEG / 2, 90.0 - GAP_DEG / 2
    pivot, catch = _at(r, hinge_at), _at(r, catch_at)
    chord = catch - pivot
    u = chord / np.linalg.norm(chord)
    leaf_a, leaf_b, pin, (start, leaf_t) = _leaves(h, karat)
    frame = _hinge_frame(pivot, u)
    leaf_a, leaf_b = leaf_a.transform(frame), leaf_b.transform(frame)

    # the band runs counter-clockwise from the catch round to the hinge, clear of the hinge's moving half
    stand_off = math.degrees((start + LEAF_MM) / r)
    band = arc(r_in, r_in + thick, width, hinge_at + stand_off, catch_at + 360.0)
    end = arc(r_in, r_in + thick, width, hinge_at + stand_off, hinge_at + stand_off + 4.0)
    root = m3d.Manifold.cube([min(h.width, width), 0.3, leaf_t]).translate(
        [-min(h.width, width) / 2, -(start + LEAF_MM), -leaf_t / 2]).transform(frame)
    joint = m3d.Manifold.batch_hull([root, end])
    first, last = hinge_at + stand_off + 8.0, catch_at + 360.0 - 12.0
    arcs = [(first, last, int(p.get("field_count") or 0))]
    if p.get("drops"):  # the pavé stops either side of the eye the drop hangs from, at the bottom
        clear = math.degrees((JR.joint_sizes(karat)["eye_od"] + float(p.get("melee_mm") or 0.0)) / 2 / (r_in + thick)) + 3
        count, before, after = arcs[0][2], 270.0 - clear - first, last - 270.0 - clear
        n = round(count * before / (before + after))
        arcs = [(first, 270.0 - clear, n), (270.0 + clear, last, count - n)]
    stones = [s for a, b, n in arcs for s in band_stones(r_in + thick, a, b, {**p, "width": width, "field_count": n})]
    tip = pivot + u * (start + LEAF_MM)
    free = float(np.linalg.norm(catch - tip))
    limit, why = JC.spring_limit("cold worked", karat, "yellow")
    if limit is None:
        raise PlanGap(why)
    sprung = 1.5 * WIRE_D * NIB / free ** 2 <= limit
    click = None
    if sprung:
        block, cut = _notch(catch, u, width)
    else:
        block, cut, click = _click(catch, u)
    body = m3d.Manifold.batch_boolean([band, joint, leaf_a, block], m3d.OpType.Add) - cut
    hoop = seated(body, stones, name, karat, p.get("field_group"))

    stub = _sleeve(pivot + u * (start + 0.3), tip, WIRE_D + 2 * STUB_WALL)  # flat ends: a ball end tapers to the bore
    wire = _rod(tip - u * 0.6, catch + u * 0.5, WIRE_D)
    arm = Item(f"{name}_arm", one_body((leaf_b + stub) - wire, f"{name} arm"))
    bought = [pin, {"item": "hinged hoop post", "spec": f"Ø{WIRE_D:.2f} mm drawn wire, hard {karat}k, "
                    f"{free + 1.1:.1f} mm, {'laser welded' if sprung else 'soldered'} into the arm", "karat": karat, "qty": 1}]
    report = [f"hoop ID {2 * r_in:.1f}, {width:.2f} x {thick:.2f} mm, {GAP_DEG:.0f}° opening",
              f"hinge Ø{h.od:.2f}, post Ø{WIRE_D} " + (f"springs {NIB} mm past a nib: laser weld it, never solder"
                                             if sprung else "into a bought click catch")]
    a, _, _ = F.hinge_knuckles(h.width, KNUCKLES, karat, pin=PIN_D, wall=PIN_WALL)
    pin_wire = J.rivet(h.width / 2, a.dims["hole"], a.dims["pin"]).rotate([0.0, -90.0, 0.0]).translate(pivot.tolist())
    if click is not None:
        along, deep, across = FIT_SIZE
        bought.append({"item": "hoop click catch", "spec": f"{along} x {deep} x {across} mm, {karat}k gold, for a "
                       f"Ø{WIRE_D:.2f} mm post, laser welded into its seat", "karat": karat, "qty": 1})
    return [hoop, arm], Closure(pivot, (0.0, 0.0, 1.0), wire, tip, catch, sprung, pin_wire, karat, click), bought, report


def drop_eyes(band: m3d.Manifold, r_out: float, n: int, karat: int, spacing: float = 0.0) -> tuple[m3d.Manifold, list]:
    """(band with `n` cast eyes under it, their centres): `spacing` apart, each straight under the hoop's outline."""
    r_eye = JR.joint_sizes(karat)["eye_od"] / 2
    centres = []
    for k in range(n):
        x = (k - (n - 1) / 2) * spacing
        if abs(x) > 0.7 * r_out:
            raise PlanGap(f"{n} drops {spacing:.1f} mm apart do not fit under a hoop {2 * r_out:.0f} mm across")
        centres.append((x, -math.sqrt(r_out ** 2 - x ** 2) - r_eye + EYE_EMBED, 0.0))
    return m3d.Manifold.batch_boolean([band, *(JR.eye(c, karat) for c in centres)], m3d.OpType.Add), centres


def hoop(name: str, p: dict, karat: int, ref=None) -> Made:
    items, closure, bought, report = hoop_parts(name, p, karat)
    # what the closure check reads: the bought bodies of one ear, and what shuts it
    post, click = f"{name}_post", f"{name}_catch"
    worn = ([(f"{name}_pin", closure.pin), (post, closure.wire),
             *([(click, closure.click)] if closure.click is not None else [])],
            closure.declared(f"{name}_arm", post, click=click))
    n = int(p.get("drops") or 0)
    if not n:
        return Made(items, bought, report, worn)
    ring, arm = items
    width = EB._drop_part(p, karat).man.bounding_box()
    r_out = float(p["inner_d"]) / 2 + max(float(p["thick"]), hinge_size(karat).od + 0.1)  # the band, not its beads
    solid, eyes = drop_eyes(ring.solid, r_out, n, karat, max(width[3] - width[0], JR.joint_sizes(karat)["eye_od"]) + 0.6)
    for g, _ in ring.stones:
        if any(math.dist(g.position[:2], e[:2]) < JR.joint_sizes(karat)["eye_od"] for e in eyes):
            raise PlanGap(f"{name}: a stone of the hoop sits where a drop hangs: fewer stones, or no pavé there")
    ring = replace(ring, solid=one_body(solid, f"{name} with drop eyes"))
    hung, rings = [], []
    for k, eye in enumerate(eyes):
        more, used = EB._strand(f"{name}_d{k + 1}", eye, p, 0, karat, ring)
        hung += more
        rings += used
    return Made([ring, arm, *hung], [*bought, *rings], [*report, f"{n} drop{'s' * (n > 1)} on bought jump rings"], worn)


def cuff(name: str, p: dict, karat: int, ref=None) -> Made:
    """An open band squeezed onto the ear's rim: no fitting, no hole in the ear."""
    r_in = float(p["inner_d"]) / 2
    thick, width = float(p["thick"]), float(p["width"])
    start, end = 90.0 + CUFF_GAP_DEG / 2, 450.0 - CUFF_GAP_DEG / 2
    band = arc(r_in, r_in + thick, width, start, end)
    for a in (start, end):  # rounded ends: nothing sharp slides over the ear
        band += m3d.Manifold.cylinder(width, thick / 2, thick / 2, 96, True).translate(
            [float(v) for v in _at(r_in + thick / 2, a)])
    stones = band_stones(r_in + thick, start + 10.0, end - 10.0, p)
    item = seated(band, stones, name, karat, p.get("field_group"))
    return Made([item], [], [f"ear cuff ID {2 * r_in:.1f}, {CUFF_GAP_DEG:.0f}° opening: no piercing"])


def climber(name: str, p: dict, karat: int, ref=None) -> Made:
    """A curved bar up the ear with graduated stones on its face, the post near its lower end."""
    length, radius = float(p["size"]), 1.1 * float(p["size"])
    count, d = int(p.get("field_count") or 0), float(p.get("melee_mm") or 0.0)
    thick, width = float(p["thick"]), max(float(p["width"]), d + 0.6)
    half = math.degrees(length / radius) / 2
    band = arc(radius - width / 2, radius + width / 2, thick, 180.0 - half, 180.0 + half)
    for a in (180.0 - half, 180.0 + half):
        band += m3d.Manifold.cylinder(thick, width / 2, width / 2, 64, True).translate([float(v) for v in _at(radius, a)])
    stones = []
    for i in range(count):
        size = round(d * (1.0 - 0.4 * i / max(count - 1, 1)), 2)
        a = 180.0 + half - (i + 0.5) * 2 * half / count  # from the lower end up
        xy = _at(radius, a)
        stones.append({"shape": "round", "size_mm": (max(size, 0.8),), "setting": "pave", "direction": (0.0, 0.0, 1.0),
                       "position": (xy[0], xy[1], thick / 2 + seats.girdle_level("round", max(size, 0.8)))})
    if count and d > 2 * radius * math.sin(math.radians(half) / count):
        raise PlanGap(f"{name}: {count} stones of {d} mm do not fit on a {length:.0f} mm climber")
    item = seated(band, stones, name, karat, p.get("field_group"))
    low = _at(radius, 180.0 + half * 0.7)
    item, bought, report = FIT.fit(item, p["fitting"], karat, at=(float(low[0]), float(low[1])))
    return Made([item], list(bought), [*report, f"climber {length:.0f} mm"])
