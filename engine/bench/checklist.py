"""The casting standard on a finished piece: every check a senior jeweller signs off, measured on the WRITTEN files.

    rep = sign_off(metal, stones, Order('ring', karat='18k', colour='rose', inner_diameter_mm=17.35), out_dir,
                   photo_stones=[])        # counted on the photo: required
    rep['castable'], rep['failing'], rep['notes']

The rules are the engine's own (castability.py, cad/quality.py, final_check.py) and are not repeated here. Nothing is
softened: a check that could not be measured counts as failed. `castable` says that the files pass these checks; that the
piece is the one in the photo is a separate question, answered by someone who did not build it.
"""
from __future__ import annotations

import difflib
import functools
import gc
import hashlib
import json
import math
import re
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path
from types import SimpleNamespace

import manifold3d as m3d
import numpy as np
import trimesh
import yaml
from scipy.spatial.transform import Rotation

import castability
import export
import factory_notes
import final_check
import seats
import weight
from pieces import NOT_MADE, not_made
from bench import check_cache, claw_size, claws, closures, facets, finish, flat_wells, gem_fit, held, hinge, guide, how_made, joint, lean, machines, making as making_file, nicks, razor_fins, ripple, setter, split, standard, stone_gap, stone_plan, stray_rods, swivel, under_stone
from bench.camera import Camera
from bench.flat_camera import camera_line
from bench import detail
from bench import words as lettered
from bench.bail import Bail, check_bail
from bench.pin_catch import PinBack, brooch_failures
from cad import quality
from cad.bracelets import chain, ends, taut, check as bracelet_check
from cad.bracelets.model import BraceletError
import shells


# what an order may be for; a word that is none of these gets no rule of its own, so it is refused and never guessed at
ORDER_KINDS = ('ring', 'bracelet', 'pendant', 'necklace', 'earrings', 'brooch', 'cufflinks', 'tie_bar', 'head_ornament')
# a head ornament says which one it is (Order.piece_type): what the longest side means differs, so none is guessed.
# (lowest, highest) mm of that side on museum pieces (V&A tiaras O152938 O102306 O120604 O115136 O72800, combs O77769
# O77572 O156667, hairpins O1484420 O1360678 O41066; agent/skills/other_pieces.md). None: no source gives one.
HEAD_SEEN_MM = {'head_ornament.tiara': (160.0, 235.0), 'head_ornament.crown': None, 'head_ornament.comb': (92.0, 121.0),
                'head_ornament.hairpin': (70.0, 165.0), 'head_ornament.tikka': None, 'head_ornament.passa': None,
                'head_ornament.hilal': None}

# pieces held to another kind's rules (Order.piece_type): what of the piece those rules do not look at
KIND_REMARKS = {
    'bracelet.armlet': 'armlet: signed off as a rigid band; take the measure round the arm where it sits, never the wrist',
    'bracelet.hand_chain': 'hand chain: signed off as a bracelet; the finger ring and the wrist-to-finger length are not '
                           'checked, take both on the hand',
    'bracelet.belt': 'belt: signed off as a bracelet; the buckle\'s hold on its strap and its pull are not checked',
    'ring.toe': 'toe ring: signed off as a ring; measure the toe, and leave it open behind so that it fits',
    'brooch.bodice': 'bodice ornament: signed off as a brooch with one pin; a long one needs sewing loops as well, which '
                     'are not checked',
}


@dataclass(frozen=True)
class Order:
    kind: str                                 # one of ORDER_KINDS
    karat: str = '18k'
    colour: str = 'yellow'
    bodies: int = 1                           # castings in the file: an earring pair is 2
    inner_diameter_mm: float | None = None    # a ring's finger hole
    design: str = 'design'
    open_shank: bool = False
    # a bezel cast on its own, between the two ends of the band on pivot pins, closes the finger opening: the opening need
    # not be round, inner_diameter_mm is the largest circle that passes with the bezel as delivered (bench.swivel)
    swivel: bool = False
    bushes: tuple = ()           # a swivel's bushes, fixed in the bezel: (name of the bought part, 'lasered' or 'soldered')
    # plates of the casting's own gold welded into a way out and dressed flush with the skin: (name of the bought part,
    # 'lasered' or 'soldered'). bench.shown_loss then sees them as metal
    closed_by: tuple = ()
    bangle: bool = False
    # a ring's band declared plain and polished for this many degrees each side of the bottom (180: all round): measured
    # for ripple (bench.ripple). None: hammered, fluted, relief or not said, and the report says it was not measured
    plain_arc_deg: float | None = None
    # ... and its thickness as meant, (degrees from the bottom, mm) samples: a wave too long to be ripple shows only here
    plain_section: tuple | None = None
    opened_back: bool = False    # set by versions.lightweight: gold was taken out from inside, so the bore is not plain
    # a bracelet's or necklace's length; a pendant's or earring's size (the body, a hoop's outer diameter)
    length_mm: float | None = None
    built_length_mm: float | None = None
    stone: str = 'cz'                         # a key of stone_policy.STONE_TYPES: cubic zirconia until the order says
    before_casting: bool = False              # stones in the print before casting; after (bench set) is the safe way
    bail: Bail | None = None                  # a pendant's: without it the piece is not signed off
    pin: PinBack | None = None                # a brooch's: without it the piece is not signed off
    # element -> (stones seen, stones inferred on the hidden side), from the reading of the photo made before the build
    stone_counts: dict[str, tuple[int, int]] | None = None
    # a chain the bench buys (not in the file): length_mm is then the cast part's own largest size
    chain_bought_mm: float | None = None
    # cast in parts and joined at the bench: 'soldered' or 'laser welded'. Give sign_off the parts; the piece's metal
    # stays the joined body and `bodies` the finished piece's (bench.joint). 'assembled': fitted, not joined
    joint: str | None = None
    second_colour: str | None = None      # a second gold colour on the piece: cast apart (bench.split)
    second_colour_of: str | None = None   # the element (Piece.element_metal) that has it
    # what the piece is where its kind moves and no other field says so: one of split.MOVING
    style: str | None = None
    ordered_text: str | None = None   # the words the customer asked for: the piece must declare them and they must read back
    seal: bool = False                # a seal: the face is cut mirrored, so it reads true in the wax
    wall_mm: float | None = None      # a hollow or thin worn wall, as its builder declares it and draws it
    hollow: str | None = None         # what the hollow is ('scooped back', 'pin bore'); on a ring wall_mm is enough
    piece_type: str | None = None   # 'earring.hoop': length_mm is then its outer diameter, not its height

    def __post_init__(self):
        if self.kind in NOT_MADE:
            raise ValueError(not_made(self.kind))
        if self.kind not in ORDER_KINDS:
            near = difflib.get_close_matches(str(self.kind), ORDER_KINDS, 1)
            raise ValueError(f'kind {self.kind!r}: ' + (f'did you mean {near[0]!r}? ' if near else '')
                             + f'one of {", ".join(ORDER_KINDS)}')
        if self.kind == 'head_ornament' and self.piece_type not in HEAD_SEEN_MM:
            raise ValueError(f'a head ornament says which it is (Order.piece_type), not {self.piece_type!r}: one of '
                             f'{", ".join(HEAD_SEEN_MM)}')
        if wrong := [how for _, how in self.closed_by if how not in swivel.FIXED]:
            raise ValueError(f'closed_by: fixed how? one of {swivel.FIXED}, not {wrong[0]!r}')
        if self.joint is not None and self.joint not in joint.KINDS:
            raise ValueError(f'joint {self.joint!r}: one of {joint.KINDS}')
        if self.style is not None and self.style not in split.MOVING:
            raise ValueError(f'style {self.style!r}: one of {split.MOVING}, or none')
        self.metal      # an alloy with no row (21k or 22k white or rose) is refused when the order is taken, not after the build

    @property
    def metal(self) -> str:
        names = sorted((n for n in export.METALS if n.startswith(f'gold_{self.karat}_{self.colour}')),
                       key=lambda n: n.endswith('_ni'))     # white: palladium first, as weight.density weighs it
        if not names:
            raise ValueError(f'no {self.karat} {self.colour} gold; known: {sorted(export.METALS)}')
        return names[0]


