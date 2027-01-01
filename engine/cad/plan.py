"""Full-CAD plan and assembly (track A of analysis/FULL_CAD.md, issue #288): the design intent (engine/cad/intent.py,
track H) → every element built by its component library → one metal solid with every stone in a real seat.

The intent is the designer's sheet: one element per part of the piece (band, arms, centre setting, halo, gallery,
cluster, motif, flowers, rope), each with its template, its numbers in mm, its curve around the finger (`path`) and
the stones it carries, all in the ring frame (cad.types.FRAME: finger axis Y, head +Z). `build` turns each element
into Parts:

| template | built by |
|---|---|
| shank.* (plain, pave, split, bypass, wrap…) and their arms | the band swept along its own path (cad.shanks._sweep: the section's inner edge on the bore, W and T per 5°), arms from the fork to the head, the band from the fork to the bottom |
| head.prong_4 / head.prong_6 | cad.heads.claw_head, placed on the intent's centre stone |
| head.bezel | cad.heads.bezel_head |
| head.halo | cad.heads.halo_head around the same centre |
| head.cluster | cad.heads.cluster_head (shared claws) on the intent's stone layout |
| galleries, joints `cathedral` / `shoulder_blend` | cad.heads.cathedral arches from the shank top to the head |
| ornament.rope | cad.ornaments.rope along the arm's crown |
| ornament.flower | cad.ornaments.flower under the flower's stones |
| head.none_openwork | an outline frame (cad.ornaments.frame_wire) on the sketch's top silhouette, filled with scrolls |
| head.figurative | cad.sculpt on the reference's head region (Tripo as a sketch, never delivered) |

Every stone the head libraries do not seat themselves (pavé on the band, flower and outline stones) gets a real
seat at its intent placement: the girdle cut grown by the setter's fit, the pavilion cone, a light hole, and shared
beads between neighbours (`seat_stones`). A template with no builder is never improvised: `build` raises
`PlanGap`, and the job escalates (ledger #50: never a customer-facing failure).

    from cad import intent as I, plan
    it = I.design_intent(spec, fit, id_mm=17.32, karat=18)
    asm, rep = plan.build(it)            # or plan.build(json.load(open("W3.intent.json")))
    mesh = asm.to_mesh()                 # the delivered metal (chord 0.005 mm, #57)
    stones = asm.stones()                # every stone, for the 3DM and the "with stones" renders

Units mm.
"""
from __future__ import annotations

import logging
import math
import time

import numpy as np

import export
import seats
from shank import PROFILE as S_PROFILE

from cad import blend, categories, contour as K, coverage, end_heads as EH, quality, reading_heads, row_head as RH
from cad import shank_designs as SD
from cad import shank_types as ST
from cad import shank_types_bands as STB
from cad.types import Assembly, Part, PlanGap, StonePlacement

log = logging.getLogger("cad.plan")  # each element as its build starts: cad.isolate names a crash by the last one

# the taxonomy's shank profiles (design_spec.vocabulary) -> the shank library's sections (cad.shanks._profile_points)
PROFILES = {"profile.d_shape": "d", "profile.court": "comfort", "profile.flat": "flat", "profile.flat_court": "flat_court",
            "profile.knife_edge": "knife"}
DOMED = ("d", "comfort")    # sections whose top falls away to their sides
DEFAULT_PROFILE = "flat"   # a reading that names none (every stock fashion file is flat, CONV §2)
SPIRAL_PIECE_DEG = 120.0   # an eye bypass's strand is swept in pieces this long ...
TUBE_STEP_MM = 0.1          # a band (_tube) has a section ring this often along its path
TUBE_OVERLAP = 20           # rings two pieces of one strand share (fused by the union)
HEAD_SECTOR_DEG = 35.0      # under the head the band takes the template's head-end section, not the sketch's bulk
SMOOTH_DEG = 12.0          # the band's W and T are smoothed over this arc
POST_SINK_MM = 0.3         # a head's post sinks at least this far into the band top
POST_DEPTH = 0.6           # a post ends this fraction of the band's thickness above the bore (inside any profile)
POST_FLARE = 1.35           # a leg is this much wider where it enters the band than at the head (CADLIB-14: 1.0 -> 1.4)
POST_FILLET_MM = 0.4        # the soft corner where a leg meets band and head (cad.blend.fillet's k)
POST_LEAST_SHARE = 0.6      # a leg that keeps less than this of itself beside a stone carries nothing
POST_COVER_MM = 0.15        # ... and stays this far inside the band's faces there (H2's legs showed on its arms' sides)
POST_Y_FRAC = 0.5          # and within this fraction of the band's half width of its centre line
FORK_INSET_MM = 0.06       # where a split band's arms overlap the band, each end sinks this far inside the other
BEAD_REACH_MM = 0.9        # stones closer than this girdle to girdle share beads
BEAD_LIFT = 0.18            # a bead's centre over the girdle, x the stone: it closes over the crown's edge
BEAD_STEM_MM = 0.6          # a bead's stem into the metal under it (1.2 hung out under W1's thinner flower blades)
OPEN_BEAD_N = 48             # segments round a bead on an open face (cad.heads.PAVE_BEAD_N: 7.5 deg a facet)
BEAD_SHARE_MM = 0.35        # two beads closer than this are one shared bead
BEAD_SLACK_MM = 0.04       # ... and this much further is still a bite, not a bead in the stone
BEAD_BITE_MM = 0.1          # a bead overlaps the stone's girdle outline by this much (it closes over the crown)
BEAD_RISE_MM = 0.08         # a bead set this much over a stone's seat plane passes above its crown's edge


# =================================================================================================================
# The intent, as a dict
# =================================================================================================================

def as_dict(intent) -> dict:
    """A DesignIntent (or its JSON) as a plain dict: elements, joints, stones, id_mm, karat, symmetry."""
    import copy
    import json
    if isinstance(intent, dict):
        return copy.deepcopy(intent)  # the builders settle stones on the metal they build: never the caller's copy
    return json.loads(intent.to_json())


def _stones_of(d: dict, part: str) -> list[dict]:
    return [s for s in d["stones"] if s.get("part") == part]


def _placement(s: dict, setting: str | None = None) -> StonePlacement:
    sz = tuple(s["size_mm"])
    return StonePlacement(s["shape"], sz, tuple(s["position"]), tuple(s.get("direction") or (0, 0, 1)),
                          setting or _setting(s.get("setting")), tuple(s["x_axis"]) if s.get("x_axis") else None,
                          s.get("material", "diamond"), s.get("part"))


def _setting(s):
    from cad.types import SETTINGS
    return s if s in SETTINGS else "prong"


# =================================================================================================================
# Frames
# =================================================================================================================

# the shank library builds in the draft frame (finger axis Z, head +Y); the contract frame is finger axis Y, head +Z:
# a +90° rotation about X takes one into the other ((x, y, z) -> (x, -z, y))
SHANK_TO_RING = np.array([[1.0, 0, 0, 0], [0, 0, -1.0, 0], [0, 1.0, 0, 0], [0, 0, 0, 1.0]])


def _moved(shape, M):
    """A shape (CadQuery or manifold3d) moved by the 4 × 4 matrix M."""
    import cadquery as cq
    import manifold3d as m3d
    if isinstance(shape, m3d.Manifold):
        return shape.transform(np.asarray(M, float)[:3].tolist())
    from OCP.gp import gp_Trsf
    trsf = gp_Trsf()
    trsf.SetValues(*[float(v) for v in np.asarray(M, float)[:3].ravel()])
    loc = cq.Location(trsf)
    if isinstance(shape, cq.Workplane):
        return cq.Workplane("XY").add([v.moved(loc) for v in shape.vals()])
    return shape.moved(loc)


def stone_frame(position, direction, x_axis=None, local_point=(0.0, 0.0, 0.0)) -> np.ndarray:
    """4 × 4 local → ring: local z along the stone's table normal, local x along its length (x_axis), and the local
    point (where the library puts the stone's girdle centre) onto the stone's position."""
    z = np.asarray(direction, float)
    z /= np.linalg.norm(z)
    x = np.asarray(x_axis if x_axis is not None else ([1.0, 0, 0] if abs(z[0]) < 0.9 else [0, 1.0, 0]), float)
    x = x - z * (x @ z)
    x /= np.linalg.norm(x)
    R = np.c_[x, np.cross(z, x), z]
    M = np.eye(4)
    M[:3, :3] = R
    M[:3, 3] = np.asarray(position, float) - R @ np.asarray(local_point, float)
    return M


# =================================================================================================================
# Bands and arms
# =================================================================================================================

def _loop(path: dict, lo: float = 0.0, hi: float = 180.0):
    """The element's samples from theta lo to hi on the +X side and mirrored to -theta, in sweep order (from -hi
    through 0 to hi when the range holds the head, from lo through 180 to -lo when it holds the bottom)."""
    th = np.asarray(path["theta"], float)
    keep = (th >= lo - 1e-9) & (th <= hi + 1e-9)
    cols = {k: np.asarray(path[k], float)[keep] for k in ("w", "t", "y", "r_in")}
    th = th[keep]
    if lo <= 0.0:  # through the head: -hi .. 0 .. hi
        order = np.r_[np.arange(len(th) - 1, 0, -1), np.arange(len(th))]
        sign = np.r_[-np.ones(len(th) - 1), np.ones(len(th))]
    else:  # through the bottom: lo .. 180 .. -lo
        order = np.r_[np.arange(len(th)), np.arange(len(th) - 2, -1, -1)]
        sign = np.r_[np.ones(len(th)), -np.ones(len(th) - 1)]
    out = {k: v[order] for k, v in cols.items()}
    out["theta"] = th[order] * sign
    if path.get("mirror") == "anti":  # a bypass twist (cad.shanks.twist_y): the mirrored side runs on -y
        out["y"] = out["y"] * sign
    return out


def _open_loop(path: dict, op: float) -> dict:
    """A band open at the head: from +op round the bottom to -op in one sweep order (_loop), its ends exactly at the
    opening (interpolated, as _side does), so whatever continues from the band's end meets its section there."""
    out = _loop(path, op, 180.0)
    th = np.asarray(path["theta"], float)
    if abs(out["theta"][0]) > op + 1e-6:
        sec = {k: float(np.interp(op, th, np.asarray(path[k], float))) for k in ("w", "t", "y", "r_in")}
        y_end = -sec["y"] if path.get("mirror") == "anti" else sec["y"]
        for k in ("w", "t", "r_in"):
            out[k] = np.r_[sec[k], out[k], sec[k]]
        out["y"] = np.r_[sec["y"], out["y"], y_end]
        out["theta"] = np.r_[op, out["theta"], -op]
    return out


def _closed_loop(path: dict) -> dict:
    """The whole band once round, from the head over +X, the bottom and -X back to just before the head."""
    out = _loop(path, 0.0, 180.0)
    head = int(np.argmin(np.abs(out["theta"])))
    out = {k: np.r_[v[head:], v[1:head]] for k, v in out.items()}  # -180 is the bottom again: one sample of it
    out["theta"] = np.unwrap(out["theta"], period=360.0)
    return out


def _tube(seg: dict, profile: str, edge: float, closed: bool = False, pieces: int = 1) -> list:
    """A band as manifold3d solids in the ring frame: the section (cad.shanks._profile_points, its corner rounds
    sampled in) carried along a cubic spline through the samples, its binormal along the finger (cad.shanks._frames), a
    ring of points every TUBE_STEP_MM. closed: the last ring meets the first, so a band has no end face and no seam.
    pieces: a strand that runs over itself is cut into this many solids sharing TUBE_OVERLAP rings, point for point."""
    from scipy.interpolate import CubicSpline

    from cad import shanks as SH
    th = np.radians(seg["theta"])
    r = np.asarray(seg["r_in"], float)
    P = np.c_[r * np.sin(th), r * np.cos(th), -np.asarray(seg["y"], float)]
    w, t = np.asarray(seg["w"], float), np.asarray(seg["t"], float)
    if closed:
        P, w, t = np.r_[P, P[:1]], np.r_[w, w[:1]], np.r_[t, t[:1]]
    u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    spl = CubicSpline(u, P, axis=0, bc_type="periodic" if closed else "not-a-knot")
    n = max(2, math.ceil(u[-1] / TUBE_STEP_MM) + 1)
    at = np.linspace(0, u[-1], n)
    if closed:  # two rings past each end, so the frames of the first and the last agree
        n -= 1
        step = u[-1] / n
        at = np.arange(-2, n + 2) * step
    L = spl(at % u[-1] if closed else at)
    _, rad, side = SH._frames(L)
    if closed:
        L, rad, side, at = L[2:-2], rad[2:-2], side[2:-2], at[2:-2]
    facets: dict = {}  # each corner's arc in as many facets as the section that needs most: one point count
    for _ in range(2):
        Q = [SH._profile_points(float(np.interp(a, u, w)), float(np.interp(a, u, t)), profile, edge, facets)[0] for a in at]
    Q = np.asarray(Q, float)
    V = L[:, None, :] + rad[:, None, :] * Q[..., 0:1] + side[:, None, :] * Q[..., 1:2]
    V = V @ SHANK_TO_RING[:3, :3].T
    if closed:
        return [_rings_solid(V, wrap=True)]
    ends = np.linspace(0, n - 1, pieces + 1).round().astype(int)
    return [_rings_solid(V[max(0, a - (TUBE_OVERLAP if a else 0)):b + 1]) for a, b in zip(ends, ends[1:])]


def _rings_solid(V: np.ndarray, wrap: bool = False):
    """The solid through rings of points (n, k, 3), closed on itself (wrap) or by a fan at each end."""
    n, k = V.shape[:2]
    F = K._quads(n, k, wrap=wrap)
    v = V.reshape(-1, 3)
    if not wrap:
        j = np.arange(k)
        F = np.r_[F, np.c_[np.full(k, n * k), (j + 1) % k, j],
                  np.c_[np.full(k, n * k + 1), (n - 1) * k + j, (n - 1) * k + (j + 1) % k]]
        v = np.vstack([v, V[0].mean(0), V[-1].mean(0)])
    a, b, c = v[F[:, 0]], v[F[:, 1]], v[F[:, 2]]
    if np.einsum("ij,ij->", a, np.cross(b, c)) < 0:
        F = F[:, ::-1]
    try:
        return K._solid(v, F, "band")
    except ValueError as err:
        raise PlanGap(f"a band does not close into a solid: {err}") from err


def _head_end(path: dict, params: dict) -> dict:
    """The band under the head takes the template's head-end section: the sketch's width there is the head's bulk
    (H6 read 10 mm under a 7 mm princess), not the band."""
    p = {k: list(v) if isinstance(v, list) else v for k, v in path.items()}
    if params.get("shaped"):  # already sectioned and smoothed, then its shoulders risen into the head (rise_shoulders)
        return p
    flare = bool(params.get("flare"))  # a band that widens into its head (cad.shanks.flare_w): its width is designed
    wt = float(params.get("width_top") or params.get("wire_w") or max(p["w"]))
    tt = float(params.get("thickness_top") or params.get("wire_t") or max(p["t"]))
    for i, th in enumerate(p["theta"]):
        if th <= HEAD_SECTOR_DEG:
            p["w"][i] = p["w"][i] if flare else min(p["w"][i], max(wt, p["w"][-1]))
            p["t"][i] = min(p["t"][i], max(tt, p["t"][-1]) + 0.3)
    # a designer's band tapers smoothly: the sketch's 5° samples carry Tripo's lumps (a kink where the head sector
    # ends, wobbling W and T): Gaussian over 12°, mirrored at the head and the bottom so the ends stay symmetric
    for k in ("w", "t"):
        p[k] = list(_smooth_theta(np.asarray(p[k], float), SMOOTH_DEG / 5.0))
    return p


def _smooth_theta(x: np.ndarray, sigma: float) -> np.ndarray:
    from scipy.ndimage import gaussian_filter1d
    return gaussian_filter1d(x, sigma, mode="mirror")


def _edge_radius(e: dict, default: float = 0.12) -> float:
    """An element's edge round: its surface's edge_radius (a flowing part), or its edge_radius_max (a crisp one: the
    halo's 0.05; the intent's word on the finish), else the template's edge_round, else default."""
    sf = e.get("surface") or {}
    return float(sf.get("edge_radius") or sf.get("edge_radius_max") or e["params"].get("edge_round") or default)


