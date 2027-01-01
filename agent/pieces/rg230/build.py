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
from scipy.interpolate import CubicSpline, splev, splprep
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
# mm, the cast lip over the middle of the stone's edge; the round outside it. Low, and its corner crisp, so that a wax pattern fills it
LIP_TOP, LIP_ROUND = 0.18, 0.08
AIR, OVER = 0.02, 0.095                         # mm: round the stone on its way in; the gold over its edge once it is set
SET_TOP, SET_ROUND = 0.215, 0.33                # the set lip over the same, level with the stone's table to 0.03; its outer round
SET_FACE = 0.07                                 # the set lip rolls over from its tip on the stone to its top within this width
HOLE = 0.70                                     # the light hole, of the stone: the tube keeps 0.53 round it
HOLE_ROUND = 0.08                               # the light hole's edge on the finger
SHARP = 0.05                                    # mm, the crease where the stem behind the stone and the far curl's stem die into the back wire
CREASE, FILLET = 0.19, 0.15                     # mm, where a wire meets a wire; where one meets the collet or the band
# read off the band's outline on the photo, 1660 places, 0.9 px rms (0.009 mm)
CAMERA = camera.Camera(np.array([[-0.76615818, 0.64238633, 0.01847828], [-0.41821742, -0.52021673, 0.74462658],
                                 [0.48795065, 0.56277381, 0.66722545]]), 135.7518619504, 13832.1005728342, 1130.4031933809,
                       1207.4407747484, 2212, 2212)
SCROLL = trace.Finger(BORE / 2 + 1.285)         # the wires' middle: they lie on the band and are soldered into it
W, H = 0.63, 0.71                               # mm, a curl's wire across and in height
FINE = 0.50, 0.60                               # the brace
FAR = 0.62, 0.60                                # the far curl's wire: even all along, a touch finer than the others, as on the photo
FAR_TO = 6.0, 1.6                               # mm along the back wire: from here on, within so much, it is as strong as the other wires
STEM = 0.70, 0.72                               # the stem behind the stone: a round wire of its own, its crest level with the back wire
# the front curl and the far curl's stem cross the band: there the wire goes deeper, its crest unchanged, or a wedge is left that no wax fills
DEEPER = {'A': (np.array([2.84, -.02]), 0.95, 0.14), 'G': (np.array([-2.68, -.38]), 9, 0.08)}      # where, within mm, by mm; the stem all along
# on the photo the stone shows 142 px across inside the set rim, 1.32 mm at 107.7 px/mm: a 1.50 mm stone under 0.1 mm of gold all round
STONE, RIM, WALL = size('stone centre'), size('bezel lip'), size('thinnest wall')
TUBE_R = STONE / 2 + RIM                        # 2.05 on the photo (216 px at 106 px/mm); 0.03 more a side, so that a wax pattern fills at the lip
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
    # the back wire: it starts in the far curl's ball on the shoulder and runs in one stroke behind the stone to the left curl
    'B': px('-4.46,-1.15,-.575 -4.52,-.87,-.59 -4.83,-.66,-.655 -5.25,-.58,-.74 -5.7,-.61,-.84 -6.09,-.82,-.91 -6.23,-1.2,-.935 '
            '-6.03,-1.58,-.935 -5.64,-1.86,-.935 -5.15,-2.03,-.9 -4.6,-2.1,-.795 -4.05,-2.08,-.66 -3.5,-1.98,-.493 -3,-1.79,-.305 '
            '-2.69,-1.63,-.19 -2.3,-1.56,-.11 -1.62,-1.71,-.04 -1.12,-2.06,-.06 -.65,-2.53,-.06 '
            '-.28,-2.96,-.03 -.01,-3.24,-.01 .41,-3.74,.02 .8,-4.14,0 1.27,-4.51,-.06 1.67,-4.74,-.11 '
            '2.72,-4.78,-.05 3.09,-4.65,-.02 3.48,-4.21,.02 3.55,-3.8,.06 3.39,-3.33,.09 3.07,-3.12,.1 '
            '2.71,-2.93,.09 2.05,-2.92,.05 1.76,-3.3,.03 1.88,-3.54,.03 2.08,-3.74,.04'),
    'C': px('1.04,-1.09,0 1.38,-1.45,0 1.56,-1.95,0 1.54,-2.44,-.03 1.31,-2.78,-.08 .89,-2.94,-.09 .44,-2.86,-.08 .04,-2.62,-.05 '
            '-.18,-2.27,-.02 -.25,-1.98,-.03 -.14,-1.78,-.05 .08,-1.8,-.07'),
    'E': px('-.27,-2.95,-.05 .09,-3.47,-.01 .15,-3.76,.01 -.1,-4.2,-.09 -.72,-4.47,-.33 -1.32,-4.44,-.5 '
            '-1.82,-4.14,-.57 -1.99,-3.7,-.52 -1.86,-3.3,-.45 -1.52,-3.15,-.4'),
    'K': px('1.54,-2.5,-.05 1.62,-2.76,-.12 1.71,-3.02,-.12 1.8,-3.28,-.03'),        # a brace under the touch of C and B, unseen from above
    # the far curl's stem: out of the band, and into the back wire with a crease
    'G': px('-4.72,0,-.94 -4.38,.02,-.92 -3.79,.06,-.57 -3.27,.02,-.205 -2.84,-.18,-.045 -2.57,-.56,-.04 -2.46,-1,-.09 -2.42,-1.42,-.15'),
    'F': px('-.6,-.6,0 -1.05,-1.08,.015 -1.35,-1.42,.01 -1.57,-1.67,-.06')}


