"""The only way out: a piece leaves when the workshop's own checker, not the agent, says so.

    1. rebuild   build.py runs once more, alone, in the sandbox, from the photo; it leaves plain geometry and numbers
    2. order     metal, size and kind are the customer's, whatever the script says
    3. standard  bench.versions on files written here, outside the agent's reach: the piece as built, and once it is
                 accepted its lightweight version, each with its own files, checks and weight
    4. pictures  drawn here from those files' geometry
    5. judge     a jeweller who did not build it and sees only the photo, the pictures and the measurements

The agent's code never runs in this process: it could otherwise change the checks that grade it. What comes back from the
sandbox is read as data (no pickles) and refused when it does not fit.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
import traceback
from dataclasses import asdict, dataclass, fields, replace
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

import seats
from bench import checklist, look, reading, versions
from bench.camera import Camera
from bench.piece import Piece
from cad.bracelets import model

from . import factory

MAX_FACES = 12_000_000
NAMED = ('findings', 'fills', 'plated')            # groups of (name, mesh) in a Piece


# ---- inside the sandbox ------------------------------------------------------------------------------------------
def pack(script: Path, photo: Path, out: Path) -> None:
    """Run build(photo) and leave its Piece as geometry and numbers."""
    import importlib.util
    spec = importlib.util.spec_from_file_location('piece_build', script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    piece = module.build(photo)
    if not isinstance(piece, Piece):
        raise TypeError(f'build(photo) returned {type(piece).__name__}, not bench.piece.Piece')
    if piece.photo_stones is None:
        raise ValueError('photo_stones is None: count the stones on the photo ([] for none)')
    solids = {'metal': piece.metal} | {f'{group}_{i}': m for group in NAMED for i, (_, m) in enumerate(getattr(piece, group))}
    linked = piece.assembly
    if linked is not None:
        for group in ('parts', 'hardware'):
            solids |= {f'{group}_{i}': seats.manifold_to_trimesh(m) for i, (_, m) in enumerate(getattr(linked, group))}
    np.savez(out / 'solids.npz', **{f'{n}.{k}': v for n, m in solids.items()
                                    for k, v in (('v', np.asarray(m.vertices, float)), ('f', np.asarray(m.faces, np.int64)))})
    facts = {'order': asdict(piece.order), 'camera': piece.camera.to_dict(), 'stones': [asdict(s) for s in piece.stones],
             'photo_stones': [asdict(s) for s in piece.photo_stones], 'built': piece.built, **{group: [n for n, _ in getattr(piece, group)] for group in NAMED},
             'poses': [np.asarray(p, float).tolist() for p in piece.poses],
             'assembly': None if linked is None else {
                 'kind': linked.kind, 'size_mm': linked.size_mm, 'target_mm': linked.target_mm, 'links': linked.links,
                 'parts': [n for n, _ in linked.parts], 'hardware': [n for n, _ in linked.hardware]}}
    (out / 'piece.json').write_text(json.dumps(facts, default=_plain), encoding='utf-8')


def _plain(x):
    if isinstance(x, np.generic):
        return x.item()
    if isinstance(x, np.ndarray):
        return x.tolist()
    raise TypeError(f'{type(x).__name__} in the piece is not a plain value')


# ---- in the workshop's own process -------------------------------------------------------------------------------
def unpack(folder: Path, photo_size: tuple[int, int]) -> Piece:
    import export
    import final_check
    facts = json.loads((folder / 'piece.json').read_text(encoding='utf-8'))
    with np.load(folder / 'solids.npz', allow_pickle=False) as data:
        def solid(name):
            v, f = data[f'{name}.v'], data[f'{name}.f']
            if not (v.ndim == 2 and v.shape[1] == 3 and np.isfinite(v).all() and f.ndim == 2 and f.shape[1] == 3
                    and 0 < len(f) <= MAX_FACES and f.min() >= 0 and f.max() < len(v)):
                raise ValueError(f'{name} is not a mesh of finite points')
            mesh = trimesh.Trimesh(v, f, process=False)
            mesh.remove_unreferenced_vertices()          # no metal, yet they would count in every size and middle
            return mesh
        metal = solid('metal')
        named = {g: tuple((str(n), solid(f'{g}_{i}')) for i, n in enumerate(facts[g])) for g in NAMED}
        linked = facts['assembly']
        if linked:
            bodies = {g: [(n, solid(f'{g}_{i}')) for i, n in enumerate(linked.pop(g))] for g in ('parts', 'hardware')}
            metal = trimesh.util.concatenate([m for _, m in bodies['parts']])        # what is checked is what is cast
            linked = model.Piece(**linked | {'links': [tuple(x) for x in linked['links']]},
                                 **{g: [(n, seats.trimesh_to_manifold(m)) for n, m in b] for g, b in bodies.items()})
    known = {f.name for f in fields(export.Stone)}
    stones = [export.Stone(**{k: tuple(v) if isinstance(v, list) else v for k, v in s.items() if k in known})
              for s in facts['stones']]
    cam, order = _camera(facts['camera'], photo_size), _order(facts['order'])
    order = replace(order, design=re.sub(r'[^A-Za-z0-9-]', '_', order.design)[:40] or 'design')      # becomes a file name
    return Piece(metal, stones, order, cam,
                 [final_check.ReadStones(**s) for s in facts['photo_stones']], assembly=linked or None,
                 poses=tuple(np.array(p, float) for p in facts['poses']),
                 built=tuple((str(n), int(c)) for n, c in facts['built']), **named)


def _camera(facts: dict, photo_size: tuple[int, int]) -> Camera:
    """The script's camera, held to the customer's photo: every comparison with it trusts these numbers."""
    cam = Camera(**{**facts, 'rot': np.array(facts['rot'], float)})
    wrong = cam.faults()
    if (cam.width, cam.height) != tuple(photo_size):
        wrong.append(f'the camera is for a picture of {cam.width} x {cam.height} px, the photo has {photo_size[0]} x {photo_size[1]}')
    if wrong:
        raise ValueError('; '.join(wrong))
    return cam


def _order(facts: dict) -> checklist.Order:
    hung = facts.get('bail')
    return checklist.Order(**facts | {'bail': hung and checklist.Bail(**hung | {'centre': tuple(hung['centre'])})})


def order_differences(asked: dict, built: checklist.Order) -> list[str]:
    """Where the script's order is not the customer's. `asked`: the fields of checklist.Order the customer gave."""
    return [f'the order says {k.replace("_", " ")} {v}, the piece was built for {getattr(built, k)}'
            for k, v in asked.items() if v is not None and hasattr(built, k) and getattr(built, k) != v]


@dataclass
class Handover:
    """Called by the agent's `hand_over` tool; a try that fails costs the agent nothing but its time."""
    workshop: object
    photo: Path                            # the customer's, outside the agent's folder
    order: dict                            # fields of checklist.Order as the customer gave them
    out: Path                              # outside the agent's folder
    judge: object                          # callable(photo, pictures, facts) -> verdict
    tries: int = 0

    def __call__(self, notes: str) -> dict:
        self.tries += 1
        out = self.out / f'try_{self.tries}'
        out.mkdir(parents=True)
        rep = self.check(out, notes)
        rep |= {'folder': str(out), 'notes_for_the_factory': notes}
        (out / 'handover.json').write_text(json.dumps(rep, indent=1), encoding='utf-8')
        return rep

    def check(self, out: Path, notes: str) -> dict:
        def no(*reasons, **more):
            return {'accepted': False, 'reasons': list(reasons), **more}
        script, photo = self.workshop.folder / 'build.py', self.workshop.folder / 'photo.png'
        said = self.workshop.folder / 'reading.yaml'
        # the agent's folder can hold links its scripts planted; this process follows none of them
        if script.is_symlink() or not script.is_file():
            return no('build.py must be a file of its own, not a link')
        shutil.copy(script, out / 'build.py')                                  # what runs is what is kept
        if said.is_symlink() or not said.is_file():
            return no('reading.yaml is missing: write what you saw on the photo and ask for the brief')
        shutil.copy(said, out / 'reading.yaml')
        try:
            seen = reading.load(out / 'reading.yaml')
        except reading.ReadingError as e:
            return no(str(e))
        if photo.is_dir() and not photo.is_symlink():
            shutil.rmtree(photo)
        photo.unlink(missing_ok=True)
        shutil.copy(self.photo, photo)                                         # the customer's, whatever became of it
        packed = out / 'packed'
        packed.mkdir()
        code, said, _ = self.workshop.program(
            [sys.executable, '-m', 'jeweller.handover', 'build.py', 'photo.png', str(packed)], 30, writable=packed)
        if code != 0:
            return no(f'build.py {"ran out of time" if code is None else "failed"}: {said[-1500:]}')
        if any(p.is_symlink() or not p.is_file() for p in packed.iterdir()):
            shutil.rmtree(packed)
            return no('the script left links in place of the piece')
        try:
            piece = unpack(packed, Image.open(self.photo).size)
        except (OSError, ValueError, TypeError, KeyError) as e:
            return no(f'the piece could not be read: {type(e).__name__}: {e}')
        shutil.rmtree(packed)
        wrong = order_differences(self.order, piece.order)
        wrong += reading.differences(seen, piece.order.kind, piece.built, sum(s.count for s in piece.photo_stones))
        if wrong:
            return no(*wrong)
        try:
            rep = versions.standard(piece, out, self.photo)
        except Exception as e:  # noqa: BLE001 - geometry no check can measure is a failed piece, not a failed job
            (out / 'error.txt').write_text(traceback.format_exc(), encoding='utf-8')
            return no(f'the standard could not be measured on this geometry: {type(e).__name__}: {e}')
        measured = {k: rep[k] for k in ('castable', 'failing', 'notes', 'grams', 'size_mm', 'weight')}
        try:
            sheet, pictures = look.beside_photo(self.photo, piece, out / 'pictures')
        except ValueError as e:                              # poses that do not fit the castings
            return no(str(e), measured=measured)
        sheet.save(out / 'sheet.png')
        more = {'measured': measured, 'sheet': str(out / 'sheet.png'), 'files': rep['files']}
        if not rep['castable']:                              # nobody judges the looks of a piece that cannot be cast
            return no(*rep['failing'], **more)
        pictures |= look.matt(piece, out / 'pictures')          # a mirror polish hides how deep the relief is
        verdict = self.judge(self.photo, pictures, measured | {'stones': _count(piece.stones)})
        if not verdict['same_piece']:
            return no(f'the second jeweller says it is not the same piece. Worst: {verdict["worst_difference"]}',
                      *(f'{d["element"]} ({d["grade"].lower()}): the photo shows {d["photo"]}; the build shows {d["build"]}'
                        for d in verdict['differences']), f'workmanship: {verdict["workmanship"]}',
                      verdict=verdict, **more)
        # the second version last, it takes minutes: the look is the same, so the judgement holds for it
        light, why_not = versions.lightweight(piece, rep, out, photo=self.photo)
        more['lightweight'] = {k: light[k] for k in ('weight', 'lightening', 'notes', 'files')} if light else None
        (out / 'FACTORY.md').write_text(factory.page(piece, rep, light, why_not, notes), encoding='utf-8')
        return {'accepted': True, 'reasons': [], 'verdict': verdict, 'lightweight_reason': why_not, **more}


def _count(stones) -> dict:
    out: dict = {}
    for s in stones:
        out[s.name] = out.get(s.name, 0) + 1
    return out


if __name__ == '__main__':
    pack(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve())
