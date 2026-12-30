"""rg158: a split band whose two arms cross at the head, a pointed peak, a wire loop and an S ribbon of six stones.

    python agent/pieces/rg158/build.py photo.png out/          # from the repository's root, engine environment

Every number is read on the photo (px, or mm read through the camera found from it) or is a trade rule named beside it.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import seats
from bench import camera, checklist, look, plates, solids, trace, wires
from bench.piece import Piece, own_photo
from final_check import ReadStones

BORE = 17.35                                    # US 7
T = 1.0                                         # band thickness: the photo's rim, at the casting floor of a shank
HEAD = trace.Finger(BORE / 2 + T)               # the chart: the band's outer face

# The camera: a pinhole fitted to the plain band's edges (top and bottom, inner and outer circles) read on the photo,
# the two arms at the front leaving the plane by k*cos (NOTES.md). `bench.camera.fit_ring` reads this split band wrong.
CAMERA = {'rot': [[0.9994, 0.0316, 0.0105], [-0.0274, 0.9601, -0.2783], [-0.0188, 0.2779, 0.9604]],
          'dist': 119.39, 'focal': 12032.0, 'cx': 1286.33, 'cy': 1132.8}

# ---- edges on the photo, px (the near part) and mm on HEAD (the sides and back, read through the camera)
LEFT_PX = [(828, 1237), (926, 1204), (1004, 1174), (1036, 1151), (1139, 1084), (1223, 1016), (1246, 1006),
           (1262, 1037), (1277, 1091), (1295, 1140), (1342, 1178), (1392, 1136), (1361, 1077), (1334, 1017),
           (1308, 941), (1282, 865), (1264, 811), (1227, 852), (1170, 898), (1131, 933), (1087, 962), (1033, 1001),
           (954, 1043), (903, 1071), (830, 1102), (738, 1106)]
LEFT_MID = [(-18.0, 0.0), (-16.0, 0.1), (-14.0, 0.35), (-11.8, 0.66), (-9.4, 0.93), (-7.1, 1.17)]
RIGHT_LOWER_PX = [(1628, 1540), (1571, 1504), (1514, 1461), (1456, 1404), (1397, 1329)]
RIGHT_UPPER_PX = [(1465, 1283), (1548, 1312), (1605, 1346), (1662, 1376), (1726, 1404)]
RIGHT_MID = [(7.2, -1.43), (9.0, -1.35), (10.6, -1.12), (13.0, -0.68), (15.0, -0.3), (17.0, -0.06), (19.0, 0.0)]
BAND_W = 1.45                                   # the arms' width on the sides, read at the same places
RIBBON_PX = [(1048, 1157), (1066, 1150), (1127, 1142), (1193, 1159), (1248, 1162), (1292, 1145), (1415, 1133),
             (1524, 1122), (1583, 1122), (1640, 1127), (1697, 1154), (1734, 1187), (1759, 1232), (1768, 1283),
             (1766, 1335), (1757, 1398), (1733, 1424), (1727, 1372), (1714, 1336), (1681, 1319), (1635, 1302),
             (1577, 1295), (1551, 1301), (1458, 1313), (1397, 1327), (1336, 1338), (1275, 1344), (1213, 1338),
             (1165, 1316), (1125, 1284), (1094, 1247), (1065, 1201)]
# The thin loop's middle line, px: it starts in the peak, runs over the top, down the left (in front of the left arm)
# and under the head into the right arm. Each point is read at the radius the wire has there (HEAD.r + LOOP_LIFT).
LOOP_PX = [(1103, 969), (1046, 889), (983, 847), (932, 833), (872, 840), (818, 882), (776, 954), (757, 1046),
           (756, 1120), (777, 1230), (818, 1321), (884, 1417), (973, 1502), (1076, 1568), (1183, 1607), (1293, 1623),
           (1402, 1618), (1511, 1584), (1586, 1546), (1648, 1510)]
LOOP_LIFT = [-0.5, -0.35, -0.25, -0.2, -0.2, -0.15, 0.0, 0.2, 0.3, 0.3, 0.2, -0.1, -0.25, -0.3, -0.3, -0.3, -0.3,
             -0.35, -0.45, -0.55]               # over the left arm it rides on top; its ends dive into the arms
STRUT_PX = [(1652, 1296), (1657, 1336), (1668, 1380), (1678, 1408)]     # the small brace under the ribbon's right end

STONES_PX = [(1123, 1237), (1235, 1263), (1381, 1251), (1518, 1230), (1636, 1231), (1718, 1272)]
STONE_D = [1.0, 1.2, 1.3, 1.2, 1.1, 0.9]        # calibrated melee nearest the sizes read on the photo (px / 110)
END_BEADS_PX = [(1100, 1194), (1740, 1302)]
BEAD_D = 0.5                                    # CONVENTIONS §3 pavé beads Ø0.43-0.65
BITE = 0.08                                     # a bead reaches this far over a girdle
RIBBON_UPPER = 10                               # the first of RIBBON_PX are its upper edge
SPARE = 0.12                                    # metal inside the finger hole, cut away exactly by the last step
TOP = 0.25                                      # the ribbon's face above HEAD


def cam_from_photo() -> camera.Camera:
    return camera.Camera(np.array(CAMERA['rot']), CAMERA['dist'], CAMERA['focal'], CAMERA['cx'], CAMERA['cy'],
                         2600, 2600)


def on_head(cam, pixels, lift) -> list[tuple]:
    """Photo px -> (s, v) on HEAD, each read `lift` (one, or one per point) above it: what stands higher on the finger
    lands elsewhere in the photo, so an outline's upper edge (inner face) and lower edge (outer) are read apart."""
    out = []
    for p, h in zip(pixels, np.broadcast_to(lift, len(pixels))):
        chart = trace.Finger(HEAD.r + h)
        s, v = trace.to_chart(cam, chart, [p])[0]
        out.append((s * HEAD.r / chart.r, v))
    return out


