"""Box clasp that latches: a box with a lip in its mouth, a V-spring tongue with a catch step and a push button on its
side, and a safety lever (the figure-8 job: it holds the tongue when the spring is pressed or tired).

The spring lies on its side (it bends across the clasp, along y) because the designers' boxes are only 2.9-4.2 high and
the stone row continues over the top (CONVENTIONS §5), so a button cannot come through the roof.

Clasp frame (also the frame of findings.box_clasp): the box runs along +X from 0 to L and opens at +X, y is across,
z goes from 0 (the wrist) to H (the front). In plan, from +y to -y:

    box side wall + lip | catch leaf (sprung) | slot | base leaf | slot | guide (wide clasps) | box side wall

The base leaf is rooted in the cover plate, folds at the deep end and returns as the catch leaf, whose free end stands
behind the lip. Pressed, the catch leaf lies flat and passes under the lip.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import manifold3d as m3d
import numpy as np

import findings as F

from .catches import spring_limit
from .base import Anchor, Body, CLEARANCE, Joint, JointError, Motion, Release, box, rotation_about, union
from .check import MOTION_STEPS, OVERLAP_MM3, escape_offset, overlap

ENGAGE = 0.4  # catch step behind the lip (audit SURFACE-02: notch 0.4; ≥ MIN_ENGAGE)
PRESS_CLEAR = 0.1  # gap under the lip when pressed (audit SURFACE-02: slides free with ≥ 0.1)
PRESS = ENGAGE + PRESS_CLEAR
MADE_LONGER = 1.1  # a made tongue's box over the shortest: its strain is calculated and sits right at the limit
LEAF_T = 0.5  # spring leaf: fabricated tongues 0.4-0.7 (FCW-067/068/069). Not karat-scaled: a thicker leaf bends worse
SLOT = 0.3  # narrowest slot of the V, the split of the cast tongue in findings before SURFACE-02
LIP_T = 0.8  # lip along the pull: the designers' box wall (GLBR-0031); karat-scaled
VENT_MM = 2.0               # the core vent in the wrist face, square: the drain rule's hole (final_check.DRAIN_HOLE_MM)
FOLD_T = 0.8  # metal joining the two leaves at the deep end; inferred, one box wall
GUIDE_MIN = 0.8  # a wide tongue gets a rigid guide beside the spring once this much width is left; inferred
NECK_Z = 0.6  # button neck height; inferred (leaf 0.5 + finishing)
LAND_Z = 0.5  # height of the catch step above the neck; inferred, one leaf thickness
NECK_X = 0.8  # inferred
PAD = (2.2, 0.7)  # button pad: length along the clasp, thickness; the 0013 clasp button is a 2 mm part (notes.md)
COVER_ADD = 0.6  # cover plate = wall + 0.6 (findings.box_clasp contract, used by its callers)
EMBED = 0.4  # host overlap at each outer end (bracelet.bangle: 0.4 of band inside the box end)
BEND_FACET = 0.6  # facet length along a curved clasp: chord error 0.001 at a 65 mm swing radius

# Safety lever: a flat hook of hard stock that swings on a headed post on the box and closes over a headed peg on the
# tongue's cover. Post: the 0.8 rivet of GLBR-0020; hook eye 3.0 wide and up to 10.6 long as the smallest figure-8
# component (FCW-066).
POST_D = 0.8
LEVER_T = 0.8
RING_W = 0.8
LEVER_MAX_CENTRES = 7.6  # 10.6 - 3.0
SNAP = 0.3  # the hook mouth is this much narrower than the peg (MIN_ENGAGE)
HOOK_SPREAD = 0.35  # each arm tip while it snaps over the peg; inferred
HEAD_T = 0.5
HEAD_OVER = 0.3  # head beyond the eye's bore, each side (as the hinge rivet)
OPEN_DEG = 100.0


@dataclass(frozen=True)
class Flex:
    """The V-spring pressed by PRESS at its free end. Stations s run from the cover face to the deep end."""
    s: np.ndarray
    base: np.ndarray  # y displacement of the base leaf
    catch: np.ndarray  # y displacement of the catch leaf (base = catch from the fold on)
    slope: float  # of the catch leaf at its free end, dy/ds
    strain: float


def flex_v(arm: float, slot_end: float, tip: float, t_base: float, t_catch: float) -> Flex:
    """Euler beam: a force across the free end (station `arm`) bends the base leaf up to the fold and the catch leaf
    back from it; scaled to PRESS at the free end."""
    n = 400
    s = np.linspace(0, slot_end, n)
    ds = s[1] - s[0]
    moment = s - arm

    def integrate(f):
        return np.concatenate([[0], np.cumsum((f[1:] + f[:-1]) / 2) * ds])

    k_base, k_catch = moment / t_base ** 3, -np.maximum(moment, 0) / t_catch ** 3
    th_base = integrate(k_base)
    y_base = integrate(th_base)
    th_catch = th_base[-1] + integrate(k_catch) - integrate(k_catch)[-1]
    y_catch = y_base[-1] + integrate(th_catch) - integrate(th_catch)[-1]
    scale = PRESS / -np.interp(arm, s, y_catch)
    strain = scale * max(np.abs(k_base).max() * t_base, np.abs(k_catch).max() * t_catch) / 2
    y_end = y_base[-1] + th_base[-1] * (tip - slot_end)
    return Flex(np.append(s, tip), scale * np.append(y_base, y_end), scale * np.append(y_catch, y_end),
                float(scale * np.interp(arm, s, th_catch)), float(strain))


@dataclass(frozen=True)
class Plan:
    """Every size of one clasp (clasp frame)."""
    W: float
    H: float
    L: float
    wall: float
    lip: float
    flex: Flex
    y_flat: float  # outer face of the pressed catch leaf
    y_base: tuple  # base leaf (low, high)
    guide: tuple | None  # guide bar (low, high)
    grown: tuple  # notes on sizes raised above the request
    deck: float  # metal over the tongue's room: the wall, or more where stones are set on the box

    @property
    def arm(self) -> float:
        return self.lip + 2 * CLEARANCE

    @property
    def x_free(self) -> float:
        return self.L - self.lip - CLEARANCE

    @property
    def x_cover(self) -> float:
        return self.L + CLEARANCE

    @property
    def x_back(self) -> float:
        return self.x_cover + self.wall + COVER_ADD

    @property
    def y_lip(self) -> float:
        return self.y_flat + PRESS_CLEAR

    @property
    def z_blade(self) -> tuple:
        return self.wall + CLEARANCE, self.H - self.deck - CLEARANCE

    def slot_end(self) -> float:
        return self.x_cover - self.wall - CLEARANCE - FOLD_T

    def tip(self) -> float:
        return self.x_cover - self.wall - CLEARANCE


def _flex_for(L: float, wall: float, lip: float, t_base: float = LEAF_T) -> Flex:
    arm, tip = lip + 2 * CLEARANCE, L - wall
    if tip - FOLD_T - arm < 1.0:
        raise JointError(f"box clasp: a {L:.2f} mm box leaves {tip - FOLD_T - arm:.2f} mm of spring; needs ≥ 1.0")
    return flex_v(arm, tip - FOLD_T, tip, t_base, LEAF_T)


def delivered(karat: int) -> str:
    """The state the tongue's spring has to be delivered in (joints.catches.spring_limit)."""
    return 'hardened' if karat == 18 else 'cold worked'


