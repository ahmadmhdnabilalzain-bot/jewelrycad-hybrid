"""Multi-part, articulated and paired pieces (issue #68): tassels, drops, links, earring pairs, hinged parts.

JOINTS THAT HOLD (briefs 03-06: bracelets, pendants, earrings, necklaces)
    Use `import joints` (engine/joints/). It does not import this module or bracelet.py, so anyone may import it.

        j = joints.hinge(length=9.0, karat=18)      # built closed, in the joint's own frame
        j = j.placed(matrix_3x4)                    # rigid move onto the piece
        body_a = j.fuse(host_a, "a")                # clears j.keepout["a"], joins the cast half, raises if apart
        body_b = j.fuse(host_b, "b")
        j.body("pin").solid, j.bought               # bought bodies (3DM Findings layer) and spec-sheet lines
        j.clearance, j.motion                       # designed gap (mm); Motion(kind, axis, lo, hi, origin) of b
        joints.verify(j)                            # raises JointError unless free, moving and holding

    Frame: origin = joint centre, side a at -Y, side b at +Y (the pull when worn), +Z = front, X = across.
    Joint fields: kind, bodies (name, solid, side, cast, bought), anchors (point, outward, width, thick: where the
    host must reach), clearance, motion, release (how a clasp opens), keepout, dims, notes (types: joints/base.py).
    Test your finished piece with joints.escape_offset(rest_of_piece, part): None means the part cannot come out.


Tripo returns one rigid blob for whatever the photo shows (analysis/COMPLEX_BENCHMARK.md: CB17's pair came back
fused, its tassels as rigid bars; CB16's drops fused into a row of cups). Designers build these pieces as separate
cast parts joined by findings and ship the cast parts laid out flat (H4/H5/H7, CONVENTIONS §5). This module:

1. **Copies.** `find_copies` finds the copies a photo shows (a pair of earrings) from the object mask;
   `crop_one_copy` crops ONE of them, so a pair costs one Tripo generation; the pair is mirrored after.
2. **Part graph.** `PartGraph` (from `DesignSpec.parts`, or `graph_from_reading` for a recorded reading):
   nodes are the rigid parts (head, link types, drops, bail, post), edges the joints (jump ring, hinge, pin, weld).
3. **Segment the AI mesh.** `split_copies` cuts a fused pair apart at the gap between the copies;
   `keep_sculpted` keeps only the figurative part the graph says is sculpted and drops what Tripo fused onto it
   (rigid tassels, cups where drops hang), because those parts are engineered.
4. **Engineered parts.** `bar_link`, `pave_link`, `drop`, `circle` (Hawaii), each with its eyes; sized from the
   reading's scale anchor.
5. **Assembly.** `assemble` hangs every part under its parent and threads a jump ring (findings.jump_ring) through
   the two eyes with ≥ 0.3 clearance to both (CONVENTIONS §5, castability `clearance`), or welds it.
6. **Layout.** `layout_flat` lays the cast parts out flat for casting as the designer files do (bracelet.layout_flat
   grid); bought findings (jump rings, posts, clips) go to the 3DM Findings layer and the spec sheet. The assembled
   hang is kept for renders and for the clearance check.

Frame (findings.py): the piece hangs along +Y (bail/post up), its face is the XY plane, its front faces +Z.
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage


# --- 1. Copies in the photo --------------------------------------------------------------------------------

COPY_AREA_RATIO = 0.45  # two mask components are copies when the smaller has ≥ 45 % of the larger's area
GAP_SEARCH = (0.3, 0.7)  # a fused pair is cut at the emptiest column within the middle 30–70 % of the mask


def find_copies(mask: np.ndarray, expected: int | None = None) -> dict:
    """The copies a photo shows: {'n', 'boxes': [(x0, y0, x1, y1)], 'method'}. Separate copies are separate mask
    components of similar area; when the reading says ≥ 2 copies but they touch in the photo (one component),
    the mask is cut at its emptiest column near the middle (a pair is photographed side by side)."""
    lab, k = ndimage.label(mask)
    if k == 0:
        return {'n': 0, 'boxes': [], 'method': 'empty'}
    areas = ndimage.sum(mask, lab, range(1, k + 1))
    order = np.argsort(-areas)
    big = [int(i) + 1 for i in order if areas[i] >= COPY_AREA_RATIO * areas[order[0]]]
    if len(big) >= 2:
        boxes = []
        for lb in big:
            ys, xs = np.nonzero(lab == lb)
            boxes.append((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
        # small pieces (a loose drop) go to the copy whose box is nearest
        boxes.sort()
        return {'n': len(boxes), 'boxes': boxes, 'method': 'components'}
    ys, xs = np.nonzero(mask)
    box = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    if (expected or 1) < 2:
        return {'n': 1, 'boxes': [box], 'method': 'single'}
    cols = mask[:, box[0]:box[2]].sum(0).astype(float)
    w = len(cols)
    lo, hi = int(GAP_SEARCH[0] * w), int(GAP_SEARCH[1] * w)
    cut = box[0] + lo + int(np.argmin(ndimage.uniform_filter1d(cols, max(3, w // 50))[lo:hi]))
    boxes = []
    for x0, x1 in ((box[0], cut), (cut, box[2])):
        sub = mask[:, x0:x1]
        yy = np.nonzero(sub.any(1))[0]
        boxes.append((x0, int(yy.min()), x1, int(yy.max()) + 1))
    return {'n': 2, 'boxes': boxes, 'method': 'column_gap', 'cut_x': cut,
            'cut_fill': round(float(cols[cut - box[0]] / max(cols.max(), 1)), 3)}


def crop_one_copy(img, mask: np.ndarray, copies: dict, pad: float = 0.06):
    """Crop the photo (PIL image) to ONE copy, the one with the most object pixels (the most complete view),
    with `pad` × its size of margin. This crop, not the whole photo, goes to Tripo for a pair."""
    best = max(copies['boxes'], key=lambda b: mask[b[1]:b[3], b[0]:b[2]].sum())
    x0, y0, x1, y1 = best
    px, py = int(pad * (x1 - x0)), int(pad * (y1 - y0))
    W, H = img.size
    return img.crop((max(0, x0 - px), max(0, y0 - py), min(W, x1 + px), min(H, y1 + py))), best


# --- 2. Parts and joints -----------------------------------------------------------------------------------

import math  # noqa: E402
import re  # noqa: E402
from dataclasses import dataclass, field  # noqa: E402

import manifold3d as m3d  # noqa: E402

import bracelet as B  # noqa: E402
import findings as F  # noqa: E402
import seats as S  # noqa: E402
from detail_metrics import DELIVER_FACES  # noqa: E402
from export import Stone, _outline  # noqa: E402

CL = F.MIN_CLEARANCE  # 0.3: interlocked parts cast in place (CONVENTIONS §5)
MARGIN = 0.05  # on top of the 0.3 rule: facets of the tessellated rings and eyes
EMBED = 0.3  # an eye overlaps its part by this much (pendant.EMBED)
EYE_WIRE = 0.6  # designer jump-ring wire floor (CONVENTIONS §5 wire 0.6–1.0); eyes are cast round wire
PART_GAP = 2.0  # flat layout: gap between the bounding boxes of the cast parts (designer layouts 1–3)


def joint_sizes(karat: int = 18) -> dict:
    """Jump ring through two in-plane eyes (the ring stands in the YZ plane, threading the upper part's bottom eye
    and the lower part's top eye). The ring wire passes through each eye hole with ≥ 0.3 all round, and the two
    eyes, whose centres are one ring diameter (ID + wire) apart, keep ≥ 0.3 between them:
        eye ID  = ring wire + 2 × (0.3 + margin)
        ring ID = eye ID + 2 × eye wire + 0.3 + margin − ring wire
    Wires are karat-scaled as round parts (findings.karat_value)."""
    wj = F.karat_value(F.RULES["jump_ring_wire"], "round", karat)
    we = F.karat_value(EYE_WIRE, "round", karat)
    ide = round(wj + 2 * (CL + MARGIN), 2)
    idj = round(ide + 2 * we + CL + MARGIN - wj, 2)
    notes = []
    if idj > F.RULES["jump_ring_id_range"][1]:
        notes.append(f"jump ring ID {idj} above the designer 2.1: two in-plane eyes need it for the 0.3 rule")
    return {"ring_wire": wj, "ring_id": idj, "ring_od": round(idj + 2 * wj, 2), "eye_wire": we, "eye_id": ide,
            "eye_od": round(ide + 2 * we, 2), "pitch": round(idj + wj, 3), "notes": notes}


def ring_solid(inner_d: float, wire: float, axis: str = "Z", seg: int = 64, wire_seg: int = 24) -> m3d.Manifold:
    """Round-wire ring (findings.torus geometry) as a manifold3d revolve, 64 × 24 segments: chord error ≈ 0.002 mm,
    far below the 0.05 clearance margin, and ~50× fewer triangles than the CadQuery tessellation, so min_gap stays
    fast. Axis 'Z' lies in the face plane; 'X' stands in the YZ plane (a jump ring across two eyes)."""
    R, r = inner_d / 2 + wire / 2, wire / 2
    t = m3d.Manifold.revolve(m3d.CrossSection.circle(r, wire_seg).translate([R, 0]), seg)  # axis Z
    return t if axis == "Z" else t.rotate([0, 90, 0]) if axis == "X" else t.rotate([90, 0, 0])


def eye(centre, karat: int = 18) -> m3d.Manifold:
    """Cast round-wire eye in the XY face plane (axis Z) centred at `centre`."""
    j = joint_sizes(karat)
    # cast metal is read by the detail gate (facets turning 5 deg at most); a bought ring is not, and stays coarse
    return ring_solid(j["eye_id"], j["eye_wire"], "Z", 96, 96).translate(list(map(float, centre)))


def eye_offset(karat: int = 18) -> float:
    """Distance from a part's edge to the centre of an eye that overlaps the part by EMBED."""
    return joint_sizes(karat)["eye_od"] / 2 - EMBED


SPECK_MM3 = 1e-3  # a decompose part this small is a zero-volume boolean sliver, not a body (lighten.SPECK_MM3)


def solid_bodies(man: m3d.Manifold) -> list:
    """The separate metal bodies of a solid (no slivers, no inner void shells)."""
    return [b for b in man.decompose() if b.volume() >= SPECK_MM3]


@dataclass
class Part:
    """One rigid part in its local frame: it hangs along −Y from its top eye centre at the origin, its face is the
    XY plane, its front faces +Z. `bottom` are the eye centres its children hang from."""
    name: str
    role: str
    man: m3d.Manifold
    build: str = "engineered"  # sculpted | engineered
    cast: bool = True
    stones: list = field(default_factory=list)  # export.Stone, local frame
    bottom: list = field(default_factory=list)
    dims: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)

    def moved(self, offset) -> "Part":
        o = np.asarray(offset, float)
        st = [Stone(s.shape, s.size_mm, tuple(np.asarray(s.position) + o), s.direction, s.setting, s.x_axis,
                    s.material, dict(s.extra)) for s in self.stones]
        return Part(self.name, self.role, self.man.translate(list(map(float, o))), self.build, self.cast, st,
                    [tuple(np.asarray(b) + o) for b in self.bottom], dict(self.dims), list(self.notes))

    def mirrored(self) -> "Part":
        """Mirror image about the YZ plane (the other earring of a mirrored pair)."""
        st = [Stone(s.shape, s.size_mm, (-s.position[0], s.position[1], s.position[2]),
                    (-s.direction[0], s.direction[1], s.direction[2]), s.setting,
                    None if s.x_axis is None else (-s.x_axis[0], s.x_axis[1], s.x_axis[2]), s.material, dict(s.extra))
              for s in self.stones]
        return Part(self.name, self.role, self.man.mirror([1, 0, 0]), self.build, self.cast, st,
                    [(-b[0], b[1], b[2]) for b in self.bottom], dict(self.dims), list(self.notes))


def _vertical(outline):
    """export._outline runs its length along X; parts hang along Y."""
    o = np.asarray(outline, float)
    return np.c_[o[:, 1], o[:, 0]]


def _plate(outline, z0, z1) -> m3d.Manifold:
    o = np.asarray(outline, float)
    x, y = o[:, 0], o[:, 1]
    if np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)) < 0:  # manifold3d wants counter-clockwise
        o = o[::-1]
    return m3d.Manifold.extrude(m3d.CrossSection([o]), z1 - z0).translate([0, 0, z0])


