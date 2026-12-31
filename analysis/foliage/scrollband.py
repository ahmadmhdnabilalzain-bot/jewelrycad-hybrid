"""One wing and one fleur of the scrollband photo, carved with bench.foliage and wrapped on the band.   (from engine/)
    python ../analysis/foliage/scrollband.py scrollband.input.png <out folder> [--no-signoff]

The photo is the asset scrollband.input.png of the release gate-meshes. Lines are read on it unwrapped round the band
(bench.trace.unwrap with agent/pieces/scrollband/camera.json), in mm: s round the finger, v along it. The designer's
file was not opened. The wing's lower half is its upper half mirrored; the fleur is mirrored about its own middle."""
import sys
import time
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from PIL import Image, ImageDraw

SCROLLBAND = Path(__file__).resolve().parents[2] / 'agent' / 'pieces' / 'scrollband'
sys.path.insert(0, str(SCROLLBAND))
import build as band                                                        # noqa: E402: the band's own exact CAD
from bench import camera, checklist, foliage as F, forms, look, trace, wires  # noqa: E402

GROUND = band.FIELD_T - 0.05                    # mm over the bore: the carving's ground, just under the field's face
AXIS = 4.65                                     # s of the fleur's middle line
ROLL = .06                                      # mm: the rounded edge of a carved leaf
STYLE = F.Style(rise_mm=.24, layer_mm=.05, tilt_mm=(0, .08), arch_mm=.08, cup_mm=-.14, hollow_mm=.07, fade=.35,
                ridge_mm=.12, ridge_half_mm=.10, point_mm=.8, wall_mm=.22, lip_mm=.10,
                back_mm=.35, tip_mm=.16)
# the two round drops beside the fleur: (s, v, height over the ground, radius), root first
DROP = [(2.72, .36, .14, .07), (2.52, .86, .24, .27), (2.44, 1.13, .25, .24)]


def blade(points, layer):
    """points: (s, v, width) in mm, root first."""
    s, v, width = np.array(points, float).T
    left, right = F.rails(np.stack([s, -v], 1), width)
    return F.Blade(left, right, layer=layer, roll_mm=(ROLL, ROLL))


def mirrored(points, axis='s'):
    return [(2 * AXIS - s, v, w) if axis == 's' else (s, -v, w) for s, v, w in points]


WING = [        # upper half
    ([(11.0, 2.05, .40), (10.0, 2.50, .50), (9.0, 2.57, .52), (8.2, 2.28, .52), (7.75, 1.68, .50), (7.68, 1.10, .48),
      (7.93, .62, .46), (8.40, .42, .44), (8.85, .55, .40), (9.03, .95, .36), (8.88, 1.33, .32), (8.52, 1.40, .28),
      (8.35, 1.10, .16)], 1),                                                            # the great spiral
    ([(10.1, 2.30, .35), (10.9, 1.85, .60), (11.7, 1.38, .62), (12.6, 1.02, .55), (13.5, .82, .42),
      (14.15, .85, .18)], 2),                                                            # the long frond
    ([(11.3, 1.75, .35), (12.0, 1.72, .50), (12.7, 1.80, .48), (13.15, 2.15, .40), (13.20, 2.45, .30),
      (12.95, 2.68, .14)], 0),                                                           # upper hook
    ([(10.3, 2.45, .30), (11.0, 2.22, .34), (11.7, 2.25, .36), (12.12, 2.48, .30), (12.05, 2.82, .14)], 0),  # crest
    ([(12.0, 1.35, .28), (12.8, 1.22, .40), (13.5, 1.20, .34), (14.15, 1.47, .14)], 0),  # outer tip
    ([(9.35, 1.68, .24), (9.75, 1.25, .36), (10.25, .72, .44), (10.80, .50, .44), (11.20, .75, .38), (11.15, 1.10, .30),
      (10.80, 1.28, .14)], 1),                                                           # inner curl
    ([(10.9, 1.75, .35), (11.6, 1.20, .50), (12.10, .70, .48), (12.05, .25, .36), (11.55, .15, .14)], 0),    # lobe
    ([(9.55, 1.10, .22), (9.75, .55, .36), (10.10, .22, .34), (10.55, .12, .14)], 0),    # the tie at the middle
]
FLEUR_LEFT = [  # the half left of the axis
    ([(4.50, .95, .28), (4.15, 1.70, .46), (3.62, 1.92, .55), (3.20, 1.65, .50), (3.10, 1.18, .40),
      (3.35, .88, .14)], 1),                                                             # upper lobe
    ([(4.45, .02, .30), (3.90, -.22, .48), (3.30, -.08, .50), (3.05, .40, .48), (3.18, .90, .42), (3.58, 1.13, .36),
      (3.92, .97, .30), (3.90, .62, .14)], 0),                                           # inner coil
    ([(4.52, 2.05, .30), (4.20, 2.38, .42), (3.90, 2.32, .34), (3.68, 2.02, .14)], 0),   # crown leaf
    ([(4.45, -.30, .34), (3.90, -.85, .62), (3.35, -1.10, .72), (3.00, -.98, .55), (2.82, -.70, .16)], 1),   # skirt
    ([(4.40, -.55, .30), (3.90, -1.05, .34), (3.55, -1.45, .14)], 0),                    # skirt's second point
    ([(4.55, -.55, .28), (4.35, -1.35, .46), (4.10, -2.10, .14)], 2),                    # fan blade
    ([(2.85, .12, .26), (2.45, .05, .40), (2.40, -.35, .34), (2.70, -.55, .14)], 0),     # bud's curl
]
FLEUR_MIDDLE = [
    ([(4.65, 1.10, .30), (4.65, 1.80, .62), (4.68, 2.45, .55), (4.72, 3.05, .14)], 2),   # spear
    ([(4.65, -.45, .30), (4.66, -1.35, .55), (4.68, -2.05, .48), (4.76, -2.75, .14)], 3),  # tail
    ([(4.15, .72, .46), (4.65, .72, .58), (5.20, .80, .42)], 4),                         # the knot's band
    ([(4.65, -.55, .34), (4.65, .20, .26), (4.65, .75, .34), (4.65, 1.20, .28)], 1),     # stem
]