def band_section(profile: str | None) -> str:
    """The shank library's section for a reading's profile id. An id with no section is a gap, never a flat band."""
    if profile is None:
        return DEFAULT_PROFILE
    if profile not in PROFILES:
        raise PlanGap(f"shank.profile = {profile}: no band section for it (known: {', '.join(PROFILES)})")
    return PROFILES[profile]


def _rows_side_by_side(d: dict, stones: list[dict]) -> bool:
    """Several pave fields share these stones' metal (cad.band_field)."""
    fields = {r["group"] for r in d.get("counts") or [] if r["arrangement"] == "pave_field"}
    return len(fields & {s.get("group") for s in stones}) > 1


def build_bands(d: dict, report: list) -> list[Part]:
    els = {e["name"]: e for e in d["elements"]}
    shank = els.get("shank")
    if shank is None or not shank.get("path"):
        raise PlanGap("no shank element with a path")
    arms = [e for e in d["elements"] if e["template"].endswith(".arm")]
    prof = band_section(shank["params"].get("profile"))
    edge = _edge_radius(shank)
    parts = []
    if not arms:
        path = _head_end(shank["path"], shank["params"])
        strand = shank["params"].get("strand") if shank["params"].get("layout") == "ends" else None
        op = 0.0 if shank["params"].get("culet_pocket") else float(shank["params"].get("head_open_deg") or 0.0)
        if strand:  # a head on each end (cad.end_heads)
            solid, how = _tube(strand, prof, edge)[0], "one strand from head to head"
        elif op > 0.0:  # open at the head (a butterfly's bypass ends)
            solid, how = _tube(_open_loop(path, op), prof, edge)[0], f"band from {op}° round the bottom to -{op}°"
        else:
            solid, how = _tube(_closed_loop(path), prof, edge, closed=True)[0], "one closed band"
        parts.append(Part("shank", "shank", solid, meta={"template": shank["template"], "how": how}))
    elif shank["params"].get("layout") in ("spiral", "eye"):
        # one wire coiling round the finger; bars between successive turns at the back. An eye bypass's strand, whose
        # tips cross onto the other pass, comes in pieces of at most SPIRAL_PIECE_DEG: none runs over itself
        from cad import ornaments as O
        for a in arms:
            ap = {k: np.asarray(a["path"][k], float) for k in ("theta", "w", "t", "y", "r_in")}
            turn = float(np.ptp(ap["theta"]))
            alone = shank["params"]["layout"] == "spiral" and turn <= 360.0 + 1e-6
            solids = _tube(ap, prof, edge, pieces=1 if alone else math.ceil(turn / SPIRAL_PIECE_DEG))
            for k, solid in enumerate(solids):
                parts.append(Part(a["name"] if alone else f"{a['name']}_{k}", "shank", solid,
                                  meta={"template": a["template"], "how": f"a strand turning {turn:.0f} deg"}))
        r0 = d["id_mm"] / 2
        t = float(shank["params"].get("thickness_bottom") or 1.0)
        bar_d = min(t, float(shank["params"].get("row_w") or t))
        rr = r0 + t / 2
        bars = []
        # an eye bypass (cad.shanks.eye_strand) is one strand: no piece holds both a tip and the pass it runs into
        for deg in (shank["params"].get("bars_deg") or [180.0]) if shank["params"]["layout"] == "spiral" else []:
            pts = []
            for a in arms:
                th = np.asarray(a["path"]["theta"], float)
                if th.min() - 1e-6 <= deg <= th.max() + 1e-6:
                    pts.append(float(np.interp(deg, th, a["path"]["y"])))
            pts.sort()
            ar = math.radians(deg)
            for y0, y1 in zip(pts, pts[1:]):
                if y1 - y0 > bar_d:
                    bars.append(O.polywire([(rr * math.sin(ar), y0, rr * math.cos(ar)), (rr * math.sin(ar), y1, rr * math.cos(ar))],
                                           bar_d, name="bar").shape)
        if bars:
            import cadquery as cq
            sh = cq.Workplane("XY").add(bars[0])
            for b in bars[1:]:
                sh = sh.union(cq.Workplane("XY").add(b))
            parts.append(Part("turn_bars", "shank", sh, meta={"how": f"{len(bars)} bars Ø{bar_d:.2f} between the turns"}))
    elif shank["params"].get("layout") in ("rows", "crossover"):
        # a wrap / stacked ring: every row a whole band at its own place along the finger, bars between neighbouring
        # rows at the back
        from cad import ornaments as O
        for a in arms:
            parts.append(Part(a["name"], "shank", _tube(_closed_loop(a["path"]), prof, edge, closed=True)[0],
                              meta={"template": a["template"], "how": "one closed row"}))
        ys = sorted(float(np.mean(a["path"]["y"])) for a in arms)
        r0 = d["id_mm"] / 2
        t = float(shank["params"].get("thickness_bottom") or 1.0)
        bar_d = min(t, float(shank["params"].get("row_w") or t))
        bars = []
        rows_only = shank["params"]["layout"] == "rows"  # crossover strands are already one band at the back
        for deg in (shank["params"].get("bars_deg") or [180.0]) if rows_only else []:
            for side in ((1,) if abs(deg - 180) < 1e-6 else (1, -1)):
                a_ = math.radians(side * deg)
                rr = r0 + t / 2
                for y0, y1 in zip(ys, ys[1:]):
                    bars.append(O.polywire([(rr * math.sin(a_), y0, rr * math.cos(a_)), (rr * math.sin(a_), y1, rr * math.cos(a_))],
                                           bar_d, name="bar").shape)
        if bars:
            import cadquery as cq
            sh = cq.Workplane("XY").add(bars[0])
            for b in bars[1:]:
                sh = sh.union(cq.Workplane("XY").add(b))
            parts.append(Part("row_bars", "shank", sh, meta={"how": f"{len(bars)} bars Ø{bar_d:.2f} between the rows"}))
    else:
        fork = float(shank["params"].get("fork_deg") or 70.0)
        # the band starts at the fork, where the arms still lie on it (started before it, its full end face stood 0.2
        # over the parting arms: W2's step where an arm leaves the band). It grows out of the arms over its first
        # sample step and the arms sink into it over the next, so each end face lies inside the other: walls that
        # nearly coincide union into a wavy seam (W2's "torn groove"), an arm ending flush with the full band left a
        # seam line. On the intent's own samples: resampled finer, the parting arms' sweep no longer closed
        th_s = np.asarray(shank["path"]["theta"], float)
        b0 = float(th_s[th_s >= fork - 1e-9][0])
        c = b0 + float(np.diff(th_s).min())
        a_end = c + float(np.diff(th_s).min())
        bottom = _loop(shank["path"], lo=fork, hi=180.0)
        k = np.clip((c - np.abs(bottom["theta"])) / (c - b0), 0.0, 1.0)
        bottom["w"] = bottom["w"] - FORK_INSET_MM * 2 * k
        bottom["t"] = bottom["t"] - FORK_INSET_MM * k
        parts.append(Part("shank", "shank", _tube(bottom, prof, edge)[0],
                          meta={"template": shank["template"], "how": f"band from {fork:.0f}° to the bottom"}))
        for a in arms:
            ap = _head_end(a["path"], {**shank["params"], **a["params"]})
            seg = _loop(ap, lo=0.0, hi=min(180.0, a_end))
            ka = np.clip((np.abs(seg["theta"]) - c) / (a_end - c), 0.0, 1.0)
            seg["w"] = seg["w"] - FORK_INSET_MM * 2 * ka
            seg["t"] = seg["t"] - FORK_INSET_MM * ka
            a_edge = min(_edge_radius(a, edge), 0.3 * float(a["params"].get("wire_w", 1)))
            parts.append(Part(a["name"], "shank", _tube(seg, prof, a_edge)[0],
                              meta={"template": a["template"], "how": f"arm from the head to {a_end:.0f}°"}))
    report.append({"element": "bands", "built": [p.name for p in parts], "profile": prof})
    return parts


# =================================================================================================================
# Heads
# =================================================================================================================

def _local_stone(part: Part) -> np.ndarray:
    return np.asarray(part.stones[0].position, float) if part.stones else np.zeros(3)


BEZEL_FOOT_MM = 0.6  # a low bezel's foot stays this far over the finger, in the band


def _room_over_finger(id_mm: float, s: dict, shape: str, W: float) -> float:
    """How tall a bezel may be, lip down: a low one ends on the band, not in the bore, whose pocket clears the culet."""
    from cad import heads as H
    girdle = float(np.dot(s["position"], s.get("direction") or (0, 0, 1))) - id_mm / 2
    return girdle + H.seat_rules.bezel_lip_height(H.proportions(shape, W)["crown"]) - BEZEL_FOOT_MM


CROWN_SINK_MM = 0.3  # a crown's foot ring is sunk this deep into the band it stands on


def _crown_depth(d: dict, s: dict, shape: str, W: float) -> float:
    """How far under its seat plane a crown's foot is: on the band's top, and never up against the stone's culet."""
    from cad import heads as H
    sh = next(e for e in d["elements"] if e["name"] == "shank")
    path = _head_end(sh["path"], sh["params"])
    band = float(np.interp(0.0, path["theta"], np.asarray(path["r_in"], float) + np.asarray(path["t"], float)))
    pr = H.proportions(shape, W)
    seat = float(np.dot(s["position"], s.get("direction") or (0, 0, 1))) - H.girdle_z(shape, W) - pr["girdle"] / 2
    return max(seat - band + CROWN_SINK_MM, pr["pavilion"] - H.girdle_z(shape, W) + H.HEAD_RULES["culet_clear"])


def _band_top(d: dict) -> tuple[float | None, float | None]:
    """The shank's (width, outer radius) under the head; Nones for a piece with no shank path."""
    sh = next((e for e in d.get("elements", []) if e["name"] == "shank" and "path" in e), None)
    if sh is None:
        return None, None
    path = _head_end(sh["path"], sh["params"])
    outer = np.asarray(path["r_in"], float) + np.asarray(path["t"], float)
    return float(np.interp(0.0, path["theta"], path["w"])), float(np.interp(0.0, path["theta"], outer))


def build_centre(d: dict, e: dict, karat: int) -> tuple[Part, np.ndarray]:
    """A claw or bezel head on the intent's centre stone. Returns the placed part and its frame."""
    from cad import heads as H
    st = _stones_of(d, e["name"])
    if not st:
        raise PlanGap(f"{e['name']}: no stone")
    s = st[0]
    p = e["params"]
    L, W = (list(p["stone"]) + [p["stone"][-1]])[:2] if isinstance(p.get("stone"), (list, tuple)) else (p["stone"],) * 2
    L, W = max(L, W), min(L, W)
    shape = p.get("shape") or s["shape"]
    if e["template"] == "head.bezel":
        part = H.bezel_head(shape, L, W, karat=karat, material=s.get("material") or "diamond", name=e["name"],
                            walls=(p["wall_base"], p["wall_lip"]) if p.get("wall_base") else None)
        room = _room_over_finger(d["id_mm"], s, shape, W) if d.get("id_mm") else math.inf
        if part.meta["height"] > room:
            part = H.bezel_head(shape, L, W, height=room, karat=karat, material=s.get("material") or "diamond",
                                name=e["name"], walls=(p["wall_base"], p["wall_lip"]) if p.get("wall_base") else None)
    else:
        band_w, band_r = _band_top(d)
        round_finger = abs(float((s.get("x_axis") or (1.0, 0.0, 0.0))[1])) < 0.5  # its length runs round the finger
        part = H.claw_head(shape, L, W, n_claws=p.get("prongs"), karat=karat, name=e["name"],
                           material=s.get("material") or "diamond", double=p.get("double", False),
                           compass=bool(p.get("compass")), v_tips=bool(p.get("v_tips")), claw_d=p.get("prong_d"),
                           rails=int(p.get("rails", 1)), gallery_rail=bool(p.get("gallery_rail", True)),
                           crown_depth=_crown_depth(d, s, shape, W) if p.get("crown") and d.get("id_mm") else None,
                           band_w=band_w, saddle_r=band_r if round_finger and shape in H.CORNERED_FANCY else None)
    M = stone_frame(s["position"], s.get("direction") or (0, 0, 1), s.get("x_axis"), _local_stone(part))
    return H.place(part, M), M


def _bezel_wall(p: dict, karat: int) -> float:
    from cad import heads as H
    stone = p["stone"] if isinstance(p["stone"], (list, tuple)) else (p["stone"],)
    return float(p.get("wall_base") or H.seat_rules.bezel_walls(min(stone), karat)[0])


def _halo_gap(centre_el: dict, karat: int) -> float | None:
    """The centre's girdle to the halo's melee girdles: past a bezel's wall (its seats cut that wall to a knife edge
    once the melee sit at the centre's girdle), else the head library's halo_gap."""
    from cad import heads as H
    if centre_el["template"] != "head.bezel":
        return None
    return max(H.HEAD_RULES["halo_gap"], H.HEAD_RULES["fit"] + _bezel_wall(centre_el["params"], karat) + HALO_BEZEL_CLEAR_MM)


def build_halo(d: dict, e: dict, centre_el: dict, centre_frame: np.ndarray, karat: int) -> Part:
    from cad import heads as H
    p, c = e["params"], centre_el["params"]
    L, W = (list(c["stone"]) + [c["stone"][-1]])[:2]
    L, W = max(L, W), min(L, W)
    own = _stones_of(d, e["name"])
    part = H.halo_head(c.get("shape") or p.get("outline") or "round", L, W, melee_d=float(p["stone"]), karat=karat,
                       material=(own[0].get("material") if own else None) or "diamond", name=e["name"],
                       edge=_edge_radius(e, H.HALO_EDGE_MM),
                       gap=_halo_gap(centre_el, karat), count=len(own) or None)
    if "said" in part.meta:  # the design's stones are counted: a halo short of them is another ring (CC-07)
        raise PlanGap(f"{e['name']}: {part.meta['said']}")
    return H.place(part, centre_frame)


def build_halo_gallery(d: dict, halo: Part, asm: Assembly, frame: np.ndarray) -> Part | None:
    """The open under-gallery the design asks for, between the halo and the band; None when it asks for none or the
    halo sits too low for one (the halo's skirt closes that gap)."""
    from cad import heads as H
    e = next((x for x in d["elements"] if x["template"] == "head.halo.gallery"), None)
    if e is None:
        return None
    shank = next(x for x in d["elements"] if x["name"] == "shank")
    top = np.linalg.inv(frame) @ np.r_[0.0, 0.0, d["id_mm"] / 2 + float(np.interp(0.0, shank["path"]["theta"],
                                                                                  shank["path"]["t"])), 1.0]
    room = halo.meta["plate_z"] - float(top[2])
    if room < H.GALLERY_LEAST_MM:
        return None
    centre = next(p for p in asm.parts if (p.meta or {}).get("kind") in ("bezel", "claw"))
    collet = H.HEAD_RULES["fit"] + centre.meta["wall"] if centre.meta["kind"] == "bezel" else 0.0
    part = H.halo_gallery(halo, room, collet, float(e["params"].get("frame_t") or 1.0), name=e["name"])
    return H.place(part, frame)


HALO_BEZEL_CLEAR_MM = 0.1  # a halo round a bezel: its melee girdles this far outside the bezel's wall
HALO_SKIRT_MM = 0.5  # the wall that carries a halo's outline down to the finger curve


def halo_skirt(halo: Part, deeper: float = 0.0) -> Part | None:
    """A halo's underside that follows the finger curve: a wall HALO_SKIRT_MM thick round the halo's outline, from its
    plate down to a cylinder concentric with the band through the plate's underside at the head. A flat plate over
    the band's curve stood 1.4 mm over the band at the centre but 2.5-2.7 mm at its long ends (W3). Carried down to
    the band all round, the wall made W3's halo a solid box. deeper: that much further down, over a band whose top is
    domed. Ring frame: finger axis Y, head +Z."""
    import manifold3d as m3d
    hm = robust_manifold(halo.shape, 0.005, 5.0)
    if hm.is_empty():
        return None
    zt = float(hm.bounding_box()[2])  # the plate's underside at the head: the wall's top ...
    rb = zt - deeper                  # ... and the radius it ends on
    foot = hm.project().hull()
    wall = foot - foot.offset(-HALO_SKIRT_MM, m3d.JoinType.Round)
    slab = m3d.Manifold.extrude(wall, zt - rb + 4.0 + 0.1).translate([0.0, 0.0, rb - 4.0])
    finger = m3d.Manifold.cylinder(60.0, rb, rb, 360, True).rotate([90.0, 0.0, 0.0])
    skirt = slab - finger
    if skirt.volume() < 1e-3:
        return None
    return Part(f"{halo.name}_skirt", "setting", skirt, meta={"kind": "halo_skirt", "radius": round(rb, 3)})


