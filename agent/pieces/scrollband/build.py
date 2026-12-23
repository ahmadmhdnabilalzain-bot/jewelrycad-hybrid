"""scrollband: a wide band with raised rails, three acanthus and fleur-de-lis repeats and three sapphires.

    python agent/pieces/scrollband/build.py photo.png out/ [step_mm]     # from the repository's root, engine environment

Every number is read on the photo (see camera_fit.py) or is a named trade rule. No designer file was opened.
The piece is modelled with one repeat centred on the head (+Z) and turned into the photo's place at the end, so that
no wire crosses the chart's seam at the back.
"""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import manifold3d
import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2] / 'engine'), str(HERE)]
import camera_fit
import export
import seats
from bench import camera, checklist, look, solids, trace, wires
from bench.live import Part
from bench.piece import Piece
from final_check import ReadStones

BORE = camera_fit.BORE         # the size the photo was traced at
ORDERED = 18.9                  # mm, the ordered finger size; no size in the photo, so the order gives it
K = ORDERED / BORE              # everything traced is scaled by this: the photo fixes proportions, the order the size
WIDTH = 9.5                     # mm, read by the camera fit
FIELD_T, RAIL_T, GROOVE_T = 1.0 / K, 1.35 / K, 0.9 / K   # mm over the bore, as delivered: a 0.8 to 1.1 mm band
COMFORT = 0.5 / K               # mm the finger face is domed: none at the middle, this much at the edges
RAIL_FROM, FIELD_TO = 3.15, 2.85              # mm from the middle: the rail's inner edge, the field's edge
CHAMFER = 0.18                  # mm on the rails' outer and inner corners
FIELD = trace.Finger(BORE / 2 + FIELD_T)
REPEATS = 3                     # measured: stations 23.1 mm apart on a 69.2 mm round
PITCH = 2 * np.pi * FIELD.r / REPEATS
PHOTO_S0 = 4.6                  # mm, where the fleur's middle line stands in the photo's chart
STONE = 2.5                     # mm, round sapphire (measured 2.4 to 2.8, calibrated size)
RELIEF_H, RELIEF_LIFT = 0.65, 0.15            # mm: a leaf's blade stands 0.47 over the field, sunk 0.17 into it
BLADE_FULL = 1.25                             # traced widths are a blade's bright middle; its edges are fainter
RIB_W, RIB_H, RIB_LIFT = 0.34, 0.55, 0.38     # mm: the raised midrib that reads as carving (floor 0.25)
TIP_W = 0.45                                  # mm: a blade's tip is no sharper than this (polish, finish check)
RIB_FROM = 0.55                               # mm: blades this wide carry a midrib
ON_AXIS = 0.1                                 # mm: a traced point this near the fleur's mirror line lies on it
PEG_D, PEG_OVERLAP, PEG_ABOVE = 0.90, 0.15, 0.35   # mm: flat-topped round pegs, as the photo shows
SEAT_OVER_FIELD = 0.30                        # mm: the seat plane stands this high over the field
STEP = 0.04                     # mm: the carving's ridges stay edges and the surface passes; .055 passes neither
BLEND = 0.04                    # mm, blade into blade and field: carved edges, not flowing metal
BAND_SEGMENTS = 540             # facets round the band
SIMPLIFY = 0.0004               # mm the relief may move when its facets are merged; 0.002 fails the finish check

