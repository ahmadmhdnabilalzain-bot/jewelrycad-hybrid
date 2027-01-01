"""The Met's gold armlet 451447 (accession 57.88a-c, Iran, first half of the 11th century), built to be cast.

    python agent/pieces/met451447/build.py DT485.jpg out/      # the museum's primary picture

Four castings, each a file of its own, and the closed armlet, not for casting: two halves and two removable pins. frame.py holds what hoop.py and clasp.py share.
"""
from __future__ import annotations

import gc
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2] / 'engine')]

import clasp
import frame
import hoop
import joints as J
import manifold3d as m3d
import numpy as np
import seats
import trimesh
from bench import checklist, closures, look, versions
from bench.camera import Camera
from bench.piece import Piece, own_photo
from cad.bracelets import bangle, model
from scipy.spatial.transform import Rotation

CLASP_STEP = 0.12                           # mm, sets the facets of the clasp's large round walls
SIMPLIFY_MM = 0.002                         # a coarser clean-up joins facets that the detail check needs
# camera and frame.CLASP_TILT_DEG: fitted to 13 points of DT485 (3811 x 3049): four disc middles, both finials, both collars, the hoop's outline; 9.8 px
CAMERA_TURN = (0.7423, -0.0293, 0.0597)     # rotation vector, piece to camera
CAMERA_MM, CAMERA_FOCAL_PX, CAMERA_CENTRE = 602.46, 12000.0, (1928.08, 1452.44)
PHOTO_PX = (3811, 3049)
INSIDE_MM = 250.4                           # round the inside, read off the finished metal at 3 million even points: the
                                            # museum gives none. Collar and clasp stand into the bare hoop's 256.4
SPECK_MM3 = 0.01                            # a union can pinch off a film or a pore this small: it is no casting, no hollow
GC_EVERY = (200, 2, 2)                      # new objects, and rounds, between two collections; Python waits 25 times that
LINKS = [(half, pin) for pin in ('pin_front', 'pin_rear') for half in ('left', 'right')]


def photo_camera() -> Camera:
    turn = Rotation.from_rotvec(CAMERA_TURN).as_matrix()
    return Camera(turn, CAMERA_MM, CAMERA_FOCAL_PX, *CAMERA_CENTRE, *PHOTO_PX)


def _tilted(solid: m3d.Manifold) -> m3d.Manifold:
    """A clasp solid turned about the X axis through both hoop ends, so those ends stay where the hoop meets them."""
    pivot = np.array([0.0, 0.0, frame.hoop_point(frame.CLASP_DEG)[2]])
    turn = Rotation.from_euler('x', frame.CLASP_TILT_DEG, degrees=True).as_matrix()
    return solid.transform(np.column_stack([turn, pivot - turn @ pivot]))


def _one_body(name: str, solid: m3d.Manifold) -> m3d.Manifold:
    """The casting itself, without the specks and closed pores of no volume that the unions leave between granules."""
    shells = solid.simplify(SIMPLIFY_MM).decompose()
    bodies = [s for s in shells if s.volume() > SPECK_MM3]
    if len(bodies) != 1:
        raise ValueError(f'{name}: {len(bodies)} bodies, must be one (mm3: {[round(b.volume(), 2) for b in bodies]})')
    void = -min(s.volume() for s in shells)
    if void > SPECK_MM3:
        raise ValueError(f'{name}: a closed void of {void:.3f} mm3 cannot drain, at most {SPECK_MM3} is filled')
    return bodies[0]


# where touching granules shut a pocket of .1 to .2 mm behind a pinhole, and its rim stood as a film of no thickness: each is filled
# from inside (radius .15). The right half's was the tip of a cut granule, standing up as a sheet: one whole small granule takes its place. Found by castability.paper_skins on the written castings
PLUGS: dict[str, list[tuple[float, float, float, float]]] = {'right': [(27.55, -7.4, 37.12, 0.2)]}
# inside the right half two rounded edges run side by side: the ridge left between them was a wall of 0.04 mm
CUTS: dict[str, list[tuple[float, float, float, float]]] = {
    'right': [(*at, 0.34) for at in np.linspace((6.7, 7.44, 33.95), (8.5, 7.34, 33.45), 13).round(3).tolist()]}