def strain_limit(karat: int = 18) -> float:
    return spring_limit(delivered(karat), karat)[0]


STATE_NOTE = {'hardened': 'clasp spring: cast, then age hardened after the last soldering and before polishing; no heat '
                          'afterwards (18k yellow or rose; white does not harden)',
              'cold worked': 'clasp spring: the tongue is of cold worked sheet, not cast: cast gold of this karat takes a set'}


def spring_length(karat: int = 18) -> float:
    """Shortest box whose spring stays elastic (strain_limit), rounded up to 0.1."""
    wall, lip = F.karat_value(F.RULES["box_wall"], "flat", karat), F.karat_value(LIP_T, "flat", karat)
    L = math.ceil((wall + lip + FOLD_T + 2 * CLEARANCE + 1.0) * 10 + 1) / 10
    while _flex_for(L, wall, lip).strain > strain_limit(karat):
        L = round(L + 0.1, 1)
    return L


def plan(width: float, karat: int = 18, length: float | None = None, height: float | None = None,
         made: bool = False, deck: float | None = None) -> Plan:
    """Sizes for a clasp `width` across. Designer ratios (findings.RULES) unless given; width and height grow, with a
    note, when the spring does not fit; the default length is at least spring_length()."""
    wall, lip = F.karat_value(F.RULES["box_wall"], "flat", karat), F.karat_value(LIP_T, "flat", karat)
    least = math.ceil(MADE_LONGER * spring_length(karat) * 10 - 1e-6) / 10 if made else spring_length(karat)
    L = float(length) if length else max(F.RULES["box_len_ratio"] * width, least)
    grown = []
    h_min = 2 * wall + 3 * CLEARANCE + NECK_Z + LAND_Z
    H = height or F.RULES["box_height_ratio"] * width
    if H < h_min - 1e-9:
        grown.append(f"box height {H:.2f} raised to {h_min:.2f}: walls, catch and button need it")
        H = h_min

    def stack(fx):  # y taken by everything between the outer side of the base leaf and the wall
        return SLOT + float(np.interp(L - wall - FOLD_T, fx.s, fx.base)) + LEAF_T + PRESS + CLEARANCE

    flex = _flex_for(L, wall, lip)
    w_min = 2 * wall + CLEARANCE + LEAF_T + stack(flex)
    W = float(width)
    if W < w_min - 1e-9:
        grown.append(f"box width {W:.2f} raised to {w_min:.2f}: the V-spring needs it")
        W = w_min
    low, guide, extra = -W / 2 + wall + CLEARANCE, None, W - w_min
    t_base = LEAF_T
    if extra >= SLOT + GUIDE_MIN:
        guide = (low, low + extra - SLOT)
    else:  # the base leaf takes the rest
        for _ in range(30):
            t_base = W / 2 - wall - stack(flex) - low
            flex = _flex_for(L, wall, lip, t_base)
        leaf = _flex_for(L, wall, lip)
        # that thick a leaf takes a set, and a made one is the sheet's thickness: widen for the guide instead
        if made or flex.strain > strain_limit(karat) >= leaf.strain:
            why = f"both leaves are {LEAF_T:g} mm sheet" if made else "the leaf that would fill it stays bent"
            grown.append(f"box width {W:.2f} raised by {SLOT + GUIDE_MIN - extra:.2f} for a guide beside the spring: "
                         f"{why}")
            W, t_base, flex = W + SLOT + GUIDE_MIN - extra, LEAF_T, leaf
            low = -W / 2 + wall + CLEARANCE  # the wall moved out: left behind, the tongue slid sideways off its catch
            guide = (low, low + GUIDE_MIN)
    top = W / 2 - wall - stack(flex)
    deck = max(deck or wall, wall)
    H += deck - wall  # a thicker deck goes on top: the tongue's room keeps its height
    return Plan(W, H, L, wall, lip, flex, W / 2 - wall - CLEARANCE - PRESS, (top - t_base, top), guide, tuple(grown), deck)