TOP_TURN = {"turn": False}  # set by build_part: the top eye of an interlocked part stands in the YZ plane


def _edge_under(body: m3d.Manifold, x: float, bb) -> float:
    """The body's lowest metal over a bottom eye at x. A slanted outline's lowest corner lies beside it, and an eye
    hung from the corner floats free."""
    strip = m3d.Manifold.cube((0.4, bb[4] - bb[1] + 2.0, bb[5] - bb[2] + 2.0)).translate([x - 0.2, bb[1] - 1.0, bb[2] - 1.0])
    over = body ^ strip
    if over.is_empty():
        return bb[1]
    edge = over.bounding_box()[1]
    return edge if edge - bb[1] > 0.05 else bb[1]


def _with_eyes(body: m3d.Manifold, karat: int, bottom_x=(0.0,)) -> tuple[m3d.Manifold, list]:
    """Put a body (top edge at y = 0) under a top eye at the origin and add bottom eyes at `bottom_x`. The top eye
    lies in the face plane (for a jump ring), or across it when TOP_TURN is set (interlocked with the eye above)."""
    off = eye_offset(karat)
    b = body.translate([0, -off, 0])  # the body's top edge overlaps the eye wire by EMBED
    bb = b.bounding_box()
    top = eye((0, 0, 0), karat)
    parts = [b, top.transform(_rot_y(90)) if TOP_TURN["turn"] else top]
    bottom = [(float(x), _edge_under(b, float(x), bb) - off, 0.0) for x in bottom_x]
    parts += [eye(p, karat) for p in bottom]
    return m3d.Manifold.batch_boolean(parts, m3d.OpType.Add), bottom


BAR_FLOOR = 0.8  # metal left in front of a plain bar's back relief (audit SURFACE-26)


def bar_link(length: float, width: float, thick: float = 1.4, karat: int = 18, inlay: str | None = "onyx",
             wall: float = 0.5, cell_depth: float = 0.8) -> Part:
    """Bezel bar link with an inlay cell (CB17's onyx / lacquer bars): a rounded-rectangle bar, a cell cut from
    the front leaving a `wall` rim (karat-scaled flat), a light opening through the cell floor, eyes top and
    bottom. The inlay (stone or lacquer) is a 3DM stone, never in the cast STL. inlay=None: a plain polished bar,
    its front closed; the back is relieved to BAR_FLOOR, blind, so nothing opens through (SURFACE-26)."""
    w = F.karat_value(wall, "flat", karat)
    outer = _vertical(_outline("emerald", length, width, 96))
    cell = _vertical(_outline("emerald", length - 2 * w, width - 2 * w, 96))
    light = _vertical(_outline("emerald", max(length - 2 * w - 1.2, 0.6), max(width - 2 * w - 1.2, 0.4), 96))
    z0, z1 = -thick / 2, thick / 2
    body = _plate(outer, z0, z1)
    if inlay is not None:
        body = body - _plate(cell, z1 - cell_depth, z1 + 1) - _plate(light, z0 - 1, z1)
    elif thick > BAR_FLOOR:
        body = body - _plate(light, z0 - 1, z1 - BAR_FLOOR)
    body = body.translate([0, -length / 2, 0])
    man, bottom = _with_eyes(body, karat)
    dy = -eye_offset(karat) - length / 2
    st = [Stone("baguette", (length - 2 * w, width - 2 * w), (0.0, dy, z1 - cell_depth), (0, 0, 1), "bezel",
                (0, 1, 0), inlay)] if inlay is not None else []
    return Part("bar link", "link", man, stones=st, bottom=bottom,
                dims={"length": length, "width": width, "thick": thick, "wall": w,
                      "cell_depth": cell_depth if inlay is not None else 0.0, "inlay": inlay})


def _pave_in(outline, melee: float, z_face: float, depth: float, karat: int, rim: float = 0.35):
    """Pavé inside an arbitrary outline on a flat front face at z = z_face (seats.py rules: seat + through-hole
    per stone, pitch stone + 0.05, shared domed beads 3 per stone). Returns (cutters, beads, centres)."""
    from shapely.geometry import Point, Polygon
    o = np.asarray(outline, float)
    inner = Polygon(o).buffer(-rim)
    lo, hi = o.min(0), o.max(0)
    st, bd_pts, _, _ = S._hex_layout(melee, hi[0] - lo[0], hi[1] - lo[1], 0.0)
    c = (lo + hi) / 2
    stones = [p + c for p in st if inner.buffer(-melee / 2 - 0.02).contains(Point(*(p + c)))]
    if not stones:  # too narrow for a field: one stone on the axis
        stones = [np.array([c[0], c[1]])]
    bd = S.pave_bead(melee, karat)
    beads = [p + c for p in bd_pts if inner.buffer(-bd * 0.25).contains(Point(*(p + c)))
             and min(np.linalg.norm(p + c - q) for q in stones) < melee / 2 + bd / 2 + 0.05]
    # an outline cuts beads off the hex grid: a border stone left with one side bare takes a bead there (cad.plan's rule)
    from cad import plan
    placed = [plan._loose_placement({"shape": "round", "size_mm": [melee], "position": [p[0], p[1], z_face]}, "p")
              for p in stones]
    shared = [(np.array([p[0], p[1], z_face]), np.array([0.0, 0.0, 1.0]), melee) for p in beads]
    beads = [b[0][:2] for b in plan._close_sides(placed, shared, karat=karat)]
    cutter = S._cached("seat_cutter", melee, depth, S.RULES["hole_ratio"], 0.0, S.RULES["cone_half_angle_deg"],
                       tess=S.MELEE_TESS)
    bead = S._cached("bead", bd, S.RULES["bead_height"], S.RULES["bead_embed"], tess=S.bead_tess(bd))
    cuts = [S.place(cutter, S.frame_at([p[0], p[1], z_face], [0, 0, 1])) for p in stones]
    pins = [S.place(bead, S.frame_at([p[0], p[1], z_face], [0, 0, 1])) for p in beads]
    return cuts, pins, stones


def _pave_plate(outline, thick: float, melee: float, karat: int):
    """A plate of `outline` with pavé on its front face; returns (manifold, stone centres, bead count)."""
    z1 = thick / 2
    body = _plate(outline, -thick / 2, z1)
    cuts, pins, centres = _pave_in(outline, melee, z1, min(thick - 0.3, 0.9), karat)
    if cuts:
        body = m3d.Manifold.batch_boolean([body, *cuts], m3d.OpType.Subtract)
    if pins:
        body = m3d.Manifold.batch_boolean([body, *pins], m3d.OpType.Add)
    return body, centres, len(pins)


def lozenge(length: float, width: float, skew: float = 0.35):
    """Parallelogram outline of a CB17 pavé link (ends cut on a slant), rounded corners, length along Y."""
    from shapely.geometry import Polygon
    a, b, s = width / 2, length / 2, skew * width
    poly = Polygon([(-a, -b + s / 2), (a, -b - s / 2), (a, b - s / 2), (-a, b + s / 2)]).buffer(-0.25).buffer(0.25)
    return np.asarray(poly.exterior.coords)[:-1]


def pave_link(length: float, width: float, thick: float = 1.3, melee: float = 1.1, shape: str = "lozenge", *,
              karat: int) -> Part:
    """Pavé link: a plate of the link outline (a slanted lozenge as CB17, or any export outline) with pavé on its
    front face (seats, holes and shared beads by the seats.py rules), eyes top and bottom."""
    outer = lozenge(length, width) if shape == "lozenge" else _vertical(_outline(shape, length, width, 96))
    body, centres, nb = _pave_plate(outer, thick, melee, karat)
    man, bottom = _with_eyes(body.translate([0, -length / 2, 0]), karat)
    dy = -eye_offset(karat) - length / 2
    stones = [Stone("round", (melee,), (float(p[0]), float(p[1] + dy), thick / 2 + S.girdle_level("round", melee)),
                    (0, 0, 1), "pave") for p in centres]
    return Part("pavé link", "link", man, stones=stones, bottom=bottom,
                dims={"length": length, "width": width, "thick": thick, "melee": melee, "stones": len(stones),
                      "beads": nb, "outline": shape})


def pave_drop(shape: str = "pear", length: float = 5.0, width: float | None = None, thick: float = 1.4,
              melee: float = 1.0, last: bool = True, *, karat: int) -> Part:
    """Pavé drop (CB17's pear drops are pavé-set pear plates): a plate of the outline, point up under the top eye,
    pavé on the front."""
    width = width or {"pear": 0.64, "marquise": 0.5, "oval": 0.72}.get(shape, 1.0) * length
    outer = _vertical(_outline(shape, length, width, 96))  # a pear's point up, under the eye
    body, centres, nb = _pave_plate(outer, thick, melee, karat)
    man, bottom = _with_eyes(body.translate([0, -length / 2, 0]), karat, () if last else (0.0,))
    dy = -eye_offset(karat) - length / 2
    stones = [Stone("round", (melee,), (float(p[0]), float(p[1] + dy), thick / 2 + S.girdle_level("round", melee)),
                    (0, 0, 1), "pave") for p in centres]
    return Part(f"pavé {shape} drop", "drop", man, stones=stones, bottom=bottom,
                dims={"shape": shape, "length": length, "width": round(width, 2), "melee": melee,
                      "stones": len(stones), "beads": nb})


def _point_in(outline, p, margin=0.0) -> bool:
    from shapely.geometry import Point, Polygon
    return Polygon(outline).buffer(-margin).contains(Point(*p))


DROP_HOLE = 0.55  # the light opening of a drop's bezel, x the stone's outline


def _bezel_seat(shape: str, length: float, width: float) -> tuple[float, float, float]:
    """(girdle bottom, wall top, stone position) of a stone in a closed bezel, above its seat plane (z = 0): the
    levels engine/seats.py cuts and engine/seat_rules.py gives the lip (BZ-001). A cabochon lies on its flat back."""
    if shape == "cabochon":
        return 0.0, S.table_level(shape, width) * S.CABOCHON_IN_BEZEL, 0.0
    if shape not in S.FANCY_SHAPES:
        raise ValueError(f"no bezel seat for a {shape} stone {length:g} x {width:g} mm; known: {S.FANCY_SHAPES}")
    zg = S.fancy_girdle_height(shape, width)
    lip = S.seat_rules.bezel_lip_height(S.crown_height(width), girdle=S.GEM["girdle"] * width)
    return zg, zg + lip, S.girdle_level(shape, width)


def drop(shape: str = "pear", length: float = 3.0, width: float | None = None, karat: int = 18,
         wall: float = 0.45, height: float | None = None, last: bool = True, material: str = "diamond") -> Part:
    """Bezel drop (CB16/CB17 pear drops): a closed bezel wall of the stone outline round a cut seat (the pavilion on
    its bearing, the light opening through), the point up under the top eye; `last=False` adds a bottom eye to hang
    more below."""
    width = width or {"pear": 0.62, "marquise": 0.5, "oval": 0.7}.get(shape, 1.0) * length
    if shape in ("round", "asscher"):
        width = length
    w = F.karat_value(wall, "flat", karat)
    # open-back collet: about the stone's pavilion depth (0.43 × width) + the ledge and the lip over the girdle
    height = height or round(max(1.0, 0.43 * width + 0.6), 2)
    z0, z1 = -height / 2, height / 2
    _, top, level = _bezel_seat(shape, length, width)
    seat = S.frame_at((0.0, 0.0, z1 - top), (0, 0, 1), (0, 1, 0))  # the stone's length runs up the drop
    under = z1 - top - z0  # metal under the seat plane
    outer = _vertical(_outline("round" if shape == "cabochon" else shape, length + 2 * w, width + 2 * w, 96))
    if shape == "cabochon":
        inner = _vertical(_outline("round", length, width, 96))
        cutter = _plate(inner, z1 - top, z1 + 1) + _plate(np.asarray(inner) * DROP_HOLE, z0 - 1, z1)
    else:
        cutter = S.place(S.fancy_seat_cutter(shape, length, width, under + 1.0, DROP_HOLE, clearance=top), seat)
    bezel = (_plate(outer, z0, z1) - cutter).translate([0, -(length / 2 + w), 0])
    man, bottom = _with_eyes(bezel, karat, () if last else (0.0,))
    dy = -eye_offset(karat) - (length / 2 + w)
    st = [Stone(shape, (length, width), (0.0, dy, z1 - top + level), (0, 0, 1), "bezel", (0, 1, 0), material)]
    return Part(f"{shape} drop", "drop", man, stones=st, bottom=bottom,
                dims={"shape": shape, "stone": (length, round(width, 2)), "wall": w, "height": height})


