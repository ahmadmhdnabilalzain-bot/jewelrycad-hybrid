"""The casting standard on a finished piece: every check a senior jeweller signs off, measured on the WRITTEN files.

    rep = sign_off(metal, stones, Order('ring', karat='18k', colour='rose', inner_diameter_mm=17.35), out_dir)
    rep['castable'], rep['failing'], rep['notes']

The rules are the engine's own (castability.py, cad/quality.py, final_check.py) and are not repeated here. Nothing is
softened: a check that could not be measured counts as failed. `castable` says that the files pass these checks; that the
piece is the one in the photo is a separate question, answered by someone who did not build it.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import manifold3d
import numpy as np
import trimesh

import castability
import export
import final_check
import weight
from bench import machines
from cad import pendant_hang, quality
from cad.bracelets import check as bracelet_check
from seats import trimesh_to_manifold

BAIL_RAYS = 72


@dataclass(frozen=True)
class Bail:
    """Where a pendant hangs: the middle of its cast opening, the way the opening runs ('X' side to side, 'Z' front to
    back) and the chain or jump-ring wire that goes through it."""
    centre: tuple[float, float, float]
    axis: str
    chain_mm: float


@dataclass(frozen=True)
class Order:
    kind: str                                 # ring | bracelet | pendant | necklace | earrings
    karat: str = '18k'
    colour: str = 'yellow'
    bodies: int = 1                           # castings in the file: an earring pair is 2
    inner_diameter_mm: float | None = None    # a ring's finger hole
    design: str = 'design'
    open_shank: bool = False
    bangle: bool = False
    length_mm: float | None = None            # a bracelet's or necklace's
    built_length_mm: float | None = None
    bail: Bail | None = None                  # a pendant's: without it the piece is not signed off

    @property
    def metal(self) -> str:
        names = [n for n in export.METALS if n.startswith(f'gold_{self.karat}_{self.colour}')]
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


def check_bail(metal: trimesh.Trimesh, bail: Bail | None) -> list[str]:
    """What is wrong with the way a pendant hangs, measured on its metal: the opening must be closed all round, the
    chain must pass it, and the centre of gravity must lie under it (cad/pendant_hang.py owns the limits)."""
    if bail is None:
        return ['pendant.bail: not measured: the order does not say where the piece hangs (Order.bail)']
    if bail.axis not in ('X', 'Z'):
        return [f'pendant.bail: the opening runs along {bail.axis!r}, not X or Z']
    c, k = np.asarray(bail.centre, float), 'XYZ'.index(bail.axis)
    solid = trimesh_to_manifold(metal)
    turn = np.linspace(0, 2 * np.pi, BAIL_RAYS, endpoint=False)
    out = np.zeros((BAIL_RAYS, 3))
    out[:, 2 - k], out[:, 1] = np.sin(turn), np.cos(turn)          # the first ray goes straight up
    at, ray, _ = metal.ray.intersects_location(np.tile(c, (BAIL_RAYS, 1)), out)
    away = np.full(BAIL_RAYS, np.inf)
    np.minimum.at(away, ray, np.linalg.norm(at - c, axis=1))
    if not np.isfinite(away).all():
        return [f'pendant.bail: the opening at {np.round(c, 2).tolist()} is not closed all round: the chain falls out']
    bad, r = [], bail.chain_mm / 2
    pivot = c + [0, away[0], 0]
    # the chain lies against the top of the opening; 1 % under its size, to stay off the opening's own facets
    room = manifold3d.Manifold.cylinder(2 * away.max() + 2 * bail.chain_mm, .99 * r, .99 * r, 48, True)
    room = (room.rotate([0, 90, 0]) if k == 0 else room).translate((pivot - [0, r * 1.02, 0]).tolist())
    blocked = (solid ^ room).volume()
    if blocked > pendant_hang.MAX_BLOCK_MM3:
        bad.append(f'pendant.chain: a {bail.chain_mm} mm chain does not pass, {blocked:.3f} mm3 of metal in its way')
    tilt = pendant_hang.hang_tilt_deg(solid, pivot)
    if tilt > pendant_hang.MAX_TILT_DEG:
        bad.append(f'pendant.tilt: hangs {tilt:.1f} deg off, limit {pendant_hang.MAX_TILT_DEG}')
    return bad


def assembly_failures(order: Order, assembly) -> list[str]:
    """CHECKLIST "Worn": a bracelet's links move freely and cannot come apart. A single-body bangle has no links."""
    if assembly is None:
        needed = order.kind == 'bracelet' and (not order.bangle or order.bodies > 1)
        return ['links: not measured (give sign_off the assembly: parts, hardware, links)'] if needed else []
    failures = bracelet_check.assembly_failures(assembly)
    if len(assembly.parts) != order.bodies:
        failures.append(f'links: the order says {order.bodies} castings, the assembly has {len(assembly.parts)}')
    return [f'assembly: {f}' for f in failures]