def _box_solid(p: Plan) -> tuple[m3d.Manifold, m3d.Manifold]:
    """(box, its empty inside)."""
    yw, z = p.W / 2 - p.wall, (p.wall, p.H - p.deck)
    inside = union([box((p.wall, p.L - p.lip), (-yw, yw), z),
                    box((p.L - p.lip - 0.01, p.L + 1), (-yw, p.y_lip), z),
                    box((p.x_free - NECK_X - CLEARANCE, p.L + 1), (p.y_lip - 0.01, p.W / 2 + 1),
                        (p.wall, p.z_blade[0] + NECK_Z + CLEARANCE))])
    # a core vent through the wrist face at the closed end: the core of the inside, shut there and open only from the
    # side slot on, hung 5.6 mm on a 2 mm section and broke in the pour (hole.blind_deep)
    vent = box((p.wall, p.wall + VENT_MM), (-VENT_MM / 2, VENT_MM / 2), (-1.0, p.wall + 0.01))
    return box((0, p.L), (-p.W / 2, p.W / 2), (0, p.H)) - inside - vent, inside


def _strip(p: Plan, s: np.ndarray, low: np.ndarray, high: np.ndarray) -> m3d.CrossSection:
    """Plan strip between two y curves over stations s (x runs against s)."""
    x = p.x_cover - s
    pts = np.vstack([np.c_[x, high], np.c_[x, low][::-1]])
    return m3d.CrossSection([pts], m3d.FillRule.NonZero)


