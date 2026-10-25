"""Recognize and rebuild (issue #194, founder ledger #52: "this looks horrible").

The Phase 3 job used to keep the Tripo mesh as the visible ring, so its lumpy surface, blob pavé and soft edges
shipped. A designer builds the standard parts of a ring from clean primitives and sculpts only what no primitive
gives. This module does the same: from the DesignSpec reading, every part the building-block library covers is
rebuilt as clean parametric CAD, with proportions taken from the reading, the recommendation and the Tripo mesh:

- the head: a bezel-set centre in a bead-set halo over a windowed gallery (head.halo / head.bezel), or a centre on
  claws (round on round claws, princess and other cornered cuts on V-claws) over a basket with a gallery rail;
- the shank: `shank.make_shank` at the exact ordered ID with the measured width and thickness, and the read
  profile (flat, D, knife...);
- pavé rows on the shoulders: `seats.pave_field` rail rows, a seat, a through-hole (the light holes on the inside
  of the band) and shared beads per stone;
- a bypass band round a leaf (shank.bypass with a cluster, motif leaf or none): the band's two arms drift apart
  across the finger to meet the tips of a marquise leaf laid diagonally over the top; the leaf is a polished frame
  round a plate of bead-set stones in staggered rows (`bypass_leaf`);
- an openwork butterfly (motif butterfly, its stones on the wing outlines): four pear-shaped wing outlines meeting
  at the body, swept as polished ribbons over the band's top, the outlined wings' ribbons carrying a row of
  bead-set stones (`butterfly_outline`).

The Tripo mesh is never part of a rebuilt ring: it gives the head height above the finger, the head's footprint and
the shank's width and thickness. Parts no block covers (sculpted figures, organic motifs) are not handled here:
`plan` reports them, and the job keeps the AI form for them (smoothed and gauge-enforced, `smooth_sculpt`).

    plan(spec)                                  → which blocks the reading needs, and what is not covered
    rebuild(mesh, spec, rec, rules, karat, id)  → (metal mesh, export.Stone list, stone rows, report)

All dimensions are mm; the frame is the job's canonical frame (bore centre at the origin, finger axis Y, head +Z).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seats as S  # noqa: E402
from seats import GEM, RULES, Setting, StoneSlot  # noqa: E402

# heads and shanks this module builds
HEADS = {"head.halo": "halo", "head.bezel": "bezel", "head.prong_4": "claws", "head.prong_6": "claws",
         "head.prong": "claws", "head.solitaire": "claws", "head.cathedral": "claws"}
SHANKS = {"shank.plain", "shank.pave", "shank.tapered", "shank.euro", "shank.knife_edge", "shank.channel"}
PROFILES = {"profile.flat": "flat", "profile.d_shape": "d", "profile.knife": "knife", "profile.euro": "euro",
            "profile.comfort": "comfort"}
CLAWED = {"prong"}
CORNERED = {"princess", "radiant", "asscher", "emerald", "cushion"}

# --- design rules (CONVENTIONS §2-§4 and the bench-setting knowledge base) -----------------------------------
BEZEL_WALL = 0.6  # bezel wall at the girdle: ≥ the karat bezel minimum (0.45), a designer's full bezel 0.6-0.8
BEZEL_OVER_GIRDLE = 0.35  # the wall stands this far over the girdle top (rubbed over by the setter)
BEZEL_BEVEL = 0.3  # 45° bright-cut bevel on the inside of the bezel top: the stone reads through a crisp edge
HALO_GAP = 0.12  # between the bezel wall and the halo girdles
HALO_RIM = 0.45  # metal outside the halo girdles (the outer bead circle sits on it)
HALO_PLATE = 1.1  # halo plate thickness (rg168 0.95; a 1.6 halo stone's pavilion needs ~0.75)
HALO_BEAD_GAP = 0.18  # the smallest girdle-to-girdle gap of a bead-set halo (beads stand in the gaps)
GALLERY_WALL = 0.8  # the skirt under a halo: two frames 0.8-1.3 thick (CONVENTIONS §3)
GALLERY_WINDOWS = 8
GALLERY_CLEAR_DEG = 40  # no window within this of the shank's direction
GALLERY_WINDOW = 0.65  # window height / skirt height
CULET_CLEAR = 0.4  # the centre's culet stays this far above the shank
CULET_TO_FINGER = 1.0  # a low head's culet sinks into the shank top, this far over the finger (rec 0.8, min 0.5)
# a halo or bezel head sits low: the designer's halo clears the shank by under a millimetre (H1's photo: the halo
# rests on the shoulders), while Tripo's heads come out tall (H1 9.3 mm above the finger, the top of CONVENTIONS'
# 3.8-8.5); the girdle goes no higher than this over the lowest girdle the culet allows
HEAD_LIFT_MAX = 0.3
# flush bead setting (#194 review: H1's halo and H3's wings stood their stones between 0.75 mm posts, the beads 0.5
# over the tables): every block's girdle tops sit BEAD_FLUSH under the metal and its beads stop BEAD_PROUD over the
# tables, so the stones read as a row level with the metal, held by small domes
BEAD_FLUSH = 0.03
BEAD_PROUD = 0.05
SHOULDER_GAP = 0.6  # metal between the head's foot and the first shoulder stone
RAIL_EDGE = 0.25  # metal outside the rail beads on each side of a pavé shank
RAIL_SINK = 0.18  # × stone: a shoulder row's seat plane under the band surface
CLAW_OVER_GIRDLE = 0.35  # claw tips over the girdle top: they fold over the crown
BASKET_RAIL = 0.8  # the gallery wire of a claw basket (Ring021: 1.1 at 0.55 above the finger, here thinner)
# bypass leaf (H2 kind): a leaf frame 0.6 wide standing over a plate of melee, laid at LEAF_ANGLE across the band
LEAF_ANGLE = 22.0  # deg from the band's direction
LEAF_FRAME = 0.6  # frame width (a polished ribbon, CONVENTIONS §3 frames 0.8-1.3 thick)
LEAF_FRAME_OVER = 0.15  # frame top over the plate top (about level with the flush stones' tables: it frames, never hides)
LEAF_RATIO = 2.2  # marquise length / width
LEAF_TIP_MIN = 0.8  # the smallest tip filler stone (melee steps from 0.8)
LEAF_PLATE_TOP = 1.0  # plate top over the band's top surface
LEAF_PLATE_UNDER = 0.55  # plate and frame reach this far under the band's top surface
LEAF_STONE_WALL = 0.12  # girdle to frame
BYPASS_DRIFT_DEG = 75.0  # the arms start drifting towards the leaf tips this far from the top
BYPASS_W, BYPASS_T = 1.7, 1.2  # band width and thickness (thin fashion 1.0 x 1.3-1.6, CONVENTIONS §2)
# butterfly (H3 kind): (length, width, direction deg from the band's direction) of the upper and lower wings, the
# body along the finger; outlined (pavé) wings on one side, plain on the other, as the reading says
WINGS = ((7.2, 5.6, 40.0), (5.4, 4.3, -50.0))
WING_RIBBON = 0.75  # plain wing ribbon, top width
WING_TOP, WING_UNDER = 0.8, 0.4  # ribbon top over the band's top surface; how far under it the wall reaches
WING_ROLL = -12.0  # the butterfly turned on the band (the photo's view)
WING_SEAT_FLOOR = 0.35  # metal a wing seat leaves under it (CONVENTIONS §4 floors 0.25-0.40)
WING_BODY_CLEAR = 1.3  # no stone this close to the body, where the four outlines meet


# ---------------------------------------------------------------------------------------------------------
# What the reading asks for
# ---------------------------------------------------------------------------------------------------------

def _val(v):
    return v.value if hasattr(v, "value") else v


def plan(spec) -> dict:
    """{'head': kind | None, 'shank': section | None, 'pave': [stone group indices on the shank],
    'covered': bool, 'not_covered': [reasons]}: whether every part of this reading is a building block."""
    out = {"head": None, "shank": None, "pave": [], "halo": None, "centre": None, "not_covered": []}
    if spec is None or spec.piece.category != "ring":
        out["not_covered"].append("not a ring reading")
        out["covered"] = False
        return out
    head = getattr(spec, "head", None)
    style = getattr(head, "style", None)
    sh = getattr(spec, "shank", None)
    if _butterfly(spec):
        out["head"], out["shank"], out["centre"] = "butterfly", PROFILES.get(getattr(sh, "profile", None), "flat"), 0
        out["covered"] = True
        return out
    if _bypass_leaf(spec):
        out["head"], out["shank"] = "leaf", "bypass"
        out["centre"] = next(i for i, g in enumerate(spec.stones) if getattr(g, "arrangement", None) == "cluster")
        out["not_covered"] = [f"stone group {g.role} {g.count} x {g.shape} {g.setting}"
                              for i, g in enumerate(spec.stones) if i != out["centre"]]
        out["covered"] = not out["not_covered"]
        return out
    for i, g in enumerate(spec.stones):
        if g.role == "centre" and g.count == 1:
            out["centre"] = i
        elif g.role == "halo":
            out["halo"] = i
        elif g.setting in ("pave", "channel", "flush", "bead") and getattr(g, "arrangement", None) in ("row", "single",
                                                                                                    None):
            out["pave"].append(i)
        else:
            out["not_covered"].append(f"stone group {g.role} {g.count} x {g.shape} {g.setting} "
                                      f"({getattr(g, 'arrangement', None)})")
    c = spec.stones[out["centre"]] if out["centre"] is not None else None
    if c is not None and c.setting == "bezel" and out["halo"] is not None:
        out["head"] = "halo"
    elif c is not None and c.setting == "bezel":
        out["head"] = "bezel"
    elif c is not None and c.setting in CLAWED and out["halo"] is None:
        out["head"] = "claws"
    elif c is not None:
        out["not_covered"].append(f"head {style} with a {c.setting} {c.shape} centre"
                                  + (" and a halo" if out["halo"] is not None else ""))
    else:
        out["not_covered"].append(f"no single centre stone (head {style})")
    if sh is not None and sh.style in SHANKS and not sh.open:
        out["shank"] = PROFILES.get(getattr(sh, "profile", None), "flat")
    else:
        out["not_covered"].append(f"shank {getattr(sh, 'style', None)}{' (open)' if sh is not None and sh.open else ''}")
    if getattr(spec, "openwork", False):
        out["not_covered"].append("openwork motif")
    for m in getattr(spec, "motifs", []) or []:
        out["not_covered"].append(f"motif {m}")
    out["covered"] = not out["not_covered"]
    return out


# ---------------------------------------------------------------------------------------------------------
# Proportions measured on the AI mesh
# ---------------------------------------------------------------------------------------------------------

def measure(mesh: trimesh.Trimesh, target_id: float, bin_deg: float = 3.0) -> dict:
    """Head height above the finger, head footprint (along the finger and across), and the shank section (width
    along the finger, thickness) at the bottom and at the shoulders, on a canonical AI mesh."""
    R = target_id / 2
    V = np.asarray(mesh.vertices, float)
    phi = np.degrees(np.arctan2(V[:, 0], V[:, 2]))  # 0 = head (+Z), ±180 = bottom
    r = np.hypot(V[:, 0], V[:, 2])
    out = {"head_top_mm": float(V[:, 2].max() - R)}

    def section(lo, hi):
        sel = (np.abs(phi) >= lo) & (np.abs(phi) <= hi) & (r > R - 0.3)
        if sel.sum() < 30:
            return None, None
        t = float(np.percentile(r[sel], 98) - R)
        w = float(np.diff(np.percentile(V[sel, 1], [1, 99]))[0])
        return w, t

    out["bottom_w"], out["bottom_t"] = section(165, 180)
    out["shoulder_w"], out["shoulder_t"] = section(95, 125)
    top = V[V[:, 2] > R + 0.6 * (V[:, 2].max() - R)]
    out["head_w_finger"] = float(np.ptp(top[:, 1])) if len(top) else None
    out["head_w_across"] = float(np.ptp(top[:, 0])) if len(top) else None
    return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in out.items()}


# ---------------------------------------------------------------------------------------------------------
# Primitives
# ---------------------------------------------------------------------------------------------------------

def _revolve(profile, segments: int = 192) -> m3d.Manifold:
    """Solid of revolution about +Z from an (r, z) polygon (counter-clockwise in r-z)."""
    pts = [(max(float(r), 0.0), float(z)) for r, z in profile]
    a = 0.5 * sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]))
    if a < 0:
        pts = pts[::-1]
    return m3d.Manifold.revolve(m3d.CrossSection([pts]), segments)


def _flush_sink(d: float) -> float:
    """How far a flush bead-set stone's seat plane lies under the metal surface."""
    return S.girdle_top(d) + BEAD_FLUSH