def gauge(name: str, along: np.ndarray, size: float, far: float) -> np.ndarray:
    """The wire's width (or height) at each place, mm along it: even to its last half turn, a little thinner there, then its
    ball. A root is buried thin in the wire it grows out of, so that the stem does not swell where the two join.
    `far`: the same of the far curl, whose finer wire the back wire grows out of."""
    size, left = np.full(len(along), size), along[-1] - along

    def curled(left, thin, ball, start=1.0, run=.75):
        return 1 - (1 - thin) * _ease((2.4 - left) / 1.4) + (ball - thin) * _ease((start - left) / run)
    if name == 'F':
        return size
    if name == 'G':                              # its foot is thin inside the band, or the band's face swells over it
        return size * (ROOT + (1 - ROOT) * _ease((along - .3) / 1.0))
    if name == 'K':
        return size
    size *= curled(left, NECK, 1.0, .85, .55) if name == 'C' else curled(left, TAPER, SWELL)     # C: a neck, its ball set off: no more fits
    if name == 'B':
        return (far + (size - far) * _ease((along - FAR_TO[0]) / FAR_TO[1])) * curled(along, .96, SWELL)
    return size * (ROOT + (1 - ROOT) * _ease((along - .15) / .95)) if name in 'CE' else size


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
        if self.name == 'B':                                                         # this one has a ball at both ends
            left = np.minimum(left, left[0] - left)
        starts = [a for a, _ in path.arms if a == 0 or not .3 < left[a] < 1.2]        # a short wire keeps its one stretch
        ends = [*starts[1:], len(path.xyz) - 1]
        object.__setattr__(path, 'arms', tuple((a, cKDTree(path.xyz[a:e + 1])) for a, e in zip(starts, ends)))
        return [path]


def curves() -> list[wires.Wire]:
    """One smooth stroke each: place, height and width all run through splines, so no light breaks on a point."""
    out = []
    for name, p in PLAN.items():
        w, h = {'G': FAR, 'K': FINE, 'F': STEM}.get(name, (W, H))
        line = splprep(p.T, s=0.004, k=3)[0]
        p = np.stack(splev(np.linspace(0, 1, 40 * len(p)), line), 1)
        along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        p = np.stack([np.interp(np.linspace(0, along[-1], max(60, int(along[-1] / .2))), along, q) for q in p.T], 1)
        along = np.linspace(0, along[-1], len(p))
        fine = np.linspace(0, along[-1], int(along[-1] / 0.003))
        at = CubicSpline(along, p)(fine)
        high, deep = gauge(name, fine, h, FAR[1]), np.zeros(len(fine))
        if name in DEEPER:
            place, reach, by = DEEPER[name]
            deep = by * _ease(1.6 * (1 - np.linalg.norm(at[:, :2] - place, axis=1) / reach))
        out.append(Stroke(name, at[:, :2], width=gauge(name, fine, w, FAR[0]), height=high + deep, lift=at[:, 2] - deep / 2,
                          smooth=None, fillet={'K': .14, 'F': SHARP, 'G': SHARP}.get(name, CREASE)))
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
            # a straight tube along Z; its lip is round on the outside too
            tube = _rounded(np.hypot(p[..., 0], p[..., 1]) - self.tube, p[..., 2] - TUBE_TOP, LIP_ROUND)
            tube = np.maximum(tube, LOW - 3 - p[..., 2])
            body = wires.blend(body, tube, self.joint)
        return _rounded(body, inner - r, self.inside)


