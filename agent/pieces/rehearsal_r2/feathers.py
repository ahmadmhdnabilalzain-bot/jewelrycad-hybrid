"""The bird's plumage: lapping enamel feathers (bench.feathering) over the collar, the shoulders, the thighs and the back.

Each feather's enamel is read off the photo at its open part; where the photo does not tell (or hides it), a mix in the
collar's own shares. The tail has stripes of its own (perch.py). All sizes and places are shown px (frame.py).
"""
from __future__ import annotations

from pathlib import Path

import body
import collar as neck
import manifold3d as m3d
import numpy as np
import seats
import trimesh
from matplotlib.colors import rgb_to_hsv
from PIL import Image
from scipy import ndimage

from bench import feathering
from frame import PX_PER_MM, SHOWN, mm
from perch import TAIL_Z

LEAF_PX, PITCH_PX = (24, 68), (23, 41)          # 0.9 x 2.6 mm, rows every 1.6 mm, as measured on the collar's three rows
UNEVEN = (2.0, 0.10, 6.0)                       # chased by hand: each feather's shift px, size and turn in degrees
LIFT_MM = 0.36                                  # a feather's tip over the next one, read by eye on a 7x zoom
DEPTH_MM = 0.38                                 # from a feather's skin to its cell's floor: 0.3 of enamel, its face lies under the rim
RIM_MM = neck.RIM_MM                            # cell walls: at 0.18 a post of 0.08 was left where three cells meet
BARB_SHARE, GRID_MM = 0.34, 0.045               # a gold feather's lines, and a grid that draws the edges without steps
ENGRAVED_MM = 0.02                              # fine barbs in the cells' floors: in the photo they shine through the clear enamel
OPEN_SHARE = 0.12                               # the open part's middle lies this share of the length past the leaf's own
# hue (turns) and least saturation, read on 7x zooms of the collar; gold itself sits at 0.10-0.17
HUES = {'enamel_green': ((0.19, 0.48), 0.30), 'enamel_red': ((0.90, 0.035), 0.35), 'enamel_blue': ((0.52, 0.75), 0.12)}
# colours the hue cannot tell (yellow is gold's own) or that lie between two of our leaves: found by eye on the zooms,
# each given to the one leaf nearest to it; the front of the neck is read feather by feather in collar.py
BY_EYE = {(886, 1585): 'enamel_yellow'}
SHARES = {'enamel_green': 0.72, 'enamel_red': 0.14, 'enamel_blue': 0.07, 'enamel_yellow': 0.07}    # counted on the collar
FRINGE_V = 1042                 # the feathers under the head are chased gold without enamel
MOUNT_LEAF_PX, MOUNT_PITCH_PX = (24, 68), (23, 41)      # shoulders, thighs and back; at (21, 56) most leaves are too small for a cell
COLLAR_ROWS_UP = 40              # the first row starts this far above the collar's edge: its tips then lie as in the photo
BACK_ENDS_V = 1645              # a feather of the back that reaches lower hangs over the tail like a drip
BELOW_THIGHS = [(500, 1606), (1100, 1606), (1100, 1700), (500, 1700)]      # legs and tail begin here
# how the feathers lie, root to tip
COLLAR_FLOW = [[(784, 1024), (764, 1095), (738, 1145), (700, 1195)], [(812, 1036), (796, 1110), (774, 1192)],
               [(852, 1036), (852, 1192)], [(900, 1046), (906, 1110), (918, 1200)],
               [(934, 1050), (944, 1095), (958, 1140), (984, 1200)]]
MOUNT_FLOW = [[(740, 1150), (668, 1182), (634, 1235), (627, 1300), (640, 1390), (674, 1488), (712, 1590)],
              [(925, 1150), (985, 1200), (1016, 1262), (1006, 1330), (990, 1400), (950, 1490), (895, 1590)],
              [(765, 1550), (752, 1625)], [(810, 1560), (808, 1625)], [(855, 1550), (862, 1625)]]
BACK_FLOW = [[(822, 1140), (815, 1300), (805, 1625)]]


def _photo_colour(hsv: np.ndarray, at_px: np.ndarray) -> str | None:
    u, v = (at_px / SHOWN).astype(int)
    patch = hsv[v - 14:v + 15, u - 8:u + 9].reshape(-1, 3)
    votes = {}
    for name, ((h0, h1), saturation) in HUES.items():
        hue = patch[:, 0]
        hit = (hue >= h0) & (hue <= h1) if h0 < h1 else (hue >= h0) | (hue <= h1)
        votes[name] = int((hit & (patch[:, 1] >= saturation)).sum())
    best = max(votes, key=votes.get)
    return best if votes[best] > 0.25 * len(patch) else None


def _open_part(outline: np.ndarray) -> np.ndarray:
    middle = outline.mean(0)
    return middle + 2 * OPEN_SHARE * (middle - outline[0])