def read_stones(stones) -> list:
    """What the photo shows, for the stone count: the largest stone is the centre."""
    if not stones:
        return []
    big = max(range(len(stones)), key=lambda i: max(stones[i].dims))
    return [final_check.ReadStones('centre' if i == big else 'accent', s.shape, 1, max(s.dims))
            for i, s in enumerate(stones)]


def _ripple(metal, order: Order, elements=None) -> tuple[list[str], list[str]]:
    """(failing, notes) of the faces declared plain: a ripple there shows in the reflection."""
    if order.kind != 'ring':
        return [], []
    if order.plain_arc_deg is None:
        named = [e.get('name', '') if isinstance(e, dict) else getattr(e, 'name', '') for e in elements or ()]
        if 'shank.plain' in named:
            return ['ripple: the reading names a plain band: give Order.plain_arc_deg, the arc each side of the bottom '
                    'that is plain and polished'], []
        return [], ['no face was declared plain (Order.plain_arc_deg): ripple not measured']
    worst = ripple.measure(metal, order.plain_arc_deg, bore=not order.opened_back)
    opened = ['ripple: the band was opened from inside to save gold, so its inside was not judged'] if order.opened_back \
        else []
    if worst is None:
        return [f'ripple: no single band found over {order.plain_arc_deg:g} degrees each side of the bottom'], []
    failing = [] if worst <= ripple.LIMIT_MM else \
        [f'ripple: {worst:.3f} mm on a face declared plain, {ripple.LIMIT_MM} mm allowed']
    if order.plain_section is None:
        return failing, opened + ['no section was declared (Order.plain_section): a wave longer than a third of the arc '
                                  'was not measured']
    off = ripple.off_section(metal, order.plain_arc_deg, order.plain_section,
                             bore_mm=order.inner_diameter_mm if order.opened_back else None)
    if off is None or off > ripple.LIMIT_MM:
        failing.append('ripple: the thickness is ' + ('not measurable' if off is None else f'{off:.3f} mm')
                       + f' off the declared section, {ripple.LIMIT_MM} mm allowed')
    return failing, opened


def _grouped(assembly) -> dict:
    """name -> the group the declared links put it in, parts and bought bodies alike."""
    group = {n: n for n, _ in (*assembly.parts, *assembly.hardware)}
    for a, b in assembly.links:
        if a in group and b in group:
            old, new = group[a], group[b]
            group = {n: new if g == old else g for n, g in group.items()}
    return group


def _groups(assembly) -> int:
    """How many separate things the declared links make of the parts and bought bodies."""
    return len(set(_grouped(assembly).values()))


WORN_MATCH_MM = 0.05


def worn_earrings(order: Order, assembly, sent: trimesh.Trimesh) -> tuple:
    """((x, y, z) of each earring of a jointed pair as worn): its castings where the assembly holds them, joined by
    its links. () when that is not proven: no assembly, not two things, or a casting of the file that is none of the
    assembly's parts. Then the length stays unmeasured."""
    if order.kind != 'earrings' or assembly is None:
        return ()
    group = _grouped(assembly)
    if len(set(group.values())) != 2:
        return ()
    built = {n: np.array(m.bounding_box()).reshape(2, 3) for n, m in assembly.parts}
    cast = [c.bounds for c in shells.split(sent)]
    free = dict(built)          # one casting, one part: a part delivered twice must not stand for a missing one
    for c in cast:
        name = next((n for n, b in free.items() if np.abs(c - b).max() <= WORN_MATCH_MM), None)
        if name is None:
            return ()
        del free[name]
    if free:
        return ()
    out = []
    for g in sorted({group[n] for n in built}):
        boxes = np.array([b for n, b in built.items() if group[n] == g])
        out.append(tuple(float(v) for v in boxes[:, 1].max(0) - boxes[:, 0].min(0)))
    return tuple(out) if len(out) == 2 else ()


def assembly_failures(order: Order, assembly, said: list | None = None) -> list[str]:
    """CHECKLIST "Worn": separate castings and a bracelet's links move freely and cannot come apart. An order is one
    thing, or two earrings; a swivel ring's pins are bench.swivel's to check; a single-body bangle has no links."""
    pair = order.kind in ('earrings', 'cufflinks')
    things = order.bodies if order.swivel else 2 if pair else 1
    if assembly is None:
        needed = order.bodies > things or (order.kind == 'bracelet' and not order.bangle)
        return [f'links: not measured: {order.bodies} castings and nothing says how they hang. Give Piece.assembly, a '
                'cad.bracelets.model.Piece(kind, parts, size_mm, target_mm, hardware=[bought pins and rings], '
                'links=[(a, b), ..])'] if needed else []
    if pair:    # the two of the pair hang on nothing but their own ear
        failures = bracelet_check.body_failures(assembly) or (
            bracelet_check.clearance_failures(assembly) + bracelet_check.link_failures(assembly))
        if _groups(assembly) > things:
            failures.append(f'connected: the parts make {_groups(assembly)} separate things, a pair is {things}')
    else:
        failures = bracelet_check.assembly_failures(assembly)
    if len(assembly.parts) != order.bodies:
        failures.append(f'links: the order says {order.bodies} castings, the assembly has {len(assembly.parts)}')
    turned, how = hinge_failures(assembly)
    if said is not None:
        said += how
    return [f'assembly: {f}' for f in failures] + turned


def hinge_failures(assembly) -> tuple[list[str], list[str]]:
    """Every declared hinge turned (bench.hinge); a hinged bangle that declares none was not turned and is not signed."""
    if assembly is None:
        return [], []
    if not assembly.hinges:
        said = ['hinge: a hinged piece declares no hinge (model.Piece.hinges): it was not turned']
        return (said, []) if assembly.kind == 'bangle_hinged' else ([], [])
    found = [hinge.check(assembly, h) for h in assembly.hinges]
    return [f for failing, _ in found for f in failing], [n for _, notes in found for n in notes]


def _quality(metal: trimesh.Trimesh, as_set: trimesh.Trimesh | None, stones, kind: str, karat: int, analysed=None,
             bodies: int = 1) -> dict:
    """The quality gate on the delivered metal; with claws cast open, "are the stones held" on the set form.
    analysed: castability's report on `metal`, so the gate does not measure it a second time; None: it measures."""
    if as_set is None:
        return quality.gate(metal, list(stones), kind=kind, karat=karat, castability=analysed)
    claws.check_written(as_set, metal, stones, bodies)
    cast = quality.gate(metal, kind=kind, karat=karat, castability=analysed, cut_by=list(stones),
                        checks=tuple(c for c in quality.CHECKS if c != 'stones'))
    held = quality.gate(as_set, list(stones), kind=kind, karat=karat, checks=('stones',))
    parts = (cast, held)
    failing = [f for part in parts for f in part['failing']]
    return {'verdict': 'escalate' if failing else 'pass', 'failing': failing,
            'rejects': [r for part in parts for r in part['rejects']]}


def built_differs(built: trimesh.Trimesh, sent: trimesh.Trimesh, order: Order, made_by: dict, analyse_built) -> list[str]:
    """What the written file does not share with the mesh in memory, by name. analyse_built: castability.analyse of the built
    mesh, or what makes it; made only when the two already differ, as it costs a second analysis."""
    a, b = export.stl_topology(built), export.stl_topology(sent)
    va, vb = abs(float(built.volume)), abs(float(sent.volume))
    said = [f'{name} {a[key]} -> {b[key]}' for name, key in (('shells', 'bodies'), ('open edges', 'boundary'))
            if a[key] != b[key]]
    if abs(va - vb) > 1e-3 * va:
        said.append(f'volume {va:.2f} -> {vb:.2f} mm3')
    if not said:
        return []
    field = (analyse_built() if callable(analyse_built) else analyse_built)[1]
    was, now = (t['measures'].get('wall') for t in (machines.table(built, order, field), made_by))
    if was and now and abs(was['mm'] - now['mm']) > 0.01:
        said.append(f"thinnest wall {was['mm']:.3f} -> {now['mm']:.3f} mm")
    return [f'built mesh and written file differ (judged on the written file): {", ".join(said)}']