def _button(p: Plan, pressed: bool) -> m3d.Manifold:
    """Neck through the side-wall notch and the pad outside; it turns with the free end of the catch leaf."""
    z0 = p.z_blade[0]
    y_free = p.y_flat + PRESS
    y_pad = p.W / 2 + PRESS + 1.5 * PRESS_CLEAR
    neck = box((p.x_free - NECK_X, p.x_free), (y_free - LEAF_T / 2, y_pad + 0.1), (z0, z0 + NECK_Z))
    r = 0.5
    face = m3d.CrossSection.square([PAD[0] - 2 * r, p.H - (p.deck - p.wall) - 0.6 - 2 * r]).offset(r, m3d.JoinType.Round, 2.0, 48)
    pad = face.extrude(PAD[1]).rotate([90, 0, 0]).translate([p.x_free - PAD[0] + r, y_pad + PAD[1], 0.3 + r])
    out = neck + pad
    if not pressed:
        return out
    turn = rotation_about((p.x_free, y_free, 0), (0, 0, 1), -math.degrees(math.atan(p.flex.slope)))
    return out.transform(turn).translate([0, -PRESS, 0])


def _tongue_solids(p: Plan, pressed: bool) -> tuple[list, list, m3d.Manifold]:
    """(the leaves with their fold, the rigid guide and the cover plate, the root and button on the leaves)."""
    fx, slot, tip = p.flex, p.slot_end(), p.tip()
    s = np.unique(np.concatenate([np.linspace(0, slot, 60), [p.arm, slot, tip]]))
    base, catch = np.interp(s, fx.s, fx.base), np.interp(s, fx.s, fx.catch)
    move = base if pressed else np.zeros_like(s)
    outer = np.full_like(s, p.y_flat) if pressed else p.y_flat - catch
    on_catch, on_fold = s >= p.arm - 1e-9, s >= slot - 1e-9
    strips = [_strip(p, s, p.y_base[0] + move, p.y_base[1] + move),
              _strip(p, s[on_catch], (outer - LEAF_T)[on_catch], outer[on_catch]),
              _strip(p, s[on_fold], (p.y_base[1] - 0.01 + move)[on_fold], outer[on_fold])]
    z0, z1 = p.z_blade
    leaves = [c.extrude(z1 - z0).translate([0, 0, z0]) for c in strips]
    rigid = [box((p.x_cover - tip, p.x_cover + 0.1), p.guide, (z0, z1))] if p.guide else []
    rigid.append(box((p.x_cover, p.x_back), (-p.W / 2, p.W / 2), (0, p.H)))
    root = box((p.x_cover - 0.01, p.x_cover + 0.2), p.y_base, (z0, z1))
    return leaves, rigid, union([root, _button(p, pressed)])


def _tongue_solid(p: Plan, pressed: bool) -> m3d.Manifold:
    """The tongue in one casting."""
    leaves, rigid, rest = _tongue_solids(p, pressed)
    return union([*leaves, *rigid, rest])


def _made_tongue(p: Plan, pressed: bool) -> tuple[m3d.Manifold, m3d.Manifold]:
    """(the spring of sheet, its cast plate): the sheet's root sits in a slot of the plate, where it is soldered."""
    leaves, rigid, rest = _tongue_solids(p, pressed)
    sheet = union([*leaves, rest])
    return sheet, union(rigid) - sheet


