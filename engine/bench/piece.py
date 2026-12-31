"""The contract between a hand-built piece and the exam (analysis/proof_plan/20_agent.md, tools/bench_exam.py).

agent/pieces/<id>/build.py defines

    def build(photo: Path, light: bool = False) -> Piece

from the photo alone: it writes nothing, renders nothing and reads no file of its own apart from the photo and code.
Its numbers are pixels of ONE photo, so build() starts with own_photo(photo, mark): another photo is refused (PC-05).
`light=True` is the second weight: the same design, stones and camera with thinner walls where nobody sees them. Only a piece
under 5 g may do without the switch; then the checker looks for a thick back to hollow, and says so when there is none.
"""
from __future__ import annotations

import inspect
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageOps
from scipy.spatial import cKDTree

import export
import final_check

from .camera import Camera
from .checklist import Order


MARK_SIDE, MARK_STEP = 16, 3      # a mark: which way the grey steps over a 16 x 16 thumbnail, two bits a place
# share of the marked steps that may differ. Measured on 34 public piece photos (30 December): saved again or cut out of
# its ground the same photo differs by 0.30 at most (one cut of an already cut picture: 0.66), another of its size by 0.56
MARK_FAR = 0.45


def _steps(photo: Path) -> tuple[tuple[int, int], np.ndarray]:
    im = ImageOps.exif_transpose(Image.open(photo)).convert('RGBA')
    grey = Image.alpha_composite(Image.new('RGBA', im.size, 'white'), im).convert('L')
    a = np.asarray(grey.resize((MARK_SIDE + 1, MARK_SIDE), Image.BOX), float)
    d = a[:, 1:] - a[:, :-1]
    return im.size, np.r_[(d > MARK_STEP).ravel(), (d < -MARK_STEP).ravel()]


def photo_mark(photo: Path) -> str:
    """'WIDTHxHEIGHT:hex' of the photo a build is read off: enough to know it again, too little to be a picture."""
    (w, h), bits = _steps(photo)
    return f'{w}x{h}:{np.packbits(bits).tobytes().hex()}'


def own_photo(photo, mark: str) -> None:
    """Refuse a photo that is not the one `mark` was taken from. `mark` without ':hex' holds the size only (a photo that
    is not at hand to mark). None: no photo is given, so none can be mistaken."""
    if photo is None:
        return
    size, _, seen = mark.partition(':')
    (w, h), bits = _steps(photo)
    if f'{w}x{h}' != size:
        raise ValueError(f'{photo}: {w} x {h} px is not the photo this build was read off ({size.replace("x", " x ")} px)')
    if not seen:
        return
    had = np.unpackbits(np.frombuffer(bytes.fromhex(seen), np.uint8))[:bits.size].astype(bool)
    far = (had != bits).sum() / max(1, had.sum() + bits.sum())
    if far > MARK_FAR:
        raise ValueError(f'{photo}: not the photo this build was read off ({far:.2f} of its mark differs, {MARK_FAR} '
                         'allowed). For a new photo run bench.start again')


@dataclass(frozen=True)
class Piece:
    metal: trimesh.Trimesh                  # the finished casting(s), finger hole and seats cut, no stones in it
    stones: list[export.Stone]
    order: Order                            # order.design is the piece's id
    camera: Camera                          # the camera every comparison with the photo used
    # counted on the PHOTO, never taken from `stones`: [final_check.ReadStones(role, shape, count, size)], [] for none
    photo_stones: list[final_check.ReadStones]
    findings: tuple = ()                    # bought parts in place, (name, trimesh): 3DM only, never in the STL
    assembly: object = None                 # a bracelet's linked bodies (cad.bracelets.model.Piece); metal = its parts
    # laid in after casting, (material, closed trimesh): enamel_<colour>, onyx, mother_of_pearl.. (bench.finish). Its cell is
    # cut in `metal`; on the 3DM's Inlays layer, never in the STL
    fills: tuple = ()
    plated: tuple = ()                      # (bench.finish.PLATING, closed trimesh round the plated skin), one per casting
    # how each casting lies in the photo when that is not how it is delivered (a pair of earrings, a chain laid down):
    # one 4x4 per separate casting, castings counted by their middle along X, then Y. () = as delivered
    poses: tuple = ()
    # with order.joint: the castings that are joined, (name, closed mesh in place); `metal` is the joined body
    parts: tuple = ()
    # the files as they are cast, (name, closed mesh in its casting pose[, times cast]), where that is not how `metal`
    # lies: a chain's runs curled open, clasp halves apart. bench.split judges gaps in these
    castings: tuple = ()
    # `metal` as it looks with the stones set (claws pushed over), where that is not how it is cast: the pictures show
    # this, the files and the sign-off are `metal` (bench.claws makes `metal` from it)
    as_set: trimesh.Trimesh | None = None
    remarks: tuple = ()                     # lines for the bench: what is done after casting, how enamel goes on
    # `remarks` as the builder wrote them, before the hand-over adds its own (None: all are the builder's)
    builder_remarks: tuple | None = None
    # what was made of the reading, (element name, or its words when outside the vocabulary, count): the checker holds it
    # against reading.yaml
    built: tuple = ()
    # (name or words as in `built`, closed mesh): each element's own metal, or what a cut removed; bench.in_solid holds
    # the finished file to the reading with it
    element_metal: tuple = ()
    # the words set into the metal (bench.words.Words): the checker reads each back from the finished file
    words: tuple = ()
    # a locket is cast with its lid laid this far in +Z clear of the case, so that the two do not fuse (cad.locket.shut)
    shut_mm: float = 0.0

    def shown(self) -> Piece:
        """The piece as the pictures show it."""
        if self.as_set is None:
            return self
        from .claws import check_as_set                  # claws imports stone_plan, which imports this package
        check_as_set(self.as_set, self.metal, self.stones)
        return replace(self, metal=self.as_set, as_set=None)


