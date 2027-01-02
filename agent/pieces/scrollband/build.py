"""scrollband: a wide band with raised rails, three acanthus and fleur-de-lis repeats and three sapphires.

    python agent/pieces/scrollband/build.py photo.png out/       # from the repository's root, engine environment

Every number is read on the photo (camera_fit.py, carving.py) or is a named trade rule. No designer file was opened.
The piece is modelled with one repeat centred on the head (+Z) and turned into the photo's place at the end.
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
import carving
import export
import seats
from bench import camera, checklist, finish, held, look, solids, trace
from bench.live import Part
from bench.piece import Piece, own_photo
from final_check import ReadStones

MARK = '618x618:000000300058010c04c60553074b2b23312e1d1c1a181c7009e00780060000000000004007a00e701b383aac78b4d45cced0e2e0e5e063003600380018000000'
ORDERED = 18.9                  # mm, the ordered finger size; no size in the photo, so the order gives it
FIELD_T = 1.0                   # mm, the band under the ornament. The photo's drawing has 0.35: no caster takes that
R = ORDERED / 2 + FIELD_T       # mm, the field as made
K = R / camera_fit.FIELD_R      # everything traced is scaled by this: the outside is the photo's, the finger hole the order's
WIDTH, RAIL_FROM = camera_fit.WIDTH * K, camera_fit.RAIL_FROM * K
RAIL_UP = (camera_fit.RAIL_R - camera_fit.FIELD_R) * K      # mm the rails stand over the field: straight walls, no groove
COMFORT, DOME = 0.55, 3.7       # mm the finger face falls away at the edges, and how late: a side face as slim as the photo's
CHAMFER, EASED = 0.18, 0.09     # mm on the rails' outer and inner corners
# the light version: one shallow hollow in the finger face with soft ends, between the two stones on the side the photo does not look
# onto. 0.84 mm of the field is left there (the engine's floor is 0.80)
DISH, DISH_V, DISH_DEG = 0.16, (1.1, 2.4), (20, 43)         # mm deep; |v| and degrees from its middle where it is full and where it ends
FIELD = trace.Finger(R)
REPEATS = 3                     # measured: three light holes in the far wall, 120 degrees apart
PITCH = 2 * np.pi * R / REPEATS
PHOTO_S0 = 4.03 * K             # mm, where the fleur's middle line stands in the photo's chart
FLEUR_AT = 4.06                 # mm, the same line in the chart carving.WING was traced in
CARVED_S = -0.07 * K            # mm the carving lies off the middle between two stones: both halves of it read on the photo
WING_V = -0.04                  # mm the wings lie off the band's middle: upper and lower half read on the photo
STONE = 2.2                     # mm, round sapphire: 2.0 to 2.2 measured, calibrated size
PEG_D = 0.86 * K                # mm: flat-topped round pegs, as the photo shows
PEG_AT = np.hypot(.866, .91) * K               # mm from the stone's middle to a peg's
PEG_TOP = 0.716 * K             # mm over the field, read where pegs meet their mirror image
PEG_ABOVE = 0.625               # mm a peg stands over the girdle. Less lifts the girdle off the photo's outline (1.5 px), more brings the
#                                 sapphire's tip under 0.1 from the finger: test_parts holds both
PEG_EDGE = 0.07                 # mm, the bevel round a peg's flat top
LAP = 0.14                      # mm each peg lies over the stone's edge at the least, when set
WAY_IN = 0.03                   # mm the pegs stand clear of the stone all round, as cast
LEAN, BEND_AT = 20.5, 0.2      # degrees a peg is cast leaning out, and mm under the field about which it is pushed upright: a stout
#                                 peg on a thick band bends in its root. Under 20 it holds less than LAP
SETTLE = 0.037                  # mm a peg goes into its root as it is pushed upright: as much gold shows after it as before
PEG_ROOT = 0.5                  # mm a peg reaches into the band
LIGHT_HOLE = 0.3                # of the stone: the 0.6 mm hole seen in the band's inside
BAND_SEGMENTS = 720             # facets round the band


def turned(outline):
    return manifold3d.CrossSection([outline]).revolve(BAND_SEGMENTS).rotate((90, 0, 0))


def rail_band():
    """Exact band: the field and a raised rail at each edge, turned round the finger axis (+Y)."""
    half, top, c, e = WIDTH / 2, R + RAIL_UP, CHAMFER, EASED
    a = np.radians(np.linspace(0, 90, 21))
    right = [(half, ORDERED / 2 - .5)] + [(half - c + c * np.cos(x), top - c + c * np.sin(x)) for x in a]
    right += [(RAIL_FROM + e - e * np.sin(x), top - e + e * np.cos(x)) for x in a] + [(RAIL_FROM, R)]
    return turned([(r, v) for v, r in right + [(-v, r) for v, r in right[::-1]]][::-1])


def hollow(a: np.ndarray, v: np.ndarray) -> np.ndarray:
    """How deep the light version's hollow is, angle by v."""
    def ends(x, full, end):
        return 1 - carving.smoothstep(np.clip((x - full) / (end - full), 0, 1))
    return DISH * ends(abs((np.degrees(a) + 180) % 360 - 180), *DISH_DEG)[:, None] * ends(abs(v), *DISH_V)