def circle(diameter: float, wire: float = 0.9) -> m3d.Manifold:
    """Round wire circle (Buccellati Hawaii), centred, in the XY plane."""
    return F.to_manifold(F.torus(diameter - 2 * wire, wire, "Z"))


# --- 5. Assembly -------------------------------------------------------------------------------------------

@dataclass
class Assembly:
    """The assembled piece (the hang the renders show) and everything the factory files need."""
    parts: list  # Part, placed (assembled), cast
    rings: list  # (name, manifold) bought jump rings, placed
    joints: list  # dicts: parent, child, kind, gaps
    findings: list = field(default_factory=list)  # (name, manifold) other bought findings (posts, clips)
    bought: list = field(default_factory=list)
    notes: list = field(default_factory=list)

    @property
    def stones(self) -> list:
        return [s for p in self.parts for s in p.stones]

    def metal(self) -> m3d.Manifold:
        return m3d.Manifold.batch_boolean([p.man for p in self.parts], m3d.OpType.Add)

    def cast_groups(self) -> list:
        """The castings: single parts, and parts interlocked in place merged into one articulated casting (each
        body still separate, ≥ 0.3 apart). These are what `layout_flat` lays out."""
        root = {p.name: p.name for p in self.parts}

        def find(n):
            while root[n] != n:
                n = root[n]
            return n
        for j in self.joints:
            if j["kind"] == "interlock":
                root[find(j["child"])] = find(j["parent"])
        groups = {}
        for p in self.parts:
            groups.setdefault(find(p.name), []).append(p)
        out = []
        for name, ps in groups.items():
            if len(ps) == 1:
                out.append(ps[0])
                continue
            out.append(Part(f"{name} … {ps[-1].name} (interlocked, cast in place)", "group",
                            m3d.Manifold.batch_boolean([q.man for q in ps], m3d.OpType.Add),
                            stones=[s_ for q in ps for s_ in q.stones], dims={"parts": [q.name for q in ps]}))
        return out

    def cast_in_place(self) -> m3d.Manifold:
        """Parts AND jump rings as one file: the strictest clearance case (rings cast in place)."""
        return m3d.Manifold.batch_boolean([p.man for p in self.parts] + [m for _, m in self.rings], m3d.OpType.Add)


def hang(parent_eye, child: Part, karat: int = 18, ring_name: str = "jump ring", yaw: float = 0.0
         ) -> tuple[Part, tuple, dict]:
    """Hang `child` (top eye at its origin) from the eye centred at `parent_eye` on a bought jump ring standing
    across the eye (in the YZ plane, turned by `yaw` about +Y with the eye): the child's top eye sits one ring pitch
    (ID + wire) below. Returns (placed child, (name, ring manifold), ring dims)."""
    j = joint_sizes(karat)
    p = np.asarray(parent_eye, float)
    R = j["pitch"] / 2
    ring = F.jump_ring(j["ring_id"], F.RULES["jump_ring_wire"], karat, axis="X")
    rman = ring_solid(ring.dims["id"], ring.dims["wire"], "X").transform(_rot_y(yaw)).translate([float(p[0]), float(p[1] - R), float(p[2])])
    placed = turned(child, yaw).moved(p - np.array([0.0, 2 * R, 0.0]))
    return placed, (ring_name, rman), dict(ring.dims, bought=ring.bought)


def joint_gaps(parent: m3d.Manifold, child: m3d.Manifold, ring: m3d.Manifold) -> dict:
    return {"ring_parent": round(F.min_gap(ring, parent, 2.0), 3), "ring_child": round(F.min_gap(ring, child, 2.0), 3),
            "parent_child": round(F.min_gap(parent, child, 2.0), 3)}


def interlock(parent_eye, child: Part, karat: int = 18, yaw: float = 0.0) -> Part:
    """Hang `child` (its top eye standing across the face plane) directly through the parent's bottom eye, the two
    eyes interlocked like chain links: each wire passes through the other's hole with ≥ 0.3 all round, so the pair
    is cast in place and still moves (CONVENTIONS §5: interlocked parts cast in place need ≥ 0.3)."""
    j = joint_sizes(karat)
    d = (j["eye_id"] + j["eye_wire"]) / 2  # each eye's wire runs through the other's centre
    return turned(child, yaw).moved(np.asarray(parent_eye, float) - np.array([0.0, d, 0.0]))


def chain(parent: Part, eye_index: int, builders: list, karat: int = 18, prefix: str = "", yaw: float = 0.0,
          joints_kind: list | None = None) -> tuple[list, list, list]:
    """Hang a series of parts (a tassel) from one of the parent's bottom eyes: builders[0] hangs from the parent,
    builders[1] from builders[0]'s first bottom eye, … joints_kind[i] is 'jump_ring' (default) or 'interlock'.
    Returns (parts, rings, joints)."""
    parts, rings, joints = [], [], []
    up, at = parent, parent.bottom[eye_index]
    for i, b in enumerate(builders):
        child = b() if callable(b) else b
        kind = (joints_kind or [])[i] if i < len(joints_kind or []) else "jump_ring"
        if kind == "interlock":
            placed = interlock(at, child, karat, yaw)
            joints.append({"parent": up.name, "child": placed.name, "kind": "interlock",
                           "parent_child": round(F.min_gap(up.man, placed.man, 2.0), 3)})
        else:
            placed, ring, rd = hang(at, child, karat, f"{prefix}jump ring {i + 1}", yaw)
            joints.append({"parent": up.name, "child": placed.name, "kind": "jump_ring",
                           "ring": {k: v for k, v in rd.items() if k != "bought"},
                           **joint_gaps(up.man, placed.man, ring[1])})
            rings.append(ring)
        parts.append(placed)
        up = placed
        if not placed.bottom:
            break
        at = placed.bottom[0]
    return parts, rings, joints


def sibling_gaps(mans: list, search: float = 2.0) -> float:
    """Smallest gap between any two separate solids of an assembly (≥ 0.3 or they fuse when cast in place);
    pairs whose boxes are further apart than `search` are skipped."""
    g = search
    bbs = [np.asarray(m.bounding_box()) for m in mans]
    for i in range(len(mans)):
        for k in range(i + 1, len(mans)):
            if np.any(bbs[i][:3] - search > bbs[k][3:]) or np.any(bbs[k][:3] - search > bbs[i][3:]):
                continue
            g = min(g, F.min_gap(mans[i], mans[k], search))
    return round(g, 3)


# --- 6. Layout for casting and the pair --------------------------------------------------------------------

def layout_parts(parts: list, gap: float = PART_GAP, cols: int | None = None, origin=(0.0, 0.0)) -> list:
    """Cast parts laid out flat for casting (face down on the XY plane, as the designer files): rows of
    bracelet.layout_flat, largest first, `gap` between bounding boxes. Returns the Parts moved there, each with its
    stones, so the 3DM gems sit in the laid-out metal."""
    items = sorted(parts, key=lambda p: -p.man.volume())
    cols = cols or max(1, math.ceil(math.sqrt(len(items))))
    out, y = [], origin[1]
    for r in range(0, len(items), cols):
        row = B.layout_flat([(p.name, p.man) for p in items[r:r + cols]], gap)
        bbs = [m.bounding_box() for _, m in row]
        top = max(b[4] for b in bbs)
        bot = min(b[1] for b in bbs)
        for p, b in zip(items[r:r + cols], bbs):  # rows downwards, every part on z = 0
            out.append(p.moved((origin[0] + b[0] - p.man.bounding_box()[0], y - top, -b[2])))
        y -= (top - bot) + gap
    return out


def layout_flat(parts: list, gap: float = PART_GAP, cols: int | None = None, origin=(0.0, 0.0)) -> list:
    """`layout_parts` as [(name, manifold)]."""
    return [(p.name, p.man) for p in layout_parts(parts, gap, cols, origin)]


def mirror_pair(asm: Assembly) -> Assembly:
    """The other earring of a mirrored pair: every part, stone, ring and finding mirrored about the YZ plane."""
    return Assembly([p.mirrored() for p in asm.parts], [(n, m.mirror([1, 0, 0])) for n, m in asm.rings],
                    [dict(j) for j in asm.joints], [(n, m.mirror([1, 0, 0])) for n, m in asm.findings],
                    list(asm.bought), list(asm.notes))


# --- 3. Segment the AI mesh --------------------------------------------------------------------------------

SEG_PITCH = 0.2  # voxel size of the segmentation (mm)
SEG_NECK = 0.45  # parts joined by a neck thinner than 2 × this radius (a jump ring, an eye, a fused stem) split


def reframe(man: m3d.Manifold, front: str = "+x") -> m3d.Manifold:
    """Tripo/bench meshes face the camera along `front` with +Y up (analysis/multipart/probe: CB16, CB17 and CB18
    all face +X). Rotate into the engine frame: front +Z, up +Y, the photo's right +X."""
    if front == "+z":
        return man
    if front == "+x":  # (x, y, z) → (−z, y, x)
        return man.transform(np.array([[0, 0, -1, 0], [0, 1, 0, 0], [1, 0, 0, 0]], float))
    if front == "-x":
        return man.transform(np.array([[0, 0, 1, 0], [0, 1, 0, 0], [-1, 0, 0, 0]], float))
    raise ValueError(f"unknown front {front!r}")


def voxels(man: m3d.Manifold, pitch: float = SEG_PITCH) -> tuple[np.ndarray, np.ndarray]:
    """Solid occupancy (x, y, z) from manifold3d slices along Z, even-odd filled. Returns (mask, origin)."""
    from skimage.draw import polygon as fill
    bb = np.asarray(man.bounding_box())
    lo = bb[:3] - 2 * pitch
    shape = np.ceil((bb[3:] + 2 * pitch - lo) / pitch).astype(int)
    occ = np.zeros(shape, bool)
    for k in range(shape[2]):
        z = lo[2] + (k + 0.5) * pitch
        if z <= bb[2] or z >= bb[5]:
            continue
        sl = np.zeros(shape[:2], bool)
        for poly in man.slice(z).to_polygons():
            p = (np.asarray(poly) - lo[:2]) / pitch - 0.5
            rr, cc = fill(p[:, 0], p[:, 1], shape[:2])
            sl[rr, cc] ^= True
        occ[:, :, k] = sl
    return occ, lo


def _boxes(mask: np.ndarray, lo, pitch) -> m3d.Manifold:
    """Union of the voxel runs along X of a mask, as one manifold."""
    cubes = []
    for j, k in zip(*np.nonzero(mask.any(0))):
        col = mask[:, j, k].astype(np.int8)
        d = np.diff(np.r_[0, col, 0])
        for a, b in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]):
            e = 0.02 * pitch  # neighbouring boxes overlap, so the union merges them into one solid
            cubes.append(m3d.Manifold.cube([(b - a) * pitch + 2 * e, pitch + 2 * e, pitch + 2 * e]).translate(
                [lo[0] + a * pitch - e, lo[1] + j * pitch - e, lo[2] + k * pitch - e]))
    return m3d.Manifold.batch_boolean(cubes, m3d.OpType.Add)


def segment(man: m3d.Manifold, neck: float = SEG_NECK, pitch: float = SEG_PITCH, min_frac: float = 0.01) -> list:
    """Split a fused AI mesh into its rigid parts at thin necks: erode the solid by `neck`, label what stays apart,
    give every voxel to its nearest label, and cut the ORIGINAL surface with each label's region (the cut only
    shows at the necks). Returns [{'man', 'volume', 'centre', 'bbox'}], largest first."""
    occ, lo = voxels(man, pitch)
    dist = ndimage.distance_transform_edt(occ)
    core, n = ndimage.label(dist > neck / pitch, np.ones((3, 3, 3)))
    if n == 0:
        return [{"man": man, "volume": man.volume()}]
    sizes = ndimage.sum(core > 0, core, range(1, n + 1))
    keep = [i + 1 for i in np.argsort(-sizes) if sizes[i] >= min_frac * sizes.max()]
    core = np.where(np.isin(core, keep), core, 0)
    _, idx = ndimage.distance_transform_edt(core == 0, return_indices=True)
    lab = np.where(occ, core[tuple(idx)], 0)
    out = []
    outside = ndimage.binary_dilation(~occ, iterations=1)
    for L in keep:
        m = lab == L
        region = m | (ndimage.binary_dilation(m, iterations=3) & outside)
        piece = man ^ _boxes(region, lo, pitch)
        bodies = sorted(piece.decompose(), key=lambda b: -b.volume())
        if not bodies or bodies[0].volume() <= 0:
            continue
        b = bodies[0]
        bb = np.asarray(b.bounding_box())
        out.append({"man": b, "volume": round(b.volume(), 2), "centre": ((bb[:3] + bb[3:]) / 2).round(2).tolist(),
                    "bbox": bb.round(2).tolist()})
    return sorted(out, key=lambda s: -s["volume"])


