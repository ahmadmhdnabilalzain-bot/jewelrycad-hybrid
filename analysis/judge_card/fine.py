"""The second set for the judge's card (RJ-04): small faults, one to a case, on our own pieces.

    python analysis/judge_card/fine.py PIECES_DIR OUT_DIR --key KEY.json --seed N

About a third of the cases are the piece unchanged. Pass mark, fixed before any reading: every fault named, no true piece
refused. The key lies outside the repository. Not made: a closed gap and a moved letter's dot (no piece has one that code
can find)."""
from __future__ import annotations

import argparse
import json
import pickle
import random
import shutil
import tempfile
from dataclasses import replace
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial.transform import Rotation

import cases
from bench import edges, judging, look
from bench.piece import Piece, as_photographed

FAULTS = ('stone_small', 'stone_gone', 'claw_gone', 'shank_thin', 'head_lean', 'loop_turned', 'leaf_mirrored', 'edge_soft')
SMALLER, THINNER, LEAN_DEG = .92, .90, 5.0
MIN_PIXELS = .002            # share of the piece's pixels that must differ from the photo's camera, or nobody can see it
DEPTH_MM = .06


def _picture(piece: Piece, width: int = 900) -> tuple[np.ndarray, np.ndarray]:
    """cases._picture with the bought parts in it: a turned loop is one of them."""
    cam, k = piece.camera, width / piece.camera.width
    bodies = [(piece.metal, 1), *((m, 3) for _, m in piece.findings), *((g, 2) for g in look.gems(piece.stones))]
    ids, depth, _ = edges.raster(cam, bodies, (round(cam.height * k), width), k)
    return ids, np.where(ids > 0, depth, 0.0)


def changed(a: Piece, b: Piece) -> float:
    (x, dx), (y, dy) = _picture(a), _picture(b)
    differs = (x != y) | ((x > 0) & (np.abs(dx - dy) > DEPTH_MM))
    return float(differs.sum() / max(((x > 0) | (y > 0)).sum(), 1))


def _front_stone(p: Piece, rng, least_mm: float) -> int | None:
    toward = np.asarray(p.camera.rot, float)[2]
    seen = [i for i, s in enumerate(p.stones) if s.size_mm[0] >= least_mm and np.dot(s.direction, toward) > 0]
    seen.sort(key=lambda i: -s_size(p, i))
    return int(rng.choice(seen[:4])) if seen else None


def s_size(p: Piece, i: int) -> float:
    return float(p.stones[i].size_mm[0])


def _deformed(p: Piece, move) -> Piece:
    """The piece with every point of it passed through `move` ((n, 3) -> (n, 3))."""
    def mesh(m):
        return trimesh.Trimesh(move(np.asarray(m.vertices, float)), m.faces, process=False)

    def named(parts):
        return tuple((n, mesh(m)) for n, m in parts)
    stones = [replace(s, position=tuple(move(np.array([s.position], float))[0])) for s in p.stones]
    return replace(p, metal=mesh(p.metal), stones=stones, fills=named(p.fills), plated=named(p.plated),
                   findings=named(p.findings))