def finger_face(light: bool = False):
    """The hole, cut last, with a comfort fit: the finger face falls away towards the band's edges. light: with one
    shallow hollow where the photo does not look."""
    v = np.linspace(-WIDTH / 2 - 0.3, WIDTH / 2 + 0.3, 193)
    fall = COMFORT * abs(2 * v / WIDTH) ** DOME
    if not light:
        return turned([(0.0, v[0])] + list(zip(ORDERED / 2 + fall, v)) + [(0.0, v[-1])])
    a = np.linspace(0, 2 * np.pi, BAND_SEGMENTS, endpoint=False)
    r = ORDERED / 2 + fall + hollow(a, v)
    face = np.stack([r * np.sin(a)[:, None], np.broadcast_to(v, r.shape), r * np.cos(a)[:, None]], -1)
    n, m = r.shape
    i, k = (x.ravel() for x in np.meshgrid(np.arange(n), np.arange(m - 1), indexing='ij'))
    p, q = i * m + k, (i + 1) % n * m + k
    ends = [(np.arange(n) * m + c, n * m + e) for e, c in enumerate((0, m - 1))]
    faces = [np.c_[p, q, q + 1], np.c_[p, q + 1, p + 1]]
    faces += [np.c_[ring, np.full(n, tip), np.roll(ring, -1)][:, ::1 if e == 0 else -1] for e, (ring, tip) in enumerate(ends)]
    mesh = trimesh.Trimesh(np.vstack([face.reshape(-1, 3), [[0, v[0], 0], [0, v[-1], 0]]]), np.vstack(faces), process=False)
    if mesh.volume < 0:
        mesh.invert()
    return seats.trimesh_to_manifold(mesh)


def turn() -> np.ndarray:
    """From the modelled place to the photo's: round the finger axis by the fleur's angle."""
    return trimesh.transformations.rotation_matrix(PHOTO_S0 / R, [0, 1, 0])


def station(s_mm: float, set_: bool = False) -> seats.Setting:
    """One sapphire in four flat-topped round pegs on the field: no basket, as the photo shows. As cast the pegs lean out and the
    stone goes in between them; set_: pushed upright, as the photo shows them, each with the stone's edge in its seat."""
    frame = seats.frame_at(FIELD.place(s_mm, 0.0), FIELD.normal(s_mm, 0.0), u_dir=(0, 1, 0))
    up = PEG_TOP - PEG_ABOVE - seats.girdle_top(STONE)                         # the seat plane over the field
    cut = seats.seat_only(STONE, seats.offset_frame(frame, dz=up), depth=FIELD_T + up + 0.5, hole_ratio=LIGHT_HOLE, stone_type='sapphire')
    # it follows the stone's own underside too, for the light hole is small and leaves it much to lie on; WAY_IN beside it
    tan = [np.tan(np.radians(seats.GEM[k])) for k in ('pavilion_deg', 'crown_deg')]
    wide, half = STONE / 2, export.CUTS['round'][2] * STONE / 2                                                  # half the girdle's height
    mid = seats.girdle_height(STONE) + seats.GEM['girdle'] * STONE / 2
    low, top = mid - half, mid + half
    round_ = lambda outline: seats.place(manifold3d.CrossSection([outline]).revolve(192), cut.stones[0][1])
    bed = [(0, low - (wide + .03) * tan[0]), (wide + .03, low), (wide + .03, low + .03)]
    way = cut.cutters + [round_(bed + [(wide + WAY_IN, low + .03), (wide + WAY_IN, low + 2), (0, low + 2)])]       # down which the stone comes
    foot = -up - .25                                       # the peg's inner face runs on into the band: a toe left there rises as a low step when it leans
    stone = round_([(0, foot), (wide + .03, foot), (wide + .03, top), (wide, top), (0, top + wide * tan[1])])       # and where it lies
    r, tall = PEG_D / 2, PEG_TOP + PEG_ROOT
    peg = (manifold3d.Manifold.cylinder(tall - PEG_EDGE, r, r, 96)
           + manifold3d.Manifold.cylinder(PEG_EDGE, r, r - PEG_EDGE, 96).translate((0, 0, tall - PEG_EDGE))).translate((0, 0, -PEG_ROOT))
    cut.kind, pegs = 'prong', []
    for a in np.arctan2([.866, .866, -.866, -.866], [.91, -.91, .91, -.91]):
        root = np.array([PEG_AT, 0, -BEND_AT])
        cast_ = lambda solid: solid.translate(-root + [0, 0, SETTLE]).rotate((0, LEAN, 0)).translate(root)
        set_up = lambda solid: solid.translate(-root).rotate((0, -LEAN, 0)).translate(root - [0, 0, SETTLE])
        turned_ = lambda solid, deg: solid.rotate((0, 0, deg))
        there = lambda solid: seats.place(turned_(solid, np.degrees(a)), frame)
        back = np.linalg.inv(frame)[:3]
        here = [turned_(c.transform(back), -np.degrees(a)) for c in way]
        # one and the same peg twice: the seat cut upright where the stone lies, then the way in where it stands as cast
        upright = peg.translate((PEG_AT, 0, 0)) - turned_(stone.transform(back), -np.degrees(a))
        cast = manifold3d.Manifold.batch_boolean([cast_(upright), *here], manifold3d.OpType.Subtract)
        pegs.append(there(set_up(cast) - turned_(stone.transform(back), -np.degrees(a)) if set_ else cast))
    cut.cutters, cut.post_cutters, cut.retainers = way, [], pegs
    return cut