def build_cluster(d: dict, e: dict, karat: int) -> tuple[Part, np.ndarray]:
    """Shared-claw cluster on the intent's layout: the head frame at the mean girdle plane, stones by (u, v)."""
    from cad import heads as H
    st = _stones_of(d, e["name"])
    if not st:
        raise PlanGap(f"{e['name']}: no stones")
    P = np.array([s["position"] for s in st], float)
    spec = []
    for s, q in zip(st, P):
        sz = list(s["size_mm"])
        L, W = (max(sz), min(sz)) if len(sz) > 1 else (sz[0], sz[0])
        xa = s.get("x_axis") or (1.0, 0.0, 0.0)
        ang = math.degrees(math.atan2(xa[1], xa[0]))
        spec.append({"shape": s["shape"], "L": L, "W": W, "x": float(q[0]), "y": float(q[1]), "angle": ang})
    part = H.cluster_head(spec, karat=karat, material=st[0].get("material") or "diamond", name=e["name"])
    # the library seats every stone on z = 0 of the head frame; the intent's girdles sit on a gentle dome: the
    # frame goes to the highest girdle so no stone sinks below the intent's height
    z0 = float(P[:, 2].max()) - float(np.mean([s.position[2] for s in part.stones]) if part.stones else 0.0)
    M = np.eye(4)
    M[2, 3] = z0
    return H.place(part, M), M


CLUSTER_GAP = (0.05, 0.1)  # girdle to girdle between packed cluster stones (W2's ovals touch with shared claws)
CLUSTER_NEIGHBOUR_MM = 0.7  # stones whose girdles come this close in the intent are neighbours, packed together,
CLUSTER_NEIGHBOUR_REL = 0.2  # and no farther than this x the smallest stone's width


def _girdle_outline(s: dict, n: int = 96) -> np.ndarray:
    from cad import heads as H
    sz = sorted(s["size_mm"], reverse=True)
    L, W = (sz[0], sz[1]) if len(sz) > 1 else (sz[0], sz[0])
    M = stone_frame(s["position"], s.get("direction") or (0, 0, 1), s.get("x_axis"))
    return np.c_[H.outline_points(s["shape"], L, W, n), np.zeros(n)] @ M[:3, :3].T + M[:3, 3]


def _girdle_gap(a: np.ndarray, b: np.ndarray) -> tuple[float, np.ndarray, np.ndarray]:
    D = np.linalg.norm(a[:, None] - b[None], axis=2)
    i, j = np.unravel_index(np.argmin(D), D.shape)
    return float(D[i, j]), a[i], b[j]