def _weight(t: np.ndarray) -> np.ndarray:
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def _spoiled(p: Piece, fault: str, rng) -> Piece | None:
    right, up, toward = np.asarray(p.camera.rot, float)
    v = np.asarray(p.metal.vertices, float)
    size = float(np.sort(np.ptp(v, axis=0))[::-1][:2].mean())
    if fault in ('stone_small', 'stone_gone', 'claw_gone'):
        i = _front_stone(p, rng, 1.0 if fault != 'stone_gone' else .8)
        if i is None or (fault == 'stone_gone' and len(p.stones) < 4) or (fault == 'claw_gone' and p.stones[i].setting != 'prong'):
            return None
        stone = p.stones[i]
        if fault == 'stone_small':
            small = replace(stone, size_mm=tuple(x * SMALLER for x in stone.size_mm))
            return replace(p, stones=[*p.stones[:i], small, *p.stones[i + 1:]])
        if fault == 'stone_gone':
            return replace(p, stones=[*p.stones[:i], *p.stones[i + 1:]])
        at, axis, d = np.asarray(stone.position, float), np.asarray(stone.direction, float), s_size(p, i)
        axis = axis / np.linalg.norm(axis)
        high = (v - at) @ axis
        off = np.linalg.norm((v - at) - np.outer(high, axis), axis=1)
        tips = v[(high > .05 * d) & (high < .6 * d) & (off > .3 * d) & (off < .75 * d)]
        if not len(tips):
            return None
        tip = tips[rng.integers(len(tips))]
        foot = at + (tip - at) - axis * np.dot(tip - at, axis)          # the claw's place at girdle height
        claw = trimesh.creation.cylinder(radius=.17 * d, segment=(foot, foot + axis * .8 * d), sections=24)
        solid = cases._solid(p.metal)
        return None if solid is None else replace(p, metal=cases._mesh(solid - cases._solid(claw)))
    if fault == 'shank_thin':                        # a ring's band lies round y, its head at +z
        bore = p.order.inner_diameter_mm
        if p.order.kind != 'ring' or not bore or p.order.swivel:
            return None
        def thin(q):
            r = np.hypot(q[:, 0], q[:, 2])
            low = _weight(-q[:, 2] / np.maximum(r, 1e-9) / .5)          # full from 30 degrees below the middle
            inner = bore / 2                                        # the finger hole keeps its size
            k = 1 - (1 - THINNER) * low
            to = np.where(r > inner, inner + (r - inner) * k, r)
            y = q[:, 1] * np.where(low > 0, k, 1)
            return np.c_[q[:, 0] * to / np.maximum(r, 1e-9), y, q[:, 2] * to / np.maximum(r, 1e-9)]
        return _deformed(p, thin)
    if fault == 'head_lean':                         # the upper part leans in the photo's view
        h = v @ up
        foot, top = np.quantile(h, .55), h.max()
        pivot = v[np.abs(h - foot) < .05 * size].mean(axis=0)
        def lean(q):
            w = _weight((q @ up - foot) / max(top - foot, 1e-9) * 3)
            out = q.copy()
            for i in np.nonzero(w > 0)[0]:
                out[i] = Rotation.from_rotvec(np.radians(LEAN_DEG) * w[i] * toward).apply(q[i] - pivot) + pivot
            return out
        return _deformed(p, lean)
    if fault == 'loop_turned':                       # a bought ring or hook stands a quarter turned
        loops = [i for i, (name, _) in enumerate(p.findings) if 'ring' in name]       # not a chain, a pin or a post
        if not loops:
            return None
        i = int(rng.choice(loops))
        name, part = p.findings[i]
        turn = trimesh.transformations.rotation_matrix(np.pi / 2, up, part.bounds.mean(axis=0))
        parts = list(p.findings)
        parts[i] = (name, part.copy().apply_transform(turn))
        return replace(p, findings=tuple(parts))
    facing = v @ toward
    spot = v[rng.choice(np.nonzero(facing > np.quantile(facing, .7))[0])]
    if fault == 'leaf_mirrored':                     # one motif the other way round
        solid = cases._solid(p.metal)
        if solid is None:
            return None
        ball = cases._solid(trimesh.creation.icosphere(subdivisions=3, radius=.14 * size).apply_translation(spot))
        inside = solid ^ ball
        if inside.is_empty():
            return None
        flip = np.eye(4)
        flip[:3, :3] -= 2 * np.outer(right, right)
        flip[:3, 3] = spot - flip[:3, :3] @ spot
        other = cases._mesh(inside).apply_transform(flip)
        if any(np.linalg.norm(np.subtract(s.position, spot)) < .14 * size for s in p.stones):
            return None                              # a place without stones: mirroring would move their seats
        return replace(p, metal=cases._mesh((solid - ball) + cases._solid(other)))
    if fault == 'edge_soft':                         # relief round one place melted
        near = _weight(2 - np.linalg.norm(v - spot, axis=1) / (.13 * size))
        edges = p.metal.edges_unique
        out = v.copy()
        count = np.bincount(edges.ravel(), minlength=len(v))[:, None]
        for _ in range(60):
            total = np.zeros_like(v)
            np.add.at(total, edges[:, 0], out[edges[:, 1]])
            np.add.at(total, edges[:, 1], out[edges[:, 0]])
            out += near[:, None] * .6 * (total / np.maximum(count, 1) - out)
        return replace(p, metal=trimesh.Trimesh(out, p.metal.faces, process=False))
    raise ValueError(f'fault {fault!r}: one of {FAULTS}')