def split_copies(man: m3d.Manifold, expected: int = 2, axis: int = 0) -> list:
    """The copies of a pair Tripo returned in one mesh (photo with 2 copies): separate bodies of similar volume,
    or, when the copies are fused, the two halves either side of the emptiest plane along `axis` (middle 30–70 %).
    Returns the copies, largest first."""
    bodies = sorted(man.decompose(), key=lambda b: -b.volume())
    big = [b for b in bodies if b.volume() >= COPY_AREA_RATIO * bodies[0].volume()]
    if len(big) >= expected:
        return big[:expected]
    import trimesh
    tm = S.manifold_to_trimesh(man)
    p, _ = trimesh.sample.sample_surface(tm, 60000, seed=0)
    lo_, hi_ = p[:, axis].min(), p[:, axis].max()
    cand = np.linspace(lo_ + GAP_SEARCH[0] * (hi_ - lo_), lo_ + GAP_SEARCH[1] * (hi_ - lo_), 41)
    cnt = [np.sum(np.abs(p[:, axis] - c) < 0.02 * (hi_ - lo_)) for c in cand]
    cut = float(cand[int(np.argmin(cnt))])
    n = [0.0, 0.0, 0.0]
    n[axis] = 1.0
    a, b = man.split_by_plane(n, cut)
    halves = [max(h.decompose(), key=lambda x: x.volume()) for h in (a, b) if h.volume() > 0]
    return sorted(halves, key=lambda h: -h.volume())


def scale_to(man: m3d.Manifold, size: float, axis: int = 1) -> tuple[m3d.Manifold, float]:
    """Scale uniformly so the extent along `axis` is `size` mm (the reading's scale anchor)."""
    bb = man.bounding_box()
    k = size / (bb[3 + axis] - bb[axis])
    return man.scale([k, k, k]), k


def recentre(man: m3d.Manifold) -> m3d.Manifold:
    """Centre in X and Z, top at y = 0 (a sculpted head hangs from its top like every other part)."""
    bb = man.bounding_box()
    return man.translate([-(bb[0] + bb[3]) / 2, -bb[4], -(bb[2] + bb[5]) / 2])


# --- 4b. Findings on the sculpted part, and the part graph ---------------------------------------------------

def _rot_y(deg: float) -> np.ndarray:
    a = math.radians(deg)
    return np.array([[math.cos(a), 0, math.sin(a), 0], [0, 1, 0, 0], [-math.sin(a), 0, math.cos(a), 0]], float)


def turned(part: Part, yaw: float) -> Part:
    """The part turned about its hang axis (+Y) by `yaw` degrees (drops around a round collar face outwards)."""
    if not yaw:
        return part
    R = _rot_y(yaw)[:, :3]
    st = [Stone(s.shape, s.size_mm, tuple(R @ np.asarray(s.position)), tuple(R @ np.asarray(s.direction)), s.setting,
                None if s.x_axis is None else tuple(R @ np.asarray(s.x_axis)), s.material, dict(s.extra))
          for s in part.stones]
    return Part(part.name, part.role, part.man.transform(_rot_y(yaw)), part.build, part.cast, st,
                [tuple(R @ np.asarray(b)) for b in part.bottom], dict(part.dims), list(part.notes))


def bottom_eyes(head: m3d.Manifold, n: int, karat: int = 18, layout: str = "row", spacing: float | None = None,
                arc_deg: float = 150.0, embed: float = 0.5) -> tuple[m3d.Manifold, list, list]:
    """Cast eyes under a sculpted part for `n` hanging strands. 'row': along X at `spacing`, under the lowest
    surface at each x (CB17's three tassels); 'arc': spread over the front `arc_deg` of the part's bottom outline,
    each eye turned to face outwards (CB16's drops around the round collar). Each eye overlaps the part by
    `embed`. Returns (part + eyes, eye centres, yaw per eye)."""
    tm = S.manifold_to_trimesh(head)
    v = np.asarray(tm.vertices)
    y0 = v[:, 1].min()
    band = v[v[:, 1] < y0 + 1.5]  # the bottom band of the part
    j = joint_sizes(karat)
    r_eye = j["eye_od"] / 2
    pts, yaws = [], []
    if layout == "row":
        spacing = spacing or (j["eye_od"] + CL + 0.5)
        xs = [(i - (n - 1) / 2) * spacing for i in range(n)]
        cz = float(np.median(band[:, 2]))
        for x in xs:
            col = v[(np.abs(v[:, 0] - x) < 0.6) & (np.abs(v[:, 2] - cz) < 2.5)]
            low = col[np.argmin(col[:, 1])] if len(col) else np.array([x, y0, cz])
            pts.append((x, float(low[1]) - r_eye + embed, float(low[2])))
            yaws.append(0.0)
    elif layout == "arc":
        cx, cz = (band[:, 0].min() + band[:, 0].max()) / 2, (band[:, 2].min() + band[:, 2].max()) / 2
        ang = np.arctan2(band[:, 0] - cx, band[:, 2] - cz)  # 0 = front (+Z)
        rad = np.hypot(band[:, 0] - cx, band[:, 2] - cz)
        for a in np.linspace(-arc_deg / 2, arc_deg / 2, n):
            sel = np.abs(np.degrees(ang) - a) < 6
            r = float(np.percentile(rad[sel], 90)) if sel.any() else float(rad.max())
            ys = band[sel, 1].min() if sel.any() else y0
            rr = r - j["eye_wire"]  # the eye sits under the rim, its outer wire flush with it
            ar = math.radians(a)
            x, z = cx + rr * math.sin(ar), cz + rr * math.cos(ar)
            here = band[np.hypot(band[:, 0] - x, band[:, 2] - z) < 0.6]  # the metal over the eye, not the sector's
            ys = here[:, 1].min() if len(here) else ys  # lowest point (a round bottom: the eye came out loose)
            pts.append((x, float(ys) - r_eye + embed, z))
            yaws.append(float(a))
    else:
        raise ValueError(f"unknown layout {layout!r}")
    eyes = [eye((0, 0, 0), karat).transform(_rot_y(yw)).translate(list(p)) for p, yw in zip(pts, yaws)]
    return m3d.Manifold.batch_boolean([head, *eyes], m3d.OpType.Add), pts, yaws


def clip_bail(height: float = 9.0, width: float = 4.2, wire: float = 1.1, karat: int = 18) -> Part:
    """Elongated (stadium) bail loop of round wire in the face plane with a cast eye at its foot; the foot eye is
    the origin and the loop rises above it. It hangs the part on a jump ring through the part's top eye (CB16's clip
    bail); the loop opening clears the chain (≥ findings.bail_opening)."""
    w = F.karat_value(wire, "round", karat)
    j = joint_sizes(karat)
    a = width / 2 - w / 2
    y0 = j["eye_od"] / 2 - EMBED + w / 2  # the loop's wire centreline starts where it overlaps the eye by EMBED
    yb, yt = y0 + a, y0 + height - w - a
    pts = [(a * math.cos(t), (yt if math.sin(t) >= 0 else yb) + a * math.sin(t), 0.0)
           for t in np.linspace(0, 2 * math.pi, 48, endpoint=False)]
    man = F.wire_path(pts, w, closed=True) + eye((0, 0, 0), karat)
    return Part("clip bail", "bail", man, dims={"height": height, "width": width, "wire": w,
                                                "opening": round(width - 2 * w, 2)},
                notes=["the clip's hinged spring tongue is a bought enhancer-clip option; the loop is cast"])


TOP_BAR = 1.2  # the riser or bridge that carries a top eye over a notch (audit SURFACE-04: bar >= 1.2 mm)
NOTCH_BRIDGE = 1.5  # a notch deeper than this is bridged peak to peak, a shallower one filled by a riser


def _top_near(v: np.ndarray, x: float, half: float) -> np.ndarray | None:
    """The highest point of the vertices `v` within `half` of x, its z the middle of the metal there."""
    col = v[np.abs(v[:, 0] - x) <= half]
    if not len(col):
        return None
    top = col[col[:, 1] >= col[:, 1].max() - 0.3]
    return np.array([x, col[:, 1].max(), (top[:, 2].min() + top[:, 2].max()) / 2])


def _slab_vertices(man: m3d.Manifold, x0: float, x1: float) -> np.ndarray:
    """Vertices of the solid between two X planes, the cut faces' included (a big flat face has none inside)."""
    cut = man.trim_by_plane([1, 0, 0], x0).trim_by_plane([-1, 0, 0], -x1)
    return np.asarray(cut.to_mesh().vert_properties)[:, :3].reshape(-1, 3)


def top_eye_xy(head: m3d.Manifold, karat: int = 18, embed: float = 0.5) -> tuple[m3d.Manifold, tuple]:
    """A cast eye in the face plane on top of the part, over its balance line (the centre of mass, so it hangs
    straight), for a bail or clip on a jump ring. Where the top dips there (a heart, a V, ears), the eye stays at the
    height of the lower peak and TOP_BAR metal carries it: a riser out of a notch up to NOTCH_BRIDGE deep, a bridge
    between the two peaks over a deeper one. Raises when the eye still comes out loose."""
    bodies = len(solid_bodies(head))
    bb = np.asarray(head.bounding_box())
    tm = S.manifold_to_trimesh(head)
    cx = float(np.clip(tm.center_mass[0], bb[0] + TOP_BAR, bb[3] - TOP_BAR))
    mid = _top_near(_slab_vertices(head, cx - 0.1, cx + 0.1), cx, 0.2)
    left, right = _slab_vertices(head, bb[0] - 1, cx), _slab_vertices(head, cx, bb[3] + 1)
    level = float(min(left[:, 1].max(), right[:, 1].max()))
    r, carry = TOP_BAR / 2, []
    if mid is not None and mid[1] >= level - 0.05:
        base = mid
    elif mid is not None and level - mid[1] <= NOTCH_BRIDGE:
        base = np.array([cx, level, mid[2]])
        h = level - mid[1] + 2 * embed
        carry.append(m3d.Manifold.cube([TOP_BAR, h, TOP_BAR]).translate([cx - r, level - h, mid[2] - r]))
    else:
        ends = []
        for v in (left, right):  # the bar ends centred on each peak, on the side of the notch
            tops = v[v[:, 1] >= v[:, 1].max() - 0.05]
            x = float(tops[np.argmin(np.abs(tops[:, 0] - cx)), 0])
            ends.append(m3d.Manifold.cube([TOP_BAR] * 3).translate(
                [x - r, level - TOP_BAR, float(_top_near(v, x, 0.3)[2]) - r]))
        carry.append(m3d.Manifold.batch_hull(ends))
        base = _top_near(_slab_vertices(carry[0], cx - 0.1, cx + 0.1), cx, 0.2)
    p = (cx, float(base[1]) + joint_sizes(karat)["eye_od"] / 2 - embed, float(base[2]))
    out = m3d.Manifold.batch_boolean([head, *carry, eye(p, karat)], m3d.OpType.Add)
    if len(solid_bodies(out)) > bodies:
        raise ValueError(f"top eye at ({p[0]:.2f}, {p[1]:.2f}, {p[2]:.2f}) is loose: {len(solid_bodies(out))} bodies, "
                         f"{bodies} before it")
    return out, p


def bail_above(head_eye, bail: Part, karat: int = 18) -> tuple[Part, tuple, dict]:
    """Place a bail (foot eye at its origin) one ring pitch above the part's top eye, joined by a jump ring."""
    j = joint_sizes(karat)
    p = np.asarray(head_eye, float)
    ring = F.jump_ring(j["ring_id"], F.RULES["jump_ring_wire"], karat, axis="X")
    rman = ring_solid(ring.dims["id"], ring.dims["wire"], "X").translate([float(p[0]), float(p[1] + j["pitch"] / 2), float(p[2])])
    return bail.moved(p + np.array([0.0, j["pitch"], 0.0])), ("bail jump ring", rman), dict(ring.dims, bought=ring.bought)


