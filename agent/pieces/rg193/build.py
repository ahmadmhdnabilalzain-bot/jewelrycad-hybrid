"""rg193 from its one photo: a seven-stone claw cluster over a four-cornered open grille, on a thin band (US 7).

    python agent/pieces/rg193/build.py photo.png out/          # from the repository's root, engine environment

Every number is read on the photo (rg193.input.png of the known set) or is a named trade rule. The camera comes from the
band's outline, the cluster's place, pitch and raised middle from its seven stone centres (`bench/cluster.py`), the grille from a trace on the photo
flattened at the grille's height (`trace.unwrap` with `trace.Flat(GRILLE_Z)`);
the sheet's bars are read on the photo itself.
"""
from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import seats
from bench import camera, checklist, cluster, look, trace, wires

BORE = 17.35                                    # US 7: the order gave no size
FOOT, TOP = (1145, 745), (1143, 385)            # photo px: the head's middle where it leaves the band, and its top
NOT_BAND = [(720, 130, 1600, 800)]              # photo px: the head, hidden from the camera fit
HEAD_TURN_DEG = -7.6                            # the head stands this far round the band from the fit's +Z
CLUSTER_Z = 12.32                               # the six outer girdles, solved with the pitch (2 px rms)
CENTRE_LIFT = 0.39                              # the centre stone stands higher (same solve)
GALLERY = 0.2                                   # the scalloped wall under the stones: this much wider than a stone
STONE = 1.5                                     # seven rounds, about 150 px wide at 93 px/mm, a melee gap between
CENTRE_PX = (1145, 383)                         # photo px: the middle stone's centre,
PETAL_PX = [(1039, 337), (1206, 325), (1302, 400), (1246, 496), (1086, 508), (983, 432)]     # and the six round it
SEAT_CONE_DEG = 47.0                            # seats' low-RI angle: 50 matches the pavilion and leaves a metal sliver
GALLERY = 0.2                                   # the scalloped wall under the stones: this much wider than a stone
STONE = 1.5                                     # seven rounds: pitch 1.59 mm solved from their centres
PITCH = 1.59
SEAT_CONE_DEG = 47.0                            # seats' low-RI angle: 50 matches the pavilion and leaves a metal sliver
GRILLE_Z = 11.5                                 # the grille's middle: the height at which its four corners centre
RIM_W, RIM_H = 0.65, 0.9                        # the frame's ribbon
SHEET = 0.7                                     # the pierced sheet inside the rim: its thickness
POST = (2.2, 1.2, 0.08)                         # under the head: across takes the two inner prongs, along, corner

TRACE = {  # middle lines read on the flattened photo, mm (s across the finger's circle, v along the finger)
    'rim': [(0.50, 5.50), (0.60, 4.20), (1.50, 3.00), (2.60, 2.25), (4.05, 1.35), (4.75, 0.55), (4.55, -0.30),
            (3.95, -1.00), (3.30, -1.90), (2.40, -2.90), (1.50, -3.90), (0.55, -5.00), (-0.45, -5.85),
            (-1.55, -5.90), (-2.55, -5.55), (-3.55, -4.45), (-4.35, -2.90), (-4.65, -1.70), (-4.60, -0.60),
            (-4.15, 0.55), (-3.45, 1.65), (-2.70, 2.65), (-1.75, 3.60), (-0.80, 4.40), (0.00, 5.10), (0.50, 5.50)],
}

# The sheet inside the rim is bars running from under the cluster out to the rim: each bar's line read on the photo
# (photo px, inner end first). The windows are what is left between them.
BARS = {
    'north': [(1040, 330), (1000, 290), (975, 195)],
    'gable': [(1090, 330), (1108, 298), (1198, 226), (1308, 282), (1330, 252)],
    'northeast': [(1290, 370), (1345, 335), (1385, 270)],
    'east': [(1300, 450), (1385, 478), (1480, 440)],
    'southeast': [(1280, 520), (1335, 580), (1400, 630)],
    'south': [(1110, 540), (1060, 590), (1025, 640)],
    'southwest': [(1000, 510), (885, 512), (765, 558)],
    'west': [(995, 420), (925, 368), (818, 378)],
}
HUB_R = 2.0                                     # the disc under the cluster that the bars run from: hidden
REACH = 1.2                                     # each bar runs on this far past its reading; the rim's line cuts it
BAR_W = 0.6                                     # the bars, at the scrollwork floor (0.5 x 0.6)
RIM_IN = 0.2                                    # the outline pass showed the frame running this far wide


def bar(points: np.ndarray) -> m3d.CrossSection:
    """A round-ended flat bar along the polyline, run on past its last point so that it meets the rim."""
    last = points[-1] - points[-2]
    points = np.vstack([points, points[-1] + REACH * last / np.linalg.norm(last)])
    dot = m3d.CrossSection.circle(BAR_W / 2, 48)
    steps = [m3d.CrossSection.batch_hull([dot.translate(tuple(a)), dot.translate(tuple(b))])
             for a, b in zip(points[:-1], points[1:])]
    return sum(steps[1:], steps[0])