# Middle lines on the unwrapped photo, (s, v) mm, with a width per point. The wing is mirrored in v (top and bottom
# match on the photo); the fleur's half is mirrored in s about PHOTO_S0.
WING = {
    'stem': ([(14.1, 1.1), (13.0, 1.1), (11.8, 1.5), (11.0, 2.0), (10.2, 2.4), (9.3, 2.55), (8.5, 2.45),
              (7.85, 2.0), (7.55, 1.35), (7.75, 0.7), (8.25, 0.35), (8.8, 0.4), (9.05, 0.95), (8.85, 1.35),
              (8.5, 1.35)], [.45, .55, .65, .65, .65, .65, .62, .60, .60, .55, .52, .50, .48, .42, .40]),
    'leaf': ([(12.4, 1.2), (13.3, 1.4), (14.2, 1.55)], [.55, .45, .30]),
    'throat': ([(8.8, 2.45), (9.45, 1.75), (9.6, 1.0), (10.1, 0.55), (10.85, 0.45), (11.2, 0.9), (10.95, 1.3)],
               [.55, .50, .48, .48, .46, .42, .40]),
    'crest': ([(10.4, 2.2), (11.2, 2.3), (11.9, 2.5), (12.05, 2.8)], [.55, .50, .42, .30]),
    'hook': ([(10.8, 1.95), (11.8, 1.75), (12.8, 1.85), (13.3, 2.2), (12.95, 2.55)], [.55, .55, .50, .42, .30]),
    'frond': ([(11.0, 1.8), (11.5, 1.15), (11.95, 0.6), (11.75, 0.2)], [.55, .48, .40, .30]),
    'tie': ([(9.6, 1.1), (9.75, 0.35), (9.65, -0.05)], [.45, .45, .45]),
}
FLEUR = {
    'spear': ([(4.6, 1.1), (4.65, 2.0), (4.65, 2.75)], [.70, .60, .30]),
    'lobe': ([(4.65, 1.0), (5.0, 1.85), (5.6, 2.1), (6.15, 1.8), (6.35, 1.35), (6.05, 1.2)],
             [.55, .60, .60, .55, .45, .40]),
    'coil': ([(4.6, 0.65), (5.15, 0.2), (5.75, 0.0), (6.3, 0.3), (6.4, 0.75), (6.05, 1.1), (5.65, 0.95),
              (5.6, 0.65)], [.60, .60, .60, .55, .50, .48, .42, .40]),
    'leaf': ([(4.6, -0.2), (5.2, -0.7), (5.9, -1.05), (6.4, -0.85), (6.5, -0.45)], [.60, .65, .55, .45, .40]),
    'fan': ([(4.65, -0.7), (5.0, -1.45), (5.35, -2.05)], [.55, .50, .30]),
    'tail': ([(4.6, -0.5), (4.6, -1.7), (4.65, -2.65)], [.70, .60, .30]),
    'bud': ([(6.0, 0.05), (6.65, 0.15), (7.05, -0.25), (6.7, -0.55)], [.55, .55, .50, .40]),
    'drop': ([(6.35, 0.55), (6.75, 0.85), (6.95, 1.2)], [.35, .40, .55]),
    'knot': ([(4.6, 0.7), (5.05, 0.72)], [.55, .55]),
    'stem': ([(4.6, -0.6), (4.6, 0.15), (4.6, 1.05)], [.80, .80, .70]),
    'crown': ([(4.6, 2.1), (5.1, 2.45), (5.55, 2.35)], [.50, .48, .40]),
}


class Backing:
    """A thin shell just under the field's surface: the ornament's wires flow into one another on it. The band itself is
    exact CAD (rail_band) and hides the shell."""
    OUTER, INNER = FIELD_T - 0.08, FIELD_T - 0.45

    @property
    def bounds(self) -> np.ndarray:
        r = BORE / 2 + FIELD_T + 0.1
        return np.array([[-r, -FIELD_TO, -r], [r, FIELD_TO, r]])

    def distance(self, p: np.ndarray) -> np.ndarray:
        h = np.hypot(p[..., 0], p[..., 2]) - BORE / 2
        return np.maximum(np.maximum(h - self.OUTER, self.INNER - h), np.abs(p[..., 1]) - (FIELD_TO - 0.1))


def rail_band():
    """Exact band: a field, a groove each side and a raised rail at each edge, turned round the finger axis (+Y)."""
    half, c = WIDTH / 2, CHAMFER
    deep = -wires.BORE_SPARE
    right = [(half, deep), (half, RAIL_T - c), (half - c, RAIL_T), (RAIL_FROM + c, RAIL_T), (RAIL_FROM, RAIL_T - c),
             (RAIL_FROM, GROOVE_T), (FIELD_TO, GROOVE_T), (FIELD_TO, FIELD_T)]
    section = right + [(-v, h) for v, h in right[::-1]]                       # (v, height over the bore)
    outline = [(BORE / 2 + h, v) for v, h in section][::-1]                   # (radius, v), counter-clockwise
    return manifold3d.CrossSection([outline]).revolve(BAND_SEGMENTS).rotate((90, 0, 0))


def finger_face():
    """The hole, cut last, with a comfort fit: a finger face domed across the width."""
    v = np.linspace(-WIDTH / 2 - 0.5, WIDTH / 2 + 0.5, 81)
    outline = [(0.0, v[0])] + [(BORE / 2 + COMFORT * (2 * x / WIDTH) ** 2, x) for x in v] + [(0.0, v[-1])]
    return manifold3d.CrossSection([outline]).revolve(BAND_SEGMENTS).rotate((90, 0, 0))


