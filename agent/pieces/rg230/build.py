"""rg230: a scroll ring, five curls beside one tube-set stone, from one photo to a signed-off STL (US 7).

    uv run python agent/pieces/rg230/build.py rg230.input.png out/      # from the repository's root

`build(photo)` is the contract every agent/pieces/<id>/build.py follows (engine/bench/piece.py). How each number was read
stands in NOTES.md: the camera from the band's own outline, each wire's middle from both of its edges on the photo.
"""

import sys
from dataclasses import dataclass, replace
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from PIL import Image
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import seats
from bench import camera, checklist, facets, look, solids, trace, wires
from bench.piece import Piece
from final_check import ReadStones

BORE = 17.35                                    # US 7
THIN = 0.0001                                   # mm, how far taking out spare faces may move the skin
STEP = 0.028                                    # mm, the grid of the skin
CREASE, FILLET = 0.15, 0.18                     # mm, where a wire meets a wire; where one meets the collet or the band
# read off the band's outline on the photo, 1660 places, 0.9 px rms (0.009 mm)
CAMERA = camera.Camera(np.array([[-0.76615818, 0.64238633, 0.01847828], [-0.41821742, -0.52021673, 0.74462658],
                                 [0.48795065, 0.56277381, 0.66722545]]), 135.7518619504, 13832.1005728342, 1130.4031933809,
                       1207.4407747484, 2212, 2212)
SCROLL = trace.Finger(9.96)                     # the wires' middle: they lie on the band and are soldered into it
W, H = 0.72, 0.82                               # mm, a curl's wire across and in height
FINE_W, FINE_H = 0.56, 0.66                     # the fifth curl, finer on the photo as well
STONE, RIM, TUBE_R, TUBE_TOP = 1.4, 0.36, 1.06, 10.80     # the opening is 144 px, the tube 216 px, at 102 px/mm
TAPER, SWELL = 0.90, 1.08                       # of the wire: the last half turn thins, then rolls into its round end


def px(text: str) -> np.ndarray:
    return np.array([[float(n) for n in pair.split(',')] for pair in text.split()])


# the wires' middles, mm on the finger: s round it, v along it. Each root starts inside what the wire grows out of.
PLAN = {
    'A': px('.45,-.5 .9,-.95 1.4,-1.29 2.02,-1.62 2.7,-1.83 3.37,-1.83 3.98,-1.61 4.47,-1.22 4.78,-.70 4.87,-.14 4.75,.36 '
            '4.46,.78 4.05,1.05 3.58,1.09 3.14,.84 2.89,.40 2.96,-.12 3.43,-.62'),
    'B': px('-2.74,-1.36 -2.4,-1.33 -2.05,-1.42 -1.6,-1.64 -1.05,-1.97 -.51,-2.36 -.13,-2.8 .1,-3.27 .38,-3.72 .8,-4.09 1.38,-4.42 1.99,-4.68 2.58,-4.77 '
            '3.08,-4.63 3.4,-4.29 3.5,-3.83 3.36,-3.38 3.02,-3.06 2.58,-2.93 2.13,-2.98 1.83,-3.2 1.78,-3.56 1.98,-3.94'),
    'C': px('.95,-.98 1.38,-1.36 1.61,-1.8 1.62,-2.24 1.43,-2.6 1.06,-2.81 .63,-2.8 .26,-2.56 .09,-2.18 .23,-1.80'),
    'E': px('-.17,-2.80 .12,-3.36 .17,-3.78 -.05,-4.02 -.46,-3.95 -.87,-3.63 -1.17,-3.22 -1.27,-2.9 -1.13,-2.76 -.86,-2.89'),
    'G': px('-5.0,0 -4.5,.07 -4.0,.13 -3.4,.12 -2.83,-.07 -2.42,-.42 -2.3,-.91 -2.42,-1.27 -2.74,-1.36 -3.15,-1.27 '
            '-3.55,-1.14 -4.04,-.79 -4.42,-.5 -4.62,-.25 -4.38,-.2 -4.05,-.38 -3.72,-.54'),
    'F': px('-.6,-.6 -1.1,-1.05 -1.35,-1.27 -1.52,-1.42')}


def gauge(name: str, points: np.ndarray, size: float) -> np.ndarray:
    """The wire's width at each point: even to its last half turn, a little thinner there, swelling into its round end."""
    if name == 'F':
        return np.full(len(points), size)
    to_end = np.r_[np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1)[::-1])[::-1], 0]
    size = size * np.interp(to_end, [0, .25, .8, 1.9], [SWELL, SWELL, TAPER, 1])
    return size * np.interp(to_end[0] - to_end, [0, 1.3], [FINE_W / W, 1]) if name == 'B' else size    # B grows out of G


# G's height over the other wires, point by point: its root sinks into the band, its far strand drops beside the band and
# comes back over it, so the round end lies between the two strands (all read off the photo's outline)
G_LIFT = np.array([-.80, -.66, -.40, -.10, 0, 0, 0, 0, -.03, -.15, -.28, -.42, -.50, -.50, -.40, -.27, -.21])