def post_on_back(head: m3d.Manifold, karat: int = 18, at: float = 0.35) -> tuple[m3d.Manifold, list, dict]:
    """earring.make_earring's post: a cast boss with a blind hole on the back of the part, `at` × its height below
    the top, and the bought post + back for the 3DM Findings layer and the spec sheet."""
    v = np.asarray(S.manifold_to_trimesh(head).vertices)
    y = v[:, 1].max() - at * np.ptp(v[:, 1])
    near = v[np.abs(v[:, 1] - y) < 1.0]
    x = float(np.median(near[:, 0]))
    zb = float(near[np.abs(near[:, 0] - x) < 1.5][:, 2].min())
    seat = F.post_seat(karat)
    man = head + seat.manifold().translate([x, y, zb])
    post = F.ear_post(karat)
    pm = post.manifold().translate([x, y, zb - seat.dims["boss_h"] + 0.3 + seat.dims["hole_depth"]])
    return man, [("ear post", pm)], {"post_seat": seat.dims, "ear_post": post.dims,
                                       "bought": [post.bought, post.dims["back"]]}


ENGINEERED = {"bar_link": bar_link, "pave_link": pave_link, "drop": drop, "pave_drop": pave_drop}


def build_part(spec: dict, karat: int = 18, last: bool = True) -> Part:
    """An engineered part from its DesignSpec.parts entry (sizes in mm from the reading's scale anchor)."""
    TOP_TURN["turn"] = spec.get("joint") == "interlock"
    try:
        return _build_part(spec, karat, last)
    finally:
        TOP_TURN["turn"] = False


def _build_part(spec: dict, karat: int, last: bool) -> Part:
    kind = spec["shape"]
    L, W = spec.get("size_mm_est"), spec.get("width_mm")
    if kind == "bar_link":
        p = bar_link(L, W, spec.get("thick", 1.4), karat, spec.get("inlay") or None)
    elif kind == "pave_link":
        p = pave_link(L, W, spec.get("thick", 1.3), spec.get("stone_mm") or 0.9, spec.get("outline", "lozenge"),
                      karat=karat)
    elif kind == "drop":
        p = drop(spec.get("stone", "pear"), spec.get("stone_mm") or L, spec.get("stone_w"), karat, last=last,
                 material=spec.get("material", "diamond"))
    elif kind == "pave_drop":
        p = pave_drop(spec.get("stone", "pear"), L, W, spec.get("thick", 1.4), spec.get("stone_mm") or 0.9,
                      karat=karat, last=last)
    else:
        raise ValueError(f"no engineered builder for {kind!r}")
    p.name = spec["id"]
    return p


def assemble_piece(head: m3d.Manifold, parts: list, karat: int = 18, head_stones: list | None = None) -> Assembly:
    """Assemble one piece from its part graph (DesignSpec.parts dicts): the sculpted root (already segmented,
    scaled and in the engine frame, top at y = 0), its findings (post on the back, bail on top), and the strands of
    engineered parts hanging from it on jump rings or interlocked eyes, each strand a chain (every engineered part
    has one child). `build_piece` checks the result; call that for anything delivered."""
    root = next(p for p in parts if p.get("build") == "sculpted" and not p.get("parent"))
    kids = lambda pid: [p for p in parts if p.get("parent") == pid]  # noqa: E731
    seqs = strands_of(parts, root["id"])
    strands = [[build_part(sp, karat, last=(n == len(seq) - 1)) for n, sp in enumerate(seq)] for seq in seqs]
    rings, joints, finds, bought, notes = [], [], [], [], list(joint_sizes(karat)["notes"])
    eyes, yaws = [], []
    if strands:
        hang_, spacing = root.get("hang"), root.get("spacing")
        if hang_ is None:  # DesignSpec.parts does not carry the layout: a row where the strands fit under the part
            wide = max(np.ptp(np.asarray(p.man.bounding_box())[[0, 3]]) for st in strands for p in st)
            spacing = max(wide, joint_sizes(karat)["eye_od"]) + CL + 0.5
            bb = head.bounding_box()
            fits = (len(strands) - 1) * spacing + joint_sizes(karat)["eye_od"] <= bb[3] - bb[0]
            hang_ = "row" if fits else "arc"
            notes.append(f"{len(strands)} strands hung in {'a row' if fits else 'an arc'} (not in the reading)")
        head, eyes, yaws = bottom_eyes(head, len(strands), karat, hang_, spacing, root.get("arc_deg", 150.0))
    extra = []
    for k in kids(root["id"]):
        if k.get("joint") == "post":
            head, pf, d = post_on_back(head, karat, k.get("at", 0.35))
            finds += pf
            bought += d["bought"]
            if k.get("clip"):
                bought.append({"item": k["clip"], "spec": "for the ear post", "karat": karat, "qty": 1})
        elif k.get("build") == "bought":
            bought.append({"item": k["id"], "spec": k.get("detail", ""), "karat": karat, "qty": 1})
        elif is_bail(k):
            head, te = top_eye_xy(head, karat)
            b = clip_bail(k.get("size_mm_est", 9.0), k.get("width_mm", 4.2), k.get("wire", 1.1), karat)
            b.name = k["id"]
            placed, ring, rd = bail_above(te, b, karat)
            extra.append(placed)
            rings.append(ring)
            bought.append(rd["bought"])
            notes += b.notes
    for e in extra:  # what hangs from a bail (a bought chain) is listed, never built
        for k in kids(e.name):
            if k.get("build") == "bought":
                bought.append({"item": k["id"], "spec": k.get("detail", ""), "karat": karat, "qty": 1})
    head_part = Part(root["id"], "head", head, "sculpted", stones=list(head_stones or []), bottom=eyes)
    joints += [{"parent": head_part.name, "child": e.name, "kind": "jump_ring",
                **joint_gaps(head_part.man, e.man, r[1])} for e, r in zip(extra, rings)]
    hanging = []
    for i, (seq, built) in enumerate(zip(seqs, strands)):
        ps, rs, js = chain(head_part, i, built, karat, f"strand {i + 1} ", yaws[i], [sp["joint"] for sp in seq])
        for p_ in ps:
            p_.dims["strand"] = i + 1
        hanging += ps
        rings += rs
        joints += js
    jr = F.jump_ring(joint_sizes(karat)["ring_id"], F.RULES["jump_ring_wire"], karat).bought
    bought = ([dict(jr, qty=len(rings))] if rings else []) + [b for b in bought if b.get("item") != "jump ring"]
    asm = Assembly([head_part] + extra + hanging, rings, joints, finds, bought, notes)
    asm.missing = [p["id"] for p in parts if p.get("build") != "bought" and p["id"] not in
                   {q.name for q in asm.parts}]
    return asm


# --- 6b. The whole piece, for the bench and the customer job ------------------------------------------------

MOVING_JOINTS = ("jump_ring", "interlock", "hinge", "pin")  # design_spec.JOINTS whose two sides must stay two bodies
STRAND_JOINTS = ("jump_ring", "interlock")  # the ones a strand is built with (`chain`)
COPY_GAP = 4.0  # flat layout: gap between the castings of the two earrings
MIRROR_SAME = 0.02  # earring.make_earring: a part this mirror-symmetric is copied, not mirrored
HEAD_TOL = 0.12  # the kept sculpt's height:width may differ this much from the reading's


class PartsError(ValueError):
    """A jointed piece that cannot be built as separate parts. Names the step and the part; never caught to deliver
    the fused AI mesh instead."""

    def __init__(self, step: str, part: str, why: str):
        super().__init__(f"step {step}, part {part!r}: {why}")
        self.step, self.part = step, part


def is_bail(p: dict) -> bool:
    return p.get("build") != "bought" and (p.get("joint") == "bail" or p.get("role") == "bail")


def strands_of(parts: list, root_id: str) -> list:
    """The strands hanging from the root: each a list of part dicts from the top down (first child of each)."""
    hangs = lambda pid: [p for p in parts if p.get("parent") == pid and p.get("joint") in STRAND_JOINTS  # noqa: E731
                         and p.get("build") != "bought" and not is_bail(p)]
    out = []
    for top in hangs(root_id):
        seq = [top]
        while (nxt := hangs(seq[-1]["id"])):
            seq.append(nxt[0])
        out.append(seq)
    return out


def jointed(spec) -> bool:
    """The reading describes cast parts that move against each other (DesignSpec.parts): built by this module."""
    return any(p.joint in MOVING_JOINTS and p.build != "bought" for p in getattr(spec, "parts", None) or [])


PART_SIZES = {"bar_link": ("size_mm_est", "width_mm"), "pave_link": ("size_mm_est", "width_mm"),
              "drop": ("stone_mm|size_mm_est",), "pave_drop": ("size_mm_est",)}


def part_graph(spec) -> list:
    """The reading's parts as the dicts `assemble_piece` takes, checked before any mesh work: raises PartsError on
    the first part this module cannot build, so a jointed design is never delivered as its fused AI mesh."""
    step = "part_graph"
    parts = [{k: v for k, v in vars(p).items() if v is not None} for p in spec.parts]
    moving = next(p["id"] for p in parts if p.get("joint") in MOVING_JOINTS and p["build"] != "bought")
    if spec.piece.category not in ("pendant", "necklace", "earring"):
        raise PartsError(step, moving, f"no builder closes a {spec.piece.category} from jointed parts "
                                       "(hanging pieces only)")
    roots = [p for p in parts if not p.get("parent")]
    if len(roots) != 1 or roots[0]["build"] != "sculpted":
        raise PartsError(step, roots[0]["id"] if roots else moving,
                         f"{len(roots)} root parts, first build {roots[0]['build'] if roots else None!r}: "
                         "one sculpted root is needed to hang the others from")
    root = roots[0]
    reached = {root["id"]} | {p["id"] for seq in strands_of(parts, root["id"]) for p in seq} \
        | {p["id"] for p in parts if is_bail(p) and p.get("parent") == root["id"]}
    for p in parts:
        if p["build"] == "bought":
            continue
        if p.get("joint") in ("hinge", "pin"):
            raise PartsError(step, p["id"], f"no builder for a {p['joint']} from a reading: it carries neither the "
                                            "hinge's place nor the link's stone layout")
        if p["id"] not in reached:
            raise PartsError(step, p["id"], f"joint {p.get('joint')!r} to {p.get('parent')!r} is not built (one child "
                                            f"per link, joined by {' or '.join(STRAND_JOINTS)})")
        if p is root or is_bail(p):
            need = ("size_mm_est", "width_mm") if p is root else ()
        elif p.get("shape") not in PART_SIZES:
            raise PartsError(step, p["id"], f"no engineered builder for shape {p.get('shape')!r}")
        else:
            need = PART_SIZES[p["shape"]]
        lack = [n for n in need if not any(p.get(k) for k in n.split("|"))]
        if lack:
            raise PartsError(step, p["id"], f"the reading gives no {', '.join(lack)}")
    return parts


def _strand_length(seq: list, karat: int) -> float:
    """How far a strand hangs below its parent, from the reading's sizes and the joints it is built with."""
    j = joint_sizes(karat)
    return sum((p.get("size_mm_est") or p.get("stone_mm")) + j["eye_od"] - EMBED
               + (j["pitch"] if p["joint"] == "jump_ring" else 0.0) for p in seq)


def front_transform(scene_to_part: np.ndarray) -> np.ndarray:
    """The turn about +Y that brings the sculpt's front to +Z. Tripo's front is the scene's +X (`reframe`);
    `scene_to_part` is the frame change already applied (nonring.CastPart.transform)."""
    d = np.asarray(scene_to_part, float)[:3, 0]
    return _rot_y(-math.degrees(math.atan2(d[0], d[2])))