def edge(mid, side: int) -> list[tuple]:
    """The upper (1) or lower (-1) edge of an arm's side, from its middle line."""
    return [(s, v + side * BAND_W / 2) for s, v in mid]


def head(cam) -> plates.Plates:
    tip = LEFT_PX.index((1264, 811))
    low, up = -0.15, -0.4                       # the radius the lower and the upper edges are seen at
    # The shank is ONE outline, open at the head only: from the right arm's end under the ribbon, along its lower
    # edge, across the back, up the left arm to its peak, and home along the upper edges. (Separate plates that
    # overlap at the sides leave a ridge: the fillet doubles up where two faces coincide.)
    turn = 2 * np.pi * HEAD.r
    across = np.linspace(22.0, turn - 22.0, 6)
    head_left = on_head(cam, LEFT_PX, [low] * (tip + 1) + [up] * (len(LEFT_PX) - tip - 1))
    band = (on_head(cam, RIGHT_LOWER_PX[::-1], low) + edge(RIGHT_MID, -1) + [(s, -BAND_W / 2) for s in across]
            + [(s + turn, v) for s, v in edge(LEFT_MID, -1) + head_left + edge(LEFT_MID, 1)[::-1]]
            + [(s, BAND_W / 2) for s in across[::-1]] + edge(RIGHT_MID, 1)[::-1]
            + on_head(cam, RIGHT_UPPER_PX[::-1], up))
    peak = len(RIGHT_LOWER_PX) + len(RIGHT_MID) + len(across) + len(LEFT_MID) + tip
    ribbon = on_head(cam, RIBBON_PX[:RIBBON_UPPER], -T + 0.35) + on_head(cam, RIBBON_PX[RIBBON_UPPER:], TOP)
    return plates.Plates(HEAD, [
        plates.Plate('band', band, -T - SPARE, T + SPARE, 0.22, (0, peak, len(band) - 1)),
        plates.Plate('ribbon', ribbon, -T - SPARE, T + TOP + SPARE, 0.2)], fillet=0.12)


def curves(cam) -> list[wires.Wire]:
    return [wires.Wire('loop', on_head(cam, LOOP_PX, LOOP_LIFT), width=0.80, height=0.85, lift=LOOP_LIFT),
            wires.Wire('strut', on_head(cam, STRUT_PX, -0.55), width=0.55, height=0.65, lift=-0.55)]


def spread(frames, gap: float = 0.02) -> list[np.ndarray]:
    """The row as the setter lays it out: from the centre stone outwards, neighbours that would touch are moved apart
    along the row."""
    at = [f[:3, 3].copy() for f in frames]
    mid = int(np.argmax(STONE_D))
    for chain in (range(mid + 1, len(at)), range(mid - 1, -1, -1)):
        for i in chain:
            j = i - 1 if i > mid else i + 1
            away = at[i] - at[j]
            need = (STONE_D[i] + STONE_D[j]) / 2 + gap
            if np.linalg.norm(away) < need:
                at[i] = at[j] + away / np.linalg.norm(away) * need
    face = trace.Finger(HEAD.r + TOP)
    out = []
    for p in at:
        s, v, _ = face.read(p)
        out.append(seats.frame_at(face.place(s, v), face.normal(s, v)))
    return out