def expected(order: Order, reading, grams: float | None = None,
             built_length_mm: float | None = None, castings: tuple = ()) -> final_check.Expected:
    """What the final gate holds the files against. reading: final_check.ReadStones counted on the photo."""
    category = 'earring' if order.kind == 'earrings' else order.kind      # final_check names one of the pair
    return final_check.Expected(
        category, order.bodies, order.inner_diameter_mm, order.karat, order.colour, reading, grams,
        cast_in_place=order.before_casting, open_shank=order.open_shank, swivel=order.swivel, bangle=order.bangle,
        length_mm=order.length_mm, chain_bought_mm=order.chain_bought_mm, wall_mm=order.wall_mm, hollow=order.hollow,
        piece_type=order.piece_type,
        built_length_mm=built_length_mm,         # measured here, never Order.built_length_mm: a script's claim
        castings=castings)


PLAY_REACH_MM = 3.0      # no joint of a jewellery chain pulls out further


def straight_length(assembly, sent: trimesh.Trimesh | None = None) -> tuple[float, float] | None:
    """(length, play). A chain cast laid straight along X (cad.bracelets.chain): pulled taut, as a jeweller measures it, it is its span
    end to end, plus the play of every joint between the cast links, plus the bought clasp. None: not such a run.
    sent: the written STL, whose bodies are then the links measured; the assembly gives only the bought end fittings."""
    bodies = [m for _, m in (*assembly.parts, *assembly.hardware)]
    box = np.array([m.bounding_box() for m in bodies])
    mid = (box[:, :3] + box[:, 3:]) / 2
    if np.ptp(mid[:, 1:], axis=0).max() > 0.05 * np.ptp(mid[:, 0]):
        return None
    cast = [m for _, m in assembly.parts]
    overhang = 0.0                  # how far the bought end fittings reach past the cast links
    if sent is not None:
        overhang = float(np.ptp(box[:, [0, 3]]) - np.ptp(np.array([m.bounding_box() for m in cast])[:, [0, 3]]))
        cast = [seats.trimesh_to_manifold(b) for b in shells.split(sent)]
    links = sorted(cast, key=lambda m: m.bounding_box()[0])
    plays: dict = {}
    for a, b in zip(links, links[1:]):
        key = bracelet_check.shape_key(a, b)
        if key not in plays:
            try:
                plays[key] = chain.joint_play(a, b, PLAY_REACH_MM)
            except BraceletError:       # two links that overlap or do not hold each other: no length can be read
                return None
    clasp = ends.LOBSTER_MM if any('clasp' in b['item'] for b in assembly.bought) else 0.0
    ends_of = np.array([m.bounding_box() for m in (links if sent is not None else
                                                   [m for _, m in (*assembly.parts, *assembly.hardware)])])
    play = float(sum(plays[bracelet_check.shape_key(a, b)] for a, b in zip(links, links[1:])))
    return float(ends_of[:, 3].max() - ends_of[:, 0].min() + overhang + play + clasp), play


JOINT_AGREE_MM = 1.0     # the stated joints and the metal's own contacts must give one length
TOUCH_MM3 = 1e-6         # two solids that share this much have touched
FILED_AGREE_MM = 0.05    # a body in the written file stands where the assembly has it


def worn_length(assembly, sent: trimesh.Trimesh | None = None) -> tuple[float, float] | None:
    """(length, play) of a linked assembly, mm, as a shop measures it: unclasped, laid flat, pulled straight, end to
    end with the clasp; play is how much of that is the joints' slack. Laid straight: straight_length. Curved:
    joint_length. None: not measured (fewer than 8 bodies, or neither way applies)."""
    bodies = [m for _, m in (*assembly.parts, *assembly.hardware)] if assembly is not None else []
    if len(bodies) < 8:
        return None
    if held_by_bought(assembly):
        return run_length(assembly, sent) or joint_length(assembly)
    if (straight := straight_length(assembly, sent)) is not None:
        return straight
    return joint_length(assembly)


def held_by_bought(assembly) -> bool:
    """Do bought pins or chain hold the cast bodies to one another? Then the straight ruler for links cast through one
    another (straight_length) does not apply."""
    return any(b['item'] in ('hinge pin wire', 'cable chain') for b in assembly.bought)


def run_length(assembly, sent: trimesh.Trimesh | None = None) -> tuple[float, float] | None:
    """cad.bracelets.taut on a run laid along X; with `sent`, on the written file's bodies, each of which must be the
    assembly's part where it stands."""
    if not assembly.links:
        return None
    mid = np.array([np.reshape(m.bounding_box(), (2, 3)).mean(0) for _, m in (*assembly.parts, *assembly.hardware)])
    if np.ptp(mid[:, 1:], axis=0).max() > 0.05 * np.ptp(mid[:, 0]):
        return None
    if sent is not None:
        bodies = [seats.trimesh_to_manifold(b) for b in shells.split(sent)]
        boxes = np.array([m.bounding_box() for m in bodies])
        if len(bodies) != len(assembly.parts):
            return None
        filed = []
        for name, m in assembly.parts:
            off = np.abs(boxes - np.array(m.bounding_box())).max(axis=1)
            if off.min() > FILED_AGREE_MM:
                return None
            filed.append((name, bodies[int(off.argmin())]))
        assembly = replace(assembly, parts=filed)
    return taut.measure(assembly)


def loop_length(assembly, sent: trimesh.Trimesh | None = None) -> float | None:
    """The pulled-straight length the order is compared with (worn_length)."""
    got = worn_length(assembly, sent)
    return None if got is None else got[0]


def play_line(length: float, play: float) -> str:
    return f'{length:.0f} mm pulled straight; {play:.1f} mm play'


def joint_length(assembly) -> tuple[float, float] | None:
    """(pulled length, play): the closed line through the joints the builder states, plus what each joint pulls out.
    Believed only if the metal bears it out: the pairs make
    one loop, every point lies within reach of both its bodies, and the line through the places where the metal itself
    touches, each body turned from its neighbour until it does, has the same length (JOINT_AGREE_MM).
    None: no joints, or they are not borne out."""
    joints = getattr(assembly, 'joints', None) or []
    onward = {a: b for a, b, _ in joints}
    if len(joints) < 8 or len(onward) != len(joints):
        return None
    order, name = [], joints[0][0]
    while name in onward and name not in order:
        order.append(name)
        name = onward[name]
    if len(order) != len(joints) or name != order[0]:
        return None
    solids = dict(assembly.parts)
    point = {a: np.array(p, float) for a, _, p in joints}
    before = {b: a for a, b in onward.items()}
    centre = np.mean(list(point.values()), 0)
    normal = np.linalg.svd(np.array(list(point.values())) - centre)[2][2]       # of the plane the loop lies in
    said, touched, play = [], [], 0.0
    for a in order:
        b, at = onward[a], point[a]
        if a not in solids or b not in solids:
            return None
        probe = m3d.Manifold.sphere(0.05, 8).translate(at.tolist())
        if any((solids[n].hull() ^ probe).volume() <= 0 for n in (a, b)):
            return None
        if (contact := _contact(solids[a], solids[b], centre, normal, float(np.linalg.norm(at - centre)))) is None:
            return None
        said.append(at)
        touched.append(contact[0])
        # b was pulled along the loop, which at a joint runs half the turn off each link; laid straight, the slack is
        # that much less
        into, out = at - point[before[a]], point[b] - at
        turn = np.arccos(np.clip(np.dot(into, out) / (np.linalg.norm(into) * np.linalg.norm(out)), -1, 1))
        play += contact[1] * math.cos(turn / 2)
    length, metal = (float(np.linalg.norm(np.diff([*line, line[0]], axis=0), axis=1).sum()) for line in (said, touched))
    return (length + play, play) if abs(length - metal) <= JOINT_AGREE_MM else None