def _wire(name: str, traced, offset: float, flip_s: bool = False, flip_v: bool = False) -> list[wires.Wire]:
    """A traced blade and, when it is wide enough to show one, its midrib."""
    points, width = traced
    p = np.asarray(points, float) - [PHOTO_S0, 0]
    p[np.abs(p[:, 0]) < ON_AXIS, 0] = 0          # else the two halves draw its ridge twice, with a nick between
    p *= [-1 if flip_s else 1, -1 if flip_v else 1]
    p += [offset, 0]
    out = [wires.Wire(name, p, width=list(np.clip(np.multiply(width, BLADE_FULL), TIP_W, None)), height=RELIEF_H, lift=RELIEF_LIFT, smooth=0.002)]
    if max(width) >= RIB_FROM:
        out.append(wires.crest(f'{name} rib', p, RIB_W, RIB_H, RIB_LIFT, smooth=0.002))     # the photo's sharp line
    return out


def ornament() -> list[wires.Wire]:
    out = []
    for k in range(-(REPEATS // 2), REPEATS - REPEATS // 2):
        for flip_s in (False, True):
            for name, t in WING.items():
                out += [w for flip_v in (False, True) for w in _wire(f'wing {name} {k}', t, k * PITCH, flip_s, flip_v)]
            for name, t in FLEUR.items():
                out += _wire(f'fleur {name} {k}', t, k * PITCH, flip_s)
    return out


def turn() -> np.ndarray:
    """From the modelled place to the photo's: round the finger axis by the fleur's angle."""
    return trimesh.transformations.rotation_matrix(PHOTO_S0 / FIELD.r, [0, 1, 0])


def station(s_mm: float) -> seats.Setting:
    """One sapphire in four flat-topped round pegs standing straight on the field: no basket, as the photo shows."""
    frame = seats.frame_at(FIELD.place(s_mm, 0.0), FIELD.normal(s_mm, 0.0), u_dir=(0, 1, 0))
    seat = seats.offset_frame(frame, dz=SEAT_OVER_FIELD)
    cut = seats.seat_only(STONE, seat, depth=FIELD_T + SEAT_OVER_FIELD + 0.5, hole_ratio=0.6, stone_type='sapphire')
    top = SEAT_OVER_FIELD + seats.girdle_top(STONE) + PEG_ABOVE
    out_r = STONE / 2 + PEG_D / 2 - PEG_OVERLAP
    pegs = [manifold3d.Manifold.cylinder(top + 0.4, PEG_D / 2, PEG_D / 2, 72)
            .translate((out_r * np.cos(a), out_r * np.sin(a), -0.4)) for a in np.radians([45, 135, 225, 315])]
    cut.kind = 'prong'
    cut.retainers = [seats.place(peg, frame) for peg in pegs]
    return cut


def stations() -> list[seats.Setting]:
    return [station((k + 0.5) * PITCH) for k in range(REPEATS)]


def stones(settings) -> list[export.Stone]:
    out = []
    for st in settings:
        seat = turn() @ st.stones[0][1]
        centre = (seat[:3, 3] + seat[:3, 2] * seats.girdle_height(STONE)) * K
        out.append(export.Stone('round', (STONE * K,), tuple(centre), tuple(seat[:3, 2]), 'prong', tuple(seat[:3, 0]),
                                material='sapphire'))
    return out


def castings(step: float = STEP) -> tuple[trimesh.Trimesh, list[export.Stone]]:
    relief = wires.solid(FIELD, ornament(), Backing(), fillet=BLEND, step=step)
    settings = stations()
    metal = seats.trimesh_to_manifold(relief).simplify(SIMPLIFY) + rail_band()
    man = seats.apply_settings(metal, settings, max_faces=None)
    man = solids.only_body(man - finger_face(), 'scrollband')
    mesh = seats.manifold_to_trimesh(man)
    mesh.apply_transform(turn())
    mesh.apply_scale(K)
    return mesh, stones(settings)


# ---------------------------------------------------------------- the same piece as named parts, for bench.live

LOOK_STEP = 0.10                # mm, the carving while its shapes are being changed; build() keeps STEP


def _placed(solid):
    """Turned to the photo's place, the finger hole cut."""
    return (solid - finger_face()).rotate((0, np.degrees(PHOTO_S0 / FIELD.r), 0)).scale((K, K, K))


def _rail_slabs():
    r = BORE / 2 + RAIL_T + 1
    one = manifold3d.Manifold.cube((2 * r, WIDTH, 2 * r), True)
    return one.translate((0, RAIL_FROM + WIDTH / 2, 0)) + one.translate((0, -RAIL_FROM - WIDTH / 2, 0))


def band_part():
    """The field and its grooves, the three seats cut."""
    cutters = [replace(st, retainers=[]) for st in stations()]
    return _placed(seats.apply_settings(rail_band() - _rail_slabs(), cutters, max_faces=None))


def rails_part():
    return _placed(rail_band() ^ _rail_slabs())


class OneRepeat(Backing):
    """The hidden shell of the repeat at the head alone: the other two are the same, turned."""
    HALF = PITCH / 2 - 0.1

    @property
    def bounds(self) -> np.ndarray:
        r, side = super().bounds[1, 0], self.HALF / FIELD.r
        return np.array([[-r * np.sin(side), -FIELD_TO, r * np.cos(side) / 2], [r * np.sin(side), FIELD_TO, r]])

    def distance(self, p: np.ndarray) -> np.ndarray:
        return np.maximum(super().distance(p), np.abs(np.arctan2(p[..., 0], p[..., 2])) * FIELD.r - self.HALF)


def _carving(traced: dict, mirrors, step: float):
    """One ornament, computed once and set at every repeat, on the hidden shell that joins its blades."""
    found = [w for name, t in traced.items() for flip_s, flip_v in mirrors for w in _wire(name, t, 0, flip_s, flip_v)]
    carved = seats.trimesh_to_manifold(wires.solid(FIELD, found, OneRepeat(), fillet=BLEND, step=step))
    under = manifold3d.Manifold.cylinder(WIDTH, FIELD.r - 0.03, FIELD.r - 0.03, BAND_SEGMENTS, True)
    carved -= under.rotate((90, 0, 0))                     # the shell hides under the field: not drawn
    return _placed(manifold3d.Manifold.batch_boolean(
        [carved.rotate((0, 360 / REPEATS * k, 0)) for k in range(REPEATS)], manifold3d.OpType.Add))


def wing_part(step: float):
    return _carving(WING, [(a, b) for a in (False, True) for b in (False, True)], step)


def fleur_part(step: float):
    return _carving(FLEUR, [(False, False), (True, False)], step)


def stations_part():
    """The twelve pegs."""
    return _placed(manifold3d.Manifold.batch_boolean([r for st in stations() for r in st.retainers], manifold3d.OpType.Add))


def stones_part() -> list[export.Stone]:
    return stones(stations())


def parts(photo) -> list[Part]:
    return [Part('band', band_part), Part('rails', rails_part), Part('wing', wing_part, LOOK_STEP),
            Part('fleur', fleur_part, LOOK_STEP), Part('stations', stations_part), Part('stones', stones_part)]


def sized(cam: camera.Camera) -> camera.Camera:
    """The traced camera for the piece at the ordered size: the same picture from K times the distance."""
    return replace(cam, dist=cam.dist * K)


def camera_of(photo) -> camera.Camera:
    return sized(camera.Camera.load(Path(__file__).with_name('camera.json')))


def build(photo) -> Piece:
    """The exam's contract: the camera fitted to this photo is kept beside this file (camera_fit.py)."""
    metal, gems = castings()
    order = checklist.Order('ring', '18k', 'yellow', inner_diameter_mm=ORDERED, design='scrollband')
    return Piece(metal, gems, order, camera_of(photo), [ReadStones('accent', 'round', REPEATS, STONE * K)])

def main(photo: str, out: str, step: str = str(STEP)) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cam = camera.Camera.load(out / 'camera.json') if (out / 'camera.json').exists() else None
    if cam is None:
        camera_fit.main(photo, str(out))
        cam = camera.Camera.load(out / 'camera.json')
    cam = sized(cam)
    metal, gems = castings(float(step))
    over = look.outline(photo, cam, metal)
    over['image'].save(out / 'outline.png')
    order = checklist.Order('ring', '18k', 'yellow', inner_diameter_mm=ORDERED, design='scrollband')
    rep = checklist.sign_off(metal, gems, order, out, photo_stones=[ReadStones('accent', 'round', REPEATS, STONE * K)])
    rep['outline_overlap'] = over['overlap']
    print('outline', over['overlap'], '| grams', rep['grams'], '| faces', rep['faces'], '| castable', rep['castable'],
          '| failing', rep['failing'], '| notes', rep['notes'])
    views = look.render(metal, [export.gem_mesh(g) for g in gems], cam, out / 'views', 'yellow')
    look.sheet(photo, views).save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:4]))