def leaves(photo: Path) -> tuple[list, list]:
    """(front, back): each (enamel or None for chased gold, outline in photo px), upper feathers first."""
    hsv = rgb_to_hsv(ndimage.gaussian_filter(np.asarray(Image.open(photo).convert('RGB'), float) / 255, (1, 1, 0)))
    dice = np.random.default_rng(2)                 # hidden feathers: the collar's mix in no order, the same every build
    hand = np.random.default_rng(5)
    collar_flow = feathering.flow_along(COLLAR_FLOW)
    mount_flow = feathering.flow_along(MOUNT_FLOW)
    back_flow = feathering.flow_along([*MOUNT_FLOW, *BACK_FLOW])

    def laid(region, flow, holes=(), size=MOUNT_LEAF_PX, pitch=MOUNT_PITCH_PX) -> list:
        return [by_hand(q) for q in feathering.rows(region, size, pitch, holes, flow)]

    def by_hand(q: np.ndarray) -> np.ndarray:
        shift, size, turn = (s * np.clip(hand.normal(0, 0.5, n), -1, 1) for s, n in zip(UNEVEN, (2, 1, 1)))
        c, s = np.cos(np.radians(turn[0])), np.sin(np.radians(turn[0]))
        root = q[0]
        return root + shift + (q - root) @ np.array([[c, s], [-s, c]]) * (1 + size[0])

    def mixed() -> str:
        return str(dice.choice(list(SHARES), p=list(SHARES.values())))

    collar = laid([(u, v - COLLAR_ROWS_UP * (v < 1060)) for u, v in body.NECK_OUTLINE], collar_flow, (), LEAF_PX, PITCH_PX)
    mount = laid(body.GOLD_OUTLINE, mount_flow, (body.PEARL_OUTLINE, body.NECK_OUTLINE, BELOW_THIGHS))
    front = [(name, q / SHOWN) for name, q in neck.front(collar_flow)]          # read by hand, over plain chased gold
    front += [(None, q / SHOWN) for q in collar]
    front += [(_photo_colour(hsv, _open_part(q)) or mixed(), q / SHOWN) for q in mount]
    seen = np.array([_open_part(q * SHOWN) for _, q in front])
    for at, name in BY_EYE.items():
        nearest = int(np.linalg.norm(seen - at, axis=1).argmin())
        front[nearest] = (name, front[nearest][1])
    behind = [q for q in laid(body.GOLD_OUTLINE, back_flow, (body.NECK_OUTLINE,)) if q[:, 1].max() < BACK_ENDS_V]
    back = [(None if q[:, 1].mean() < FRINGE_V else mixed(), q / SHOWN) for q in [*collar, *behind]]
    return front, back


def flank(photo_scale: float) -> list:
    """Gold feathers for both flanks, drawn in the side view (feathering.flank_px, photo row): the front's rows run on round the body."""
    hand, k = np.random.default_rng(7), PX_PER_MM
    out = []
    for q in feathering.rows([(-5.6 * k, 990), (5.2 * k, 990), (5.2 * k, 1606), (-5.6 * k, 1606)], MOUNT_LEAF_PX, MOUNT_PITCH_PX):
        a, grow = np.radians(1.5 * UNEVEN[2] * np.clip(hand.normal(0, 0.5), -1, 1)), 1 + UNEVEN[1] * np.clip(hand.normal(0, 0.5), -1, 1)
        turned = (q - q[0]) @ np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]]) * grow
        out.append((q[0] + turned + 1.5 * UNEVEN[0] * np.clip(hand.normal(0, 0.5, 2), -1, 1)) / photo_scale)
    return out


def tail_spare():
    """The tail below the body, which has stripes of its own: under shown row 1610, only as deep as the tail. Deeper, it
    sheared the body's back feathers flat along that row (a facet edge the detail gate refused)."""
    top, (back, front) = mm(0, 1610)[1], TAIL_Z
    back, front = back + 0.06, front + 0.4       # fused with the tail behind, clear of its cells in front
    box = trimesh.creation.box((40, 40, front - back)).apply_translation((0, top - 20, (front + back) / 2))
    return seats.trimesh_to_manifold(box)


def cut(metal: trimesh.Trimesh, cam, laid: tuple[list, list], spare=()) -> tuple[trimesh.Trimesh, list]:
    front, back = laid
    return feathering.chase(metal, cam, front, lift=LIFT_MM, rim_mm=RIM_MM, spare=[*spare, tail_spare()], back=back,
                            depth=DEPTH_MM, barb_share=BARB_SHARE, grid=GRID_MM, engraved=ENGRAVED_MM, pointed=2, flank=flank(SHOWN), fair=2.0)


# two small cells on the back whose wall against the next one would be thinner than 0.25 mm: a point inside each
GOLD_AT = [(8.15, -4.30, -3.74), (2.55, -16.00, -3.50)]

OVER = 1.03


def left_gold(metal: trimesh.Trimesh, enamel: list) -> tuple[trimesh.Trimesh, list]:
    """The cells nearest GOLD_AT are not hollowed: those feathers keep their outline and stay gold."""
    bodies = [(name, body_) for name, mesh in enamel for body_ in seats.trimesh_to_manifold(mesh).decompose()]
    solid, shut = seats.trimesh_to_manifold(metal), set()
    for at in GOLD_AT:
        spot = m3d.Manifold.sphere(0.02, 12).translate(at)
        gaps = [cell.min_gap(spot, 1.0) for _, cell in bodies]
        nearest = int(np.argmin(gaps))
        if gaps[nearest] > 0.1:
            raise ValueError(f'no feather cell at {at}: rows or pitch changed, look for the films again')
        shut.add(nearest)
        cell = bodies[nearest][1]
        middle = np.array(cell.bounding_box()).reshape(2, 3).mean(0)
        solid = solid + cell + cell.translate(-middle).scale([OVER] * 3).translate(middle)      # no seam where they meet
    return seats.manifold_to_trimesh(solid), [(n, seats.manifold_to_trimesh(c)) for k, (n, c) in enumerate(bodies) if k not in shut]
