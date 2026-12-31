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
from scipy.interpolate import CubicSpline, PchipInterpolator, splev, splprep
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import seats
from bench import camera, checklist, facets, look, solids, trace, wires
from bench.piece import Piece
from bench.sizes import size
from final_check import ReadStones

BORE = size('finger')
THIN = 0.0001                                   # mm, how far taking out spare faces may move the skin
STEP = 0.028                                    # mm, the grid of the skin
# mm: where a crease runs out in a point no fillet reaches it (the middle curl's ball against its own neck, the mouth
# between the middle curl and the back wire): x y z, how far round it the skin is softened, by how much
FOLDS, FOLD_MM = np.array([[0.0, -2.05, 9.9, .45], [.43, -3.21, 9.93, .4]]), 0.05
THINNED = .13                                   # the far curl's turn, as a share of its height; the photo's line alone asks .18
BEHIND, COPIES = ((0, 2.2, 3.9, 5.1, 6.6, 7.4, 8.0, 9.1), (0, 0, .55, .36, .06, .04, 0, 0)), 6    # mm along the far curl; mm moved
SHADOWS = {}                                     # the far curl's copies, made once for each wire
SEAT_WALL = 0.42                                # mm, the tube's wall just under the stone, over 0.25 mm of height; 0.50 below
CREASE, FILLET = 0.19, 0.15                     # mm, where a wire meets a wire; where one meets the collet or the band
# read off the band's outline on the photo, 1660 places, 0.9 px rms (0.009 mm)
CAMERA = camera.Camera(np.array([[-0.76615818, 0.64238633, 0.01847828], [-0.41821742, -0.52021673, 0.74462658],
                                 [0.48795065, 0.56277381, 0.66722545]]), 135.7518619504, 13832.1005728342, 1130.4031933809,
                       1207.4407747484, 2212, 2212)
SCROLL = trace.Finger(BORE / 2 + 1.285)         # the wires' middle: they lie on the band and are soldered into it
W, H = 0.63, 0.71                               # mm, a curl's wire across and in height
FINE_W, FINE_H = 0.50, 0.60                     # the fifth curl, finer on the photo as well
STONE, RIM, WALL = size('stone centre'), size('bezel lip'), size('thinnest wall')      # 144 and 36 px at 102 px/mm
TUBE_R = STONE / 2 + RIM                        # 216 px across on the photo, at 106 px/mm: it stands nearer than the band
TUBE_TOP = BORE / 2 + 2.125
MEANT = size('target weight')                   # g, told beside the weight the build comes to
LOW = BORE / 2 - 1.675                          # mm, under everything of the head
ROOT, TAPER, SWELL, NECK = 0.60, 0.92, 1.14, 0.80                       # of the wire: the last half turn thins, then rolls into its round end


def px(text: str) -> np.ndarray:
    return np.array([[float(n) for n in pair.split(',')] for pair in text.split()])


# the wires' middles, mm on the finger: s round it, v along it, the height over SCROLL. Fitted together to the photo's
# outline AND its windows, with 0.4 mm of air asked round every ball end. Each root starts inside what the wire grows out of.
PLAN = {
    'A': px('.49,-.45,0 .89,-1,0 1.4,-1.29,0 1.97,-1.65,0 2.74,-1.89,0 3.37,-1.85,0 4.05,-1.59,0 4.55,-1.11,0 '
            '4.79,-.61,0 4.85,-.23,0 4.78,.28,0 4.49,.81,0 4.04,1.04,0 3.48,1.05,0 3.23,.96,0 2.84,.48,0 '
            '2.87,-.09,0 3.43,-.59,0'),
    'B': px('-3.07,-1.74,-.32 -2.69,-1.59,-.19 -2.3,-1.52,-.11 -1.62,-1.71,-.04 -1.12,-2.06,-.06 -.65,-2.53,-.06 '
            '-.28,-2.96,-.03 -.01,-3.24,-.01 .41,-3.74,.02 .8,-4.14,0 1.27,-4.51,-.06 1.67,-4.74,-.11 '
            '2.72,-4.78,-.05 3.09,-4.65,-.02 3.48,-4.21,.02 3.55,-3.8,.06 3.39,-3.33,.09 3.07,-3.12,.1 '
            '2.71,-2.93,.09 2.05,-2.92,.05 1.76,-3.3,.03 1.88,-3.54,.03 1.98,-3.64,.04'),
    'C': px('1.04,-1.09,0 1.38,-1.45,0 1.56,-1.95,0 1.54,-2.44,-.03 1.31,-2.78,-.08 .89,-2.94,-.09 .44,-2.86,-.08 .04,-2.62,-.05 '
            '-.18,-2.27,-.02 -.25,-1.98,-.03 -.14,-1.78,-.05 .08,-1.8,-.07'),
    'E': px('-.27,-2.95,-.05 .09,-3.47,-.01 .15,-3.76,.01 -.1,-4.2,-.09 -.72,-4.47,-.33 -1.32,-4.44,-.5 '
            '-1.82,-4.14,-.57 -1.99,-3.7,-.52 -1.86,-3.3,-.45 -1.52,-3.15,-.4'),
    'G': px('-4.72,.08,-.94 -4.38,.1,-.92 -3.79,.11,-.57 -3.27,.03,-.205 -2.82,-.18,-.035 -2.53,-.56,-.02 '
            '-2.45,-1.05,-.08 -2.62,-1.48,-.14 -2.95,-1.75,-.24 -3.45,-1.9,-.4 -4,-2.01,-.56 -4.5,-2.02,-.7 '
            '-5.2,-1.95,-.83 -5.93,-1.62,-.95 -5.83,-1.2,-.93 -5,-1.08,-.71 -4.3,-1.08,-.5'),
    'F': px('-.6,-.6,0 -1.05,-1.08,-.02 -1.35,-1.42,-.045 -1.52,-1.62,-.06'),
    'K': px('1.54,-2.5,-.05 1.62,-2.76,-.12 1.71,-3.02,-.12 1.8,-3.28,-.03')}         # a brace under the touch of C and B, unseen from above