def castings() -> list[tuple[str, m3d.Manifold]]:
    """The four castings by name, each one closed body."""
    front = {name: _tilted(seats.trimesh_to_manifold(mesh)) for name, mesh in clasp.parts(CLASP_STEP).items()}
    back = {name: seats.trimesh_to_manifold(mesh) for name, mesh in hoop.parts().items()}
    out = []
    for name in ('left', 'right', 'pin_front', 'pin_rear'):
        solids = [made[name] for made in (front, back) if name in made]
        solids += [m3d.Manifold.sphere(r, 24).translate(at) for *at, r in PLUGS.get(name, ())]
        whole = m3d.Manifold.batch_boolean(solids, m3d.OpType.Add)
        for *at, r in CUTS.get(name, ()):
            whole -= m3d.Manifold.sphere(r, 96).translate(at)
        out.append((name, _one_body(name, whole)))
    return out


DRAWN_MM = 45.0                             # a pin is free of both halves after this
OPENS, OPENS_WAY = 45.0, 1    # degrees, and the sign of the turn: then the rear joint meets; the mouth is 45 mm. With both pins out the halves part
THINNEST = .4                               # mm, the filigree over the hollow; the hoop's and the sleeves' own wall is .8, .72 in the light one
def castings_apart(light: bool) -> list[tuple[str, m3d.Manifold]]:
    """The castings, made in a process of their own: the unions leave 3 GB behind in the one that makes them, and the sign-off
    of 4 million facets needs that room."""
    with tempfile.TemporaryDirectory() as folder:
        made = Path(folder) / 'castings.npz'
        subprocess.run([sys.executable, __file__, '_castings', str(made), 'light' if light else 'standard'], check=True)
        with np.load(made) as kept:
            return [(str(name), seats.trimesh_to_manifold(trimesh.Trimesh(kept[f'{name}_v'], kept[f'{name}_f'], process=False)))
                    for name in kept['names']]


def write_castings(made: str, weight: str) -> int:
    with frame.weight(weight == 'light'):
        parts = [(name, seats.manifold_to_trimesh(solid)) for name, solid in castings()]
    np.savez(made, names=[name for name, _ in parts], **{f'{name}_v': m.vertices for name, m in parts},
             **{f'{name}_f': m.faces for name, m in parts})
    return 0


REMARKS = ('Cast the four parts apart, in wax or castable resin: two halves and two pins.',                           # printed on the spec sheet
           'TO OPEN: turn the front pin a quarter turn, past its click, and draw it out upwards; the halves swing 45 degrees about the rear pin, '
           'the mouth is 45 mm. TO CLOSE: put the pin in, turn it back until it clicks and stops.',
           'Front pin: its foot is slit, one lug stands on a springing leaf 0.8 x 12 mm and snaps behind a rib in the lowest knuckle. Age harden the pin '
           'before polishing. Ease the lug with a stone if the click is too hard; do not lap the pin, it would only get loose.',
           'Rear pin: put in, turned half a turn to its place, then one laser spot from its dome to the collar; it never has to come out in wear.',
           'Finishing: brush or magnetic polishing only, never a wheel: it would take the granules off.',
           'Weight: a heavy piece, about 316 g in the standard weight. The light version saves only 4.6 %.')


def rear_pin() -> tuple[np.ndarray, np.ndarray]:
    """Where the rear pin stands in the finished piece: a point of its axis and its direction."""
    ends = [np.asarray(hoop._on_pin(m3d.Manifold.sphere(.01, 32).translate([0, y, 0])).bounding_box()) for y in (0, 10)]
    a, b = ((e[:3] + e[3:]) / 2 for e in ends)
    return a, (b - a) / np.linalg.norm(b - a)


def opening() -> model.Hinge:
    """With the front pin out the right half swings about the rear one; the front pin's place is the mouth."""
    at, way = rear_pin()
    return model.Hinge(J.Motion('rotate', tuple(OPENS_WAY * way), 0.0, OPENS, tuple(at)), ('right',), removed=('pin_front',),
                       mouth_at=tuple(frame.hoop_point(frame.CLASP_DEG) * (0, 0, 1)))