def _rounded(a: np.ndarray, b: np.ndarray, c: float) -> np.ndarray:
    """Where both a and b are inside, with the edge between them rounded to radius c."""
    return np.hypot(np.maximum(a + c, 0), np.maximum(b + c, 0)) + np.minimum(np.maximum(a, b) + c, 0) - c


def _arc(x: float, z: float, r: float, start: float, end: float, n: int = 16) -> np.ndarray:
    a = np.radians(np.linspace(start, end, n))
    return np.c_[x + r * np.cos(a), z + r * np.sin(a)]


def _turned(outline) -> m3d.Manifold:
    return m3d.CrossSection([np.asarray(outline)], m3d.FillRule.NonZero).revolve(180)


def seat() -> tuple[seats.Setting, m3d.Manifold]:
    """The setting (for its stone's place) and what is cut for it: a bearing that follows the stone's own underside, the lip upright round it with its inner
    edge just broken, and a light hole round at the finger. The tube keeps its full wall right up to the bearing."""
    mid, inner, r, hole = TUBE_TOP - LIP_TOP, STONE / 2 + AIR, 0.035, HOLE * STONE / 2
    frame = seats.frame_at(np.array([0, 0, mid - seats.girdle_level('round', STONE)]), np.array([0, 0, 1.0]))
    setting = seats.fancy_seat('round', STONE, STONE, frame, 1.0, hole_ratio=None)
    cut = setting.cutters[0]
    cut += _turned([(0, mid + .005), (STONE / 2, mid + .005), (inner, mid + .005 + AIR), *_arc(inner + r, TUBE_TOP - r, r, 180, 90),
                    (inner + r, TUBE_TOP + 1), (0, TUBE_TOP + 1)])
    cut += m3d.Manifold.cylinder(mid - .2 - LOW + 1, hole, circular_segments=180).translate((0, 0, LOW - 1))
    round_ = _arc(hole + HOLE_ROUND, HOLE_ROUND, HOLE_ROUND, 250, 180)                # not tangent to the finger: that leaves slivers
    flare = _turned([(0, -1), (round_[0, 0], -1), *round_, (0, HOLE_ROUND)])
    return setting, cut + flare.refine_to_length(.05).warp_batch(_on_finger)


def _on_finger(p: np.ndarray) -> np.ndarray:
    """Heights over the finger's top line to heights over the finger itself."""
    p = np.array(p)
    p[:, 2] += np.sqrt((BORE / 2) ** 2 - p[:, 0] ** 2)
    return p


