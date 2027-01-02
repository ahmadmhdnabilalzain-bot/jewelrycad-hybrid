"""The finished solids of a bracelet: bodies, clearance, links that hold, size, stones."""
from __future__ import annotations

import itertools

import manifold3d as m3d
import numpy as np

import findings as F
import joints as J
import seats as S
from cad import quality as Q
from joints.check import SOLDER_GAP

from .model import BraceletError, Design, Piece

MIN_GAP = F.MIN_CLEARANCE  # between separately cast bodies: closer they fuse (chains.yaml cast_link_clearance, grade A)
FIT_GAP = 0.1  # between parts of different casting files, fitted at the bench (a clasp arm in its box): our judgement
SIZE_TOL = 0.5  # measured closed size against the order
OVERLAP_MM3 = 1e-4
SPECK_MM3 = 0.05


def _near(a, b, pad: float) -> bool:
    x, y = np.array(a.bounding_box()), np.array(b.bounding_box())
    return bool(np.all(x[:3] - pad <= y[3:]) and np.all(y[:3] - pad <= x[3:]))


def body_failures(piece: Piece) -> list[str]:
    out = []
    for name, m in (*piece.parts, *piece.hardware):
        if m.status() != m3d.Error.NoError or m.volume() <= 0:
            out.append(f"body: {name} is not a closed solid")
            continue
        n = sum(1 for b in m.decompose() if b.volume() > SPECK_MM3)
        if n != 1:
            out.append(f"body: {name} is {n} separate pieces, expected 1")
    return out


def gap_under(a, b, limit: float) -> float:
    """The gap between two solids when it is under `limit`, else `limit`. The search goes no farther than the limit:
    looking 1 mm for a 0.1 mm rule made manifold compare most of one link's triangles with the next one's."""
    return a.min_gap(b, limit)


def clearance_failures(piece: Piece) -> list[str]:
    out = []
    cast = {n for n, _ in piece.parts}
    file = {n: i for i, names in enumerate(piece.castings) for n in names}  # undeclared parts are all one file
    for (na, a), (nb, b) in itertools.combinations([*piece.parts, *piece.hardware], 2):
        if not _near(a, b, MIN_GAP):
            continue
        v = abs((a ^ b).volume())
        if v > OVERLAP_MM3:
            out.append(f"clearance: {na} and {nb} overlap by {v:.4f} mm3")
        elif na in cast and nb in cast:
            least = FIT_GAP if file.get(na) != file.get(nb) else MIN_GAP
            gap = gap_under(a, b, least)
            if gap < least - 0.005:
                apart = " (cast apart and fitted at the bench? then declare it: Piece.castings)" if least > FIT_GAP and gap >= FIT_GAP else ""
                out.append(f"clearance: {na} to {nb} gap {gap:.3f} < {least} mm{apart}")
    return out


END_PLAY = 0.05  # a rivet head or nut this near the pin is on it


def _holder(piece: Piece, a: str, b: str, hardware: set) -> list[str]:
    """What may hold b in the pair (a, b): a, and what is fixed at a's end. A bought pin is declared from the body
    it sits in, so a cast b gets a's hardware (never its own, which would travel with it); a bought b gets the cast
    bodies linked from a (a pin bears in both knuckles)."""
    other_kind = hardware if b not in hardware else {n for n, _ in piece.parts}
    return [a] + [y for x, y in piece.links if x == a and y != b and y in other_kind]


def link_failures(piece: Piece) -> list[str]:
    """Each declared pair must hold by its own joint: b cannot be taken out of its holder (_holder) alone, so the
    neighbours on the far side never make up for a missing joint."""
    out, seen = [], {}
    solids = dict((*piece.parts, *piece.hardware))
    hardware = {n for n, _ in piece.hardware}
    own = hardware | {names[0] for names in piece.castings if len(names) == 1}  # cast alone, it goes on after as a nut does
    ends, fixed = {}, set()  # a pin kept by loose ends: they travel with it, so it is they that must stop it
    for p in piece.pins:
        for n in p.ends:
            if n not in own or n not in solids or n == p.name or p.name not in solids:
                out.append(f"holds: {p.name}: said to be kept by {n}, which is no body of its own, bought, or cast in a file of its own")
            elif solids[n].min_gap(solids[p.name], 0.1) > END_PLAY and (solids[n] ^ solids[p.name]).volume() <= 0:
                out.append(f"holds: {p.name}: {n} is not on the pin, so it keeps nothing")
            else:
                ends.setdefault(p.name, []).append(n)
                fixed |= {(p.name, n), (n, p.name)}
    for a, b in piece.links:
        if a not in solids or b not in solids:
            out.append(f"holds: {a} / {b}: no such part")
            continue
        if (a, b) in fixed:
            continue
        if (a, b) in piece.soldered:  # solder holds them, where it can bridge what is between
            gap = solids[a].min_gap(solids[b], 1.0)
            if gap > SOLDER_GAP:
                out.append(f"holds: {b} is soldered to {a} and they are {gap:.3f} mm apart, solder cannot bridge more "
                           f"than {SOLDER_GAP}")
            continue
        kept = ends.get(b, [])
        holder = J.base.union([solids[n] for n in _holder(piece, a, b, hardware) if n not in kept])
        moving = J.base.union([solids[n] for n in (b, *kept)]) if kept else solids[b]
        key = shape_key(holder, moving)  # repeated identical links are searched once
        if key not in seen:
            seen[key] = J.escape_offset(holder, moving, tilts=False)
        if seen[key] is not None:
            out.append(f"holds: {b} comes away from {a}: free at offset {seen[key]} mm")
    return out