def gauge(name: str, along: np.ndarray, size: float, flare: float = .65) -> np.ndarray:
    """The wire's width at each place (mm along it): even to its last half turn, a little thinner there, then its ball. A
    root is buried thin in the wire it grows out of, so that the stem does not swell where the two join."""
    size, left = np.full(len(along), size), along[-1] - along
    if name == 'F':                              # the bridge behind the stone: a saddle, flared to both ends
        flare = flare if flare != .1 else -.02   # wider there, not higher: it would swell the back wire from below
        return size * (.92 + flare * np.abs(2 * along / along[-1] - 1) ** 2.5)
    if name != 'K':
        ball = {'C': 1.0, 'G': 1.06}.get(name, SWELL)   # G's lies between its strands, C's is set off by its neck: no more fits
        thin, start, run = (NECK, .85, .55) if name == 'C' else (TAPER, 1.0, .75)          # C: a neck, its ball set off
        if name == 'G' and flare == .1:          # the far turn runs out low and thin along the band, as on the photo
            size *= 1 - THINNED * _turn(left)
        size *= 1 - (1 - thin) * _ease((2.4 - left) / 1.4) + (ball - thin) * _ease((start - left) / run)
    return size * (ROOT + (1 - ROOT) * _ease((along - .15) / .95)) if name in 'BCE' else size


def _turn(left: np.ndarray) -> np.ndarray:
    """1 at the far curl's turn, 0 away from it; `left` is the mm of wire to its end."""
    return np.exp(-((left - 1.75) / .75) ** 2)


def _ease(x: np.ndarray) -> np.ndarray:
    """0 to 1 with no break in slope or bend: a cubic's ends show as a line across the polish."""
    x = np.clip(x, 0, 1)
    return x ** 3 * (10 - 15 * x + 6 * x * x)


class Stroke(wires.Wire):
    """A wire read at its own points. The bench's wire is read every .025 mm and takes its width from the nearest reading:
    where a curl's end tapers that leaves stairs of 5 to 10 microns, a comb in the polish."""

    def curve(self) -> np.ndarray:
        return np.c_[self.points, np.asarray(self.width) / 2, np.asarray(self.height) / 2, self.lift]

    def paths(self, chart) -> list[wires.Path]:
        """The bench reads a curl in stretches; where one ends in the swelling end the light broke on it, so none does."""
        path = super().paths(chart)[0]
        left = np.r_[np.cumsum(np.linalg.norm(np.diff(path.xyz[::-1], axis=0), axis=1))[::-1], 0]
        starts = [a for a, _ in path.arms if a == 0 or not .3 < left[a] < 1.2]        # a short wire keeps its one stretch
        ends = [*starts[1:], len(path.xyz) - 1]
        object.__setattr__(path, 'arms', tuple((a, cKDTree(path.xyz[a:e + 1])) for a, e in zip(starts, ends)))
        return [path]