def _stands(point, way: bool = False) -> np.ndarray:
    """A point of the clasp, or a direction, as the finished piece has it."""
    pivot, turn = np.array([0.0, 0.0, frame.hoop_point(frame.CLASP_DEG)[2]]), Rotation.from_euler('x', frame.CLASP_TILT_DEG, degrees=True)
    return turn.apply(np.asarray(point, float) - (0 if way else pivot)) + (0 if way else pivot)


def front_click() -> dict:
    """What keeps the front pin from turning back: the sprung lug at its foot, behind the rib in the last knuckle's chamber."""
    at = clasp.click()
    low, high = at['lug']
    corners = _stands(np.array([[x, y, z] for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])]))
    return {'catch': (tuple(corners.min(0)), tuple(corners.max(0))),
            'spring': closures.Spring('pin_front', tuple(_stands(at['root'])), tuple(_stands(at['tip'])), tuple(_stands(at['bend'], True)),
                                      state='hardened', steps=('harden', 'polish'))}


def bayonets() -> list[closures.Closure]:
    """Both pins are held by lugs behind the knuckles: each turns to its keyways and only then draws out. The front one has to
    spring past its rib first."""
    front = (_stands(clasp.HINGE.points((0, 0, 0))), _stands(clasp.HINGE.axes[:, 2], True))
    lines = {'pin_front': (front, 90.0, 1, front_click()), 'pin_rear': (rear_pin(), 180.0, -1, {})}
    return [closures.Closure(name.replace('_', ' '), (name,), holds='undercut', **click,
                             path=(J.Motion('rotate', tuple(way), 0.0, turn, tuple(at)), J.Motion('slide', tuple(out * way), 0.0, DRAWN_MM)))
            for name, ((at, way), turn, out, click) in lines.items()]


def build(photo: Path, light: bool = False) -> Piece:
    """light: the same piece with thinner hidden walls (frame.LIGHT_WALL)."""
    own_photo(photo, '3811x3049:00000000000000000038041c080613'
                   '76526c437c407802700270016000280010000000000000000006403b80f0c8e488ad80bc80bc80f5803d800c0000000000')
    free_meshes_early()                 # here, for a sign-off calls build and never main
    parts = castings_apart(light)
    inner = (2 * (frame.A - frame.TUBE_R), 2 * (frame.B - frame.TUBE_R))
    size = bangle.inner_axis([m for name, m in parts if not name.startswith('pin')], inner)
    linked = model.Piece('bangle_hinged', parts, size, inner[0], links=LINKS, hinges=[opening()], closures=bayonets())
    order = checklist.Order('bracelet', '18k', 'yellow', bodies=len(parts), design='met451447', bangle=True,
                            length_mm=INSIDE_MM, hollow='hoop, sleeves, domes and bosses; thinnest at the filigree', wall_mm=THINNEST)
    return Piece(seats.manifold_to_trimesh(linked.metal()), [], order, photo_camera(), [], assembly=linked, remarks=REMARKS,
                 castings=tuple((name, seats.manifold_to_trimesh(m)) for name, m in parts))


def free_meshes_early() -> None:
    """A trimesh refers to itself, so only Python's full garbage collection frees it, and that waits for many objects. This
    piece has few and huge ones (4 million facets): without this the sign-off needs more than 16 GB."""
    if gc.get_freeze_count():   # once: at the light weight's build it would keep the whole standard piece for good
        return
    gc.collect()
    gc.freeze()                 # what is loaded by now stays; it need not be looked through each time
    gc.collect()                # and no longer counts in the share of new objects that a full collection waits for
    gc.set_threshold(*GC_EVERY)


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(Path(photo))
    sheet, _ = look.beside_photo(Path(photo), piece, out / 'views', size=1800)
    sheet.save(out / 'sheet.png')
    made = versions.two_versions(piece, out / 'versions', lighter=build(Path(photo), light=True))
    print(json.dumps(made, indent=1, default=str)[:4000], flush=True)
    return 0 if made['standard']['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(write_castings(*sys.argv[2:4]) if sys.argv[1] == '_castings' else main(*sys.argv[1:3]))