def _table_over_seat(d: float) -> float:
    return S.girdle_top(d) + d / 2 * (1 - GEM["table"]) * math.tan(math.radians(GEM["crown_deg"]))


def _low_bead(d: float, bd: float, sink: float) -> m3d.Manifold:
    """A domed bead standing on the surface, its top BEAD_PROUD over the table of a stone whose seat plane is
    `sink` under that surface (a bead pin shorter than seats' tall-bead range)."""
    h = max(_table_over_seat(d) - sink + BEAD_PROUD, 0.3 * bd)
    return S.low_bead(round(bd, 4), round(h, 4))


def _frame(z: float, x: float = 0.0, y: float = 0.0) -> np.ndarray:
    f = np.eye(4)
    f[:3, 3] = x, y, z
    return f


def _seat_frame_for_girdle(d: float, girdle_bottom_z: float) -> np.ndarray:
    """The seat-plane frame of a round stone whose girdle bottom sits at girdle_bottom_z (seats' convention)."""
    return _frame(girdle_bottom_z - S.girdle_height(d))


# ---------------------------------------------------------------------------------------------------------
# Heads
# ---------------------------------------------------------------------------------------------------------

def halo_bezel_head(c: float, m: float, n: int, girdle_z: float, foot_z: float, foot_w: float,
                    stone_type: str = "diamond", bezel_wall: float = BEZEL_WALL, floor_z: float = -1e9) -> Setting:
    """A round centre (Ø c) in a full bezel, ringed by n bead-set halo stones (Ø m) on a plate, over a hollow
    windowed gallery skirt that lands on the shank at foot_z with foot_w across (the shank's width there).
    girdle_z: the centre's girdle bottom. Clean revolved solids; every seat a seat cutter with a through-hole.
    floor_z: no cutter reaches below it (a low head's culet sinks into a pocket in the shank top, never through)."""
    zc_top = girdle_z + GEM["girdle"] * c  # girdle top
    crown = c / 2 * (1 - GEM["table"]) * math.tan(math.radians(GEM["crown_deg"]))
    pav = c / 2 * math.tan(math.radians(GEM["pavilion_deg"]))
    r_wall = c / 2 + bezel_wall
    # halo stones: their crown tops under the centre's girdle, their seats in a plate around the bezel
    R_h = max(r_wall + HALO_GAP + m / 2, n * (m + HALO_BEAD_GAP) / (2 * math.pi))
    sink = _flush_sink(m)
    plate_top = girdle_z - 0.15 - _table_over_seat(m) + sink
    plate_bot = plate_top - HALO_PLATE
    r_out = R_h + m / 2 + HALO_RIM
    bezel_top = zc_top + BEZEL_OVER_GIRDLE
    st = Setting(kind="halo_bezel", stone_d=c)
    # bezel tube: vertical outside with a small 45° chamfer at the top outside edge
    ch = 0.2
    bezel = _revolve([(0, plate_bot + 0.2), (r_wall, plate_bot + 0.2), (r_wall, bezel_top - ch),
                      (r_wall - ch, bezel_top), (0, bezel_top)])
    # halo plate: flat top, the outer edge rounded down to the skirt
    plate = _revolve([(0, plate_bot), (r_out - 0.25, plate_bot), (r_out, plate_bot + 0.25), (r_out, plate_top - 0.12),
                      (r_out - 0.12, plate_top), (0, plate_top)])
    # gallery skirt: a frustum from under the plate down to the shank, hollow with windows
    skirt_top_r = r_out - 0.35
    foot_r = max(foot_w / 2, 0.45 * c)
    skirt = _revolve([(0, foot_z - 0.6), (foot_r, foot_z - 0.6), (skirt_top_r, plate_bot + 0.05), (0, plate_bot + 0.05)])
    st.bases += [bezel, plate, skirt]
    # cutters: the centre seat (stone body + clearance) and its light hole, the skirt's hollow, its windows,
    # the bevel inside the bezel lip
    seat = _seat_frame_for_girdle(c, girdle_z)
    # from the seat plane (a girdle height under the girdle), never past floor_z (run 4: measured from the girdle,
    # the cutter went 1.1 mm deeper and left a 0.15 mm skin over the finger under H1's centre)
    depth = float(seat[2, 3]) - max(foot_z - 0.6 - 1.0, floor_z)
    st.cutters.append(S.place(S._cached("seat_cutter", c, depth, RULES["hole_ratio"], 2.0,
                                        RULES["cone_half_angle_deg"]), seat))
    st.cutters.append(_revolve([(0, zc_top - 0.02), (c / 2 + 0.02, zc_top - 0.02), (c / 2 + 0.02 + BEZEL_BEVEL,
                                bezel_top + 0.01), (0, bezel_top + 0.01)]))
    hollow_top = plate_bot - 0.0
    inner_top_r = skirt_top_r - GALLERY_WALL
    inner_foot_r = max(foot_r - GALLERY_WALL, 0.4)
    culet_z = girdle_z - pav
    if hollow_top - foot_z > 1.2 and culet_z - foot_z > CULET_CLEAR:
        st.cutters.append(_revolve([(0, foot_z), (inner_foot_r, foot_z), (inner_top_r, hollow_top), (0, hollow_top)]))
        h0, h1 = foot_z + 0.15 * (hollow_top - foot_z), foot_z + (0.15 + GALLERY_WINDOW) * (hollow_top - foot_z)
        # arched slots (stadiums) leave GALLERY_WINDOWS struts: a designer's under-gallery, not drilled holes
        wr = min(0.5 * (h1 - h0), math.pi * (inner_top_r + inner_foot_r) / 2 / GALLERY_WINDOWS * 0.32)
        za, zb = h0 + wr, max(h1 - wr, h0 + wr + 1e-3)
        rod = m3d.Manifold.cylinder(2 * r_out, wr, wr, 48).rotate((0, 90, 0))
        slot = m3d.Manifold.batch_hull([rod.translate((0, 0, za)), rod.translate((0, 0, zb))])
        for k in range(GALLERY_WINDOWS):
            a = 2 * math.pi * (k + 0.5) / GALLERY_WINDOWS
            if abs(math.cos(a)) > math.cos(math.radians(GALLERY_CLEAR_DEG)):
                continue  # over the shank (along ±X): a window there leaves a pocket between skirt and band
            st.cutters.append(slot.rotate((0, 0, math.degrees(a))))
    # halo seats and beads
    bd = S.bead_diameter(m)
    r_in_b, r_out_b = S._ring_beads(R_h, n, m, bd)
    # clearance > 0: a cutter whose top face is coplanar with the plate top leaves a zero-thickness membrane
    # across the opening, and a stone over a membrane renders black
    cutter = S._cached("seat_cutter", m, HALO_PLATE + 0.1, RULES["hole_ratio"], 0.5 + sink, RULES["cone_half_angle_deg"])
    bead = _low_bead(m, bd, sink)
    frames, beads = [], []
    for i in range(n):
        a = 2 * math.pi * i / n
        f = _frame(plate_top - sink, R_h * math.cos(a), R_h * math.sin(a))
        frames.append(f)
        st.cutters.append(S.place(cutter, f))
        b = a + math.pi / n
        for rb in (r_in_b, r_out_b):
            beads.append(S.place(bead, _frame(plate_top, rb * math.cos(b), rb * math.sin(b))))
    st.retainers.append(m3d.Manifold.batch_boolean(beads, m3d.OpType.Add))
    st.stones = [StoneSlot(c, seat, "seat", stone_type)] + [StoneSlot(m, f, "seat", stone_type) for f in frames]
    st.meta = {"halo_radius": R_h, "halo_od": 2 * r_out, "plate_top": plate_top, "bezel_top": bezel_top,
               "bezel_wall": bezel_wall, "n_halo": n, "bead_d": bd, "foot_z": foot_z, "girdle_z": girdle_z,
               "foot_r": foot_r, "skirt_top_r": skirt_top_r}
    return st