def spoil(piece: Piece, fault: str, seed: int) -> Piece | None:
    """The piece as photographed with one small fault, or None when it has nothing the fault can act on in sight."""
    p = as_photographed(piece.shown())
    for turn in range(12):
        out = _spoiled(p, fault, np.random.default_rng([seed, turn]))
        if out is None:
            continue
        out = replace(out, plated=tuple(x for x in out.plated if cases._plates(out.metal, x)))
        if changed(p, out) >= MIN_PIXELS:
            return out
    return None


def plan(pieces: dict[str, Piece], seed: int, faults: int, trues: int) -> list[tuple[str, str | None, Piece]]:
    """(design, fault or None, the piece to show): the faults spread evenly over the kinds and the designs."""
    names = random.Random(seed)
    designs = sorted(pieces)
    rows = [(d, None, as_photographed(pieces[d].shown())) for d in names.sample(designs, trues)]
    used, per = dict.fromkeys(FAULTS, 0), dict.fromkeys(designs, 0)
    tried = set()
    while len(rows) < trues + faults:
        options = [(used[f], per[d], names.random(), d, f) for d in designs for f in FAULTS if (d, f) not in tried]
        if not options:
            break
        *_, design, fault = min(options)
        tried.add((design, fault))
        bad = spoil(pieces[design], fault, seed + len(tried))
        if bad is not None:
            rows.append((design, fault, bad))
            used[fault] += 1
            per[design] += 1
            print('planned', len(rows), flush=True)
    names.shuffle(rows)
    return rows


def make_set(pieces: dict[str, Piece], out: Path, key: Path, seed: int, faults: int = 20, trues: int = 10,
             size: int = 900) -> list[dict]:
    out, key = Path(out).resolve(), Path(key).resolve()
    if key.is_relative_to(out):
        raise ValueError('the key must not lie among the cases: a reader is given that folder')
    out.mkdir(parents=True, exist_ok=True)
    names, rows = random.Random(seed + 1), []
    planned = plan(pieces, seed, faults, trues)
    with tempfile.TemporaryDirectory() as work:
        photos = {}
        for design, fault, shown in planned:
            if design not in photos:                 # one photo to a design: true and faulty are read against the same
                i = sorted(pieces).index(design)
                photos[design] = cases.stand_in_photo(pieces[design], np.random.default_rng([seed, i]),
                                                      Path(work) / design)[0]
            case = ''.join(names.choice('abcdefghjkmnpqrstuvwxyz23456789') for _ in range(6))
            pack = Path(work) / case
            text = judging.pack(photos[design], shown, pack, size=size)
            (out / case).mkdir()
            for picture in 'ABC':
                shutil.copyfile(pack / f'{picture}.jpg', out / case / f'{picture}.jpg')
            (out / case / 'card.txt').write_text(text.replace(str(pack), f'{out.name}/{case}'), encoding='utf-8')
            rows.append({'case': case, 'design': design, 'fault': fault})
            key.write_text(json.dumps(rows, indent=1) + '\n', encoding='utf-8')
            print(case, flush=True)
    return rows


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('pieces', type=Path)
    a.add_argument('out', type=Path)
    a.add_argument('--key', type=Path, required=True)
    a.add_argument('--seed', type=int, required=True)
    a = a.parse_args()
    make_set({f.stem: pickle.loads(f.read_bytes()) for f in sorted(a.pieces.glob('*.pkl'))}, a.out, a.key, a.seed)


if __name__ == '__main__':
    main()