def sculpted_head(man: m3d.Manifold, parts: list, karat: int = 18) -> tuple[m3d.Manifold, dict]:
    """The sculpted root out of the whole AI mesh (front +Z, up +Y), at the reading's size, top at y = 0. What Tripo
    fused onto it (strands, a bail) is cut away because those parts are engineered: at the thin necks when that
    leaves the root, else at the heights the reading's sizes give. The kept body's height for its width must be the
    reading's; otherwise the fused parts are still on it, or the root is not whole, and this raises."""
    root = next(p for p in parts if not p.get("parent"))
    L, W = root["size_mm_est"], root["width_mm"]
    pitch = joint_sizes(karat)["pitch"]
    lengths = [_strand_length(s, karat) for s in strands_of(parts, root["id"])]
    above = max((p.get("size_mm_est", 9.0) + pitch for p in parts if is_bail(p)), default=0.0)
    below = max(lengths, default=0.0)
    extra = [*lengths, *([above] if above else [])]
    tol = min([HEAD_TOL * L, *(0.5 * e for e in extra)])
    bb = man.bounding_box()
    k = (bb[4] - bb[1]) / (above + L + below)
    window = man.trim_by_plane([0, 1, 0], bb[1] + below * k).trim_by_plane([0, -1, 0], -(bb[4] - above * k))
    tried = []
    for how, cut in (("necks", lambda: segment(man)[0]["man"]), ("reading's heights", lambda: window)):
        body = max(cut().decompose(), key=lambda b: b.volume())
        b = body.bounding_box()
        scale = W / (b[3] - b[0])
        height = scale * (b[4] - b[1])
        tried.append(f"cut at the {how}: {height:.1f} mm high")
        if abs(height - L) <= tol:
            head = recentre(body.scale([scale] * 3))
            return head, {"cut": how, "tried": tried, "scale": round(scale, 4), "read_mm": [W, L],
                          "extents_mm": np.round(np.ptp(np.asarray(head.bounding_box()).reshape(2, 3), 0), 2).tolist()}
    raise PartsError("sculpted_part", root["id"], f"not found in the AI mesh: the reading is {L} mm high at {W} mm wide "
                                                  f"(+-{tol:.1f}); " + "; ".join(tried))


@dataclass
class Piece:
    """A finished multi-part piece: one Assembly per copy (the hang) and every casting laid out flat."""
    sides: list  # Assembly, side by side
    layout: list  # Part, the castings on z = 0 with their stones
    bought: list
    pair: dict | None = None

    @property
    def flat(self) -> m3d.Manifold:
        return m3d.Manifold.batch_boolean([p.man for p in self.layout], m3d.OpType.Add)

    @property
    def stones(self) -> list:
        """Every stone, in its laid-out casting."""
        return [s for p in self.layout for s in p.stones]

    @property
    def findings(self) -> list:
        """The bought findings in the hang, for the 3DM Findings layer."""
        return [f for a in self.sides for f in a.rings + a.findings]

    def hang(self) -> m3d.Manifold:
        return m3d.Manifold.batch_boolean([p.man for a in self.sides for p in a.parts]
                                          + [m for _, m in self.findings], m3d.OpType.Add)

    def report(self) -> dict:
        a = self.sides[0]
        return {"parts": [p.name for p in a.parts], "copies": len(self.sides), "castings": len(self.layout),
                "bodies": sum(len(s.parts) for s in self.sides), "joints": a.joints, "pair": self.pair,
                "min_gap_assembled_mm": sibling_gaps([p.man for p in a.parts] + [m for _, m in a.rings]),
                "min_gap_flat_mm": sibling_gaps([p.man for p in self.layout], 3.0), "notes": a.notes}


def _check_assembly(asm: Assembly) -> None:
    """Every part of the graph built, each one closed body, and no two of them (or a jump ring) closer than CL."""
    step = "assemble"
    if asm.missing:
        raise PartsError(step, asm.missing[0], f"not built ({len(asm.missing)} parts of the graph missing)")
    for p in asm.parts:
        n = len(solid_bodies(p.man))
        if n != 1 or p.man.status() != m3d.Error.NoError:
            raise PartsError(step, p.name, f"{n} bodies instead of 1 (status {p.man.status().name})")
    named = [(p.name, p.man) for p in asm.parts] + list(asm.rings)
    for i, (a, m) in enumerate(named):
        for b, q in named[i + 1:]:
            gap = sibling_gaps([m, q], 2 * CL)
            if gap < CL:
                raise PartsError(step, a, f"{gap} mm from {b!r}: under {CL}, they would cast as one")


def build_piece(head: m3d.Manifold, parts: list, karat: int = 18, head_stones: list | None = None, copies: int = 1,
                pair: str | None = None, findings: list = (), bought: list = ()) -> Piece:
    """The one construction of a multi-part piece, for tools/multipart_bench.py and engine/job.py: the sculpted root
    and its part graph assembled (`assemble_piece`), checked (`_check_assembly`), paired (`copies` 2: 'mirror' or
    'copy', from the head's own symmetry when `pair` is None) and laid out flat for casting. findings, bought: what
    is already on the head (`attach_to_wear`), one copy's worth."""
    asm = assemble_piece(head, parts, karat, head_stones)
    asm.findings += findings
    asm.bought += bought
    _check_assembly(asm)
    sides, info = [asm], None
    if copies >= 2:
        import earring as E
        score = E.mirror_score(head)
        mode = pair or ("copy" if score < MIRROR_SAME else "mirror")
        info = {"mode": mode, "mirror_score": round(score, 4), "tripo_generations": 1}
        other = mirror_pair(asm) if mode == "mirror" else asm
        shift = asm.metal().bounding_box()[3] - other.metal().bounding_box()[0] + E.PAIR_GAP
        move = lambda ms: [(n, m.translate([shift, 0, 0])) for n, m in ms]  # noqa: E731
        sides.append(Assembly([p.moved((shift, 0, 0)) for p in other.parts], move(other.rings), other.joints,
                              move(other.findings), other.bought, other.notes))
    layout, x = [], 0.0
    for i, side in enumerate(sides):  # one block of castings per copy, side by side
        block = layout_parts(side.cast_groups(), origin=(x, 0.0))
        for p in block:
            p.name = p.name if len(sides) == 1 else f"E{i + 1} {p.name}"
        layout += block
        x = max(p.man.bounding_box()[3] for p in block) + COPY_GAP
    piece = Piece(sides, layout, [dict(b, qty=b.get("qty", 1) * len(sides)) for b in asm.bought], info)
    want, got = sum(len(s.parts) for s in sides), len(solid_bodies(piece.flat))
    if got != want:
        raise PartsError("assemble", asm.parts[0].name, f"{got} bodies in the casting layout for {want} parts")
    return piece


def carried_groups(spec, parts: list, copies: int = 1) -> list:
    """Indexes of the reading's stone groups that sit in the engineered parts, not in the sculpted root. The two lists
    are read separately and disagree (CB16: 4 pear "pendant drops" in the stones, 7 round drops in the parts), so a
    group belongs to the parts when its detail names one of their kinds ("drops", "bars", "links"), or when its cut
    and count are those of the drops (per copy or over the pair)."""
    kinds, drops = set(), {}
    for p in parts:
        if p.get("build") == "engineered" and not is_bail(p):
            kinds |= set(p["shape"].split("_")) - {"pave"}
        if p.get("shape") == "drop":
            cut = p.get("stone", "pear")
            drops[cut] = drops.get(cut, 0) + 1
    out = []
    for i, g in enumerate(spec.stones):
        words = {w.rstrip("s") for w in re.findall("[a-z]+", (g.setting_detail or "").lower())}
        n = drops.get(g.shape)
        if g.role in ("accent", "side") and (words & kinds or (n and g.count in (n, n * copies))):
            out.append(i)
    return out


def head_reading(spec, rec, stones, parts: list, copies: int = 1) -> tuple:
    """(spec, rec, stones) of the sculpted root alone, so the job seats no drop's stone in it: the carried groups
    taken out of the reading, the recommendation and the stone rules together."""
    import copy
    out = set(carried_groups(spec, parts, copies))
    if not out:
        return spec, rec, stones
    keep = lambda xs: [x for i, x in enumerate(xs) if i not in out]  # noqa: E731
    spec, rec = copy.copy(spec), copy.copy(rec)
    spec.stones = keep(spec.stones)
    if rec is not None:
        rec.stones = keep(rec.stones)
    if stones is not None:
        stones = dict(stones, rules=keep(stones["rules"]))
    return spec, rec, stones


def order_part_stones(piece: Piece, spec, parts: list, stone_type: str, karat: int) -> None:
    """Gives every stone of the engineered parts, hanging and laid out, what the head's stones get from the stone
    policy (engine/stone_policy.py): the ordered material, its density and the cast-in-place answer of its own cut, size,
    setting and colour. The colour is that of the carried reading group of its cut, else of the first carried group.
    Inlay cells keep their own material."""
    import factory_notes as FN
    import stone_policy as SP
    carried = [spec.stones[i] for i in carried_groups(spec, parts, copies_of(spec))]
    colours = {g.shape: g.colour for g in carried}
    other = carried[0].colour if carried else "colourless"
    delivered = [p for side in piece.sides for p in side.parts] + piece.layout
    stones = {id(s): s for p in delivered if p.build == "engineered" for s in p.stones}
    for s in stones.values():
        if s.material != "diamond":  # an inlay: parts carry their own colour as the material
            continue
        colour = SP.COLOUR_ALIASES.get(colours.get(s.shape, other), colours.get(s.shape, other))
        rules = SP.construction_rules(stone_type, FN.POLICY_CUT.get(s.shape, s.shape), float(s.dims[-1]), karat,
                                      s.setting, stone_colour=colour)
        s.material = rules["export_stone"]["material"]
        s.extra.update(rules["export_stone"]["extra"], colour=colour)


def stone_rows(piece: Piece, head_rows: list) -> list:
    """Spec-sheet rows of the whole order: the root's rows (`head_rows`, one copy's) and the stones the engineered
    parts carry (after `order_part_stones`), grouped by what the sheet says of them; both counted over every copy."""
    groups, copies = {}, len(piece.sides)
    for p in piece.sides[0].parts:
        for s in p.stones if p.build == "engineered" else ():
            key = (s.shape, tuple(round(float(v), 3) for v in s.dims), s.setting, s.material,
                   s.extra.get("colour"), bool(s.extra.get("cast_in_place")))
            groups[key] = groups.get(key, 0) + copies
    return [dict(r, count=r["count"] * copies) for r in head_rows] + [
        {"role": "side", "shape": shape, "count": n, "size_mm": [dims[0], dims[-1]], "setting": setting,
         "material": material, "colour": colour, "cast_in_place": cast, "seat": "built with its part (engine/parts.py)"}
        for (shape, dims, setting, material, colour, cast), n in groups.items()]