def _rot(u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """The smallest rotation taking unit u to unit v."""
    w = np.cross(u, v)
    c = float(u @ v)
    if np.linalg.norm(w) < 1e-12:
        return np.eye(3)
    K = np.array([[0, -w[2], w[1]], [w[2], 0, -w[0]], [-w[1], w[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)


def pack_cluster(st: list[dict], gap=CLUSTER_GAP, iters: int = 400) -> tuple[list[dict], dict]:
    """A cluster's stones packed edge to edge on their dome, the way a designer lays them: the intent gives which
    stones, their order and the outline; on a curved dome its spacing opens (the stones tilt apart) and its ends stand
    off. Each stone slides along the dome (a sphere fitted to the stone centres; each keeps its own height over it and
    turns with it) toward its neighbours (girdles within CLUSTER_NEIGHBOUR_MM, at most CLUSTER_NEIGHBOUR_REL x the
    smallest width, in the intent) until every neighbour pair
    is `gap` apart girdle to girdle; any other pair closer than gap[0] is pushed apart; mirror partners about x = 0
    stay mirrored. Returns the moved stones and {before, after} girdle gaps per neighbour pair."""
    st = [dict(s) for s in st]
    n = len(st)
    if n < 2:
        return st, {}
    P = np.array([s["position"] for s in st], float)
    A = np.c_[2 * P, np.ones(n)]
    sol = np.linalg.lstsq(A, (P ** 2).sum(1), rcond=None)[0]
    ctr = sol[:3]
    rad = np.sqrt(np.maximum(sol[3] + ctr @ ctr, 1e-12))
    flat = n < 4 or not np.isfinite(rad) or rad > 200
    hgt = np.linalg.norm(P - ctr, axis=1) if not flat else None
    mirror = [int(np.argmin(np.linalg.norm(P * [-1, 1, 1] - p, axis=1))) for p in P]
    mirror = [m if np.linalg.norm(P[m] * [-1, 1, 1] - P[i]) < 0.05 else None for i, m in enumerate(mirror)]
    O = [_girdle_outline(s) for s in st]
    wmin = min(min(s["size_mm"]) for s in st)
    reach = min(CLUSTER_NEIGHBOUR_MM, CLUSTER_NEIGHBOUR_REL * wmin)  # H2's 1.4 mm rounds: a diagonal 0.54 apart is not
    nb = [(i, j) for i in range(n) for j in range(i + 1, n) if _girdle_gap(O[i], O[j])[0] <= reach]
    before = {f"{i}-{j}": round(_girdle_gap(O[i], O[j])[0], 3) for i, j in nb}
    target = (gap[0] + gap[1]) / 2
    for _ in range(iters):
        move = np.zeros((n, 3))
        worst = 0.0
        for i in range(n):
            for j in range(i + 1, n):
                g, a, b = _girdle_gap(O[i], O[j])
                if (i, j) in nb or g < gap[0]:
                    err = g - target
                    worst = max(worst, 0.0 if gap[0] <= g <= gap[1] else abs(err))
                    u = O[j].mean(0) - O[i].mean(0)  # centre to centre: once girdles cross, the nearest points say nothing
                    u = u / max(np.linalg.norm(u), 1e-9)
                    move[i] += 0.5 * err * u
                    move[j] -= 0.5 * err * u
        if worst == 0.0:
            break
        raw = move.copy()
        for i in range(n):  # mirror partners move as mirror images (averaged from the raw moves, both ways alike)
            if mirror[i] is not None and mirror[i] != i:
                move[i] = 0.5 * (raw[i] + raw[mirror[i]] * [-1, 1, 1])
            elif mirror[i] == i:
                move[i][0] = 0.0
        for i, s in enumerate(st):
            p0 = np.asarray(s["position"], float)
            p1 = p0 + 0.5 * move[i]
            if not flat:  # back onto the dome at the stone's own height, turned with it
                r0, r1 = (p0 - ctr) / np.linalg.norm(p0 - ctr), (p1 - ctr) / np.linalg.norm(p1 - ctr)
                p1 = ctr + r1 * hgt[i]
                Rm = _rot(r0, r1)
                s["direction"] = list(Rm @ np.asarray(s.get("direction") or (0, 0, 1), float))
                if s.get("x_axis"):
                    s["x_axis"] = list(Rm @ np.asarray(s["x_axis"], float))
            s["position"] = list(p1)
            O[i] = _girdle_outline(s)
    after = {f"{i}-{j}": round(_girdle_gap(O[i], O[j])[0], 3) for i, j in nb}
    for s in st:
        s["position"] = [round(float(v), 4) for v in s["position"]]
        for k in ("direction", "x_axis"):
            if s.get(k):
                v = np.asarray(s[k], float)
                s[k] = [round(float(x), 5) for x in v / np.linalg.norm(v)]
    return st, {"before": before, "after": after}


def build_cluster_open(d: dict, e: dict, karat: int) -> Part:
    """A designer's cluster (W2's 10 ovals): every stone at its own intent placement (on the gentle dome, tilted out),
    each in an open basket ring under its girdle; one SHARED claw wherever two girdles nearly touch (it holds both),
    single claws on the outside; the baskets are joined by the claws, and the cluster stands on posts. No solid plate:
    light reaches every pavilion and the gallery is open, as the photo and the designer files show."""
    from cad import heads as H
    from cad.quality import STONE
    st = _stones_of(d, e["name"])
    if not st:
        raise PlanGap(f"{e['name']}: no stones")
    # packed edge to edge on the dome before anything is placed round them, so the shared claws are real; the intent's
    # stone records take the packed places (the assembly's stones and the seats are these)
    packed, packing = pack_cluster(st)
    for s0, s1 in zip(st, packed):
        s0.update(position=s1["position"], direction=s1.get("direction"), x_axis=s1.get("x_axis"))
    frames, outlines, info = [], [], []
    for s in st:
        sz = list(s["size_mm"])
        L, W = (max(sz), min(sz)) if len(sz) > 1 else (sz[0], sz[0])
        shape = s["shape"]
        pr = H.proportions(shape, W)
        zl = H.girdle_z(shape, W) + pr["girdle"] / 2
        M = stone_frame(s["position"], s.get("direction") or (0, 0, 1), s.get("x_axis"), (0.0, 0.0, zl))
        o = H.outline_points(shape, L, W, 96)
        R, t = M[:3, :3], M[:3, 3]
        outlines.append(np.c_[o, np.full(len(o), H.girdle_z(shape, W) + pr["girdle"] / 2)] @ R.T + t)
        frames.append(M)
        info.append((shape, L, W, pr, H.girdle_z(shape, W)))
    Wmin = min(i[2] for i in info)
    pd = H.prong_d(Wmin, karat)
    wire = max(0.7, 0.8 * pd)
    shapes, cutters, stones, rings = [], [], [], []
    for (shape, L, W, pr, zg), M, s in zip(info, frames, st):
        R, t = M[:3, :3], M[:3, 3]
        # the basket ring: under the girdle, at 0.8 of the outline (it bears on the pavilion). No crest of it stands over
        # the girdle: a small stone's seat cut it there into a tongue 0.09 thick over the crown (rg188, edge.feather)
        zb = zg - max(0.45 * pr["pavilion"], wire / 2)
        ring = np.c_[H.outline_points(shape, L, W, 64) * 0.8, np.full(64, zb)] @ R.T + t
        rings.append(ring)
        shapes.append(_moved(K.rail(H.outline(shape, L, W, fill=True).at(0.0, 0.8), 0.0, zb, wire)[0], M))
        cutters.append(_moved(H.seat_cutter(shape, L, W, depth=3.0), M))
        stones.append(StonePlacement(shape, (W,) if shape == "round" else (L, W), tuple(t + R @ [0, 0, zg + pr["girdle"] / 2]),
                                     tuple(R[:, 2]), "cluster", tuple(R[:, 0]) if shape != "round" else None,
                                     s.get("material") or "diamond", e["name"]))  # job.colour_stones' material
    # claws: shared where two girdles come within 0.6 mm, single on the open sides
    claws = []
    for i in range(len(outlines)):
        for j in range(i + 1, len(outlines)):
            D = np.linalg.norm(outlines[i][:, None] - outlines[j][None], axis=2)
            k = np.unravel_index(np.argmin(D), D.shape)
            if D[k] <= 0.6:
                n = frames[i][:3, 2] + frames[j][:3, 2]
                claws.append(((outlines[i][k[0]] + outlines[j][k[1]]) / 2, n / np.linalg.norm(n), (i, j)))
    centre = np.mean([o.mean(0) for o in outlines], axis=0)
    for i, o in enumerate(outlines):
        c = o.mean(0)
        n = frames[i][:3, 2]
        out = c - centre
        out -= n * (out @ n)
        out = out / np.linalg.norm(out) if np.linalg.norm(out) > 1e-6 else frames[i][:3, 0]
        side = np.cross(n, out)
        for a in np.radians([-55, 55]):
            v = math.cos(a) * out + math.sin(a) * side
            q = o[np.argmax((o - c) @ v)]
            if all(np.linalg.norm(q - cp) > 1.6 * pd for cp, _, _ in claws):
                claws.append((q, n, (i,)))
        # an outer stone of a ring has all its shared claws on the inner side, and those crowd out the two above
        # only claws that reach over this girdle count: a shared claw midway across a 0.6 gap barely touches it
        held = [cp - c for cp, _, owners in claws if i in owners and np.linalg.norm(o - cp, axis=1).min()
                < pd * (1.15 if len(owners) == 2 else 1.0) / 2 - STONE["contact_mm"]]
        for _ in range(3):  # a claw in the middle of the widest bare arc, until the gate's limit is met
            turns = np.sort([math.atan2(v @ side, v @ out) for v in held])
            gaps = np.diff(np.r_[turns, turns[:1] + 2 * math.pi]) if len(turns) else np.array([2 * math.pi])
            k = int(np.argmax(gaps))
            if math.degrees(gaps[k]) <= STONE["hold_gap_deg"]:
                break
            a = (turns[k] if len(turns) else -math.pi) + gaps[k] / 2
            q = o[np.argmax((o - c) @ (math.cos(a) * out + math.sin(a) * side))]
            claws.append((q, n, (i,)))
            held.append(q - c)
    for q, n, owners in claws:
        dd = pd * (1.15 if len(owners) == 2 else 1.0)
        # the claw's top where the head library puts it (heads.retainer_top, CONVENTIONS §3): 0.6-1.0 over the girdle
        # top for stones of 3 mm and up, over the seat below that (0.35 x crown left W2's tops 0.23 over the girdle)
        W_ = min(info[i][2] for i in owners)
        zt = max(info[i][4] + info[i][3]["girdle"] for i in owners)  # girdle top over the seat
        zc = max(info[i][4] + info[i][3]["girdle"] / 2 for i in owners)  # q: the girdle centre over the seat
        tip = q + n * (H.retainer_top(W_, zt, dd) - dd / 2 - zc)
        base = q - n * (0.55 * max(info[i][3]["pavilion"] for i in owners))
        shapes.append(_leg(base, tip, dd, dd))
    # the gallery: every basket tied to the cluster along a minimum spanning tree of the stone centres (a bridge
    # wire at basket level wherever the tree's edge is not already a shared claw): no stone hangs on its own
    from scipy.sparse.csgraph import minimum_spanning_tree
    C = np.array([o.mean(0) for o in outlines])
    Dm = np.linalg.norm(C[:, None] - C[None], axis=2)
    mst = minimum_spanning_tree(Dm).tocoo()
    linked = {tuple(sorted(c[2])) for c in claws if len(c[2]) == 2}
    bridges = 0
    for i, j in zip(mst.row, mst.col):
        if tuple(sorted((int(i), int(j)))) in linked:
            continue
        ri = rings[i]
        rj = rings[j]
        D = np.linalg.norm(ri[:, None] - rj[None], axis=2)
        a, b = np.unravel_index(np.argmin(D), D.shape)
        shapes.append(_leg(ri[a], rj[b], wire, wire))
        bridges += 1
    # where the cluster stands: over the band (|y| <= 1 mm of the head's middle, where the band runs round the finger),
    # on the outside of the outermost basket wire on each side (+x / -x, two each), so every post drops radially
    # into the band clear of every stone. Feet under a culet met no metal once the cluster ended in a single tip
    # stone (W2's 2nd body); feet at the far ends slanted under the end stones toward the band (6 % of a stone in
    # metal); feet on a ring's inner side ran through the neighbours' pavilions (H2: 20 %)
    pts = np.vstack([np.c_[r_, np.full(len(r_), k)] for k, r_ in enumerate(rings)])
    feet = []
    for sx in (1.0, -1.0):
        for lo, hi in ((0.0, 1.0), (-1.0, 0.0)):
            sel = pts[(pts[:, 1] >= lo) & (pts[:, 1] <= hi)]
            if not len(sel):
                continue
            q = sel[int(np.argmax(sx * sel[:, 0]))]
            out = np.r_[q[:2] - C[int(q[3])][:2], 0.0]
            out /= np.linalg.norm(out) + 1e-12
            feet.append((q[:3] + out * 0.5 * wire).tolist())  # on the wire's outside: the post clears the pavilion
    if not feet:  # no basket over the band's middle: the outermost stones' outer sides
        mid = C.mean(0)
        for k in sorted({int(np.argmax(C[:, 0])), int(np.argmin(C[:, 0]))}):
            q = rings[k][int(np.argmax(np.linalg.norm(rings[k][:, :2] - mid[:2], axis=1)))]
            feet.append(q.tolist())
    return Part(e["name"], "head", K.union(shapes), stones, cutters=cutters,
                meta={"kind": "cluster", "feet": feet, "baskets": [r_.tolist() for r_ in rings],
                      "basket_centres": C.tolist(), "wire": wire, "bridges": bridges, "stones": len(stones), "claws": len(claws),
                      "shared_claws": sum(1 for c in claws if len(c[2]) == 2), "prong_d": round(pd, 3),
                      "packing": packing})


def carrier_ys(d: dict) -> list[float]:
    """Where the band runs along the finger under the head (theta 0): each split arm's centre line there, else the
    shank's."""
    def y0(path):
        th = np.abs(np.asarray(path["theta"], float))
        return float(np.asarray(path["y"], float)[int(np.argmin(th))])
    arms = [a for a in d["elements"] if a["template"].endswith(".arm") and a.get("path")]
    ys = sorted({round(y0(a["path"]), 3) for a in arms})
    if not ys:
        sh = next((e for e in d["elements"] if e["name"] == "shank" and e.get("path")), None)
        ys = [round(y0(sh["path"]), 3)] if sh else [0.0]
    return ys


def cluster_feet(part: Part, d: dict) -> np.ndarray | None:
    """A cluster's feet over the band that carries it: per carrier line (a split's arms, else the shank) and per side
    across the finger, the outermost basket point within 1 mm of the line, on the wire's outside, so every post drops
    radially into metal. Feet over a split's open middle slanted to the nearest arm across the opening (W2 round 1)."""
    m = part.meta or {}
    if not m.get("baskets"):
        return None
    C = np.asarray(m["basket_centres"], float)
    pts = np.vstack([np.c_[np.asarray(r_, float), np.full(len(r_), k)] for k, r_ in enumerate(m["baskets"])])
    feet = []
    for yc in carrier_ys(d):
        sel = pts[np.abs(pts[:, 1] - yc) <= 1.0]
        for sx in (1.0, -1.0):
            if not len(sel):
                continue
            q = sel[int(np.argmax(sx * sel[:, 0]))]
            out = np.r_[q[:2] - C[int(q[3])][:2], 0.0]
            out /= np.linalg.norm(out) + 1e-12
            feet.append(q[:3] + out * 0.5 * float(m.get("wire", 0.7)))
    return np.asarray(feet) if feet else None


def head_feet(part: Part, frame: np.ndarray) -> np.ndarray:
    """Where a placed head stands: four points under it in the ring frame (claw feet at the basket, a bezel's collet
    corners, a halo plate's outline, a cluster's outermost stones)."""
    from cad import heads as H
    m = part.meta or {}
    kind = m.get("kind")
    if kind in ("claw", "bezel", "halo_gallery"):
        if kind != "bezel":
            loc = [np.asarray(f, float) for f in m["feet"]]
        else:
            o = H.outline_points(m["shape"], *m["size"], 8)
            loc = [np.r_[q, m["bottom"] + 0.3] for q in o[1::2]]
    elif kind == "halo":
        o = np.asarray([st.position for st in part.stones], float)
        return _corners(o, part.meta.get("seat_z", 0.0))
    elif m.get("feet"):  # a cluster's own feet, on its outermost baskets (already in the ring frame)
        return _under_girdle(np.asarray(m["feet"], float))
    else:  # anything else: the outermost stones, under their pavilions
        P = np.asarray([st.position for st in part.stones], float)
        return _corners(P, None) - [0, 0, 0.6 * float(np.mean([min(st.size_mm) for st in part.stones]))]
    R, t = frame[:3, :3], frame[:3, 3]
    return np.array([R @ q + t for q in loc])


def _under_girdle(feet: np.ndarray) -> np.ndarray:
    """A cluster's post ends half a 1 mm post down toward the finger, two within a post's width made one: at basket
    height the end stood round the side stone's girdle, and two side by side ran into one lump torn by the stone."""
    out: list[np.ndarray] = []
    for f in feet:
        radial = np.array([f[0], 0.0, f[2]])
        f = f - 0.5 * radial / np.linalg.norm(radial)
        near = next((i for i, g in enumerate(out) if np.linalg.norm(g - f) < 1.0), None)
        if near is None:
            out.append(f)
        else:
            out[near] = (out[near] + f) / 2
    return np.array(out)


def _corners(P: np.ndarray, z=None) -> np.ndarray:
    """The four points of P farthest out along ±X and ±Y (already in the ring frame)."""
    idx = {int(np.argmax(P[:, 0])), int(np.argmin(P[:, 0])), int(np.argmax(P[:, 1])), int(np.argmin(P[:, 1]))}
    return P[sorted(idx)]


def _carrier_at(d: dict, theta: float, y: float, path: dict, w: float, t: float) -> tuple[float, float, float]:
    """The band's centre line (y), width and thickness at the signed angle theta nearest y: the shank's own (a bypass twist's
    side runs on -y) or, when the band parts into arms (a split's spread shoulders, an eye bypass's strand running past
    360 deg), the arm nearest the foot."""
    def at(p_, th_):
        t_ = np.asarray(p_["theta"], float)
        if p_.get("mirror", True):
            sgn = -1.0 if (p_.get("mirror") == "anti" and th_ < 0) else 1.0
            return [tuple(sgn ** (q == "y") * float(np.interp(abs(th_), t_, p_[q])) for q in ("y", "w", "t"))]
        return [tuple(float(np.interp(th_ + k, t_, p_[q])) for q in ("y", "w", "t"))
                for k in (-360.0, 0.0, 360.0) if t_.min() <= th_ + k <= t_.max()]
    arms = [a for a in d["elements"] if a["template"].endswith(".arm") and a.get("path")]
    cands = [c for a in arms for c in at(a["path"], theta)] or at(path, theta)
    return min(cands, key=lambda c: abs(c[0] - y)) if cands else (0.0, w, t)


RISE_STEP_DEG = 1.0   # the risen band is resampled this fine (the intent's 5 deg samples would blur a 14 deg rise)
RISE_SECTOR_DEG = 60.0  # the head's metal is looked for over the band within this arc of the head


CORNERED = ("princess", "emerald", "asscher", "cushion", "radiant", "baguette", "square")
POCKET_CLEAR_MM = 0.3     # a culet pocket clears the pavilion by this much
POCKET_FLOOR_MM = 0.6     # ... and keeps this much metal under it to the bore; else it opens as a round light hole
POCKET_BESIDE = 0.002      # x W^3 of a seat may stand in the walls left beside its pocket (a stone is about 0.2 W^3)
POCKET_WALL_MM = 0.6      # ... and keeps a wall the finger wears (cast.wall.abs_min 0.5) inside the rounded side faces
RISE_PAVE_SLOPE = 0.2      # no band pave where the risen shoulder climbs steeper than this (rise / arc)
# heads whose own metal wraps their stones' pavilions (a bezel's cup, a halo's plate): the band does not dip under
# their stones (a saddle under H1's bezel left two lobes either side of the cup)
DIP_ENCLOSED = ("bezel", "halo")
# heads with a plate the band's top follows, sunk RISE_SINK_MM (a halo's: its seats cut whatever enters it into teeth)
WRAP_PLATE = ("halo",)
# heads the shoulders wrap: the band rises past them to the plate above and their hull is cut out of it, a socket the
# cup sits in (H1: following the cup's bottom, the band left its wall standing under the halo as a stub; standing up
# into the open cup it was carved by the culet pocket into a crown of thin fins)
SOCKET = ("bezel",)
# heads the shoulders do not rise to: a claw head's claws come down into the band on their own legs and posts (rising
# to them, H6's twisted shoulders climbed two claws and curled round them like hooks), an open gallery on its own legs
RISE_IGNORE = ("claw", "halo_gallery")
SHOULDER_FLARE_DEG = 18.0       # past a cup wider than the band, the shoulders taper back to the band over this
SHOULDER_FLARE_MARGIN_MM = 0.6  # ... from the cup's width plus this much each side: the wall that hides the cup from the
#                                 front (0.1 left a skin round the socket whose top broke into jagged teeth, H1)
RISE_STONE_CLEAR_MM = 0.1  # a risen shoulder stops this short of any of the head's stones (a pavilion below its plate)
RISE_CAP_SMOOTH_DEG = 8.0  # ... that cap smoothed from below over this many degrees (more than a melee pitch)


def stone_envelope(st):
    """A stone's volume, conservatively (manifold3d): a cone from the girdle (Ø its length) down to the culet
    (0.45 x its width) and a crown cylinder 0.2 x its width up, placed by its frame."""
    import manifold3d as m3d
    D, W = max(st.size_mm), min(st.size_mm)
    if st.shape in CORNERED:  # a princess / emerald / cushion reaches its corners, not its sides
        D = float(np.hypot(*(list(st.size_mm) * 2)[:2]))
    pav, crown = 0.45 * W, 0.2 * W
    body = (m3d.Manifold.cylinder(pav, 0.0, D / 2, 48).translate([0.0, 0.0, -pav])
            + m3d.Manifold.cylinder(crown, D / 2, D / 2, 48))
    M = stone_frame(st.position, st.direction, st.x_axis)
    return body.transform(M[:3, :4].tolist())


def head_gap(d: dict, path: dict, heads: list, theta: np.ndarray) -> tuple[np.ndarray, ...]:
    """Per theta (degrees from the head, both sides): the height from the band's top up to the nearest head metal,
    and up to the nearest stone that no cup or plate encloses, radially, from five points across the band (its centre
    line, +-w/3 and +-0.45 w; the least of them and of the two sides); and those stones' lowest height over the bore
    there (rays from the bore: a pavilion that dips below the band's top), and the same for the metal of the heads
    that wrap their stones in a plate (WRAP_PLATE: a halo's underside, its hull). NaN where nothing is above within
    RISE_SECTOR_DEG."""
    import seats
    import trimesh
    metal, gems, wrap = [], [], []
    for p in heads:
        kind = (p.meta or {}).get("kind")
        for sh in [p.shape, *p.retainers]:
            m = robust_manifold(sh, 0.02, 8.0)
            if m.is_empty():
                continue
            tm = seats.manifold_to_trimesh(m)
            if kind not in SOCKET and kind not in RISE_IGNORE:  # the shoulders rise past a socketed cup, not up claws
                metal.append(tm)
            if kind in WRAP_PLATE:
                wrap.append(tm.convex_hull)
        if kind not in DIP_ENCLOSED:  # a stone in a bezel's cup or a halo's plate is behind their own metal: caps under
            # H1's centre and melee broke the shoulders below its halo into three horns
            gems += [seats.manifold_to_trimesh(stone_envelope(st)) for st in p.stones]
    th_p = np.asarray(path["theta"], float)
    O, D, idx = [], [], []
    for i, a in enumerate(theta):
        if a > RISE_SECTOR_DEG:
            continue
        r = float(np.interp(a, th_p, path["r_in"])) + float(np.interp(a, th_p, path["t"]))
        w = float(np.interp(a, th_p, path["w"]))
        for sgn in (1.0, -1.0):
            yc = float(np.interp(a, th_p, path["y"])) * (sgn if path.get("mirror") == "anti" else 1.0)
            u = np.array([math.sin(math.radians(sgn * a)), 0.0, math.cos(math.radians(sgn * a))])
            for dy in (0.0, w / 3, -w / 3, 0.45 * w, -0.45 * w):
                O.append(u * (r - 0.02) + [0.0, yc + dy, 0.0])
                D.append(u)
                idx.append(i)
    out = []
    O = np.array(O)
    D = np.array(D)
    rin = np.array([float(np.interp(theta[i], th_p, path["r_in"])) for i in idx]) if idx else np.zeros(0)
    tt = np.array([float(np.interp(theta[i], th_p, path["t"])) for i in idx]) if idx else np.zeros(0)
    bore = O - D * (tt - 0.02 - 0.01)[:, None] if len(O) else O  # the same rays, started just over the bore
    for ms, org, off in ((metal, O, 0.02), (gems, O, 0.02), (gems, bore, -0.01), (wrap, bore, -0.01)):
        gap = np.full(len(theta), np.nan)
        if len(org) and ms:
            mesh = trimesh.util.concatenate(ms)
            loc, ray, _ = mesh.ray.intersects_location(org, D, multiple_hits=False)
            for L, k in zip(loc, ray):
                g = float(np.linalg.norm(L - org[k])) - off
                i = idx[k]
                gap[i] = g if not np.isfinite(gap[i]) else min(gap[i], g)
        out.append(gap)
    return tuple(out)


def rise_shoulders(d: dict, asm: Assembly, bands: list, heads: list, report: list) -> dict:
    """A closed band's shoulders rise into the head's underside (cad.shanks.shoulder_rise): the gap from the band's
    top to the built head's metal is measured, the band is re-swept with its thickness risen to it (the culet notch
    kept), and the band's own pave rides up with its surface. Returns the intent the rest of the build uses."""
    import copy
    from cad import shanks as SH
    sh = next(e for e in d["elements"] if e["name"] == "shank")
    if any(e["template"].endswith(".arm") for e in d["elements"]) or sh["params"].get("shaped"):
        return d
    base = _head_end(sh["path"], sh["params"])
    th = np.arange(0.0, 180.0 + 1e-9, RISE_STEP_DEG)
    fine = {k: np.interp(th, base["theta"], base[k]) for k in ("w", "t", "y", "r_in")}
    fine["theta"] = th
    def risen(w):
        """The band's thickness risen into the head (and dipped under it) for a band w wide: the gap is measured
        across that width, so a flared shoulder's edges stop short of the head's stones too."""
        gap, gem, gem_h, wrap_h = head_gap(d, {**fine, "w": w, "mirror": sh["path"].get("mirror", True)}, heads, th)
        # the stones' cap smoothed from below over more than a melee pitch: rays near a flared band's edge pass
        # between and under a halo's melee, and the cap waved with them (H1: the wall in front of the cup broke into
        # a row of teeth)
        from scipy.ndimage import gaussian_filter1d, minimum_filter1d
        cap = np.where(np.isfinite(gem), gem - RISE_STONE_CLEAR_MM, 1e3)
        cap = np.minimum(cap, gaussian_filter1d(minimum_filter1d(cap, int(RISE_CAP_SMOOTH_DEG / RISE_STEP_DEG) + 1,
                                                                 mode="mirror"), RISE_CAP_SMOOTH_DEG / 4 / RISE_STEP_DEG,
                                                mode="mirror"))
        t_new, reach = SH.shoulder_rise(th, fine["t"], gap, cap=np.where(cap < 1e3 - 1, cap, np.inf),
                                        fill=any((p.meta or {}).get("kind") in WRAP_PLATE for p in heads))
        # under a low stone the band dips: its top stays POCKET_CLEAR_MM under the pavilion (a smooth saddle, the
        # designer's seat dip: a pocket cut into a curved band top left ragged rims, H6), never under POCKET_FLOOR_MM
        room = np.where(np.isfinite(gem_h), np.maximum(POCKET_FLOOR_MM, gem_h - POCKET_CLEAR_MM), np.inf)
        # under a halo's plate the band's top follows its underside, sunk into it (WRAP_PLATE)
        room = np.minimum(room, np.where(np.isfinite(wrap_h), np.maximum(POCKET_FLOOR_MM, wrap_h + SH.RISE_SINK_MM),
                                         np.inf))
        cut = np.maximum(t_new - room, 0.0)
        if cut.any():
            # the bound smoothed from below (min filter, then gaussian, never over the bound): a smoothed cut spread
            # a deep spot's cut onto its neighbours, under H1's cup
            from scipy.ndimage import gaussian_filter1d, minimum_filter1d
            sig = SH.RISE_SMOOTH_DEG / RISE_STEP_DEG
            top = np.minimum(room, float(t_new.max()) + 1.0)
            top = np.minimum(top, gaussian_filter1d(minimum_filter1d(top, int(4 * sig) + 1, mode="mirror"), sig,
                                                    mode="mirror"))
            cut = np.maximum(t_new - top, 0.0)
            t_new = t_new - cut
        if reach is not None:  # one crest on each side of the head at most: from it the top only falls, both ways
            k = int(np.argmax(t_new))
            t_new = np.r_[np.minimum.accumulate(t_new[k::-1])[::-1], np.minimum.accumulate(t_new[k:])[1:]]
        return t_new, reach, cut

    t_new, reach, cut = risen(fine["w"])
    import manifold3d as m3d
    cups = [robust_manifold(p.shape, 0.005, 5.0).hull() for p in heads if (p.meta or {}).get("kind") in SOCKET]
    w_new = np.asarray(fine["w"], float)
    for cup in cups:  # the shoulders flare to a cup wider than the band: its wall would stand bare beside them
        x0, y0, z0, x1, y1, _ = cup.bounding_box()
        if z0 > float(fine["r_in"][0] + t_new[0]) + SH.RISE_SINK_MM:
            continue  # a cup the band does not meet stands on its posts over the band as it is (flared under it, the
            # shoulders were blocky wings under a floating cup: H1 before its head was lowered)
        a_h = math.degrees(math.atan2(max(abs(x0), abs(x1)), float(fine["r_in"][0] + t_new[0])))
        k = np.clip((a_h + SHOULDER_FLARE_DEG - th) / SHOULDER_FLARE_DEG, 0.0, 1.0)
        k = k * k * (3 - 2 * k)
        w_new = np.maximum(w_new, k * (y1 - y0 + 2 * SHOULDER_FLARE_MARGIN_MM) + (1 - k) * fine["w"])
    flared = bool(np.any(w_new > np.asarray(fine["w"]) + 1e-6))
    if flared:  # measured again across the flared width (its edges rose into H1's halo melee: a crown of teeth)
        t_new, reach, cut = risen(w_new)
        drop = (1.0 - S_PROFILE["d_side"]) * float(t_new[0]) if band_section(sh["params"].get("profile")) in DOMED else 0.0
        for p in heads:
            if (p.meta or {}).get("kind") == "halo_skirt":  # down to the domed shoulders' edges, no gap beside them
                halo = next(q for q in heads if (q.meta or {}).get("kind") == "halo")
                p.shape = halo_skirt(halo, drop).shape
        report.append({"element": "shank", "flare": f"the shoulders flare to {float(w_new.max()):.2f} mm at the head "
                                                    f"(a cup wider than the band), back over {SHOULDER_FLARE_DEG:.0f} deg"})
    if cut.any():
        report.append({"element": "shank", "dip": f"the band dips up to {float(cut.max()):.2f} mm under the head: "
                                                  f"{POCKET_CLEAR_MM} clear of open pavilions, into a halo's "
                                                  f"underside"})
    if reach is None and not cut.any() and not flared:
        report.append({"element": "shank", "rise": "no head metal within reach over the band"})
        return d
    d2 = copy.deepcopy(d)
    sh2 = next(e for e in d2["elements"] if e["name"] == "shank")
    sh2["path"] = {**{k: [round(float(v), 4) for v in fine[k]] for k in ("theta", "y", "r_in")},
                   "w": [round(float(v), 4) for v in w_new], "t": [round(float(v), 4) for v in t_new],
                   "mirror": sh["path"].get("mirror", True)}
    sh2["params"] = {**sh2["params"], "shaped": True}
    rebuilt = build_bands(d2, report)
    if cups:
        socket = m3d.Manifold.batch_boolean(cups, m3d.OpType.Add) if len(cups) > 1 else cups[0]
        for p in rebuilt:
            p.shape = robust_manifold(p.shape, 0.005, 5.0) - socket
        report.append({"element": "shank", "socket": f"the shoulders wrap {len(cups)} cup(s)"})

    def solid(parts):
        ms = [robust_manifold(p.shape, 0.005, 5.0) for p in parts]
        return m3d.Manifold.batch_boolean(ms, m3d.OpType.Add) if len(ms) > 1 else ms[0]
    # the head's cutters (its seats, light holes, a claw head's deep seat) reach below the head: they would carve the
    # risen shoulder into ragged horns. They keep cutting the band as it was; the rise itself (which stops short of
    # every stone) is theirs no more, so a light hole may end in the shoulder
    old, new = solid(bands), solid(rebuilt)
    for p in heads:
        cutters = [robust_manifold(c, 0.005, 5.0) for c in p.cutters]
        p.cutters = [(c - new) + (c ^ old) for c in cutters]  # (new - old first is two nearly equal bands: minutes)
    for p in bands:
        asm.parts.remove(p)
    for p in rebuilt:
        p.meta = {**(p.meta or {}), "risen": round(float(np.max(t_new - fine["t"])), 3)}
    asm.add(*rebuilt)
    lift = t_new - fine["t"]
    # a seat on the steep part of the rise breaks out of the slope's side (its beads hang on their pins, H1): the
    # band's pave starts where the shoulder stops climbing. Each run (a side of a row) slides on along the band at
    # its own pitch to keep the intent's count (dropping the stones on the climb is a missing seat); a stone the
    # run then pushes past the bottom, where the mirrored run comes back, is left out
    slope = np.abs(np.gradient(lift, np.radians(th) * (fine["r_in"] + fine["t"])))
    steep = np.nonzero(slope > RISE_PAVE_SLOPE)[0]
    a_ok = float(th[steep.max()]) + RISE_STEP_DEG if len(steep) else 0.0
    r_top = fine["r_in"] + fine["t"]  # the band's top before the rise, where the intent placed its pave
    runs = {}
    for s in d2["stones"]:
        if (s.get("part") or "shank") == "shank":
            P = np.asarray(s["position"], float)
            a = math.degrees(math.atan2(P[0], P[2]))
            runs.setdefault((a >= 0, s.get("group"), round(float(P[1]), 2)), []).append((abs(a), s))
    out, moved = [], 0
    for (pos, _g, _y), run in runs.items():
        run.sort(key=lambda r: r[0])
        if run[0][0] >= a_ok:
            continue
        pitch = min((b[0] - a for (a, _), b in zip(run, run[1:])), default=0.0)
        shift = a_ok - run[0][0]
        sg = 1.0 if pos else -1.0
        for a, st in run:
            a_new = a + shift
            if a_new > 180.0 - pitch / 2:
                out.append(st)
                continue
            P = np.asarray(st["position"], float)
            r = float(np.hypot(P[0], P[2])) + float(np.interp(a_new, th, r_top) - np.interp(a, th, r_top))
            u = np.array([sg * math.sin(math.radians(a_new)), 0.0, math.cos(math.radians(a_new))])
            st["position"] = [round(float(v), 4) for v in (r * u + [0.0, P[1], 0.0])]
            if st.get("direction") is not None:
                n = np.asarray(st["direction"], float)
                rot = np.radians(sg * shift)  # about the finger axis, as the run slides
                c, si = math.cos(rot), math.sin(rot)
                st["direction"] = [round(float(v), 4) for v in (c * n[0] + si * n[2], n[1], -si * n[0] + c * n[2])]
            moved += 1
    d2["stones"] = [s for s in d2["stones"] if not any(s is o for o in out)]
    if moved or out:
        report.append({"element": "shank", "pave": f"the band's pave slid on past the shoulder's climb (to "
                                                   f"{a_ok:.0f} deg) at its own pitch"
                                                   + (f"; {len(out)} stone(s) past the bottom left out" if out else "")})
    for s in d2["stones"]:  # the band's pave rides up with the shoulder (its seats were placed on the old top)
        if (s.get("part") or "shank") != "shank":
            continue
        P = np.asarray(s["position"], float)
        a = math.degrees(math.atan2(P[0], P[2]))
        dl = float(np.interp(abs(a), th, lift))
        if dl > 1e-4:
            s["position"] = [round(float(v), 4) for v in P + dl * np.array([math.sin(math.radians(a)), 0.0,
                                                                             math.cos(math.radians(a))])]
    if reach is not None:
        report.append({"element": "shank", "rise": f"shoulders risen up to {float(np.max(lift)):.2f} mm into the "
                                                   f"head to {reach:.0f} deg, falling back over {SH.RISE_BLEND_DEG:.0f} deg"})
    return d2


def hole_beyond_stones(cutter, stones: list):
    """What a cutter takes beyond the room its stones need: the light hole, which may stop; the stone's seat may not."""
    import manifold3d as m3d
    from cad import heads as H
    if not stones:
        return cutter
    return cutter - m3d.Manifold.batch_boolean([_gem(s, H.HEAD_RULES["fit"]) for s in stones], m3d.OpType.Add)


def wall_beside(cutter, bands: list) -> float | None:
    """The least band left to the two sides (y) of what `cutter` takes out of any one band; None where it takes nothing."""
    import manifold3d as m3d
    walls = []
    for band in bands:
        bite = cutter ^ band
        if bite.volume() < 1e-4:
            continue
        x0, y0, z0, x1, y1, _ = bite.bounding_box()
        _, lo, _, _, hi, _ = (band ^ m3d.Manifold.cube([x1 - x0, 100.0, 100.0]).translate([x0, -50.0, z0])).bounding_box()
        walls.append(min(y0 - lo, hi - y1))
    return min(walls, default=None)


def spare_band(parts: list, asm: Assembly, report: list) -> None:
    """A head's light hole keeps BAND_WALL_MM of band each side of it, or stops above the band: rg180 US 12 cast a
    0.09 skin each side of the hole under its centre stone. The seat records stay on the trimmed cutter's faces."""
    import manifold3d as m3d
    from cad import heads as H
    bands = [robust_manifold(p.shape, 0.005, 5.0) for p in asm.parts if p.role == "shank"]
    for p in parts:
        cuts = [(robust_manifold(c, 0.005, 5.0), c) for c in p.cutters]
        walls = [wall_beside(hole_beyond_stones(m, p.stones), bands) for m, _ in cuts]
        stop = [w is not None and w < H.BAND_WALL_MM for w in walls]
        if not any(stop):
            continue
        # the hole stops; the room each stone itself needs does not (rg154: its centre's culet stands in the band)
        band = hole_beyond_stones(m3d.Manifold.batch_boolean(bands, m3d.OpType.Add), p.stones)
        p.cutters = [m - band if s else c for (m, c), s in zip(cuts, stop)]
        least = max(min(w for w, s in zip(walls, stop) if s), 0)
        report.append({"element": p.name, "built": f"{sum(stop)} light holes stop above the band: cut into it they would "
                       f"leave {least:.2f} mm beside them, under {H.BAND_WALL_MM:g}"})


def culet_pockets(d: dict, asm: Assembly, heads: list, report: list):
    """The band bridges on under every head: the head's own cutters (a claw head's deep seat cutter slotted W3's band
    even with no notch asked for) no longer cut the band; each head stone whose pavilion dips into the band gets a
    closed pocket instead, the pavilion's cone + POCKET_CLEAR_MM, kept POCKET_WALL_MM inside the band's sides
    (never a slot). Where under it less than POCKET_FLOOR_MM of metal would stay over the bore, the pocket opens to
    the bore as a round light hole. (intent's shank param culet_pocket says a low head is expected to need one.)"""
    import manifold3d as m3d

    from cad import heads as H
    sh = next(e for e in d["elements"] if e["name"] == "shank")
    if sh["params"].get("head_open_deg") and not sh["params"].get("culet_pocket"):
        return  # a band that stops at the head by design (the butterfly's bypass ends)
    bands = [p for p in asm.parts if p.role == "shank"]
    band = m3d.Manifold.batch_boolean([robust_manifold(p.shape, 0.005, 5.0) for p in bands], m3d.OpType.Add)
    finished = {}  # each head as its own seats leave it: claw tips over the girdle, which no pocket may trim
    for p in heads:
        own = [robust_manifold(c, 0.005, 5.0) for c in p.cutters]
        finished[id(p)] = robust_manifold(p.shape, 0.005, 5.0)
        if own:
            finished[id(p)] -= m3d.Manifold.batch_boolean(own, m3d.OpType.Add)
        p.cutters = [c - band for c in own]
    r0 = d["id_mm"] / 2
    path = _head_end(sh["path"], sh["params"])
    cuts, notes = [], []
    metal = {id(p): robust_manifold(p.shape, 0.005, 5.0) for p in heads}
    for p in heads:
        # the pocket is in the band: a cushion's cone (its diagonal, 6.7 mm across at the girdle) took the halo
        # plate from under W3's melee at the halo's sides, which then floated
        others = [m for q, m in metal.items() if q != id(p) and not m.is_empty()]
        keep = m3d.Manifold.batch_boolean(others, m3d.OpType.Add) if others else None
        for st in p.stones:
            D, W = max(st.size_mm), min(st.size_mm)
            if st.shape in CORNERED:
                D = float(np.hypot(*(list(st.size_mm) * 2)[:2]))
            pav = 0.45 * W + POCKET_CLEAR_MM
            cone = m3d.Manifold.cylinder(pav, POCKET_CLEAR_MM, D / 2 + POCKET_CLEAR_MM, 48).translate([0.0, 0.0, -pav])
            cone = cone.transform(stone_frame(st.position, st.direction, st.x_axis)[:3, :4].tolist())
            if (cone ^ band).is_empty():
                continue  # this stone's pavilion stays above the band
            P = np.asarray(st.position, float)
            n = np.asarray(st.direction, float) / np.linalg.norm(st.direction)
            culet = P - n * 0.45 * W
            # between the side walls of the strand under this stone: a split's or a bypass's arm, not the finger's middle
            yc, w0, _t = _carrier_at(d, math.degrees(math.atan2(culet[0], culet[2])), float(culet[1]), path,
                                     float(path["w"][0]), float(path["t"][0]))
            half = max(w0 / 2 - POCKET_WALL_MM, 0.0)  # a negative one turned the slab and the hole inside out
            cut = cone ^ m3d.Manifold.cube([60.0, 2 * half, 60.0], True).translate([0.0, yc, 0.0])
            seat = H.seat_cutter(st.shape, max(st.size_mm), W, depth=0.1, hole_ratio=None, clear_above=W)
            zl = H.girdle_z(st.shape, W) + H.proportions(st.shape, W)["girdle"] / 2
            seat = _moved(seat, stone_frame(P, n, st.x_axis, (0.0, 0.0, zl)))
            beside = (seat - cut) ^ band
            # no useful slot between the walls (a strand under 1.7: the slab was empty and the pavilion stayed buried),
            # or the strand's edge would stand in the stone itself: the pocket opens across
            if half < H.LIGHT_HOLE_LEAST_MM / 2 or beside.volume() > POCKET_BESIDE * W ** 3:
                cut = cone + seat
                notes.append(f"{st.shape} {D:.1f}: wider than the strand under it, whose edge gives way to the pavilion")
            floor = float(np.hypot(culet[0], culet[2])) - POCKET_CLEAR_MM - r0
            hole_r = min(0.5, half)  # never wider than leaves the walls; narrower than a bore casts open: none
            if floor < POCKET_FLOOR_MM and 2 * hole_r >= H.LIGHT_HOLE_LEAST_MM:  # the light hole a designer drills instead
                a = math.atan2(culet[0], culet[2])
                hole = m3d.Manifold.cylinder(float(np.hypot(culet[0], culet[2])) - r0 + 1.0, hole_r, hole_r, 32)
                hole = hole.rotate([0.0, math.degrees(a) + 180.0, 0.0]).translate(list(culet))
                cut = cut + hole
                notes.append(f"{st.shape} {D:.1f}: {max(floor, 0):.2f} under the pocket, opened as a Ø{2 * hole_r:.1f} "
                             "light hole")
            cut = cut ^ band
            cut -= finished[id(p)]
            cuts.append(cut - keep if keep is not None else cut)
    if cuts:
        left = [q for q in (band - K.union(cuts)).decompose() if q.volume() > DEBRIS_MM3]
        if len(left) > len([q for q in band.decompose() if q.volume() > DEBRIS_MM3]):
            raise PlanGap("a stone's pavilion cuts the band through: the head has to stand higher")
        asm.add(Part("culet_pocket", "setting", _empty(), cutters=cuts, meta={"pockets": len(cuts)}))
    report.append({"element": "shank", "pocket": f"the band bridges under the head; {len(cuts)} culet pocket(s)"
                                                 + (f"; {'; '.join(notes)}" if notes else "")})


HEAD_SEATED_MM3 = 0.5   # head metal at least this deep in the (risen) band carries the head without posts


def _head_seated(asm: Assembly, heads: list) -> float:
    """How much of the heads' metal lies inside the band (mm3) when the shoulders were risen into them and band and
    heads are one body without posts, else 0."""
    import manifold3d as m3d
    bands = [p for p in asm.parts if p.role == "shank"]
    if not any((p.meta or {}).get("risen") for p in bands):
        return 0.0
    band = m3d.Manifold.batch_boolean([robust_manifold(p.shape, 0.02, 8.0) for p in bands], m3d.OpType.Add)
    head = m3d.Manifold.batch_boolean([robust_manifold(p.shape, 0.02, 8.0) for p in heads], m3d.OpType.Add)
    v = (band ^ head).volume()
    if v < HEAD_SEATED_MM3:
        return 0.0
    # every piece of the head must hang on the band without them (H6's free V claws stand on their posts alone)
    if sum(1 for q in (band + head).decompose() if q.volume() >= DEBRIS_MM3) > 1:
        return 0.0
    return round(v, 2)


def _gem(s: StonePlacement, grow: float = 0.0):
    """A placed stone's body, its faces moved out by grow."""
    from cad import heads as H
    W = min(s.size_mm)
    return _moved(H.gem_solid(s.shape, max(s.size_mm), W, grow),
                  stone_frame(s.position, s.direction, s.x_axis, (0.0, 0.0, H.proportions(s.shape, W)["girdle"] / 2)))


def _leg(a, b, da: float, db: float):
    """A round leg from a to b with domed ends, Ø da to db."""
    return (K.ball(da / 2, a) + K.ball(db / 2, b)).hull()


def build_posts(d: dict, feet: np.ndarray, name: str, diameter: float, stones: list[StonePlacement] = ()) -> Part:
    """A head's feet run on down into the band top (the classic solitaire: the claws grow out of the shoulders): from
    each foot a round leg, POST_FLARE wider where it enters the metal, sunk POST_SINK_MM into the band and kept
    inside its width. A leg gives way to the stones beside it; one a stone would cut through is
    left out, and a head left on fewer than two is a PlanGap."""
    from cad import heads as H
    sh = next(e for e in d["elements"] if e["name"] == "shank")
    path = _head_end(sh["path"], sh["params"])
    th_s = np.asarray(path["theta"], float)
    legs = []
    for f in np.asarray(feet, float):
        th = math.degrees(math.atan2(abs(f[0]), f[2]))
        t = float(np.interp(th, th_s, path["t"]))
        w = float(np.interp(th, th_s, path["w"]))
        r_in = float(np.interp(th, th_s, path["r_in"]))
        # into the band's body, whatever its section: a D or court profile's dome falls away from the centre line
        # (H6's posts at 1.35 of a 1.8 half width ended above the dome), so the leg ends POST_DEPTH of the thickness
        # in and within the middle half of the width
        yc, w, t = _carrier_at(d, math.degrees(math.atan2(f[0], f[2])), float(f[1]), path, w, t)
        y = float(np.clip(f[1], yc - POST_Y_FRAC * w / 2, yc + POST_Y_FRAC * w / 2))
        a = math.atan2(f[0], f[2])
        foot_r = min(POST_FLARE * diameter / 2, w / 2 - POST_COVER_MM, t / 2 - POST_COVER_MM)
        rr = r_in + max(foot_r + 0.1, min(t - POST_SINK_MM, POST_DEPTH * t))
        end = np.array([rr * math.sin(a), y, rr * math.cos(a)])
        if np.linalg.norm(end - f) >= 0.2:
            legs.append(_leg(f, end, diameter, 2 * foot_r))
    gems = K.union([_gem(s, grow=H.HEAD_RULES["fit"]) for s in stones])
    clear = [cut for leg in legs for cut in [leg - gems]
             if len(cut.decompose()) == 1 and cut.volume() >= POST_LEAST_SHARE * leg.volume()]
    if len(clear) < min(2, len(legs)) or not legs:
        raise PlanGap(f"{name}: {len(clear)} of {len(legs)} legs reach the band clear of the stones")
    legs = clear
    # retainers: added after the seats are cut, so a head's own seat (H6's 5.8 mm deep claw-head cutter) never
    # severs the legs that carry it (they stand inside the stone's outline, below the culet)
    return Part(f"{name}_posts", "connector", _empty(), retainers=legs, meta={"posts": len(legs), "d": diameter})


# =================================================================================================================
# Ornaments
# =================================================================================================================

def build_rope(d: dict, e: dict) -> Part:
    from cad import ornaments as O
    p = e["params"]
    path = e.get("path")
    if not path:
        raise PlanGap(f"{e['name']}: no path")
    th = np.asarray(path["theta"], float)
    keep = (th >= p.get("from_deg", 0)) & (th <= p.get("to_deg", 90))
    th = th[keep]
    t = np.asarray(path["t"], float)[keep]
    y = np.asarray(path["y"], float)[keep]
    r = np.asarray(path["r_in"], float)[keep]
    wd = float(p.get("wire_d", 0.6))
    rr = r + t + 0.3 * wd                   # the rope sits on the arm's crown, sunk 0.2 × its wire into it
    a = np.radians(th)
    P = np.c_[rr * np.sin(a), y, rr * np.cos(a)]
    P = np.r_[P[::-1] * [-1, 1, 1], P[1:]] if path.get("mirror") else P
    part = O.rope(P, strand_d=wd / 2 if p.get("strands", 2) >= 2 else wd, strands=int(p.get("strands", 2)),
                  pitch=float(p.get("twist_pitch", 2.5 * wd)), name=e["name"])
    part.role = "ornament"
    return part


def build_flower(d: dict, e: dict) -> Part:
    """A flower of stones (W1): cad.ornaments.stone_flower under the flower's stones (track E's library)."""
    from cad import ornaments as O
    st = _stones_of(d, e["name"])
    if not st:
        raise PlanGap(f"{e['name']}: a flower without its stones")
    part = O.stone_flower(st, e["params"]["centre"], name=e["name"])
    return Part(e["name"], "ornament", part.shape, meta={"cups": len(st), "stone_mm": min(st[0]["size_mm"])})


MOTIF_OPEN_MM = 1.3   # the motif outline's opening radius: strips the sketch's thin bars (a band seen from above)


def build_motif(d: dict, e: dict) -> tuple[Part, np.ndarray]:
    """An openwork motif head (a butterfly of wire loops, H3): the sketch's top silhouette as a closed round wire at
    the motif's height, smoothed (a designer's curve, not Tripo's jagged outline), thick enough for the stones it
    carries (stone + 0.5, else the outline gauge 0.65); its feet are where it crosses the band.
    The silhouette is opened by MOTIF_OPEN_MM first (the band and any thin bar Tripo drew across the head are not the
    motif), and the motif's stones are settled as one run along the wire at their pitch (they are pavé ON the wire)."""
    from scipy.ndimage import gaussian_filter1d
    from shapely.geometry import Polygon

    from cad import ornaments as O
    p = e["params"]
    o = p.get("outline_top")
    if not o or len(o) < 8:
        raise PlanGap(f"{e['name']}: an openwork motif needs its outline (the sketch's top silhouette)")
    poly = Polygon(np.asarray(o, float)).buffer(0).buffer(-MOTIF_OPEN_MM).buffer(MOTIF_OPEN_MM)
    if poly.is_empty:
        raise PlanGap(f"{e['name']}: the motif outline vanishes when opened by {MOTIF_OPEN_MM} mm")
    if poly.geom_type == "MultiPolygon":
        poly = max(poly.geoms, key=lambda g: g.area)
    xy = np.asarray(poly.exterior.coords, float)[:-1]
    seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[xy, xy[:1]], axis=0), axis=1))]
    n = max(64, int(seg[-1] / 0.25))
    u = np.linspace(0, seg[-1], n, endpoint=False)
    xy = np.c_[np.interp(u, seg, np.r_[xy[:, 0], xy[:1, 0]]), np.interp(u, seg, np.r_[xy[:, 1], xy[:1, 1]])]
    xy = np.c_[gaussian_filter1d(xy[:, 0], 3, mode="wrap"), gaussian_filter1d(xy[:, 1], 3, mode="wrap")]
    st = _stones_of(d, e["name"])
    gauge = float(np.mean(p.get("frame", {}).get("outline_wire", [0.6, 0.65])))
    wd = max(gauge, max((min(s["size_mm"]) for s in st), default=0.0) + 0.5)
    r0 = d["id_mm"] / 2
    z = r0 + float(p.get("top_above_finger", 3.0)) - wd / 2
    P = np.c_[xy, np.full(len(xy), z)]
    part = O.wire(P, wd, closed=True, name=e["name"])
    L = float(np.sum(np.linalg.norm(np.diff(np.r_[xy, xy[:1]], axis=0), axis=1)))
    moved = settle_on_loop(st, xy, L)
    part = Part(e["name"], "ornament", part.shape,
                meta={"wire_d": round(wd, 3), "outline_mm": round(L, 1), "stones_moved_mm": moved,
                      "bbox_mm": np.round(np.r_[xy.min(0), xy.max(0)], 2).tolist()})
    # its feet: the outline's points nearest the band's centre line (y = 0), two on each side of the head
    order = np.argsort(np.abs(P[:, 1]))
    feet = []
    for i in order:
        if all(np.linalg.norm(P[i] - f) > 2.0 for f in feet):
            feet.append(P[i])
        if len(feet) == 4:
            break
    return part, np.asarray(feet)