@dataclass(frozen=True)
class ClaspSolids:
    """The cast parts in the clasp frame, and the plan they were built from."""
    plan: Plan
    box: m3d.Manifold
    inside: m3d.Manifold
    tongue: m3d.Manifold
    pressed: m3d.Manifold
    notes: tuple = field(default=())
    plate: m3d.Manifold | None = None  # a made tongue's cast plate; then `tongue` is the sheet alone


def clasp_solids(width: float, karat: int = 18, length: float | None = None, height: float | None = None,
                 made: bool = False, deck: float | None = None) -> ClaspSolids:
    """The one clasp geometry: joints.box_clasp and findings.box_clasp are both made from it."""
    p = plan(width, karat, length, height, made, deck)
    shell, inside = _box_solid(p)
    notes = list(p.grown)
    limit = strain_limit(karat)
    if p.flex.strain > limit:
        notes.append(f"clasp spring too short: a {p.L:.1f} mm box bends it to {100 * p.flex.strain:.1f} % strain "
                     f"(limit {100 * limit:.2f} %), it will stay bent; make the box ≥ {spring_length(karat)} mm")
    notes.append(STATE_NOTE[delivered(karat)])
    notes.append(f"clasp tongue spring in {karat}k: {F.spring_note(karat)}")
    if made:
        sheet, plate = _made_tongue(p, False)
        return ClaspSolids(p, shell, inside, sheet, _made_tongue(p, True)[0], tuple(notes), plate)
    return ClaspSolids(p, shell, inside, _tongue_solid(p, False), _tongue_solid(p, True), tuple(notes))


def _bend(p: Plan, radius: float | None):
    """Point map of the clasp curved about an axis across it, `radius` below z = 0 under the mouth; None: straight.
    Sliding along the clasp becomes a turn about that axis, which is how a bangle half swings on its hinge."""
    x0 = p.L + CLEARANCE / 2

    def curve(points):
        q = np.array(points, float).reshape(-1, 3)
        if radius:
            phi, rho = (q[:, 0] - x0) / radius, radius + q[:, 2]
            q[:, 0], q[:, 2] = x0 + rho * np.sin(phi), rho * np.cos(phi) - radius
        return q
    return curve


def _cylinder_y(x: float, z: float, y: tuple, r: float) -> m3d.Manifold:
    return m3d.Manifold.cylinder(y[1] - y[0], r, r, 64).rotate([90, 0, 0]).translate([x, y[1], z])


def _hook_profile(centres: float, post_d: float, spread: float) -> m3d.CrossSection:
    """Side view of the lever, eye at the origin, hook at +x with its mouth down. `spread`: how far each tip of the
    hook is sprung open."""
    bore = post_d / 2 + CLEARANCE
    outer = bore + RING_W
    ring = m3d.CrossSection.circle(outer, 96) - m3d.CrossSection.circle(bore, 96)
    half = (post_d - SNAP) / 2
    hook = ring - m3d.CrossSection.square([2 * half, 2 * outer]).translate([-half, -2 * outer])

    def open_up(q):
        return q[0] + math.copysign(spread, q[0]) * min(max((outer - q[1]) / (2 * outer), 0.0), 1.0), q[1]

    if spread:
        # the crown stays whole: only the two sides move, so cut it out, open the sides and bridge it again
        crown = m3d.CrossSection.square([4 * spread + 0.2, RING_W]).translate([-2 * spread - 0.1, bore])
        hook = hook.warp(open_up) + (crown ^ m3d.CrossSection.circle(outer, 96))
    web = m3d.CrossSection.square([centres - 2 * bore - RING_W, RING_W]).translate([bore + RING_W / 2, -RING_W / 2])
    return ring + web + hook.translate([centres, 0])


@dataclass(frozen=True)
class Safety:
    post: m3d.Manifold  # joins the box
    peg: m3d.Manifold  # joins the tongue's cover
    lever: m3d.Manifold
    lever_sprung: m3d.Manifold  # closed position, hook sprung open
    motion: Motion
    dims: dict