def rim_points() -> np.ndarray:
    """The rim's middle line: the trace, drawn in towards its own middle by RIM_IN."""
    points = np.array(TRACE['rim'])
    out = points - points[:-1].mean(0)
    return points - RIM_IN * out / np.linalg.norm(out, axis=1, keepdims=True)


def curves() -> list[wires.Wire]:
    return [wires.Wire('rim', rim_points(), width=RIM_W, height=RIM_H, smooth=0.02)]


def sheet(cam: camera.Camera) -> m3d.Manifold:
    """The pierced sheet: the hub and the bars, kept inside the rim."""
    plate = m3d.CrossSection.circle(HUB_R, 96)
    for points in BARS.values():
        plate += bar(trace.to_chart(cam, trace.Flat(GRILLE_Z), np.asarray(points, float)))
    plate ^= m3d.CrossSection([rim_points()[:-1][::-1]], m3d.FillRule.NonZero)
    return m3d.Manifold.extrude(plate, SHEET).translate((0.0, 0.0, GRILLE_Z - SHEET / 2))


def head_camera(photo: str) -> camera.Camera:
    """The band's camera, turned so that the head's axis is +Z."""
    cam = camera.fit_ring(camera.photo_mask(photo), BORE, FOOT, TOP, ignore=NOT_BAND)[0]
    a = np.radians(HEAD_TURN_DEG)
    turn = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    return dataclasses.replace(cam, rot=cam.rot @ turn)


def stone_places(cam: camera.Camera) -> np.ndarray:
    """(x, y, girdle z) of the middle stone and the six round it, solved from their centres in the photo."""
    flower = cluster.fit_flower(cam, CENTRE_PX, PETAL_PX)
    return dataclasses.replace(flower, normal=np.array([0.0, 0.0, 1.0])).places()     # set upright: tilt under 4 deg


def setting_of(places: np.ndarray) -> tuple[seats.Setting, list[export.Stone]]:
    rise = seats.girdle_height(STONE, 'seat')
    frames = [seats.frame_at((x, y, z - rise), (0.0, 0.0, 1.0)) for x, y, z in places]
    setting = seats.cluster_head([(STONE, f) for f in frames], cone_half_angle_deg=SEAT_CONE_DEG)
    half = seats.GEM['girdle'] * STONE / 2                       # export places a stone by its girdle's middle
    gems = [export.Stone('round', (STONE,), (float(x), float(y), float(z + half)), (0.0, 0.0, 1.0), 'prong')
            for x, y, z in places]
    return setting, gems


def gallery(places: np.ndarray) -> m3d.Manifold:
    """The scalloped wall from the sheet up to the seats: one round boss under each stone, run together."""
    rise = seats.girdle_height(STONE, 'seat')
    bosses = [m3d.Manifold.cylinder(z - rise - GRILLE_Z, (STONE + GALLERY) / 2, (STONE + GALLERY) / 2, 96)
              .translate((float(x), float(y), GRILLE_Z)) for x, y, z in places]
    return sum(bosses[1:], bosses[0])


def post(top: float) -> m3d.Manifold:
    """A square-cornered block, not a rod: a tapering edge reads as a band under the head thinner than 0.6."""
    low, high = BORE / 2 + 0.3, top - 0.9
    across, along, corner = POST
    square = m3d.CrossSection.square((across - 2 * corner, along - 2 * corner), True)
    outline = square.offset(corner, m3d.JoinType.Round, circular_segments=96)
    return m3d.Manifold.extrude(outline, high - low).translate((0.0, 0.0, low))


def build(cam: camera.Camera, step: float = 0.04):
    band = wires.RingBand(BORE, width=1.05, thickness=1.08)    # photo 0.92 x 1.06; cast floor 1.0 solid
    grille = wires.solid(trace.Flat(GRILLE_Z), curves(), None, fillet=0.12, step=step)
    hoop = wires.solid(trace.Flat(0.0), [], band, fillet=0.12, step=step)
    places = stone_places(cam)
    setting, gems = setting_of(places)
    man = seats.trimesh_to_manifold(grille) + sheet(cam) + seats.trimesh_to_manifold(hoop) + post(float(places[1, 2])) + gallery(places)
    man = seats.apply_settings(man.simplify(0.0004), [setting], max_faces=None)
    bodies = (man - wires.finger_hole(BORE)).decompose()
    return wires.one_body(seats.manifold_to_trimesh(sum(bodies[1:], bodies[0]))), gems


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cam = head_camera(photo)
    print('camera', cam.overlap, cam.band)
    look.wires_over(photo, cam, trace.Flat(GRILLE_Z), curves()).save(out / 'wires.png')
    metal, gems = build(cam)
    over = look.outline(photo, cam, metal)
    over['image'].save(out / 'outline.png')
    order = checklist.Order('ring', '18k', 'rose', inner_diameter_mm=BORE, design='rg193')
    rep = checklist.sign_off(metal, gems, order, out)
    print('outline', over['overlap'], '| castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'])
    views = look.render(metal, [export.gem_mesh(g) for g in gems], cam, out / 'views', 'rose')
    look.sheet(photo, views).save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