def settle_on_loop(stones: list[dict], xy: np.ndarray, length: float) -> float:
    """Move pavé stones onto a closed wire's centre line (xy, top view), as one run at their own pitch centred where
    they were read; their height is kept. In place; returns the largest move, mm."""
    if not stones:
        return 0.0
    cum = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[xy, xy[:1]], axis=0), axis=1))]
    Q = np.array([s["position"][:2] for s in stones], float)
    near = np.argmin(np.linalg.norm(Q[:, None] - xy[None], axis=2), axis=1)
    a = cum[near] / length * 2 * np.pi
    centre = (np.angle(np.mean(np.exp(1j * a))) % (2 * np.pi)) / (2 * np.pi) * length  # the run's circular mean
    D = max(min(s["size_mm"]) for s in stones)
    pitch = min(D + 0.05, length / len(stones))
    order = np.argsort(((cum[near] - centre + length / 2) % length))  # keep the reading's order along the loop
    moved = 0.0
    for k, i in enumerate(order):
        t = (centre + (k - (len(stones) - 1) / 2) * pitch) % length
        x, y = np.interp(t, cum, np.r_[xy[:, 0], xy[:1, 0]]), np.interp(t, cum, np.r_[xy[:, 1], xy[:1, 1]])
        old = np.asarray(stones[i]["position"], float)
        moved = max(moved, float(np.hypot(x - old[0], y - old[1])))
        stones[i]["position"] = [float(x), float(y), float(old[2])]
    return round(moved, 2)