def claw_head(shape: str, L: float, W: float, girdle_z: float, foot_z: float, foot_w: float, prong_d: float,
              n_prongs: int = 4, stone_type: str = "diamond") -> Setting:
    """A centre on claws over an open basket: round stones on round claws (n_prongs), cornered cuts (princess,
    radiant, asscher, emerald, cushion) on V-claws that guard the corners. A gallery rail under the girdle ties
    the claws; the claws run down to the shank at foot_z, leaning in to the shank's width."""
    cornered = shape in CORNERED
    if shape in ("round", "asscher"):
        L = W
    crown = W / 2 * (1 - GEM["table"]) * math.tan(math.radians(GEM["crown_deg"]))
    pav = S.pavilion_depth(shape, W) if shape != "round" else W / 2 * math.tan(math.radians(GEM["pavilion_deg"]))
    tip_z = girdle_z + GEM["girdle"] * W + CLAW_OVER_GIRDLE
    st = Setting(kind="claws", stone_d=W)
    outline = S.stone_outline(shape if shape != "round" else "round", L, W)
    if cornered:
        a, b = L / 2, W / 2
        posts = [(sx * a, sy * b) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    else:
        posts = [((W / 2 + prong_d / 2 - RULES["prong_girdle_overlap"] * prong_d) * math.cos(t),
                  (W / 2 + prong_d / 2 - RULES["prong_girdle_overlap"] * prong_d) * math.sin(t))
                 for t in (2 * math.pi * (k + 0.5) / n_prongs for k in range(n_prongs))]
    foot_r = max(foot_w / 2 - prong_d / 2, prong_d)
    claws = []
    for (x, y) in posts:
        u = np.array([x, y]) / max(math.hypot(x, y), 1e-9)
        top = np.array([x, y]) + u * (0.32 * prong_d if cornered else 0.0)
        bot = u * min(foot_r, math.hypot(*top))
        p0 = np.array([bot[0], bot[1], foot_z - 0.5])
        p1 = np.array([top[0], top[1], girdle_z - 0.6 * pav])
        p2 = np.array([top[0], top[1], tip_z - prong_d / 2])
        r = prong_d / 2
        # round claws with domed tips; on a cornered cut they stand on the stone's diagonal just outside each
        # corner (the corner tucked into the claw), slightly tapered from the gallery up
        claws.append(_cone_capsule(p1, p2, r * 1.08, r * 0.95))
        claws.append(_capsule(p0, p1, r * 1.05))
    # gallery rail under the girdle: the stone outline offset out, a ring of BASKET_RAIL section
    rail_z = girdle_z - 0.55 * pav
    grow = 0.45 * prong_d
    ring = m3d.CrossSection([(outline * (1 - (0.55 * pav) / max(pav, 1e-9) * 0.3)).tolist()]).offset(
        grow + BASKET_RAIL / 2, m3d.JoinType.Round, 2.0, 64) - m3d.CrossSection(
        [(outline * (1 - (0.55 * pav) / max(pav, 1e-9) * 0.3)).tolist()]).offset(grow - BASKET_RAIL / 2,
                                                                                  m3d.JoinType.Round, 2.0, 64)
    claws.append(m3d.Manifold.extrude(ring, BASKET_RAIL).translate((0, 0, rail_z - BASKET_RAIL / 2)))
    st.retainers.append(m3d.Manifold.batch_boolean(claws, m3d.OpType.Add))
    # the seat: the stone body cut out of the claws (notched for the girdle), after the claws
    seat = _frame(girdle_z - S.fancy_girdle_height(shape, W)) if shape != "round" else \
        _seat_frame_for_girdle(W, girdle_z)
    cut = S.fancy_seat_cutter(shape, L, W, 0.3, None, 0.02, False, 0.5)
    st.post_cutters.append(S.place(cut, seat))
    st.stones = [StoneSlot(W, seat, "seat", stone_type, shape=shape, length=L)]
    st.meta = {"tip_z": tip_z, "rail_z": rail_z, "girdle_z": girdle_z, "prong_d": prong_d, "posts": posts,
               "foot_z": foot_z}
    return st


def _cone_capsule(a, b, ra, rb) -> m3d.Manifold:
    s0 = m3d.Manifold.sphere(ra, 32).translate(tuple(map(float, a)))
    s1 = m3d.Manifold.sphere(rb, 32).translate(tuple(map(float, b)))
    return m3d.Manifold.batch_hull([s0, s1])


def _crown(W: float) -> float:
    return W / 2 * (1 - GEM["table"]) * math.tan(math.radians(GEM["crown_deg"]))


def _capsule(a, b, r) -> m3d.Manifold:
    s0 = m3d.Manifold.sphere(r, 32).translate(tuple(map(float, a)))
    s1 = m3d.Manifold.sphere(r, 32).translate(tuple(map(float, b)))
    return m3d.Manifold.batch_hull([s0, s1])


# ---------------------------------------------------------------------------------------------------------
# Shank and shoulder pavé
# ---------------------------------------------------------------------------------------------------------

def shoulder_rails(R_out: float, d: float, n_side: int, start_deg: float, band_w: float, depth: float,
                   stone_type: str = "diamond") -> list[Setting]:
    """n_side stones in a rail row down each shoulder of a band whose outer cylinder has radius R_out about the
    finger axis Y, starting start_deg from the top. The row sits in a shallow track sunk into the band (its seat
    plane SINK × stone under the surface, so the girdles sit level with it and the crowns just proud), with a rim
    left on each side; shared beads between the stones; through-holes `depth` deep (the light holes on the inside
    of the band)."""
    p = S.pave_pitch(d)
    size_u = n_side * p
    sink = RAIL_SINK * d
    bd = S.bead_diameter(d)
    track = min(band_w - 2 * RAIL_EDGE, d + 2 * RULES["bead_rail_offset"] * d + bd + 0.1)
    out = []
    for side in (1, -1):
        mid = math.radians(start_deg) + (size_u / 2) / R_out
        x = np.array([side * math.sin(mid), 0.0, math.cos(mid)])
        z = np.array([0.0, 1.0, 0.0])
        y = np.cross(z, x)
        f = np.eye(4)
        f[:3, 0], f[:3, 1], f[:3, 2] = x, y, z
        patch = S.SurfacePatch("cylinder", f, size_u=size_u, size_v=track, radius=R_out - sink)
        out.append(S.pave_field(patch, d, layout="rail", plate=None, hole_depth=depth, stone_type=stone_type,
                                clearance=sink + 0.6, bead_height=_table_over_seat(d) + BEAD_PROUD))
    return out


# ---------------------------------------------------------------------------------------------------------
# The rebuild
# ---------------------------------------------------------------------------------------------------------

def _bypass_leaf(spec) -> bool:
    """A bypass band round one cluster of round stones, with no motif but a leaf."""
    sh = getattr(spec, "shank", None)
    if sh is None or sh.style != "shank.bypass":
        return False
    cl = [g for g in spec.stones if getattr(g, "arrangement", None) == "cluster"]
    motifs = set(getattr(spec, "motifs", []) or [])
    return (len(cl) == 1 and cl[0].shape == "round" and 3 <= int(cl[0].count) <= 14
            and motifs <= {"custom:leaf", "leaf", "motif.leaf"})


def _butterfly(spec) -> bool:
    sh = getattr(spec, "shank", None)
    motifs = set(getattr(spec, "motifs", []) or [])
    st = list(spec.stones)
    return (sh is not None and sh.style in SHANKS and motifs == {"custom:butterfly"} and len(st) == 1
            and getattr(st[0], "arrangement", None) == "outline" and st[0].shape == "round")


def _resample(poly: np.ndarray, step: float) -> np.ndarray:
    """A closed polygon resampled every `step` of arc length."""
    q = np.vstack([poly, poly[:1]])
    seg = np.linalg.norm(np.diff(q, axis=0), axis=1)
    s_ = np.concatenate([[0], np.cumsum(seg)])
    t = np.arange(0, s_[-1], step)
    return np.stack([np.interp(t, s_, q[:, 0]), np.interp(t, s_, q[:, 1])], 1)


def _ribbon(mid: np.ndarray, width: float, hb: float, ht: float, chamfer: float = 0.2) -> m3d.Manifold:
    """A flat ribbon (wall) swept along a closed centreline: width across, from hb to ht high, chamfered."""
    secs = []
    for k in range(len(mid) + 1):
        p0, p1 = mid[(k - 1) % len(mid)], mid[(k + 1) % len(mid)]
        tg = (p1 - p0) / np.linalg.norm(p1 - p0)
        nrm = np.array([tg[1], -tg[0]])
        c = mid[k % len(mid)]
        oc = _octagon((-width / 2, hb), (width / 2, ht), chamfer)
        secs.append(np.array([(*(c + o * nrm), h) for o, h in oc]))
    return _hull_sweep(secs)


def butterfly_outline(R_top: float, d: float, n: int, stone_type: str = "diamond") -> Setting:
    """An openwork butterfly on a band whose top surface is the cylinder R_top: four pear-shaped wing outlines
    (WINGS) whose points meet at the body, swept as ribbons; the wings on one side (-x) are outlined with n stones
    (Ø d) set in a row along their ribbons' tops, two beads in every gap and at the ends (the rail layout, seats
    RULES bead_rail_offset), the other wings plain polished ribbon."""
    wrap = _wrap(R_top)
    roll = math.radians(WING_ROLL)
    rot = np.array([[math.cos(roll), -math.sin(roll)], [math.sin(roll), math.cos(roll)]])
    pave_w = d + 0.45
    wings = []
    for side in (-1.0, 1.0):
        for L, W, ang in WINGS:
            pear = S.stone_outline("pear", L, W) * [-1, 1] + [L / 2, 0]  # point at the origin, round end out
            a = math.radians(180 - ang if side < 0 else ang)
            ra = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
            mid = _resample(pear, 0.12) @ ra.T @ rot.T
            mid = np.roll(mid, -int(np.argmin(np.linalg.norm(mid, axis=1))), axis=0)  # start at the point
            wings.append((side < 0, mid))
    hb, ht = -WING_UNDER, WING_TOP
    body = m3d.Manifold.batch_boolean([_ribbon(mid, pave_w if paved else WING_RIBBON, hb, ht)
                                       for paved, mid in wings], m3d.OpType.Add)
    st = Setting(kind="butterfly", stone_d=d)
    st.bases.append(body.refine_to_length(0.08).warp(wrap))
    # stones along the outlined wings' centrelines, the row split over both wings by their lengths
    pitch = S.pave_pitch(d) + 0.05
    paths = [mid for paved, mid in wings if paved]
    lens = [np.linalg.norm(np.diff(np.vstack([m, m[:1]]), axis=0), axis=1).sum() for m in paths]

    def frame_of(xy, h, tangent):
        phi = xy[0] / R_top
        nrm3 = np.array([math.sin(phi), 0.0, math.cos(phi)])
        t3 = np.array([tangent[0] * math.cos(phi), tangent[1], -tangent[0] * math.sin(phi)])
        return S.frame_at(wrap((xy[0], xy[1], h)), nrm3, t3)

    # blind seats, WING_SEAT_FLOOR over the ribbon's bottom (run 4: cut through the ribbon they left 0.11 mm of
    # band over the finger under H3's body): a floating ribbon keeps that floor, the band under one is untouched
    sink = _flush_sink(d)
    cutter = S._cached("seat_cutter", d, ht - sink - hb - WING_SEAT_FLOOR, RULES["hole_ratio"], 0.5 + sink,
                       RULES["cone_half_angle_deg"])
    bd = S.bead_diameter(d)
    bead = _low_bead(d, bd, sink)
    off = RULES["bead_rail_offset"] * d
    beads = []
    placed = []  # (xy, wing) of the stones set so far

    def clear_of_others(xy, own):
        # never on a plain wing's ribbon; where two outlined wings share their border near the body, one row
        return (all(np.linalg.norm(m - xy, axis=1).min() > 0.5 * (pave_w + WING_RIBBON) for pv, m in wings if not pv)
                and all(np.linalg.norm(p_ - xy) >= 0.95 * pitch for p_, w_ in placed if w_ is not own))

    for mid in paths:
        q = np.vstack([mid, mid[:1]])
        seg = np.linalg.norm(np.diff(q, axis=0), axis=1)
        s_ = np.concatenate([[0], np.cumsum(seg)])
        far = np.linalg.norm(mid, axis=1) >= WING_BODY_CLEAR + d / 2
        # the open run of the outline away from the body: from the first to the last far point
        idx = np.flatnonzero(far)
        a0, a1 = s_[idx[0]], s_[idx[-1]]
        m = max(1, int((a1 - a0) // pitch) + 1)
        ts = a0 + (a1 - a0 - (m - 1) * pitch) / 2 + pitch * np.arange(m)
        at = lambda t_: np.array([np.interp(t_, s_, q[:, 0]), np.interp(t_, s_, q[:, 1])])  # noqa: E731
        ts = [t_ for t_ in ts if clear_of_others(at(t_), mid)]
        placed += [(at(t_), mid) for t_ in ts]
        gaps = sorted({round(g_, 6) for t_ in ts for g_ in (t_ - pitch / 2, t_ + pitch / 2)})
        for t_ in ts:
            xy = at(t_)
            j = min(int(np.searchsorted(s_, t_)), len(mid) - 1)
            tg = mid[j] - mid[j - 1]
            f = frame_of(xy, ht - sink, tg / np.linalg.norm(tg))
            st.cutters.append(S.place(cutter, f))
            st.stones.append(StoneSlot(d, f, "seat", stone_type))
        for g_ in gaps:
            xy = np.array([np.interp(g_, s_, q[:, 0]), np.interp(g_, s_, q[:, 1])])
            j = min(int(np.searchsorted(s_, g_)), len(mid) - 1)
            tg = mid[j] - mid[j - 1]
            tg /= np.linalg.norm(tg)
            nn = np.array([-tg[1], tg[0]])
            for sg in (-1, 1):
                beads.append(S.place(bead, frame_of(xy + sg * off * nn, ht, tg)))
    st.retainers.append(m3d.Manifold.batch_boolean(beads, m3d.OpType.Add))
    st.meta = {"wings": [list(w) for w in WINGS], "roll": WING_ROLL, "stones": len(st.stones), "stones_read": n,
               "bead_d": bd, "ribbon_top_r": R_top + ht, "pave_ribbon": pave_w, "plain_ribbon": WING_RIBBON}
    return st


def _hull_sweep(sections: list) -> m3d.Manifold:
    """A swept solid: the union of the hulls of every three consecutive cross-sections (each an (n, 3) point array),
    across the seam of a closed path (first section = last). Hulls of two sections only share a section face, and
    where two of them touched through it without fusing, the STL welded into pinch edges round the whole section
    (H2, H3 run 14: export sealed them with 1 mm balls); overlapping three-section hulls fuse."""
    secs = [np.asarray(q, float) for q in sections]
    if len(secs) < 3:
        return m3d.Manifold.hull_points(np.vstack(secs).tolist())
    groups = [secs[k:k + 3] for k in range(len(secs) - 2)]
    if np.allclose(secs[0], secs[-1], atol=1e-9):
        groups.append([secs[-2], secs[-1], secs[1]])
    return m3d.Manifold.batch_boolean([m3d.Manifold.hull_points(np.vstack(g).tolist()) for g in groups],
                                      m3d.OpType.Add)


def _octagon(c0, c1, c):
    """(a, b) corners of a c-chamfered rectangle [c0[0], c1[0]] x [c0[1], c1[1]]."""
    (a0, b0), (a1, b1) = c0, c1
    return [(a0, b0 + c), (a0 + c, b0), (a1 - c, b0), (a1, b0 + c), (a1, b1 - c), (a1 - c, b1), (a0 + c, b1),
            (a0, b1 - c)]


def _wrap(R: float):
    """Flat (x along the band, y along the finger, h out of the band's top surface at radius R) → the ring:
    the band's top surface is the cylinder of radius R about Y, x its arc length from the top (+Z)."""
    def f(p):
        x, y, h = p
        phi, r = x / R, R + h
        return (r * math.sin(phi), y, r * math.cos(phi))
    return f


def bypass_leaf(R_in: float, d: float, n: int, stone_type: str = "diamond", w: float = BYPASS_W,
                t: float = BYPASS_T, angle: float = LEAF_ANGLE) -> tuple[m3d.Manifold, Setting]:
    """A bypass band (inner radius R_in, w x t) and a marquise leaf of n round stones (Ø d) laid at `angle` across
    its top: (band, leaf setting). The leaf: two staggered rows of stones on a plate, a frame swept round the
    marquise that holds them (LEAF_STONE_WALL from every girdle), one shared bead in every triangle of touching
    stones and beads on the frame side to make 3 per stone. The band's arms drift across the finger, from
    BYPASS_DRIFT_DEG to the leaf, to meet its tips; inside the leaf the band stops (open under the plate)."""
    Rb = R_in + t
    wrap = _wrap(Rb)
    a = math.radians(angle)
    rot = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    # stones: two rows along the leaf (p along its length, q across), side by side in columns so the layout is
    # symmetric about both of the leaf's axes; an odd stone goes on the axis at the middle
    pitch = S.pave_pitch(d)
    na = n // 2
    pts = [((i - (na - 1) / 2) * pitch, sq * pitch / 2) for i in range(na) for sq in (1.0, -1.0)]
    if n % 2:
        pts = [(p_ + (pitch / 2 if p_ > 0 else -pitch / 2), q) for p_, q in pts] + [(0.0, 0.0)]
    P = np.array(pts)
    # the smallest marquise (LEAF_RATIO) whose inside keeps LEAF_STONE_WALL from every girdle
    Lm = (np.abs(P[:, 0]).max() + d / 2) * 2
    while True:
        Wm = Lm / LEAF_RATIO
        poly = S.stone_outline("marquise", Lm, Wm)
        if all(_poly_dist(poly, p) >= d / 2 + LEAF_STONE_WALL for p in P):
            break
        Lm *= 1.02
    # a graduated stone at each tip, on the axis: the largest (0.1 steps from d down to LEAF_TIP_MIN) that fits
    D = [d] * len(P)
    for sgn in (-1.0, 1.0):
        best = None
        for dd in np.arange(d, LEAF_TIP_MIN - 1e-6, -0.1):
            for x in np.arange(0.0, Lm / 2, 0.05)[::-1]:
                c = np.array([sgn * x, 0.0])
                if (_poly_dist(poly, c) >= dd / 2 + LEAF_STONE_WALL
                        and all(np.linalg.norm(c - q) >= (dd + e) / 2 + 0.06 for q, e in zip(P, D))):
                    best = (c, round(float(dd), 2))
                    break
            if best:
                break
        if best:
            P = np.vstack([P, best[0]])
            D.append(best[1])
    poly = S.stone_outline("marquise", Lm, Lm / LEAF_RATIO, n=720)  # smooth: 96 points kink 4 deg on the frame
    inner = m3d.CrossSection([poly.tolist()])
    hp, hb, ht = LEAF_PLATE_TOP, -LEAF_PLATE_UNDER, LEAF_PLATE_TOP + LEAF_FRAME_OVER

    def rotate(xy):
        return np.asarray(xy) @ rot.T

    # plate (flat, then wrapped): the inside of the frame
    # (its bottom 0.03 over the frame's: coplanar faces leave zero-volume slivers in the union)
    plate = (inner.offset(0.05, m3d.JoinType.Round, 2.0, 256).extrude(hp - hb - 0.03).translate((0, 0, hb + 0.03)))
    plate = plate.transform(np.array([[math.cos(a), -math.sin(a), 0, 0], [math.sin(a), math.cos(a), 0, 0],
                                      [0, 0, 1, 0]]).tolist())
    # frame: a chamfered ribbon swept round the marquise, its inner face on the outline
    mid = inner.offset(LEAF_FRAME / 2, m3d.JoinType.Round, 2.0, 256).to_polygons()[0]
    # evenly spaced: the round joins at the tips packed their points 0.002 mm apart, and sections that close made
    # the sweep fall apart into 34 pieces kissing at the tips (pinch edges, run 14)
    mid = _resample(np.array(mid), 0.03)
    secs = []
    for k in range(len(mid) + 1):
        p0, p1 = mid[(k - 1) % len(mid)], mid[(k + 1) % len(mid)]
        tg = (p1 - p0) / np.linalg.norm(p1 - p0)
        nrm = np.array([tg[1], -tg[0]])  # outward for a counter-clockwise outline
        c = mid[k % len(mid)]
        oc = _octagon((-LEAF_FRAME / 2, hb), (LEAF_FRAME / 2, ht), 0.22)
        secs.append(np.array([(*rotate(c + o * nrm), h) for o, h in oc]))
    frame = _hull_sweep(secs)
    # fine, even triangles before the bend: long thin ones shade as scratches on a polished plate
    leaf = (plate + frame).refine_to_length(0.08).warp(wrap)
    # stones, seats and beads on the wrapped plate top
    st = Setting(kind="leaf_cluster", stone_d=d)
    Pw = rotate(P)

    def frame_of(xy, h):
        phi = xy[0] / Rb
        nrm3 = (math.sin(phi), 0.0, math.cos(phi))
        return S.frame_at(wrap((xy[0], xy[1], h)), nrm3, (math.cos(phi), 0.0, -math.sin(phi)))

    sinks = {dd: _flush_sink(dd) for dd in set(D)}
    for xy, dd in zip(Pw, D):
        f = frame_of(xy, hp - sinks[dd])
        cut = S._cached("seat_cutter", dd, hp - hb + 0.3, RULES["hole_ratio"], 0.5 + sinks[dd],
                        RULES["cone_half_angle_deg"])
        st.cutters.append(S.place(cut, f))
        st.stones.append(StoneSlot(dd, f, "seat", stone_type))
    bd = S.bead_diameter(d)
    # one shared bead at the centre of every square of four stones, then beads on the frame side to make 3
    # The frame's lip holds the side of every stone it runs along (counted as one hold), so beads are never set
    # into the frame wall (run 9: half-buried beads measured uneven against the designer's, 0.29 to 0.17): each
    # other hold is a whole bead on the plate, clear of the stones and the other beads
    beads = [np.array([(i + 0.5 - (na - 1) / 2) * pitch, 0.0]) for i in range(na - 1)]
    reach = lambda i: D[i] / 2 + bd / 2 - RULES["halo_bead_overlap"] * bd  # noqa: E731
    for i, p in enumerate(P):
        held = sum(np.linalg.norm(b - p) < D[i] / 2 + bd / 2 + 0.1 for b in beads)
        held += _poly_dist(poly, p) - D[i] / 2 < LEAF_STONE_WALL + 0.15
        for a_ in np.radians(np.arange(0, 360, 15)):
            if held >= 3:
                break
            b = p + reach(i) * np.array([math.cos(a_), math.sin(a_)])
            if (_poly_dist(poly, b) >= bd / 2 + 0.05
                    and all(np.linalg.norm(b - q) >= reach(j) - 0.02 for j, q in enumerate(P) if j != i)
                    and all(np.linalg.norm(b - c) >= 0.95 * bd for c in beads)):
                beads.append(b)
                held += 1
    bead = _low_bead(d, bd, sinks[d])
    st.retainers.append(m3d.Manifold.batch_boolean([S.place(bead, frame_of(rotate(b), hp)) for b in beads],
                                                   m3d.OpType.Add))
    st.bases.append(leaf)
    # the band: from each leaf tip round the bottom to the other, drifting across the finger near the top
    tip = rotate(np.array([Lm / 2 + LEAF_FRAME * 0.5, 0.0]))  # +x tip (flat)
    phi_tip = (tip[0] - 0.9) / Rb  # the arm runs 0.9 mm into the tip
    phi_s = math.radians(BYPASS_DRIFT_DEG)
    # shank.make_shank's band (its tessellation polishes; a hull sweep of sections read 0.37 deg rough against the
    # designer's 0.04), its cross-finger position bent into the arms' drift, cut open under the leaf
    import warnings
    import shank as SH

    def drift(psi):
        x = min(1.0, max(0.0, (phi_s - abs(psi)) / (phi_s - phi_tip)))
        return (1.0 if psi > 0 else -1.0) * tip[1] * x * x * (3 - 2 * x)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # the thin family's designer ranges: this band is the bypass's own
        ring = SH.make_shank(2 * R_in, "thin", width_bottom=w, thickness_bottom=t, width_top=w, thickness_top=t,
                             edge_round=0.25)
    ring = S.trimesh_to_manifold(ring).refine_to_length(0.4).warp(
        lambda q: (q[0], q[1] + drift(math.atan2(q[0], q[2])), q[2]))
    far = 3 * Rb
    wedge = m3d.Manifold.extrude(m3d.CrossSection([[(0.0, 0.0), (far * math.sin(phi_tip), far * math.cos(phi_tip)),
                                                    (far * math.sin(-phi_tip), far * math.cos(-phi_tip))]]), 4 * Rb)
    band = ring - wedge.translate((0, 0, -2 * Rb)).rotate((90, 0, 0))
    st.meta = {"leaf_length": round(Lm, 3), "leaf_width": round(Lm / LEAF_RATIO, 3), "angle": angle, "stones": len(D),
               "beads": len(beads), "bead_d": bd, "band_w": w, "band_t": t, "plate_top_r": Rb + hp,
               "frame_top_r": Rb + ht}
    return band, st


def _poly_dist(poly: np.ndarray, p) -> float:
    """Distance from p to a closed polygon's boundary, negative outside."""
    from matplotlib.path import Path as MPath
    a, b = poly, np.roll(poly, -1, 0)
    ab = b - a
    tt = np.clip(((p - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-12), 0, 1)
    dist = np.linalg.norm(a + tt[:, None] * ab - p, axis=1).min()
    return dist if MPath(poly).contains_point(p) else -dist


class NotCovered(ValueError):
    """The reading has parts no building block covers."""


def _size(rec_stone) -> tuple[float, float]:
    s = rec_stone["size"]
    return float(_val(s["length"])), float(_val(s["width"]))


def rebuild(mesh: trimesh.Trimesh, spec, rec, karat: int, target_id: float, stone_type: str = "diamond",
            rules=None):
    """The ring rebuilt from building blocks. → (metal trimesh, [export.Stone], [stone rows], report).
    Raises NotCovered when `plan(spec)` finds a part no block covers."""
    import export
    import shank as SH
    pl = plan(spec)
    if not pl["covered"]:
        raise NotCovered("; ".join(pl["not_covered"]))
    R = target_id / 2
    meas = measure(mesh, target_id) if mesh is not None else {}
    if pl["head"] == "leaf":
        return _rebuild_leaf(pl, spec, rec, R, target_id, stone_type, meas)
    if pl["head"] == "butterfly":
        return _rebuild_butterfly(pl, spec, rec, R, target_id, stone_type, meas)
    kw = rec.shank_kwargs() | {"id_mm": target_id}
    groups = spec.stones
    # --- shank: constant section where stones are set (a rail needs one radius), measured width
    wt, tt = float(kw["width_top"]), float(kw["thickness_top"])
    wb, tb = float(kw["width_bottom"]), float(kw["thickness_bottom"])
    pave_d = [_size(rec.stones[i])[1] for i in pl["pave"]]
    if pave_d:
        d = max(pave_d)
        need_w = d + 2 * (RULES["bead_rail_offset"] * d) + S.bead_diameter(d) + 2 * RAIL_EDGE - d * 0.0
        w = max(need_w, min(wt, max(meas.get("shoulder_w") or wt, need_w)))
        t = max(tt, SH.MIN_T + 0.3, 0.55 * d + 0.5)
        wb, tb, wt, tt = w, max(tb, SH.MIN_T + 0.2), w, t
    section = pl["shank"]
    fam = kw.get("profile_family", "classic")
    band = SH.make_shank(target_id, fam, width_bottom=wb, thickness_bottom=tb, width_top=wt, thickness_top=tt,
                         edge_round=kw.get("edge_round"), section=section)
    R_top = R + tt
    # --- head
    ci = pl["centre"]
    cg = groups[ci]
    L, W = _size(rec.stones[ci])
    head_top = R + max(meas.get("head_top_mm") or 0.0, float(_val(rec.head.get("height_above_finger") or 0.0)) * 0.8)
    foot_z = R_top - 0.05
    sets: list[Setting] = []
    if pl["head"] in ("halo", "bezel"):
        if pl["halo"] is not None:
            m = _size(rec.stones[pl["halo"]])[1]
            n = int(groups[pl["halo"]].count)
        else:
            m, n = None, 0
        pav = W / 2 * math.tan(math.radians(GEM["pavilion_deg"]))
        # the AI head top is the stone's table (Tripo makes the stone in metal): the girdle a crown height under it,
        # never so low that the culet nears the shank
        # as low as a designer sets it: the culet sunk into a pocket in the shank top, CULET_TO_FINGER over the
        # finger, and the halo plate resting on the shank (H1's photo), never lower than the plate allows
        halo_under = (S.girdle_height(m) + GEM["girdle"] * m + _crown(m)) if m else 0.0
        low = max(R + CULET_TO_FINGER + pav, foot_z + 0.3 + HALO_PLATE + 0.15 + halo_under)
        girdle = min(max(head_top - GEM["girdle"] * W - _crown(W), low), low + HEAD_LIFT_MAX)
        floor = R + CULET_TO_FINGER - 0.1
        if m:
            head = halo_bezel_head(W, m, n, girdle, foot_z, wt, stone_type, floor_z=floor)
        else:
            head = halo_bezel_head(W, 0.0, 0, girdle, foot_z, wt, stone_type, floor_z=floor)
        sets.append(head)
        foot_half = head.meta["skirt_top_r"]
    else:
        shape = cg.shape if cg.shape != "mixed" else "round"
        pd = float(_val((rec.stones[ci].get("setting") or {}).get("prong_d") or S.prong_diameter(W)))
        pav = S.pavilion_depth(shape, W) if shape != "round" else W / 2 * math.tan(math.radians(GEM["pavilion_deg"]))
        # set low as the halo is (H6's photo: the princess sits just over the band, run 4's tall V cathedral read
        # 'different' against the designer's geometry): the culet sunk into a pocket over the finger
        low = max(R + CULET_TO_FINGER + pav, foot_z + 0.3)
        girdle = min(max(head_top - GEM["girdle"] * W - _crown(W), low), low + HEAD_LIFT_MAX)
        head = claw_head(shape, L, W, girdle, foot_z, wt, pd, int(cg.prongs or 4), stone_type)
        sets.append(head)
        foot_half = max(L, W) / 2 + pd
    # --- shoulder pavé
    rows = []
    start = math.degrees(math.asin(min(0.95, (foot_half + SHOULDER_GAP) / R_top)))
    for i in pl["pave"]:
        g = groups[i]
        d = _size(rec.stones[i])[1]
        n_side = max(1, int(round(g.count / 2)))
        sets += shoulder_rails(R_top, d, n_side, start, wt, tt + 0.3, stone_type)
    metal = S.apply_settings(band, sets, max_faces=None)
    # --- stones for the 3DM, the spec sheet and the renders
    gems, rows = [], []
    for st, g_idx in [(sets[0], ci)] + [(s, None) for s in sets[1:]]:
        for slot in st.stones:
            d, f, _ = slot
            shape = getattr(slot, "shape", "round")
            if shape == "round":
                zg = S.girdle_height(d)
                size = (round(d, 3),)
                x_axis = None
            else:
                zg = S.fancy_girdle_height(shape, d)
                size = (round(slot.length, 3), round(d, 3))
                x_axis = tuple(f[:3, 0])
            gems.append(export.Stone(shape, size, tuple(f[:3, 3] + f[:3, 2] * zg), tuple(f[:3, 2]),
                                     st.kind, x_axis, stone_type))
    for i, g in enumerate(groups):
        Lg, Wg = _size(rec.stones[i])
        rows.append({"role": g.role, "shape": g.shape, "count": int(g.count), "size_mm": [Lg, Wg],
                     "setting": g.setting, "cast_in_place": False, "seat": "rebuilt"})
    rep = {"plan": pl, "measured": meas, "shank": {"width": round(wt, 3), "thickness_top": round(tt, 3),
                                                   "width_bottom": round(wb, 3), "thickness_bottom": round(tb, 3),
                                                   "section": section, "family": fam},
           "head": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in head.meta.items()
                    if isinstance(v, (int, float, str))},
           "stones": len(gems), "faces": len(metal.faces)}
    return metal, gems, rows, rep


def _drop_slivers(metal: trimesh.Trimesh, rounds: int = 3) -> trimesh.Trimesh:
    """The swept frames' hulls and the band's cut leave zero-volume slivers, and a mesh round trip can split one off
    again: drop every part under 0.001 mm3 until the piece is one body."""
    for _ in range(rounds):
        parts = S.trimesh_to_manifold(metal).decompose()
        if len(parts) <= 1:
            break
        metal = S.manifold_to_trimesh(m3d.Manifold.batch_boolean([q for q in parts if q.volume() > 1e-3],
                                                                 m3d.OpType.Add))
    return metal


def _rebuild_leaf(pl, spec, rec, R, target_id, stone_type, meas):
    import export
    ci = pl["centre"]
    g = spec.stones[ci]
    d = _size(rec.stones[ci])[1]
    band, st = bypass_leaf(R, d, int(g.count), stone_type)
    metal = _drop_slivers(S.apply_settings(S.manifold_to_trimesh(band), [st], max_faces=None))
    gems = [export.Stone("round", (round(dd, 3),), tuple(f[:3, 3] + f[:3, 2] * S.girdle_height(dd)), tuple(f[:3, 2]),
                         st.kind, None, stone_type) for dd, f, _ in st.stones]
    rows = [{"role": g.role, "shape": g.shape, "count": int(g.count), "size_mm": [d, d], "setting": g.setting,
             "cast_in_place": False, "seat": "rebuilt"}]
    rep = {"plan": pl, "measured": meas, "shank": {"width": st.meta["band_w"], "thickness_top": st.meta["band_t"],
                                                   "section": "bypass", "family": "thin"},
           "head": {k: v for k, v in st.meta.items() if isinstance(v, (int, float, str))},
           "stones": len(gems), "faces": len(metal.faces)}
    return metal, gems, rows, rep


def _rebuild_butterfly(pl, spec, rec, R, target_id, stone_type, meas):
    import export
    import shank as SH
    g = spec.stones[0]
    d = _size(rec.stones[0])[1]
    kw = rec.shank_kwargs()
    w, t = max(float(kw["width_bottom"]), 1.3), max(float(kw["thickness_bottom"]), SH.MIN_T)
    band = SH.make_shank(target_id, kw.get("profile_family", "thin"), width_bottom=w, thickness_bottom=t,
                         width_top=w, thickness_top=t, edge_round=kw.get("edge_round"), section=pl["shank"])
    st = butterfly_outline(R + t, d, int(g.count), stone_type)
    metal = _drop_slivers(S.apply_settings(band, [st], max_faces=None))
    gems = [export.Stone("round", (round(dd, 3),), tuple(f[:3, 3] + f[:3, 2] * S.girdle_height(dd)), tuple(f[:3, 2]),
                         st.kind, None, stone_type) for dd, f, _ in st.stones]
    rows = [{"role": g.role, "shape": g.shape, "count": len(gems), "size_mm": [d, d], "setting": g.setting,
             "cast_in_place": False, "seat": "rebuilt"}]
    rep = {"plan": pl, "measured": meas, "shank": {"width": w, "thickness_top": t, "section": pl["shank"],
                                                   "family": kw.get("profile_family")},
           "head": {k: v for k, v in st.meta.items() if isinstance(v, (int, float, str))},
           "stones": len(gems), "faces": len(metal.faces)}
    return metal, gems, rows, rep


# ---------------------------------------------------------------------------------------------------------
# Regions no block covers: the AI form, smoothed to a polished surface
# ---------------------------------------------------------------------------------------------------------

def smooth_sculpt(mesh: trimesh.Trimesh, iterations: int = 8, lamb: float = 0.5, nu: float = -0.53,
                  fixed: np.ndarray | None = None) -> trimesh.Trimesh:
    """Taubin smoothing (no shrinkage) of a sculpted AI region: removes the surface noise Tripo leaves on plain
    metal while keeping the form. `fixed` (bool per vertex) stays where it is: the finger bore, so the ring size the
    job measured is kept."""
    import scipy.sparse as sps
    V = np.asarray(mesh.vertices, float).copy()
    F = np.asarray(mesh.faces)
    n = len(V)
    e = np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]
    A = sps.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)).tocsr()
    A = ((A + A.T) > 0).astype(float)
    deg = np.asarray(A.sum(1)).ravel()
    W = sps.diags(1.0 / np.maximum(deg, 1)) @ A
    move = np.ones(n, bool) if fixed is None else ~np.asarray(fixed, bool)
    for _ in range(iterations):
        for k in (lamb, nu):
            V[move] += k * ((W @ V) - V)[move]
    out = trimesh.Trimesh(V, F, process=False)
    # what shrinkage is left goes back as an even offset along the normals (moving vertices only)
    v0, v1 = float(mesh.volume), float(out.volume)
    if v0 > 0 and v1 > 0 and abs(v1 - v0) / v0 > 0.002:
        area = float(out.area_faces.sum())
        V[move] += out.vertex_normals[move] * ((v0 - v1) / max(area, 1e-9))
        out = trimesh.Trimesh(V, F, process=False)
    return out