def curves() -> list[wires.Wire]:
    out = []
    for name, p in PLAN.items():
        w, h = (FINE_W, FINE_H) if name == 'G' else (W, H)
        lift = G_LIFT if name == 'G' else np.zeros(len(p))
        out.append(wires.Wire(name, p, width=gauge(name, p, w), height=gauge(name, p, h), lift=lift, smooth=0.006,
                              fillet=CREASE))
    return out


@dataclass(frozen=True)
class Shank:
    """The band and the collet's outside as one distance: crisp outer edges, a small round at the finger's side."""
    width: float
    back_width: float
    thickness: float
    back_thickness: float
    corner: float = 0.16
    inside: float = 0.18                         # the round of the edges on the finger
    joint: float = 0.12                          # band into collet
    tube: float = TUBE_R
    collet: bool = True

    @property
    def bounds(self) -> np.ndarray:
        r, w = BORE / 2 + 2.6, max(self.back_width / 2, self.tube) + .3
        return np.array([[-r, -w, -r], [r, w, r]])

    def size(self, head: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Width and thickness; head: 1 at the collet, 0 at the back."""
        return (self.back_width * (1 - head) + self.width * head,
                self.back_thickness * (1 - head) + self.thickness * head)

    def place(self, q: np.ndarray) -> np.ndarray:
        """Grid (angle round the finger, v at the head's width, h at the head's thickness) to mm in space."""
        w, t = self.size((1 + np.cos(q[..., 0])) / 2)
        r = BORE / 2 + q[..., 2] * t / self.thickness
        return np.stack([r * np.sin(q[..., 0]), q[..., 1] * w / self.width, r * np.cos(q[..., 0])], -1)

    def distance(self, p: np.ndarray) -> np.ndarray:
        r, y, inner = np.hypot(p[..., 0], p[..., 2]), np.abs(p[..., 1]), BORE / 2
        head = (1 + p[..., 2] / np.maximum(r, 1e-6)) / 2
        w, t = self.size(head)
        body = _rounded(y - w / 2, r - BORE / 2 - t, self.corner)
        if self.collet:
            # a straight tube along Z; its lip is round on the outside too, half as wide as the wall
            tube = _rounded(np.hypot(p[..., 0], p[..., 1]) - self.tube, p[..., 2] - TUBE_TOP, RIM / 2)
            tube = np.maximum(tube, 4 - p[..., 2])
            body = wires.blend(body, tube, self.joint)
        return _rounded(body, inner - r, self.inside)


def _rounded(a: np.ndarray, b: np.ndarray, c: float) -> np.ndarray:
    """Where both a and b are inside, with the edge between them rounded to radius c."""
    return np.hypot(np.maximum(a + c, 0), np.maximum(b + c, 0)) + np.minimum(np.maximum(a, b) + c, 0) - c


def seat() -> tuple[seats.Setting, m3d.Manifold]:
    """The setting (for its stone's place) and what is cut for it: seat, open light hole, and the lip rounded inside."""
    frame = seats.frame_at(np.array([0, 0, BORE / 2 - 0.12]), np.array([0, 0, 1.0]))
    setting = seats.collet_setting(STONE, frame, height=TUBE_TOP - BORE / 2 + 0.12, sink=0.0, host_depth=1.0, base_wall=0.52,
                                   lip_wall=RIM)
    r, a = RIM / 2, np.linspace(0, np.pi / 2, 24)
    inner = STONE / 2 + 0.005
    arc = np.c_[inner + r - r * np.cos(a), TUBE_TOP - r + r * np.sin(a)]
    flare = np.vstack([[0, TUBE_TOP - r], arc, [inner + r, TUBE_TOP + 1], [0, TUBE_TOP + 1]])
    cut = m3d.CrossSection([flare]).revolve(180)
    for c in setting.cutters:
        cut += c
    return setting, cut


def rows(lo: float, hi: float, step: float, edges, reach: float) -> np.ndarray:
    """Grid rows `step` apart, closing to half of it over the band's small edge rounds."""
    fine = np.linspace(lo, hi, 20000)
    near = np.min([np.abs(fine - e) for e in edges], axis=0)
    dense = np.interp(near, [reach, reach + .15], [2.1 / step, 1 / step])
    count = np.r_[0, np.cumsum((dense[1:] + dense[:-1]) / 2 * np.diff(fine))]
    return np.interp(np.arange(1, int(count[-1])) + 1 / 3, count, fine)


def skin(shank: Shank, paths, step: float):
    """The piece's skin on a grid that runs along the band: s round the finger, v across in shares of the band's width, h
    out from the finger. A cubic grid crosses the band's edges and leaves a saw line there; on this one they are rows."""
    turn = 2 * np.pi
    head, coarse = 0.62, 0.05                                   # rad that hold the scrolls; mm along the plain band
    n_head = int(np.ceil(2 * head * SCROLL.r / step))
    n_back = int(np.ceil((turn - 2 * head) * SCROLL.r / coarse))
    pieces = []
    for a, v in ((np.linspace(-head, head, n_head + 1), (-6.1, 1.8)),
                 (np.linspace(head, turn - head, n_back + 1), (-6.1, 1.8))):
        eta = rows(*v, step, (-.45, .45), .20)
        h = rows(-6 * step, 2.35, step, (0, shank.thickness), .20)
        if len(a) == n_back + 1:                                 # the band alone: only its own rows
            eta, h = eta[np.abs(eta) < .62], h[h < 1.2]
        near = np.stack(np.meshgrid(a, eta, h, indexing='ij'), -1)
        d = np.concatenate([_near(shank.place(part.reshape(-1, 3)), paths, shank, step)
                            for part in np.array_split(near, 24)]).reshape(near.shape[:3])
        d[np.abs(d) < 1e-3 * step] = 1e-3 * step
        q, f, _, _ = marching_cubes(d, 0)
        at = np.stack([np.interp(q[:, 0], np.arange(len(a)), a), np.interp(q[:, 1], np.arange(len(eta)), eta),
                       np.interp(q[:, 2], np.arange(len(h)), h)], 1)
        pieces.append((shank.place(at), f))
    v = np.concatenate([p for p, _ in pieces])
    f = np.concatenate([pieces[0][1], pieces[1][1] + len(pieces[0][0])])
    same = np.arange(len(v))                                     # the two zones share their end planes: weld them there
    for i, j in cKDTree(v).query_pairs(5e-6):
        same[max(i, j)] = same[min(i, j)]
    f = same[f]
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 2] != f[:, 0])]
    mesh = trimesh.Trimesh(v, f, process=False)
    mesh.remove_unreferenced_vertices()
    if mesh.volume < 0:
        mesh.invert()
    mesh = wires.one_body(wires._without_pinholes(mesh), list(PLAN))
    return facets.even(mesh, wires._Skin(lambda p: _near(p, paths, shank, step), step), rounds=8)