# =================================================================================================================
# Loose stones: real seats and shared beads
# =================================================================================================================

STONE_GAP_MM = 0.1  # the least metal between two set stones' girdles (two seats closer cut each other to a knife edge)


def clear_collisions(stones: list[dict], band_parts: set, report: list, fixed: list[dict] = ()) -> list[dict]:
    """Loose stones of two different parts that would touch (girdles closer than STONE_GAP_MM; a pavé row's own
    pitch is its builder's): a band's pavé gives way to a flower's or a motif's stone (the feature the eye reads),
    otherwise the later one in the intent; `fixed` (stones a head library seats itself) never move. Returns the
    stones kept."""
    order = sorted(range(len(stones)), key=lambda i: (stones[i].get("part") in band_parts, i))
    kept, dropped = list(fixed), []
    for i in order:
        s = stones[i]
        q, r = np.asarray(s["position"], float), max(s["size_mm"]) / 2
        if any(k.get("part") != s.get("part")
               and np.linalg.norm(q - np.asarray(k["position"], float)) < r + max(k["size_mm"]) / 2 + STONE_GAP_MM
               for k in kept):
            dropped.append(s)
        else:
            kept.append(s)
    if dropped:
        parts = sorted({s.get("part") or "shank" for s in dropped})
        report.append({"element": ", ".join(parts), "dropped": len(dropped),
                       "why": f"closer than {STONE_GAP_MM} mm girdle to girdle to another part's stone"})
    return [s for s in stones if any(s is k for k in kept[len(fixed):])]


def _loose_placement(s: dict, name: str) -> StonePlacement:
    """A loose stone of the intent, as it lies in its seat."""
    from cad import heads as H
    M = stone_frame(s["position"], s.get("direction") or (0, 0, 1), s.get("x_axis"))
    return StonePlacement(s["shape"], tuple(s["size_mm"]), tuple(s["position"]), tuple(M[:3, 2]), "pave",
                          None if s["shape"] in H.SQUARE else tuple(M[:3, 0]), s.get("material", "diamond"), name)


def seat_stones(stones: list[dict], name: str, karat: int = 18, field: bool = False,
                close_ends: bool = False, standing: list = (),
                open_face: bool = False) -> tuple[list, list, list[StonePlacement]]:
    """Cutters (seat + light hole) and retainers (shared beads) for stones set into metal that no head library
    seats: pavé on a band, flower and outline stones. Each stone's seat is the library's (cad.heads.seat_cutter) in a
    frame on its placement; beads sit at the midpoints between neighbours (shared) and outside the row's ends.
    open_face: the beads stand on a flat face that is looked at, and are turned fine enough for the printer's bar."""
    import seats
    from cad import heads as H
    if not stones:
        return [], [], []
    cutters, placed = [], []
    for s in stones:
        sz = list(s["size_mm"])
        shape = s["shape"]
        L, W = max(sz), min(sz)
        M = stone_frame(s["position"], s.get("direction") or (0, 0, 1), s.get("x_axis"),
                        (0.0, 0.0, H.girdle_z(shape, W) + H.proportions(shape, W)["girdle"] / 2))
        cutters.append(seats.place(H.seat_cutter(shape, L, W, depth=3.0, clear_above=1.5), M))
        placed.append(_loose_placement(s, name))
    made, retainers = {}, []
    for b, n, dm in _close_sides(placed, _shared_beads(placed, field, close_ends, karat=karat), standing, karat=karat):
        bd = seats.pave_bead(dm, karat)
        key = (round(bd, 6), round(BEAD_LIFT * dm, 6))
        if key not in made:
            made[key] = _bead(bd, key[1], open_face=open_face)
        retainers.append(seats.place(made[key], stone_frame(b, n)))
    return cutters, retainers, placed


BRIGHT_PAST_MM = 0.02  # how far past half the gap each seat is cleared, so that neighbours' clearings overlap


def bright_cuts(stones: list[dict], gap: float) -> list:
    """Over each round stone's girdle, the metal cleared past half the way to the next stone, `gap` mm off: two seats
    so close leave between them a skin a few hundredths thick, which no printer makes (the beads stand clear of it)."""
    import manifold3d as m3d
    import seats
    from cad import heads as H
    out = []
    for s in stones:
        d = max(s["size_mm"])
        at = H.girdle_z(s["shape"], d) + H.proportions(s["shape"], d)["girdle"] / 2
        clear = m3d.Manifold.cylinder(d, d / 2 + gap / 2 + BRIGHT_PAST_MM, circular_segments=96).translate([0, 0, at])
        out.append(seats.place(clear, stone_frame(s["position"], s.get("direction") or (0, 0, 1), s.get("x_axis"),
                                                  (0.0, 0.0, at))))
    return out


def _bead(bd: float, lift: float, fine: bool = False, open_face: bool = False):
    """A domed bead on a stem into the metal, raised `lift` over the girdle, as a setter raises it over the crown's
    edge (at the girdle it sank under the band's surface: H6's pavé read as drilled holes)."""
    import manifold3d as m3d

    stem = m3d.Manifold.cylinder(BEAD_STEM_MM, 0.3 * bd, 0.3 * bd, K.segments(0.3 * bd, strict=False))
    ball = K.ball(bd / 2, strict=fine)
    if open_face:  # turned finer, holding the same metal: a bigger bead would bury more of a crowded stone
        fit = (ball.volume() / m3d.Manifold.sphere(bd / 2, OPEN_BEAD_N).volume()) ** (1 / 3)
        ball = m3d.Manifold.sphere(bd / 2 * fit, OPEN_BEAD_N)
    return (ball + stem.translate([0.0, 0.0, -BEAD_STEM_MM])).translate([0.0, 0.0, lift])


