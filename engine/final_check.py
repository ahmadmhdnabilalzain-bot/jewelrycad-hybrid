"""The final gate: the files the customer receives, read back from disk and measured.

    rep = check_files('ring.stl', 'ring.3dm', expected, manifest='ring_manifest.json', spec_pdf='ring_spec.pdf')
    rep.passed, rep.failing, rep.text(), rep.to_dict()

engine/verify.py runs it on every finished job; nothing is delivered without it. It trusts no step report: every number
is measured on the written STL and 3DM, after the last export step. A check whose input is missing FAILS with "not
measured"; it is never skipped and never passes. Builders call check_mesh (or one of its parts: check_bodies,
check_band, check_stones) on their own metal before export and get the same rules.

What is measured, and the verify check each result counts under (Result.group):

    watertight    stl.closed        the STL as a reader welds it: no open, non-manifold or degenerate geometry
                  bodies            loose solids against the number the order asks for (ring 1, earring pair 2, ...)
                  voids             sealed hollows (trapped print material, weight that is not there)
                  hollow.drain      hollows open only by holes too small for investment (and a resin print's resin) to leave
                  overlap           metal covered twice by overlapping shells, or a shell turned inside out
                  3dm.*             the 3DM's metal is the STL's: volume, bounding box, bodies
    ring_id       ring.size         largest circle that fits through the hole over the full width, against the order;
                                    a two-finger ring (Expected.second_diameter_mm) has each of its two holes measured,
                                    and its band checks too (`.finger2` names the second, the +X one)
    ring_id       ring.swivel       a declared swivel ring (Expected.swivel) is a band and a bezel, one casting each; its
                                    size is the largest circle past both, and band and bezel close the opening together
    ring_id       bracelet.length   a bracelet's or necklace's length (necklace.length), a bangle's inside
    ring_id       earring.length    a drop's height, a hoop's outer diameter, against the order or the wearable range
    ring_id       pendant.size      the larger of width and height against the ordered size, plus a cast bail
    castability   band.closed       metal at every angle round the finger (an open shank must be declared)
                  band.thickness    the band's radial thickness at every degree: the thinnest place, not a median
                  band.width        the band's width there, at half its thickness
                  bezel.*           the same two for the bezel of a swivel ring, `.seam` where it meets the band's ends
    weight        weight.claim      the grams quoted, against the STL's volume x the ordered alloy AND colour
                  weight.volume     the delivered volume against the builder's intended one, when it declares one
    stone_seats   stones.count      stones in the files against the photo READING (not the plan)
                  stones.main       the centre stone is among them, not only the small ones
                  stones.files      the gems in the 3DM are the ones in the manifest
                  stones.seated     every stone: girdle supported all round, held, not sunk, culet free, no clash
                  casting.sheet     stones cast in place: the low-temperature schedule is in the manifest and can be read
                                    in the spec sheet PDF (a standard burnout destroys the stones)

Frame: mm, finger axis +Y, head +Z (the delivery convention; pipeline.canonicalise).
"""
from __future__ import annotations

import base64
import functools
import itertools
import json
import math
import re
import sys
import time
import zlib
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from scipy.ndimage import binary_dilation, binary_erosion, distance_transform_edt, find_objects, label, median_filter

ENGINE = Path(__file__).resolve().parent
sys.path.insert(0, str(ENGINE))

import bracelet as BR  # noqa: E402
import castability as CA  # noqa: E402
import export as E  # noqa: E402
import factory_notes as FN  # noqa: E402
import findings as F  # noqa: E402
import mesh_rays as MR  # noqa: E402
import seat_rules  # noqa: E402
import shank as S  # noqa: E402
import weight as W  # noqa: E402

PASS, WARN, FAIL = 'pass', 'warn', 'fail'
GROUPS = ('watertight', 'ring_id', 'castability', 'weight', 'stone_seats')

ID_TOL_MM = 0.05            # PLAN §2 step 7: ring size +-0.05 mm
LENGTH_TOL_MM = math.pi * 0.5  # a bracelet's length or a bangle's inside: cad.bracelets.check.SIZE_TOL on a diameter
BRACELET_TOL_MM = 1.5  # a flexible bracelet, clasp included, against the ordered length
EARRING_TOL_MM = 0.5  # an ordered drop or hoop: the same tolerance on a diameter as a bangle's (LENGTH_TOL_MM / pi)
EARRING_MAX_MM = 90.0  # other_sizes.csv earring_drop_jaw 70-90 mm; no source for anything longer
EARRING_EYE_MM = F.RULES['drop_eye'][0] + 2 * F.RULES['drop_eye'][1]  # a drop's cast top eye, outside
PENDANT_BAIL_MM = F.RULES['rabbit_void'][1] + F.RULES['rabbit_wire_eq']  # a cast bail above the body (gpd0006 §3)
# piece type -> (comfortable from, to, smallest that can be worn) in mm; first prefix that matches wins
EARRING_MM = {
    # taxonomy earring.huggie: inside 6.5-15, + 2 x tube 2-4. The floor of 8 outside (6 inside) is our judgement: the page
    # huggie_id_range cites quotes 8-12 mm and does not say inside; 6 inside is one other shop's clicker, not checked
    'earring.huggie': (8.0, 23.0, 8.0),
    'earring.hoop': (12.0, 60.0, 8.0),    # taxonomy earring.hoop: outer diameter, small 12 to large 60
    'earring.drop': (15.0, 60.0, 0.0),    # other_sizes.csv earring_drop_small 15-45, earring_drop_comfort 40-60
    'earring.chandelier': (15.0, 60.0, 0.0),
}
BANGLE_SECTORS = 360  # directions the inside of a bangle is measured in
OVERLAP_MM3 = 0.02          # two rays' worth of doubled metal: above the lattice's own noise (0 on a clean solid)
VOLUME_REL = 0.002          # STL against 3DM: the same mesh written twice (float32 in the STL)
BBOX_MM = 0.01
CLAIM_REL, CLAIM_G = 0.01, 0.02     # the quoted grams are rounded to 0.01 g
INTENT_REL = 0.15           # delivered volume against the builder's intent (JUDGE-19)
GEM_BBOX_MM = 0.05          # a gem in the 3DM against its place in the manifest (a round gem's B-Rep is exact)
HEAD_HALF_DEG = 35.0        # the sector under the head: the band may narrow there
HEAD_BAND = {'warn': 0.90, 'fail': 0.60}      # CONVENTIONS §2: 0.9 under the head; openwork rails 0.6
RAIL_BAND = {'warn': 0.60, 'fail': 0.51}      # CONVENTIONS §2: openwork rails 0.6; less castability.PROVEN_MARGIN
BAND_REACH_MM = 2.5         # metal starting this close to the finger hole belongs to the band
SOLID_COVER = 0.70          # castability.classify_regions: a shank whose bottom 60 deg is 70 % metal is solid
RAY_STEP_MM = 0.10
RAY_DEG = 0.5
COUNT_EYE_MAX = 20          # PLAN Phase 2: counts up to 20 are read within 10 %
CULET_R_MM = 0.05
DRAIN_HOLE_MM = 2.0         # casting_rules.csv cast.hollow.escape: the smaller hole a hollow may drain by
DRAIN_PITCH_MM = 0.2        # the grid the air is read on: a 2.0 mm hole passes the probe, a 1.6 mm one does not
NEAR_SLAB = 64              # cells: how much of the grid is measured at a time (_near)
DRAIN_SLIT_MM = 0.4       # casting_rules.csv cast.hole.min_stuller: a narrower way fills in, it drains nothing
# Both read off the training designer STLs on the grid above; no published row. A pocket of room up to 10.7 mm3 (20.stl)
# is no hollow; the widest probe that gets out of 20's other pockets reads 1.68 mm. The grid reads a way out 0.1-0.25 mm
# under its width: 1.75 is the rule's 2 mm hole, 1.5 a 1.6 mm mouth
DRAIN_POCKET_MM3 = 11.0
DRAIN_PASS_MM, DRAIN_DESIGNER_MM = 1.75, 1.5


# ---------------------------------------------------------------- what is asked, what is found

@dataclass
class ReadStones:
    """One stone group of the photo reading (design_spec.StoneGroup). size: any unit, the same for all groups."""
    role: str
    shape: str
    count: int
    size: float | None = None


@dataclass
class Expected:
    """What the order and the reading ask for. None = nobody said: the check that needs it fails."""
    category: str | None
    bodies: int | None
    inner_diameter_mm: float | None = None
    karat: str | None = None
    colour: str | None = None
    stones: list[ReadStones] | None = None
    grams: float | None = None                   # the weight quoted for this file, in the ordered alloy
    volume_mm3: float | None = None              # the builder's intended volume, when it has one
    declared_voids_mm3: list[float] = field(default_factory=list)
    open_shank: bool = False
    swivel: bool = False                         # a bezel cast on its own closes the opening between the band's two ends
    # the files as cast, closed meshes, each poured on its own (bench.piece.Piece.castings); () = not said
    castings: tuple = ()
    second_diameter_mm: float | None = None      # a two-finger ring: the +X finger's ID (inner_diameter_mm: the -X one)
    cast_in_place: bool | None = None            # stones cast with the metal; None = as the manifest marks them
    scale: float = 1.0                           # shrink factor written into the STL
    bangle: bool = False                         # a rigid bracelet: its inside size is measured on the metal
    length_mm: float | None = None               # a bracelet's ordered length; a bangle's: around the hand; an earring's
    piece_type: str | None = None                # the reading's type ('earring.hoop'): which earring limits apply
    built_length_mm: float | None = None         # the builder's measured length of a flexible bracelet, clasp included
    chain_bought_mm: float | None = None         # chain bought, not in the file: length_mm is the cast part's size
    wall_mm: float | None = None                 # the hollow or thin worn wall its builder declares, as drawn
    hollow: str | None = None                    # what that hollow is ('scooped back', 'pin bore'); a ring needs none
    worn_mm: tuple = ()                          # a jointed pair of earrings: (x, y, z) of each as worn (checklist)


@dataclass
class Result:
    name: str
    group: str
    status: str
    value: object = None
    limit: object = None
    unit: str = ''
    source: str = ''
    where: str = ''
    reason: str = ''
    # every failing place, not only the one above: 'size at (x, y, z)'. For bench.quick_check; not part of the record
    places: tuple = ()

    @property
    def ok(self) -> bool:
        return self.status in (PASS, WARN)

    def line(self) -> str:
        got = '' if self.value is None else f' {_num(self.value)}{self.unit and " " + self.unit}'
        lim = '' if self.limit is None else f' (limit {_num(self.limit)}{self.unit and " " + self.unit}'
        lim += f'; {self.source})' if lim and self.source else ')' if lim else ''
        return f'{self.name}:{got}{lim}{" at " + self.where if self.where else ""}{": " + self.reason if self.reason else ""}'


@dataclass
class Report:
    results: list[Result]
    seconds: float = 0.0
    files: dict = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return bool(self.results) and all(r.ok for r in self.results)

    @property
    def failing(self) -> list[Result]:
        return [r for r in self.results if not r.ok]

    def group(self, name) -> list[Result]:
        return [r for r in self.results if r.group == name]

    def to_dict(self) -> dict:
        return {'passed': self.passed, 'seconds': round(self.seconds, 1), 'files': self.files,
                'results': [_plain({k: v for k, v in asdict(r).items() if k != 'places'}) for r in self.results]}

    def text(self) -> str:
        return '\n'.join(f'{r.status.upper():4s} {r.line()}' for r in self.results)


def _num(x):
    return f'{x:.3f}'.rstrip('0').rstrip('.') if isinstance(x, (float, np.floating)) else str(x)