def _contact(a: m3d.Manifold, b: m3d.Manifold, centre, normal, radius: float):
    """(where, how far): b, turned about the loop's middle away from a, pulls out this far (mm, to 0.002) and then
    bears on a here. None: it never does (not linked), or they already overlap."""
    if (a ^ b).volume() > 1e-4:
        return None

    def mid(m):
        return np.reshape(m.bounding_box(), (2, 3)).mean(0) - centre

    way = np.sign(np.dot(np.cross(mid(a), mid(b)), normal)) or 1.0

    def over(pulled):
        turn = Rotation.from_rotvec(normal * way * pulled / radius).as_matrix()
        return a ^ b.transform(np.c_[turn, centre - turn @ centre])

    hit = next((x for x in np.arange(0.02, PLAY_REACH_MM, 0.02) if over(x).volume() > 1e-4), None)
    if hit is None:
        return None
    low, high = max(hit - 0.04, 0.0), hit
    while high - low > 0.002:       # to the first touch: 1e-4 mm3 of bite would add 0.002 mm to every joint
        half = (low + high) / 2
        low, high = (low, half) if over(half).volume() > TOUCH_MM3 else (half, high)
    return np.reshape(over(hit).bounding_box(), (2, 3)).mean(0), float((low + high) / 2)


def _sheet_text(pdf) -> str:
    """The sheet's words as printed: PDF string escapes undone, runs of space joined."""
    text = re.sub(r'\\([0-7]{3}|.)', lambda m: chr(int(m[1], 8)) if len(m[1]) == 3 else m[1], final_check.pdf_text(pdf))
    return ' '.join(text.split())


def sheet_problems(pdf, sent: trimesh.Trimesh, stones, order: Order) -> list[str]:
    """What the finished spec sheet says that the written file and the order do not: the factory buys gold and stones
    by these figures. Weights and volume come from `sent`; carats are the sheet's own formula on the order's stones."""
    text, out = _sheet_text(pdf), []

    def numbers(pattern: str) -> list[float]:
        found = re.search(pattern, text)
        return [float(v) for v in found[1].split()] if found else []

    volume = abs(float(sent.volume))
    alloys = export.shown_metals(order.metal)
    grams = [volume * export.DENSITY[k] / 1000 for k in alloys]
    said = numbers(r'Est\. weight g((?: [\d.]+)+)')
    # 0.5 % and the sheet's own rounding: the STL's volume differs from the built mesh's by less
    if len(said) != len(grams) or any(abs(a - b) > .005 * b + .011 for a, b in zip(said, grams, strict=True)):
        out.append(f'sheet: weight says {said} g, the file weighs {[round(g, 2) for g in grams]} g')
    said = numbers(r'Metal volume ([\d.]+) mm')
    if not said or abs(said[0] - volume) > .005 * volume + .06:
        out.append(f'sheet: metal volume says {said} mm3, the file holds {volume:.1f} mm3')
    want = f"Metal {export.METALS[order.metal]['label']} · fineness {export.METALS[order.metal]['fineness']} "
    if want not in text:
        out.append(f'sheet: metal does not say "{want.strip()}", which was ordered')
    said = re.search(r'Overall size \(X x Y x Z\) ([\d.]+) x ([\d.]+) x ([\d.]+) mm', text)
    if not said or any(abs(float(a) - b) > .05 for a, b in zip(said.groups(), sent.extents, strict=True)):
        out.append(f'sheet: overall size says {said.groups() if said else None}, the file is '
                   f'{[round(float(e), 2) for e in sent.extents]} mm')
    if order.inner_diameter_mm:
        said = numbers(r'inner diameter ([\d.]+) mm')
        if not said or abs(said[0] - order.inner_diameter_mm) > .006:
            out.append(f'sheet: ring size says inner diameter {said} mm, the order {order.inner_diameter_mm:g} mm')
    rows = export.stone_table(stones)
    solid = ''.join(text.split())      # a long word wraps inside its cell: the row's words are compared with no spaces
    for r in rows:
        want = (f"{r['cut']} {r['size_mm']} {r['count']} {r['setting']} {r['material']} {r['set_in_wax']} "
                f"{r['ct_each']:.3f} {r['ct_total']:.3f}")
        if ''.join(want.split()) not in solid:
            out.append(f'sheet: stone row "{want}" (shape, size, count, setting, material, carats) is not on the sheet')
    want = f"Total {sum(r['count'] for r in rows)} {sum(r['ct_total'] for r in rows):.3f}" if rows else '(no stones)'
    if want not in text:
        out.append(f'sheet: stone total does not say "{want}"')
    return out


def rules_version() -> str:
    """Of the code and knowledge that decide a sign-off: a sign_off.json written under another one is outdated."""
    engine = Path(__file__).resolve().parents[1]
    expert = engine.parent / 'knowledge' / 'expert'
    files = [f for f in (*engine.rglob('*.py'), *expert.rglob('*.csv'), *expert.rglob('*.yaml'))
             if not f.name.startswith('test_')]
    h = hashlib.sha256()
    for f in sorted(files):
        h.update(f.relative_to(engine.parent).as_posix().encode() + b'\0' + f.read_bytes() + b'\0')
    return h.hexdigest()[:12]


def size_failures(order: Order, gate) -> list[str]:
    """A hung piece with no ordered size, or one the gate could not measure, is not signed off."""
    if order.kind in ('pendant', 'necklace', 'earrings', 'head_ornament') and order.length_mm is None:
        return ['size: not measured: the order has no size (Order.length_mm)']
    return [f'size: not measured: {r.reason}' for r in gate.results
            if r.name.endswith('.length') and r.status == 'warn' and r.value is None]


# the sizes a dress piece is worn at, mm: a cufflink's face across (retail listings run 10 to 25) and a tie bar's length
# (usually 35 to 55; a skinny tie takes 25, a wide one 57). Search snippets, low confidence.
DRESS_MM = {'cufflinks': (10.0, 25.0), 'tie_bar': (25.0, 57.0)}
DRESS_TOL_MM = 0.5


def dress_failures(order: Order, sent: trimesh.Trimesh) -> list[str]:
    """A cufflink's face (+Z out: the wider of X and Y, each casting) or a tie bar's length against the order."""
    if order.kind not in DRESS_MM:
        return []
    low, high = DRESS_MM[order.kind]
    if order.length_mm is None:
        return ['size: not measured: the order has no size (Order.length_mm)']
    if not low <= order.length_mm <= high:
        return [f'size: {order.length_mm:.0f} mm ordered, a {order.kind} is worn at {low:.0f} to {high:.0f} mm']
    parts = shells.split(sent) if order.kind == 'cufflinks' else [sent]
    largest = max(abs(p.volume) for p in parts)
    parts = [p for p in parts if abs(p.volume) > largest / 2]     # a chain link's rings are not faces
    got = [float(np.ptp(p.bounds, 0)[:2].max()) for p in parts]
    return [f'size: {g:.2f} mm, ordered {order.length_mm:.1f}: {g - order.length_mm:+.2f} mm off'
            for g in got if abs(g - order.length_mm) > DRESS_TOL_MM]


def kind_remarks(order: Order) -> list[str]:
    """What the bench is told about a head ornament, or about a piece held to another kind's rules. Remarks, not
    refusals: the ranges are what museum pieces measure, not what a body allows, and nothing sourced says more."""
    if order.kind != 'head_ornament':
        return [KIND_REMARKS[order.piece_type]] if order.piece_type in KIND_REMARKS else []
    name, seen, mm = order.piece_type.split('.')[1], HEAD_SEEN_MM[order.piece_type], order.length_mm
    said = [f'{name}: how it is held (loops, a bought comb or pins, a chain and hook) is not checked: ask and fit']
    if seen is None:
        said.append(f'{name}: no sourced size range, the ordered size is taken as it is')
    elif mm is not None and not seen[0] <= mm <= seen[1]:
        said.append(f'{name}: {mm:.0f} mm ordered, museum pieces measure {seen[0]:.0f} to {seen[1]:.0f}: measure the head')
    if name == 'comb':
        said.append('comb: teeth are better bought or hard sheet, soldered on; where cast and the photo leaves the size '
                    f'open, about 1.5 mm at the root to {COMB_TOOTH_MM} mm near a rounded tip (our choice; {COMB_TOOTH_MM} '
                    'mm is the free-wire floor, knowledge wax_printed_minimums, grade C)')
    return said