def _shared_beads(placed: list[StonePlacement], field: bool = False,
                  close_ends: bool = False, *, karat: int) -> list[tuple[np.ndarray, np.ndarray, float]]:
    """(place, normal, stone width) of every bead: between neighbours, one where two would nearly coincide. field:
    the stones are rows side by side, where no bead may stand in a stone of the next row. close_ends: short rows that
    meet nothing else, so an end stone beaded on one side only gets its own beads too."""
    from scipy.spatial import cKDTree
    import seats
    P = np.array([s.position for s in placed], float)
    N = np.array([s.direction for s in placed], float)
    D = np.array([min(s.size_mm) for s in placed], float)
    longest = max(max(s.size_mm) for s in placed)
    beads, held = [], set()
    # neighbours: stones whose girdles are within BEAD_REACH_MM (a counted French row spaces them wider than 1.6 x
    # the stone: H6's 1.06 mm stones at 1.8 mm got no bead along the row and sat bare in their holes)
    tree = cKDTree(P)
    for i, j in sorted(tree.query_pairs(float(longest) + BEAD_REACH_MM)):
        middle = 0.5 * (P[i] + P[j])
        if any(k not in (i, j) and np.linalg.norm(P[k] - middle) < D[k] / 2
               for k in tree.query_ball_point(middle, float(longest) / 2)):
            continue  # not neighbours: a third stone lies between them, and their bead would stand in it (H3's bend)
        n = N[i] + N[j]
        n /= np.linalg.norm(n)
        side = np.cross(n, P[j] - P[i])
        if placed[i].shape != "round" or placed[j].shape != "round" or np.linalg.norm(side) < 1e-9:
            continue
        side /= np.linalg.norm(side)
        dm = 0.5 * (D[i] + D[j])
        bd = seats.pave_bead(dm, karat)
        h = np.linalg.norm(P[j] - P[i]) / 2
        reach = dm / 2 + bd / 2 - BEAD_BITE_MM  # a bead's centre this near a stone's closes over its crown
        # never nearer either stone than the bite: 1 mm stones at 1.05 took 8.5 % of themselves in metal (rg154 US 4)
        off = max(0.5 * np.sqrt(max((dm / 2 + bd / 2) ** 2 - h ** 2, 0.0)) + 0.05, np.sqrt(max(reach ** 2 - h ** 2, 0.0)))
        held |= {i, j}
        if math.hypot(h, off) <= reach + 1e-9:
            # in the middle of the gap between the girdles, not of the centres: graded stones' beads met only the larger
            gap_middle = 0.5 * (P[i] + P[j]) + (D[i] - D[j]) / 4 * (P[j] - P[i]) / (2 * h)
            beads += [(gap_middle + sgn * off * side, n, dm) for sgn in (1, -1)]
            continue
        # a wide pitch (H1's 1.2 mm stones at 1.8): the shared bead stood off both girdles, holding neither; each stone
        # gets its own pair, 45 deg either side of the row
        t = (P[j] - P[i]) / (2 * h)
        beads += [(q + reach * math.sqrt(0.5) * (tt + sgn * side), n, dm)
                  for q, tt in ((P[i], t), (P[j], -t)) for sgn in (1, -1)]
    def clear(b):
        return not (field and _in_a_stone(b, tree, D, karat))
    kept = _standing(beads, [], clear)
    stood_in = [b for b in beads if not clear(b)]
    for i, s in enumerate(placed):  # alone or at a row's end, or left short between rows: its own beads, on its diagonals
        reach = D[i] / 2 + seats.pave_bead(D[i], karat) / 2
        def near(of):
            return sum(np.linalg.norm(b[0] - P[i]) < reach for b in of)
        own = [(q, N[i], D[i]) for q in _own_beads(s, seats.pave_bead(D[i], karat))]
        if i not in held or (near(stood_in) and near(kept) < 2):
            kept = _standing(own, kept, clear)
        elif close_ends and not _surrounded(s, [b[0] for b in kept if np.linalg.norm(b[0] - P[i]) < reach]):
            kept = _standing(own, kept, lambda b: not _in_a_stone(b, tree, D, karat))  # never into the neighbour (H3 stone 2)
    return kept


def _close_sides(placed: list[StonePlacement], beads: list, standing: list = (), *, karat: int) -> list:
    """`beads` and, for every round they leave more open than quality.STONE['hold_gap_deg'] (held from one side only:
    two stones' shared pair, a rail's end) or at two points only, more on the open side, each clear of the other stones. A side with no such
    place is left as it is: the gate then refuses the stone by number. `standing`: where other parts' beads and prongs
    already are, which no added bead may crowd. A neighbour's bead standing just short of the
    stone is moved in rather than doubled, if it still holds the stones it held."""
    from scipy.spatial import cKDTree
    P = np.array([s.position for s in placed], float)
    D = np.array([min(s.size_mm) for s in placed], float)
    tree = cKDTree(P)

    def holds(at, dm):  # the stones a bead at `at` stands over
        import seats
        return set(np.flatnonzero(np.linalg.norm(P - at, axis=1)
                                  < D / 2 + seats.pave_bead(dm, karat) / 2 - BEAD_BITE_MM + 0.01))

    for _ in range(3):  # moving a shared bead in can reopen the neighbour that was closed before it
        was = beads
        for s, q, d in zip(placed, P, D):
            if s.shape == "round":
                beads = _close_side(s, q, float(d), beads, lambda b: not _in_a_stone(b, tree, D, karat) and all(
                    np.linalg.norm(b[0] - a) > BEAD_SHARE_MM for a in standing), holds, karat)
        if len(beads) == len(was) and all(x is y for x, y in zip(beads, was)):
            break
    return beads


def _close_side(s: StonePlacement, q: np.ndarray, d: float, kept: list, clear, holds, karat: int) -> list:
    """`kept` and the beads that close this round's open side."""
    import seats
    bd = seats.pave_bead(d, karat)
    reach = d / 2 + bd / 2 - BEAD_BITE_MM
    R = stone_frame(s.position, s.direction, s.x_axis)[:3, :3]
    while True:
        rel = np.array([b[0] - q for b in kept]).reshape(-1, 3) @ R
        over = (np.hypot(rel[:, 0], rel[:, 1]) < reach + 0.01)  # further off, a bead stands clear of the crown
        over &= (rel[:, 2] < BEAD_RISE_MM) & (rel[:, 2] > -d)  # nor one set higher, or across the band
        turns = np.sort(np.arctan2(rel[over, 1], rel[over, 0]))
        if not len(turns):
            turns = np.zeros(1)  # no bead reaches it: all round is open
        gaps = np.diff(np.r_[turns, turns[0] + 2 * math.pi])
        k = int(np.argmax(gaps))
        if over.sum() >= 3 and math.degrees(gaps[k]) <= quality.STONE["hold_gap_deg"]:
            return kept  # three points: between two opposite ones the stone tips
        middle = turns[k] + gaps[k] / 2
        for off in sorted(np.radians(np.arange(-60, 61, 10)), key=abs):
            place = q + reach * (R[:, 0] * math.cos(middle + off) + R[:, 1] * math.sin(middle + off))
            new = (place, np.asarray(s.direction, float), d)
            near = [j for j, k in enumerate(kept) if np.linalg.norm(place - k[0]) <= BEAD_SHARE_MM]
            if clear(new) and all(holds(kept[j][0], kept[j][2]) <= holds(place, d) for j in near):
                kept = [k for j, k in enumerate(kept) if j not in near] + [new]
                break
        else:
            return kept


def _surrounded(s: StonePlacement, beads: list) -> bool:
    """Beads on more than one side of the stone: a row's end stone with its pair's two beads both toward its neighbour
    is not held (rg154 US 9: no metal over its free half)."""
    if len(beads) < 2:
        return False
    R = stone_frame(s.position, s.direction, s.x_axis)[:3, :3]
    local = (np.asarray(beads) - s.position) @ R
    return quality.max_angular_gap(np.arctan2(local[:, 1], local[:, 0])) <= quality.STONE["max_gap_deg"]


def _standing(beads: list, kept: list, clear) -> list:
    """`kept` and those of `beads` that stand: one where two would nearly coincide, and only those `clear` passes."""
    for b in beads:
        if all(np.linalg.norm(b[0] - k[0]) > BEAD_SHARE_MM for k in kept) and clear(b):
            kept = kept + [b]
    return kept


def _in_a_stone(bead: tuple, tree, widths: np.ndarray, karat: int) -> bool:
    """A bead standing further over a girdle than a setter's bite fills that stone: in a field of rows side by side
    a pair's bead lands on the stone of the next row (mermaid: 94 of 150 sunk)."""
    import seats
    at, _, dm = bead
    over = seats.pave_bead(dm, karat) / 2 - BEAD_BITE_MM - BEAD_SLACK_MM
    return any(np.linalg.norm(tree.data[k] - at) < widths[k] / 2 + over
               for k in tree.query_ball_point(at, float(widths.max()) / 2 + max(over, 0.0)))


def _own_beads(s: StonePlacement, bd: float) -> np.ndarray:
    """Four beads round one stone, on its own outline: at its corners, or evenly between its ends on a curved cut."""
    from cad import heads as H
    L, W = max(s.size_mm), min(s.size_mm)
    c = H.outline(s.shape, L, W)
    M = stone_frame(s.position, s.direction, s.x_axis)
    if s.shape in CORNERED:
        at = [int(np.argmax(c.points @ a))
              for a in ([1 / L, 1 / W], [-1 / L, 1 / W], [-1 / L, -1 / W], [1 / L, -1 / W])]
        q, n = c.points[at], c.normals[at]
    else:
        q, n = c.walk(n=4, start=1 / 8)
    xy = q + n * (bd / 2 - BEAD_BITE_MM)
    return np.c_[xy, np.zeros(4)] @ M[:3, :3].T + M[:3, 3]


# =================================================================================================================
# The plan
# =================================================================================================================

def build_dome(d: dict, e: dict, karat: int, report: list) -> Part:
    """A pave dome of tiles with its own band (engine/pave_dome.py): one body, every melee seated and beaded."""
    import pave_dome as PD
    import seats
    p = PD.replace(PD.params_for(float(d["id_mm"])), stone_d=float(e["params"]["stone"]))
    metal, rep = PD.build(p, karat)
    material = next((s.get("material") for s in _stones_of(d, e["name"])), None) or "diamond"
    metal, laid, _ = PD.pave(metal, p, rep, stone_type=material)
    stones = []
    for size, seat in laid:
        f = seats.offset_frame(seat, dz=seats.girdle_top(size) - seats.GEM["girdle"] * size / 2)
        stones.append(StonePlacement("round", (size,), tuple(f[:3, 3]), tuple(f[:3, 2]), "pave", None, material, e["name"]))
    report.append({"element": e["name"], "built": e["template"], "stones": len(stones), "tiles": len(rep["tiles"])})
    return Part(e["name"], "head", metal, stones, meta={"template": e["template"], "tiles": len(rep["tiles"])})


def build_row(d: dict, e: dict, karat: int) -> Part:
    """A row of large stones in the band (cad.row_head), laid out as the intent laid them."""
    p = e["params"]
    lay = RH.layout(e["template"], p["shape"], int(p["count"]), float(p["row_mm"]), float(p["across_mm"]), float(d["id_mm"]))
    shank = next(x for x in d["elements"] if x["name"] == "shank")
    material = next((s.get("material") for s in _stones_of(d, e["name"])), None) or "diamond"
    return RH.build(e["name"], lay, shank["path"], karat, material)


def build_end_head(d: dict, e: dict) -> Part:
    """One of the two heads on a bypass band's ends (cad.end_heads), laid out as the intent laid them."""
    p = e["params"]
    material = next((s.get("material") for s in _stones_of(d, e["name"])), None) or "diamond"
    specs = [EH.HeadSpec(**{**h, "slots": tuple(tuple(x) for x in h["slots"]), "material": material}) for h in p["heads"]]
    return EH.build(e["name"], EH.layout(*specs, float(d["id_mm"]), int(p["karat"])), int(p["which"]), int(p["karat"]))


def built_claims(elements: list[dict], parts: list[Part]) -> list[str]:
    """The reading's fields (cad.coverage keys) answered by an element that has metal in the piece: what the final
    content check holds against the reading (cad.content), whatever the intent promised."""
    def has_metal(e: dict) -> bool:
        if e.get("role") == "shank":
            return any(p.role == "shank" or p.name == "dome" for p in parts)
        return any(p.name == e["name"] or p.name.startswith(e["name"] + "_") for p in parts)
    return sorted({k for e in elements if has_metal(e) for k in e.get("covers") or []})


def check_counts(counts: list[dict], stones: list[dict], asm: Assembly) -> None:
    """Every stone the intent laid is in the built piece: PlanGap naming the part that came out short. Only a melee
    group may lose stones, within coverage.MELEE_LOSS of what the reading counted, the intent's own loss included."""
    rows = {r["group"]: r for r in counts}
    got: dict[str, int] = {}
    for p in asm.parts:
        name = p.name.removesuffix("_seats")
        got[name] = got.get(name, 0) + len(p.stones)
    laid: dict[str, list[dict]] = {}
    for s in stones:
        laid.setdefault(s.get("part") or "shank", []).append(s)
    for part, st in laid.items():
        short = len(st) - got.get(part, 0)
        groups = [rows[g] for g in {s.get("group") for s in st} if g in rows]
        budget = sum(coverage.allowed_loss(r) - (r["asked"] - r["laid"]) for r in groups)
        if short > max(0, budget):
            raise PlanGap(f"{part}: {got.get(part, 0)} of its {len(st)} stones got a seat")


def build(intent, ref=None, karat: int | None = None) -> tuple[Assembly, dict]:
    """The design intent → an Assembly of exact parts (and the report of what was built from what). ref: the
    reference (cad.types.Ref, the Tripo sketch) for a figurative head. Raises PlanGap when an element has no
    builder: the job escalates (never improvises)."""
    t0 = time.time()
    d = as_dict(intent)
    if d.get("missing"):
        raise PlanGap(f"the reading asks for more than the design carries: {coverage.sentence(d['missing'])}")
    karat = int(karat or d.get("karat") or 18)
    laid = list(d["stones"])  # a builder may replace a part's stones (the butterfly's own pave)
    category = categories.of_intent(d)
    asm = categories.of(category).builder()(d, ref, karat)
    check_counts(d.get("counts") or [], laid, asm)
    asm.meta |= {"intent": {k: d.get(k) for k in ("piece", "id_mm", "karat", "symmetry")}, "category": category,
                 "cast_bodies": int(d.get("cast_bodies") or 1), "seconds": round(time.time() - t0, 1)}
    from cad.shank_loop import ROW_BEAD_NOTE
    return asm, {"report": asm.meta["report"], "parts": [p.name for p in asm.parts], "stones": len(asm.stones()),
                 "notes": ([ROW_BEAD_NOTE] if any(p.meta.get("row_beads") for p in asm.parts) else [])
                 + [f"{p.name}: claw stock, {p.meta['stock_mm']:.2f} mm over the table, cut after setting."
                    for p in asm.parts if p.meta.get("stock_mm", 0) > 0]
                 + list((asm.meta.get("closures") or {}).get("sheet", [])),
                 "claims": built_claims(d["elements"], asm.parts), "category": category,
                 "bought": asm.meta.get("bought", []),
                 **({"shut_mm": asm.meta["shut_mm"]} if "shut_mm" in asm.meta else {}),
                 **({"closures": asm.meta["closures"]} if "closures" in asm.meta else {}),
                 "cast_bodies": asm.meta["cast_bodies"], "seconds": asm.meta["seconds"]}