def _safety(p: Plan, karat: int, curve) -> Safety:
    """On the side away from the button."""
    d = F.karat_value(POST_D, "round", karat)
    bore, face = d / 2 + CLEARANCE, -p.W / 2
    head = bore + HEAD_OVER
    x_peg = (p.x_cover + p.x_back) / 2
    x_post = max(head + 0.1, x_peg - LEVER_MAX_CENTRES)
    (ax, _, az), (bx, _, bz) = curve([[x_post, 0, p.H / 2], [x_peg, 0, p.H / 2]])
    centres = math.hypot(bx - ax, bz - az)
    if centres < 2 * (bore + RING_W) + 0.5:
        raise JointError(f"box clasp safety: posts only {centres:.2f} mm apart; make the box longer than {p.L:.2f}")
    y_lever = (face - CLEARANCE - LEVER_T, face - CLEARANCE)
    y_head = (y_lever[0] - CLEARANCE - HEAD_T, y_lever[0] - CLEARANCE)

    def headed(x, z):
        return _cylinder_y(x, z, (y_head[0], face + p.wall / 2), d / 2) + _cylinder_y(x, z, y_head, head)

    def lever(spread):
        flat = _hook_profile(centres, d, spread).extrude(LEVER_T).rotate([90, 0, 0])
        tilt = -math.degrees(math.atan2(bz - az, bx - ax))
        return flat.rotate([0, tilt, 0]).translate([ax, y_lever[1], az])

    dims = {"post_d": d, "centres": round(centres, 3), "lever": (LEVER_T, RING_W), "snap": SNAP, "head_d": 2 * head,
            "length": round(centres + 2 * (bore + RING_W), 2), "open_deg": OPEN_DEG}
    return Safety(headed(ax, az), headed(bx, bz), lever(0.0), lever(HOOK_SPREAD),
                  Motion("rotate", (0, -1, 0), 0.0, OPEN_DEG, (ax, 0, az)), dims)


def _keepouts(p: Plan, inside: m3d.Manifold, curved) -> dict:
    """Host a stays behind the box's closed end, host b behind the cover; beside the clasp the lever swings free."""
    far = p.W / 2 + 6
    z = (-4.0, p.H + 4)
    side = box((-2, p.x_back + 2.5), (-far, -p.W / 2 - 0.05), (-4.0, p.H + 10))
    a = box((EMBED, p.x_back + 2), (-far, far), z)
    b = box((-2, p.x_back - EMBED), (-far, far), z)
    return {"a": union([a, side, curved(inside)]), "b": union([b, side])}


