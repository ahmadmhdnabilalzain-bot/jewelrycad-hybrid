"""The Met's gold armlet 451447 (accession 57.88a-c, Iran, first half of the 11th century), built to be cast.

    python agent/pieces/met451447/build.py DT485.jpg out/      # the museum's primary picture

Four castings, delivered closed: two halves and two removable pins. frame.py holds what hoop.py and clasp.py share.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2] / 'engine'), str(HERE.parents[2] / 'engine' / 'cad')]

import clasp
import frame
import hoop
import manifold3d as m3d
import numpy as np
import seats
from bench import checklist, look, versions
from bench.camera import Camera
from bench.piece import Piece
from bracelet import ellipse_perimeter
from bracelets import bangle, model
from scipy.spatial.transform import Rotation

CLASP_STEP, HOOP_STEP = 0.12, 0.17          # mm, facet size of each module's large surfaces: finer meshes pass 4 M faces
SIMPLIFY_MM = 0.004                         # and the sign-off runs out of memory. A coarser clean-up joins facets that
                                            # the detail check needs
CLASP_TILT_DEG = -22.76                     # the clasp's face leans back from the hoop's plane, about the hoop's two ends
# fitted to 13 points of DT485 (3811 x 3049): four disc middles, both finials, both collars, the hoop's outline; 9.8 px
CAMERA_TURN = (0.7423, -0.0293, 0.0597)     # rotation vector, piece to camera
CAMERA_MM, CAMERA_FOCAL_PX, CAMERA_CENTRE = 602.46, 12000.0, (1928.08, 1452.44)
PHOTO_PX = (3811, 3049)
SPECK_MM3 = 0.01                            # a union can pinch off a film or a pore this small: it is no casting, no hollow
LINKS = [(half, pin) for pin in ('pin_front', 'pin_rear') for half in ('left', 'right')]


def photo_camera() -> Camera:
    turn = Rotation.from_rotvec(CAMERA_TURN).as_matrix()
    return Camera(turn, CAMERA_MM, CAMERA_FOCAL_PX, *CAMERA_CENTRE, *PHOTO_PX)


def _tilted(solid: m3d.Manifold) -> m3d.Manifold:
    """A clasp solid turned about the X axis through both hoop ends, so those ends stay where the hoop meets them."""
    pivot = np.array([0.0, 0.0, frame.hoop_point(frame.CLASP_DEG)[2]])
    turn = Rotation.from_euler('x', CLASP_TILT_DEG, degrees=True).as_matrix()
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


def castings() -> list[tuple[str, m3d.Manifold]]:
    """The four castings by name, each one closed body."""
    front = {name: _tilted(seats.trimesh_to_manifold(mesh)) for name, mesh in clasp.parts(CLASP_STEP).items()}
    back = {name: seats.trimesh_to_manifold(mesh) for name, mesh in hoop.parts(HOOP_STEP).items()}
    out = []
    for name in ('left', 'right', 'pin_front', 'pin_rear'):
        solids = [made[name] for made in (front, back) if name in made]
        out.append((name, _one_body(name, m3d.Manifold.batch_boolean(solids, m3d.OpType.Add))))
    return out


def build(photo: Path) -> Piece:
    parts = castings()
    inner = (2 * (frame.A - frame.TUBE_R), 2 * (frame.B - frame.TUBE_R))
    size = bangle.inner_axis([m for name, m in parts if not name.startswith('pin')], inner)
    linked = model.Piece('bangle_hinged', parts, size, inner[0], links=LINKS)
    order = checklist.Order('bracelet', '18k', 'yellow', bodies=len(parts), design='met451447', bangle=True,
                            length_mm=ellipse_perimeter(inner[0] / 2, inner[1] / 2))
    return Piece(seats.manifold_to_trimesh(linked.metal()), [], order, photo_camera(), [], assembly=linked)


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(Path(photo))
    sheet, _ = look.beside_photo(Path(photo), piece, out / 'views', size=1800)
    sheet.save(out / 'sheet.png')
    made = versions.two_versions(piece, out / 'versions')
    print(json.dumps(made, indent=1, default=str)[:4000], flush=True)
    return 0 if made['standard']['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