def stone_frames(cam, pixels, height: float) -> list[np.ndarray]:
    """A frame on the ribbon's face under each pixel; the pixel is read `height` above the face (girdle, bead top)."""
    at = trace.Finger(HEAD.r + TOP + height)
    face = trace.Finger(HEAD.r + TOP)
    out = []
    for s, v in trace.to_chart(cam, at, pixels):
        s_face = s * face.r / at.r
        out.append(seats.frame_at(face.place(s_face, v), face.normal(s_face, v)))
    return out


def bead_frames(frames, ends) -> list[np.ndarray]:
    """Shared beads where the photo has them: two at each seam (above and below the row) and one at each end (`ends`)."""
    at = [f[:3, 3] for f in frames]
    reach = [d / 2 + BEAD_D / 2 - BITE for d in STONE_D]
    out = []
    for i in range(len(at) - 1):
        along = at[i + 1] - at[i]
        gap = np.linalg.norm(along)
        along = along / gap
        x = (gap ** 2 + reach[i] ** 2 - reach[i + 1] ** 2) / (2 * gap)
        y = np.sqrt(max(reach[i] ** 2 - x ** 2, 0.0))
        across = np.cross(frames[i][:3, 2], along)
        out += [seats.offset_frame(frames[i], 0, *(frames[i][:3, :3].T @ (x * along + side * y * across))[:2])
                for side in (-1, 1)]
    for i, seen in zip((0, len(at) - 1), ends):      # the end bead: the photo's direction, the rule's distance
        away = seen[:3, 3] - at[i]
        x, y = (frames[i][:3, :3].T @ (reach[i] * away / np.linalg.norm(away)))[:2]
        out.append(seats.offset_frame(frames[i], 0, x, y))
    return out


def settings(cam):
    frames = spread(stone_frames(cam, STONES_PX, 0.15))
    stones = [seats.seat_only(d, f, depth=2.0, hole_ratio=0.5, cone_half_angle_deg=48.0)   # opens past the pavilion
              for d, f in zip(STONE_D, frames)]
    pin = seats.cq_to_manifold(seats.bead_pin(BEAD_D, 0.45), *seats.bead_tess(BEAD_D))
    stones[0].retainers += [seats.place(pin, f) for f in bead_frames(frames, stone_frames(cam, END_BEADS_PX, 0.3))]
    return stones


def castings(cam, step: float = 0.032):
    metal = wires.solid(HEAD, curves(cam), head(cam), fillet=0.12, step=step)
    sets = settings(cam)
    man = seats.apply_settings(seats.trimesh_to_manifold(metal).simplify(0.0004), sets, max_faces=None)
    man = solids.only_body(man - wires.finger_hole(BORE), 'rg158')
    gems = []
    for s in sets:
        d, seat, _ = s.stones[0]
        centre = seat[:3, 3] + seat[:3, 2] * (seats.girdle_height(d, 'seat') + 0.015 * d)   # middle of the girdle
        gems.append(export.Stone('round', (d,), tuple(centre), tuple(seat[:3, 2]), 'bead', tuple(seat[:3, 0])))
    return seats.manifold_to_trimesh(man), gems


def order_and_count() -> tuple[checklist.Order, list]:
    return (checklist.Order('ring', '18k', 'rose', inner_diameter_mm=BORE, design='rg158'),
            [ReadStones('centre', 'round', 1, 1.3), ReadStones('accent', 'round', 5, 1.1)])     # counted on the photo


def build(photo) -> Piece:
    """The exam's contract: the camera is fitted already (CAMERA), so `photo` only names what it came from."""
    own_photo(photo, '2600x2600')
    cam = cam_from_photo()
    metal, gems = castings(cam)
    order, counted = order_and_count()
    return Piece(metal, gems, order, cam, counted)

def main(photo: str, out: str, step: str = '0.032') -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cam = cam_from_photo()
    im = Image.open(photo).convert('RGBA')
    a = np.array(im)
    a[..., 3] = np.where(a[..., 3] > 240, 255, 0)        # the photo's floor shadow is not metal
    clean = Image.fromarray(a)
    look.wires_over(photo, cam, HEAD, curves(cam)).save(out / 'wires.png')
    metal, gems = castings(cam, float(step))
    over = look.outline(clean, cam, metal)
    over['image'].save(out / 'outline.png')
    order, counted = order_and_count()
    rep = checklist.sign_off(metal, gems, order, out, photo_stones=counted)
    rep['camera_overlap'] = over['overlap']
    (out / 'sign_off.json').write_text(json.dumps(rep, indent=1), encoding='utf-8')
    print('outline', over['overlap'], '| castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'])
    views = look.render(metal, [export.gem_mesh(g) for g in gems], cam, out / 'views', 'rose')
    look.sheet(photo, views).save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:4]))