def stations(set_: bool = False) -> list[seats.Setting]:
    return [station((k + 0.5) * PITCH, set_) for k in range(REPEATS)]


def stones(settings) -> list[export.Stone]:
    out = []
    for st in settings:
        seat = turn() @ st.stones[0][1]
        centre = seat[:3, 3] + seat[:3, 2] * (seats.girdle_height(STONE) + seats.GEM['girdle'] * STONE / 2)   # its girdle's middle
        out.append(export.Stone('round', (STONE,), tuple(centre), tuple(seat[:3, 2]), 'prong', tuple(seat[:3, 0]),
                                material='sapphire'))
    return out


def _round(one):
    """The same carving at every repeat."""
    return manifold3d.Manifold.batch_boolean([one.rotate((0, 360 / REPEATS * k, 0)) for k in range(REPEATS)],
                                             manifold3d.OpType.Add)


def wings(blades: dict, cover: float = 0.0, beside: dict = carving.FLEUR):
    """The upper right half of a wing, mirrored across the band and across the fleur, at every repeat; with the
    filling of every narrow gap of the carving, the fleur's (beside) too: filled twice, two skins would lie on each other."""
    one = carving.solid(blades, R, K, cover=cover).rotate((0, -np.degrees(FLEUR_AT * K / R), 0))
    both = one + one.mirror((0, 1, 0))
    every = (both + both.mirror((1, 0, 0))).translate((0, WING_V, 0))
    if not cover:
        mine = carving.plan(blades)
        wing = [x for side in (1, -1) for up in (1, -1) for x in carving.moved(mine, (side, up), (-side * FLEUR_AT, WING_V / K))]
        every += carving.web(wing + fleur_plan(beside), R, K)
    return _round(every.rotate((0, np.degrees(CARVED_S / R), 0)))


def fleur_plan(blades: dict) -> list:
    half = carving.plan(blades)
    return half + carving.moved([x for b, x in zip(blades.values(), half) if not getattr(b, 'half', False)], (-1, 1))


def fleurs(blades: dict, cover: float = 0.0):
    one = carving.solid(blades, R, K, mirrored=True, cover=cover)
    return _round(one.rotate((0, np.degrees(CARVED_S / R), 0)))


def _placed(solid):
    """Turned to the photo's place."""
    return solid.rotate((0, np.degrees(PHOTO_S0 / R), 0))


def castings(light: bool = False, set_: bool = False) -> tuple[trimesh.Trimesh, list[export.Stone]]:
    """The ring as it leaves the mould: the pegs lean clear of the stone's way in. set_: the same gold, the pegs pushed upright."""
    settings = stations(set_)
    man = seats.apply_settings(rail_band() + wings(carving.WING) + fleurs(carving.FLEUR), settings, max_faces=None)
    man = solids.only_body(man - finger_face(light), 'scrollband').simplify(carving.SIMPLIFY)
    metal = seats.manifold_to_trimesh(_placed(man))
    for near in (2e-4, 2e-4, 5e-4, 5e-4, 5e-4):                                      # no needles where a filling meets a leaf: read back as one skin
        metal = seats.manifold_to_trimesh(seats.trimesh_to_manifold(metal).simplify(near))
    return metal, stones(settings)


def pressed(cast: trimesh.Trimesh, gems, light: bool = False) -> trimesh.Trimesh:
    """The ring with its stones set: every peg pushed upright from its foot, whole, no gold added or moved within it."""
    out, _ = castings(light, set_=True)
    if made := held.gold_lines(cast, out, gems):
        raise ValueError('; '.join(made))
    return out