def sign_off(metal: trimesh.Trimesh, stones, order: Order, out_dir, photo_stones=None, findings=(), remarks=(),
             assembly=None) -> dict:
    """Export the piece, read it back, run every check. photo_stones: final_check.ReadStones counted ON THE PHOTO (None:
    the stones as built, which cannot find a stone that was left out, so the report says so). findings: bought parts in
    place, (name, trimesh): on their own layer of the 3DM, never in the STL. remarks: lines for the bench on the spec
    sheet. assembly: the separate bodies of a bracelet and how they hold each other (cad.bracelets.model.Piece);
    `metal` is its parts together."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    karat = int(order.karat.rstrip('k'))
    cast, field = castability.analyse(metal.triangles, kind=order.kind, karat=karat, scale=1.0)   # mm
    qual = quality.gate(metal, list(stones), kind=order.kind, karat=karat)
    meta = {'design': order.design, 'metal': order.metal, 'cast_bodies': order.bodies}
    if order.inner_diameter_mm:
        meta['inner_diameter_mm'] = order.inner_diameter_mm
    if order.length_mm:
        meta['length_mm'] = order.length_mm
    if remarks:
        meta['warnings'] = list(remarks)
    files = export.deliver(out_dir, metal, list(stones), meta, findings=list(findings))
    grams = round(abs(trimesh.load(files['stl']).volume) * weight.density(order.karat, order.colour) / 1000, 3)
    exp = final_check.Expected(
        order.kind, order.bodies, order.inner_diameter_mm, order.karat, order.colour,
        photo_stones if photo_stones is not None else read_stones(list(stones)), grams, cast_in_place=False,
        open_shank=order.open_shank, bangle=order.bangle, length_mm=order.length_mm,
        built_length_mm=order.built_length_mm)
    gate = final_check.check_files(files['stl'], files['3dm'], exp, manifest=files['manifest'], spec_pdf=files['pdf'])
    failing = [f'casting: {k}: {"; ".join(map(str, v.get("reasons") or []))}'
               for k, v in cast['checks'].items() if v['verdict'] == 'fail']
    failing += [] if qual['verdict'] == 'pass' else [quality.summary(qual)]
    failing += [r.line() for r in gate.results if r.status == 'fail']
    if order.kind == 'pendant':
        failing += check_bail(trimesh.load(files['stl']), order.bail)
    failing += assembly_failures(order, assembly)
    notes = [f'casting: {k}: {"; ".join(map(str, v.get("reasons") or []))}'
             for k, v in cast['checks'].items() if v['verdict'] == 'warn']
    notes += [r.line() for r in gate.results if r.status == 'warn']
    if photo_stones is None and len(stones):
        notes.append('the stone count was not checked against the photo')
    rep = {'castable': not failing and gate.passed, 'failing': failing, 'notes': notes, 'grams': grams,
           'findings': [name for name, _ in findings], 'remarks': list(remarks),
           'faces': len(metal.faces), 'size_mm': np.ptp(metal.bounds, 0).round(2).tolist(),
           'files': {k: str(v) for k, v in files.items() if isinstance(v, (str, Path))}}
    rep['machines'] = machines.table(metal, order, field)       # advice per machine: `castable` does not depend on it
    (out_dir / 'sign_off.json').write_text(json.dumps(rep, indent=1), encoding='utf-8')
    return rep