# below what can be cast, so the workshop is told (spacing read off the photo, near its 0.044 mm a pixel; depth a CAD default)
HATCHING = ('Hand engraving after casting: fine parallel lines inside each leaf, about 0.15 mm apart, running along the leaf '
            'as in the photo, depth 0.1-0.3 mm; the leaf faces are cast smooth for it.')


def blades():
    out = [blade(p, n) for p, n in WING] + [blade(mirrored(p, 'v'), n) for p, n in WING]
    out += [blade(p, n) for p, n in FLEUR_LEFT] + [blade(mirrored(p), n) for p, n in FLEUR_LEFT]
    return out + [blade(p, n) for p, n in FLEUR_MIDDLE]


def drops() -> list[trimesh.Trimesh]:
    """Full round bodies (bench.forms): a blade has a flat back and cannot give a bud its volume."""
    sides = (DROP, [(2 * AXIS - s, v, z, r) for s, v, z, r in DROP])
    return [forms.solid([forms.Stroke(forms.Limb([d[:3] for d in side], [d[3] for d in side]))], .035) for side in sides]


def wrapped(flat: trimesh.Trimesh) -> trimesh.Trimesh:
    """x round the finger, y along it, z outwards from the ground."""
    x, y, z = flat.vertices.T
    return trimesh.Trimesh(trace.Finger(band.BORE / 2 + GROUND).place(x, y, z), flat.faces, process=False)


def manifold(m):
    return m3d.Manifold(m3d.Mesh64(np.array(m.vertices, float), np.array(m.faces, np.uint64)))


def carve() -> trimesh.Trimesh:
    # the plate joins the blades; it lies wholly inside the band's field
    plate = [(2.3, -2.75), (14.3, -2.75), (14.3, 2.75), (2.3, 2.75)]
    flat = F.build(blades(), 1.0, (0, 0), STYLE, plate)
    man = manifold(flat)
    for drop in drops():
        man = man + manifold(drop)
    return wrapped(mesh(man))


def mesh(man) -> trimesh.Trimesh:
    out = man.to_mesh64()
    return trimesh.Trimesh(np.asarray(out.vert_properties)[:, :3], np.asarray(out.tri_verts), process=False)


def whole(relief: trimesh.Trimesh) -> trimesh.Trimesh:
    man = manifold(relief) + band.rail_band()
    man = max((man - wires.finger_hole(band.BORE)).decompose(), key=lambda q: q.volume()).simplify(1e-4)                  # coarser merging fails the facet-turn bar
    return mesh(man)


def close_up(photo, render, cam, path):
    """Photo and build from the photo's camera, the carved stretch of each enlarged."""
    ring = trace.Finger(band.BORE / 2 + band.FIELD_T)
    s, v = np.meshgrid(np.linspace(2.2, 14.3, 60), np.linspace(-3.2, 3.2, 30))
    u = cam.project(ring.place(s, v))[0].reshape(-1, 2)
    box = (*(u.min(0) - 8).astype(int), *(u.max(0) + 8).astype(int))
    a, b = (im.crop(box).resize(((box[2] - box[0]) * 4, (box[3] - box[1]) * 4), Image.LANCZOS) for im in (photo, render))
    out = Image.new('RGB', (a.width * 2 + 10, a.height + 30), 'white')
    out.paste(a, (0, 30))
    out.paste(b, (a.width + 10, 30))
    d = ImageDraw.Draw(out)
    d.text((8, 4), 'photo', fill=(0, 0, 0), font_size=22)
    d.text((a.width + 18, 4), 'bench.foliage', fill=(0, 0, 0), font_size=22)
    out.save(path)


def main(photo: str, out: str, sign: bool) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    start = time.time()
    metal = whole(carve())
    print(f'built in {time.time() - start:.1f} s, {len(metal.faces)} faces, closed {metal.is_watertight}')
    metal.export(out / 'scroll.stl')
    cam = camera.Camera.load(SCROLLBAND / 'camera.json')
    shot = look.render(metal, [], cam, out / 'views', 'yellow', views=('photo',), size=618)['photo']
    close_up(Image.open(photo).convert('RGB'), look.on_white(shot).resize((cam.width, cam.height)), cam, out / 'close.png')
    if not sign:
        return 0
    order = checklist.Order('ring', '18k', 'yellow', inner_diameter_mm=band.BORE, design='foliage_scroll')
    start = time.time()
    rep = checklist.sign_off(metal, [], order, out / 'signoff', photo_stones=[], remarks=(HATCHING,))
    print(f'sign_off {time.time() - start:.0f} s, castable {rep["castable"]}, failing {rep["failing"]}, notes {rep["notes"]}')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1], sys.argv[2], '--no-signoff' not in sys.argv))