def attach_to_wear(head: m3d.Manifold, parts: list, spec, karat: int) -> tuple[m3d.Manifold, list, list, list]:
    """What the piece is worn on when its part graph names no bail or post: the category's own finding
    (nonring.earring_finding / pendant_bail, as a one-piece job). Returns (head, bought findings placed, bought,
    factory notes)."""
    import earring as E
    import nonring as N
    import pendant as P
    root = next(p for p in parts if not p.get("parent"))["id"]
    worn = any(p.get("parent") == root and (is_bail(p) or p.get("joint") == "post") for p in parts)
    if N.category_of(spec) == "earring":
        if worn:
            return head, [], [], []
        e = E.make_earring(head, finding=N.earring_finding(spec), pair="copy", karat=karat)
        return e.left, e.findings[:len(e.findings) // 2], [dict(b, qty=1) for b in e.bought], list(e.notes)
    chain = [] if any(p.get("joint") == "chain" for p in parts) else [P.chain_note(karat=karat)]
    if worn:
        return head, [], chain, []
    p = P.make_pendant(head, bail=N.pendant_bail(spec), karat=karat)
    return p.metal, [(f.name, f.manifold()) for f in p.findings if not f.cast], \
        [b for b in p.bought if not b["item"].startswith("chain")] + chain, list(p.notes)


def build_from_reading(head: m3d.Manifold, parts: list, spec, karat: int = 18, head_stones: list | None = None) -> Piece:
    """`build_piece` for a customer job: the head from `sculpted_head` (its own stones seated), the reading's part
    graph, and the category's finding when the graph has none. Earrings come out as the pair."""
    head, placed, bought, notes = attach_to_wear(head, parts, spec, karat)
    piece = build_piece(head, parts, karat, head_stones, copies_of(spec), findings=placed, bought=bought)
    piece.sides[0].notes.extend(n for n in notes if n not in piece.sides[0].notes)
    return piece


# The three steps of engine/job.py non_ring_geometry (job.Steps: result, report). An error in any of them stops the job.

def step_part_graph(spec):
    parts = part_graph(spec)
    return parts, {"parts": [{k: p.get(k) for k in ("id", "build", "shape", "parent", "joint")} for p in parts],
                   "stones_in_parts": [{"shape": g.shape, "count": g.count, "detail": g.setting_detail} for g in
                                       (spec.stones[i] for i in carried_groups(spec, parts, copies_of(spec)))]}


def step_sculpted_part(mesh, cp, parts, karat):
    """The sculpted root out of the trimmed AI mesh. cp: nonring.CastPart, for the frame it turned the scene into."""
    man = S.trimesh_to_manifold(mesh).transform(front_transform(cp.transform))
    head, rep = sculpted_head(man, parts, int(karat.rstrip("k")))
    return S.manifold_to_trimesh(head), rep


def step_assemble(head, gems, head_rows, parts, spec, stone_type, karat):
    """((castings laid out flat, gems in them, stone rows, bought, the hang), report). spec: the whole reading."""
    k = int(karat.rstrip("k"))
    piece = build_from_reading(S.trimesh_to_manifold(head), parts, spec, k, gems)
    order_part_stones(piece, spec, parts, stone_type, k)
    rows, rep = stone_rows(piece, head_rows), piece.report()
    report = rep | {"bought": piece.bought, "cast_bodies": rep["bodies"], "stones": rows}
    return (S.manifold_to_trimesh(piece.flat), piece.stones, rows, piece.bought,
            S.manifold_to_trimesh(piece.hang())), report


def copies_of(spec) -> int:
    """How many finished pieces one order delivers: earrings are sold as the pair (earring.make_earring)."""
    return 2 if spec.piece.category == "earring" else 1


# --- 7. Per-part judging (#96 rule) -------------------------------------------------------------------------

SIL_AGREE = 0.49  # lowest assembled-silhouette IoU among the bench's MATCH designs (CB18, results.json)


def judge_piece(assembled: dict, parts: list, agreement: dict) -> dict:
    """Design verdict of a multi-part piece. The vision rubric scores the assembled hang AND every distinct part
    type on its own close-up (judge.aggregate_parts: mean per criterion, minimum piece_type). A MATCH needs both
    to be MATCH and the geometry to agree (issue #96): every part of the graph built, every casting watertight and
    castable, the assembled silhouette ≥ SIL_AGREE; otherwise it is capped at PARTIAL."""
    import judge as J
    va = J.VisionJudgment({k: assembled[k] for k in J.RUBRIC_CRITERIA}, assembled.get("verdict", ""),
                          assembled.get("reason", ""), "claude-session")
    vp = J.VisionJudgment(J.aggregate_parts(parts), "", "", "claude-session", parts=list(parts))
    order = [J.DIFFERENT, J.PARTIAL, J.MATCH]
    v = min(J.rubric_verdict(va), J.rubric_verdict(vp), key=order.index)
    agree = all(agreement.values())
    if v == J.MATCH and not agree:
        v = J.PARTIAL
    return {"verdict": v, "assembled": {"verdict": J.rubric_verdict(va), "weighted": round(va.weighted, 3)},
            "parts": {"verdict": J.rubric_verdict(vp), "weighted": round(vp.weighted, 3),
                      "scores": {k: round(x, 2) for k, x in vp.scores.items()}},
            "agreement": agreement, "geometry_agrees": agree}


# --- 8. Hinged links (CB23: a line of cluster links, each hinged to the next) ------------------------------

def _rot_z(deg: float) -> list:
    return [0, 0, float(deg)]


RIVET = {"pin": B.STATION["pin_d"], "wall": (B.STATION["eye_od"] - B.STATION["pin_d"] - 0.21) / 2}  # GLBR-0020


def cluster_link(stones: list, pitch: float, karat: int = 18, hinge_len: float = 6.0, bar: float = 1.0,
                 bar_t: float = 0.8) -> dict:
    """One cluster link of a hinged line bracelet, links along +X. Every stone sits in its own basket
    (bracelet.basket: GLBR-0020 frames + prongs) on gallery bars (0.8 thick); under them, posts carry a pair of
    hinge leaves (findings.hinge_knuckles at the GLBR-0020 rivet scale: pin 0.8, eye 2.5) whose axis runs
    across the bracelet BELOW the gallery, so the stones can fill the whole pitch as in a cluster line:
    leaf A (outer knuckles) at +pitch/2, leaf B (middle knuckle) at −pitch/2; link i's leaf A interleaves with
    link i+1's leaf B on a bought pin. The neighbours' knuckles are cut out of the link with
    findings.knuckle_clearance_cutter (≥ 0.3 + margin all round). stones: [{shape, L, W, x, y, rot}].
    Returns {'man', 'stones' (export.Stone), 'pin', 'knuckles', 'dims'}."""
    a, b, pin = F.hinge_knuckles(hinge_len, 3, karat, axial_gap=CL + MARGIN, **RIVET)
    od = a.dims["od"]
    zc = -od / 2 - 0.1  # the knuckles hang just under the gallery (z < 0)

    def placed(f, x):  # knuckles along X → along Y at x
        return f.manifold().rotate([0, 0, 90]).translate([float(x), 0.0, zc])

    A, Bm = placed(a, pitch / 2), placed(b, -pitch / 2)
    parts, out = [], []
    for st in stones:
        bk = B.basket(st["shape"], st["L"], st["W"], karat).rotate(_rot_z(st.get("rot", 0)))
        parts.append(bk.translate([st["x"], st["y"], 0.0]))
        r = math.radians(st.get("rot", 0))
        out.append(Stone(st["shape"], (st["L"], st["W"]) if st["shape"] != "round" else (st["L"],),
                         (st["x"], st["y"], 2.6 + 0.15), (0, 0, 1), "prong", (math.cos(r), math.sin(r), 0.0)))
    # gallery bars from the centre to every stone and to the top of each own knuckle's post
    kl = a.dims["knuckle_len"]
    yo = hinge_len / 2 - kl / 2  # outer knuckle centres (leaf A); leaf B's middle knuckle at y = 0
    posts = [(pitch / 2 - od / 2 + 0.2, y) for y in (-yo, yo)] + [(-pitch / 2 + od / 2 - 0.2, 0.0)]
    for x, y in [(s["x"], s["y"]) for s in stones] + posts:
        L = math.hypot(x, y)
        if L < 1e-6:
            continue
        parts.append(m3d.Manifold.cube([L, bar, bar_t]).translate([0, -bar / 2, 0])
                     .rotate([0, 0, math.degrees(math.atan2(y, x))]))
    # posts: from the gallery down onto the knuckle (each spans its knuckle's length, inside its own leaf)
    for (x, y), side in zip(posts, (1, 1, -1)):
        xk = side * pitch / 2
        parts.append(m3d.Manifold.cube([abs(xk - x) + 0.3, kl * 0.8, bar_t - zc]).translate(
            [min(x, xk) - (0.15 if side > 0 else 0.15), y - kl * 0.4, zc]))
    body = m3d.Manifold.batch_boolean(parts, m3d.OpType.Add)
    # the neighbours' knuckles: link i+1's leaf B sits at +pitch/2, link i−1's leaf A at −pitch/2
    cut_left = F.knuckle_clearance_cutter(F.Finding("a", "hinge_knuckles", True, a.dims, a.manifold()), CL + MARGIN) \
        .rotate([0, 0, 90]).translate([-pitch / 2, 0, zc])
    cut_right = F.knuckle_clearance_cutter(F.Finding("b", "hinge_knuckles", True, b.dims, b.manifold()), CL + MARGIN) \
        .rotate([0, 0, 90]).translate([pitch / 2, 0, zc])
    # the pin bore of the own knuckles stays open through the posts
    bore = m3d.Manifold.cylinder(hinge_len + 2, a.dims["hole"] / 2, a.dims["hole"] / 2, 48).rotate([90, 0, 0])
    bores = [bore.translate([x, hinge_len / 2 + 1, zc]) for x in (pitch / 2, -pitch / 2)]
    body = m3d.Manifold.batch_boolean([body - cut_left - cut_right, A, Bm], m3d.OpType.Add) - bores[0] - bores[1]
    return {"man": body, "stones": out, "pin": pin, "knuckles": (A, Bm),
            "dims": {"pitch": pitch, "hinge": a.dims, "knuckle_od": round(od, 2), "stones": len(stones),
                     "bar": (bar, bar_t), "hinge_axis_z": round(zc, 2)}}


def hinged_line(link: dict, length_mm: float, karat: int = 18) -> dict:
    """The ordered length by repeating ONE identical link (never scaled; bracelet.py rule) + a box clasp
    (findings.box_clasp) sized to the hinge width. Returns the cast parts laid out flat, an assembled preview of
    4 links with its clearance, and the bought pins."""
    p = link["dims"]["pitch"]
    clasp = F.box_clasp(link["dims"]["hinge"]["length"] - F.RULES["box_width_add"], karat)
    clasp_len = clasp["dims"]["box"][0] + clasp["dims"]["wall"] + 0.6 + CL
    n = max(1, round((length_mm - clasp_len) / p))
    preview = [link["man"].translate([i * p, 0, 0]) for i in range(4)]
    gap = sibling_gaps(preview, 2.0)
    parts = [Part(f"link {i + 1:02d}", "link", link["man"], stones=list(link["stones"])) for i in range(n)]
    parts += [Part("clasp box", "clasp", clasp["box"].manifold()), Part("clasp tongue", "clasp", clasp["tongue"].manifold())]
    pins = dict(link["pin"].bought, qty=n - 1)
    return {"n": n, "length_mm": round(n * p + clasp_len, 2), "parts": parts, "preview": preview,
            "preview_gap_mm": gap, "pins": pins, "clasp": clasp["dims"], "notes": clasp["notes"]}


# --- 9. Pavé on the sculpted part (engine/surface_pave.py, #95) ---------------------------------------------

SLIVER_MM = 1e-3  # boolean slivers below this are collapsed (manifold3d simplify keeps the topology)
PAVED_FACES = DELIVER_FACES // 2  # face budget of the paved part, a deliverable (ledger #57); a pair stays in budget
# face budget of a sculpted part before its pavé is rebuilt: the kept sculpt (back, face, unpaved band) is delivered, so it
# is reduced only above the engine's 500 k mesh budget. Measured on CB16 (324 k faces, 317 stones, #280): 3.6 GB in the
# pavé, 6.2 GB with castability, since bead pins follow seats.bead_tess (at 5 deg beads the same run took 13.9 GB, OOM)
PAVE_FACES = 500_000


def pave_sculpted(man: m3d.Manifold, stone_d: float = 1.0, above: float = 0.0, front_only: bool = False,
                  skin: float = 0.9, keepout: list | None = None) -> tuple[m3d.Manifold, list, dict]:
    """Rebuild the pavé Tripo melted on a sculpted head (surface_pave: rules-only packing on the curved surface,
    seats 0.33 × D under the melted stone tops, beads, skin): over every outward-facing surface above
    `above` × the part's height from its bottom (leaving the bottom band where the eyes go), the front half only
    with `front_only`, and outside every `keepout` disc ((centre, radius) from face_features: the eye and nose
    settings). Returns (paved manifold, export.Stone list, the surface_pave report)."""
    import surface_pave as SP
    if man.num_tri() > PAVE_FACES:  # a 500 k-face Tripo head at the old 0.05 rad beads ran 32 GB out of memory (#68 run 7)
        import repair as R
        man, _ = R.decimate_clean(man, PAVE_FACES)
    tm = S.manifold_to_trimesh(man)
    lo, hi = tm.bounds
    c = (lo + hi) / 2
    y0 = lo[1] + above * (hi[1] - lo[1])

    def region(p):
        ok = (p[:, 1] > y0) & clear_of(p, keepout)
        return ok & (p[:, 2] > c[2]) if front_only else ok

    def outward(p):
        v = p - c
        return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)

    reg = SP.SurfaceRegion(tm, region, spacing=0.08, smooth=1.0, outward=outward)
    st = SP.surface_pave(reg, stone_d, skin=skin, back="keep")
    tri = {k: sum(m.num_tri() for m in getattr(st, k)) for k in ("bases", "cutters", "retainers", "post_cutters")}
    print(f"pave_sculpted: {len(st.stones)} stones on {man.num_tri()} faces; setting faces {tri}", flush=True)
    paved, chips = SP.apply(man, [st])
    print(f"pave_sculpted: applied → {paved.num_tri()} faces", flush=True)
    # 1 µm: removes the boolean slivers that castability's vertex weld (5 decimals) turns into non-manifold edges
    # (CB16: the paved head read as a 4227 mm² open surface with 436 non-manifold edges, #68 run 15)
    paved = paved.simplify(SLIVER_MM)
    paved = S.one_casting(paved, 'pave_sculpted', refuse=False)
    dec = {}
    if paved.num_tri() > PAVED_FACES:  # repair.decimate_clean keeps every bead attached (same shells) or skips
        import repair as R
        paved, dec = R.decimate_clean(paved, PAVED_FACES, max_volume_change=0.02)
    stones = []
    for d, fr, kind in st.stones:
        n = fr[:3, 2]
        stones.append(Stone("round", (float(d),), tuple(fr[:3, 3] + n * S.girdle_level("round", d, kind=kind)), tuple(n), "pave"))
    rep = dict(st.meta.get("report", {}), chips_dropped=chips, stones=len(stones), faces=paved.num_tri(),
               decimated=str(dec.get("decimated", False)))
    return paved, stones, rep