def _plain(o):
    if isinstance(o, dict):
        return {k: _plain(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_plain(v) for v in o]
    return o.item() if isinstance(o, np.generic) else o


def _xyz(p) -> str:
    return '(' + ', '.join(f'{float(v):.2f}' for v in p) + ')'


def not_measured(name, group, why) -> Result:
    return Result(name, group, FAIL, reason=f'not measured: {why}')


# ---------------------------------------------------------------- reading the files

def read_stl(path, scale: float = 1.0) -> trimesh.Trimesh:
    """The STL as the factory's software welds it (export.snap_weld), at true size."""
    return _true_size(E.snap_weld(trimesh.load(path, file_type='stl', force='mesh', process=False), drop=False), scale)


def _true_size(m: trimesh.Trimesh, scale: float) -> trimesh.Trimesh:
    if scale != 1.0:
        m.apply_scale(1.0 / scale)
    return m


@dataclass
class ThreeDM:
    metal: trimesh.Trimesh | None
    gems: list[np.ndarray]      # each gem's bounding box, 2 x 3


def read_3dm(path) -> ThreeDM:
    import rhino3dm
    f = rhino3dm.File3dm.Read(str(path))
    if f is None:
        raise OSError(f'{path} does not open as a 3DM')
    layers = {lay.Index: lay.FullPath for lay in f.Layers}
    metal, gems = [], []
    for o in f.Objects:
        layer = layers.get(o.Attributes.LayerIndex)
        if layer == 'Metal':
            metal.append(_from_rhino(o.Geometry))
        elif layer == 'Stones':
            gems.append(_gem_box(o.Geometry))
    whole = None if not metal else metal[0] if len(metal) == 1 else trimesh.util.concatenate(metal)
    return ThreeDM(None if whole is None else E.snap_weld(whole, drop=False), gems)


def _gem_box(g) -> np.ndarray:
    """A gem's box, from points on its own skin: rhino3dm's boxes of a revolved B-Rep hold control points (the tight one
    too, 0.17 mm too large for a 2 mm stone tilted two ways)."""
    if hasattr(g, 'Vertices') and not hasattr(g, 'Surfaces'):
        pts = [(p.X, p.Y, p.Z) for p in g.Vertices]
    else:
        pts = []
        for i in range(len(g.Surfaces)):
            s = g.Surfaces[i]
            u, v = (np.linspace(d.T0, d.T1, n) for d, n in ((s.Domain(0), 257), (s.Domain(1), 17)))
            pts += [(p.X, p.Y, p.Z) for p in (s.PointAt(a, b) for a in u for b in v)]
    pts = np.array(pts)
    return np.stack([pts.min(0), pts.max(0)])


def _from_rhino(g) -> trimesh.Trimesh:
    v = np.array([(p.X, p.Y, p.Z) for p in g.Vertices])
    f = np.array([g.Faces[i] for i in range(len(g.Faces))])
    quad = f[:, 2] != f[:, 3]
    return trimesh.Trimesh(v, np.vstack([f[:, :3], f[quad][:, [0, 2, 3]]]), process=False)


# ---------------------------------------------------------------- bodies, voids, overlaps

SLIVER_MM3 = 1e-6               # 10 micrometres cubed


def _shell_of_face(m: trimesh.Trimesh) -> np.ndarray:
    """The connected shell each face belongs to."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    f = np.asarray(m.faces)
    # joined by an edge, not by a point: solids that only touch at a corner are cast apart
    edge = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1)
    _, edge = np.unique(edge, axis=0, return_inverse=True)
    face = np.tile(np.arange(len(f)), 3)
    n = len(f) + int(edge.max()) + 1                    # faces, then the edges they hang on
    graph = coo_matrix((np.ones(len(face)), (face, len(f) + edge.ravel())), shape=(n, n))
    _, k = np.unique(connected_components(graph, directed=False)[1][:len(f)], return_inverse=True)
    return k


@dataclass
class Shells:
    volume: np.ndarray      # signed, per connected shell
    centre: np.ndarray
    size: np.ndarray        # x, y, z extents, per connected shell

    @classmethod
    def of(cls, m: trimesh.Trimesh) -> 'Shells':
        """Found once per mesh, and again when it changes: trimesh empties its cache then. Four checks ask."""
        if (found := m._cache['shells']) is None:
            m._cache['shells'] = found = cls._found(m)
        return found

    @classmethod
    def _found(cls, m: trimesh.Trimesh) -> 'Shells':
        f, k = np.asarray(m.faces), _shell_of_face(m)
        t = np.asarray(m.triangles)
        t0 = t - np.asarray(m.vertices).mean(0)     # volumes about the middle: no cancellation of large terms
        vol = np.bincount(k, np.einsum('ij,ij->i', t0[:, 0], np.cross(t0[:, 1], t0[:, 2])) / 6)
        vol[np.abs(vol) < SLIVER_MM3] = 0               # a weld's crumb is no body and no void
        cnt = np.bincount(k)
        lo, hi = np.full((len(cnt), 3), np.inf), np.full((len(cnt), 3), -np.inf)
        np.minimum.at(lo, k, t.min(1))
        np.maximum.at(hi, k, t.max(1))
        return cls(vol, np.column_stack([np.bincount(k, t[:, :, i].mean(1)) / cnt for i in range(3)]), hi - lo)

    @property
    def bodies(self) -> int:
        return int((self.volume > 0).sum())


def check_bodies(metal: trimesh.Trimesh, expected: Expected) -> list[Result]:
    """Loose solids, sealed voids and metal counted twice."""
    sh = Shells.of(metal)
    out = [_bodies(sh, expected), _voids(sh, expected), check_drain(metal, expected)]
    cross, xy = MR.lattice(np.asarray(metal.triangles), RAY_STEP_MM)
    ray, lo, hi, wind = cross.spans()
    odd = (wind > 1) | (wind < 0)
    doubled = float((hi - lo)[odd].sum()) * RAY_STEP_MM ** 2
    where = ''
    if odd.any():
        i = np.flatnonzero(odd)[np.argmax((hi - lo)[odd])]
        where = _xyz([*xy[ray[i]], (lo[i] + hi[i]) / 2])
    out.append(Result('overlap', 'watertight', PASS if doubled <= OVERLAP_MM3 else FAIL, doubled, OVERLAP_MM3, 'mm3',
                      'one closed shell per cast part (engine_defaults.yaml)', where,
                      '' if doubled <= OVERLAP_MM3 else 'shells overlap or are inside out: the metal must be one union'))
    return out


def _bodies(sh: Shells, expected: Expected) -> Result:
    if expected.bodies is None:
        return not_measured('bodies', 'watertight', f'nobody declared how many cast solids this {expected.category} has '
                            f'(the file holds {sh.bodies})')
    ok = sh.bodies == expected.bodies
    order = np.argsort(-sh.volume)[:sh.bodies]
    loose = [f'{sh.volume[i]:.3f} mm3 at {_xyz(sh.centre[i])}' for i in order[expected.bodies:]]
    return Result('bodies', 'watertight', PASS if ok else FAIL, sh.bodies, expected.bodies, '',
                  f'the order: {expected.category}', '; '.join(loose[:4]),
                  '' if ok else 'loose parts in the file' if loose else 'parts are missing or fused together')


def _voids(sh: Shells, expected: Expected) -> Result:
    limit, _ = CA.proven_max('print.cavity_mm3', 1e-3)
    left = sorted(expected.declared_voids_mm3)
    bad = []
    for i in np.flatnonzero(sh.volume < -limit):
        hit = next((d for d in left if abs(d + sh.volume[i]) <= max(0.05 * d, limit)), None)
        if hit is None:
            bad.append(i)
        else:
            left.remove(hit)
    worst = float(-sh.volume[bad].min()) if bad else 0.0
    return Result('voids', 'watertight', FAIL if bad else PASS, worst, limit, 'mm3',
                  'castability_proven.json print.cavity_mm3',
                  '; '.join(f'{-sh.volume[i]:.3f} mm3 at {_xyz(sh.centre[i])}' for i in bad[:4]),
                  'sealed hollow: resin or support wax stays trapped in it' if bad else '',
                  tuple(f'sealed hollow of {-sh.volume[i]:.3f} mm3 at {_xyz(sh.centre[i])}' for i in bad))


def _depth(air: np.ndarray, p: float) -> np.ndarray:
    """distance_transform_edt(air, sampling=p), its own sums done slab by slab: it holds 5 GB for 90 million cells, this 2."""
    to = distance_transform_edt(air, sampling=p, return_distances=False, return_indices=True)
    out = np.empty(air.shape)
    for a in range(0, air.shape[0], NEAR_SLAB):
        part = to[:, a:a + NEAR_SLAB]
        away = part - np.indices(part.shape[1:], dtype=part.dtype)
        away[0] -= a
        out[a:a + NEAR_SLAB] = np.sqrt(np.add.reduce((away.astype(np.float64) * p) ** 2, axis=0))
    return out


def _near(there: np.ndarray, p: float, reach: float) -> np.ndarray:
    """The cells nearer than `reach` to a cell of `there`. Slab by slab, each with its margin: the same answer as over the whole
    grid, which for 90 million cells took 2 GB at a time."""
    out, margin = np.zeros(there.shape, bool), int(np.ceil(reach / p)) + 1
    for a in range(0, there.shape[0], NEAR_SLAB):
        b, start = a + NEAR_SLAB, max(0, a - margin)
        slab = there[start:b + margin]
        if slab.any():                                              # without one, the distances mean nothing
            out[a:b] = (distance_transform_edt(~slab, sampling=p) < reach)[a - start:b - start]
    return out


def _openings(fits, edt, c: int, p: float, probe: float, necks) -> tuple[float, list[float]]:
    """(the room in pocket c, mm3; the width of each way from it to the outer air, mm): `necks` is the air neither side's
    probe sweeps, labelled, with each neck's box and the necks that reach the outer air (over the whole grid: a way
    out may run through any thickness of metal)."""
    lab, boxes, outer = necks
    pad = int(np.ceil(probe / p)) + 4
    box = tuple(slice(max(0, b.start - pad), b.stop + pad) for b in find_objects((fits == c).astype(np.int8))[0])
    room = distance_transform_edt(fits[box] != c, sampling=p) < probe
    near = binary_dilation(room, iterations=2)
    ways = np.intersect1d(np.unique(lab[box][near]), outer)
    wide = [float(2 * edt[boxes[i - 1]][lab[boxes[i - 1]] == i].max()) for i in ways[ways > 0]]
    return float(room.sum()) * p ** 3, [w for w in wide if w >= DRAIN_SLIT_MM]


def outer_shells(metal: trimesh.Trimesh) -> list[trimesh.Trimesh]:
    """Each outer shell of the file with the voids sealed inside it."""
    k = _shell_of_face(metal)
    parts = [metal.submesh([np.flatnonzero(k == i)], append=True) for i in range(int(k.max()) + 1)]
    outer = sorted((p for p in parts if p.volume > 0), key=lambda p: p.volume)
    held = [[p] for p in outer]
    for void in (p for p in parts if p.volume <= 0):
        at = void.vertices[0]
        for p, group in zip(outer, held):                       # the smallest shell round it: an odd count of walls out
            if np.all(p.bounds[0] <= at) and np.all(at <= p.bounds[1]) and \
                    len(E._manifold(p).ray_cast(at, at + np.array([0.577, 0.5771, 0.5774]) * 1e3)) % 2:
                group.append(void)
                break
    return [trimesh.util.concatenate(g) if len(g) > 1 else g[0] for g in held]


def check_drain(metal: trimesh.Trimesh, expected: Expected | None = None) -> Result:
    """Castings poured apart are each read by themselves: one lying beside another shuts none of its holes. Apart are
    the declared castings, and a swivel's bezel. Several bodies are not enough: links and hinges cast in place have
    their holes beside each other in the wax too, so without that word the file is read as it lies."""
    parts = list(expected.castings) if expected else []
    if not parts and expected and expected.swivel:
        parts = outer_shells(metal)
    if not parts:
        return _drain(metal)
    found = [_drain(part) for part in parts]
    worst = max(found, key=lambda r: (r.status == FAIL, r.status == WARN, r.value or 0))
    return replace(worst, places=tuple(said for r in found for said in r.places))


def _drain(metal: trimesh.Trimesh) -> Result:
    """Air a DRAIN_HOLE_MM probe fits in and cannot leave: a hollow drained too small for investment (or a print's resin) to get
    out. Read on a grid, the metal by rays. A fully sealed hollow is `voids`' too."""
    p, probe = DRAIN_PITCH_MM, DRAIN_HOLE_MM / 2
    cross, xy = MR.lattice(np.asarray(metal.triangles), p)
    ray, lo, hi = cross.runs()
    nx = len(np.unique(xy[:, 0]))
    z0 = float(metal.bounds[0, 2]) - p / 2
    nz = int(np.ceil(metal.extents[2] / p)) + 2
    ends = np.zeros((len(xy), nz + 1), np.int16)
    np.add.at(ends, (ray, np.clip(np.ceil((lo - z0) / p).astype(int), 0, nz)), 1)
    np.add.at(ends, (ray, np.clip(np.floor((hi - z0) / p).astype(int) + 1, 0, nz)), -1)
    solid = np.cumsum(ends[:, :nz], axis=1, dtype=np.int16) > 0
    margin = int(np.ceil(probe / p)) + 1
    air = np.pad(~solid.reshape(nx, -1, nz), margin, constant_values=True)
    edt = _depth(air, p)
    fits, n = label(edt >= probe)                                       # where the probe's centre can be
    count = np.bincount(fits.ravel(), minlength=n + 1)
    count[[0, fits[0, 0, 0]]] = 0                                       # metal, and the air outside
    source = 'casting_rules.csv cast.hollow.escape'
    held, noted, necks = [], [], None

    @functools.cache
    def outer(d):               # where a probe of diameter d can travel from the corner, which is the outer air
        ways = label(edt >= d / 2)[0]
        return ways == ways[0, 0, 0]

    def gets_out(c, d):
        return bool(outer(d)[fits == c].any())

    for c in np.flatnonzero(count):
        if gets_out(c, DRAIN_PASS_MM):
            continue
        if necks is None:
            lab = label(air & ~_near(fits != 0, p, probe), np.ones((3, 3, 3)))[0]
            out = binary_dilation(_near(fits == fits[0, 0, 0], p, probe), iterations=2)
            necks = lab, find_objects(lab), np.unique(lab[out])
        room, wide = _openings(fits, edt, c, p, probe, necks)
        if room <= DRAIN_POCKET_MM3:                                    # no bigger than the probe: no hollow
            continue
        area = sum(np.pi * w * w / 4 for w in wide)
        many = len(wide) >= 3 and area >= 2 * np.pi * probe ** 2        # as open as the two holes the rule asks for
        washes = many or gets_out(c, DRAIN_DESIGNER_MM)
        (noted if washes else held).append((float(count[c]) * p ** 3, c, len(wide), area))
    if not held and not noted:
        return Result('hollow.drain', 'watertight', PASS, 0.0, 0.0, 'mm3', source)
    def middle(c) -> str:
        at = np.argwhere(fits == c).mean(0) - margin
        return _xyz([*(xy[0] + at[:2] * p), z0 + at[2] * p])

    value, worst, ways, area = max(held or noted)
    where = middle(worst)
    said = (f'a hollow with no {DRAIN_HOLE_MM:g} mm way out: investment, and resin from a resin print, stay in it' if held else
            f'no {DRAIN_HOLE_MM:g} mm way out ({ways} openings, {area:.0f} mm2 together): caster, check that it washes out')
    return Result('hollow.drain', 'watertight', FAIL if held else WARN, value, 0.0, 'mm3', source, where, said,
                  tuple(f'a shut-in hollow of {v:.2f} mm3 at {middle(c)}' for v, c, *_ in sorted(held, reverse=True)))


def check_closed(topo: dict) -> Result:
    """The written STL's topology (export.stl_topology); the number of bodies is judged by `bodies`."""
    why = E.stl_ok(topo, E.STL_INTEGRITY | {'bodies': topo['bodies']})
    return Result('stl.closed', 'watertight', FAIL if why else PASS, topo['nonmanifold'] + topo['boundary'], 0,
                  'bad edges', 'export.STL_INTEGRITY', '', '; '.join(why))


# ---------------------------------------------------------------- the finger hole and the band

@dataclass
class Band:
    """The band as rays from the finger axis see it: thickness[angle, width position], 0 where there is no metal."""
    id_mm: float
    centre: np.ndarray      # x, z of the finger hole
    theta: np.ndarray
    thickness: np.ndarray
    y: np.ndarray
    start: np.ndarray | None = None     # where the metal begins at each angle, when that is not the hole's own wall

    @property
    def per_angle(self) -> np.ndarray:
        return self.thickness.max(1)

    @property
    def width(self) -> np.ndarray:
        """The extent along the finger of the metal at least half as deep as the band. A claw leg or post running
        far deeper than the band must not raise that bar, or the width read is the leg's (H6: 0.3 mm), so the depth
        is the angle's own, never more than the band's usual (median) depth."""
        solid = self.per_angle[self.per_angle > 0]
        usual = float(np.median(solid)) if len(solid) else 0.0
        half = 0.5 * np.minimum(self.per_angle, usual)[:, None]
        return ((self.thickness >= half) & (self.thickness > 0)).sum(1) * RAY_STEP_MM

    @property
    def solid(self) -> bool:
        """Solid shank, or openwork: castability's rule on the bottom 60 degrees."""
        bottom = self.thickness[_off(self.theta, -math.pi / 2) <= math.radians(30)] > 0
        used = bottom.any(0)
        return bool(used.any()) and bottom[:, np.flatnonzero(used)[0]:np.flatnonzero(used)[-1] + 1].mean() >= SOLID_COVER

    def at(self, i) -> str:
        r = (self.id_mm / 2 if self.start is None else self.start[i]) + 0.5 * self.per_angle[i]
        c, s = math.cos(self.theta[i]), math.sin(self.theta[i])
        row = self.thickness[i]
        y = float(self.y[row.argmax()]) if row.any() else 0.0
        return (f'{math.degrees(_off(self.theta[i], math.pi / 2)):.0f} deg from the head, '
                f'{_xyz([self.centre[0] + r * c, y, self.centre[1] + r * s])}')


def _off(theta, ref):
    return np.abs((theta - ref + math.pi) % (2 * math.pi) - math.pi)


def _inner_wall(grid: MR.RadialGrid) -> np.ndarray:
    """The nearest metal at each angle over the full width, as x, z points."""
    ray, start, _ = grid.crossings.runs()
    r = np.full(len(grid.theta), np.inf)
    np.minimum.at(r, ray // len(grid.y), start)
    ok = np.isfinite(r)
    return np.column_stack([r * np.cos(grid.theta), r * np.sin(grid.theta)])[ok]


def measure_band(metal: trimesh.Trimesh, start=(0.0, 0.0)) -> Band | None:
    """The finger hole round `start` (x, z) and its band. None when there is no finger hole on the +Y axis there."""
    tri = np.asarray(metal.triangles, float)
    centre = np.asarray(start, float)
    for deg in (2.0, RAY_DEG):      # find the hole's middle, then measure from there
        grid = MR.radial(tri - [centre[0], 0.0, centre[1]], math.radians(deg), RAY_STEP_MM)
        wall = _inner_wall(grid)
        if len(wall) < 3 or np.hypot(*wall.T).min() <= 0:
            return None
        hole = S._mic_2d(wall, start=np.zeros(2))
        if hole is None:
            return None
        if deg != RAY_DEG:
            centre = centre + np.asarray(hole[0], float)
    ray, start, end = grid.crossings.runs()
    near = start <= hole[1] + BAND_REACH_MM
    t = np.zeros(grid.shape)
    np.maximum.at(t, (ray[near] // len(grid.y), ray[near] % len(grid.y)), (end - start)[near])
    return Band(2 * float(hole[1]), centre + hole[0], grid.theta, t, grid.y)


def finger_holes(metal: trimesh.Trimesh) -> list[np.ndarray]:
    """The middle (x, z) of every finger-sized hole through the metal's section at y = 0, from -X to +X."""
    man = E._manifold(metal)
    if man.status() != E.manifold3d.Error.NoError:
        return []
    out = []
    for loop in man.rotate([90.0, 0.0, 0.0]).slice(0.0).to_polygons():  # turned: x stays, y becomes -z
        p = np.asarray(loop, float) * [1.0, -1.0]
        area = 0.5 * np.sum(p[:, 0] * np.roll(p[:, 1], -1) - p[:, 1] * np.roll(p[:, 0], -1))
        if area > 0 and len(p) >= 3:            # mirrored by the turn: a hole's loop runs counter-clockwise here
            hole = S._mic_2d(p, start=p.mean(0))
            if hole is not None and 2 * hole[1] >= S.RING_ID_RANGE[0]:
                out.append(np.asarray(hole[0], float))
    return sorted(out, key=lambda c: c[0])


def check_two_fingers(metal: trimesh.Trimesh, expected: Expected) -> list[Result]:
    """A two-finger ring: exactly two finger holes, each at its ordered size with its own band round it."""
    if expected.inner_diameter_mm is None:
        return [not_measured('ring.size', 'ring_id', 'the order has no inner diameter for the first finger')]
    holes = finger_holes(metal)
    count = Result('ring.holes', 'ring_id', PASS if len(holes) == 2 else FAIL, len(holes), 2, 'finger holes',
                   'the order: a two-finger ring')
    if len(holes) != 2:
        return [count]
    out = [count]
    for hole, target, tag in zip(holes, (expected.inner_diameter_mm, expected.second_diameter_mm), ('', '.finger2')):
        band = measure_band(metal, hole)
        if band is None:
            out.append(not_measured('ring.size' + tag, 'ring_id', f'no finger hole at x = {hole[0]:.2f}'))
            continue
        for r in [_ring_size(band, replace(expected, inner_diameter_mm=target)), *_band_section(band, expected)]:
            out.append(replace(r, name=r.name + tag))
    return out


WORN_WALL_MM = 0.5          # casting_rules.csv cast.wall.abs_min: a worn wall under it is said, and has to be declared
WALL_EDGE_MM = 0.5          # the sides of a band run out to nothing on every rounded profile: not read as a wall
WALL_AREA_MM2 = 1.0         # our measuring floor: less of it in one place is an edge or a groove, not a wall
WALL_TOL_MM = 0.02          # the rays are exact on the file; this is its tessellation


def _across(skin: np.ndarray) -> np.ndarray:
    """A thickness as it holds across the rays beside it: the middle of 3 x 3, round the finger on axis 0. A ray that
    clips a rounded window edge reads a sliver its neighbours do not; a wall that wide or wider keeps its figure."""
    return median_filter(np.pad(skin, ((1, 1), (0, 0)), 'wrap'), 3, mode='nearest')[1:-1]


# A gap between two runs of a ray is the inside of a hollow only where, seen from it, nearly everything round is metal.
OPEN_SKY = 0.12             # our judgement from planted shapes and rg173, no source (the figures: _lips)
GAP_REACH_MM = 12.0         # past this a way out of a gap counts as open; hits are looked for in half-millimetre steps


def _gaps(cells: np.ndarray, begin: np.ndarray, end: np.ndarray, shape: tuple) -> np.ndarray:
    """A label per cell: neighbouring cells are one gap where their stretches of air overlap along the rays."""
    at = np.full(shape, -1)
    at.flat[cells] = np.arange(len(cells))
    pairs = []
    for other in (np.roll(at, -1, 0), np.pad(at[:, 1:], ((0, 0), (0, 1)), constant_values=-1)):
        i, j = at[(at >= 0) & (other >= 0)], other[(at >= 0) & (other >= 0)]
        meet = np.minimum(end[i], end[j]) > np.maximum(begin[i], begin[j])
        pairs.append(np.stack([i[meet], j[meet]]))
    i, j = np.concatenate(pairs, 1)
    joined = coo_matrix((np.ones(len(i)), (i, j)), shape=(len(cells), len(cells)))
    return connected_components(joined, directed=False)[1]


def _lips(man, points: np.ndarray, cells: np.ndarray, patches: np.ndarray) -> np.ndarray:
    """The cells (flat indices; `points`, the middle of each one's gap; `patches`, `_gaps`' labels) whose gap is open
    to the outside: judged by the typical place of each connected gap, so a drain hole or a light opening does not open
    the cavity round it.
    OPEN_SKY: of the sky, the typical place of a gap sees 0.00 in a shell with a drain, 0.00 to 0.03 beside windows in
    its side, 0.07 between a gallery's thin bars, 0.16 to 0.31 in a groove 1.2 mm wide and 2 to 0.75 mm deep, and 0.41
    under rg173's disc lip. A deeper or narrower groove than these still counts as a hollow: the safe side."""
    open_ = np.zeros(len(cells), bool)
    rng = np.random.default_rng(0)
    for k in np.unique(patches):
        of = patches == k
        some = rng.permutation(np.flatnonzero(of))[:40]
        open_[of] = np.median([_sky(man, points[i], 100, reach=GAP_REACH_MM) for i in some]) >= OPEN_SKY
    return cells[open_]


CORNER_NEAR_MM, CORNER_AREA_MM2 = 0.25, 0.25     # how far from the thin run faces are looked for; a real patch of
# WALL_AREA_MM2 has two faces that large, a clipped corner has none


def _ray_points(band, grid, cells: np.ndarray, begin: np.ndarray, end: np.ndarray) -> np.ndarray:
    """The two ends and the middle of one run per cell (flat indices of the radial grid)."""
    theta, y = grid.theta[cells // grid.shape[1]], grid.y[cells % grid.shape[1]]
    return np.concatenate([np.column_stack([band.centre[0] + r * np.cos(theta), y, band.centre[1] + r * np.sin(theta)])
                           for r in (begin, (begin + end) / 2, end)])


def _two_faced(surface, points: np.ndarray, floor: float) -> bool:
    """Whether the surface by `points` has metal under `floor` straight behind it (`check_hollow_walls`' reading: along
    the normal, to a face turned the other way): the radial ray's thin reading is a wall there and no clipped corner."""
    man, P, N, each = surface
    near = cKDTree(P).query_ball_point(points, CORNER_NEAR_MM)
    near = np.unique(np.fromiter(itertools.chain.from_iterable(near), np.int64))
    n = 0
    for i in near:
        hit = _first(man, P[i] - 1e-4 * N[i], P[i] - (floor + 0.05) * N[i])
        if hit is not None and np.dot(hit.normal, N[i]) < -0.7 and np.linalg.norm(np.asarray(hit.position) - P[i]) < floor:
            n += 1
            if n * each >= CORNER_AREA_MM2:
                return True
    return False


def check_wall(metal: trimesh.Trimesh, expected: Expected, stones: list | None = None) -> Result:
    """A ring's skin over the finger and outside, read by radial rays: thin only where the builder declares it, and then
    no thinner, at its thinnest and typically. Undeclared it is refused, but under a stone's seat only below the
    designers' thinnest there (HANDOVER 8 "Metal"). A wall that leans to the ray reads thick by 1/cos."""
    name, source, want = 'wall.declared', 'casting_rules.csv cast.wall.abs_min; the order', expected.wall_mm
    band = measure_band(metal)
    if band is None:
        return not_measured(name, 'castability', 'no finger hole on the +Y axis')
    grid = MR.radial(np.asarray(metal.triangles) - [band.centre[0], 0.0, band.centre[1]],
                     math.radians(RAY_DEG), RAY_STEP_MM)
    ray, start, end = grid.crossings.runs()
    order = np.lexsort((start, ray))
    ray, start, end = ray[order], start[order], end[order]
    cell, at = np.unique(ray, return_index=True)
    last = np.r_[at[1:], len(ray)] - 1
    skin, radius = np.full(grid.shape, np.inf), np.zeros(grid.shape)
    for i in (at, last):                        # the run over the finger, then the outermost: the thinner of the two
        t = end[i] - start[i]
        thinner = t < skin.flat[cell]
        skin.flat[cell[thinner]] = t[thinner]
        radius.flat[cell[thinner]] = (start[i] + end[i])[thinner] / 2
    hollow = np.zeros(grid.shape, bool)
    hollow.flat[cell[last > at]] = True
    inside = binary_erosion(np.isfinite(skin), np.ones((1, 2 * round(WALL_EDGE_MM / RAY_STEP_MM) + 1), bool))
    floor = max(WORN_WALL_MM, want or 0.0) - WALL_TOL_MM
    # Where the outer run is the thinner and its gap is open to the outside, that run is a lip over a groove, not the
    # skin of a hollow. The run over the finger stays the worn wall whatever lies beyond it.
    a, z = at[last > at], last[last > at]
    outer = (end[z] - start[z]) < (end[a] - start[a])
    a, z, cells = a[outer], z[outer], cell[last > at][outer]
    if (skin.flat[cells] < floor).any():
        mid = (end[z - 1] + start[z]) / 2
        theta, y = grid.theta[cells // grid.shape[1]], grid.y[cells % grid.shape[1]]
        points = np.column_stack([band.centre[0] + mid * np.cos(theta), y, band.centre[1] + mid * np.sin(theta)])
        hollow.flat[_lips(E._manifold(metal), points, cells, _gaps(cells, end[z - 1], start[z], grid.shape))] = False
    found, n = label(inside & (skin < floor))
    cell_mm2 = radius * math.radians(RAY_DEG) * RAY_STEP_MM
    areas = np.bincount(found.ravel(), cell_mm2.ravel())[1:]
    thin = np.isin(found, 1 + np.flatnonzero(areas >= WALL_AREA_MM2))
    if want is not None:            # a ray that clips the corner of solid metal reads a short chord where no wall is
        solid = [k for k in 1 + np.flatnonzero(areas >= WALL_AREA_MM2) if hollow.ravel()[(found == k).ravel()].mean() < 0.5]
        if solid and (surface := _surface(metal)) is not None:
            for k in solid:
                cells = np.flatnonzero((found == k).ravel())
                a, z = (np.searchsorted(ray, cells, side) for side in ('left', 'right'))
                run = np.where((end - start)[a] <= (end - start)[z - 1], a, z - 1)
                if not _two_faced(surface, _ray_points(band, grid, cells, start[run], end[run]), floor):
                    thin &= found != k
    read = thin | (hollow & inside)
    if not read.any():
        said = f'declared {want:g} mm; no thin or hollow wall found' if want else 'no thin worn wall'
        return Result(name, 'castability', PASS, None, want, 'mm', source, reason=said)
    held = _across(skin)
    values = held[read & np.isfinite(held)]
    values = values if len(values) else skin[read]
    thinnest, typical = (float(np.percentile(values, q)) for q in (1, 50))
    said = f'thinnest {thinnest:.2f} mm, typically {typical:.2f} mm over {cell_mm2[read].sum():.0f} mm2'
    # read from the finger and at its 1st percentile: a wall that faces sideways (round a passage) is not in it
    other = CA.thinnest_across(metal.triangles, thinnest - ACROSS_SAYS_MM, stones or ())
    if other:
        said = (f'thinnest {thinnest:.2f} mm from the finger ({other[0]:.2f} mm straight across at '
                f'{np.round(other[1], 1).tolist()}), typically {typical:.2f} mm over {cell_mm2[read].sum():.0f} mm2')
    under = f'; a worn wall under {WORN_WALL_MM} mm' if thinnest < WORN_WALL_MM - WALL_TOL_MM else ''
    if want is None:
        if not thin.any():
            return Result(name, 'castability', PASS, thinnest, None, 'mm', source, reason=f'hollow: {said}')
        theta, y = (x.ravel() for x in np.meshgrid(grid.theta, grid.y, indexing='ij'))
        r = radius.ravel()
        at = np.column_stack([band.centre[0] + r * np.cos(theta), y, band.centre[1] + r * np.sin(theta)])
        refused = None
        sealed = (Shells.of(metal).volume < 0).any()        # a closed hollow is refused by `voids`: one fault, one line
        for k in 1 + np.flatnonzero(areas >= WALL_AREA_MM2):
            patch = (found == k).ravel()
            mm = float(np.median(skin.ravel()[patch]))     # its typical, not its edge: a ray grazes there
            walled = hollow.ravel()[patch].mean() >= 0.5    # a solid side that runs thin is band.thickness's
            if walled and not sealed and mm >= 0.015 and (mm < SEAT_WALL_MM - WALL_TOL_MM or _under_a_seat(at[patch], stones) < 0.5):
                refused = min(refused or (mm, areas[k - 1]), (mm, areas[k - 1]))
        return Result(name, 'castability', FAIL if refused else WARN, thinnest, WORN_WALL_MM, 'mm', source,
                      reason=f'wall {thinnest:.2f} mm found where the design says solid: {said}'
                      + (f'; refused: {refused[0]:.2f} mm over {refused[1]:.1f} mm2' if refused
                         else '; open until the builder declares it'))
    ok = thinnest >= want - WALL_TOL_MM
    return Result(name, 'castability', PASS if ok else FAIL, thinnest, want, 'mm', source,
                  reason=f'declared {want:g} mm; {said}{under}' + ('' if ok else ': thinner than declared'))


def check_band(metal: trimesh.Trimesh, expected: Expected, stones: list | None = None) -> list[Result]:
    """Ring size, and the band's thinnest and narrowest place over the full 360 degrees."""
    if expected.second_diameter_mm is not None:
        return check_two_fingers(metal, expected)
    if expected.swivel:
        return check_swivel(metal, expected)
    band = measure_band(metal)
    if band is None:
        why = 'no finger hole on the +Y axis'
        return [not_measured('ring.size', 'ring_id', why), not_measured('band.thickness', 'castability', why)]
    return [_ring_size(band, expected), *_band_section(band, expected), check_wall(metal, expected, stones)]


ACROSS_SAYS_MM = 0.05       # check_wall says the reading straight across where it is this much thinner
SEAM_DEG = 3.0              # a rounded end seen from the finger runs out to nothing over its last degrees


def swivel_castings(metal: trimesh.Trimesh) -> list:
    """The castings of a swivel ring as solids, the one that reaches lowest (the band, round the foot) first."""
    man = E._manifold(metal)
    if man.status() != E.manifold3d.Error.NoError:
        return []
    return sorted((m for m in man.decompose() if m.volume() > 0), key=lambda m: m.bounding_box()[2])


def _all_round(man, centre, id_mm: float) -> Band:
    """The thickest metal at every angle round the finger, however far out it lies: an oval opening's wall is not at the
    distance of the circle that fits in it."""
    mesh = man.to_mesh()
    tri = np.asarray(mesh.vert_properties, float)[:, :3][np.asarray(mesh.tri_verts)]
    grid = MR.radial(tri - [centre[0], 0.0, centre[1]], math.radians(RAY_DEG), RAY_STEP_MM)
    ray, begin, end = grid.crossings.runs()
    t, start = np.zeros(grid.shape), np.zeros(len(grid.theta))
    angle, depth = ray // len(grid.y), end - begin
    np.maximum.at(t, (angle, ray % len(grid.y)), depth)
    order = np.argsort(depth, kind='stable')
    start[angle[order]] = begin[order]                  # the deepest run is written last
    return Band(id_mm, np.asarray(centre, float), grid.theta, t, grid.y, start)


def _ending(there: np.ndarray) -> np.ndarray:
    """The angles with metal that lie within SEAM_DEG of one without."""
    n = round(SEAM_DEG / RAY_DEG)
    return there & np.any([np.roll(~there, k) for k in range(-n, n + 1)], axis=0)


def check_swivel(metal: trimesh.Trimesh, expected: Expected) -> list[Result]:
    """A ring whose opening is closed by a bezel of its own casting. Size: the largest circle that passes band and bezel,
    to the same tolerance as a round ring's. Closed: metal of one or the other at every degree. The band is held to the
    shank's limits wherever there is band, also beside the head; the bezel to those of the metal under a head; where one
    of them runs out behind the other (the seam), the stronger of the two counts."""
    parts = swivel_castings(metal)
    count = Result('ring.swivel', 'ring_id', PASS if len(parts) == 2 else FAIL, len(parts), 2, 'castings',
                   'the order: a swivel ring is a band and a bezel', '',
                   '' if len(parts) == 2 else 'its bezel is a casting of its own; a round ring is not declared swivel')
    clash = 'declared swivel and open shank at once' if expected.open_shank else ''
    if len(parts) != 2 or clash:
        return [count, not_measured('ring.size', 'ring_id', clash or 'no band and bezel to measure between'),
                not_measured('band.closed', 'castability', clash or 'no band and bezel to measure')]
    from bench import ring_opening
    centre, id_mm = (0.0, 0.0), 0.0
    try:
        hole = ring_opening.measure(parts)
        if math.hypot(hole.centre[0], hole.centre[2]) >= hole.diameter_mm / 2:
            raise ValueError('no finger hole on the +Y axis')
    except ValueError as e:
        size = not_measured('ring.size', 'ring_id', str(e))
    else:
        centre, id_mm = (hole.centre[0], hole.centre[2]), hole.diameter_mm
        size = _ring_size(Band(id_mm, np.asarray(centre), None, None, None), expected)
    return [count, size, *_swivel_section(*(_all_round(m, centre, id_mm) for m in parts))]


def _swivel_section(band: Band, bezel: Band) -> list[Result]:
    on_band, on_bezel = band.per_angle > 0, bezel.per_angle > 0
    gap = ~on_band & ~on_bezel
    where = ''
    if gap.any():
        where = f'{math.degrees(_off(band.theta[gap][0], math.pi / 2)):.0f} deg from the head'
    out = [Result('band.closed', 'castability', FAIL if gap.any() else PASS, float(gap.mean() * 360), 0.0, 'deg',
                  'the order: band and bezel close the opening', where,
                  'neither band nor bezel there' if gap.any() else '')]
    shank, source = _shank_limits(band.solid)
    under_head = 'CONVENTIONS §2, under the head'
    band_ends, bezel_ends = _ending(on_band) & on_bezel, _ending(on_bezel) & on_band
    for what in ('thickness', 'width'):
        of_band, of_bezel = ((b.per_angle if what == 'thickness' else b.width) for b in (band, bezel))
        for name, body, val, zone, limits, src in (
                (f'band.{what}', band, of_band, on_band & ~band_ends, shank, source),
                (f'bezel.{what}', bezel, of_bezel, on_bezel & ~bezel_ends, HEAD_BAND, under_head),
                (f'bezel.{what}.seam', bezel, np.maximum(of_band, of_bezel), band_ends | bezel_ends, HEAD_BAND, under_head)):
            if zone.any():
                out.append(_thinnest(name, body, val, zone, limits, src))
            elif not name.endswith('.seam'):
                out.append(not_measured(name, 'castability', 'it is nowhere more than a tapering end'))
    return out


def _shank_limits(solid: bool) -> tuple[dict, str]:
    if solid:
        floor, _ = CA.proven_min('thickness.shank_solid', CA.THRESHOLDS['shank']['fail'])
        return {'warn': CA.THRESHOLDS['shank']['warn'], 'fail': floor}, "castability.THRESHOLDS['shank']"
    return RAIL_BAND, 'CONVENTIONS §2, openwork rails'


def _ring_size(band: Band, expected: Expected) -> Result:
    target = expected.inner_diameter_mm
    if target is None:
        return not_measured('ring.size', 'ring_id', 'the order has no inner diameter')
    err = band.id_mm - target
    ok = abs(err) <= ID_TOL_MM
    return Result('ring.size', 'ring_id', PASS if ok else FAIL, band.id_mm, target, 'mm', f'the order, +-{ID_TOL_MM} mm',
                  '', f'inner diameter {err:+.3f} mm off')


def inside_perimeter(metal: trimesh.Trimesh) -> float | None:
    """Around the inside of a bangle: an ellipse fitted to the metal nearest its centre, seen along its width (the
    thinnest principal axis), so a cuff's opening and a hinge do not shorten it. None: not a loop."""
    p = np.asarray(metal.vertices) - metal.bounds.mean(axis=0)
    axes = np.linalg.eigh(np.cov(p.T))[1]  # ascending spread: axes[:, 0] is the width
    q = p @ axes[:, [2, 1]]
    q -= (q.min(axis=0) + q.max(axis=0)) / 2
    radius = np.hypot(q[:, 0], q[:, 1])
    sector = ((np.arctan2(q[:, 1], q[:, 0]) + math.pi) / (2 * math.pi) * BANGLE_SECTORS).astype(int) % BANGLE_SECTORS
    order = np.lexsort((radius, sector))
    inner = q[order[np.unique(sector[order], return_index=True)[1]]]
    if len(inner) < BANGLE_SECTORS / 2:
        return None
    x, y = inner[:, 0], inner[:, 1]
    A, C, D, E_ = np.linalg.lstsq(np.c_[x * x, y * y, x, y], np.ones(len(x)), rcond=None)[0]
    if A <= 0 or C <= 0:
        return None
    k = 1 + D * D / (4 * A) + E_ * E_ / (4 * C)
    return float(BR.ellipse_perimeter(math.sqrt(k / A), math.sqrt(k / C)))


def check_bracelet_size(metal: trimesh.Trimesh, expected: Expected) -> list[Result]:
    """A bangle goes round the ordered hand; a flexible bracelet is the ordered length."""
    name = 'bangle.inside' if expected.bangle else f'{expected.category}.length'
    if expected.length_mm is None:  # ordered by the wrist, or not at all: nothing to hold the metal to
        return [Result(name, 'ring_id', WARN, reason='the order has no length: check the size at the bench')]
    if expected.chain_bought_mm is not None:
        got = float(max(metal.extents))
        err = got - expected.length_mm
        return [Result(name, 'ring_id', PASS if abs(err) <= EARRING_TOL_MM else FAIL, got, expected.length_mm, 'mm',
                       f'the order, +-{EARRING_TOL_MM:g} mm: the cast part; the chain is bought', '', f'{err:+.2f} mm off')]
    got = inside_perimeter(metal) if expected.bangle else expected.built_length_mm
    if got is None and expected.bangle:
        return [not_measured(name, 'ring_id', 'the metal is not a loop')]
    if got is None:  # the mesh path's station piece: its length is the bought chain the bench cuts
        return [Result(name, 'ring_id', WARN, None, expected.length_mm, 'mm', 'the order', '',
                       'no closed loop to measure the length on')]
    err = got - expected.length_mm
    flexible_bracelet = expected.category == 'bracelet' and not expected.bangle
    tol = BRACELET_TOL_MM if flexible_bracelet else LENGTH_TOL_MM
    source = f'the order, +-{tol:.1f} mm' + ('' if expected.bangle else '; measured round the assembly '
                                                    '(bought clasp and chain are not in the files)')
    return [Result(name, 'ring_id', PASS if abs(err) <= tol else FAIL, got, expected.length_mm, 'mm', source,
                   '', f'{err:+.2f} mm off')]


def check_earring_length(metal: trimesh.Trimesh, expected: Expected) -> list[Result]:
    """The cast length of a drop (its height as it hangs, +Y) or the outer diameter of a hoop: the ordered one, else
    what can be worn. The bought ear wire (16-20 mm above a drop) is not in the files and not in the number."""
    kind, name = expected.piece_type or '', 'earring.length'
    limits = next((v for k, v in EARRING_MM.items() if kind.startswith(k)), None)
    if kind and limits is None:     # a stud, climber or cuff has no hanging length
        return []
    sh = Shells.of(metal)
    size = sh.size[sh.volume > 0]
    if expected.worn_mm:        # jointed: measured as the assembly holds the castings together
        size = np.array(expected.worn_mm)
    elif len(size) > 2:   # a jointed drop is laid out flat in its castings: no file shows it hanging
        return [Result(name, 'ring_id', WARN, reason=f'{len(size)} castings laid out flat: measure the assembled length '
                                                     'at the bench')]
    hoop = kind.startswith(('earring.hoop', 'earring.huggie'))
    each = size[:, :2].max(1) if hoop else size[:, 1]
    if expected.length_mm is not None:
        return [_ordered_earring(name, each, expected.length_mm, 0.0 if hoop else EARRING_EYE_MM)]
    got = float(each.max())
    if got > EARRING_MAX_MM:
        return [Result(name, 'ring_id', FAIL, got, EARRING_MAX_MM, 'mm', 'other_sizes.csv earring_drop_jaw', '',
                       'longer than any earring we have a source for')]
    if limits is None:
        return [Result(name, 'ring_id', WARN, got, EARRING_MAX_MM, 'mm', 'other_sizes.csv earring_drop_jaw', '',
                       'the kind of earring was not declared: held to the longest limit only')]
    lo, hi, smallest = limits
    if float(each.min()) < smallest:
        return [Result(name, 'ring_id', FAIL, float(each.min()), smallest, 'mm', 'earring_findings.csv huggie_id_range',
                       '', 'too small to go round an ear lobe')]
    worst = float(each.min()) if each.min() < lo else got
    ok = lo <= worst <= hi
    return [Result(name, 'ring_id', PASS if ok else WARN, worst, hi if worst >= lo else lo, 'mm',
                   'taxonomy.yaml, other_sizes.csv', '', '' if ok else f'outside the usual {lo:g}-{hi:g} mm of {kind}')]


def _ordered_earring(name: str, each: np.ndarray, ordered: float, eye: float) -> Result:
    """Both earrings of the pair against the order; a drop's may be longer by its cast top eye (an ordered size is the
    body's, cad.pendant_size)."""
    over = np.maximum(each - ordered - eye, 0.0) - np.maximum(ordered - each, 0.0)
    i = int(np.argmax(np.abs(over)))
    return Result(name, 'ring_id', PASS if abs(over[i]) <= EARRING_TOL_MM else FAIL, float(each[i]), ordered, 'mm',
                  f'the order, +-{EARRING_TOL_MM} mm' + (f' and up to {eye:.1f} mm of top eye' if eye else ''), '',
                  f'{each[i] - ordered:+.2f} mm off')


def check_pendant_size(metal: trimesh.Trimesh, expected: Expected) -> list[Result]:
    """The largest of the pendant's width and height as worn against the order. An ordered size is the body's
    (cad.pendant_size), so the height may be longer by a cast bail."""
    if expected.length_mm is None:  # the job path has no ordered size; bench.checklist.sign_off refuses that
        return []
    got = float(max(np.ptp(metal.bounds, 0)[:2]))
    bail = 0.0 if expected.category in ('brooch', 'head_ornament') else PENDANT_BAIL_MM      # these cast none
    over = max(got - expected.length_mm - bail, 0.0) - max(expected.length_mm - got, 0.0)
    return [Result(f'{expected.category}.size', 'ring_id', PASS if abs(over) <= EARRING_TOL_MM else FAIL, got, expected.length_mm,
                   'mm', f'the order, +-{EARRING_TOL_MM} mm' + (f' and up to {bail:.1f} mm of cast bail' if bail else ''), '',
                   f'{got - expected.length_mm:+.2f} mm off')]


def _band_section(band: Band, expected: Expected) -> list[Result]:
    t, w = band.per_angle, band.width
    gap = t <= 0
    out = [Result('band.closed', 'castability', PASS if not gap.any() or expected.open_shank else FAIL,
                  float(gap.mean() * 360), 0.0, 'deg', 'the reading: closed shank' if not expected.open_shank
                  else 'the reading: open shank', band.at(int(np.flatnonzero(gap).mean())) if gap.any() else '',
                  'no metal round the finger there' if gap.any() else '')]
    solid = band.solid
    shank, source = _shank_limits(solid)
    head = _off(band.theta, math.pi / 2) <= math.radians(HEAD_HALF_DEG)
    zones = [(~head & ~gap, shank, source, ''),
             (head & ~gap, HEAD_BAND if solid else RAIL_BAND, 'CONVENTIONS §2, under the head', '.head')]
    for name, val in (('band.thickness', t), ('band.width', w)):
        for zone, limits, src, tag in zones:
            if zone.any():
                out.append(_thinnest(name + tag, band, val, zone, limits, src))
    return out


def _thinnest(name, band: Band, val, zone, limits, source) -> Result:
    i = np.flatnonzero(zone)[np.argmin(val[zone])]
    v = float(val[i])
    status = FAIL if v < limits['fail'] - CA_TOL_MM else WARN if v < limits['warn'] - CA_TOL_MM else PASS
    under = int((val[zone] < limits['warn'] - CA_TOL_MM).sum() * RAY_DEG)
    return Result(name, 'castability', status, v, limits['fail'] if status == FAIL else limits['warn'], 'mm', source,
                  band.at(i), '' if status == PASS else f'under {limits["warn"]} mm over {under} deg of the band')


CA_TOL_MM = 0.005           # karat.TOL_MM: a wall at the floor is not under it (tessellation)


# ---------------------------------------------------------------- weight

def check_weight(volume_mm3: float, expected: Expected) -> list[Result]:
    out = []
    if not expected.karat or not expected.colour or expected.grams is None:
        missing = [n for n, v in (('karat', expected.karat), ('gold colour', expected.colour),
                                  ('quoted grams', expected.grams)) if not v]
        out.append(not_measured('weight.claim', 'weight', f'no {", ".join(missing)}'))
    else:
        g = W.weight_g(volume_mm3, expected.karat, expected.colour)
        tol = max(CLAIM_G, CLAIM_REL * g)
        ok = abs(g - expected.grams) <= tol
        rho = W.density(expected.karat, expected.colour)
        out.append(Result('weight.claim', 'weight', PASS if ok else FAIL, expected.grams, g, 'g',
                          f'{volume_mm3:.1f} mm3 x {rho} g/cm3 ({expected.karat} {expected.colour}, weight.density)', '',
                          '' if ok else f'the quoted weight is {expected.grams - g:+.2f} g off the file'))
    if expected.volume_mm3:
        rel = volume_mm3 / expected.volume_mm3 - 1
        ok = abs(rel) <= INTENT_REL
        out.append(Result('weight.volume', 'weight', PASS if ok else FAIL, volume_mm3, expected.volume_mm3, 'mm3',
                          f"the builder's intended volume, +-{INTENT_REL:.0%}", '', f'{rel:+.1%}'))
    return out


# ---------------------------------------------------------------- stones

def count_tolerance(n: int) -> int:
    """How far the number of stones may be from the reading: PLAN Phase 2 (10 % up to 20), then stone_count.COUNT_TOL."""
    import stone_count
    return math.floor(0.10 * n) if n <= COUNT_EYE_MAX else math.floor(stone_count.COUNT_TOL * n)


def count_line(built: int, read: int) -> str | None:
    """What is said of a piece whose count is not the reading's but inside its tolerance: a photo cannot always be
    counted, so it is not refused, and it is never silent. None: equal, or outside the tolerance (which refuses)."""
    if built == read or abs(built - read) > count_tolerance(read):
        return None
    return f'{built} stones built, {read} read off the photo'


def check_stones(metal: trimesh.Trimesh, stones: list | None, reading: list[ReadStones] | None) -> list[Result]:
    """The stones placed (export.Stone) against the reading, and each one's seat in the metal."""
    if reading is None:
        return [not_measured('stones.count', 'stone_seats', 'no photo reading to count against')]
    if stones is None:
        return [not_measured('stones.count', 'stone_seats', 'no stone placements delivered')]
    read = sum(g.count for g in reading)
    tol = count_tolerance(read)
    off = len(stones) - read        # within the reader's own error it is a warning, never silent
    status = PASS if off == 0 else WARN if abs(off) <= tol else FAIL
    out = [Result('stones.count', 'stone_seats', status, len(stones), read, 'stones',
                  f'the photo reading, +-{tol}', '', f'{off:+d} stones' if off else '')]
    out += _main_stone(stones, reading)
    if stones:
        out += _seated(metal, stones) + _held(metal, stones)
    return out


def _held(metal, stones) -> list[Result]:
    """Gold over the edge of every stone set in a wall, on the file as written (bench.held)."""
    from bench import held
    failing, remarks = held.problems(metal, stones)
    source = 'bench.held (ours: bare over 90 degrees or held under 60 %)'
    result = lambda status, why: Result('stones.held', 'stone_seats', status, None, None, '', source, '', why)
    if not failing and not remarks:
        walled = sum(held.walled(s) for s in stones)
        return [Result('stones.held', 'stone_seats', PASS, walled, walled, 'stones', source)] if walled else []
    return [result(FAIL, line) for line in failing] + [result(WARN, line) for line in remarks]


def _main_stone(stones, reading) -> list[Result]:
    """Among many small stones the total cannot show that the centre is missing: the reading's centre must stand out
    of the delivered sizes as it does in the photo."""
    centre = [g for g in reading if g.role == 'centre' and g.size]
    others = [g.size for g in reading if g.role != 'centre' and g.size]
    if not centre or not others or not stones:
        return []
    ratio = min(g.size for g in centre) / max(others)
    want = sum(g.count for g in centre)
    if ratio < 1.5 or want >= sum(g.count for g in reading) / 2:
        return []
    width = np.array([min(s.dims) for s in stones])
    big = int((width >= np.median(width) * math.sqrt(ratio)).sum())
    return [Result('stones.main', 'stone_seats', PASS if big >= want else FAIL, big, want, 'stones',
                   f'the photo reading: the centre is {ratio:.1f}x the others', '',
                   '' if big >= want else 'the centre stone is missing or far too small')]


def judge_held_as_set(report: Report, as_set, stones) -> None:
    """For claws cast open (bench.claws): whether the stones are held is read on `as_set`, the metal with the claws
    pushed over, in place of the delivered file's. Every other result stays the file's."""
    report.results = [r for r in report.results if r.name != 'stones.seated'] + _seated(as_set, stones)


def _seated(metal, stones) -> list[Result]:
    from cad import quality as Q
    man = E._manifold(metal)
    if man.status() != E.manifold3d.Error.NoError:
        return [not_measured('stones.seated', 'stone_seats', f'the metal is no closed solid ({man.status()})')]
    rejects = Q.stone_checks(man, stones)['rejects'] + _buried_culets(man, stones)
    if not rejects:
        return [Result('stones.seated', 'stone_seats', PASS, len(stones), len(stones), 'stones', 'cad.quality.STONE')]
    return [Result('stones.seated', 'stone_seats', FAIL, r['value'], r['bar'], r['unit'].strip(), 'cad.quality.STONE',
                   _xyz(r['where']) if isinstance(r['where'], list) else r['where'], r['what']) for r in rejects]


def _buried_culets(man, stones) -> list[dict]:
    import manifold3d as m3d
    from cad import quality as Q
    out = []
    for k, s in enumerate(stones):
        if 'cabochon' in s.shape:   # a flat back rests on its metal
            continue
        d = np.asarray(s.direction, float) / np.linalg.norm(s.direction)
        v = np.asarray(E.gem_mesh(s).vertices)
        tip = v[np.argmin(v @ d)]
        ball = m3d.Manifold.sphere(CULET_R_MM, 12).translate(tip.tolist())
        share = (man ^ ball).volume() / ball.volume()
        if share > 0.5:
            out.append(Q.reject('stones', f'stone {k} ({s.name}) culet buried in metal', tip, round(100 * share), 50, ' %'))
    return out


# ---------------------------------------------------------------- the two files against each other

def check_3dm(metal: trimesh.Trimesh, three: ThreeDM, stones: list | None) -> list[Result]:
    if three.metal is None:
        return [not_measured('3dm.metal', 'watertight', 'no metal on the 3DM\'s Metal layer')]
    a, b = Shells.of(metal), Shells.of(three.metal)
    va, vb = float(a.volume.sum()), float(b.volume.sum())
    rel = abs(vb / va - 1) if va else math.inf
    box = np.abs(np.asarray(metal.bounds) - three.metal.bounds)
    same = 'the STL of the same delivery'
    out = [Result('3dm.volume', 'watertight', PASS if rel <= VOLUME_REL else FAIL, vb, va, 'mm3', same, '',
                  '' if rel <= VOLUME_REL else f'{rel:.2%} apart'),
           Result('3dm.size', 'watertight', PASS if box.max() <= BBOX_MM else FAIL, float(box.max()), BBOX_MM, 'mm', same,
                  '', '' if box.max() <= BBOX_MM else 'the bounding boxes differ'),
           Result('3dm.bodies', 'watertight', PASS if a.bodies == b.bodies else FAIL, b.bodies, a.bodies, '', same)]
    if stones is not None:
        out.append(_gems_match(three.gems, stones))
    return out


def _gems_match(gems, stones) -> Result:
    src = 'the manifest\'s stone_placements'
    if len(gems) != len(stones):
        return Result('stones.files', 'stone_seats', FAIL, len(gems), len(stones), 'gems in the 3DM', src)
    worst, where = 0.0, ''
    for box, s in zip(gems, stones):
        off = float(np.abs(box - E.gem_mesh(s).bounds).max())
        if off > worst:
            worst, where = off, f'{s.name} {_xyz(s.position)}'
    ok = worst <= GEM_BBOX_MM
    return Result('stones.files', 'stone_seats', PASS if ok else FAIL, worst, GEM_BBOX_MM, 'mm', src, '' if ok else where)


# ---------------------------------------------------------------- the gate

# ---------------------------------------------------------------- the skin of a hollow, and holes too narrow to clear

SPACING_MM = 0.1                # one sample per 0.1 x 0.1 mm of surface
SEAT_WALL_MM = 0.24             # HANDOVER 8 "Metal": the designers' thinnest under a stone's seat (0.24 to 0.27)
HOLE_MM = 0.4                   # casting_rules.csv hole.min_stuller; HANDOVER 8: "floor 0.4"
HOLE_DEEP_MM = 0.6              # one and a half widths: shallower, the investment stands on its own mouth
FEATHER_MM, FEATHER_DEG, FEATHER_LONG_MM = 0.1, 25.0, 1.0   # a wedge this thin, this sharp, this long
FEATHER_SPACING_MM, FEATHER_JOIN_MM = 0.05, 0.2      # a strip 0.06 wide still reads as one line
WELL_SEAT_X = 2.25                              # CD-038, a seat's own hole
WELL_READ_MM = 0.03                               # a hole drilled exactly to the limit is not over it
WELL_DEPTH_X, WELL_REACH_MM = 2.0, 1.6       # a blind hole up to 3.2 mm wide
HOLE_SKY = 0.03                       # a crevice between beads or claws sees more of the sky than a well does
BORE_MM, BORE_LONG_MM, BORE_REACH_MM = 0.6, 0.8, 6.0      # the narrowest and shortest bore, the widest looked for
RIM_GAP_MM = 0.3                                          # from a rim to the side of its stone, a claw's room included
HOLLOW_AREA_MM2 = 0.5                                     # the web between two bores is a strip
BLIND_BORE_MM, BLIND_BORE_X = 0.5, 0.5        # a blind hole: this deep, and this share of its width; less is a dimple


def _surface(metal: trimesh.Trimesh):
    """(solid, points, outward normals, mm2 each) over the whole surface, or None where the metal is no solid."""
    man = E._manifold(metal)
    if man.status() != E.manifold3d.Error.NoError:
        return None
    n = int(min(metal.area / SPACING_MM ** 2, 250_000))
    points, face = trimesh.sample.sample_surface(metal, n, seed=0)
    return man, np.asarray(points), np.asarray(metal.face_normals)[face], metal.area / max(n, 1)


def _first(man, a, b):
    hits = man.ray_cast(a, b)
    return hits[0] if hits else None


def _patches(points, normals, keep):
    """Connected patches of the kept samples, one face each (not across a wall)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    if not len(keep):
        return []
    pairs = cKDTree(points[keep]).query_pairs(2.5 * SPACING_MM, output_type='ndarray')
    pairs = pairs[np.einsum('ij,ij->i', normals[keep[pairs[:, 0]]], normals[keep[pairs[:, 1]]]) > 0.7]
    graph = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(keep), len(keep)))
    label = connected_components(graph, directed=False)[1]
    return [keep[label == c] for c in np.unique(label)]


def _around(axis):
    """Two unit vectors that span the plane across `axis`."""
    u = np.cross(axis, (1.0, 0, 0) if abs(axis[0]) < .9 else (0, 1.0, 0))
    u /= np.linalg.norm(u)
    return u, np.cross(axis, u)


def _hits(man, at, d, reach: float = 6) -> bool:
    """Whether metal lies within `reach` mm of `at` along `d`. In short steps: ray_cast looks through the whole box of its
    segment, and a long one takes 100 times as long to answer."""
    return any(man.ray_cast(at + a * d, at + (a + 0.5) * d) for a in np.arange(0, reach, 0.5))


def _sky(man, at, directions: int = 200, side=None, reach: float = 6) -> float:
    """The share of directions (all round, or on `side` of a face) that leave `at` without meeting metal."""
    k = np.arange(directions) + 0.5
    z, w = 1 - 2 * k / directions, k * math.pi * (3 - 5 ** 0.5)
    ways = np.column_stack([np.sqrt(1 - z * z) * np.cos(w), np.sqrt(1 - z * z) * np.sin(w), z])
    if side is not None:
        ways = ways[ways @ side > 0]
    return float(np.mean([not _hits(man, at, d, reach) for d in ways]))


def _closed_round(man, m, n, axis, reach: float = BORE_REACH_MM) -> list | None:
    """The distances to metal from `m` all round `axis`, or None where one of the ways is open."""
    across = np.cross(axis, n)
    out = []
    for w in np.linspace(0, 2 * np.pi, 16, endpoint=False):
        d = np.cos(w) * n + np.sin(w) * across
        for a in np.arange(0, reach, 0.5):
            hits = man.ray_cast(m + a * d, m + (a + 0.5) * d)
            if hits:
                out.append(a + np.linalg.norm(np.asarray(hits[0].position) - (m + a * d)))
                break
        else:
            return None
    return out


def _bore_behind(man, p, n) -> bool:
    """Whether the air a face looks into is a bore or a cavity: its cross-section closed all round, at least BORE_MM
    wide, and closed on for BORE_LONG_MM and most of its own width, or a blind hole (_blind_hole). A flange stands in open air, a crevice between
    beads is narrower, and a field inside a rim is shallower than it is wide."""
    hit = _first(man, p + 1e-4 * n, p + BORE_REACH_MM * n)
    if hit is None:
        return False
    m = (p + np.asarray(hit.position)) / 2
    u, v = _around(n)
    for a in np.linspace(0, np.pi, 8, endpoint=False):
        axis = np.cos(a) * u + np.sin(a) * v
        ring = _closed_round(man, m, n, axis)
        if ring is None or 2 * np.median(ring) < BORE_MM:
            continue
        need, length = max(BORE_LONG_MM, 0.8 * 2 * float(np.median(ring))), 0.0
        for way in (1, -1):
            at = m
            while length < need:
                step = at + 0.2 * way * axis
                if man.ray_cast(at, step) or _closed_round(man, step, n, axis) is None:
                    break
                at, length = step, length + 0.2
        if length >= need - 1e-9 or _blind_hole(man, m, n, axis, 2 * float(np.median(ring))):
            return True
    return False


def _blind_hole(man, m, n, axis, wide: float) -> bool:
    """Whether the closed air at `m` is a hole with a floor one way along `axis` and its mouth the other, deep enough
    that the metal round it is a ring wall (a post's boss) and no flat dimple."""
    floors, depth = 0, 0.0
    for way in (1, -1):
        at = m
        for _ in range(int(BORE_REACH_MM / 0.05)):
            step = at + 0.05 * way * axis
            hit = _first(man, at, step)
            if hit is not None:
                floors, depth = floors + 1, depth + float(np.linalg.norm(np.asarray(hit.position) - at))
                break
            if _closed_round(man, step, n, axis) is None:
                break
            at, depth = step, depth + 0.05
    return floors == 1 and depth >= max(BLIND_BORE_MM, BLIND_BORE_X * wide) - WELL_READ_MM


def _under_a_seat(points, stones) -> float:
    """The share of the points that lie under a stone, its collet's wall included (WORN_WALL_MM past the outline). The wall
    beside a stone is its collet: a cut stone's place is its girdle, a flat-backed one's its back, so there up to its top."""
    under = np.zeros(len(points), bool)
    for s in stones or ():
        a = np.asarray(s.direction, float) / np.linalg.norm(s.direction)
        v = points - np.asarray(s.position, float)
        h = v @ a
        flat = getattr(s, 'shape', '') == 'cabochon'
        high = max(0.3, s.extra.get('dome_mm', E.CABOCHON_DOME * min(s.dims))) if flat else 0.3
        under |= (np.linalg.norm(v - np.outer(h, a), axis=1) <= max(s.dims) / 2 + WORN_WALL_MM) & (h < high)
    return float(under.mean())


def _beside_a_stone(points, normals, t, stones, gems) -> np.ndarray:
    """Which wall samples are a stone's rim: one of the wall's two faces looks across at the stone, within RIM_GAP_MM."""
    rim = np.zeros(len(points), bool)
    for s, gem in zip(stones or (), gems):
        a = np.asarray(s.direction, float) / np.linalg.norm(s.direction)
        near = np.linalg.norm(points - np.asarray(s.position, float), axis=1) < np.linalg.norm(s.dims) / 2 + 2
        for i in np.flatnonzero(near & ~rim & (np.abs(normals @ a) < 0.7)):         # the floor under a stone is no rim
            n = normals[i]
            rim[i] = any(_first(gem, at, at + RIM_GAP_MM * way) is not None
                         for at, way in ((points[i], n), (points[i] - t[i] * n, -n)))
    return rim


def _seat_lips(man, points, normals, t, stones, karat) -> np.ndarray:
    """Which thin samples are the cast rim of a walled faceted stone, no thinner than that seat's own lip floor
    (bezel_tube_flush.wall_thickness): the seat's record describes that gold and its rule has judged it (bench.held),
    so it is not judged again as the wall of a hollow nobody declared. A lip has open air outside it: where another
    hole stands behind the wall (a window beside the stone's well), it is that hole's wall too and stays judged."""
    from bench import held
    out = np.zeros(len(points), bool)
    for s in stones:
        if not held.walled(s) or getattr(s, 'shape', '') == 'cabochon':     # a flat back's lip stays an open line
            continue
        floor = seat_rules.bezel_walls(float(min(s.dims)), int(str(karat or 18).rstrip('kK')))[1] - WALL_TOL_MM
        a = np.asarray(s.direction, float) / np.linalg.norm(s.direction)
        v = points - np.asarray(s.position, float)
        h = v @ a
        collet = ((np.linalg.norm(v - np.outer(h, a), axis=1) <= max(s.dims) / 2 + WORN_WALL_MM)
                  & (h >= -float(max(s.dims))) & (h <= 0.5 * float(min(s.dims))) & (np.abs(normals @ a) < 0.7))
        mine = np.flatnonzero(collet & (t >= floor))
        if not len(mine):
            continue
        u, w = _around(a)
        sector = (np.degrees(np.arctan2(v[mine] @ w, v[mine] @ u)) % 360 // 30).astype(int)
        radial = v[mine] - np.outer(h[mine], a)
        outward = (normals[mine] * radial).sum(1) > 0            # which of the wall's two faces the sample is on
        for k in np.unique(sector):
            here = np.flatnonzero(sector == k)
            some = here[::max(len(here) // 5, 1)]
            beyond = [(points[i], normals[i]) if o else (points[i] - t[i] * normals[i], -normals[i])
                      for i, o in zip(mine[some], outward[some])]
            if np.mean([_bore_behind(man, p, n) for p, n in beyond]) < 0.5:
                out[mine[here]] = True
    return out


def check_hollow_walls(metal: trimesh.Trimesh, surface, expected: Expected, stones: list | None) -> Result:
    """The wall of a bore or a drained cavity, under WORN_WALL_MM over HOLLOW_AREA_MM2, on any kind of piece. Its builder
    declares it (Order.hollow: what it is; Order.wall_mm: the wall as drawn) and is held to that number. Undeclared it is
    refused; under a stone's seat only where HOLLOW_AREA_MM2 of it is below the designers' thinnest there, else it is an
    open line. A declared hollow is read with the stones in: a pocket open only under its stone is a hollow too. The rim
    beside a stone is not that hollow's wall: it is judged as on a piece that declares nothing. A sealed cavity is
    `voids`' to refuse; a sheet with no bore or cavity behind it is the thickness floors' to judge."""
    name, source = 'wall.hollow', 'HANDOVER.md 8 Metal; casting_rules.csv cast.wall.abs_min'
    if surface is None:
        return not_measured(name, 'castability', 'the metal is not one closed solid')
    man, P, N, each = surface
    declared = expected.wall_mm if expected.wall_mm and (expected.hollow or expected.category == 'ring') else None
    floor = (declared if declared else WORN_WALL_MM) - WALL_TOL_MM
    if (Shells.of(metal).volume < 0).any():
        return Result(name, 'castability', PASS, None, floor, 'mm', source, reason='a sealed hollow: see `voids`')
    t = np.full(len(P), np.inf)
    for i, (p, n) in enumerate(zip(P, N)):
        hit = _first(man, p - 1e-4 * n, p - (floor + 0.05) * n)
        if hit is not None and np.dot(hit.normal, n) < -0.7:        # a web between two bores is round
            t[i] = np.linalg.norm(np.asarray(hit.position) - p)
    thin = np.flatnonzero((t >= 0.015) & (t < floor))
    rim, closed = np.zeros(len(P), bool), man
    if declared and stones and len(thin):
        gems = [E._manifold(E.gem_mesh(s)) for s in stones]
        rim[thin] = _beside_a_stone(P[thin], N[thin], t[thin], stones, gems)
        thin = thin[~rim[thin] | (t[thin] < WORN_WALL_MM - WALL_TOL_MM)]
        closed = E.manifold3d.Manifold.batch_boolean([man, *gems], E.manifold3d.OpType.Add)
    if stones and len(thin):
        thin = thin[~_seat_lips(man, P[thin], N[thin], t[thin], stones, expected.karat)]
    open_line = None
    # a counted stone that was not delivered leaves its seat unknown (`stones.count` refuses that file)
    unplaced = sum(g.count for g in expected.stones or ()) > len(stones or ())
    found = [p for some in (thin[~rim[thin]], thin[rim[thin]]) for p in _patches(P, N, some)]
    failed, places, named = None, [], []      # the thinnest that fails is the result; the others are named beside it
    for mm, patch in sorted(((float(np.median(t[p])), p) for p in found), key=lambda x: x[0]):
        area = len(patch) * each
        held, air = (None, man) if rim[patch[0]] else (declared, closed)
        if area < HOLLOW_AREA_MM2:
            continue
        some = patch[::max(len(patch) // 7, 1)]
        if not any(np.mean([_bore_behind(air, p, n) for p, n in zip(Q, M)]) >= 0.5 for Q, M in
                   ((P[some], N[some]), (P[some] - t[some, None] * N[some], -N[some]))):
            continue
        said = f'{mm:.2f} mm over {area:.1f} mm2'
        thinner = (t[patch] < SEAT_WALL_MM - WALL_TOL_MM).sum() * each      # as much wall as any finding needs
        if held is None and thinner < HOLLOW_AREA_MM2 and (unplaced or _under_a_seat(P[patch], stones) >= 0.5):
            open_line = open_line or Result(name, 'castability', WARN, mm, SEAT_WALL_MM, 'mm', source,
                                            _xyz(P[patch].mean(0)), f'an undeclared wall {said} under a stone seat: '
                                            'open until the builder declares it')
            continue
        middle = P[patch].mean(0)
        if not any(np.linalg.norm(middle - other) <= WORN_WALL_MM for other in named):     # not the wall's other face
            named.append(middle)
            places.append(f'wall {said} at {_xyz(middle)}')
        failed = failed or Result(name, 'castability', FAIL, mm, held or WORN_WALL_MM, 'mm', source, _xyz(P[patch].mean(0)),
                                  f'a wall of a bore or cavity {said} '
                                  + (f'is thinner than the {held:g} mm declared' if held else
                                     'that the builder did not declare'))
    if failed:
        return replace(failed, places=tuple(places))
    return open_line or Result(name, 'castability', PASS, None, declared or WORN_WALL_MM, 'mm', source,
                               reason=f'{expected.hollow or "hollow"} declared {declared:g} mm' if declared else '')


def check_feather_edges(metal: trimesh.Trimesh, surface) -> Result:
    """A wedge that runs out to nothing: faces within FEATHER_DEG of each other, closer than FEATHER_MM, along
    FEATHER_LONG_MM. It does not fill, or breaks off at the polish. A crisp edge is a wider angle and passes. Only our
    own files come here: designers' files carry such edges and are theirs (castability tells their thin walls)."""
    name, source = 'edge.feather', 'judge-3 on met446732; printers.csv printer.heygears.pac10 min wall 0.12 mm'
    if surface is None:
        return not_measured(name, 'castability', 'the metal is not one closed solid')
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    man = surface[0]
    n = int(min(metal.area / FEATHER_SPACING_MM ** 2, 900_000))
    P, face = trimesh.sample.sample_surface(metal, n, seed=0)
    P, N = np.asarray(P), np.asarray(metal.face_normals)[face]
    t = np.full(n, np.inf)
    cos = -math.cos(math.radians(FEATHER_DEG))
    for i, (p, m) in enumerate(zip(P, N)):
        hit = _first(man, p - 1e-4 * m, p - FEATHER_MM * m)
        if hit is not None and np.dot(hit.normal, m) < cos:
            t[i] = np.linalg.norm(np.asarray(hit.position) - p)
    thin = np.flatnonzero((t >= 0.004) & (t < FEATHER_MM))
    worst, places = None, []
    if len(thin):
        pairs = cKDTree(P[thin]).query_pairs(FEATHER_JOIN_MM, output_type='ndarray')
        pairs = pairs[np.einsum('ij,ij->i', N[thin[pairs[:, 0]]], N[thin[pairs[:, 1]]]) > 0.7]      # one face of it
        graph = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(thin), len(thin)))
        label_ = connected_components(graph, directed=False)[1]
        order = np.argsort(label_, kind='stable')
        for patch in np.split(thin[order], np.flatnonzero(np.diff(label_[order])) + 1):
            if len(patch) < 8:
                continue
            off = P[patch] - P[patch].mean(0)
            long = float(np.ptp(off @ np.linalg.svd(off, full_matrices=False)[2][0]))
            if long >= FEATHER_LONG_MM:
                here = (long, float(np.median(t[patch])), P[patch].mean(0))
                places.append(f'feather edge {here[0]:.1f} mm long, {here[1]:.2f} mm thick at {_xyz(here[2])}')
                if worst is None or long > worst[0]:
                    worst = here
    if worst is None:
        return Result(name, 'castability', PASS, None, FEATHER_LONG_MM, 'mm', source)
    long, mm, at = worst
    return Result(name, 'castability', FAIL, long, FEATHER_LONG_MM, 'mm', source, _xyz(at),
                  f'a feather edge {long:.1f} mm long, {mm:.2f} mm thick, at {np.round(at, 2).tolist()}', tuple(places))


def _ring(man, m, axis):
    """The metal round `m` across `axis`: the 12 distances to it, or None where it does not close all round."""
    u, v = _around(axis)
    out = []
    for w in np.linspace(0, 2 * np.pi, 12, endpoint=False):
        d = math.cos(w) * u + math.sin(w) * v
        hit = _first(man, m, m + WELL_REACH_MM * d)
        if hit is None:
            return None
        out.append(float(np.linalg.norm(np.asarray(hit.position) - m)))
    return np.asarray(out)


def check_blind_wells(surface, stones: list | None = None) -> Result:
    """A hole shut at one end and deeper than WELL_DEPTH_X times its width: the investment core in it is held at one
    end only and breaks in the pour. Read from its floor, out along the floor's normal, while metal closes all round.
    A hole open at both ends is held at both and is not read here. The light hole under a stone's seat may go to
    WELL_SEAT_X (CD-038: "designer wins for seat holes; flag depth/dia > 2.25")."""
    name = 'hole.blind_deep'
    source = 'workshop.yaml printed_pattern_minimums (depth at most twice the width); under a seat CD-038 (2.25)'
    if surface is None:
        return not_measured(name, 'castability', 'the metal is not one closed solid')
    man, P, N, _ = surface
    _, first = np.unique((P / 0.1).astype(int), axis=0, return_index=True)
    found: list[tuple[float, float, np.ndarray]] = []
    for p, n in zip(P[first], N[first]):
        low = p + 0.08 * n
        ring = _ring(man, low, n)
        if ring is None:
            continue
        u, v = _around(n)                                 # a sample lands off the axis: move onto it and look again
        w = np.linspace(0, 2 * np.pi, 12, endpoint=False)
        shift = (ring @ np.cos(w)) * u / 6 + (ring @ np.sin(w)) * v / 6
        ring = _ring(man, low + shift, n)
        p, low = p + shift, low + shift
        if ring is None or ring.max() > 1.6 * max(ring.min(), 0.05):        # not a floor in a round hole
            continue
        width = float(np.median(ring + np.roll(ring, 6)))
        if width < 0.25 or any(np.linalg.norm(low - q) < max(w, 0.5) for _, w, q, _ in found):
            continue
        widths, depth = [width], 0.08
        while depth < 12:
            ring = _ring(man, p + (depth + 0.1) * n, n)
            if ring is None or np.median(ring + np.roll(ring, 6)) > 1.6 * np.median(widths):      # the mouth
                break
            depth += 0.1
            widths.append(float(np.median(ring + np.roll(ring, 6))))
        wide = float(np.median(widths))
        shut = depth + 0.1
        for _ in range(4):                                # the mouth lies within the last step: find it to 0.01 mm
            mid = (depth + shut) / 2
            ring = _ring(man, p + mid * n, n)
            if ring is None or np.median(ring + np.roll(ring, 6)) > 1.6 * wide:
                shut = mid
            else:
                depth = mid
        most = WELL_SEAT_X if stones and _under_a_seat(p[None], stones) >= 1 else WELL_DEPTH_X
        if depth < HOLE_DEEP_MM or depth <= most * wide + WELL_READ_MM:
            continue
        mouth = p + (depth + 0.1) * n
        if _first(man, p + 1e-3 * n, mouth) is None and not _hits(man, mouth, n, 40):     # open above, shut below
            found.append((depth / wide, wide, p + depth / 2 * n, most))
    if not found:
        return Result(name, 'castability', PASS, 0, WELL_DEPTH_X, 'x', source)
    ratio, wide, at, most = max(found, key=lambda x: x[0] / x[3])
    holes = []          # one line a hole: a deep one is found from many floor samples, each reading the same middle
    for r, w, q, m in sorted(found, key=lambda x: -x[0] / x[3]):
        if not any(np.linalg.norm(q - other) < max(w, 0.5) for _, _, other in holes):
            holes.append((r, w, q))
    return Result(name, 'castability', FAIL, ratio, most, 'x', source, _xyz(at),
                  f'a blind hole {wide:.2f} mm wide and {ratio * wide:.2f} mm deep at {np.round(at, 2).tolist()}: '
                  'its core breaks in the pour',
                  tuple(f'blind hole {w:.2f} mm wide, {r * w:.2f} mm deep at {_xyz(q)}' for r, w, q in holes))


def check_narrow_holes(surface) -> Result:
    """A straight hole narrower than HOLE_MM and HOLE_DEEP_MM long or more, open at an end: the investment in it breaks
    off. Curved crevices between beads, wires and claws are not holes and are not read here."""
    name, source = 'hole.narrow', 'casting_rules.csv hole.min_stuller; HANDOVER.md 8 Metal (floor 0.4)'
    if surface is None:
        return not_measured(name, 'castability', 'the metal is not one closed solid')
    man, P, N, _ = surface
    _, first = np.unique((P / 0.12).astype(int), axis=0, return_index=True)
    turn = np.linspace(0, 2 * np.pi, 12, endpoint=False)
    mid, along = [], []
    for p, n in zip(P[first], N[first]):
        hit = _first(man, p + 1e-4 * n, p + HOLE_MM * n)
        if hit is None or np.dot(hit.normal, n) > -0.9 or np.linalg.norm(np.asarray(hit.position) - p) < 0.05:
            continue                                        # thinner than that is a seam in the file, not a hole
        m = (p + np.asarray(hit.position)) / 2
        u, v = _around(n)
        for a in np.linspace(0, np.pi, 8, endpoint=False):          # which way the hole might run
            axis = np.cos(a) * u + np.sin(a) * v
            across = np.cross(axis, n)
            if all(man.ray_cast(m, m + HOLE_MM * (np.cos(w) * n + np.sin(w) * across)) for w in turn):
                mid.append(m)
                along.append(axis)
                break
    mid, along = np.asarray(mid).reshape(-1, 3), np.asarray(along).reshape(-1, 3)
    long = []
    if len(mid):
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        from scipy.spatial import cKDTree
        pairs = cKDTree(mid).query_pairs(0.3, output_type='ndarray')
        graph = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(mid), len(mid)))
        label = connected_components(graph, directed=False)[1]
        for c in np.unique(label):
            at, ways = mid[label == c], along[label == c]
            _, sizes, frame = np.linalg.svd(ways, full_matrices=False)
            axis = frame[0]
            if sizes[0] ** 2 / len(ways) < 0.9:             # curved: a crevice, not a drilled hole
                continue
            span = float(np.ptp((at - at.mean(0)) @ axis))
            some = at[::max(len(at) // 9, 1)]
            shut = [np.mean([_hits(man, m, way * axis, 40) for m in some]) > 0.5 for way in (1, -1)]
            if span >= HOLE_DEEP_MM and not all(shut) and np.median([_sky(man, m) for m in some]) <= HOLE_SKY:
                long.append((span, at.mean(0)))
    if not long:
        return Result(name, 'castability', PASS, 0, 0, '', source)
    span, at = max(long, key=lambda x: x[0])
    return Result(name, 'castability', FAIL, len(long), 0, '', source, _xyz(at),
                  f'{len(long)} holes under {HOLE_MM} mm wide, the longest {span:.1f} mm: the investment will not stay',
                  tuple(f'hole under {HOLE_MM} mm wide, {s:.1f} mm long at {_xyz(q)}' for s, q in long))


def check_mesh(metal: trimesh.Trimesh, expected: Expected, stones: list | None) -> list[Result]:
    """Every measurement that needs the metal and the stones only (a builder's own metal before export)."""
    out = check_bodies(metal, expected)
    if expected.category is None:
        out.append(not_measured('ring.size', 'ring_id', 'the kind of piece is unknown'))
    elif expected.category == 'ring':
        out += check_band(metal, expected, stones)
    elif expected.category in ('bracelet', 'necklace'):
        out += check_bracelet_size(metal, expected)
    elif expected.category == 'earring':
        out += check_earring_length(metal, expected)
    elif expected.category in ('pendant', 'brooch', 'head_ornament'):
        out += check_pendant_size(metal, expected)
    out += check_weight(float(Shells.of(metal).volume.sum()), expected)
    surface = _surface(metal)
    out.append(check_hollow_walls(metal, surface, expected, stones))
    out.append(check_feather_edges(metal, surface))
    out.append(check_blind_wells(surface, stones))
    out.append(check_narrow_holes(surface))
    return out + check_stones(metal, stones, expected.stones)


def placements(manifest: dict | None) -> list | None:
    """The delivered stones (export.Stone) of a manifest, or None when it lists none at all."""
    rows = (manifest or {}).get('stone_placements')
    if rows is None:
        return None
    return [E.Stone(r['shape'], tuple(r['size_mm']), tuple(r['position']), tuple(r['direction']), r['setting'],
                    r['x_axis'] and tuple(r['x_axis']), r['material'],
                    {k: r[k] for k in E.CARRIED if k in r}) for r in rows]


def pdf_text(path) -> str:
    """The words of a PDF written by export.spec_sheet (reportlab: ASCII85 + Flate streams of `(words) Tj`)."""
    out = []
    for raw in re.findall(rb'stream\r?\n(.*?)endstream', Path(path).read_bytes(), re.S):
        try:
            page = zlib.decompress(base64.a85decode(raw.strip().removesuffix(b'~>')))
        except (ValueError, zlib.error):       # an image or a font: no text in it
            continue
        out += [w.decode('latin-1') for w in re.findall(rb'\(((?:\\.|[^\\()])*)\)\s*Tj', page)]
    return ' '.join(out)


def check_casting(manifest: dict | None, spec_pdf, declared: bool | None) -> list[Result]:
    """No delivery of stones cast in place without their casting schedule on the factory's sheet (DOCS-01, CIP-024)."""
    import stone_policy as SP
    bad = lambda why, value=None: [Result('casting.sheet', 'stone_seats', FAIL, value, SP.BURNOUT_CAP_C, 'C',
                                          'stone_policy.BURNOUT_CAP_C', '', why)]
    rows = (manifest or {}).get('stone_placements') or []
    marked = any(r.get('cast_in_place') for r in rows)
    if declared is not None and declared != marked:
        return bad(f'the job {"casts" if declared else "does not cast"} stones in place, the manifest '
                   f'{"marks some" if marked else "marks none"} so')
    if not marked:
        return []
    block = manifest.get('casting')
    if not block:
        return bad('stones are cast in place and the manifest has no casting schedule')
    if not block['burnout_max_c'] <= SP.BURNOUT_CAP_C:
        return bad('the burnout limit is too hot for the stones', block['burnout_max_c'])
    if not spec_pdf or not Path(spec_pdf).exists():
        return [not_measured('casting.sheet', 'stone_seats', 'no spec sheet PDF delivered')]
    text = pdf_text(spec_pdf)
    missing = [w for w in (FN.TITLE, f"Burnout max {block['burnout_max_c']}") if w not in text]
    if missing:
        return bad(f'the spec sheet PDF does not say {missing}')
    return [Result('casting.sheet', 'stone_seats', PASS, block['burnout_max_c'], SP.BURNOUT_CAP_C, 'C',
                   'stone_policy.BURNOUT_CAP_C')]


def check_files(stl, threedm, expected: Expected, *, manifest=None, spec_pdf=None) -> Report:
    """The gate on the files on disk. A file that is missing or does not open is a failed result, not an exception."""
    t0 = time.time()
    out, files = [], {'stl': stl and Path(stl).name, '3dm': threedm and Path(threedm).name}
    if not stl or not Path(stl).exists():
        return Report([not_measured('stl.closed', 'watertight', 'no STL delivered')], time.time() - t0, files)
    welded = read_stl(stl)                                      # read and welded once, for its topology and its shape
    out.append(check_closed(E.welded_topology(welded)))
    metal = _true_size(welded, expected.scale)
    man = json.loads(Path(manifest).read_text()) if manifest and Path(manifest).exists() else None
    stones = placements(man)
    out += check_mesh(metal, expected, stones) + check_casting(man, spec_pdf, expected.cast_in_place)
    if not threedm or not Path(threedm).exists():
        out.append(not_measured('3dm.metal', 'watertight', 'no 3DM delivered'))
    else:
        out += check_3dm(metal, read_3dm(threedm), stones)
    return Report(out, time.time() - t0, files)