def behind(path: wires.Path) -> tuple[list[wires.Path], cKDTree]:
    """The far curl's strength, unseen on the photo: the same wire moved away from the camera along its own rays, up to
    BEHIND mm, in stops that `_swept` joins. What it adds lies in the wire's shadow, so no line of the picture moves."""
    along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path.xyz, axis=0), axis=1))]
    away = path.xyz - np.array([0, 0, CAMERA.dist]) @ CAMERA.rot
    away *= (PchipInterpolator(*BEHIND)(along) / np.linalg.norm(away, axis=1))[:, None]
    out = [replace(path, xyz=path.xyz + away * k / COPIES) for k in range(1, COPIES + 1)]
    ends = [*[a for a, _ in path.arms][1:], len(along) - 1]
    for copy in out:                             # read in the same stretches as the wire itself (see Stroke)
        object.__setattr__(copy, 'arms', tuple((a, cKDTree(copy.xyz[a:e + 1])) for (a, _), e in zip(path.arms, ends)))
    moved = np.abs(away).max(1) > 0
    return out, cKDTree(np.concatenate([q.xyz[moved] for q in (path, *out)]))


def curves() -> list[wires.Wire]:
    """One smooth stroke each: place, height and width all run through splines, so no light breaks on a point."""
    out = []
    for name, p in PLAN.items():
        w, h = (FINE_W, FINE_H) if name in 'GK' else (W, H)
        line = splprep(p.T, s=0.004, k=3)[0]
        p = np.stack(splev(np.linspace(0, 1, 40 * len(p)), line), 1)
        along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        p = np.stack([np.interp(np.linspace(0, along[-1], 60), along, q) for q in p.T], 1)
        along = np.linspace(0, along[-1], 60)
        fine = np.linspace(0, along[-1], int(along[-1] / 0.003))
        at = CubicSpline(along, p)(fine)
        if name == 'G':                          # the turn's metal over what the photo's line asks (0.18) is on its underside
            at[:, 2] -= (.18 - THINNED) * h / 2 * _turn(fine[-1] - fine)
        out.append(Stroke(name, at[:, :2], width=gauge(name, fine, w), height=gauge(name, fine, h, .1), lift=at[:, 2],
                              smooth=None, fillet=.14 if name == 'K' else CREASE))
    return out


@dataclass(frozen=True)
class Shank:
    """The band and the collet's outside as one distance: broadly rolled outer edges, a smaller round at the finger's side."""
    width: float
    back_width: float
    thickness: float
    back_thickness: float
    corner: float = 0.28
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
            tube = np.maximum(tube, LOW - 3 - p[..., 2])
            body = wires.blend(body, tube, self.joint)
        return _rounded(body, inner - r, self.inside)


def _rounded(a: np.ndarray, b: np.ndarray, c: float) -> np.ndarray:
    """Where both a and b are inside, with the edge between them rounded to radius c."""
    return np.hypot(np.maximum(a + c, 0), np.maximum(b + c, 0)) + np.minimum(np.maximum(a, b) + c, 0) - c


def seat() -> tuple[seats.Setting, m3d.Manifold]:
    """The setting (for its stone's place) and what is cut for it: the bench's seat, the lip's inner edge just broken so
    that the stone fills the opening, and under the seat a light hole that leaves the tube its full wall."""
    frame = seats.frame_at(np.array([0, 0, BORE / 2 - 0.12]), np.array([0, 0, 1.0]))
    setting = seats.collet_setting(STONE, frame, height=TUBE_TOP - BORE / 2 + 0.12, sink=0.0, host_depth=1.0, base_wall=0.52,
                                   lip_wall=RIM)
    r, a, inner = 0.035, np.linspace(0, np.pi / 2, 12), STONE / 2 + 0.04        # air for the stone on its way in
    arc = np.c_[inner + r - r * np.cos(a), TUBE_TOP - r + r * np.sin(a)]
    girdle = TUBE_TOP - seats.RULES['collet_seat_below_lip'] + 0.005
    under = TUBE_TOP - seats.RULES['collet_seat_below_lip'] - 0.27 * STONE        # the seat is read down to 0.25 x the stone
    bench, hole = STONE / 2 - 0.1, TUBE_R - WALL
    cut = m3d.CrossSection([np.vstack([[0, girdle], [STONE / 2, girdle], [inner, girdle + .04], arc, [inner + r, TUBE_TOP + 1], [0, TUBE_TOP + 1]])]).revolve(180)
    cut += m3d.CrossSection([[(0, LOW - 1), (hole, LOW - 1), (hole, under - .1), (bench, under), (bench, under + .02),
                              (0, under + .02)]]).revolve(180)
    keep = m3d.Manifold.cylinder(9, 5, 5).translate((0, 0, under))
    for c in setting.cutters:
        cut += c ^ keep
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
    head, coarse = 0.67, 0.05                                   # rad that hold the scrolls; mm along the plain band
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
    collet = m3d.Manifold.cylinder(6, TUBE_R + .01, circular_segments=180).translate((0, 0, LOW))
    own = [('shank.plain', seats.manifold_to_trimesh(man - collet)), ('head.bezel', seats.manifold_to_trimesh(man ^ collet))]
    return seats.manifold_to_trimesh(man), [gem], own