# a comb's tooth is a long free wire: the floor of knowledge/decisions/casting.yaml wax_printed_minimums (grade C)
COMB_TOOTH_MM = 1.0


def tooth_remarks(order: Order, table: dict) -> list[str]:
    """A comb's thinnest place under the free-wire floor, told on the sheet and not refused: the measure does not know a
    tooth from another part, and castability's own floor still refuses. table: machines.table of the written file."""
    measures = table['measures'] if order.piece_type == 'head_ornament.comb' else None
    found = [measures[q]['mm'] for q in ('wall', 'wire') if measures.get(q)] if measures else []
    if not found or min(found) >= COMB_TOOTH_MM:
        return []
    return [f'comb: thinnest place {min(found):.2f} mm, under the {COMB_TOOTH_MM} mm free-wire floor (knowledge '
            'wax_printed_minimums, grade C): if it is a tooth, it may bend; ask before casting it this fine']


def casting_failures(cast: dict) -> list[str]:
    """castability.analyse's report: the checks that stop the casting."""
    return [f'casting: {k}: {"; ".join(map(str, v.get("reasons") or []))}'
            for k, v in cast['checks'].items() if v['verdict'] == 'fail']


def count_failures(order: Order, stones) -> list[str]:
    """The piece holds as many stones as the reading of the photo counted, the hidden side's included."""
    if order.stone_counts is None:
        return []
    counted = sum(seen + inferred for seen, inferred in order.stone_counts.values())
    if len(stones) == counted:
        return []
    said = '; '.join(f'{name} {seen} seen + {inferred} inferred' for name, (seen, inferred) in order.stone_counts.items())
    return [f'stones: {len(stones)} in the piece, the reading of the photo counts {counted} ({said})']


PIN_PLACE_MM = 2.0      # round a pin's joint and catch, which are cast with the piece
HINGE_PLACE_MM = 1.5    # round a hinge's axis: its knuckles
HINGE_REACH_MM = 30.0   # of the axis each way from its origin


def working_places(order: Order, assembly) -> list[tuple]:
    """(name, a, b, mm) of the metal that moves or shuts, where a stray peg is refused (bench.stray_rods)."""
    out = []
    for h in getattr(assembly, 'hinges', None) or ():
        origin, axis = np.asarray(h.motion.origin, float), np.asarray(h.motion.axis, float)
        axis = axis / np.linalg.norm(axis)
        out.append(('on a hinge', origin - HINGE_REACH_MM * axis, origin + HINGE_REACH_MM * axis, HINGE_PLACE_MM))
    if order.pin is not None:
        at, up = np.asarray(order.pin.at, float), np.asarray(order.pin.up, float)
        end = at + order.pin.length * up / np.linalg.norm(up)
        out += [('at the pin\'s joint', at, at, PIN_PLACE_MM), ('at the pin\'s catch', end, end, PIN_PLACE_MM)]
    return out


def _delivered(metal, stones, order: Order, out_dir: Path, meta: dict, photo_stones, findings, fills, as_set,
               assembly, castings: tuple = (), late=None, named=()):
    """(files, grams, the gate's report on the written files). late, named: export.deliver's."""
    files = export.deliver(out_dir, metal, list(stones), meta, findings=list(findings), inlays=finish.fill_table(fills),
                           late=late, named=named)
    grams = round(abs(trimesh.load(files['stl']).volume) * weight.density(order.karat, order.colour) / 1000, 3)
    # None stones: the gate says they were not counted, and fails
    exp = expected(order, photo_stones, grams, loop_length(assembly, trimesh.load(files['stl'])),
                   tuple(c[1] for c in castings))           # declared castings are poured apart: drained each by itself
    exp = replace(exp, worn_mm=worn_earrings(order, assembly, trimesh.load(files['stl'])))
    # the quote checked is the one the manifest and spec sheet state, not one reckoned here from the same file
    stated = json.loads(Path(files['manifest']).read_text(encoding='utf-8'))['metal']
    exp = replace(exp, grams=stated['weights_g'][order.metal])
    _forget(metal, *exp.castings)                            # the gate reads a grid of 90 million cells beside them
    gate = final_check.check_files(files['stl'], files['3dm'], exp, manifest=files['manifest'], spec_pdf=files['pdf'])
    if as_set is not None and len(stones):
        final_check.judge_held_as_set(gate, as_set, list(stones))
    return files, grams, gate


CASTING_FILES = ('.stl', '.3dm', '.step', '.stp', '.iges', '.igs', '.obj', '.3mf')


def stale_castings(out_dir: Path, written) -> list[str]:
    """A casting file in the delivery folder that this run did not write (an earlier signing's): a caster could be sent
    it. Named, never deleted: the run did not make it."""
    ours = {Path(p).resolve() for p in written}
    return [f'delivery: {f.name} is a casting file this run did not write, and a caster could be sent it: move it out '
            'of the folder and sign again' for f in sorted(out_dir.iterdir())
            if f.is_file() and f.suffix.lower() in CASTING_FILES and f.resolve() not in ours]


def _no_solid(metal: trimesh.Trimesh, order: Order, out_dir: Path, remarks, why: str) -> dict:
    """The sign-off of a file that is not one closed solid: refused by name, nothing exported."""
    rep = {'castable': False, 'notes': [], 'findings': [], 'remarks': list(remarks), 'faces': len(metal.faces),
           'failing': [f'solid: the metal is not one closed solid (a hole, or a surface with no thickness): {why}',
                       *stale_castings(out_dir, ())],
           'grams': round(abs(metal.volume) * weight.density(order.karat, order.colour) / 1000, 3),
           'size_mm': np.ptp(metal.bounds, 0).round(2).tolist(), 'stone_plan': None, 'files': {}, 'machines': {},
           'camera': 'camera: not reached', 'rules': rules_version()}
    (out_dir / 'sign_off.json').write_text(json.dumps(rep, indent=1), encoding='utf-8')
    return rep


def _forget(*meshes) -> None:
    """Drops the tables that a mesh makes again when it is asked: 1.7 GB for 4 million facets."""
    for mesh in meshes:
        mesh._cache.clear(exclude={'face_normals', 'vertex_normals'})
    gc.collect()


def _alone(casting: trimesh.Trimesh, order: Order, karat: int, stones=()) -> tuple:
    """(castability, machine table) of one casting's written file."""
    cast, thick = castability.analyse(casting.triangles, kind=order.kind, karat=karat, scale=1.0, stones=list(stones))
    table = machines.table(casting, order, thick)
    cast['across_lines'] = across_lines(casting, (table['measures'] or {}).get('wall'), stones)
    return cast, table


def across_lines(metal: trimesh.Trimesh, wall: dict | None, stones) -> list[str]:
    """What the sheet adds to its wall figure when less metal stands straight across. That figure is the largest ball
    that covers a point (`bench.machines`), and a ball beside a narrow place covers it: r1's light signet read 0.86
    where a wire's valley left 0.63 mm to a drain's way. Told, not judged."""
    other = wall and castability.thinnest_across(metal.triangles, wall['mm'] - final_check.ACROSS_SAYS_MM, stones)
    if not other:
        return []
    return [f'thinnest metal straight across {other[0]:.2f} mm at {np.round(other[1], 1).tolist()}: the wall figure is the '
            'ball that fits, which reads a narrow place thick']