def check_build(build) -> bool:
    """The one contract of a build.py: build(photo) or build(photo, light=False), light=True its own lighter version.
    → whether it has one. Any other parameter is refused, or the lighter version would be lost without a word."""
    extra = list(inspect.signature(build).parameters.values())[1:]
    if not extra:
        return False
    if len(extra) == 1 and extra[0].name == 'light' and extra[0].default is False:
        return True
    raise TypeError(f'build({", ".join(["photo", *map(str, extra)])}): a build.py takes build(photo) or '
                    'build(photo, light=False); light=True returns its own lighter version (engine/bench/piece.py)')


def own_lighter(build, photo) -> Piece | None:
    """The builder's own lighter version, or None when it has none."""
    return build(photo, light=True) if check_build(build) else None


def shape_of(piece: Piece) -> str:
    """Of the signed metal and its stones: what a card verdict holds for, whatever the scripts or the engine say."""
    from cad.compare import build_digest
    return build_digest(piece.metal, piece.stones)


def _castings(metal: trimesh.Trimesh) -> list[trimesh.Trimesh]:
    return sorted(metal.split(only_watertight=False), key=lambda m: tuple(m.bounds.mean(0).round(3)))


def nearest_casting(castings: list[trimesh.Trimesh], points) -> int:
    """Whose stone, fill or bought part this is: the casting whose box is nearest to the middle of its points. Where boxes
    lie in one another (a bezel within its hoop) the one whose skin the points lie on, by the middle of their distances."""
    points = np.atleast_2d(points)
    at = points.mean(0)
    off = np.array([np.linalg.norm(np.maximum(0, np.maximum(c.bounds[0] - at, at - c.bounds[1]))) for c in castings])
    near = np.flatnonzero(off <= off.min() + 1e-9)
    if len(near) == 1:
        return int(near[0])
    some = points[::max(1, len(points) // 500)]
    return int(min(near, key=lambda k: np.median(cKDTree(castings[k].vertices).query(some)[0])))


def as_photographed(piece: Piece) -> Piece:
    """The delivered castings moved to where the photo shows them; each stone, fill, plated area and bought part goes with
    its casting.
    Only moved, turned or scaled as a whole: a picture never shows another shape than the file's."""
    if not piece.poses:
        return piece
    castings, poses = _castings(piece.metal), [np.asarray(p, float) for p in piece.poses]
    if len(castings) != len(poses):
        raise ValueError(f'{len(poses)} poses for {len(castings)} castings')
    for p in poses:
        r = p[:3, :3] if p.shape == (4, 4) else np.zeros((3, 3))
        k = np.cbrt(np.linalg.det(r))
        if not (k > 0 and np.allclose(r @ r.T, k * k * np.eye(3), atol=1e-3 * k * k) and np.allclose(p[3], (0, 0, 0, 1))):
            raise ValueError('a pose may only move, turn and scale a casting as a whole')

    def owner(points) -> np.ndarray:
        return poses[nearest_casting(castings, points)]

    def stone(s: export.Stone) -> export.Stone:
        m = owner(s.position)
        r, k = m[:3, :3], np.cbrt(np.linalg.det(m[:3, :3]))
        return replace(s, position=tuple(r @ s.position + m[:3, 3]), direction=tuple(r @ s.direction / k),
                       x_axis=None if s.x_axis is None else tuple(r @ s.x_axis / k),
                       size_mm=tuple(float(v) * k for v in np.atleast_1d(s.size_mm)))
    def moved(named) -> tuple:
        return tuple((n, m.copy().apply_transform(owner(m.vertices))) for n, m in named)
    return replace(piece, poses=(), stones=[stone(s) for s in piece.stones],
                   metal=trimesh.util.concatenate([c.copy().apply_transform(p) for c, p in zip(castings, poses)]),
                   findings=moved(piece.findings), fills=moved(piece.fills), plated=moved(piece.plated),
                   element_metal=moved(piece.element_metal))