def _near(p: np.ndarray, paths, shank: Shank, step: float) -> np.ndarray:
    """The piece's distance at p; the wires are only asked for near the head."""
    out = _plain(p, paths, shank, step)
    soft = _ease(1.5 * (1 - np.linalg.norm(p[:, None] - FOLDS[:, :3], axis=2) / FOLDS[:, 3]).max(1))
    fold = soft > 0
    if fold.any():
        round_ = np.stack(np.meshgrid(*[[-1, 0, 1]] * 3), -1).reshape(-1, 3) * FOLD_MM
        near = _plain((p[fold][:, None] + round_).reshape(-1, 3), paths, shank, step).reshape(-1, len(round_)).mean(1)
        out[fold] += soft[fold] * (near - out[fold])
    return out


def _plain(p: np.ndarray, paths, shank: Shank, step: float) -> np.ndarray:
    out = _once(p, paths, shank, step)
    far = list(PLAN).index('G')
    if id(paths[far]) not in SHADOWS:            # kept with its wire, so that the id stays its own
        SHADOWS[id(paths[far])] = paths[far], *behind(paths[far])
    _, copies, middle = SHADOWS[id(paths[far])]
    here = np.isfinite(middle.query(p, distance_upper_bound=paths[far].radius + CREASE + 2 * step)[0])
    if here.any():
        out[here] = _swept(np.stack([out[here], *(_once(p[here], [*paths[:far], path, *paths[far + 1:]], shank, step)
                                                  for path in copies)]))        # everywhere else not one number changes
    return out


def _swept(d: np.ndarray) -> np.ndarray:
    """The least distance over a wire on its way, from its distances at the stops (one row each): the lowest place of the
    parabola through the three stops round the least. The least stop alone leaves a ridge between two, seen in the polish."""
    at, col = np.clip(d.argmin(0), 1, len(d) - 2), np.arange(d.shape[1])
    a, b, c = d[at - 1, col], d[at, col], d[at + 1, col]
    bend, slope = (a + c) / 2 - b, (c - a) / 2
    s = np.clip(-slope / np.maximum(2 * bend, 1e-9), -1, 1)
    return np.minimum(d.min(0), b + slope * s + bend * s * s)


def _once(p: np.ndarray, paths, shank: Shank, step: float) -> np.ndarray:
    out = np.empty(len(p), np.float32)
    head = p[:, 2] > LOW
    if head.any():
        q = p[head]                              # the wires among themselves, then the band and the collet: two fillets
        d = wires.blend(shank.distance(q).astype(np.float32), wires._field(q, paths, None, CREASE, step), FILLET)
        d[np.abs(d) < 1e-3 * step] = 1e-3 * step # as wires._field: a surface through a grid point makes slivers
        out[head] = np.maximum(d, BORE / 2 - np.hypot(q[:, 0], q[:, 2]))                 # no wire's root in the finger hole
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


BENCH = ('setter: rub the rim over the stone all round, nothing else holds it (opening 1.48 mm for a 1.40 mm stone)',
         'the free curl on the shoulder: put a feeder on its turn when casting; polish by hand or tumble, no hard wheel')
LIGHTER = ('for the customer: this light version has a slimmer band and saves 0.05 g of gold (4.8 %); for daily wear the '
           'standard weight is advised',)


def build(photo, light: bool = False) -> Piece:
    """`light`: the same head; the band 0.03 mm thinner and up to 0.03 slimmer a side, under what a view shows as gone. The
    band hides no metal to take: slimming it by 0.15 saved 15 % and was seen from the photo's own side."""
    shank = Shank(.84, 1.18, .92, 1.0) if light else Shank(.84, 1.24, .95, 1.03)
    metal, gems, own = solid(shank)
    order = checklist.Order('ring', '18k', 'rose', inner_diameter_mm=BORE, design='rg230', **plain(shank),
                            wall_mm=SEAT_WALL, hollow='tube wall beside the stone, 0.25 mm high')
    cam = seen_by(photo)
    cam = replace(cam, overlap=look.outline(photo, cam, metal)['overlap'])        # measured on this very metal
    return Piece(metal, gems, order, cam, [ReadStones('centre', 'round', 1, STONE)],   # one stone on the photo
                 built=(('shank.plain', 1), ('head.bezel', 1)), element_metal=tuple(own),
                 remarks=(*BENCH, *(LIGHTER if light else ())))


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(photo)
    over = look.outline(photo, piece.camera, piece.metal)
    over['image'].save(out / 'outline.png')
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones, remarks=piece.remarks)
    print('grams', rep['grams'], 'meant', MEANT)
    print('outline', over['overlap'], '| castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'])
    look.beside_photo(photo, piece, out / 'views')[0].save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
