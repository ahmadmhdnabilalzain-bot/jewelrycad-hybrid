"""Does a finished model have to be more than one casting, where is it cut, and what does the bench do with the parts?

    reasons = split.needed(piece)               # piece: bench.piece.Piece; cast=, shut= what a sign-off already measured
    split.verdict(piece, reasons)               # 'one casting' | 'must be split' | 'already in parts'
    plan = split.propose(piece, reasons)        # bodies it already has, or a cut at a line of the design, with peg and seat
    split.write(plan, piece.order, out)         # '<design> PART 1 OF 2 ..stl' in casting position, the joined one named so
    split.sheet(piece.order, plan)              # parts list with weights, joining plan

A reason `forces` when one casting is wrong; route 'mould' reasons hold only for wax injected in a rubber mould (printed
wax or resin is route 'both': it holds either way). checklist.sign_off refuses on the forcing reasons of route 'both' and
notes the mould's. Which route the caster uses is not known, so both are answered.

A casting's mesh.metadata['faces'] is the builder's words for which way a part faces that turns in its place.
A piece that declares its castings (Piece.castings: (name, mesh as cast[, times cast[, ((what, solid), ..)]]), the last
naming in the casting's own place what is added or left out for the bench) is judged on THOSE files, in their pose, and
each must have the shape of the body it stands for; how it lies worn is the sign-off's matter (collision and play), not this module's.

Limits, and where each comes from:
    0.3 mm between bodies of one casting file   knowledge/decisions moving_clearance (A), findings.MIN_CLEARANCE
    build volumes, flasks                       bench.machines (printer_profiles.yaml, casting_machines.yaml)
    feeding, drains, sealed hollows, stones     the checks that already measure them (castability, final_check, setter)
    peg, seat, solder film, thinnest seam       OUR JUDGEMENT, marked below: no sourced number
NOT MEASURED: a polished face that no tool reaches once joined (no sourced tool size for a buff); what moves in a single
solid with no assembly (it cannot be told from the mesh: declare it).
"""
from __future__ import annotations

import itertools
import math
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from scipy import ndimage
from scipy.spatial import cKDTree
from scipy.signal import fftconvolve
from scipy.optimize import linprog

import castability
import export
import final_check
import findings
import mesh_rays
import seats
import weight

from . import joint as joining
from . import machines, setter
import shells

GAP = findings.MIN_CLEARANCE    # 0.3: nearer than this, two bodies of one file are one casting
GAP_TOL = 0.005                 # as cad.bracelets.check reads a gap
SPECK_MM3 = 0.05                # a smaller loose body is debris, refused elsewhere
# our judgement, no source (agent/skills/assembly.md: "no sourced clearance")
PEG_MM = 1.6                    # the flower ring's peg in the skill's worked example
PEG_LEAST_MM = 0.8
PEG_WALL_MM = 0.6               # metal left round the seat
PEG_LONG_MM = 1.5
SEAT_DEEPER_MM = 0.1            # room for solder under the peg's end: the faces around it touch
SOLDER_MM = 0.1                 # solder film counted on a joint: the skill's "0.1 mm or less" [C]
SEAM_LEAST_MM = 0.8             # a cut through anything narrower leaves no face to solder
SEAM_MPA = 350   # casting_rules.csv cast.join.solder_strength and .laser_strength: a dental standard's floor
LASER_DEPTH_MM = 0.3   # how deep a laser weld goes in from the edge it reaches: our figure, no row gives one
SEAM_LOAD_N = 49       # a 5 kg snag: our load
TURN_DEG = 15.0                 # a part that turns this far either way without meeting metal is not located (our figure)
SOLDER_GAP_MM = 0.05            # faces this near are held by the solder (lead's rule)
STEP_MM = 0.25                  # the planes tried
PAIRS = ('earrings', 'cufflinks')
NEAR_MM = 0.4                   # unsoldered bodies this near are taken to move until the builder says (lead's rule)
MOVES_BY_NAME = re.compile(r'hinge|snap', re.I)      # a bought part so named moves; a brooch's pin stem is not one
MOVING = ('hinged bangle', 'locket', 'link bracelet', 'lever back', 'omega')      # kinds that move (founder's list)
MOULD_GRID = 240                # rays across the longest side
SHADED_TOLD = 0.01
SLIVER_MM3 = 1e-3               # what a cut leaves along coincident faces
GRID = 200                      # lattice points along the two widths together, at most (threaded)
VOLUME_OFF = 0.15               # only castings this near a body's volume are laid on it
SHAPE_MM = 0.05                 # our judgement: farther than this from its body, a casting is another part, unless the
                                # declaration names what was added or left out there
SHAPE_POINTS = 2000
MOVED_MM = 0.05                 # a body this far from its place in the assembly is laid out for casting
JOINED = 'JOINED - NOT FOR CASTING'
AS_BUILT = 'as built'            # Piece.castings: the metal's own bodies are the castings, in place
# words that say CAST parts are joined. 'joint' alone does not: a hinge is one, and so is a bought post's solder;
# nor does 'a bought part'. There the piece decides (JOINT_WORD, _faces_to_join)
SPEAKS_OF_PARTS = re.compile(r'\b(parts|castings|join(?:s|ed|ing)?|weld\w*)\b', re.I)
JOINT_WORD = re.compile(r'\bjoints?\b', re.I)
NAMES_A_FILE = re.compile(r'[\w.-]+\.(?:stl|3dm|step|obj)\b', re.I)

ORDER_OF_WORK = (               # agent/skills/assembly.md "Order of work"
    'cast each part', 'clean the sprues and fit the parts dry', 'pre-polish every face the joint will hide',
    'set the stones marked to be set before a part goes over them', 'join: {join}', 'polish', 'set the other stones',
    'finish: fit bought pins, springs and posts last')


@dataclass(frozen=True)
class Reason:
    kind: str                   # moves, colour, bought, hollow, drain, feeding, stones, size, mould
    why: str
    at: tuple | None
    source: str
    forces: bool = True
    route: str = 'both'         # 'mould': only where the wax is injected in a rubber mould


@dataclass(frozen=True)
class Plan:
    parts: tuple                # ((name, trimesh), ..) each one closed casting, where it lies in the piece
    joint: str | None           # 'soldered', 'assembled' (fitted, free to move), None: one casting, or a pair's two
    steps: tuple
    seams: tuple                # (name, name, mm2) of each soldered face
    unsolved: tuple             # what no cut here solves: the builder's to change
    joints: tuple = ()          # (name, name) of each joint between parts, where known
    times: tuple = ()           # how often each part's file is cast, () = once each
    whole: object = None        # the joined model where the parts do not lie in it (declared castings, as cast)


# ------------------------------------------------------------------------------------------------- what the piece is

def _given(piece) -> tuple:
    parts = getattr(piece, 'parts', ())
    return tuple(parts) if piece.order.joint and parts else ()


def _bodies(metal: trimesh.Trimesh) -> list[tuple[str, m3d.Manifold]]:
    """The separate castings of a mesh with no assembly, largest first."""
    out = seats.trimesh_to_manifold(metal).decompose()
    out = sorted((b for b in out if b.volume() > SPECK_MM3), key=lambda b: (-round(b.volume(), 3), b.bounding_box()))
    return [(f'casting_{i:02d}', b) for i, b in enumerate(out, 1)]


def _entries(piece) -> list:
    given = getattr(piece, 'castings', ())
    return [] if given == AS_BUILT else list(given)


def _declared(piece) -> list[tuple[str, trimesh.Trimesh, int]]:
    """Piece.castings as (name, mesh as cast, times cast). The word 'as built': each body of the metal, where it lies."""
    given = getattr(piece, 'castings', ())
    if given == AS_BUILT:
        given = [(name, seats.manifold_to_trimesh(b)) for name, b in _bodies(piece.metal)]
    return [(c[0], c[1], c[2] if len(c) > 2 else 1) for c in given]


def _shells(name: str, m: trimesh.Trimesh) -> list[tuple[str, m3d.Manifold]]:
    """The bodies of one declared file as its mesh holds them: two that run into one another stay two."""
    found = [c for c in shells.split(m) if c.volume > SPECK_MM3]
    return [(name if len(found) == 1 else f'{name}:{i}', seats.trimesh_to_manifold(c)) for i, c in enumerate(found, 1)]