# ---------------------------------------------------------------- the same piece as named parts, for bench.live

def _rail_slabs():
    r = R + RAIL_UP + 1
    one = manifold3d.Manifold.cube((2 * r, WIDTH, 2 * r), True)
    return one.translate((0, RAIL_FROM + WIDTH / 2, 0)) + one.translate((0, -RAIL_FROM - WIDTH / 2, 0))


def band_part():
    """The field, the three seats cut."""
    cutters = [replace(st, retainers=[]) for st in stations()]
    return _placed(seats.apply_settings(rail_band() - _rail_slabs(), cutters, max_faces=None) - finger_face())


def rails_part():
    return _placed((rail_band() ^ _rail_slabs()) - finger_face())


def _over_field(solid):
    return solid - manifold3d.Manifold.cylinder(WIDTH, R - 0.03, R - 0.03, BAND_SEGMENTS, True).rotate((90, 0, 0))


def wing_part(blades: dict):
    return _placed(_over_field(wings(blades)))


def fleur_part(blades: dict):
    return _placed(_over_field(fleurs(blades)))


def stations_part():
    """The twelve pegs."""
    return _placed(manifold3d.Manifold.batch_boolean([r for st in stations() for r in st.retainers], manifold3d.OpType.Add)
                   - finger_face())


def stones_part() -> list[export.Stone]:
    return stones(stations())


def parts(photo) -> list[Part]:
    return [Part('band', band_part), Part('rails', rails_part), Part('wing', wing_part, carving.WING, material='white'),
            Part('fleur', fleur_part, carving.FLEUR, material='white'), Part('stations', stations_part), Part('stones', stones_part)]


def camera_of(photo) -> camera.Camera:
    """The camera fitted to this photo, kept beside this file; for the piece as made it stands K times as far."""
    cam = camera.Camera.load(HERE / 'camera.json')
    return replace(cam, dist=cam.dist * K)


def plating() -> tuple:
    """The photo's ornament is white on a yellow band: rhodium on the carving alone."""
    hood = _placed(wings(carving.WING, .03) + fleurs(carving.FLEUR, .03))
    return (('rhodium', seats.manifold_to_trimesh(hood)),)


BENCH = (f'Stones: the four pegs round each sapphire are cast leaning out {LEAN:g} degrees, each with a small seat for the stone. Anneal, lay '
         f'the stone in from above ({WAY_IN:g} mm free all round), then push the pegs upright from the foot, two opposite ones a little at a time. Upright, each '
         f'lies {LAP:g} mm or more over the edge. Stout pegs: try one stone first.',
         f'Ordinary sapphires are often deeper and will not fit: order DIAMOND CUT, {STONE:g} mm across, at most 1.34 mm deep in all. If only deeper ones can be '
         'had, ask for a new file with 2.0 mm stones; never grind the stone\'s tip or the finger side.',
         'Measure every sapphire before setting: no more than 0.98 mm from the middle of its edge to its tip. Its tip then ends 0.10 mm short of the finger, and '
         'polishing the bore takes from that. With the stone in and before a peg is pressed, lay a straight edge inside the band across its width, over the '
         'light hole: the tip must stay under it.',
         'The white of the carving is rhodium on yellow gold: a thin skin that wears, and has to be renewed after some years.',
         'Printers: 6 of the 10 we measure against hold every line; the other four blur the fine line along the scrolls, which is kept as crisp as the photo.',
         'The lightweight version saves 0.09 g (0.9 %): one shallow hollow on the finger side. The carving needs the rest.')


def build(photo, light: bool = False) -> Piece:
    """The piece from its photo alone (engine/bench/piece.py); light: the lighter version."""
    own_photo(photo, MARK)
    metal, gems = castings(light)
    order = checklist.Order('ring', '18k', 'yellow', inner_diameter_mm=ORDERED, design='scrollband')
    return Piece(metal, gems, order, camera_of(photo), [ReadStones('accent', 'round', REPEATS, STONE)], plated=plating(),
                 as_set=pressed(metal, gems, light), remarks=BENCH)


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(photo)
    over = look.outline(photo, piece.camera, piece.metal)
    over['image'].save(out / 'outline.png')
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones, plated=piece.plated,
                             as_set=piece.as_set)
    print('outline', over['overlap'], '| grams', rep['grams'], '| faces', rep['faces'], '| castable', rep['castable'],
          '| failing', rep['failing'], '| notes', rep['notes'])
    plain, dressed = finish.areas(piece.as_set, piece.plated)
    views = look.render(plain, look.gems(piece.stones), piece.camera, out / 'views', 'yellow', extras=dressed)
    look.sheet(photo, views).save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