def taper_lines(cast: dict) -> list[str]:
    """The three thinnest tapering edges of castability.analyse's report, as the sheet says them."""
    return ['thin taper: may not fill, or breaks off as the wax is handled; check this spot on the wax '
            f"({t['mm']:.2f} mm, {t['deg']:.0f} degrees, {t['long']:.2f} mm long at {[round(v, 2) for v in t['at']]})"
            for t in (cast.get('thin_tapers') or ())[:3]]


def sign_off(metal: trimesh.Trimesh, stones, order: Order, out_dir, photo_stones=None, findings=(),
             assembly=None, fills=(), remarks=(), plated=(), as_set=None, holes: dict | None = None,
             camera: Camera | None = None, words: tuple = (), elements=None, parts: tuple = (),
             castings: tuple = (), builders: tuple | None = None, making: dict | None = None) -> dict:
    """Export the piece, read it back, run every check. photo_stones: final_check.ReadStones counted ON THE PHOTO, [] for
    a piece with none (None: nobody counted, and the piece is not signed off). findings: bought parts in
    place, (name, trimesh): on their own layer of the 3DM, never in the STL. assembly: the separate bodies of a bracelet
    and how they hold each other (cad.bracelets.model.Piece); `metal` is its parts together. fills: bench.finish.
    remarks: lines for the bench on the spec sheet. plated: Piece.plated, told to the factory on that sheet too.
    as_set: Piece.as_set, the metal with the claws pushed over (bench.claws). `metal` is what is cast and delivered; only
    whether the stones are held is judged on as_set, and it may differ from `metal` at the stones only.
    holes: bench.break_through.check, the holes of the build that the photo does not show (None: no photo, so the report
    says so). camera: Piece.camera; its stated error is printed, and warned of where it is large (camera_line).
    words: Piece.words, each read back from the written file (bench.words).
    parts: with order.joint, the castings ((name, mesh), ..) in place: each is judged alone and written beside the file.
    castings: Piece.castings, the files as cast ((name, mesh[, times]), ..) where that is not how the piece lies: each is
    judged alone. With parts or castings only they are castable: the whole piece's files are named NOT FOR CASTING.

    Each finished stage is kept in <out_dir>.checks (bench.check_cache): a run that was stopped goes on where it was.
    elements: the reading's; with them bench.standard's notes are added (never a failure).
    making: agent/MAKING_YAML.md, for the working guide (bench.guide); None: the file of agent/pieces/<design>/."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    builders = tuple(remarks if builders is None else builders)    # as the builder wrote them: the engine adds its own lines
    karat = int(order.karat.rstrip('k'))
    try:                            # first: a surface that is no solid stops the fit and the gate, by no named line
        seats.trimesh_to_manifold(metal)
    except ValueError as e:
        return _no_solid(metal, order, out_dir, remarks, str(e))
    stones = stone_plan.marked(stones, order.stone, order.before_casting)
    plan = stone_plan.plan(metal, stones, order.stone, karat, order.colour, order.before_casting)
    meta = {'design': order.design, 'metal': order.metal, 'cast_bodies': order.bodies}
    if order.inner_diameter_mm:
        meta['inner_diameter_mm'] = order.inner_diameter_mm
    if order.length_mm:
        meta['length_mm'] = order.length_mm
    if plan['casting']:
        meta['casting'] = plan['casting']                      # boxed on the spec sheet
    elif stones:
        meta['notes'] = (factory_notes.standard_casting(karat, order.colour, True) + '. Steps: '
                         + ' > '.join(plan['steps']))
    remarks = (*remarks, *(line for line in detail.unchecked() if line not in remarks))   # not left to the builder
    counted = None if photo_stones is None else final_check.count_line(len(stones), sum(g.count for g in photo_stones))
    if counted:                                             # on the sheet, and below in the notes the judges read
        remarks = (*remarks, f'stones: {counted}')
    if (worn := worn_length(assembly)) is not None:       # what a shop will measure, and how much of it is slack
        remarks = (*remarks, play_line(*worn))
    if blind := nicks.unjudged(metal):              # an open line until a judge has seen those parts
        remarks = (*remarks, f'nicks not judged by measuring on: {blind}; and nowhere when wider than 0.6 mm. Look at '
                             'them on the metal at 1000 px or more before casting')
    if order.seal:
        remarks = (*remarks, *lettered.remarks(words))        # the factory is told the face is mirrored
    if as_set is not None and len(stones):          # what the setter cuts away by hand, and what it leaves of each claw
        density = weight.density(order.karat, order.colour)
        remarks = (*remarks, *check_cache.Kept(out_dir.with_name(out_dir.name + '.checks'))(
            'bearings', (metal, as_set, stones, density), lambda: claws.bearing_remark(as_set, metal, stones, density)))
        remarks = (*remarks, *held.gold_lines(metal, as_set, stones))      # whoever drew the set state
    if as_set is None and len(stones):
        remarks = (*remarks, f"set state not drawn: {len(stones)} stone{'s' * (len(stones) != 1)} set, no picture of "
                             'the setting made from the cast gold')
    remarks = (*remarks, *kind_remarks(order))
    seen_by, unsure = ('camera: none given to the sign-off', False) if camera is None else camera_line(camera)
    print(seen_by)
    # the early check, on the built mesh: the written file is judged below
    try:                                   # the loose parts are gold too: in every weight, apart from the castings
        (bought_g, other), unweighed = split.bought_parts(order, metal, findings), []
        missed = split.not_weighed(assembly, metal, findings, fills)
    except ValueError as why:
        bought_g, other, missed, unweighed = 0.0, [], [], [str(why)]
    remarks = (*remarks, *(f'bought part {name}: {said}, {grams:.2f} g, not gold: not in the gold weight' for name, said, grams in other))
    if missed:
        remarks = (*remarks, f'weight: not in the weight (in the worn assembly, in no findings): {", ".join(missed)}')
    if order.joint and parts:
        remarks = (*remarks, f"cast in {len(parts)} parts ({', '.join(n for n, _ in parts)}), then {order.joint}: set the "
                             'stones marked set before a part first, join, then the rest')
        remarks = (*remarks, *split.sheet(order, split.given_plan(order, parts), stones, bought_g))     # weights, seams, order of work
    cast_as = None
    if castings:
        cast_as = split.propose(SimpleNamespace(metal=metal, order=order, castings=castings), reasons=[])
        remarks = (*remarks, f'cast as {len(cast_as.parts)} files ({", ".join(n for n, _ in cast_as.parts)})',
                   *split.sheet(order, cast_as, stones, bought_g), *swivel.sheet(order))      # a bush is a finding: in bought_g
    remarks = (*remarks, *(f'closing plate: {name}: {how} in all round, dressed flush and polished, no seam to be seen or felt'
                           for name, how in order.closed_by))
    failing_closed = [f'closed_by: {name} is no bought part' for name, _ in order.closed_by if name not in dict(findings)]
    if bought_g:
        poured_mm3 = (sum(abs(m.volume) * t for (_, m), t in zip(cast_as.parts, cast_as.times or (1,) * len(cast_as.parts)))
                      if castings else abs(metal.volume))
        remarks = (*remarks, split.gold_line(order, poured_mm3 * weight.density(order.karat, order.colour) / 1000, bought_g))
    alone = cast_as.parts if castings else parts if order.joint and parts else (('', metal),)
    remarks = (*remarks, *razor_fins.remarks(alone))
    analyse = functools.partial(castability.analyse, metal.triangles, kind=order.kind, karat=karat, scale=1.0,   # mm
                                stones=list(stones))
    kept = check_cache.Kept(out_dir.with_name(out_dir.name + '.checks'))
    # first, while nothing else is held: it analyses the built mesh once more, and killed a run of 4 million facets at its end
    beside_designers = kept('standard', (metal, elements), lambda: standard.sign_off_lines(metal, elements)) if elements else []
    _forget(metal)
    early = kept('early', (metal, stones, order.kind, karat), analyse) if karat > 18 else None    # soft gold: its warnings go on the spec sheet, which is written first
    soft = [w['text'] for w in early[0].get('karat_warnings') or []] if early else []
    remarks = (*remarks, *closures.sheet(order, assembly))
    told = [*remarks, *finish.plating_lines(plated), *soft, *([seen_by] if unsure else [])]
    if order.chain_bought_mm:
        told.append(f'bought chain {order.chain_bought_mm:g} mm (not in the file) + cast part {order.length_mm:g} mm = '
                    f'{order.chain_bought_mm + order.length_mm:g} mm')
    if order.kind == 'ring':
        wall = final_check.check_wall(metal, expected(order, None))
        if order.wall_mm or wall.status == final_check.WARN:
            told.append(wall.reason)
    if told:
        meta['warnings'] = told
    cut = bool(castings) or bool(order.joint and parts)
    plan_cut = cast_as if castings else split.given_plan(order, parts) if cut else None
    how = how_made.build(order, metal, plan_cut, stones, findings, assembly, plated, fills, builders, meta)
    picture = out_dir / f'{order.design} PARTS APART.png'
    apart = how.pop('apart')       # the named bodies of one file, where no castings are declared
    if cut or apart:               # drawn before the delivery: the spec sheet carries it
        shown = apart or plan_cut
        if castings:
            at = split.places(SimpleNamespace(metal=metal, order=order, castings=castings, assembly=assembly))
        else:
            at = {name: [point] for (name, _), point in
                  zip(parts or shown.parts, split.joins_at([part for _, part in parts or shown.parts]))}
        split.apart(metal, shown.parts, at, shown.times or (1,) * len(shown.parts), picture)
        how['picture'] = picture.name
    how['guide'] = f'{order.design}_how_to_make.pdf'      # named on the sheet, written when the files have their names
    meta['how'] = how
    remarks = (*remarks, *how['remarks'])
    given = (metal, stones, order, out_dir, meta, photo_stones, findings, fills, as_set, assembly,
             cast_as.parts if castings else ())                     # as poured: 'as built' is its bodies here

    fitted = [f for _, f in findings] + [seats.manifold_to_trimesh(m) for _, m in getattr(assembly, 'hardware', None) or ()]
    front = (0.0, 0.0, 1.0) if camera is None else tuple(float(v) for v in camera.rot[2])
    near_of = working_places(order, assembly)

    def pegs(built, written, placed) -> tuple:
        """(failing, remarks, notes) of what the cleaning added to `built` (bench.stray_rods)."""
        return kept('pegs', (built, written, placed, stones, fitted, front, near_of),
                    lambda: stray_rods.judge(built, written, placed, stones, fitted, front, near_of))

    @functools.cache
    def own_files() -> list:
        """(name, the part as its file is written, its castability, its machine table, the rods' (failing, remarks)) of each
        casting file, where the piece is in parts."""
        out = []
        with tempfile.TemporaryDirectory() as tmp:
            for i, (name, part) in enumerate(plan_cut.parts if cut else ()):
                path = Path(tmp) / f'{i}.stl'
                clean, laid = export.clean_for_stl(part, named=[(name, *part.bounds)])
                export.export_stl(clean, path)
                mesh = trimesh.load(path)
                out.append((name, mesh, *kept(f'casting{i}', (mesh, stones, order.kind, karat), lambda: _alone(mesh, order, karat, stones)),
                            pegs(part, mesh, laid.get('placed', []))[:2]))
                _forget(part, mesh)
        return out

    def measured(sent) -> tuple:
        """(castability, its field, the machine table) of the written file."""
        cast, field = kept('analysis', (sent, stones, order.kind, karat), lambda: castability.analyse(
            sent.triangles, kind=order.kind, karat=karat, scale=1.0, stones=list(stones)))   # mm
        return cast, field, kept('machines', (sent, order), lambda: machines.table(sent, order, field))

    own_files()                     # before the delivery, which holds the whole piece three times over

    def late(stl, placed) -> list[str]:
        """What the sheet says that only the written file can tell."""
        if cut:             # by the castings: the whole is never poured, and measuring it here takes 16 GB at 4 million facets
            tables = {name: table for name, _, _, table, _ in own_files()}             # the sheet leads with the worst part
            return [machines.said(machines.of_parts(tables))] + [
                f'part {name}: {line}' for name, _, cast, table, (refused, told) in own_files()
                for line in (machines.said(table), *cast['across_lines'], *tooth_remarks(order, table), *taper_lines(cast),
                             *castability.caster_lines(cast), *refused, *told)] + held.sheet_lines(metal, stones)
        written = trimesh.load(stl)
        cast, _, made = measured(written)
        refused, told, _ = pegs(metal, written, placed)
        across = kept('across', (written, stones, order), lambda: across_lines(written, (made['measures'] or {}).get('wall'), stones))
        return [machines.said(made), *across, *tooth_remarks(order, made), *taper_lines(cast), *castability.caster_lines(cast), *refused,
                *told, *held.sheet_lines(written, stones)]

    named = ([(n, *np.reshape(m.bounding_box(), (2, 3))) for n, m in assembly.parts] if assembly is not None
             else [(n, *m.bounds) for n, m in parts])         # for a refusal to say which part
    files, grams, gate = kept('files', (*given, parts),
                              lambda: _delivered(*given, late=late, named=named),
                              wrote=lambda r: [v for v in r[0].values() if isinstance(v, (str, Path)) and Path(v).is_file()])
    # everything below is judged on the file the caster gets; the built mesh only warned the spec sheet (soft gold)
    sent = trimesh.load(files['stl'])                                 # read once, shared
    cast, field, made_by = measured(sent)
    remarks = (*remarks, *taper_lines(cast))
    cleaning = json.loads(Path(files['manifest']).read_text(encoding='utf-8'))['stl_integrity']['cleaning']
    peg_faults, peg_remarks, peg_notes = pegs(metal, sent, cleaning.get('placed', []))
    remarks = (*remarks, *peg_remarks)
    qual = kept('quality', (sent, as_set, stones, order.kind, karat),
                lambda: _quality(sent, as_set, stones, order.kind, karat, cast, order.bodies))
    differs = built_differs(metal, sent, order, made_by, early or analyse)
    del field                                                        # its last reader; 1.8 GB for 4 million facets
    failing = [] if castings else casting_failures(cast)      # declared castings are judged each, below
    failing += [] if qual['verdict'] == 'pass' else [quality.summary(qual)]
    failing += peg_faults
    failing += [r.line() for r in gate.results if r.status == 'fail']
    failing += size_failures(order, gate)
    failing += count_failures(order, stones)
    claw_bad, claw_said = claw_size.judge(sent, stones, karat)
    failing += claw_bad
    failing += held.gold_refusal(metal, as_set, stones) if as_set is not None else []
    failing += lean.refusal(as_set, stones) if as_set is not None else []
    failing += [f'stones: {problem}' for problem in plan['problems']]
    if photo_stones is None:
        failing.append('stones: nobody said how many the photo shows: give sign_off photo_stones=[] if none are seen, '
                       "else photo_stones=[final_check.ReadStones('centre', 'round', 1, size), ...]")
    crowded, near = stone_gap.problems(stones)
    failing += crowded
    worn_said: list[str] = []
    faults, still_open = gem_fit.check(metal, stones, as_set, worn_said)
    failing += [f'stones: {line}' for line in (*faults, *still_open)]
    joint_notes, before_solder, turned = [], [], []                # can a setter get in, on the last mesh
    written, part_machines = [], {}
    if order.joint:
        unsound, joint_notes = joint.check(sent, parts, order.joint)
        failing += unsound
    elif parts:
        failing.append(f"joint: {len(parts)} parts given and the order names no joint")
    # each part is its own casting: judged alone, and the stones set before it goes on read without it
    for name, mesh, alone, table, (refused, told_of) in own_files():
        written.append((name, mesh))
        failing += [f'part {name}: {line}' for line in refused]
        remarks = (*remarks, *(f'part {name}: {line}' for line in told_of))
        # the joined piece can hide what a printer or caster refuses in one casting
        part_machines[name] = table
        failing += [f'part {name}: {line}' for line in machines.no_route(table)]
        failing += [f'part {name}: {line}' for line in casting_failures(alone)]
        failing += [f"part {name}: nick: {n['depth_mm']:.3f} mm deep at {n['at']}" for n in nicks.find(mesh)[:3]]
        _forget(mesh)
    if order.joint:
        shut, places = joint.setter_room(sent, stones, written)
        failing += shut
    else:
        places = setter.room(sent, stones, as_set)
        shut, before_solder = setter.problems(sent, stones, as_set, places)
        failing += [f'setter: {line}' for line in shut]
    # one casting where parts are needed is refused, by its reason (bench.split)
    as_made = SimpleNamespace(metal=sent, order=order, stones=stones, findings=findings, assembly=assembly, parts=parts,
                              as_set=as_set, castings=castings)
    reasons = split.needed(as_made, cast=cast, shut=[] if order.joint else shut,
                           drain=next((r for r in gate.results if r.name == 'hollow.drain'), None))
    failing += [f'split: {r.why}' for r in reasons if r.forces and r.route == 'both']
    failing += sorted({p for s in stones for p in s.extra.get('photo_problems', ())})     # bench.pave: clicks not kept
    _forget(metal, sent, *(m for c in (*castings, *written) for m in c[1:2]))     # closures.check takes 4.4 GB more at 4 million facets
    failing += assembly_failures(order, assembly, turned) + finish.fill_problems(metal, fills, findings)
    failing += finish.bought_problems(metal, fills, findings)
    rippled, unmeasured = _ripple(sent, order, elements)
    failing += rippled
    failing += sheet_problems(files['pdf'], sent, stones, order)
    # seal is named only for a seal order: a bench.words that cannot read one raises, rather than read it as plain text
    failing += lettered.problems(sent, words, order.ordered_text, **({'seal': True} if order.seal else {}))
    if order.swivel:
        failing += swivel.problems(metal, findings, order)
    if order.kind == 'pendant':
        failing += check_bail(sent, order.bail)
    failing += dress_failures(order, sent)
    if order.kind == 'brooch':
        failing += brooch_failures(sent, order.pin, findings, grams, karat)
    # what opens, closes or moves does so, answered from the written metal
    stuck, moving = closures.check(sent, order, assembly, findings, castings)
    failing += stuck + unweighed
    holes = holes or {'problems': [], 'notes': ['holes through the outside were not checked against a photo']}
    remarks = (*remarks, *holes.get('remarks', ()))
    failing += [f'holes: {problem}' for problem in holes['problems']]
    if holes.get('unchecked'):      # a photo was given and could not be compared
        failing.append(f"holes: not measured: {holes['unchecked']}")
    failing += [] if castings else machines.no_route(made_by)
    failing += failing_closed
    failing += facets.unfinished()
    failing += [f"nick: {n['depth_mm']:.3f} mm deep, {n['across_mm']:.2f} mm across, in a plain face at {n['at']}"
                for n in nicks.find(sent)[:5]]
    # what the caster is warned of is measured on each casting where there are several, never on the joined body
    poured = [(f'part {name}: ', alone) for name, _, alone, _, _ in own_files()] if cut else [('', cast)]
    notes = [f'{who}casting: {k}: {"; ".join(map(str, v.get("reasons") or []))}'
             for who, report in poured for k, v in report['checks'].items() if v['verdict'] == 'warn']
    if cut:                                        # nobody casts the joined body: what a casting can do is of the parts
        made_by = machines.of_parts(part_machines)
    notes[:0] = [machines.said(made_by), *(f'part {name}: {machines.said(table)}' for name, table in part_machines.items())]
    notes += peg_notes
    notes += [r.line() for r in gate.results if r.status == 'warn']
    if photo_stones is not None and not photo_stones:
        notes.append('no stones seen in the photo')
    if counted:
        notes.append(f'stones: {counted}')
    notes += split.said(sent, reasons) + (swivel.remarks(metal, findings, order) if order.swivel else [])
    notes += [f'setter: {line}' for line in (*before_solder, *setter.close_calls(places), setter.tightest(places)) if line] + joint_notes + turned
    notes += holes['notes'] + near + soft + [f'{who}{line}' for who, report in poured for line in report['risky']]
    # a piece cast in parts has no measures of the whole: each casting's short cuts are its own
    measured_as = [(f'part {name}: ', table) for name, table in part_machines.items()] if cut else [('', made_by)]
    notes += claw_said + flat_wells.notes(sent, stones)
    notes += [who + line for who, table in measured_as for line in machines.short_line(table.get('measures') or {})]
    notes += worn_said + differs + ([seen_by] if unsure else []) + unmeasured
    notes += moving + under_stone.said(sent, [quality._export_stone(s) for s in stones], order.hollow)
    if cut:     # the casters' files are the parts; the whole piece stays for looking at, under a name that says so
        plain = split.write(plan_cut, order, out_dir, joined=False)
        for kind in ('stl', '3dm'):
            to = out_dir / f'{order.design} {split.JOINED}.{kind}'
            Path(files[kind]).replace(to)
            files = {**files, kind: to}
        files = {**files, **{f'stl_{name}': path for name, path in plain.items()}}
        files['parts_picture'] = picture
    if apart:
        files['parts_picture'] = picture
    if making is None:
        held_at = guide.ROOT / 'agent' / 'pieces' / order.design / 'making.yaml'
        making = yaml.safe_load(held_at.read_text(encoding='utf-8')) if held_at.is_file() else {}
    worn_parts = [(name, seats.manifold_to_trimesh(m)) for name, m in getattr(assembly, 'hardware', None) or ()]
    casts = tuple(plan_cut.parts) if cut else ()
    names = {name: Path(files.get(f'stl_{name}', files['stl'])).name for name, _ in casts or (('piece', None),)}
    record = {'files': files, 'findings': [name for name, _ in (*findings, *worn_parts)], 'remarks': list(remarks)}
    weight_of = 'light' if out_dir.name.startswith('lightweight') else 'standard'       # bench.versions' folders
    wrong = [f'making.yaml: {line}' for line in (making_file.problems(making, record, weight_of) if making else ['there is none'])]
    written_guide = guide.write(
        SimpleNamespace(order=order, metal=metal, parts=casts, times=plan_cut.times if cut else None, files=names,
                        findings=(*findings, *worn_parts), stones=stones, assembly=assembly, fills=fills, plated=plated,
                        stls={name: files[f'stl_{name}'] for name, _ in casts if f'stl_{name}' in files}),
        making, out_dir / how['guide'], lacking=[*how['missing'], *wrong], weight=weight_of)
    files['how_to_make'] = written_guide['path']
    notes += [f'working guide: {line}' for line in written_guide['missing']]
    notes += beside_designers + [f'how made: {line}: {how_made.MISSING}' for line in how['missing']]
    written = [v for v in files.values() if isinstance(v, (str, Path))]
    ours = {Path(v).resolve() for v in written}
    old = [f for f in out_dir.iterdir() if f.is_file() and f.resolve() not in ours]     # stale_castings names these
    failing += [f'delivery: {line}' for line in split.parcel_problems(out_dir, remarks, order, cut, builders, refused=old,
                                                                    piece=as_made)]
    failing += stale_castings(out_dir, written)
    rep = {'castable': not failing and gate.passed, 'failing': failing, 'notes': notes, 'grams': grams,
           'bought_g': round(bought_g, 3),
           'findings': [name for name, _ in findings], 'remarks': list(remarks),
           'faces': len(metal.faces), 'size_mm': np.ptp(metal.bounds, 0).round(2).tolist(),
           'stone_plan': plan,
           'files': {k: str(v) for k, v in files.items() if isinstance(v, (str, Path))}}
    rep['machines'] = made_by
    if cut:
        rep['part_machines'] = part_machines
    rep['setter'] = [{k: v for k, v in r.items() if k != 'touches'} for r in places]
    rep['camera'] = seen_by
    rep['rules'] = rules_version()
    (out_dir / 'sign_off.json').write_text(json.dumps(rep, indent=1), encoding='utf-8')
    return rep