def build_ring(d: dict, ref, karat: int) -> Assembly:
    """The ring's parts (cad.categories): bands, heads, what joins them, and the loose stones' seats."""
    report: list = []
    asm = Assembly(meta={"report": report})
    if any(e["template"] == "head.dome_plate" for e in d["elements"]):
        # an oval dome ring (track J): plate, rim, gallery fans, shank and rosette from cad.dome, one chart solid each
        from cad import dome as DM
        log.info("the oval dome head")
        asm.add(*DM.build_from_intent(d, report))
        asm.meta["mesh_post"] = "cad.dome.finish_mesh"  # chart solids: no wide facet beside a turning edge
        return asm
    dome = next((e for e in d["elements"] if e["template"] == "head.dome_pave"), None)
    whole = next((e for e in d["elements"] if SD.builder_for(e["template"])), None)
    if whole is not None:
        for e in d["elements"]:
            log.info("%s (%s)", e["name"], e["template"])
            asm.add(*SD.builder_for(e["template"]).build(d, e, karat))
            report.append({"element": e["name"], "built": e["template"]})
        spare_band([p for p in asm.parts if p.role == "head"], asm, report)
        return asm
    log.info("the bands")
    bands = [build_dome(d, dome, karat, report)] if dome else build_bands(d, report)
    asm.add(*bands)
    frames, seated = {}, {"dome"} if dome else set()
    named = []  # the parts of the heads with their own builder (cad.reading_heads)
    for e in d["elements"]:
        tp = e["template"]
        log.info("%s (%s)", e["name"], tp)
        if tp in ("head.prong_4", "head.prong_6", "head.bezel"):
            part, M = build_centre(d, e, karat)
            asm.add(part)
            frames[e["name"]] = M
            seated.add(e["name"])
            report.append({"element": e["name"], "built": tp, "stones": len(part.stones)})
    for e in d["elements"]:
        tp = e["template"]
        log.info("%s (%s)", e["name"], tp)
        if tp == "head.halo":
            centre = next((x for x in d["elements"] if x["name"] in frames), None)
            if centre is None:
                raise PlanGap("halo without a centre setting")
            part = build_halo(d, e, centre, frames[centre["name"]], karat)
            asm.add(part)
            seated.add(e["name"])
            report.append({"element": e["name"], "built": tp, "stones": len(part.stones)})
            gallery = build_halo_gallery(d, part, asm, frames[centre["name"]])
            if gallery is not None:
                asm.add(gallery)
                frames[gallery.name] = frames[centre["name"]]
                report.append({"element": gallery.name, "built": f"two frames on {gallery.meta['struts']} struts, open"})
            skirt = halo_skirt(part) if gallery is None else None
            if skirt is not None:
                asm.add(skirt)
                report.append({"element": e["name"], "built": f"a skirt down to the finger curve (r {skirt.meta['radius']})"})
        elif tp == "head.cluster":
            part = build_cluster_open(d, e, karat)
            asm.add(part)
            frames[e["name"]] = np.eye(4)
            seated.add(e["name"])
            report.append({"element": e["name"], "built": tp, "stones": len(part.stones)})
        elif tp == EH.TEMPLATE:
            part = build_end_head(d, e)
            asm.add(part)
            seated.add(e["name"])
            report.append({"element": e["name"], "built": f"{tp}: {part.meta['head']}", "stones": len(part.stones)})
        elif tp in RH.TEMPLATES:
            part = build_row(d, e, karat)
            asm.add(part)
            seated.add(e["name"])
            report.append({"element": e["name"], "built": tp, "stones": len(part.stones)})
        elif tp == "ornament.rope":
            asm.add(build_rope(d, e))
            report.append({"element": e["name"], "built": tp})
        elif tp == "ornament.flower":
            asm.add(build_flower(d, e))
            report.append({"element": e["name"], "built": tp})
        elif tp == "head.figurative":
            if ref is None or getattr(ref, "mesh", None) is None:
                raise PlanGap("a figurative head needs the reference sketch")
            from cad.sculpt import Sculpt
            r0 = d["id_mm"] / 2
            sc = Sculpt()
            params = sc.fit(ref, {"name": e["name"], "where": lambda P, r0=r0: P[:, 2] > r0 + 0.5,
                                  "symmetry": d.get("symmetry")})
            asm.add(*sc.build(params))
            report.append({"element": e["name"], "built": tp})
        elif tp == "ornament.butterfly":
            from cad import ornaments as O
            part, st = O.butterfly_head(d, e, karat=karat)  # its pavé replaces the sketch's stones on the motif
            d["stones"] = [s_ for s_ in d["stones"] if s_.get("part") != e["name"]] + st
            asm.add(part)
            report.append({"element": e["name"], "built": f"{tp}: plate-walled wings, {len(st)} pavé, band ends "
                                                          f"rise from ±{part.meta['open_deg']}°"})
        elif tp == "head.none_openwork":
            if any(x["template"] == "ornament.flower" for x in d["elements"]):
                report.append({"element": e["name"], "built": "the flowers are the motif"})
                continue
            part, feet = build_motif(d, e)
            asm.add(part)
            asm.add(build_posts(d, feet, e["name"], 1.0, [_loose_placement(s, e["name"]) for s in _stones_of(d, e["name"])]))
            report.append({"element": e["name"], "built": f"{tp}: outline wire Ø {part.meta['wire_d']} on "
                                                          f"{len(feet)} posts"})
        elif tp == ST.ARCH:
            asm.add(ST.build_arches(d, e, asm))
            report.append({"element": e["name"], "built": tp})
        elif tp in ("head.prong_4", "head.prong_6", "head.bezel") or tp.startswith("shank"):
            continue
        elif tp == "head.dome_pave":
            continue  # built with its band (build_dome)
        elif reading_heads.builder_of(tp):  # a head with its own designer and builder (cad.reading_heads)
            own = reading_heads.builder_of(tp)(d, e, karat)
            named += [p for p in own if p.role == "head"]
            asm.add(*own)
            seated.add(e["name"])
            report.append({"element": e["name"], "built": tp})
        elif tp in ("head.halo.gallery", "head.cluster.gallery"):
            continue  # the connection below carries the head (grammar.yaml joints)
        elif tp == "ornament.milgrain":
            report.append({"element": e["name"], "skipped": "milgrain on edges: not yet placed (cosmetic)"})
        else:
            raise PlanGap(f"no builder for {tp} ({e['name']})")
    log.info("the joints between heads and band")
    # every head stands on the band: posts from its feet into the band top (the joints' cathedral / shoulder blend)
    heads_built = {p.name: p for p in asm.parts if p.name in frames or (p.meta or {}).get("kind") == "halo"}
    if heads_built:
        d = rise_shoulders(d, asm, bands, [p for p in asm.parts if p.role in ("head", "setting", "gallery") and p not in bands],
                           report)
        culet_pockets(d, asm, [p for p in asm.parts if p.role in ("head", "setting", "gallery") and p.role != "shank"],
                      report)
    spare_band(named, asm, report)
    carried = _head_seated(asm, list(heads_built.values())) if heads_built else 0.0
    if carried:  # the risen shoulders already carry the head: posts would only show as stubs beside it
        report.append({"element": "head", "built": f"no posts: the head sits {carried:.1f} mm3 deep in the shoulders"})
    for name, part in heads_built.items():
        if carried:
            break
        kind = (part.meta or {}).get("kind")
        if kind == "halo" and any(n in frames for n in heads_built if n != name):
            continue  # a halo rides on its centre's posts, joined by its plate
        if kind != "halo_gallery" and any((p.meta or {}).get("kind") == "halo_gallery" for p in heads_built.values()):
            continue  # the gallery under them carries centre and halo
        feet = cluster_feet(part, d)
        if feet is None:
            feet = head_feet(part, frames.get(name, np.eye(4)))
        dia = max(1.0, float((part.meta or {}).get("prong_d", 1.0)))
        posts = build_posts(d, feet, name, dia, part.stones)
        asm.add(posts)
        report.append({"element": name, "built": f"{posts.meta['posts']} posts into the band"})
        fillets = [blend.fillet(K.union([robust_manifold(p.shape) for p in asm.parts if p.role == "shank"]), K.union(posts.retainers),
                                POST_FILLET_MM, smooth=kind == "cluster")]
        if kind != "claw":  # a claw runs on into its own leg: no corner there
            fillets.append(blend.fillet(robust_manifold(part.shape), K.union(posts.retainers), POST_FILLET_MM,
                                        smooth=kind == "cluster"))
        posts.shape = K.union(fillets)
    seat_loose(d, asm, seated, karat, report)
    return asm


def seat_loose(d: dict, asm: Assembly, seated: set, karat: int, report: list) -> None:
    """Every stone not seated by a head library: a real seat and shared beads, cut into the metal it sits on."""
    log.info("the seats of the loose stones")
    loose = {}
    band_parts = {e["name"] for e in d["elements"] if e.get("role") == "shank"}
    kept = clear_collisions([s for s in d["stones"] if s.get("part") not in seated], band_parts, report,
                            fixed=[s for s in d["stones"] if s.get("part") in seated])
    for s in kept:
        loose.setdefault(s.get("part") or "shank", []).append(s)
    ends = any(e["params"].get("close_row_ends") for e in d["elements"])  # asked by the head the rows stop at
    for part_name, st in loose.items():
        standing = [_middle(r) for p in asm.parts for r in p.retainers]
        cut, ret, placed = seat_stones(st, part_name, karat, _rows_side_by_side(d, st), ends, standing)
        asm.add(Part(f"{part_name}_seats", "setting", _empty(), placed, cutters=cut, retainers=ret,
                     meta={"seats": len(placed)}))
        report.append({"element": part_name, "seated": len(placed), "beads": len(ret)})


def _middle(shape) -> np.ndarray:
    """The middle of a retainer's box (manifold3d, or CadQuery)."""
    if hasattr(shape, "bounding_box"):
        return np.reshape(shape.bounding_box(), (2, 3)).mean(axis=0)
    return np.array((shape.val() if hasattr(shape, "val") else shape).Center().toTuple())


def _empty():
    import manifold3d as m3d
    return m3d.Manifold()


MAX_EDGE_MM = 0.25  # no delivered edge longer than this (to_mesh)
DEBRIS_MM3 = seats.CRUMB_MM3  # loose pieces smaller than this are cut-off ends, not designed bodies (to_mesh)
LEAST_BEAD_MM3 = 0.01  # a bead of 0.3 mm, the smallest anyone sets, holds 0.014: less than this is a boolean's sliver
SPECK_MM3 = 0.1   # union slivers (a claw tip's zero-volume shard) are not metal anyone designed


def robust_manifold(shape, chord: float = 0.005, angle_deg: float = 5.0):
    """A CadQuery shape → manifold3d, robustly: as is; else after OCC's shape fix and clean (W2's shared-claw union
    left a non-manifold seam); else each solid of the compound on its own, unioned in manifold3d; else at a slightly
    coarser tessellation."""
    import cadquery as cq
    import manifold3d as m3d
    import seats
    if isinstance(shape, m3d.Manifold):
        return shape
    vals = shape.vals() if isinstance(shape, cq.Workplane) else [shape]
    try:
        return seats.cq_to_manifold(shape, chord, math.radians(angle_deg))
    except ValueError:
        pass
    for v in vals:
        try:
            v.fix()
        except Exception:  # noqa: BLE001 - OCC's fixer is best effort
            pass
    try:
        return seats.cq_to_manifold(cq.Workplane("XY").add([v.clean() for v in vals]), chord, math.radians(angle_deg))
    except Exception:  # noqa: BLE001
        pass
    solids = [so for v in vals for so in (v.Solids() if hasattr(v, "Solids") else [v])]
    for k in (1.0, 1.6, 2.5):
        ms = []
        try:
            for so in solids:
                ms.append(seats.cq_to_manifold(so, chord * k, math.radians(angle_deg * k)))
            return m3d.Manifold.batch_boolean(ms, m3d.OpType.Add) if len(ms) > 1 else ms[0]
        except ValueError:
            continue
    raise PlanGap("a part does not tessellate to a closed solid")


def _assembly_manifolds(asm: Assembly, chord: float, angle_deg: float):
    """Every part's shape, cutters and retainers as manifold3d solids (robustly), keeping each part's role."""
    conv = []
    for p in asm.parts:
        m = robust_manifold(p.shape, chord, angle_deg)
        c = [robust_manifold(x, chord, angle_deg) for x in p.cutters]
        r = [robust_manifold(x, chord, angle_deg) for x in p.retainers]
        conv.append((p.name, m, c, r))
    return conv


def union(asm: Assembly, chord: float = 0.005, angle_deg: float = 5.0):
    """Assembly.union's order (shapes added, cutters removed, retainers added) with the robust conversion."""
    import manifold3d as m3d

    def batch(xs):
        xs = [x for x in xs if not x.is_empty()]
        if not xs:
            return m3d.Manifold()
        return m3d.Manifold.batch_boolean(xs, m3d.OpType.Add) if len(xs) > 1 else xs[0]
    log.info("the union of every part")
    conv = _assembly_manifolds(asm, chord, angle_deg)
    metal = batch([m for _, m, _, _ in conv])
    cut = batch([x for _, _, c, _ in conv for x in c])
    if not cut.is_empty():
        metal = metal - cut
    keep = batch([x for _, _, _, r in conv for x in r])
    if not keep.is_empty():
        metal = metal + keep
    id_mm = (asm.meta.get("intent") or {}).get("id_mm")
    if id_mm:  # the finger hole is the order's: nothing a part adds (a bead's stem through a 1 mm arm) stands in it
        # a chord inside the bore: the band's own bore facets sag up to a chord inside it, and a cylinder on the bore
        # itself shaved them into slivers all round (W3: 1 190 facet pairs turning 5-15 deg, the gate's DETAIL)
        n = max(256, int(math.pi / math.acos(1 - chord / (id_mm / 2))))
        bore = m3d.Manifold.cylinder(200.0, id_mm / 2 - chord, id_mm / 2 - chord, n, True).rotate([90.0, 0.0, 0.0])
        for x in STB.bores(asm):
            metal = metal - bore.translate([x, 0.0, 0.0])
    return metal


def _where(q) -> str:
    centre = [(lo + hi) / 2 for lo, hi in zip(q.bounding_box()[:3], q.bounding_box()[3:])]
    return f"{q.volume():.3f} mm3 at ({', '.join(f'{c:.1f}' for c in centre)})"


def check_not_a_claw(piece, asm: Assembly) -> None:
    """A loose crumb may be dropped only when it holds nothing: PlanGap when it is a stone's claw or bead."""
    for part in asm.parts:
        if part.stones and any((piece ^ robust_manifold(r)).volume() > piece.volume() / 2 for r in part.retainers):
            raise PlanGap(f"{part.name}: a claw or bead of its stones touches no metal ({_where(piece)})")


PINCH_SLIVER_MM = 5e-4


def to_mesh(asm: Assembly, chord: float = 0.005, angle_deg: float = 5.0):
    """The delivered metal: the assembly's union at production tessellation (#57), slivers dropped, one solid per
    designed body. PlanGap when a stone's own claw or bead came loose, or the solids are not the design's number."""
    import manifold3d as m3d
    import seats
    man = union(asm, chord, angle_deg)
    if man.status().name != "NoError" or man.is_empty():
        raise PlanGap(f"the assembly is not a solid: {man.status()}")
    if len(export.pinch_edges(seats.manifold_to_trimesh(man))):  # an edge of micrometres the boolean left (a 144-gon
        # seat over a 72-gon light hole, C0045): the STL clean would tie it with a rod. Under PINCH_SLIVER_MM there is no
        # metal to lose. Before the edges are split: after it, simplify collapsed the splits again
        man = seats.as_one(man).simplify(PINCH_SLIVER_MM)
    # long thin triangles (a swept band's flat side, up to 2 mm) take their smooth-shading normal from the edge round
    # they end on: the render streaked every flat side like a comb (H2, H1). Splitting edges keeps the shape exact
    man = man.refine_to_length(float(asm.meta.get("max_edge_mm") or MAX_EDGE_MM))
    parts = sorted(man.decompose(), key=lambda q: -q.volume())
    # a loose piece under DEBRIS_MM3 holds nothing (a post's end a seat cut through): dropped, recorded; a larger one
    # is a real second body and stays, for the job's one-body check to flag
    keep = [parts[0]] + [q for q in parts[1:] if q.volume() >= DEBRIS_MM3]
    for q in parts[1:]:
        if LEAST_BEAD_MM3 <= q.volume() < DEBRIS_MM3:
            check_not_a_claw(q, asm)
    designed = asm.meta.get("cast_bodies")  # None: parts put together by hand, no design to hold them against
    if designed is not None and len(keep) != designed:
        raise PlanGap(f"the build falls into {len(keep)} separate solids, the design casts {designed}: "
                      + "; ".join(_where(q) for q in keep[designed:][:4]))
    asm.meta["debris_mm3"] = [round(q.volume(), 3) for q in parts[1:] if SPECK_MM3 <= q.volume() < DEBRIS_MM3]
    man = m3d.Manifold.batch_boolean(keep, m3d.OpType.Add) if len(keep) > 1 else keep[0]
    mesh = seats.manifold_to_trimesh(man)
    del man, parts, keep  # a builder's finishing below is the memory peak: not beside the solids
    post = asm.meta.get("mesh_post")
    if post:  # a builder's own finishing of its tessellation (named, so the meta stays plain data)
        import importlib
        mod, fn = post.rsplit(".", 1)
        mesh = getattr(importlib.import_module(mod), fn)(mesh)
    return mesh