def box_clasp(width: float, karat: int = 18, length: float | None = None, height: float | None = None,
              safety: bool = True, swing_radius: float | None = None, made: bool = False, deck: float | None = None) -> Joint:
    """Box clasp `width` across (length along the pull and height by the designer ratios). Side a is the box, b the
    tongue; the origin is the middle of the mouth. The button is on the -X side, the safety lever on the +X side.
    `swing_radius`: the clasp follows a circle of this radius (hinge axis to the clasp's wrist face), so that it opens
    by turning about the hinge of a bangle instead of sliding straight.
    `made`: the tongue's spring is a body of its own, not cast: bent from sheet and soldered to its cast plate."""
    s = clasp_solids(width, karat, length, height, made, deck)
    p, curve = s.plan, _bend(s.plan, swing_radius)

    def curved(m):
        return m.refine_to_length(BEND_FACET).warp_batch(curve) if swing_radius else m

    shell, tongue, pressed = curved(s.box), curved(s.tongue), curved(s.pressed)
    travel = p.L + 2.0
    x0 = p.L + CLEARANCE / 2
    out = (Motion("rotate", (0, 1, 0), 0, math.degrees(travel / swing_radius), (x0, 0, -swing_radius))
           if swing_radius else Motion("slide", (1, 0, 0), 0, travel))
    dims = {"box": (round(p.L, 3), round(p.W, 3), round(p.H, 3)), "wall": p.wall, "lip": p.lip, "engage": ENGAGE,
            "press": PRESS, "leaf": LEAF_T, "cover": round(p.x_back - p.x_cover, 3),
            "strain": round(p.flex.strain, 5), "strain_limit": strain_limit(karat)}
    bodies, shapes, notes = [Body("box", shell, "a"), Body("tongue", tongue, "b")], {"tongue": pressed}, list(s.notes)
    if made:
        spring = Body("tongue", tongue, "b", cast=False, bought={
            "item": "tongue spring, made by hand (box)", "karat": karat, "qty": 1,
            "spec": f"bent from {LEAF_T:g} mm rolled, cold worked {karat}k sheet, both leaves; spring {p.flex.s[-1]:.1f} mm "
                    f"× {p.z_blade[1] - p.z_blade[0]:.2f} mm, button soldered on; its root sits in the slot of its plate"})
        bodies = [Body("box", shell, "a"), Body("tongue_plate", curved(s.plate), "b"), spring]
        dims.update(made=True)
    how = "press the side button"
    if safety:
        sf = _safety(p, karat, curve)
        lever = Body("safety", sf.lever, "a", cast=False, bought={
            "item": "safety catch (figure-8 or hook)", "karat": karat, "qty": 1,
            "spec": f"{sf.dims['length']} × {2 * (sf.dims['post_d'] / 2 + CLEARANCE + RING_W):.1f} mm, hard {karat}k, "
                    f"{LEVER_T} thick, posts Ø{sf.dims['post_d']:.2f} at {sf.dims['centres']:.2f} centres"})
        host = "tongue_plate" if made else "tongue"          # the peg is cast with the cover
        bodies = [replace(b, solid=b.solid + sf.post) if b.name == "box" else
                  replace(b, solid=b.solid + sf.peg) if b.name == host else b for b in bodies] + [lever]
        shapes = {"tongue": pressed if made else pressed + sf.peg,
                  "safety": sf.lever_sprung.transform(sf.motion.matrix(sf.motion.hi))}
        dims.update(safety=sf.dims, safety_motion=sf.motion, safety_sprung=sf.lever_sprung)
        notes.append("safety: close the lever's eye round the headed post on the box at the bench")
        how = "lift the safety, press the side button"
    ends = curve([[0, 0, p.H / 2], [p.x_back, 0, p.H / 2]])
    aim = curve([[0.1, 0, p.H / 2], [p.x_back - 0.1, 0, p.H / 2]])
    dirs = (ends - aim) / np.linalg.norm(ends - aim, axis=1, keepdims=True)
    anchors = {k: Anchor(tuple(ends[i]), tuple(dirs[i]), p.W, p.H) for i, k in enumerate("ab")}
    joint = Joint("box clasp", tuple(bodies), anchors, CLEARANCE, release=Release(how, shapes, out),
                  keepout=_keepouts(p, s.inside, curved), dims=dims, notes=tuple(notes),
                  soldered=(("tongue_plate", "tongue"),) if made else ())
    # clasp frame → joint frame: x → +Y, y → -X, mouth centre → origin
    to_joint = np.array([[0, -1, 0, 0], [1, 0, 0, -x0], [0, 0, 1, -p.H / 2]], float)
    placed = joint.placed(to_joint)
    if safety:
        mo = dims["safety_motion"]
        R, t = to_joint[:, :3], to_joint[:, 3]
        placed.dims.update(safety_motion=replace(mo, axis=tuple(R @ mo.axis), origin=tuple(R @ mo.origin + t)),
                           safety_sprung=dims["safety_sprung"].transform(to_joint))
    return placed