def shape_key(a, b) -> tuple:
    bb_a, bb_b = np.array(a.bounding_box()), np.array(b.bounding_box())
    rel = np.r_[bb_a[3:] - bb_a[:3], bb_b[3:] - bb_b[:3], bb_b[:3] - bb_a[:3]]
    return (round(a.volume(), 2), round(b.volume(), 2), *np.round(rel, 2).tolist())


def connection_failures(piece: Piece) -> list[str]:
    """The declared links join every part and bought body into one bracelet."""
    names = [n for n, _ in (*piece.parts, *piece.hardware)]
    joined, frontier = set(names[:1]), names[:1]
    while frontier:
        n = frontier.pop()
        more = {b if a == n else a for a, b in piece.links if n in (a, b)} - joined
        joined |= more
        frontier += more
    loose = [n for n in names if n not in joined]
    return [f"connected: {len(loose)} of {len(names)} bodies hang on nothing: {loose[:4]}"] if loose else []


def size_failures(piece: Piece) -> list[str]:
    if abs(piece.size_mm - piece.target_mm) > SIZE_TOL:
        return [f"size: {piece.size_mm:.2f} mm, ordered {piece.target_mm:.2f} (tolerance {SIZE_TOL})"]
    return []


def assembly_failures(piece: Piece) -> list[str]:
    """What the caster and the wearer need of the separate bodies: whole, apart, all joined, none comes away."""
    broken = body_failures(piece)
    return broken or clearance_failures(piece) + connection_failures(piece) + link_failures(piece)


def grade_stones(piece: Piece, design: Design) -> dict:
    """{'pass', 'placed', 'expected', 'problems'}, the shape verify.cad_stone_seats reads. Every stone read is placed (a line bracelet repeats identical links to the ordered length, so its count
    follows the length) and sits in a real seat (cad.quality.stone_checks on the cast metal)."""
    out = []
    placed = len(piece.stones)
    want = placed if design.kind in ("tennis", "line") else sum(g.count for g in design.gems)
    if placed != want:
        out.append(f"stones: {placed} placed, the reading has {want}")
    if design.gems and not piece.stones:
        out.append("stones: none placed")
    elif design.gems:
        shapes = {g.shape for g in design.gems}
        wrong = sorted({s.shape for s in piece.stones} - shapes)
        if wrong:
            out.append(f"stones: shapes {wrong} were not read ({sorted(shapes)})")
        out += [f"stones: {p}" for p in Q.stone_checks(piece.metal(), piece.stones)["problems"][:8]]
    return {"pass": not out, "placed": placed, "expected": want, "problems": out}


def _measure(piece: Piece, design: Design) -> tuple[list[str], dict | None]:
    """(every failure, the stone grading); a broken body stops the measuring."""
    broken = body_failures(piece)
    if broken:
        return broken, None
    stones = grade_stones(piece, design)
    return assembly_failures(piece) + size_failures(piece) + stones["problems"], stones


def failures(piece: Piece, design: Design) -> list[str]:
    return _measure(piece, design)[0]


def verify(piece: Piece, design: Design) -> dict:
    """Raise BraceletError with every failure, else the report of what was measured."""
    bad, stones = _measure(piece, design)
    if bad:
        raise BraceletError(f"{design.kind}: " + "; ".join(bad))
    mesh = S.manifold_to_trimesh(piece.metal())
    return {"kind": piece.kind, "bodies": len(piece.parts), "size_mm": round(piece.size_mm, 2),
            "target_mm": round(piece.target_mm, 2), "stones": len(piece.stones), "links_checked": len(piece.links),
            "stone_grading": stones,
            "volume_mm3": round(float(piece.metal().volume()), 1), "faces": len(mesh.faces)}