def solid(shank: Shank, step: float = STEP):
    """(metal, stones, each element's own metal)."""
    man = facets.thin(skin(shank, [p for w in curves() for p in w.paths(SCROLL)], step), THIN)
    setting, cut = seat()
    man = solids.only_body(man - cut, 'rg230')            # the finger's side is in the skin: cutting it again leaves slivers
    at = setting.stones[0][1]
    gem = export.Stone('round', (STONE,), tuple(at[:3, 3] + at[:3, 2] * seats.girdle_height(STONE, 'collet')),
                       tuple(at[:3, 2]), 'bezel', tuple(at[:3, 0]))
    collet = m3d.Manifold.cylinder(6, TUBE_R + .01, circular_segments=180).translate((0, 0, 7))
    own = [('shank.plain', seats.manifold_to_trimesh(man - collet)), ('head.bezel', seats.manifold_to_trimesh(man ^ collet))]
    return seats.manifold_to_trimesh(man), [gem], own


def _near(p: np.ndarray, paths, shank: Shank, step: float) -> np.ndarray:
    """The piece's distance at p; the wires are only asked for near the head."""
    out = np.empty(len(p), np.float32)
    head = p[:, 2] > 7.0
    if head.any():
        out[head] = wires._field(p[head], paths, shank, FILLET, step)
    out[~head] = shank.distance(p[~head])
    return out


def plain(shank: Shank) -> dict:
    """Order's plain_arc_deg and plain_section: the band without the scrolls and the collet, read from what is built."""
    band = wires.RingBand(BORE, width=shank.width, thickness=shank.thickness, back_width=shank.back_width,
                          back_thickness=shank.back_thickness, corner=shank.corner)
    paths = [path for curve in curves() for path in curve.paths(SCROLL)]
    return wires.plain_band(band, paths, around=[((0.0, 0.0, BORE / 2 - 0.12), shank.tube)], fillet=shank.joint)


def seen_by(photo) -> camera.Camera:
    """The camera for the photo at the size it is given; CAMERA was read at 2212 px across."""
    width, height = Image.open(photo).size
    k = width / CAMERA.width
    return replace(CAMERA, focal=CAMERA.focal * k, cx=CAMERA.cx * k, cy=CAMERA.cy * k, width=width, height=height)


def build(photo, light: bool = False) -> Piece:
    """`light`: the same head and the same band seen from outside; the band is thinner towards the finger's back."""
    shank = Shank(.88, 1.08, .90, .88) if light else Shank(.90, 1.28, .97, 1.03)
    metal, gems, own = solid(shank)
    order = checklist.Order('ring', '18k', 'rose', inner_diameter_mm=BORE, design='rg230', **plain(shank))
    cam = seen_by(photo)
    cam = replace(cam, overlap=look.outline(photo, cam, metal)['overlap'])        # measured on this very metal
    return Piece(metal, gems, order, cam, [ReadStones('centre', 'round', 1, STONE)],   # one stone on the photo
                 built=(('shank.plain', 1), ('head.bezel', 1)), element_metal=tuple(own))


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(photo)
    over = look.outline(photo, piece.camera, piece.metal)
    over['image'].save(out / 'outline.png')
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones)
    print('outline', over['overlap'], '| castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'])
    look.beside_photo(photo, piece, out / 'views')[0].save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