def closure(width: float, karat: int = 18, made: bool = False):
    """What keeps box_clasp(width, karat) shut, said in bench.closures' words, in the joint's frame (shut: box and
    tongue mated). Declared for a piece that is written with the two mated; a bracelet written laid out flat is not."""
    from bench.closures import Closure, Spring

    p = plan(width, karat, made=made)
    joint = box_clasp(width, karat, safety=False, made=made)
    x0 = p.L + CLEARANCE / 2

    def at(x, y, z):  # clasp frame → joint frame, as box_clasp turns it
        return (float(-y), float(x - x0), float(z - p.H / 2))

    def leaf_y(s):  # the catch leaf's middle line, unpressed
        return p.y_flat - float(np.interp(s, p.flex.s, p.flex.catch)) - LEAF_T / 2

    slot, z = p.slot_end(), sum(p.z_blade) / 2
    root, tip = slot - 0.3, p.arm
    # a V is two leaves in series and the judge reads one cantilever: declared is the one that strains as flex_v's beam
    # says the V does at the free end's travel. That figure is calculated, not measured; freedom, bite and way are
    size = (math.sqrt(1.5 * LEAF_T * PRESS / p.flex.strain), LEAF_T)
    spring = Spring("tongue", root=at(p.x_cover - root, leaf_y(root), z), tip=at(p.x_cover - tip, leaf_y(tip), z),
                    bend=(1.0, 0.0, 0.0), state=delivered(karat),
                    steps=("solder", "polish") if made else ("solder", "harden", "polish"), size=size)
    return Closure("box clasp", ("tongue", "tongue_plate") if made else ("tongue",), path=(joint.release.motion,),
                   pressed=(("tongue", joint.release.shapes["tongue"]),), holds="undercut", spring=spring,
                   touch=(at(p.x_free - PAD[0] / 2, p.W / 2 + PRESS + 1.5 * PRESS_CLEAR + PAD[1], p.H / 2),
                          (-1.0, 0.0, 0.0)))


def measured_apart(width: float, karat: int = 18, made: bool = False) -> tuple[list[str], str]:
    """(what fails, the sheet's line) for box_clasp(width, karat) shut on the joint itself: box and tongue mated and read
    by bench.closures. For a piece written with its clasp apart (a line laid flat), where no file holds it shut."""
    import seats
    from bench import checklist, closures
    from cad.bracelets import model

    joint = box_clasp(width, karat, safety=False, made=made)
    pair = model.Piece('tennis', [(b.name, b.solid) for b in joint.bodies if b.cast], 60.0, 60.0,
                       hardware=[(b.name, b.solid) for b in joint.bodies if not b.cast],
                       closures=[closure(width, karat, made) if made else closure(width, karat)])
    order = checklist.Order('bracelet', f'{karat}k', bodies=len(joint.bodies), bangle=True)
    failing, said = closures.check(seats.manifold_to_trimesh(pair.metal()), order, pair, [])
    if failing:
        return failing, f'clasp measured apart: does not hold: {"; ".join(failing)}'
    return [], f'clasp measured apart: holds ({"; ".join(said)})' if said else 'clasp measured apart: holds'


def safety_failures(joint: Joint, steps: int = MOTION_STEPS) -> list[str]:
    """Does the safety do its job? Closed, it alone keeps a pressed tongue in the box; it does not fall open; sprung,
    it swings open past the closed clasp. (Joint as built: dims['safety_motion'] is not moved by placed().)"""
    if "safety_motion" not in joint.dims:
        return ["safety: this clasp has none"]
    shell, lever = (joint.body(n).solid for n in ("box", "safety"))
    tongue = union(b.solid for b in joint.bodies if b.side == "b")
    held = union(joint.release.shapes.get(b.name, b.solid) for b in joint.bodies if b.side == "b")
    mo, sprung = joint.dims["safety_motion"], joint.dims["safety_sprung"]
    around, out = shell + tongue, []
    off = escape_offset(shell + lever, held)
    if off is not None:
        out.append(f"safety: closed, the pressed tongue still comes out at offset {off} mm")
    angles = np.linspace(mo.lo, mo.hi, steps)
    if all(overlap(around, lever.transform(mo.matrix(float(a)))) <= OVERLAP_MM3 for a in np.linspace(0, 20, steps)):
        out.append("safety: the lever swings open without snapping over the peg")
    for a in angles:
        v = overlap(around, sprung.transform(mo.matrix(float(a))))
        if v > OVERLAP_MM3:
            out.append(f"safety: opening at {a:.0f}° it hits the clasp by {v:.4f} mm3")
    return out