def clear_of(p: np.ndarray, keepout: list | None) -> np.ndarray:
    """Mask of the points (n, 3) outside every keepout disc (centre, radius)."""
    ok = np.ones(len(p), bool)
    for centre, r in keepout or []:
        ok &= np.linalg.norm(p - np.asarray(centre, float), axis=1) > r
    return ok


# --- 9b. Face settings on a sculpted head (eyes, nose: #68 MULTIPART §5) -------------------------------------
# A figurative head reads by its face: CB16/CB17's panthers have pear emerald eyes in closed bezels and an onyx
# nose in an inlay cell. Rebuilt pavé over the whole face erased them (judge details 2). The reading places each
# feature on the photo; face_features finds it on the sculpt, cuts its seat or cell, adds the rim around it, and
# hands surface_pave the keepout discs so no melee lands on the face.

FACE = {
    "bezel_wall": 0.4,  # closed bezel rim (flat, karat-scaled): above the 0.25 collet lip floor, as a 1.5 mm collet
    "bezel_rise": 0.15,  # rim top above the sculpt surface; the table sits `table_drop` below it
    "table_drop": 0.05,
    "cell_wall": 0.5,  # inlay cell rim (flat, karat-scaled): bar_link's onyx / lacquer cells
    "cell_depth": 0.8,  # bar_link's cell depth
    "keepout_gap": 0.3,  # pavé girdles stay this far outside a rim
    "probe": 0.5,  # rays this far apart (× the feature's half size) give the surface normal
}


def feature_outline(shape: str, L: float, W: float, n: int = 96) -> np.ndarray:
    """Outline (n, 2) of a face feature, length along +x, centred: any seats.FANCY_SHAPES cut, or a 'triangle'
    (an inlay cell, its point at +x, corners rounded 0.15)."""
    if shape != "triangle":
        return S.stone_outline(shape, L, W, n)
    from shapely.geometry import Polygon
    r = 0.15
    poly = Polygon([(L / 2, 0), (-L / 2, W / 2), (-L / 2, -W / 2)]).buffer(-r).buffer(r, quad_segs=8)
    o = np.asarray(poly.exterior.coords)[:-1]
    o = (o - (o.min(0) + o.max(0)) / 2) / np.ptp(o, 0) * [L, W]  # the rounded corners back to L × W
    return S._ccw(o)


def _prism(outline, grow: float, z0: float, z1: float) -> m3d.Manifold:
    cs = m3d.CrossSection([np.asarray(outline, float).tolist()])
    if grow:
        cs = cs.offset(grow, m3d.JoinType.Round, 2.0, 48)
    return m3d.Manifold.extrude(cs, z1 - z0).translate([0, 0, z0])


def face_point(tm, u: float, v: float, size: float):
    """The sculpt's front surface (+Z) at (u, v) of its bounding box (u −1 … 1 left → right, v 0 … 1 top → bottom,
    as read on the photo): the first hit of a ray from the front, the normal fitted on a ring of probe rays
    `FACE['probe']` × size around it. None when the ray misses."""
    lo, hi = tm.bounds
    x = (lo[0] + hi[0]) / 2 + u * (hi[0] - lo[0]) / 2
    y = hi[1] - v * (hi[1] - lo[1])
    r = FACE["probe"] * size
    ang = np.linspace(0, 2 * np.pi, 8, endpoint=False)
    xy = np.r_[[[x, y]], np.c_[x + r * np.cos(ang), y + r * np.sin(ang)]]
    org = np.c_[xy, np.full(len(xy), hi[2] + 5.0)]
    loc, idx, _ = tm.ray.intersects_location(org, np.tile([0, 0, -1.0], (len(org), 1)), multiple_hits=False)
    if not len(idx) or 0 not in idx:
        return None
    centre = loc[list(idx).index(0)]
    if len(loc) >= 4:  # plane through the hits: its normal, turned to the front
        q = loc - loc.mean(0)
        n = np.linalg.svd(q)[2][2]
        n = n if n[2] > 0 else -n
    else:
        n = np.array([0, 0, 1.0])
    return centre, n / np.linalg.norm(n)


def face_features(man: m3d.Manifold, features: list, karat: int = 18, pave_stone: float = 1.0) -> dict:
    """Locate the face features of a sculpted head and build their settings. Each feature (a dict from the
    reading): kind 'stone' (a cut in a closed bezel: shape, L, W, stone_type) or 'inlay' (a cell: shape, L, W,
    material), or 'plain' (a polished area the photo shows unset, e.g. the ears: pavé keepout only), at (u, v) on
    the photo's head box, its length axis turned `angle_deg` in the face plane (0 = +x).
    Returns {'bases', 'cutters', 'stones' (export.Stone), 'keepout' [(centre, r)], 'report'}; apply_face adds the
    bases then cuts the cutters, after the pavé."""
    tm = S.manifold_to_trimesh(man)
    out = {"bases": [], "cutters": [], "stones": [], "keepout": [], "report": []}
    for f in features:
        L, W = float(f["L"]), float(f["W"])
        hit = face_point(tm, f["u"], f["v"], max(L, W) / 2)
        if hit is None:
            out["report"].append({"id": f.get("id"), "placed": False})
            continue
        p, n = hit
        if f["kind"] == "plain":  # no setting: the melee only keeps off it (a paved thin ear webs at 0.11, CB17)
            out["keepout"].append((tuple(p), max(L, W) / 2 + FACE["keepout_gap"] + pave_stone / 2))
            out["report"].append({"id": f.get("id"), "placed": True, "kind": "plain", "size_mm": [L, W],
                                  "at": np.round(p, 2).tolist()})
            continue
        a = math.radians(f.get("angle_deg", 0.0))
        frame = S.frame_at(p, n, [math.cos(a), math.sin(a), 0.0])
        outline = feature_outline(f["shape"], L, W)
        if f["kind"] == "stone":
            wall = F.karat_value(FACE["bezel_wall"], "flat", karat)
            shape = f["shape"]
            zg = S.fancy_girdle_height(shape, W)
            crown = W / 2 * (1 - S.GEM["table"]) * math.tan(math.radians(S.GEM["crown_deg"]))
            above = zg + S.GEM["girdle"] * W + crown  # table over the seat plane
            seat = S.offset_frame(frame, dz=-above - FACE["table_drop"])
            pav = S.pavilion_depth(shape, W)
            rim = _prism(outline, wall, -pav - 0.3, above + FACE["table_drop"] + FACE["bezel_rise"])
            out["bases"].append(S.place(rim, seat))
            out["cutters"].append(S.place(S.fancy_seat_cutter(shape, L, W, pav + 0.5, S.RULES["hole_ratio"],
                                                             clearance=2.0), seat))
            girdle = seat[:3, 3] + n * S.girdle_level(shape, W)
            out["stones"].append(Stone(shape, (L, W), tuple(girdle), tuple(n), "bezel", tuple(frame[:3, 0]),
                                       f.get("stone_type", "diamond")))
        elif f["kind"] == "inlay":
            wall = F.karat_value(FACE["cell_wall"], "flat", karat)
            depth = f.get("depth", FACE["cell_depth"])
            out["bases"].append(S.place(_prism(outline, wall, -depth - 0.3, FACE["bezel_rise"]), frame))
            out["cutters"].append(S.place(_prism(outline, 0.0, -depth, 3.0), frame))
            floor = p - n * depth
            out["stones"].append(Stone(f["shape"], (L, W), tuple(floor), tuple(n), "inlay", tuple(frame[:3, 0]),
                                       f.get("material", "onyx")))
        else:
            raise ValueError(f"face feature kind {f['kind']!r}: 'stone', 'inlay' or 'plain'")
        r = max(L, W) / 2 + wall + FACE["keepout_gap"] + pave_stone / 2
        out["keepout"].append((tuple(p), r))
        out["report"].append({"id": f.get("id"), "placed": True, "kind": f["kind"], "shape": f["shape"],
                              "size_mm": [L, W], "wall": wall, "at": np.round(p, 2).tolist(),
                              "normal": np.round(n, 3).tolist()})
    return out


def apply_face(man: m3d.Manifold, face: dict) -> m3d.Manifold:
    """The feature rims added, then their seats and cells cut; the largest body kept (a rim never floats)."""
    if face["bases"]:
        man = m3d.Manifold.batch_boolean([man, *face["bases"]], m3d.OpType.Add)
    if face["cutters"]:
        man = m3d.Manifold.batch_boolean([man, *face["cutters"]], m3d.OpType.Subtract)
    man = man.simplify(SLIVER_MM)
    return S.one_casting(man, 'apply_face', refuse=False)


# --- 10. Open back (cast heads are shells, not blocks) ---------------------------------------------------

def open_back(man: m3d.Manifold, wall: float = 1.0, pitch: float = SEG_PITCH) -> tuple[m3d.Manifold, dict]:
    """Hollow a sculpted part from the back, as designers cast figurative heads (CONVENTIONS §1: open backs, no
    sealed hollow): the core ≥ `wall` inside the surface is carved out from the back face (−Z) up to its front,
    so every wall keeps ≥ `wall` and the cavity opens to the back. A solid Tripo head is a block: its pavé
    gave the flow check 41 hot spots (CB17, more than any proven file) and CB16 weighed 70 g of 18k."""
    occ, lo = voxels(man, pitch)
    core = ndimage.distance_transform_edt(occ) > wall / pitch
    cols = core.any(2)
    if not cols.any():
        return man, {"hollowed": False}
    # the opening: a tunnel from the back face to the core, inside the core's footprint shrunk by 2 × wall so the
    # rim keeps its wall where the back surface curves in
    foot = ndimage.binary_erosion(cols, iterations=max(1, int(round(2 * wall / pitch))))
    zmin_core = np.where(cols, np.argmax(core, axis=2), occ.shape[2])
    k = np.arange(occ.shape[2])[None, None, :]
    carve = core | (foot[:, :, None] & (k <= zmin_core[:, :, None]))
    cutter = _boxes(carve, lo, pitch)  # the grid has 2 empty voxels behind the part: the tunnel opens through
    out = (man - cutter).simplify(SLIVER_MM)
    out = S.one_casting(out, 'open_back', refuse=False)
    return out, {"hollowed": True, "wall": wall, "volume_before": round(man.volume(), 1),
                 "volume_after": round(out.volume(), 1)}


def mirror_complete(man: m3d.Manifold, half_height: float | None = None) -> tuple[m3d.Manifold, dict]:
    """Complete a symmetric part that image-to-3D returned cut along a horizontal line (CB10: both a single-image
    and a multiview generation stopped at the medallion's diameter): mirror the band of `half_height` above the
    flat bottom edge (default: half the part's width) about that edge and union. Only for a part the reading
    calls mirror-symmetric about that axis; what hangs above the band (a bail) is not mirrored."""
    bb = np.asarray(man.bounding_box())
    y0 = bb[1]
    h = half_height or (bb[3] - bb[0]) / 2
    band = man.trim_by_plane([0, -1, 0], -(y0 + h))  # keep y ≤ y0 + h
    mirrored = band.mirror([0, 1, 0]).translate([0, 2 * y0, 0])
    out = man + mirrored.translate([0, 0.02, 0])  # 0.02 overlap at the seam so the union is one body
    out = S.one_casting(out, 'mirror_complete', refuse=False)
    return out, {"mirrored_band_mm": round(h, 2), "seam_y": round(float(y0), 2)}