def rubbed(man: m3d.Manifold) -> m3d.Manifold:
    """The piece with its stone set: the cast lip laid over the stone's edge all round and burnished down to the table. Its
    gold is the cast lip's own: what comes in over the stone is missing outside and on top."""
    mid, edge, slope = TUBE_TOP - LIP_TOP, seats.girdle_half('round', STONE), np.tan(np.radians(seats.GEM['crown_deg']))
    top, out, tip = mid + SET_TOP, TUBE_R - SET_ROUND, STONE / 2 - OVER
    crown = mid + edge + OVER * slope + .002                                     # where the lip's tip lies on the stone
    a, foot = np.linspace(np.pi / 2, 0, 24), crown + .012
    roll = np.c_[tip + SET_FACE - SET_FACE * np.cos(a), foot + (top - foot) * np.sin(a)][::-1]
    on = _turned([(tip - .01, crown + .01 * slope), (STONE / 2 + .001, mid + edge + .002), (STONE / 2 + .001, mid), (STONE / 2 + AIR + .06, mid),
                  (STONE / 2 + AIR + .06, TUBE_TOP - .01), (TUBE_R - .01, TUBE_TOP - LIP_ROUND - .01), (TUBE_R - .01, top + .02), (tip - .01, top + .02)])
    off = _turned([(0, foot - .05), (tip, foot - .05), *roll, *_arc(out, top - SET_ROUND, SET_ROUND, 90, 0),        # the whole rim in one cut
                   (TUBE_R + .001, top - SET_ROUND), (TUBE_R + .001, TUBE_TOP + .1), (0, TUBE_TOP + .1)])
    return solids.only_body(man + on - off, 'rg230 as set')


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
    """(metal, stones, each element's own metal, the metal once the stone is set)."""
    man = facets.thin(skin(shank, [p for w in curves() for p in w.paths(SCROLL)], step), THIN)
    setting, cut = seat()
    man = solids.only_body(man - cut, 'rg230')            # the finger's side is in the skin: cutting it again leaves slivers
    at = setting.stones[0][1]
    gem = export.Stone('round', (STONE,), tuple(at[:3, 3] + at[:3, 2] * seats.girdle_level('round', STONE)), tuple(at[:3, 2]), 'bezel',
                       tuple(at[:3, 0]))
    collet = m3d.Manifold.cylinder(6, TUBE_R + .01, circular_segments=180).translate((0, 0, LOW))
    own = [('shank.plain', seats.manifold_to_trimesh(man - collet)), ('head.bezel', seats.manifold_to_trimesh(man ^ collet))]
    return seats.manifold_to_trimesh(man), [gem], own, seats.manifold_to_trimesh(rubbed(man))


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


BENCH = ('setter: the opening is 1.54 mm for a 1.50 mm stone; rub the lip over the stone all round, 0.1 mm, and burnish it down tight: '
         "nothing else holds it; the stone's table ends 0.03 mm above the gold",
         'the far curl on the shoulder runs into the band, all one casting: clear the investment from both corners there; polish by hand '
         'or tumble, no hard wheel',
         'polish the inside of the band first, then the underside of the far curl, 0.04 mm above the finger: do not grind it',
         "file the band's front face flat below the far curl, before polishing",
         "where the front curl comes back to the collet, and under the far curl's stem: brush or thread, no wheel")
LIGHTER = ('for the customer: this light version has a slimmer band and saves 0.05 g of gold (4.7 %); for daily wear the '
           'standard weight is advised',)


def build(photo, light: bool = False) -> Piece:
    """`light`: the same head; the band 0.03 mm thinner and up to 0.03 slimmer a side, under what a view shows as gone. The
    band hides no metal to take: slimming it by 0.15 saved 15 % and was seen from the photo's own side."""
    shank = Shank(.84, 1.18, .92, 1.0) if light else Shank(.84, 1.24, .95, 1.03)
    metal, gems, own, held = solid(shank)
    order = checklist.Order('ring', '18k', 'rose', inner_diameter_mm=BORE, design='rg230', **plain(shank),
                            wall_mm=WALL, hollow='tube wall round the light hole')
    cam = seen_by(photo)
    cam = replace(cam, overlap=look.outline(photo, cam, metal)['overlap'])        # measured on this very metal
    return Piece(metal, gems, order, cam, [ReadStones('centre', 'round', 1, STONE)],   # one stone on the photo
                 built=(('shank.plain', 1), ('head.bezel', 1)), element_metal=tuple(own), as_set=held,
                 remarks=(*BENCH, *(LIGHTER if light else ())))


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(photo)
    over = look.outline(photo, piece.camera, piece.metal)
    over['image'].save(out / 'outline.png')
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones, remarks=piece.remarks,
                             as_set=piece.as_set)
    print('grams', rep['grams'], 'meant', MEANT)
    print('outline', over['overlap'], '| castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'])
    look.beside_photo(photo, piece, out / 'views')[0].save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