def _sample(m: trimesh.Trimesh) -> np.ndarray:
    """Points of the skin: its corners (a small feature has them) and an even spread."""
    corners = m.vertices[:: max(1, len(m.vertices) // SHAPE_POINTS)]
    return np.vstack([corners, trimesh.sample.sample_surface(m, SHAPE_POINTS, seed=0)[0]])


def _skin(m: trimesh.Trimesh, about) -> tuple[np.ndarray, np.ndarray]:
    """(points from `about`, their areas) that integrate any polynomial up to the fifth power over the skin exactly
    (Dunavant's seven-point rule), so a moment does not depend on how the skin is cut into triangles."""
    s15 = math.sqrt(15)
    rows, weights = [(1 / 3, 1 / 3, 1 / 3)], [9 / 40]
    for a, w in (((6 - s15) / 21, (155 - s15) / 1200), ((6 + s15) / 21, (155 + s15) / 1200)):
        rows += [(1 - 2 * a, a, a), (a, 1 - 2 * a, a), (a, a, 1 - 2 * a)]
        weights += [w] * 3
    points = np.einsum('qk,tkx->tqx', np.array(rows), np.asarray(m.triangles)).reshape(-1, 3)
    return points - about, np.outer(m.area_faces, weights).ravel()


def _own_frame(m: trimesh.Trimesh) -> tuple[np.ndarray, np.ndarray] | None:
    """(centre, axes as rows) that any turned and shifted copy of the mesh shares: from two uneven moments of its skin.
    None: the shape is too even to give them (then its axes and their turns are tried)."""
    r, w = _skin(m, m.center_mass)
    rr = (r * r).sum(1)
    u, v = ((w * rr ** k) @ r / w.sum() for k in (1, 2))
    if np.linalg.norm(u) < 1e-6:
        return None
    x = u / np.linalg.norm(u)
    y = v - (v @ x) * x
    if np.linalg.norm(y) < 1e-6 * max(np.linalg.norm(v), 1.0):
        return None
    y /= np.linalg.norm(y)
    return m.center_mass, np.array([x, y, np.cross(x, y)])


def _turns(a: np.ndarray, b: np.ndarray):
    """Rigid moves (never a mirror) that may lay point cloud a on b: as it lies, then axis on axis, each way round and
    by eighths about each, for a body with two axes alike."""
    ca, cb = a.mean(0), b.mean(0)
    frame = lambda p, c: np.linalg.svd(p - c, full_matrices=False)[2]
    fa, fb = frame(a, ca), frame(b, cb)

    def move(turn):
        out = np.eye(4)
        out[:3, :3], out[:3, 3] = turn, cb - turn @ ca
        return out

    yield move(np.eye(3))
    for order in itertools.permutations(range(3)):
        for signs in itertools.product((1, -1), repeat=3):
            turn = fb.T @ (np.diag(signs) @ fa[list(order)])
            if np.linalg.det(turn) > 0:
                yield move(turn)
    for k in range(3):
        for eighth in range(1, 8):
            spin = trimesh.transformations.rotation_matrix(eighth * math.pi / 4, fb[k])[:3, :3]
            yield move(spin @ fb.T @ (fa * np.sign(np.linalg.det(fa) * np.linalg.det(fb))))


def _differs(cast: trimesh.Trimesh, body: trimesh.Trimesh, additions) -> tuple[float, tuple | None, np.ndarray]:
    """(mm, where on the body) of the largest difference between the casting laid on the body and the body, the places
    the declaration names as added or left out at the bench apart. additions: solids in the casting's own place."""
    a, b = _sample(cast), _sample(body)
    tree = cKDTree(b)
    pick = a[:: max(1, len(a) // 400)]
    mine, theirs = _own_frame(cast), _own_frame(body)
    exact = []
    if mine and theirs:
        exact = [np.eye(4)]
        exact[0][:3, :3] = theirs[1].T @ mine[1]
        exact[0][:3, 3] = theirs[0] - exact[0][:3, :3] @ mine[0]

    def moves():
        # as it lies first, then by the two own frames, both unfitted: a fit slides a casting along its own curve
        yield np.eye(4)
        yield from exact
        starts = sorted([*exact, *_turns(a, b)],
                        key=lambda t: float(np.median(tree.query(trimesh.transform_points(pick, t))[0])))[:6]
        for start in starts:
            move = trimesh.registration.icp(pick, b, initial=start, reflection=False, scale=False, max_iterations=40)[0]
            for _ in range(2):          # then on the skin itself, not its points
                near = trimesh.proximity.closest_point(body, trimesh.transform_points(pick, move))
                keep = near[1] <= max(float(np.quantile(near[1], 0.8)), 1e-9)
                move = trimesh.registration.procrustes(pick[keep], near[0][keep], reflection=False, scale=False)[0]
            yield _settled(cast.vertices, body.vertices, move)

    best = (math.inf, None, None)
    for move in moves():
        back = np.linalg.inv(move)
        worst = (0.0, None)
        # each skin's points against the other: (distance from, the same points on the body, and where the casting lies)
        for other, asked, on_body, in_cast in ((body, trimesh.transform_points(a, move), trimesh.transform_points(a, move), a),
                                               (cast, trimesh.transform_points(b, back), b, trimesh.transform_points(b, back))):
            # a few points at a time: laid wrongly, each point has thousands of triangles to ask, gigabytes at once
            gone = np.concatenate([trimesh.proximity.closest_point(other, asked[k:k + 250])[1]
                                   for k in range(0, len(asked), 250)])
            over = np.flatnonzero(gone > SHAPE_MM)
            if len(over) and additions:
                named = np.zeros(len(over), bool)
                for solid in additions:
                    named |= trimesh.proximity.signed_distance(solid, in_cast[over]) > -SHAPE_MM
                over = over[~named]
            if len(over) and gone[over].max() > worst[0]:
                i = over[np.argmax(gone[over])]
                worst = (float(gone[i]), tuple(np.round(on_body[i], 2).tolist()))
        if worst[0] < best[0]:
            best = (*worst, move)
        if best[0] <= SHAPE_MM:
            break
    return best


def _print(m: trimesh.Trimesh) -> tuple:
    """A fingerprint of a shape that no turn or shift changes and a mirror does (when the shape has a hand)."""
    r, w = _skin(m, m.center_mass)
    c = (r * w[:, None]).T @ r / w.sum()
    rr = (r * r).sum(1)
    u, v = ((w * rr ** k) @ r / w.sum() for k in (1, 2))
    hand = float(np.linalg.det(np.array([u, v, c @ u])))
    hand = 0 if abs(hand) < 1e-6 * (np.linalg.norm(u) ** 2 * np.linalg.norm(v) * np.linalg.norm(c) + 1e-12) else np.sign(hand)
    return (round(float(m.volume), 2), round(float(m.area), 2), *np.round(np.linalg.eigvalsh(c), 2).tolist(), int(hand))


def _light(solid: m3d.Manifold) -> trimesh.Trimesh:
    return seats.manifold_to_trimesh(solid.simplify(SHAPE_MM / 10))


def _left_out(piece, found_as: list | None = None, laid: list | None = None) -> list[tuple[str, m3d.Manifold, str]]:
    """(name, body, why) of the model's bodies that no declared casting has the shape of, matched one to one."""
    assembly = getattr(piece, 'assembly', None)
    model = list(assembly.parts) if assembly is not None else _bodies(piece.metal)
    named = {c[0]: [a for _, a in c[3]] for c in _entries(piece) if len(c) > 3}
    spare = [(name, b, named.get(name.rsplit(':', 1)[0], ()))
             for name, m, times in _declared(piece) for name, b in _shells(name, m) * times]
    out, seen, light = [], {}, {}
    def shape_of(solid):
        if id(solid) not in light:
            mesh = _light(solid)
            light[id(solid)] = (mesh, _print(mesh))
        return light[id(solid)]
    for name, body in sorted(model, key=lambda p: -p[1].volume()):
        v = body.volume()
        shape = np.array(body.bounding_box())
        order = sorted(range(len(spare)), key=lambda i: (np.abs(np.array(spare[i][1].bounding_box()) - shape).max() > 1e-3,
                                                        abs(spare[i][1].volume() - v)))
        nearest, found = None, False
        for i in order:
            cname, casting, adds = spare[i]
            if abs(casting.volume() - v) > VOLUME_OFF * v:
                continue
            if _near(casting, body, 0.0) and (casting - body).volume() + (body - casting).volume() < 1e-6:
                gone = (0.0, None, np.eye(4))          # the very body, where it lies
            else:
                (cast_mesh, cast_is), (body_mesh, body_is) = shape_of(casting), shape_of(body)
                key = (cast_is, body_is, id(adds))
                if key not in seen:
                    seen[key] = _differs(cast_mesh, body_mesh, adds)
                gone = seen[key]
            if gone[0] <= SHAPE_MM:
                spare.pop(i)
                found = True
                if laid is not None:
                    laid.append((casting, gone[2], body))
                if found_as is not None:
                    found_as.append((cname, body))
                break
            if nearest is None or gone[0] < nearest[0]:
                nearest = (gone[0], gone[1], cname)
        if not found:
            why = (f'nearest in shape is {nearest[2]}, {nearest[0]:.2f} mm off at {nearest[1]}' if nearest
                   else 'none is near its size')
            out.append((name, body, why))
    return out


def _files(piece) -> list[list[tuple[str, m3d.Manifold]]]:
    """The bodies of each casting file as delivered: the declared castings, the given parts, else everything in one."""
    if _declared(piece):
        return [_shells(name, m) for name, m, _ in _declared(piece)]
    if _given(piece):
        return [[(name, b) for _, b in _bodies(m)] for name, m in _given(piece)]
    assembly = getattr(piece, 'assembly', None)
    if assembly is None:
        return [_bodies(piece.metal)]
    return [_laid_out(assembly, piece.metal) or list(assembly.parts)]


def _laid_out(assembly, metal) -> list[tuple[str, m3d.Manifold]]:
    """The file's own bodies where it lays the assembly's parts apart (a locket's lid beside its case), named by volume.
    [] unless the file holds a body for each part and one of them lies elsewhere: parts that touch, or that the file
    shows as worn, are judged as the assembly has them."""
    left, out, moved = [b for _, b in _bodies(metal)], [], False
    if len(left) != len(assembly.parts):
        return []
    off = lambda b, part: float(np.abs(np.subtract(b.bounding_box(), part.bounding_box())).max())
    far = lambda b, part: float(np.abs(np.subtract(b.bounding_box(), part.bounding_box()).reshape(2, 3).mean(0)).sum())
    stayed = {}
    for name, part in assembly.parts:               # what lies where the assembly has it is that part
        for b in left:
            if off(b, part) <= MOVED_MM and abs(b.volume() - part.volume()) <= VOLUME_OFF * part.volume():
                stayed[name] = b
                left.remove(b)
                break
    for name, part in sorted(assembly.parts, key=lambda p: -p[1].volume()):
        if name in stayed:
            out.append((name, stayed[name]))
            continue
        body = min(left, key=lambda b: (round(abs(b.volume() - part.volume()), 2), far(b, part)))
        if abs(body.volume() - part.volume()) > VOLUME_OFF * part.volume():
            return []
        left.remove(body)
        out.append((name, body))
        moved |= off(body, part) > MOVED_MM
    return out if moved else []


def _near(a: m3d.Manifold, b: m3d.Manifold, reach: float) -> bool:
    x, y = np.reshape(a.bounding_box(), (2, 3)), np.reshape(b.bounding_box(), (2, 3))
    return bool((x[0] - reach < y[1]).all() and (y[0] - reach < x[1]).all())


def close_pairs(bodies, reach: float = GAP) -> list[tuple[float, str, str, tuple]]:
    """(gap, name, name, where) of every two bodies nearer than `reach`, the nearest first."""
    out = []
    for (na, a), (nb, b) in itertools.combinations(bodies, 2):
        if not _near(a, b, reach) or (gap := a.min_gap(b, reach)) >= reach - GAP_TOL:
            continue
        x, y = np.reshape(a.bounding_box(), (2, 3)), np.reshape(b.bounding_box(), (2, 3))
        at = (np.maximum(x[0], y[0]) + np.minimum(x[1], y[1])) / 2      # the middle of where their boxes meet
        out.append((float(gap), na, nb, tuple(np.round(at, 2).tolist())))
    return sorted(out)


def _filled(a: m3d.Manifold, b: m3d.Manifold, pitch: float) -> list[tuple[np.ndarray, np.ndarray]]:
    """Each solid as (grid of points inside it, the grid's first index), both on ONE lattice: b is read beside a, a
    whole number of steps along X, so no sub-step shift comes between them."""
    one, two = (np.asarray(seats.manifold_to_trimesh(m).triangles, float) for m in (a, b))
    away = math.ceil((max(one[..., 0].max(), two[..., 0].max()) - min(one[..., 0].min(), two[..., 0].min())) / pitch) + 3
    crossings, at = mesh_rays.lattice(np.vstack([one, two + (away * pitch, 0, 0)]), pitch)
    ray, z0, z1 = crossings.runs()
    cell = np.round((at - at[0]) / pitch).astype(int)
    nx, ny = cell.max(0) + 1
    low = int(np.floor(z0.min() / pitch))
    grid = np.zeros((nx, ny, int(np.ceil(z1.max() / pitch)) - low + 1), bool)
    for r, lo, hi in zip(ray, np.ceil(z0 / pitch).astype(int) - low, np.floor(z1 / pitch).astype(int) - low + 1):
        grid[cell[r, 0], cell[r, 1], lo:hi] = True
    out = []
    edge = int(cell[at[:, 0] <= one[..., 0].max() + pitch / 2, 0].max()) + 1
    for part, shift in ((grid[:edge], 0), (grid[edge:], edge - away)):
        inside = np.argwhere(part)
        first, last = inside.min(0), inside.max(0) + 1
        out.append((part[tuple(map(slice, first, last))], first + (shift, 0, 0)))
    return out


def threaded(a: m3d.Manifold, b: m3d.Manifold) -> bool:
    """Can the two not be taken apart: one goes through the other. Every place b could be shifted to is marked colliding
    or free at once (one convolution on a lattice); b is held when the free places round where it lies are walled in."""
    if not _near(a, b, 0.0):
        return False
    sizes = [np.ptp(np.reshape(m.bounding_box(), (2, 3)), 0) for m in (a, b)]
    pitch = max(float(sum(x.max() for x in sizes)) / GRID, min(0.2, float(min(x.min() for x in sizes)) / 8))
    (inside_a, at_a), (inside_b, at_b) = _filled(a, b, pitch)
    hits = fftconvolve(inside_a.astype(np.float32), inside_b[::-1, ::-1, ::-1].astype(np.float32)) > 0.5
    free = np.pad(~hits, 1, constant_values=True)
    here = at_b - at_a + inside_b.shape          # "not moved" in the padded grid: full correlation + 1 of padding
    if np.any(here < 0) or np.any(here >= free.shape):
        return False
    label = ndimage.label(free)[0]
    return bool(label[tuple(here)] != label[0, 0, 0])


def _size_refusal(size) -> str | None:
    size = [round(float(s), 1) for s in size]
    if not any(machines.fits_build(size, p['build_mm']) for p in machines.pattern_machines().values()):
        return f'{size} mm is larger than every printer\'s build volume'
    refused = [machines.flask_refusal(size, m) for m in machines.casting_data()['machines']]
    return refused[0] if all(refused) else None


# ------------------------------------------------------------------------------------------------- the rubber mould

def mould(metal: trimesh.Trimesh) -> dict:
    """What a two-part mould cannot be pulled from, along the best of the three axes: the share of the skin that has metal
    both above and below it on the way out. No sourced limit: rubber gives and is cut round, so this is told, not judged."""
    tri = np.asarray(metal.triangles, float)
    step = float(np.ptp(metal.bounds, 0).max()) / MOULD_GRID
    out = []
    for axis, order in (('x', [1, 2, 0]), ('y', [2, 0, 1]), ('z', [0, 1, 2])):
        ray, _, _ = mesh_rays.lattice(tri[:, :, order], step)[0].runs()
        runs = np.bincount(ray)
        runs = runs[runs > 0]
        out.append((float((runs - 1).sum() / max(runs.sum(), 1)), axis))
    shaded, axis = min(out)
    return {'axis': axis, 'shaded': round(shaded, 3)}


# ------------------------------------------------------------------------------------------------- must it be split

def _unsaid(piece) -> str | None:
    """A builder who names no style and declares nothing, though the piece shows something that moves: a bought hinge
    pin or snap, or two bodies nearer than NEAR_MM that no solder joins (the lead's rule; an assembly is a declaration
    of what moves too)."""
    order = piece.order
    if (_declared(piece) or _given(piece) or getattr(piece, 'assembly', None) is not None
            or getattr(order, 'swivel', False)):
        return None
    if found := [n for n, _ in piece.findings if MOVES_BY_NAME.search(n)]:
        return f'piece with a {found[0]}'
    if order.joint not in ('soldered', 'laser welded') and close_pairs(_bodies(piece.metal), NEAR_MM):
        return f'piece with two bodies under {NEAR_MM:g} mm apart and no solder'
    return None


def _undeclared(piece) -> str | None:
    """The kind of a piece that moves and says nothing of how: no assembly, castings, joined parts or bought part."""
    order = piece.order
    kind = getattr(order, 'style', None)
    if kind is None and (why := _unsaid(piece)):
        return why
    if kind is None and order.kind == 'bracelet' and not order.bangle:
        kind = 'link bracelet'
    declared = (getattr(piece, 'assembly', None) is not None or _declared(piece) or _given(piece) or piece.findings
                or getattr(order, 'swivel', False))
    return f'{kind}' if kind in MOVING and not declared else None


def needed(piece, cast: dict | None = None, shut: list | None = None, drain=None) -> list[Reason]:
    """Every reason for more than one casting, with its place. cast: castability.analyse's report of the metal; shut:
    bench.setter.problems' refusals; drain: the gate's 'hollow.drain' result. None: measured here."""
    order, out = piece.order, []
    given, files, declared = _given(piece), _files(piece), _declared(piece)
    for bodies in files:
        pairs = close_pairs(bodies)
        if pairs:
            gap, a, b, at = pairs[0]
            out.append(Reason('moves', f'{a} and {b} stand {gap:.3f} mm apart in one casting file, {GAP:g} mm is needed to '
                              f'cast them in place ({len(pairs)} such pair{"s" if len(pairs) > 1 else ""}). If they are cast apart, '
                              "declare the castings (Piece.castings, or 'as built' where each body is one)", at,
                              'knowledge/decisions moving_clearance; findings.MIN_CLEARANCE'))
        solids = dict(bodies)
        for (na, a), (nb, b) in itertools.combinations(bodies, 2):
            if threaded(a, b):
                at = tuple(np.round(np.mean(np.reshape(solids[nb].bounding_box(), (2, 3)), 0), 2).tolist())
                out.append(Reason('mould', f'{na} and {nb} go through one another: wax injected in a rubber mould cannot '
                                  'make them in one', at, 'agent/skills/assembly.md: rubber mould (judgement)', True, 'mould'))
                break
    if (kind := _undeclared(piece)) and not ('two bodies' in kind and any(r.kind == 'moves' for r in out)):
        out.append(Reason('undeclared', f'a {kind} moves and nothing is declared: what moves, and on what? (Order.style '
                          'with its assembly, castings, joined parts or bought part)', None, 'split.MOVING'))
    if getattr(piece, 'castings', ()) == AS_BUILT:          # in place, so what goes through another cannot be cast apart
        bodies = _bodies(piece.metal)
        if stuck := [(a, b) for (a, x), (b, y) in itertools.combinations(bodies, 2) if threaded(x, y)]:
            out.append(Reason('moves', f"{stuck[0][0]} and {stuck[0][1]} go through one another and are declared 'as built': "
                              'they never came apart. Give their castings as cast', None, 'Piece.castings'))
    if declared and (lost := _left_out(piece)):
        at = tuple(np.round(np.mean(np.reshape(lost[0][1].bounding_box(), (2, 3)), 0), 2).tolist())
        out.append(Reason('left out', f'{lost[0][0]} is in no declared casting of its shape ({len(lost)} such bod'
                          f'{"ies" if len(lost) > 1 else "y"} of the model): {lost[0][2]}', at, 'Piece.castings'))
    if getattr(order, 'second_colour', None) and not given and not declared:
        out.append(Reason('colour', f'two gold colours, {order.colour} and {order.second_colour}: one pour has one alloy',
                          None, 'agent/skills/assembly.md: what is cast apart'))
    for name, m in piece.findings:
        out.append(Reason('bought', f'{name}: bought, fitted at the bench and not part of any casting',
                          tuple(np.round(m.bounds.mean(0), 2).tolist()), 'the piece\'s findings', False))
    if order.chain_bought_mm:
        out.append(Reason('bought', f'chain {order.chain_bought_mm:g} mm: bought', None, 'Order.chain_bought_mm', False))
    if not given:       # each given part and declared casting is judged alone by the sign-off
        inner = [b for _, m in ([(n, m) for n, m, _ in declared] or [('', piece.metal)]) for b in shells.split(m) if b.is_watertight and b.volume < -SPECK_MM3]
        if inner:
            out.append(Reason('hollow', f'a closed hollow of {-inner[0].volume:.2f} mm3: investment and wax cannot leave it; '
                              'open a way or cast it in two', tuple(np.round(inner[0].bounds.mean(0), 2).tolist()),
                              'final_check: voids'))
        elif not declared and (drain := drain or final_check.check_drain(piece.metal)).status == final_check.FAIL:
            out.append(Reason('drain', drain.reason, None, 'final_check.check_drain (casting_rules cast.hollow.escape)'))
        if cast is None and not declared:
            cast = castability.analyse(piece.metal.triangles, kind=order.kind, karat=int(order.karat.rstrip('k')),
                                       scale=1.0)[0]
        flow = {} if declared else cast['checks'].get('flow', {})
        if flow.get('verdict') == 'fail':
            out.append(Reason('feeding', '; '.join(map(str, flow.get('reasons') or [])), None, 'castability: flow'))
    out += _stones(piece, given, shut)
    for name, size in ([(n, np.ptp(m.bounds, 0)) for n, m in given or [(n, m) for n, m, _ in declared]] or [('the piece', np.ptp(piece.metal.bounds, 0))]):
        if refused := _size_refusal(size):
            out.append(Reason('size', f'{name}: {refused}', None, 'bench.machines: build volumes and flasks'))
    return out


def _stones(piece, given, shut) -> list[Reason]:
    order, out = piece.order, []
    if given or _declared(piece):       # joint.setter_room and the sign-off read them
        return out
    for before in sorted({s.extra['set_before'] for s in piece.stones if s.extra.get('set_before')}):
        at = next(s.position for s in piece.stones if s.extra.get('set_before') == before)
        out.append(Reason('stones', f"stones are set before '{before}' closes over them: it is its own casting",
                          tuple(np.round(at, 2).tolist()), 'Stone.extra set_before'))
    if shut is None and piece.stones and not order.before_casting:
        later = [s for s in piece.stones if not s.extra.get('set_before')]
        shut = setter.problems(piece.metal, later, piece.as_set)[0] if later else []
    if shut:
        out.append(Reason('stones', f'no setter gets in ({shut[0]}): set it before the part over it goes on, or open the way',
                          None, 'bench.setter'))
    return out


def _groups(bodies, things: int) -> int:
    """How many castings come off the tree: bodies threaded through one another are one."""
    group = list(range(len(bodies)))
    for i, j in itertools.combinations(range(len(bodies)), 2):
        if group[i] != group[j] and threaded(bodies[i][1], bodies[j][1]):
            group = [group[i] if g == group[j] else g for g in group]
        if len(set(group)) <= things:
            break
    return len(set(group))


def verdict(piece, reasons) -> str:
    if any(r.kind == 'undeclared' for r in reasons):
        return 'declare what moves'
    if any(r.forces and r.route == 'both' for r in reasons):
        return 'must be split'
    if _given(piece):
        return 'already in parts'
    things = 2 if piece.order.kind in PAIRS else 1     # a pair is two things, one casting each
    if _declared(piece):
        return 'already in parts' if sum(t for *_, t in _declared(piece)) > things else 'one casting'
    bodies = _files(piece)[0]
    return 'already in parts' if len(bodies) > things and _groups(bodies, things) > things else 'one casting'


def said(metal: trimesh.Trimesh, reasons) -> list[str]:
    """Lines for a sign-off's notes: the rubber mould's answer (printed wax is judged by the refusals)."""
    out = [f'rubber mould: {r.why}' for r in reasons if r.route == 'mould']
    shaded = mould(metal)
    if shaded['shaded'] > SHADED_TOLD:
        out.append(f"rubber mould: {shaded['shaded']:.0%} of the skin is shaded from both halves pulled along "
                   f"{shaded['axis']}: the mould maker cuts round it, or it is cast apart or printed (no sourced limit)")
    return out or ['rubber mould: two halves reach the whole skin']


# ------------------------------------------------------------------------------------------------- where to cut

def _plane_cuts(piece, solid: m3d.Manifold, fit: bool):
    """(score, low, high, normal, offset) of each plane that may be a seam. The least score wins: first the seam seen from
    the camera's side, then the area to join, then nearest the middle. fit: each half must go on a printer and in a
    flask."""
    lo, hi = np.reshape(solid.bounding_box(), (2, 3))
    eye = np.array([0.0, 0.0, 1.0])
    if getattr(piece, 'camera', None) is not None:       # the camera looks along the third row of its turn
        eye = -np.asarray(piece.camera.rot, float)[2]
    for k in range(3):
        normal = np.eye(3)[k]
        for offset in np.arange(lo[k] + STEP_MM, hi[k] - STEP_MM / 2, STEP_MM):
            if any(abs(np.dot(s.position, normal) - offset) < max(s.dims) / 2 + STEP_MM for s in piece.stones):
                continue                                    # across a stone's seat
            high, low = solid.split_by_plane(normal.tolist(), float(offset))
            if any(len([b for b in half.decompose() if b.volume() > SPECK_MM3]) != 1 for half in (low, high)):
                continue
            if fit and any(_size_refusal(np.ptp(np.reshape(h.bounding_box(), (2, 3)), 0)) for h in (low, high)):
                continue
            face = _face(solid, normal, float(offset))
            if face.is_empty() or face.offset(-SEAM_LEAST_MM / 2, m3d.JoinType.Round).is_empty():
                continue                                    # a thin section
            # the seam's edge as far as the camera sees it: what of it lies on the near side of the metal there
            points = np.vstack([np.asarray(p) for p in face.to_polygons()])
            middle = points.mean(0)
            seen = _to_space(points - middle, normal, 0.0) @ eye > 0
            step = np.linalg.norm(np.diff(np.vstack([points, points[:1]]), axis=0), axis=1)
            score = (round(float(step[seen].sum()), 1), round(float(face.area()), 2),
                     abs(float(offset) - (lo[k] + hi[k]) / 2))
            yield score, low, high, normal, float(offset)


def _frame(normal) -> np.ndarray:
    """3x4 that turns `normal` to +Z."""
    z = np.asarray(normal, float) / np.linalg.norm(normal)
    x = np.cross([0.0, 1.0, 0.0] if abs(z[1]) < 0.9 else [1.0, 0.0, 0.0], z)
    x /= np.linalg.norm(x)
    return np.c_[np.vstack([x, np.cross(z, x), z]), np.zeros(3)]


def _face(solid: m3d.Manifold, normal, offset: float) -> m3d.CrossSection:
    return solid.transform(_frame(normal)).slice(offset)


def _to_space(points, normal, offset: float) -> np.ndarray:
    turn = _frame(normal)[:, :3]
    return np.c_[points, np.full(len(points), offset)] @ turn       # the inverse of a rotation is its transpose


def _widest_spot(face: m3d.CrossSection) -> tuple[np.ndarray, float]:
    """(middle, radius) of the largest circle in the section, to 0.02 mm."""
    low, high = 0.0, math.sqrt(face.area() / math.pi)
    while high - low > 0.02:
        half = (low + high) / 2
        if face.offset(-half, m3d.JoinType.Round).is_empty():
            high = half
        else:
            low = half
    core = face.offset(-low, m3d.JoinType.Round)
    largest = max(core.decompose(), key=lambda c: c.area())
    points = np.vstack([np.asarray(p) for p in largest.to_polygons()])
    return (points.min(0) + points.max(0)) / 2, low


def _peg(low: m3d.Manifold, high: m3d.Manifold, at: np.ndarray, radius: float, normal, offset: float):
    """(low with its seat, high with its peg), or None where no peg has room. The peg is round with one flat: one way only.
    at: the middle of the widest spot in the section's own two axes."""
    d = min(PEG_MM, 2 * (radius - PEG_WALL_MM))
    if d < PEG_LEAST_MM:
        return None
    flat = m3d.CrossSection.circle(d / 2, 48) - m3d.CrossSection.square((d, d)).translate((d * 0.3, -d / 2))
    back = np.c_[_frame(normal)[:, :3].T, np.zeros(3)]

    def bar(long: float) -> m3d.Manifold:         # from the seam down into the low part
        return flat.extrude(long).translate((*at, offset - long)).transform(back)

    for long in np.arange(PEG_LONG_MM, 0.45, -0.25):
        deep = bar(long + SEAT_DEEPER_MM + PEG_WALL_MM)
        if (deep - low).volume() < 1e-3:          # the floor under the seat stays in the metal
            return low - bar(long + SEAT_DEEPER_MM), high + bar(float(long))
    return None


def _whole(solid: m3d.Manifold) -> m3d.Manifold:
    solid = solid.as_original().simplify(1e-5)          # flaps of no thickness go
    return m3d.Manifold.compose([b for b in solid.decompose() if b.volume() > SPECK_MM3])


def _element_cut(piece, solid: m3d.Manifold, name: str):
    """(the rest, the element): parted at the element's own declared line."""
    element = dict(piece.element_metal).get(name)
    if element is None:
        return None
    own = seats.trimesh_to_manifold(element)
    rest, one = _whole(solid - own), _whole(solid ^ own)      # a shared face leaves slivers behind
    if min(rest.volume(), one.volume()) <= SPECK_MM3:
        return None
    return rest, one, own


def _cut(piece, reasons) -> tuple[list, list, list]:
    """(named parts, seams, unsolved) for a piece that is one body."""
    solid = seats.trimesh_to_manifold(piece.metal)
    second = getattr(piece.order, 'second_colour_of', None)
    befores = [s.extra['set_before'] for s in piece.stones if s.extra.get('set_before')]
    elements = [n for n, _ in piece.element_metal]
    name = next((n for n in (second, *befores) if n in elements), None)
    if name and (found := _element_cut(piece, solid, name)):
        rest, one, _ = found
        other = next((n for n in elements if n != name), 'body')
        boxes = np.reshape(rest.bounding_box(), (2, 3)), np.reshape(one.bounding_box(), (2, 3))
        # the seam is where the two boxes meet, square to the axis they are apart on
        apart = [max(boxes[1][0][k] - boxes[0][1][k], boxes[0][0][k] - boxes[1][1][k]) for k in range(3)]
        k = int(np.argmax(apart))
        up = boxes[1].mean(0)[k] > boxes[0].mean(0)[k]
        normal = np.eye(3)[k] * (1 if up else -1)
        offset = float(boxes[1][0][k] if up else -boxes[1][1][k])
        face = _face(one, normal, offset + 1e-4)
        parts = [(other, rest), (name, one)]
    else:
        fit = any(r.kind == 'size' for r in reasons)
        best = min(_plane_cuts(piece, solid, fit), key=lambda c: c[0], default=None)
        if second and not name:
            return [], [], [f"two colours: the piece declares no element '{second}' in element_metal to part it at"]
        if best is None:
            return [], [], ['no plane parts it that misses every stone seat and thin section']
        _, rest, one, normal, offset = best
        face = _face(solid, normal, offset)
        parts = [('lower', rest), ('upper', one)]
    at, radius = _widest_spot(face)
    pegged = _peg(parts[0][1], parts[1][1], at, radius, normal, offset) if not face.is_empty() else None
    unsolved = []
    if pegged:
        parts = [(parts[0][0], pegged[0]), (parts[1][0], pegged[1])]
    else:
        unsolved.append(f'no room for a peg at the seam of {parts[0][0]} and {parts[1][0]}: a plain butt joint does not locate')
    seams = [(parts[0][0], parts[1][0], round(float(face.area()), 2))]
    return parts, seams, unsolved


def _halves(solid: m3d.Manifold, neighbours: list) -> tuple | None:
    """(half, half, area) of a link cut by the plane with the smallest faces that leaves each half free of every
    neighbour: closed round them at the bench. None: no plane does."""
    box = np.reshape(solid.bounding_box(), (2, 3))
    best = None
    for k in range(3):
        normal, offset = np.eye(3)[k], float(box.mean(0)[k])
        halves = solid.split_by_plane(normal.tolist(), offset)
        if any(len([b for b in h.decompose() if b.volume() > SPECK_MM3]) != 1 for h in halves):
            continue
        area = float(_face(solid, normal, offset + 1e-4).area())
        if (best is None or area < best[2]) and not any(threaded(n, h) for n in neighbours for h in halves):
            best = (*halves, area)
    return best


def _open(bodies, joints: list) -> tuple[list, list, list, list]:
    """(parts, seams, [(whole, opened)] of each joint, joints left unsolved) for bodies threaded through one another:
    of each run every other link is cast in two halves and soldered closed round its neighbours."""
    solids = dict(bodies)
    near = defaultdict(set)
    for a, b in joints:
        near[a].add(b)
        near[b].add(a)
    colour, opened = {}, set()
    for start in (n for n, _ in bodies if n in near):
        if start in colour:
            continue
        colour[start], run = 0, [start]
        for a in run:                       # breadth first; the list grows as it is walked
            for b in sorted(near[a] - set(colour)):
                colour[b] = 1 - colour[a]
                run.append(b)
        opened |= set(min(([n for n in run if colour[n] == c] for c in (1, 0)), key=len))
    found = {n: h for n in opened if (h := _halves(solids[n], [solids[o] for o in near[n]]))}
    parts, seams = [], []
    for name, solid in bodies:
        if name in found:
            low, high, area = found[name]
            parts += [(f'{name}a', low), (f'{name}b', high)]
            seams.append((f'{name}a', f'{name}b', round(area, 2)))
        else:
            parts.append((name, solid))
    done = [(b, a) if a in found else (a, b) for a, b in joints if (a in found) != (b in found)]
    left = [(a, b) for a, b in joints if (a in found) == (b in found)]
    return parts, seams, done, left


def given_plan(order, parts) -> Plan:
    """The builder's own parts (order.joint) as a plan: their seams measured, their order of work."""
    parts = tuple(parts)
    seams = () if order.joint == 'assembled' else tuple(
        (a, b, round(sum(area for _, area in met), 2))
        for (a, x), (b, y) in itertools.combinations(parts, 2) if (met := joining._faces(x, y)))
    return Plan(parts, order.joint, _steps(order.joint), seams, (), tuple((a, b) for a, b, _ in seams))


def _steps(kind: str) -> tuple:
    join = {'soldered': 'solder or laser the seats, highest-melting solder first',
            'assembled': 'hang the moving parts on their pins and rings; a moving joint is never soldered (a jump ring is '
                         'soldered at its own opening only)',
            'laser welded': 'laser weld the seats'}[kind]
    return tuple(s.format(join=join) for s in ORDER_OF_WORK)


def propose(piece, reasons: list | None = None) -> Plan:
    """The fewest parts that solve every forcing reason. A piece with separate bodies gives each body its file; a single
    body is cut once, at a declared element's line, else on the plane whose seam the camera sees least."""
    reasons = needed(piece) if reasons is None else reasons
    asked = [r.why for r in reasons if r.kind == 'undeclared']         # nothing is cut until the builder answers
    forced = [r for r in reasons if r.forces and r.route == 'both' and r.kind != 'undeclared']
    unsolved, seams, parts, joint, through = [], [], [], None, []
    given = _given(piece)
    declared = _declared(piece)
    if declared:
        parts = tuple((n, m) for n, m, _ in declared)
        joint = piece.order.joint or 'assembled'
        times = tuple(t for *_, t in declared)
        if piece.castings == AS_BUILT and piece.order.kind in PAIRS and len(parts) == 2 and not piece.order.joint:
            return Plan(parts, None, (), (), (), times=times, whole=piece.metal)        # the left and the right one
        return Plan(parts, joint, _steps(joint) if sum(times) > 1 else (), (), (), times=times, whole=piece.metal)
    bodies = _files(piece)[0] if not given else []
    if given:
        parts = [(n, seats.trimesh_to_manifold(m)) for n, m in given]
        joint = piece.order.joint
    elif any(r.kind == 'moves' for r in forced):
        parts, joint = bodies, 'assembled'
        solids = dict(bodies)
        joints = [(a, b) for (a, x), (b, y) in itertools.combinations(bodies, 2) if threaded(x, y)]
        if any(threaded(solids[a], solids[b]) for _, a, b, _ in close_pairs(bodies)):
            parts, seams, through, left = _open(bodies, joints)
            joint = 'soldered' if seams else 'assembled'
            unsolved += [f'joint {a}-{b}: no plane opens either link; a pin fitted after casting is the builder\'s to '
                         f'model, or give the joint {GAP:g} mm' for a, b in left]
    elif forced and len(bodies) == 1:
        parts, seams, unsolved = _cut(piece, forced)
        joint = 'soldered' if parts else None
    if not parts:
        parts = bodies
        if not forced and len(bodies) > 1 and verdict(piece, reasons) == 'one casting' and piece.order.kind not in PAIRS:
            parts = [('piece', m3d.Manifold.compose([b for _, b in bodies]))]      # a linked run stays one casting
    named = tuple((f'{i:02d}_{_plain(n)}', seats.manifold_to_trimesh(m)) for i, (n, m) in enumerate(parts, 1))
    new = {old: new for (old, _), (new, _) in zip(parts, named)}
    through = [(a, b) for a, b in through if a in new]
    seams = tuple((new[a], new[b], area) for a, b, area in seams)
    steps = ()
    if len(named) > 1 and joint:
        steps = _steps(joint)
        steps += tuple(f'joint {new[a]} to {new[f"{b}a"]} and {new[f"{b}b"]}: the two halves are closed round '
                       f'{new[a]} and soldered at both faces' for a, b in through)
    elif forced:
        unsolved.append('one casting as built')
    joints = tuple((a, b) for a, b, _ in seams) if not through else tuple((new[a], new[f'{b}a']) for a, b in through)
    return Plan(named, joint, steps, seams, tuple(unsolved + asked), joints)


def _plain(name: str) -> str:
    """'casting_01' is a body with no name of its own."""
    base = name.rsplit('_', 1)[0] if name.rsplit('_', 1)[-1].isdigit() else name
    return ''.join(c if c.isalnum() else '_' for c in base).strip('_') or 'part'


# ------------------------------------------------------------------------------------------------- what is handed over

def _times(plan: Plan) -> tuple:
    return plan.times or (1,) * len(plan.parts)


def places(piece) -> dict[str, list]:
    """{casting name: the centres, on the piece as worn, of the bodies it stands for}."""
    found: list = []
    _left_out(piece, found)
    out: dict[str, list] = {}
    on = joins_at([seats.manifold_to_trimesh(body) for _, body in found])
    for (name, _), point in zip(found, on):
        out.setdefault(name.rsplit(':', 1)[0], []).append(point)
    return out


def joins_at(bodies: list) -> list:
    """For each body in its place, the point of its skin nearest the other bodies' middle: where its line is drawn to."""
    middles = np.array([b.bounds.mean(0) for b in bodies])
    out = []
    for i, body in enumerate(bodies):
        rest = np.delete(middles, i, 0).mean(0) if len(bodies) > 1 else middles[i]
        out.append(trimesh.proximity.closest_point(body, [rest])[0][0])
    return out


def apart(metal: trimesh.Trimesh, parts, at: dict, times, path: Path) -> list[dict]:
    """ONE picture: the whole piece above, each casting by itself below with its number, name and count, and a line from
    it to where it goes. Returns what was drawn: number, name, count, box of the part, and the line's end."""
    from PIL import Image, ImageDraw, ImageFont

    eye = np.array((1.0, 0.8, 1.0)) / np.linalg.norm((1.0, 0.8, 1.0))
    right = np.cross((0.0, 1.0, 0.0), eye)
    right /= np.linalg.norm(right)
    up = np.cross(eye, right)
    light = (eye + 0.6 * up + 0.3 * right) / np.linalg.norm(eye + 0.6 * up + 0.3 * right)
    cell, whole = 300, 700
    font = ImageFont.load_default(size=20)
    one = 0.8 * cell / max(float(np.ptp(np.stack([m.triangles @ right, m.triangles @ up], -1).reshape(-1, 2), 0).max())
                           for _, m in parts)      # px per mm, the same for every part
    across = max(3, min(len(parts), 5))
    width = max(across * cell, whole)
    img = Image.new('RGB', (width, whole + cell * -(-len(parts) // across) + 20), (255, 255, 255))
    pen = ImageDraw.Draw(img)

    def draw(m, middle, size, shade_of, scale=None):
        flat = np.stack([m.triangles @ right, -(m.triangles @ up)], -1)
        lo, hi = flat.reshape(-1, 2).min(0), flat.reshape(-1, 2).max(0)
        scale, centre = scale or 0.8 * size / max(hi - lo), (lo + hi) / 2
        seen = m.face_normals @ eye > 0
        for k in np.argsort((m.triangles @ eye).mean(1)):
            if seen[k]:
                tone = 0.25 + 0.75 * max(float(m.face_normals[k] @ light), 0.0)
                pen.polygon([tuple(q) for q in (flat[k] - centre) * scale + middle],
                            fill=tuple(int(c * tone) for c in shade_of))
        return lambda point: (np.array((point @ right, -(point @ up))) - centre) * scale + middle

    on_whole = draw(metal, np.array((width / 2, whole / 2)), whole, (235, 190, 90))
    out = []
    for i, ((name, mesh), count) in enumerate(zip(parts, times)):
        corner = np.array((i % across * cell, whole + i // across * cell))
        draw(mesh, corner + cell / 2, cell, (170, 170, 185), one)
        label = f'{i + 1}  {name}' + (f'  x{count}' if count > 1 else '')
        pen.text(tuple(corner + (8, 4)), label, fill=(0, 0, 0), font=font)
        start = corner + (cell / 2, 30)
        ends = [on_whole(np.asarray(p)) for p in at.get(name, ())] or [np.array((width / 2, whole / 2))]
        for end in ends:
            pen.line([tuple(start), tuple(end)], fill=(60, 90, 200), width=1)
            pen.ellipse([tuple(end - 4), tuple(end + 4)], fill=(60, 90, 200))
        out.append({'number': i + 1, 'name': name, 'count': count, 'mm_per_px': 1 / one,
                    'box': [int(corner[0]), int(corner[1]), int(corner[0] + cell), int(corner[1] + cell)],
                    'to': [int(round(float(v))) for v in ends[0]]})
    for c in out:                   # parts that meet at one place share one label: "1, 2"
        near = [o['number'] for o in out if math.dist(o['to'], c['to']) < 24]
        if near[0] == c['number']:
            pen.text((c['to'][0] + 6, c['to'][1] - 22), ', '.join(map(str, near)), fill=(0, 0, 0), font=font)
    img.save(path)
    return out


def _settled(points: np.ndarray, on: np.ndarray, move: np.ndarray) -> np.ndarray:
    """`move` settled on the corners two bodies share, where it has any: kept only if more of them then coincide."""
    tree = cKDTree(on)
    shared = lambda m: int((tree.query(trimesh.transform_points(points, m))[0] < 1e-3).sum())
    best, at = (shared(move), move), move
    for reach in (0.2, 0.05, 0.01, 0.01):
        gap, i = tree.query(trimesh.transform_points(points, at))
        if (near := gap < reach).sum() < 4:
            break
        at = trimesh.registration.procrustes(points[near], on[i[near]], reflection=False, scale=False)[0]
        if (n := shared(at)) > best[0]:
            best = (n, at)
    return best[1]


def _without(shell: m3d.Manifold, whole: m3d.Manifold, light: m3d.Manifold, body: m3d.Manifold,
             move: np.ndarray) -> m3d.Manifold:
    """`shell` less what `whole` lost to become `light`, cut where the shell lies on its body and laid back. The two are
    one shape there, so the fit is settled on their corners and these are made one: a hair's error would leave a skin over
    every pocket. The cut is written as (kept by the light metal) + (never in the whole): subtracting the lost metal
    instead ran along faces the two share and left flaps over the mouths, up to 0.9 mm out on the light bangle."""
    mesh, on = seats.manifold_to_trimesh(shell), seats.manifold_to_trimesh(body).vertices
    move = _settled(mesh.vertices, on, move)
    laid = trimesh.transform_points(mesh.vertices, move)
    gap, i = cKDTree(on).query(laid)
    laid[gap < 1e-3] = on[i[gap < 1e-3]]
    on_body = seats.trimesh_to_manifold(trimesh.Trimesh(laid, mesh.faces, process=False))
    cut = (on_body ^ light) + (on_body - whole)
    cut = m3d.Manifold.compose([p for p in cut.simplify(1e-4).decompose() if p.volume() > SLIVER_MM3])
    return cut.transform(np.linalg.inv(move)[:3])


def _without_films(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    """`mesh` without bodies of no volume. A cut can hold flat double faces in the one body it returns, which come apart
    only once it is a mesh, past `_without`'s own sliver filter: the walls, peg and split checks read them as metal."""
    while True:                                                # a mesh written again can part with more
        bodies = seats.trimesh_to_manifold(mesh).decompose()
        solid = [b for b in bodies if abs(b.volume()) > SLIVER_MM3]
        if len(solid) == len(bodies):
            return mesh
        mesh = seats.manifold_to_trimesh(m3d.Manifold.compose(solid))


def lighter_castings(piece, light: trimesh.Trimesh):
    """Piece.castings with the metal the light version lost taken out of each, where the casting lies on its body. A
    casting matched to no body is left as it is, and the split check then refuses it."""
    if not (entries := _entries(piece)):
        return getattr(piece, 'castings', ())
    whole, kept = seats.trimesh_to_manifold(piece.metal), seats.trimesh_to_manifold(light)
    laid: list = []
    _left_out(piece, laid=laid)
    out = []
    for name, mesh, *more in entries:
        cut = []
        for _, shell in _shells(name, mesh):
            move, body = next(((m, on) for casting, m, on in laid if abs(casting.volume() - shell.volume()) < 1e-6
                         and np.allclose(casting.bounding_box(), shell.bounding_box(), atol=1e-6)), (None, None))
            if move is not None:
                shell = _without(shell, whole, kept, body, move)
            cut.append(shell)
        lighter = _without_films(seats.manifold_to_trimesh(m3d.Manifold.compose(cut)))
        lighter.metadata.update(mesh.metadata)                  # the builder's words for the sheet ('faces')
        out.append((name, lighter, *more))
    return tuple(out)


def _contact(a: trimesh.Trimesh, b: trimesh.Trimesh):
    """(points of a within the solder gap of b and facing it, a's outward normal at each, mm2 each stands for,
    all the points sampled on a, their normals, which of them are in the contact)."""
    n = int(np.clip(a.area / 0.1 ** 2, 2000, 60_000))
    every, face = trimesh.sample.sample_surface(a, n, seed=0)
    every, normal = np.asarray(every), a.face_normals[face]
    skin = cKDTree(np.asarray(trimesh.sample.sample_surface(b, n, seed=1)[0]))
    near = np.nonzero(np.isfinite(skin.query(every, distance_upper_bound=0.4)[0]))[0]
    met = np.zeros(n, bool)
    if len(near):
        _, gap, hit = trimesh.proximity.closest_point(b, every[near])
        met[near] = (gap <= SOLDER_GAP_MM) & (np.einsum('ij,ij->i', normal[near], b.face_normals[hit]) < -0.7)
    return every[met], normal[met], float(a.area / n), every, normal, met


def fused(a: trimesh.Trimesh, b: trimesh.Trimesh, joint: str) -> float:
    """mm2 of the seam that is really joined. Solder runs through the whole contact. A laser only reaches in from the
    mouth of the seam: the contact within LASER_DEPTH_MM of a point beside it that a straight beam gets to."""
    on, _, each, every, normal, met = _contact(a, b)
    if not len(on) or joint != 'laser welded':
        return float(len(on) * each)
    beside = np.nonzero(~met & (cKDTree(on).query(every, distance_upper_bound=LASER_DEPTH_MM)[0] < np.inf))[0]
    if len(beside):
        beside = beside[trimesh.proximity.closest_point(b, every[beside])[1] <= 2 * SOLDER_GAP_MM]
    if not len(beside):
        return 0.0
    both = trimesh.util.concatenate([a, b])
    seen = np.zeros(len(beside), bool)
    for tilt in (None, 0, 1, 2):                        # square to the surface, else leaning toward each axis
        aim = normal[beside].copy()
        if tilt is not None:
            for sign in (1.0, -1.0):
                leant = aim + sign * np.eye(3)[tilt]
                leant /= np.maximum(np.linalg.norm(leant, axis=1), 1e-9)[:, None]
                left = np.nonzero(~seen & (np.einsum('ij,ij->i', leant, aim) > 0.5))[0]
                if len(left):
                    seen[left] = ~both.ray.intersects_any(every[beside[left]] + 1e-3 * aim[left], leant[left])
        else:
            seen = ~both.ray.intersects_any(every[beside] + 1e-3 * aim, aim)
    mouth = every[beside[seen]]
    if not len(mouth):
        return 0.0
    return float((cKDTree(mouth).query(on)[0] <= LASER_DEPTH_MM).sum() * each)


def _spins_free(on, out, every, b: trimesh.Trimesh, way) -> bool:
    """Whether the part can be turned in its place about its pin's axis: TURN_DEG either way, no point of it goes deeper
    into b than the solder gap. The axis runs along `way`, where the normals of the contact's walls cross. Turned for
    real: to first order the flats a round hole is drawn with stop a turn that the round hole does not."""
    across = _frame(way)[:2, :3]
    about = on.mean(0)
    wall = np.abs(out @ way) < 0.5
    if wall.sum() < 10:
        return False
    n = out[wall] @ across.T
    n /= np.linalg.norm(n, axis=1)[:, None]
    square = np.c_[-n[:, 1], n[:, 0]]
    at = np.linalg.lstsq(square, np.einsum('ij,ij->i', square, (on[wall] - about) @ across.T), rcond=None)[0]
    axis = about + at @ across
    rng = np.random.default_rng(0)
    for points in (on, every):                                      # the fitted faces first: most keys are met there
        some = points[rng.permutation(len(points))[:4000]]
        for angle in np.radians((TURN_DEG, -TURN_DEG)):
            r = some - axis
            turned = (axis + r * np.cos(angle) + np.cross(way, r) * np.sin(angle)
                      + way * (r @ way)[:, None] * (1 - np.cos(angle)))
            hit, gap, face = trimesh.proximity.closest_point(b, turned)
            if np.any((gap > SOLDER_GAP_MM) & (np.einsum('ij,ij->i', turned - hit, b.face_normals[face]) < -0.5 * gap)):
                return False
    return True


def seam(a: trimesh.Trimesh, b: trimesh.Trimesh) -> tuple[float, bool | None]:
    """(mm2 of a within the solder gap of b and facing it, whether the two locate each other). Located: at first order no
    slide across the way they go in by, and no turn about it, keeps every touching face from running into the other. None:
    no slide, but it turns freely about the pin it stands on."""
    on, out, each, every, *_ = _contact(a, b)
    if len(on) < 10:
        return 0.0, False
    area = float(len(on) * each)
    way = out.mean(0)                                           # from a into b, over the whole contact
    if np.linalg.norm(way) < 0.1:                               # wrapped round (a pin in a hole): along its axis
        way = np.linalg.eigh(out.T @ out)[1][:, 0]
    way /= np.linalg.norm(way)
    across = _frame(way)[:2, :3]
    r = on - on.mean(0)
    reach = max(float(np.linalg.norm(r, axis=1).max()), 1e-6)
    pick = np.random.default_rng(0).permutation(len(on))[:1500]
    # a point of b moving by t + turn * (way x r) runs into a where that goes against a's outward face
    into = np.c_[out[pick] @ across.T, np.einsum('ij,ij->i', out[pick], np.cross(way, r[pick])) / reach]
    free = []
    for k in range(3):
        for sense in (1, -1):
            if k == 2 and not free and _spins_free(on, out, every, b, way):
                return round(area, 2), None
            found = linprog(-sense * np.eye(3)[k], A_ub=-into, b_ub=np.full(len(into), 0.02),
                            bounds=[(-1, 1)] * 3, method='highs')
            if found.status == 0 and -found.fun > 0.5:
                free.append(k)
    return round(area, 2), not free


def seams_of(plan: Plan) -> list[tuple]:
    """(a, b, mm2, located) of each pair of castings that are soldered or welded together."""
    if plan.joint not in ('soldered', 'laser welded'):
        return []
    parts = dict(plan.parts)
    pairs = [(a, b) for a, b, _ in plan.seams] or list(itertools.combinations(parts, 2))
    found = [(a, b, *seam(parts[a], parts[b])) for a, b in pairs]
    return [row for row in found if row[2] or plan.seams]


# g/cm3 of a part that is not gold, beside export.METALS: carbon spring steel, the handbook value
OTHER_DENSITY = {'steel': 7.85}


def _solid_part(name, mesh) -> m3d.Manifold:
    try:
        return seats.trimesh_to_manifold(mesh)
    except ValueError as why:
        raise ValueError(f'weight: bought part {name} is not a closed solid, so it cannot be weighed ({why})')


def _beyond(casting: m3d.Manifold, solids: list) -> float:
    """mm3 of these solids, parts that overlap counted once, that the casting does not already hold."""
    return abs(float((m3d.Manifold.batch_boolean(solids, m3d.OpType.Add) - casting).volume())) if solids else 0.0


def bought_mm3(metal: trimesh.Trimesh, findings) -> float:
    """mm3 of metal in the bought or hand-made parts (the findings: chains, jump rings, pins) that the casting does not
    already hold. A zone of the casting listed there (a plating) adds none; parts that overlap count once."""
    solids = [_solid_part(name, mesh) for name, mesh in findings]
    return _beyond(seats.trimesh_to_manifold(metal), solids) if solids else 0.0


def bought_parts(order, metal: trimesh.Trimesh, findings) -> tuple[float, list]:
    """(grams of gold in the bought parts, [(name, metal, grams)] of those of another metal). A part is the order's gold
    unless its mesh says another: mesh.metadata['metal'], a key of export.METALS or of OTHER_DENSITY."""
    if not findings:
        return 0.0, []
    casting = seats.trimesh_to_manifold(metal)
    gold, other = defaultdict(list), []
    for name, mesh in findings:
        said = mesh.metadata.get('metal')
        solid = _solid_part(name, mesh)
        if said is None:
            gold[weight.density(order.karat, order.colour)].append(solid)
            continue
        dense = export.DENSITY.get(said, OTHER_DENSITY.get(said))
        if dense is None:
            raise ValueError(f'weight: bought part {name} says it is {said}, of no known density, so it cannot be weighed')
        if said.startswith('gold_'):
            gold[dense].append(solid)
        else:
            other.append((name, said, _beyond(casting, [solid]) * dense / 1000))
    return sum(_beyond(casting, solids) * dense / 1000 for dense, solids in gold.items()), other


def not_weighed(assembly, metal: trimesh.Trimesh, findings, fills) -> list[str]:
    """Names of the worn assembly's loose parts that neither the casting, a finding nor a fill holds: in no weight. A part
    is held where half of it lies in one of them; its size alone holds nothing, or a twin ring would hide a missing one."""
    if assembly is None or not assembly.hardware:
        return []
    held = [seats.trimesh_to_manifold(metal), *(_solid_part(name, mesh) for name, mesh in findings),
            *(seats.trimesh_to_manifold(mesh) for _, mesh in fills if mesh.is_watertight)]
    whole = m3d.Manifold.batch_boolean(held, m3d.OpType.Add)
    return [name for name, solid in assembly.hardware if (solid ^ whole).volume() <= 0.5 * solid.volume()]


def gold_line(order, castings_g: float, bought_g: float) -> str:
    return (f'gold of the finished piece {castings_g + bought_g:.2f} g: castings {castings_g:.2f} g + bought or hand-made '
            f'parts {bought_g:.2f} g (taken as the same {order.karat} {order.colour} gold where no other metal is declared)')


def parts_list(order, plan: Plan) -> tuple[list[dict], dict]:
    """(one row for each different part with its count and weight, the finished whole: castings, solder, total)."""
    gram = weight.density(order.karat, order.colour) / 1000
    alike = defaultdict(list)
    for (name, m), times in zip(plan.parts, _times(plan)):
        alike[(round(abs(m.volume), 1), tuple(np.round(sorted(m.extents), 1)))] += [(name, abs(m.volume))] * times
    rows = [{'name': found[0][0], 'count': len(found), 'grams': round(found[0][1] * gram, 3),
             'also': sorted({n for n, _ in found} - {found[0][0]})} for found in alike.values()]
    castings = sum(abs(m.volume) * t for (_, m), t in zip(plan.parts, _times(plan))) * gram
    solder = sum(area for *_, area in plan.seams) * SOLDER_MM * gram
    return rows, {'castings_g': round(castings, 3), 'solder_g': round(solder, 3), 'finished_g': round(castings + solder, 3)}


def sheet(order, plan: Plan, stones=True, bought_g: float = 0.0) -> list[str]:
    """The spec sheet's lines: parts, weights, the finished whole, how they are joined. `stones`: the piece's stones, or
    False for a piece with none; `bought_g`: grams of gold in the bought parts fixed in it (bushes among them)."""
    rows, total = parts_list(order, plan)
    out = [f"part {r['name']}: {r['count']} x {r['grams']:.2f} g" + (f" (also {', '.join(r['also'])})" if r['also'] else '')
           for r in rows]
    if apart := plan.joint is None and len(plan.parts) > 1:
        out.append(f"{' and '.join(n for n, _ in plan.parts)}: the two of a pair, not joined to one another")
    solder = '' if apart else f" + solder about {total['solder_g']:.2f} g (our estimate: seam area x {SOLDER_MM:g} mm)"
    bought = f' + bought or hand-made parts {bought_g:.2f} g' if bought_g else ''
    out.append(f"finished whole {total['finished_g'] + bought_g:.2f} g: castings {total['castings_g']:.2f} g{bought}{solder}, before polishing")
    met, parts = seams_of(plan), dict(plan.parts)
    for a, b, area, located in met:
        faces = parts[b].metadata.get('faces') or parts[a].metadata.get('faces')     # the builder's words
        says = ('; located: goes together one way only; fitted faces left at nominal size, the workshop fits them'
                if located else
                f'; free to turn: set by eye ({a} to {b}); '
                + (f'faces: {faces}' if faces else 'which way it faces is not stated by the builder')
                if located is None else f'; nothing shows where it belongs, give it a peg or a notch ({a} to {b})')
        out.append(f'seam: {a} to {b}, faces within {SOLDER_GAP_MM:g} mm: {area:.1f} mm2' + says)
        joined = fused(parts[a], parts[b], plan.joint)
        how = ('solder fills the whole face' if plan.joint == 'soldered' else
               f'a laser reaches the edge only, {LASER_DEPTH_MM:g} mm deep (our figure): {joined:.2f} mm2 fuses')
        holds = joined * SEAM_MPA
        weak = f'; RISKY: under {SEAM_LOAD_N} N (a 5 kg snag, our load)' if holds < SEAM_LOAD_N else ''
        out.append(f'seam strength: {a} to {b}, contact {area:.1f} mm2 within {SOLDER_GAP_MM:g}, located: '
                   f'{"yes" if located else "no, free to turn" if located is None else "no"}; {how}: about {float(f"{holds:.2g}"):.0f} N{weak}; dental standard, '
                   'estimate, not tested')
    before = {s.extra.get('set_before') for s in (() if isinstance(stones, bool) else stones)} - {None}
    if before & {n for a, b, *_ in met for n in (a, b, a.split('_', 1)[-1], b.split('_', 1)[-1])}:
        out.append('join: stones are set before this seam: laser weld it, or put a heat shield on the stones')
    bare = lambda n: n.split('_', 1)[-1]
    out += [f'polish: access at joint {bare(a)} to {bare(b)}: not measured' for a, b in plan.joints]
    if not plan.joints and len(plan.parts) > 1 and not apart:
        out.append(f"polish: access at the joints of {', '.join(n for n, _ in plan.parts)}: not measured")
    steps = [step for step in plan.steps if stones or not step.startswith(('set the stones', 'set the other stones'))]
    out += [f'join: {i}. {step}' for i, step in enumerate(steps, 1)]
    out += [f'join: NOT SOLVED: {line}' for line in plan.unsolved]
    return out


def casting_position(m: trimesh.Trimesh, seam_normal=None) -> trimesh.Trimesh:
    """The part as it is stood for the pattern: a cut face down (the peg up), else its smallest extent upright, on z = 0.
    The caster sets sprues and tilt (our judgement)."""
    out = m.copy()
    if seam_normal is not None:
        out.apply_transform(trimesh.geometry.align_vectors(seam_normal, [0, 0, -1]))
    else:
        order = np.argsort(-np.ptp(out.bounds, 0))          # longest along x, shortest upright
        turn = np.eye(4)
        turn[:3, :3] = np.eye(3)[order]
        turn[1, :] *= np.sign(np.linalg.det(turn[:3, :3]))  # a mirror is no turn
        out.apply_transform(turn)
    out.apply_translation(-out.bounds[0] * [0, 0, 1])
    return out


def _seam_normal(plan: Plan, name: str):
    """The way out of the part through its seam, or None."""
    other = next((b if a == name else a for a, b, _ in plan.seams if name in (a, b)), None)
    if other is None:
        return None
    parts = dict(plan.parts)
    way = parts[other].bounds.mean(0) - parts[name].bounds.mean(0)
    k = int(np.argmax(np.abs(way)))
    return np.eye(3)[k] * np.sign(way[k])


def write(plan: Plan, order, out_dir, joined: bool = True) -> dict:
    """{name: path}: every part in its casting position, named PART n OF m with metal, size and weight each, and (under
    'joined') the whole piece for looking at, named as what it is."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob(f'{order.design} PART *.stl'):
        old.unlink()                        # an earlier run's count or weight must not lie beside this one's
    gram = weight.density(order.karat, order.colour) / 1000
    files = {}
    for i, ((name, m), times) in enumerate(zip(plan.parts, _times(plan)), 1):
        lies = casting_position(m, _seam_normal(plan, name))
        size = 'x'.join(f'{s:.1f}' for s in lies.extents)
        files[name] = out_dir / (f'{order.design} PART {i} OF {len(plan.parts)} {name} {export.karat_code(order.metal)} '
                                 f'{size}mm {abs(m.volume) * gram:.2f}g{f" CAST {times}" if times > 1 else ""}.stl')
        export.export_stl(export.clean_for_stl(lies)[0], files[name])
    if joined:
        whole = plan.whole if plan.whole is not None else seats.manifold_to_trimesh(
            m3d.Manifold.compose([seats.trimesh_to_manifold(m) for _, m in plan.parts]))
        files['joined'] = out_dir / f'{order.design} {JOINED}.stl'
        export.export_stl(export.clean_for_stl(whole)[0], files['joined'])
    return files


def whole_file(folder: Path, pattern: str) -> Path | None:
    """The file of the whole piece in a delivered folder: the one named JOINED where it is cast in parts, else the only
    one of its kind. None: there is none, or which is the piece cannot be told."""
    found = sorted(Path(folder).glob(pattern))
    named = [p for p in found if JOINED in p.name] or found
    return named[0] if len(named) == 1 else None


def _faces_to_join(piece) -> tuple[str, str] | None:
    """Two cast bodies with faces within the solder gap that nothing declares as moving on each other: no link between
    them, and no hinge or closure that moves the one and not the other."""
    assembly = getattr(piece, 'assembly', None)
    bodies = list(assembly.parts) if assembly is not None else _bodies(piece.metal)
    links = [set(pair) for pair in getattr(assembly, 'links', ())]
    turning = [set(t.moves) for t in (*getattr(assembly, 'hinges', ()), *getattr(assembly, 'closures', ()))]
    for _, a, b, _ in close_pairs(bodies, SOLDER_GAP_MM + 2 * GAP_TOL):
        if {a, b} not in links and not any((a in t) != (b in t) for t in turning):
            return a, b
    return None


def parcel_problems(out_dir, remarks, order, declared: bool, builders=None, refused=(), piece=None) -> list[str]:
    """What in a handed-over folder could send the caster wrong. remarks: every line on the sheet; builders: those the
    builder wrote (None: all), which alone are read for a talk of parts. declared: castings, or a joint with its parts.
    refused: files the caller has already refused by name (checklist.stale_castings), not counted again.
    piece: metal and assembly, read only when a builder's remark says 'joint' and no other word of parts."""
    files = sorted(p for p in Path(out_dir).rglob('*') if p.suffix.lower() in ('.stl', '.3dm', '.step', '.obj'))
    stls = [p for p in files if p.suffix.lower() == '.stl' and p.resolve() not in {Path(r).resolve() for r in refused}]
    out = []
    if declared:
        out += [f'{p.name}: a file beside the parts that a caster can take for one; only PART n OF m files are cast, the whole '
                f'piece is named {JOINED}' for p in files if not re.search(rf' PART \d+ OF \d+ |{JOINED}', p.name)]
    else:
        theirs = remarks if builders is None else builders
        said = next((r for r in theirs if SPEAKS_OF_PARTS.search(r)), None)
        if not said and piece is not None and (joint_said := next((r for r in theirs if JOINT_WORD.search(r)), None)):
            said = joint_said if _faces_to_join(piece) else None
        if order.joint or said:
            what = f'Order.joint {order.joint!r}' if order.joint else f'a remark ("{said[:60]}")'
            out.append(f'{what} speaks of parts or joining and no castings are declared (Piece.castings, or Order.joint '
                       'with its parts)')
        if len(stls) > 1:
            out.append(f'{len(stls)} STL files and no castings declared: {", ".join(p.name for p in stls)}')
    for line in remarks:
        for name in NAMES_A_FILE.findall(line):
            if not any(p.name in line and p.name.endswith(name) for p in files):
                out.append(f'a remark names {name}, which is not in the folder')
    return list(dict.fromkeys(out))
