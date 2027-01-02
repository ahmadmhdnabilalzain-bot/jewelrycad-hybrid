"""Synthetic test generator: random but valid jewelry with KNOWN answers, through every engine step except Tripo.

Why (founder ledger #49): the engine must work on ANY design, and we will not pay Tripo for thousands of test
designs. A design is a combination of construction building blocks (`knowledge/coverage/building_blocks.yaml`).
This module composes random pieces from those blocks with the merged generators (engine/shank.py,
engine/seats.py; engine/findings.py once it lands), so every parameter is known, and scores each engine stage
against that ground truth. It costs zero Tripo credits.

Stages scored per case (each: pass / fail / error / not_covered / not_run):
  understand   a recorded reading of the case image (ledger #35: Claude sessions read, the engine replays) scored
               against the ground-truth DesignSpec: piece category, stone count, setting families, main stone size.
               not_run until `analysis/synth/readings.json` holds a reading for the case.
  recommend    engine/recommend.py on the ground-truth spec: ID from the size, stone sizes.
               (not_run only if engine/recommend.py cannot be imported.)
  build        the construction itself: one watertight solid, ID ±0.05, bottom section W×T ±0.05, the intended
               stone count, every gem seated (≤ 10 % of its volume in metal, touching metal), gems not colliding.
               not_covered for a block with no engine builder (synth may still make test geometry for it, so the
               later stages are tested).
  repair       engine/repair.py on a dirtied copy (overlapping shell, debris): watertight, volume and ID kept.
  castability  engine/castability.py verdict vs the expected answer. ~1 case in 8 carries a planted defect
               (a 0.07 mm fin, a sub-floor lattice wire, a 0.01-0.025 mm fusing gap) and must FAIL; the rest must not.
  render       the judge's preview renderer (engine/judge.py render_points, marked `preview`): object present, framed,
               not clipped. engine/render.py (Blender Cycles, its own bpy environment, minutes per view) is too slow
               for hundreds of cases; it is exercised by its own render workflow and judge.
  judge        engine/judge.py geometry features: a jittered twin of the same design must MATCH, a different design
               must not; the geometry-derived piece type must be right.

usage:
  uv run python engine/synth.py plan   [--n 320] [--seed 49] [--out analysis/synth/plan.json]
  uv run python engine/synth.py run    --plan analysis/synth/plan.json [--shard 0 --shards 8] [--out synth_out]
                                       [--only C0001,C0002] [--renders]
  uv run python engine/synth.py report --results 'synth_out/*.jsonl'   → analysis/SYNTH_RESULTS.md,
                                       analysis/COVERAGE.md, analysis/synth/summary.json, analysis/synth/failing.json
"""
from __future__ import annotations

import argparse
import glob
import importlib
import itertools
import json
import math
import sys
import time
import traceback
import warnings
from dataclasses import dataclass, field
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import castability as C  # noqa: E402
import judge as J  # noqa: E402
import repair as R  # noqa: E402
import seats as S  # noqa: E402
import shank as SH  # noqa: E402

BLOCKS_YAML = ROOT / "knowledge" / "coverage" / "building_blocks.yaml"
READINGS = ROOT / "analysis" / "synth" / "readings.json"
STAGES = ("understand", "recommend", "build", "repair", "castability", "render", "judge")
SCHEMA = 1

ID_TOL = 0.05        # PLAN Phase 1 exit: ring size ±0.05 mm
SECTION_TOL = 0.05   # bottom W × T as requested
GEM_IN_METAL = 0.10  # a seated gem may share ≤ 10 % of its volume with prong/bead tips (they hold over the girdle)
CASTABILITY_POINTS = 400_000  # thickness samples per case (the designer calibration used 3 M; synth parts are small)


def _optional(name):
    """A module that is not merged yet (PR in flight) → None; the stage reports not_run / not_covered."""
    try:
        return importlib.import_module(name)
    except Exception:  # noqa: BLE001 - missing file or its missing dependency
        return None


def load_blocks(path=BLOCKS_YAML) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)["blocks"]


# =============================================================================================================
# 1. Case plan: valid block combinations, every block and every compatible pair covered
# =============================================================================================================

RING_SHANKS = ("shank.thin", "shank.classic", "shank.wide", "shank.openwork", "shank.tapered", "shank.euro_knife")
# shank.euro_knife: a classic-family band with a non-flat section (shank.SECTIONS); the profile string in the spec
EURO_KNIFE_SECTIONS = {"d": "profile.d_shape", "knife": "profile.knife_edge", "euro": "profile.flat",
                       "comfort": "profile.court"}
RING_HEADS = (None, "head.prong", "head.bezel", "head.cluster", "head.halo", "head.channel", "head.bar",
              "head.tension", "head.signet")
PAVES = (None, "pave.flat", "pave.cylindrical")
ORNAMENTS = (None, "lattice.grid", "openwork.pierced", "sculpted.organic", "engraving.groove")
STONE_HEADS = ("head.prong", "head.bezel", "head.cluster", "head.halo")
DEFECTS = ("thin_fin", "fused_gap", "thin_wire")


def _ring_ok(sh, hd, pv, orn) -> bool:
    if sh == "shank.euro_knife":  # the section is the feature: plain heads, nothing on the band
        return hd in (None, "head.prong", "head.bezel", "head.bar") and pv is None and orn is None
    if sh == "shank.openwork":  # only the 8 mm sizing segment is solid: a sculpted wrap makes the rest
        return orn == "sculpted.organic" and hd in (None, "head.prong", "head.bezel") and pv is None
    if orn == "sculpted.organic":
        return hd in (None, "head.prong", "head.bezel") and pv is None
    if orn in ("lattice.grid", "openwork.pierced"):
        return hd in (None, "head.prong", "head.bezel") and pv is None and sh != "shank.thin"
    if sh == "shank.thin":
        return hd in (None, "head.prong", "head.bezel", "head.cluster", "head.bar") and pv is None and orn is None
    if hd == "head.channel":
        return sh in ("shank.classic", "shank.wide") and pv is None and orn is None
    if hd == "head.tension":
        return sh in ("shank.classic", "shank.tapered") and pv is None and orn is None
    if hd == "head.signet":
        return sh in ("shank.classic", "shank.wide", "shank.tapered") and pv in (None, "pave.flat") \
            and orn in (None, "engraving.groove")
    if pv == "pave.flat":
        return False  # needs the flat signet table
    if pv == "pave.cylindrical":
        return sh in ("shank.classic", "shank.wide") and orn is None and hd in (None, "head.prong", "head.bezel",
                                                                               "head.cluster", "head.halo")
    if orn == "engraving.groove":
        return sh in ("shank.classic", "shank.wide", "shank.tapered") and hd in (None, "head.prong", "head.bezel",
                                                                                "head.bar")
    return True


def valid_configs() -> list[dict]:
    """Every valid combination of blocks (the space the plan samples from)."""
    out = []
    for sh, hd, pv, orn in itertools.product(RING_SHANKS, RING_HEADS, PAVES, ORNAMENTS):
        if _ring_ok(sh, hd, pv, orn):
            out.append({"piece": "piece.ring", "shank": sh, "head": hd, "pave": pv, "ornament": orn,
                        "finding": None, "resize": False})
            # resize keeps the head rigid and bends the shank: not for band features (they would stretch) or an
            # open tension/openwork shank
            if pv is None and orn in (None, "sculpted.organic") and hd not in ("head.channel", "head.tension") \
                    and sh != "shank.openwork":
                out.append({**out[-1], "resize": True})
    for fd in ("finding.bail", "finding.jump_ring"):
        for hd in ("head.prong", "head.bezel", "head.cluster", "head.halo", "head.bar"):
            out.append({"piece": "piece.pendant", "shank": None, "head": hd, "pave": None, "ornament": None,
                        "finding": fd, "resize": False})
        for pv, orn in ((None, None), ("pave.flat", None), (None, "engraving.groove")):
            out.append({"piece": "piece.pendant", "shank": None, "head": "head.signet", "pave": pv, "ornament": orn,
                        "finding": fd, "resize": False})
        for orn in ("lattice.grid", "openwork.pierced", "sculpted.organic"):
            for hd in (None, "head.bezel"):
                out.append({"piece": "piece.pendant", "shank": None, "head": hd, "pave": None, "ornament": orn,
                            "finding": fd, "resize": False})
    for hd in STONE_HEADS:
        out.append({"piece": "piece.earring_stud", "shank": None, "head": hd, "pave": None, "ornament": None,
                    "finding": "finding.ear_post", "resize": False})
    for pv, orn in ((None, None), ("pave.cylindrical", None), (None, "engraving.groove")):
        out.append({"piece": "piece.bangle", "shank": None, "head": None, "pave": pv, "ornament": orn,
                    "finding": None, "resize": False})
    return out


def config_blocks(cfg: dict) -> list[str]:
    b = [cfg["piece"]] + [cfg[k] for k in ("shank", "head", "pave", "ornament", "finding") if cfg.get(k)]
    if cfg.get("resize"):
        b.append("shank.resize")
    return b


def _pairs(blocks) -> set:
    return {tuple(sorted(p)) for p in itertools.combinations(blocks, 2)}


def make_plan(n: int = 320, seed: int = 49, min_per_block: int = 10, defect_rate: float = 0.125) -> dict:
    """Deterministic case plan: (1) each block alone on the plainest host, (2) greedy cover of every compatible
    pair of blocks, (3) every block at least `min_per_block` times, (4) random fill to n. Each case gets its own
    seed (parameters are drawn from it at run time) and ~1 in 8 a planted defect castability must catch."""
    rng = np.random.default_rng(seed)
    space = valid_configs()
    chosen = []

    def solo(cfg):
        return sum(1 for k in ("head", "pave", "ornament", "finding") if cfg.get(k)) + cfg["resize"]
    # (1) solos: the plainest valid config containing each block, so a failure can be attributed
    blocks = sorted({b for c in space for b in config_blocks(c)})
    for b in blocks:
        cands = [c for c in space if b in config_blocks(c)]
        chosen.append(min(cands, key=lambda c: (solo(c), c["shank"] != "shank.classic", json.dumps(c, sort_keys=True))))
    # (2) greedy pairwise cover
    universe = set().union(*(_pairs(config_blocks(c)) for c in space))
    covered = set().union(*(_pairs(config_blocks(c)) for c in chosen))
    while covered != universe:
        best = max(space, key=lambda c: (len(_pairs(config_blocks(c)) - covered), -solo(c)))
        chosen.append(best)
        covered |= _pairs(config_blocks(best))
    # (3) every block min_per_block times
    for b in blocks:
        cands = [c for c in space if b in config_blocks(c)]
        while sum(b in config_blocks(c) for c in chosen) < min_per_block:
            chosen.append(cands[rng.integers(len(cands))])
    # (4) fill
    while len(chosen) < n:
        chosen.append(space[rng.integers(len(space))])
    cases = []
    for i, cfg in enumerate(chosen):
        defect = None
        if rng.random() < defect_rate:
            if cfg.get("ornament") == "lattice.grid":
                defect = "thin_wire"
            else:
                defect = ("thin_fin", "fused_gap")[int(rng.integers(2))]
        cases.append({"id": f"C{i + 1:04d}", "seed": int(rng.integers(2**31)), **cfg, "defect": defect,
                      "blocks": config_blocks(cfg)})
    return {"schema": SCHEMA, "seed": seed, "n": len(cases), "pairs_total": len(universe),
            "blocks": blocks, "cases": cases}


# =============================================================================================================
# 2. Parameters (ground truth) per block, drawn from the case seed
# =============================================================================================================

MELEE = S.MELEE_MM


def _pick(rng, seq):
    return seq[int(rng.integers(len(seq)))]


def _u(rng, lo, hi, nd=2):
    return round(float(rng.uniform(lo, hi)), nd)


def _snap_melee(d, lo=0.8, hi=3.0):
    return min((m for m in MELEE if lo - 1e-9 <= m <= hi + 1e-9), key=lambda m: abs(m - d))


def sample_params(case: dict, jitter: float = 0.0) -> dict:
    """Ground-truth parameters of a case. jitter > 0 perturbs the non-concept sizes (the judge's twin)."""
    rng = np.random.default_rng(case["seed"])
    j = (lambda x: x) if not jitter else (lambda x: x * (1 + float(np.random.default_rng(case["seed"] + 7)
                                                                  .uniform(-jitter, jitter))))
    p = {}
    sh = case.get("shank")
    if case["piece"] == "piece.ring":
        p["us"] = float(_pick(rng, [3, 4, 5, 5.5, 6, 6.5, 7, 7.5, 8, 9, 10, 11, 12, 13]))
        fam = sh.split(".")[1]
        fam = "classic" if fam in ("tapered", "euro_knife") else fam
        F = SH.FAMILIES[fam]
        w = _u(rng, *F["w"]) if F["w"][0] != F["w"][1] else F["w"][0]
        t = _u(rng, *F["t"]) if F["t"][0] != F["t"][1] else F["t"][0]
        if sh == "shank.thin":
            w = max(w, 1.3)
        p["shank"] = {"family": fam, "width_bottom": w, "thickness_bottom": t, "width_top": w, "thickness_top": t}
        if sh == "shank.euro_knife":
            p["shank"]["section"] = str(_pick(rng, sorted(EURO_KNIFE_SECTIONS)))
        if sh in ("shank.tapered",):
            p["shank"]["width_top"] = round(w * _u(rng, 0.6, 1.8), 2)
            p["shank"]["thickness_top"] = round(t * _u(rng, 1.0, 1.3), 2)
        elif fam == "classic" and case.get("head") in ("head.prong", "head.bezel", "head.cluster", "head.halo") \
                and case.get("pave") is None:
            p["shank"]["width_top"] = SH.FAMILIES["classic"]["top"][0]
            p["shank"]["thickness_top"] = SH.FAMILIES["classic"]["top"][1]
        if case.get("head") == "head.tension":  # thickness_top is set from the stone below
            p["shank"]["width_top"] = round(max(w, 3.0), 2)
        if case.get("resize"):
            p["us_to"] = float(_pick(rng, [u for u in (3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13) if abs(u - p["us"]) >= 1]))
    elif case["piece"] == "piece.bangle":
        p["id_mm"] = _u(rng, 55, 66, 1)
        p["shank"] = {"family": "wide", "width_bottom": _u(rng, 4.0, 6.0), "thickness_bottom": _u(rng, 1.5, 2.0)}
        p["shank"].update(width_top=p["shank"]["width_bottom"], thickness_top=p["shank"]["thickness_bottom"])
    hd = case.get("head")
    small = case["piece"] == "piece.earring_stud" or sh == "shank.thin"
    if hd == "head.prong":
        p["head"] = {"stone_d": j(_u(rng, 3.0, 5.0 if small else 8.0, 1)), "n_prongs": int(_pick(rng, [3, 4, 4, 6])),
                     "prong_height": _u(rng, 0.6, 1.0)}
    elif hd == "head.bezel":
        p["head"] = {"stone_d": j(_u(rng, 2.5, 4.5 if small else 6.0, 1))}
    elif hd == "head.cluster":
        c = j(_u(rng, 2.0, 3.0 if small else 4.0, 1))
        p["head"] = {"centre_d": c, "petal_d": _snap_melee(c * _u(rng, 0.7, 1.0), 1.5, 3.0),
                     "petals": int(_pick(rng, [5, 6, 6, 7, 8]))}
    elif hd == "head.halo":
        c = j(_u(rng, 4.0, 5.0 if small else 7.0, 1))
        h = _snap_melee(c * _u(rng, 0.15, 0.20), 0.8, 1.5)
        p["head"] = {"centre_d": c, "halo_d": h}
    elif hd == "head.channel":
        w = p["shank"]["width_bottom"]
        d = _snap_melee(min(_u(rng, 1.5, 2.5), w - 1.0), 1.0, 2.5)
        p["head"] = {"stone_d": d, "count": int(rng.integers(3, 10))}
    elif hd == "head.bar":
        p["head"] = {"stone_d": _snap_melee(_u(rng, 1.2, 2.5), 1.2, 2.5), "count": int(rng.integers(3, 8)),
                     "bar_h": 1.2}
    elif hd == "head.tension":
        p["head"] = {"stone_d": j(_u(rng, 3.5, 5.5, 1))}
        p["shank"]["thickness_top"] = round(S.tension_min_thickness(p["head"]["stone_d"]), 2)
    elif hd == "head.signet":
        p["head"] = {"table_w": j(_u(rng, 8, 12, 1)), "table_l": j(_u(rng, 9, 14, 1)), "table_h": _u(rng, 1.2, 2.0)}
    pv = case.get("pave")
    if pv == "pave.flat":
        p["pave"] = {"stone_d": _snap_melee(_u(rng, 0.9, 1.5), 0.9, 1.5)}
    elif pv == "pave.cylindrical":
        p["pave"] = {"stone_d": _snap_melee(_u(rng, 1.0, 1.6), 1.0, 1.6), "arc_deg": _u(rng, 40, 140, 0)}
    orn = case.get("ornament")
    if orn == "lattice.grid":
        p["ornament"] = {"w": j(_u(rng, 7, 10, 1)), "l": j(_u(rng, 8, 12, 1)), "wire_d": _u(rng, 0.30, 0.60),
                         "pitch": _u(rng, 1.2, 2.2), "rim": 0.6}
        if case.get("defect") == "thin_wire":
            p["ornament"]["wire_d"] = 0.09  # beyond the thinnest proven wire (0.135, dragon) less 15 %
    elif orn == "openwork.pierced":
        p["ornament"] = {"w": j(_u(rng, 7, 10, 1)), "l": j(_u(rng, 8, 12, 1)), "t": _u(rng, 0.8, 1.2),
                         "hole_d": _u(rng, 0.8, 2.0), "web": _u(rng, 0.5, 1.0)}
    elif orn == "sculpted.organic":
        p["ornament"] = {"lobes": int(rng.integers(3, 8)), "size": j(_u(rng, 8, 14, 1)),
                         "lobe_seed": int(rng.integers(2**31))}
    elif orn == "engraving.groove":
        p["ornament"] = {"depth": _u(rng, 0.15, 0.30), "width": _u(rng, 0.3, 0.5), "count": int(rng.integers(5, 13)),
                         "pitch": _u(rng, 1.0, 1.6)}
    fd = case.get("finding")
    if fd in ("finding.bail", "finding.jump_ring"):
        p["finding"] = {"chain_width": _u(rng, 1.0, 2.5)}
    if case["piece"] == "piece.pendant":
        p["karat"] = int(_pick(rng, [18, 21, 22, 14]))
    if case["piece"] == "piece.earring_stud":
        p["karat"] = int(_pick(rng, [18, 21, 22]))
    if "pave" in p and p.get("karat") == 22:     # no micro pave under 1.0 mm in 22k (after the draws: same stream)
        p["pave"]["stone_d"] = max(p["pave"]["stone_d"], 1.0)
    if "halo_d" in p.get("head", {}) and p.get("karat") == 22:
        p["head"]["halo_d"] = max(p["head"]["halo_d"], 1.0)
    return p


# =============================================================================================================
# 3. Construction
# =============================================================================================================

def _cyl_z(r, z0, z1, x=0.0, y=0.0, seg=64):
    return m3d.Manifold.cylinder(z1 - z0, r, r, seg).translate([x, y, z0])


def _box(cx, cy, z0, lx, ly, z1):
    return m3d.Manifold.cube([lx, ly, z1 - z0]).translate([cx - lx / 2, cy - ly / 2, z0])


def _rod(p0, p1, d, seg=16):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    L = float(np.linalg.norm(p1 - p0))
    return S.place(m3d.Manifold.cylinder(L, d / 2, d / 2, seg), S.frame_at(p0, p1 - p0))


def _union(parts):
    parts = [p for p in parts if p is not None]
    return parts[0] if len(parts) == 1 else m3d.Manifold.batch_boolean(parts, m3d.OpType.Add)


def _band_frame(angle_deg=0.0):
    """Frame for SurfacePatch('cylinder') on a ring/bangle: local z = finger axis (+Y), local x = the direction
    `angle_deg` away from the top (+Z) around the band."""
    a = math.radians(angle_deg)
    f = np.eye(4)
    x = np.array([math.sin(a), 0.0, math.cos(a)])
    z = np.array([0.0, 1.0, 0.0])
    f[:3, 0], f[:3, 1], f[:3, 2] = x, np.cross(z, x), z
    return f


@dataclass
class Built:
    metal: m3d.Manifold
    settings: list
    gems: list                       # trimesh gem bodies (3DM layer), never in the metal
    truth: dict                      # measurable ground truth: id_mm, section, intended stone count, ...
    spec: dict                       # ground-truth DesignSpec (what understanding must read)
    covered: dict                    # block → 'built' | 'composed' | 'ai_form' | 'not_covered' (no builder)
    notes: list = field(default_factory=list)
    frame_R: np.ndarray | None = None  # render frame (ring: head up)
    extra_bodies: list = field(default_factory=list)  # separate cast parts (bodies expected > 1)


class Builder:
    """Composes one case from the blocks. Order: host (shank / plate / ornament body) → host cuts (engraving,
    gem clearances) → settings (seats.apply_settings) → findings."""

    def __init__(self, case: dict, params: dict, blocks_meta: dict):
        self.case, self.p, self.meta = case, params, blocks_meta
        self.adds, self.cuts, self.settings = [], [], []
        self.truth = {"intended_stones": 0, "setting_kinds": []}
        self.covered = {b: blocks_meta.get(b, {}).get("status", "built") for b in case["blocks"]}
        self.notes, self.extra = [], []
        self.findings = _optional("findings")
        for b in self.covered:  # findings blocks become built the moment engine/findings.py is merged
            if b.startswith("finding.") and self.findings is not None:
                self.covered[b] = "built"

    # ---- hosts ---------------------------------------------------------------------------------------
    def ring_host(self):
        p = self.p
        id_mm = SH.ring_size_to_id(us=p["us"])
        self.r_in = id_mm / 2
        s = p["shank"]
        open_deg = None
        if self.case.get("head") == "head.tension":
            d = p["head"]["stone_d"]
            open_deg = S.tension_open_angle(d, self.r_in, s["thickness_top"])
            p["head"]["gap"] = round(S.ROW["tension_gap_ratio"] * d, 3)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            mesh = SH.make_shank(id_mm, s["family"], s["width_bottom"], s["thickness_bottom"], s["width_top"],
                                 s["thickness_top"], open_top_angle_deg=open_deg, section=s.get("section", "flat"))
        self.adds.append(S.trimesh_to_manifold(mesh))
        self.z_top = self.r_in + s["thickness_top"]
        self.floor = self.r_in            # culets stay ≥ 0.8 above the finger
        self.top_w = s["width_top"]
        self.truth.update(id_mm=round(id_mm, 4), section={"w": s["width_bottom"], "t": s["thickness_bottom"]})
        self.r_out = self.r_in + s["thickness_bottom"]

    def bangle_host(self):
        p = self.p
        s = p["shank"]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            mesh = SH.make_shank(p["id_mm"], "wide", s["width_bottom"], s["thickness_bottom"], s["width_top"],
                                 s["thickness_top"])
        self.adds.append(S.trimesh_to_manifold(mesh))
        self.r_in = p["id_mm"] / 2
        self.r_out = self.r_in + s["thickness_bottom"]
        self.z_top, self.floor, self.top_w = self.r_out, self.r_in, s["width_top"]
        self.truth.update(id_mm=p["id_mm"], section={"w": s["width_bottom"], "t": s["thickness_bottom"]})

    def plate_host(self, radius, t=1.0):
        """Pendant / stud: a backplate in XY, front face +Z at z = t; the light hole is cut by the gem clearance."""
        self.adds.append(_cyl_z(radius, 0.0, t))
        self.z_top, self.floor, self.top_w = t, -0.8, 2 * radius   # culet may reach the back face
        self.plate_r = radius

    # ---- single-stone mounting (culet clearance + pedestal) -------------------------------------------
    def _mount_z(self, d, natural_rise, ped_r=None):
        """Seat-plane z for a stone of Ø d whose seat sits `natural_rise` above the surface it stands on:
        the natural position on the host top, raised until the culet clears the floor by 0.8 (Ring021 rule,
        recipes.yaml solitaire). Adds a pedestal when the setting floats above the host."""
        pav = d / 2 * math.tan(math.radians(S.GEM["pavilion_deg"]))
        gh = S.girdle_height(d)
        seat = max(self.z_top + natural_rise, self.floor + 0.8 + pav - gh)
        surface = seat - natural_rise
        if surface > self.z_top + 0.05:
            r = ped_r or max(0.3 * d, min(self.top_w / 2, 0.45 * d))
            self.adds.append(_cyl_z(r, self.z_top - 0.6, surface + 0.15))
        return surface, seat

    def _clear_gems(self, setting):
        """Cut each gem body (+4 %) out of the host so pavilions never sit in metal (open under the stone)."""
        for g in S.stone_solids([setting]):
            c = g.centroid
            m = S.trimesh_to_manifold(g).translate(-c).scale([1.04] * 3).translate(c)
            self.cuts.append(m)

    def head_prong(self, x=0.0, y=0.0):
        h = self.p["head"]
        d = h["stone_d"]
        cup, sink = S.RULES["cup_height"], S.RULES["sink"]
        surface, _ = self._mount_z(d, cup - sink)
        st = S.prong_head(d, S.frame_at([x, y, surface], [0, 0, 1], [1, 0, 0]), n_prongs=h["n_prongs"],
                          prong_height=h["prong_height"])
        self._add_setting(st, 1)

    def head_bezel(self, x=0.0, y=0.0):
        d = self.p["head"]["stone_d"]
        H = S.RULES["collet_height"]
        rise = H - S.RULES["collet_seat_below_lip"] - S.RULES["sink"]
        # the collet bore runs 0.5 into what it stands on and is often wider than the shank top: a post as wide as
        # the collet, reaching 0.8 into the host, keeps it attached (a tube wall after the bore is cut)
        surface, _ = self._mount_z(d, rise, ped_r=d / 2 + 0.3)
        self.adds.append(_cyl_z(d / 2 + 0.3, self.z_top - 0.8, surface + 0.15))
        st = S.collet_setting(d, S.frame_at([x, y, surface], [0, 0, 1], [1, 0, 0]))
        self._add_setting(st, 1)

    def _cluster(self, stones_xy_d, kind):
        dmax = max(d for _, _, d in stones_xy_d)
        cup, sink = S.RULES["cup_height"], S.RULES["sink"]
        ext = max(math.hypot(x, y) + d / 2 for x, y, d in stones_xy_d)
        # a raised cluster stands on a post as wide as the cluster: the centre stone's clearance hollows it
        surface, seat = self._mount_z(dmax, cup - sink, ped_r=ext - 0.2)
        self.adds.append(_cyl_z(ext - 0.1, surface - 0.4, seat - cup + 0.2))  # gallery disc under every cup
        st = S.cluster_head([(d, S.frame_at([x, y, seat], [0, 0, 1], [1, 0, 0])) for x, y, d in stones_xy_d])
        st.kind = kind
        self._add_setting(st, len(stones_xy_d), clear=False)
        for g in S.stone_solids([st]):  # only the large stones reach below their cups; melee sit inside them
            if g.metadata["stone_d"] >= dmax - 1e-6:
                c = g.centroid
                self.cuts.append(S.trimesh_to_manifold(g).translate(-c).scale([1.04] * 3).translate(c))

    def head_cluster(self):
        h = self.p["head"]
        c, pd, n = h["centre_d"], h["petal_d"], h["petals"]
        R = max((c + pd) / 2 + 0.05, (pd + 0.05) / (2 * math.sin(math.pi / n)))
        self._cluster([(0.0, 0.0, c)] + [(R * math.cos(2 * math.pi * i / n), R * math.sin(2 * math.pi * i / n), pd)
                                         for i in range(n)], "cluster")

    def head_halo(self):
        h = self.p["head"]
        c, m = h["centre_d"], h["halo_d"]
        # seats.halo_head (rg168, #84): the centre in its own raised prong head over a beaded halo plate, nothing
        # shared; the plate (0.95, halo OD = centre + 2 × halo + 0.2) stands on a post as wide as the plate
        od = c + 2 * m + 0.2
        surface, _ = self._mount_z(m, 0.95 - S.RULES["sink"], ped_r=od / 2 - 0.2)
        st = S.halo_head(c, m, S.frame_at([0, 0, surface], [0, 0, 1], [1, 0, 0]),
                         karat=self.p.get("karat", 18))
        self.truth["halo_od"] = round(st.meta["halo_od"], 3)
        self._add_setting(st, 1 + st.meta["n_halo"], clear=False)

    def head_channel(self):
        h = self.p["head"]
        d, n = h["stone_d"], h["count"]
        patch = S.SurfacePatch("cylinder", _band_frame(0), 1, 1, radius=self.r_out)
        st = S.channel_head(d, n, patch, hole_depth=self.p["shank"]["thickness_bottom"] + 0.5)
        self._add_setting(st, n, clear=False)

    def head_bar(self, z_base=None):
        h = self.p["head"]
        z0 = (self.z_top - 0.4) if z_base is None else z_base
        st = S.bar_head(h["stone_d"], h["count"], S.frame_at([0, 0, z0], [0, 0, 1], [1, 0, 0]))
        self._add_setting(st, h["count"], clear=False)

    def head_tension(self):
        st = S.tension_head(self.p["head"]["stone_d"], S.frame_at([0, 0, self.z_top], [0, 0, 1], [1, 0, 0]),
                            karat=self.p.get("karat", 18))
        self._add_setting(st, 1, clear=False)
        self.truth["tension_gap"] = self.p["head"]["gap"]

    def head_signet(self, z0=None):
        """engine/seats.py signet_table: on a ring from the bore top, hollow back open into the finger hole;
        a pendant table stands on z = 0, solid. Tables carrying pavé are 'flat' (the pavé patch is a rectangle)."""
        h = self.p["head"]
        ring = z0 is None
        base = self.r_in if ring else 0.0
        top = (self.z_top + h["table_h"]) if ring else h["table_h"]
        shape = "flat" if self.case.get("pave") else ("cushion", "oval", "flat")[self.case["seed"] % 3]
        st = S.signet_table(h["table_l"], h["table_w"], top - base, S.frame_at([0, 0, base], [0, 0, 1], [1, 0, 0]),
                            shape=shape, hollow=ring)
        self.adds += st.bases
        self.cuts += st.cutters  # before the settings: pavé and engraving cut into the table, never refilled
        self.table_top = top
        self.truth["setting_kinds"].append("signet_table")
        self.truth["signet"] = {"shape": shape, "hollow": st.meta["hollow"], "plate": st.meta["plate"]}

    # ---- pavé ----------------------------------------------------------------------------------------
    def pave_flat(self):
        h, d = self.p["head"], self.p["pave"]["stone_d"]
        patch = S.SurfacePatch("plane", S.frame_at([0, 0, self.table_top], [0, 0, 1], [1, 0, 0]),
                               h["table_l"] - 1.2, h["table_w"] - 1.2)
        st = S.pave_field(patch, d, layout="hex", karat=self.p.get("karat", 18))
        self._add_setting(st, None, clear=False)

    def pave_cyl(self):
        d, arc = self.p["pave"]["stone_d"], self.p["pave"]["arc_deg"]
        size_v = self.p["shank"]["width_bottom"] - 0.5
        if size_v < d:
            raise ValueError(f"band {size_v + 0.5} too narrow for {d} pavé")
        arc_mm = math.radians(arc) * self.r_out
        if self.case["piece"] == "piece.bangle":  # pavé on the front panel only, like real bangles
            arc_mm = min(arc_mm, 40.0)
        if self.case.get("head"):  # pavé shoulders either side of the head
            hw = self._head_half_width() + 0.8
            a0 = math.degrees(hw / self.r_out)
            centres = [a0 + arc / 2, -(a0 + arc / 2)]
        else:
            centres = [0.0]
        for a in centres:
            st = S.pave_field(S.SurfacePatch("cylinder", _band_frame(a), arc_mm, size_v, radius=self.r_out), d,
                              karat=self.p.get("karat", 18))
            self._add_setting(st, None, clear=False)

    def _head_half_width(self):
        h = self.p.get("head", {})
        if "centre_d" in h:
            return (h["centre_d"] + 2 * h.get("halo_d", h.get("petal_d", 0))) / 2 + 0.3
        return h.get("stone_d", 3.0) / 2 + 0.5

    # ---- ornaments (test geometry where no engine builder exists) -------------------------------------
    def lattice(self, z0):
        o = self.p["ornament"]
        W, L, wd, pitch, rim = o["w"], o["l"], o["wire_d"], o["pitch"], o["rim"]
        frame = _box(0, 0, z0, L, W, z0 + 1.0) - _box(0, 0, z0 - 1, L - 2 * rim, W - 2 * rim, z0 + 2)
        zc = z0 + 0.5
        rods = []
        for x in np.arange(-L / 2 + rim + pitch / 2, L / 2 - rim, pitch):
            rods.append(_rod([x, -W / 2 + rim / 2, zc], [x, W / 2 - rim / 2, zc], wd))
        for y in np.arange(-W / 2 + rim + pitch / 2, W / 2 - rim, pitch):
            rods.append(_rod([-L / 2 + rim / 2, y, zc], [L / 2 - rim / 2, y, zc], wd))
        self.adds.append(_union([frame] + rods))
        self.truth["wire_d"] = wd
        return zc + wd / 2  # a stone mounted on the panel stands on the wires

    def pierced(self, z0):
        o = self.p["ornament"]
        W, L, t, hd, web = o["w"], o["l"], o["t"], o["hole_d"], o["web"]
        plate = _box(0, 0, z0, L, W, z0 + t)
        p = hd + web
        holes = []
        for x in np.arange(-L / 2 + web + hd / 2, L / 2 - web - hd / 2 + 1e-9, p):
            for y in np.arange(-W / 2 + web + hd / 2, W / 2 - web - hd / 2 + 1e-9, p):
                if math.hypot(x, y) > 2.6:  # keep the centre solid for a stone
                    holes.append(_cyl_z(hd / 2, z0 - 1, z0 + t + 1, x, y, 32))
        self.adds.append(plate - _union(holes) if holes else plate)
        self.truth["holes"] = len(holes)
        return z0 + t

    def organic(self, mode):
        """Sculpted stand-in for a Tripo form: smooth metaball lobes (level set), delivered as overlapping
        dirty shells and merged through engine/repair.py, the way an AI mesh enters the engine."""
        o = self.p["ornament"]
        rng = np.random.default_rng(o["lobe_seed"])
        if mode == "wrap":   # openwork shank: lobes along the open arc, clear of the finger
            w = self.p["shank"]["width_bottom"]
            centres, radii = [], []
            n = int(math.ceil(2 * math.pi * (self.r_in + 1.0) * 336 / 360 / 0.8))  # lobes overlap (pitch 0.8)
            for a in np.linspace(-168, 168, n):  # into the 8 mm sizing segment at the bottom (±~22°)
                rho = float(rng.uniform(1.0, 1.5))
                r = self.r_in + 0.6 * rho  # sunk into the finger circle, then cut flush with the bore below
                centres.append([r * math.sin(math.radians(a)), float(rng.uniform(-0.3, 0.3)) * w / 4,
                                r * math.cos(math.radians(a))])
                radii.append(rho)
        else:
            size = o["size"]
            centres = [[float(rng.uniform(-size / 4, size / 4)), float(rng.uniform(-size / 6, size / 6)),
                        self.z_top + float(rng.uniform(0.6, 2.0))] for _ in range(o["lobes"])]
            centres[0] = [0.0, 0.0, self.z_top + 1.4]
            radii = [float(rng.uniform(size / 7, size / 4.5)) for _ in centres]
        shells = []
        for c, r in zip(centres, radii):
            ell = m3d.Manifold.sphere(1.0, 48).scale([r, r * 0.8, r * 0.9]).translate(c)
            shells.append(S.manifold_to_trimesh(ell))
        dirty = trimesh.util.concatenate(shells)  # overlapping shells, as Tripo delivers sculpted parts
        clean, rep = R.repair(dirty, floor=False, min_volume_mm3=0.3)
        self.repair_in_build = rep
        man = S.trimesh_to_manifold(clean)
        if self.case["piece"] == "piece.ring":
            # clip to the head envelope: nothing inside the finger circle (GROUP_figurative §2, layer C/H)
            man = man - _rod([0, -20, 0], [0, 20, 0], 2 * self.r_in, 96)
        self.adds.append(man)
        bb = man.bounding_box()
        return float(bb[5]) - 0.6

    def engraving(self, where):
        o = self.p["ornament"]
        n, pitch, dep, wid = o["count"], o["pitch"], o["depth"], o["width"]
        if where == "plane":
            h = self.p["head"]
            patch = S.SurfacePatch("plane", S.frame_at([0, 0, self.table_top], [0, 0, 1], [1, 0, 0]), 1, 1)
            span = h["table_w"] / 2 - 0.8
            for i in range(n):
                u = (i - (n - 1) / 2) * pitch
                if abs(u) > h["table_l"] / 2 - 0.8:
                    continue
                self.cuts.append(patch.shell(u - wid / 2, u + wid / 2, -span, span, -dep, 0.5))
        else:  # grooves across the band, centred on the bottom (away from any head)
            patch = S.SurfacePatch("cylinder", _band_frame(180), 1, 1, radius=self.r_out)
            w = self.p["shank"]["width_bottom"]
            for i in range(n):
                u = (i - (n - 1) / 2) * pitch
                self.cuts.append(patch.shell(u - wid / 2, u + wid / 2, -w / 2 - 1, w / 2 + 1, -dep, 0.5))
        self.truth["grooves"] = {"depth": dep, "width": wid}

    # ---- findings (engine/findings.py) ---------------------------------------------------------------
    def finding(self, kind, top_y, z_mid):
        F = self.findings
        if F is None:
            self.covered[kind] = "not_covered"
            self.notes.append(f"{kind}: engine/findings.py could not be imported")
            return
        k = self.p.get("karat", 18)
        if kind in ("finding.bail", "finding.jump_ring"):
            parts = F.flat_ring_bail(self.p["finding"]["chain_width"], karat=k,
                                     with_jump_ring=kind == "finding.jump_ring")
            v = S.manifold_to_trimesh(_union(self.adds)).vertices  # attach at the body's real top point
            top = v[np.argmax(v[:, 1])]
            frame = S.frame_at([float(top[0]), float(top[1]) - 0.3, float(top[2])], [0, 0, 1], [1, 0, 0])
        else:
            parts = [F.post_seat(karat=k)]
            frame = S.frame_at([0, 0, 0.0], [0, 0, 1], [1, 0, 0])
        for f in parts:
            if f.cast:
                self.adds.append(f.placed(frame))
            else:
                self.extra.append(("bought", f.name, f.placed(frame)))
        self.truth["findings"] = [f.name for f in parts]

    # ---- settings bookkeeping ------------------------------------------------------------------------
    def _add_setting(self, st, intended, clear=True):
        self.settings.append(st)
        self.truth["setting_kinds"].append(st.kind)
        if intended is not None:
            self.truth["intended_stones"] += intended
        else:
            self.truth.setdefault("pave_fields", 0)
            self.truth["pave_fields"] += 1
        if clear:
            self._clear_gems(st)

    # ---- assemble ------------------------------------------------------------------------------------
    def build(self) -> Built:
        c, p = self.case, self.p
        piece, hd, pv, orn = c["piece"], c.get("head"), c.get("pave"), c.get("ornament")
        frame_R = None
        if piece == "piece.ring":
            self.ring_host()
            frame_R = np.array([[1.0, 0, 0], [0, 0, 1], [0, -1, 0]])  # head up
            if orn == "sculpted.organic":
                top = self.organic("wrap" if c["shank"] == "shank.openwork" else "top")
                if hd:
                    self.z_top = top
            elif orn in ("lattice.grid", "openwork.pierced"):
                top = (self.lattice if orn == "lattice.grid" else self.pierced)(self.z_top - 0.5)
                if hd:
                    self.z_top, self.top_w = top, 4.0
            if hd == "head.signet":
                self.head_signet()
            elif hd:
                getattr(self, hd.replace(".", "_"))()
            if pv == "pave.flat":
                self.pave_flat()
            elif pv == "pave.cylindrical":
                self.pave_cyl()
            if orn == "engraving.groove":
                self.engraving("plane" if hd == "head.signet" else "band")
        elif piece == "piece.bangle":
            self.bangle_host()
            frame_R = np.array([[1.0, 0, 0], [0, 0, 1], [0, -1, 0]])
            if pv == "pave.cylindrical":
                self.pave_cyl()
            if orn == "engraving.groove":
                self.engraving("band")
        elif piece in ("piece.pendant", "piece.earring_stud"):
            if orn in ("lattice.grid", "openwork.pierced"):
                top = (self.lattice if orn == "lattice.grid" else self.pierced)(0.0)
                self.z_top, self.floor, self.top_w = top, -0.8, 4.0
                half_y = p["ornament"]["w"] / 2
            elif orn == "sculpted.organic":
                self.z_top, self.floor = 0.0, -10.0
                top = self.organic("top")
                self.z_top, self.floor, self.top_w = top, 0.0, 4.0
                half_y = p["ornament"]["size"] / 2
            elif hd == "head.signet":
                self.z_top, self.floor = 0.0, -1.0
                self.head_signet(z0=0)
                half_y = p["head"]["table_w"] / 2
            else:
                self.plate_host(self._head_half_width() + 0.3)  # under the whole cup / collet / cluster
                half_y = self.plate_r
            if hd and hd != "head.signet":
                if hd == "head.bar":
                    self.head_bar(z_base=self.z_top - 0.4)
                else:
                    getattr(self, hd.replace(".", "_"))()
            if pv == "pave.flat":
                self.pave_flat()
            if orn == "engraving.groove":
                self.engraving("plane")
            if c.get("finding"):
                self.finding(c["finding"], half_y, 0.5)
        # defects for castability (planted; ground truth says FAIL)
        metal = _union(self.adds)
        if self.cuts:
            metal = m3d.Manifold.batch_boolean([metal] + self.cuts, m3d.OpType.Subtract)
        metal = S.apply_settings(metal, self.settings) if self.settings else metal
        if metal.status() != m3d.Error.NoError:
            raise RuntimeError(f"boolean failed: {metal.status()}")
        gems = S.stone_solids(self.settings) if self.settings else []
        if piece == "piece.ring" and c.get("resize"):
            metal, gems = self._resize(metal, gems)
        for b in c["blocks"]:  # blocks synth makes test geometry for, but the engine cannot build
            if self.covered.get(b) == "missing":
                self.covered[b] = "not_covered"
        spec = ground_truth_spec(c, p, self.truth, gems)
        return Built(metal, self.settings, gems, self.truth, spec, self.covered, self.notes, frame_R, self.extra)

    def _resize(self, metal, gems):
        tm = S.manifold_to_trimesh(metal)
        to_id = SH.ring_size_to_id(us=self.p["us_to"])
        out = SH.resize_ring(tm, to_id)
        info = out.metadata["resize"]
        shift = info["lift"] * np.asarray(info["head_dir"])
        moved = []
        for g in gems:  # every gem in these cases sits in the rigid head sector: translated with it
            g2 = g.copy()
            g2.apply_translation(shift)
            moved.append(g2)
        self.truth["id_mm"] = round(to_id, 4)
        self.truth["resized_from_id"] = round(info["id_before"], 4)
        man = S.trimesh_to_manifold(out)
        return man, moved


def build_case(case: dict, blocks_meta: dict | None = None, jitter: float = 0.0) -> Built:
    meta = blocks_meta if blocks_meta is not None else load_blocks()
    return Builder(case, sample_params(case, jitter), meta).build()


# =============================================================================================================
# 4. Ground-truth DesignSpec (the vocabulary of engine/design_spec.py)
# =============================================================================================================

def ground_truth_spec(case: dict, p: dict, truth: dict, gems: list) -> dict:
    piece, hd, pv, orn = case["piece"], case.get("head"), case.get("pave"), case.get("ornament")
    cat = {"piece.ring": "ring", "piece.pendant": "pendant", "piece.earring_stud": "earring",
           "piece.bangle": "bracelet"}[piece]
    id_mm = truth.get("id_mm") or 17.32
    if piece == "piece.ring":
        typ = {"head.prong": "ring.solitaire", "head.bezel": "ring.solitaire", "head.cluster": "ring.cluster",
               "head.halo": "ring.halo", "head.channel": "ring.eternity.half", "head.bar": "ring.five_stone",
               "head.tension": "ring.tension", "head.signet": "ring.signet"}.get(hd)
        if orn == "sculpted.organic":
            typ = "ring.figurative"
        elif orn in ("lattice.grid", "openwork.pierced") and not hd:
            typ = "ring.fashion.motif"
        typ = typ or ("ring.band.wide" if case["shank"] == "shank.wide" else "ring.band")
    elif piece == "piece.pendant":
        typ = {"head.prong": "pendant.solitaire", "head.bezel": "pendant.solitaire", "head.bar": "pendant.bar",
               "head.signet": "pendant.medallion"}.get(hd, "pendant.geometric")
    elif piece == "piece.earring_stud":
        typ = "earring.stud"
    else:
        typ = "bracelet.bangle.slip_on"
    ref = "finger_id" if cat == "ring" else "piece_width"
    stones = []

    def group(role, shape, count, arr, setting, d, **kw):
        g = {"role": role, "shape": shape, "count": int(count), "arrangement": arr, "setting": setting,
             "size_mm_est": round(d, 2), "size_ref": ref, "colour": "colourless", **kw}
        if cat == "ring":
            g["size_rel"] = round(d / id_mm, 4)
        stones.append(g)
    h = p.get("head", {})
    if hd == "head.prong":
        group("centre", "round", 1, "single", "prong", h["stone_d"], prongs=h["n_prongs"],
              setting_detail=f"head.prong_{h['n_prongs']}")
    elif hd == "head.bezel":
        group("centre", "round", 1, "single", "bezel", h["stone_d"], setting_detail="head.bezel")
    elif hd == "head.cluster":
        group("centre", "round", 1, "cluster_hex", "prong", h["centre_d"], setting_detail="head.cluster")
        group("side", "round", h["petals"], "cluster", "prong", h["petal_d"], setting_detail="shared_prong")
    elif hd == "head.halo":
        group("centre", "round", 1, "single", "prong", h["centre_d"], setting_detail="head.halo")
        group("halo", "round", truth["intended_stones"] - 1, "halo", "pave", h["halo_d"], setting_detail="bead_halo")
    elif hd == "head.channel":
        group("side", "round", h["count"], "row", "channel", h["stone_d"])
    elif hd == "head.bar":
        group("side", "round", h["count"], "row", "pave", h["stone_d"], setting_detail="head.bar")
    elif hd == "head.tension":
        group("centre", "round", 1, "single", "tension", h["stone_d"], setting_detail="head.tension")
    n_pave = len(gems) - truth["intended_stones"]
    if pv and n_pave > 0:
        group("melee", "round", n_pave, "pave_field", "pave", p["pave"]["stone_d"])
    techniques = []
    if pv or hd in ("head.bar", "head.halo"):  # the halo melee are bead set in their plate
        techniques.append("pave.bead_set")
    if hd == "head.bezel":
        techniques.append("setting.bezel_tube")
    techniques += {"lattice.grid": ["openwork.lattice"], "openwork.pierced": ["openwork.motif_frame"],
                   "sculpted.organic": ["relief.figurative"], "engraving.groove": ["engraving.machine"]}.get(orn, [])
    spec = {"schema_version": 1, "piece": {"category": cat, "type": typ, "subtypes": []},
            "view": {"angle": "three_quarter", "copies": 1, "photo_kind": "cad_render"},
            "stones": stones, "techniques": techniques, "motifs": [],
            "openwork": orn in ("lattice.grid", "openwork.pierced") or case.get("shank") == "shank.openwork",
            "symmetry": "none" if orn == "sculpted.organic" else "mirror",
            "metal": {"colour": "yellow"}, "findings": [], "confidence": 1.0, "notes": "synthetic ground truth"}
    if cat in ("ring", "bracelet") and p.get("shank"):
        s = p["shank"]
        wc = "thin" if s["width_bottom"] < 1.8 else "medium" if s["width_bottom"] < 3.6 else "wide"
        style = {"shank.tapered": "shank.tapered"}.get(case.get("shank"), "shank.plain")
        if pv == "pave.cylindrical":
            style = "shank.pave"
        elif hd == "head.channel":
            style = "shank.channel"
        if case.get("shank") == "shank.euro_knife" and s.get("section") == "euro":
            style = "shank.euro"
        spec["shank"] = {"style": style, "profile": EURO_KNIFE_SECTIONS.get(s.get("section"), "profile.flat"),
                         "width_class": wc,
                         "taper": "tapered" if case.get("shank") == "shank.tapered" else "none",
                         "open": case.get("shank") == "shank.openwork" or hd == "head.tension"}
    if case.get("finding") == "finding.bail":
        spec["findings"] = [{"type": "bail.fixed"}]
    elif case.get("finding") == "finding.jump_ring":
        spec["findings"] = [{"type": "bail.jump_ring_fixed"}, {"type": "jump_ring"}]
    elif case.get("finding") == "finding.ear_post":
        spec["findings"] = [{"type": "post"}]
    return spec


# =============================================================================================================
# 5. Stage checks
# =============================================================================================================

def _status(ok: bool) -> str:
    return "pass" if ok else "fail"


def _section_at_bottom(tm: trimesh.Trimesh, r_in: float) -> dict:
    v = tm.vertices
    sel = (np.abs(v[:, 0]) < 0.15) & (v[:, 2] < 0)
    if not sel.any():
        return {}
    return {"w": round(float(np.ptp(v[sel, 1])), 3), "t": round(float(-v[sel, 2].min() - r_in), 3)}


def check_build(case: dict, b: Built) -> dict:
    checks = {}
    man = b.metal
    checks["manifold"] = man.status() == m3d.Error.NoError and not man.is_empty()
    bodies = [x for x in man.decompose() if x.volume() > 1e-3]
    checks["bodies"] = len(bodies)
    checks["one_solid"] = len(bodies) == 1
    tm = S.manifold_to_trimesh(man)
    if "id_mm" in b.truth:
        try:
            idm = SH.measure_id(tm, SH.BANGLE_ID_RANGE if case["piece"] == "piece.bangle" else SH.RING_ID_RANGE)
            checks["id_measured"] = round(idm, 4)
            checks["id_error"] = round(idm - b.truth["id_mm"], 4)
            checks["id_ok"] = abs(idm - b.truth["id_mm"]) <= ID_TOL
        except Exception as e:  # noqa: BLE001
            checks["id_ok"], checks["id_error_msg"] = False, repr(e)
        skip = case.get("ornament") == "engraving.groove" or case.get("pave") == "pave.cylindrical" \
            or case["piece"] == "piece.bangle" and case.get("pave")
        if not skip and "section" in b.truth:
            r_in = b.truth["id_mm"] / 2
            got = _section_at_bottom(tm, r_in)
            want = b.truth["section"]
            checks["section"] = got
            checks["section_ok"] = bool(got) and abs(got["w"] - want["w"]) <= SECTION_TOL \
                and abs(got["t"] - want["t"]) <= SECTION_TOL
    n = len(b.gems)
    checks["stones_built"] = n
    if b.truth.get("intended_stones") and not b.truth.get("pave_fields"):
        checks["stone_count_ok"] = n == b.truth["intended_stones"]
    elif b.truth.get("pave_fields"):
        checks["stone_count_ok"] = n > b.truth.get("intended_stones", 0)
    if b.gems:
        worst, floating = 0.0, 0
        for g in b.gems:
            gm = S.trimesh_to_manifold(g)
            inter = (gm ^ man).volume() / max(gm.volume(), 1e-9)
            worst = max(worst, inter)
            c = g.centroid
            grown = gm.translate(-c).scale([1.06] * 3).translate(c)
            if (grown ^ man).volume() <= 1e-6:
                floating += 1
        checks["gem_in_metal_max"] = round(worst, 4)
        checks["gems_floating"] = floating
        checks["gems_seated_ok"] = worst <= GEM_IN_METAL and floating == 0
        if n > 1:
            allg = [S.trimesh_to_manifold(g) for g in b.gems]
            uni = m3d.Manifold.batch_boolean(allg, m3d.OpType.Add).volume()
            checks["gems_collide"] = round(1 - uni / sum(g.volume() for g in allg), 5)
            checks["gems_apart_ok"] = checks["gems_collide"] <= 0.002
    keys = [k for k in checks if k.endswith("_ok") or k in ("manifold", "one_solid")]
    return {"status": _status(all(checks[k] for k in keys)), "checks": checks, "failed": [k for k in keys
                                                                                        if not checks[k]]}


def check_repair(case: dict, b: Built) -> dict:
    """Dirty the piece the way AI meshes and designer files arrive: an overlapping duplicate shell over part of
    it, plus debris specks. engine/repair.py must give back one watertight solid with the same volume and ID."""
    tm = S.manifold_to_trimesh(b.metal)
    bb = tm.bounds
    c = (bb[0] + bb[1]) / 2
    top = tm.vertices[np.argmax(tm.vertices[:, 2])]
    r = min(1.0, float(np.ptp(bb, 0).min()) / 3)
    blob = m3d.Manifold.sphere(r, 32).translate([top[0], top[1], top[2]])  # half sunk into the top, clear of the bore
    debris = [m3d.Manifold.tetrahedron().scale([0.15] * 3).translate(bb[1] + [2 + i, 2, 2]) for i in range(3)]
    want = (b.metal + blob).volume()
    dirty = trimesh.util.concatenate([tm, S.manifold_to_trimesh(blob)] + [S.manifold_to_trimesh(d) for d in debris])
    out, rep = R.repair(dirty, floor=False)
    vol = rep["volume_mm3"]
    checks = {"watertight": rep["watertight"], "volume_mm3": vol, "volume_expected": round(want, 3),
              "volume_err_pct": round(100 * (vol / want - 1), 3), "shells_out": rep["shells_out"],
              "debris_dropped": rep["debris"].get("dropped") if isinstance(rep.get("debris"), dict) else None}
    checks["volume_ok"] = abs(vol / want - 1) <= 0.01
    checks["shells_ok"] = rep["shells_out"] == len([x for x in (b.metal + blob).decompose() if x.volume() > 1e-3])
    if "id_mm" in b.truth and case["piece"] == "piece.ring":
        idm = SH.measure_id(out)
        checks["id_error"] = round(idm - b.truth["id_mm"], 4)
        checks["id_ok"] = abs(idm - b.truth["id_mm"]) <= ID_TOL
    keys = ["watertight", "volume_ok", "shells_ok"] + (["id_ok"] if "id_ok" in checks else [])
    return {"status": _status(all(checks[k] for k in keys)), "checks": checks,
            "failed": [k for k in keys if not checks[k]]}


def plant_defect(case: dict, b: Built) -> m3d.Manifold:
    """Planted castability defects (ground truth: FAIL). thin_wire is already in the lattice parameters."""
    man = b.metal
    d = case.get("defect")
    if d in (None, "thin_wire"):
        return man
    bb = man.bounding_box()
    hi = np.array(bb[3:])
    # Both defects lie beyond every production-proven designer file (castability.PROVEN, founder rule #23):
    # the thinnest proven web is 0.097 (EE2) and the closest proven gap 0.037 (20), less the 15 % margin.
    if d == "thin_fin":  # a 0.07 mm web standing 3 mm proud of the top
        fin = _box(0, 0, hi[2] - 0.5, 3.0, 0.07, hi[2] + 3.0)
        return man + fin
    if d == "fused_gap":  # a separate 1.2 mm ball 0.01-0.025 mm from the piece: fuses when cast
        v = S.manifold_to_trimesh(man).vertices
        top = v[np.argmax(v[:, 2])]
        ball = m3d.Manifold.sphere(0.6, 32).translate([top[0], top[1], top[2] + 0.6 + 0.018])
        gap = man.min_gap(ball, 1.0)
        for _ in range(20):  # nearer metal beside the top point: lift until the gap is 0.01-0.025
            if gap >= 0.01:
                break
            ball = ball.translate([0, 0, 0.005])
            gap = man.min_gap(ball, 1.0)
        b.truth["planted_gap_mm"] = round(float(gap), 3)
        return man + ball
    return man


# the castability checks that must fail for each planted defect
DEFECT_CHECK = {"thin_wire": ("thickness",), "thin_fin": ("thickness",), "fused_gap": ("clearance",)}


def check_castability(case: dict, b: Built) -> dict:
    man = plant_defect(case, b)
    tm = S.manifold_to_trimesh(man)
    kind = "ring" if case["piece"] == "piece.ring" else case["piece"].split(".")[1]
    # scale=1: synth pieces are in mm. (Auto units would read any piece under 8 mm, e.g. a stud, as cm.)
    rep, _ = C.analyse(np.asarray(tm.triangles), kind=kind, scale=1.0, max_points=CASTABILITY_POINTS)
    verdict = rep["verdict"]
    expect_fail = case.get("defect") is not None
    got_fail = verdict == "fail"
    checks = {"verdict": verdict, "expected": "fail" if expect_fail else "pass_or_warn",
              "per_check": {k: v["verdict"] for k, v in rep.get("checks", {}).items()},
              "grams_18k": rep.get("checks", {}).get("weight", {}).get("grams", {}).get("gold_18k_yellow"),
              "seconds": rep.get("seconds")}
    fails = {k: v.get("reasons", v.get("fails", ""))
             for k, v in rep.get("checks", {}).items() if v.get("verdict") == "fail"}
    if fails:
        checks["fail_reasons"] = {k: (json.dumps(v, default=str)[:300]) for k, v in fails.items()}
    if expect_fail:  # caught by the check that is there for it; another check failing is luck, not a catch
        missed = fails.keys().isdisjoint(DEFECT_CHECK[case["defect"]])
        failed = ["missed_defect"] if missed else []
    else:
        failed = ["false_alarm"] if got_fail else []
    return {"status": _status(not failed), "checks": checks, "failed": failed}


def render_images(b: Built, size: int = 320) -> list[np.ndarray]:
    """The judge's quick preview of the built piece, in seconds; hundreds of cases a shard are never path traced."""
    meshes = [S.manifold_to_trimesh(b.metal)] + list(b.gems)
    tm = trimesh.util.concatenate(meshes)
    views = [(35.0, 22.0, 0.0), (0.0, 0.0, 0.0)]
    return J.render_mesh(tm, views, size=size, frame_R=b.frame_R, n_points=600_000)


def check_render(case: dict, b: Built, out_dir: Path | None) -> tuple[dict, list]:
    imgs = render_images(b)
    checks = {"renderer": "preview (engine/judge.py render_points)"}
    oks = []
    for i, im in enumerate(imgs):
        mask = np.any(im < 245, axis=2)
        frac = float(mask.mean())
        border = bool(mask[0].any() or mask[-1].any() or mask[:, 0].any() or mask[:, -1].any())
        checks[f"view{i}_coverage"] = round(frac, 3)
        oks.append(0.05 <= frac <= 0.92 and not border)
    checks["framed_ok"] = all(oks)
    if out_dir is not None:
        from PIL import Image
        out_dir.mkdir(parents=True, exist_ok=True)
        Image.fromarray(np.concatenate(imgs, axis=1)).save(out_dir / f"{case['id']}.png")
    return {"status": _status(checks["framed_ok"]), "checks": checks,
            "failed": [] if checks["framed_ok"] else ["framing"]}, imgs


def judge_spec(spec: dict) -> dict:
    """Ground-truth DesignSpec → the field set engine/judge.py compare_spec scores."""
    st = spec.get("stones", [])
    main = max(st, key=lambda g: g.get("size_mm_est", 0), default=None)
    shank = spec.get("shank") or {}
    return {"piece_type": spec["piece"]["category"], "stone_count": _stone_total(spec),
            "setting_types": sorted({g["setting"] for g in st}), "openwork": bool(spec.get("openwork")),
            "stone_pattern": main["arrangement"] if main else "none",
            "techniques": sorted(spec.get("techniques") or []), "shank_style": shank.get("style")}


def check_judge(case: dict, b: Built, foil: tuple | None, meta: dict) -> tuple[dict, tuple]:
    """engine/judge.py judge_design_match with the signals a job has without a vision call: geometry (mesh vs
    mesh) and the spec of what was built vs the spec read from the photo. A jittered twin (same design, sizes
    ±3 %) must be MATCH; a different design (foil) must not. The geometry-only verdict on the foil is recorded
    too: without the spec veto, geometry is the deciding signal (judge_design_match docstring)."""
    tm = S.manifold_to_trimesh(b.metal)
    f = J.geometry_features(tm, n=60_000)
    twin = build_case(case, meta, jitter=0.03)
    ft = J.geometry_features(S.manifold_to_trimesh(twin.metal), n=60_000)
    g_twin = J.compare_features(ft, f)
    v_twin = J.judge_design_match(geometry=g_twin, spec=J.compare_spec(judge_spec(twin.spec), judge_spec(b.spec)))
    checks = {"twin_verdict": v_twin.verdict, "twin_geometry": g_twin.verdict, "twin_geometry_score": g_twin.score,
              "twin_ok": v_twin.verdict == J.MATCH}
    want_ring = case["piece"] == "piece.ring"
    checks["geometry_piece"] = J.spec_from_features(f)["piece_type"]
    checks["piece_ok"] = (checks["geometry_piece"] == "ring") == want_ring
    if foil is not None:
        fid, ff, fspec = foil
        g_foil = J.compare_features(f, ff)
        v_foil = J.judge_design_match(geometry=g_foil, spec=J.compare_spec(judge_spec(b.spec), judge_spec(fspec)))
        checks.update(foil=fid, foil_verdict=v_foil.verdict, foil_geometry=g_foil.verdict,
                      foil_geometry_score=g_foil.score)
        checks["foil_ok"] = v_foil.verdict != J.MATCH
        checks["foil_geometry_only_ok"] = g_foil.verdict != J.MATCH  # informational, not a pass criterion
    keys = [k for k in ("twin_ok", "piece_ok", "foil_ok") if k in checks]
    return {"status": _status(all(checks[k] for k in keys)), "checks": checks,
            "failed": [k for k in keys if not checks[k]]}, (f, b.spec)


# ---- understanding (recorded readings) and recommendation ---------------------------------------------------

def _stone_total(spec: dict) -> int:
    return sum(int(g.get("count", 0)) for g in spec.get("stones", []))


def score_reading(reading: dict, truth: dict) -> dict:
    """A DesignSpec reading vs the ground-truth spec (plain dicts; engine/design_spec.py is not required).
    PLAN Phase 2 exit: piece type 100 %, stone count ±10 % (counts ≤ 20), setting type ≥ 90 %."""
    rc, tc = _stone_total(reading), _stone_total(truth)
    tol = max(1, round(0.10 * tc))
    sets_r = {g.get("setting") for g in reading.get("stones", [])}
    sets_t = {g.get("setting") for g in truth.get("stones", [])}
    checks = {"category_ok": reading.get("piece", {}).get("category") == truth["piece"]["category"],
              "type_exact": reading.get("piece", {}).get("type") == truth["piece"]["type"],
              "stone_count": [rc, tc], "stone_count_ok": abs(rc - tc) <= tol,
              "settings": [sorted(map(str, sets_r)), sorted(map(str, sets_t))], "setting_ok": sets_r == sets_t,
              "openwork_ok": bool(reading.get("openwork")) == bool(truth.get("openwork"))}
    main_t = max(truth.get("stones", []), key=lambda g: g.get("size_mm_est", 0), default=None)
    main_r = max(reading.get("stones", []), key=lambda g: g.get("size_mm_est") or 0, default=None)
    if main_t and main_r:
        if "size_rel" in main_t and main_r.get("size_rel"):
            err = abs(main_r["size_rel"] - main_t["size_rel"]) / main_t["size_rel"]
        elif main_r.get("size_mm_est"):
            err = abs(main_r["size_mm_est"] - main_t["size_mm_est"]) / main_t["size_mm_est"]
        else:
            err = None
        if err is not None:
            checks["main_size_err"] = round(err, 3)
            checks["main_size_ok"] = err <= 0.15
    keys = ["category_ok", "stone_count_ok", "setting_ok"]
    return {"status": _status(all(checks[k] for k in keys)), "checks": checks,
            "failed": [k for k in keys if not checks[k]]}


def check_understand(case: dict, b: Built, readings: dict) -> dict:
    key = case_key(case)
    if key not in readings:
        return {"status": "not_run", "checks": {"reason": "no recorded reading for this case (analysis/synth/"
                                                          "readings.json; ledger #35)"}}
    rec = readings[key]
    return score_reading(rec.get("spec", rec), b.spec)


def check_recommend(case: dict, b: Built) -> dict:
    rec_mod, ds = _optional("recommend"), _optional("design_spec")
    if rec_mod is None or ds is None:
        return {"status": "not_run", "checks": {"reason": "engine/recommend.py could not be imported"}}
    spec = ds.finalize(ds.from_dict(b.spec))
    p = sample_params(case)
    us = p.get("us_to", p.get("us"))  # the ordered size: a resized ring is ordered at its new size
    kw = {"us_size": us} if us is not None else {"id_mm": b.truth.get("id_mm")} if "id_mm" in b.truth else {}
    rec = rec_mod.recommend(spec, karat=p.get("karat", 18), **kw)
    checks = {}
    if case["piece"] == "piece.ring":
        want = SH.ring_size_to_id(us=us)
        got = float(rec.size["id_mm"])
        checks["id_ok"] = abs(got - want) <= 0.01
        checks["id"] = [round(got, 3), round(want, 3)]
    errs = []
    for g_t, g_r in zip(b.spec["stones"], rec.stones):
        w = float(g_r["size"]["width"]) if "width" in g_r["size"] else None
        if w:
            errs.append(abs(w - g_t["size_mm_est"]) / g_t["size_mm_est"])
    if errs:
        checks["stone_size_err_max"] = round(max(errs), 3)
        checks["stone_size_ok"] = max(errs) <= 0.15
    keys = [k for k in checks if k.endswith("_ok")]
    return {"status": _status(all(checks[k] for k in keys)) if keys else "not_run", "checks": checks,
            "failed": [k for k in keys if not checks[k]]}


def case_key(case: dict) -> str:
    return f"{case['id']}-{case['seed']}"


# =============================================================================================================
# 6. Runner
# =============================================================================================================

def run_case(case: dict, meta: dict, readings: dict, foil=None, render_dir: Path | None = None) -> tuple[dict, object]:
    t0 = time.time()
    res = {"id": case["id"], "key": case_key(case), "blocks": case["blocks"], "defect": case.get("defect"),
           "config": {k: case.get(k) for k in ("piece", "shank", "head", "pave", "ornament", "finding", "resize")},
           "stages": {}, "block_status": {}}
    feats = None
    try:
        b = build_case(case, meta)
    except Exception as e:  # noqa: BLE001 - a builder crash is a build failure of this combination
        res["stages"] = {s: {"status": "error" if s == "build" else "not_run",
                             "checks": {"error": repr(e)[:400]}} for s in STAGES}
        res["stages"]["build"]["checks"]["trace"] = traceback.format_exc()[-1500:]
        res["seconds"] = round(time.time() - t0, 1)
        res["block_status"] = _attribute(res, {b: meta.get(b, {}).get("status", "built") for b in case["blocks"]})
        return res, None
    res["truth"] = {k: v for k, v in b.truth.items()}
    res["spec"] = b.spec
    res["notes"] = b.notes
    steps = [("understand", lambda: check_understand(case, b, readings)),
             ("recommend", lambda: check_recommend(case, b)),
             ("build", lambda: check_build(case, b)),
             ("repair", lambda: check_repair(case, b)),
             ("castability", lambda: check_castability(case, b)),
             ("render", lambda: check_render(case, b, render_dir)[0])]
    for name, fn in steps:
        ts = time.time()
        try:
            res["stages"][name] = fn()
        except Exception as e:  # noqa: BLE001
            res["stages"][name] = {"status": "error", "checks": {"error": repr(e)[:400],
                                                                 "trace": traceback.format_exc()[-1200:]}}
        res["stages"][name]["seconds"] = round(time.time() - ts, 1)
    ts = time.time()
    try:
        res["stages"]["judge"], feats = check_judge(case, b, foil, meta)
    except Exception as e:  # noqa: BLE001
        res["stages"]["judge"] = {"status": "error", "checks": {"error": repr(e)[:400]}}
    res["stages"]["judge"]["seconds"] = round(time.time() - ts, 1)
    res["block_status"] = _attribute(res, b.covered)
    res["seconds"] = round(time.time() - t0, 1)
    return res, feats


def _attribute(res: dict, covered: dict) -> dict:
    """Per block, per stage. A block with no engine builder is not_covered at build (and at understand/recommend:
    nothing to read or recommend for it yet); its test geometry still runs through repair/castability/render/judge."""
    out = {}
    for blk in res["blocks"]:
        st = {}
        for s in STAGES:
            v = res["stages"].get(s, {}).get("status", "not_run")
            if covered.get(blk) in ("not_covered", "missing") and s in ("build", "recommend"):
                v = "not_covered"
            st[s] = v
        out[blk] = st
    return out


CASE_TIMEOUT_S = 900
CASE_MEMORY_GB = 5.0


def _child_result(p, q, deadline: float):
    """What the child put in the queue, or None once it died without a result (it ran out of memory, was killed) or the
    deadline passed. Waiting on the queue alone held the shard the full CASE_TIMEOUT_S for a child long dead."""
    import queue
    while True:
        alive = p.is_alive()  # read before the queue: a child that ends in between has already put its result
        try:
            return q.get(timeout=1.0)
        except queue.Empty:
            if not alive or time.time() > deadline:
                return None


def _isolated(case, meta, readings, foil, render_dir):
    """run_case in a child process with a memory cap and a timeout: one runaway case (a huge boolean) must not take
    the whole shard (and the runner) down. A crash is recorded as an error of that case."""
    import multiprocessing as mp
    ctx = mp.get_context("fork")
    q = ctx.Queue()

    def child():
        try:
            import resource
            lim = int(CASE_MEMORY_GB * 2**30)
            resource.setrlimit(resource.RLIMIT_AS, (lim, lim))
        except Exception:  # noqa: BLE001 - not on this platform
            pass
        q.put(run_case(case, meta, readings, foil, render_dir))
    p = ctx.Process(target=child)
    start = time.time()
    p.start()
    res = _child_result(p, q, start + CASE_TIMEOUT_S)
    seconds = round(time.time() - start, 1)
    p.join(5)
    if p.is_alive():
        p.kill()
    if res is not None:
        return res
    why = f"no result after {seconds:g} s (limits {CASE_TIMEOUT_S} s, {CASE_MEMORY_GB:g} GB; exit code {p.exitcode})"
    out = {"id": case["id"], "key": case_key(case), "blocks": case["blocks"], "defect": case.get("defect"),
           "config": {k: case.get(k) for k in ("piece", "shank", "head", "pave", "ornament", "finding", "resize")},
           "stages": {s: {"status": "error" if s == "build" else "not_run", "checks": {"error": why}} for s in STAGES},
           "seconds": seconds}
    out["block_status"] = _attribute(out, {b: meta.get(b, {}).get("status", "built") for b in case["blocks"]})
    return out, None


def _foil_for(case, history):
    concept = (case.get("head"), case.get("ornament"))
    for cid, cfg, f, spec in reversed(history):
        if cfg["piece"] == case["piece"] and (cfg.get("head"), cfg.get("ornament")) != concept:
            return cid, f, spec
    return None


def run(plan: dict, shard: int = 0, shards: int = 1, out: Path = Path("synth_out"), only=None, renders=True):
    meta = load_blocks()
    readings = {}
    if READINGS.exists():
        readings = json.loads(READINGS.read_text(encoding="utf-8")).get("readings", {})
    cases = [c for i, c in enumerate(plan["cases"]) if i % shards == shard and (not only or c["id"] in only)]
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"results_{shard:02d}.jsonl"
    done = set()
    if path.exists():
        done = {json.loads(line)["id"] for line in path.read_text().splitlines() if line.strip()}
    history = []
    with open(path, "a", encoding="utf-8") as fh:
        for c in cases:
            if c["id"] in done:
                continue
            res, feats = _isolated(c, meta, readings, _foil_for(c, history), out / "renders" if renders else None)
            if feats is not None:
                history.append((c["id"], c, feats[0], feats[1]))
            fh.write(json.dumps(res, default=_json_default) + "\n")
            fh.flush()
            print(f"{c['id']} {'+'.join(c['blocks'])} defect={c.get('defect')} "
                  + " ".join(f"{s}={res['stages'][s]['status']}" for s in STAGES) + f" {res['seconds']}s", flush=True)
    return path


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


# =============================================================================================================
# 7. Report: per-block accuracy (SYNTH_RESULTS.md) and the honest coverage map (COVERAGE.md)
# =============================================================================================================

MARK = {"pass": "✅", "fail": "❌", "partial": "🟡", "not_covered": "⬜", "not_run": "·"}


def aggregate(results: list[dict], meta: dict) -> dict:
    blocks = {}
    findings_merged = _optional("findings") is not None
    for r in results:
        for blk, st in r["block_status"].items():
            if meta.get(blk, {}).get("status") == "missing" and not (blk.startswith("finding.") and findings_merged):
                st = {**st, "build": "not_covered", "recommend": "not_covered"}  # nothing in the engine builds it
            B = blocks.setdefault(blk, {s: {"pass": 0, "fail": 0, "error": 0, "not_covered": 0, "not_run": 0}
                                        for s in STAGES})
            B.setdefault("_cases", 0)
            B["_cases"] += 1
            for s, v in st.items():
                B[s][v] = B[s].get(v, 0) + 1
    summary = {}
    for blk in sorted(set(meta) | set(blocks)):
        B = blocks.get(blk)
        row = {"cases": B["_cases"] if B else 0, "builder": meta.get(blk, {}).get("status", "?"), "stages": {}}
        for s in STAGES:
            if not B:
                row["stages"][s] = {"state": "not_covered", "rate": None, "n": 0}
                continue
            c = B[s]
            n = c["pass"] + c["fail"] + c["error"]
            rate = c["pass"] / n if n else None
            if n == 0:
                state = "not_covered" if c["not_covered"] else "not_run"
            elif rate >= 0.95:
                state = "pass"
            elif rate >= 0.6:
                state = "partial"
            else:
                state = "fail"
            row["stages"][s] = {"state": state, "rate": None if rate is None else round(rate, 3), "n": n,
                                "fail": c["fail"], "error": c["error"]}
        summary[blk] = row
    return summary


def _pair_table(results):
    pairs = {}
    for r in results:
        ok = all(r["stages"][s]["status"] in ("pass", "not_run") for s in ("build", "castability", "repair"))
        for p in _pairs(r["blocks"]):
            a = pairs.setdefault(p, [0, 0])
            a[0] += ok
            a[1] += 1
    return pairs


def _fail_examples(results, blk, stage, k=3):
    ex = []
    for r in results:
        if blk in r["blocks"] and r["stages"].get(stage, {}).get("status") in ("fail", "error"):
            st = r["stages"][stage]
            why = st.get("failed") or [st.get("checks", {}).get("error", "")[:120]]
            ex.append(f"{r['id']} ({'+'.join(x for x in r['blocks'] if x != blk)}): {', '.join(map(str, why))}")
        if len(ex) >= k:
            break
    return ex


def report(result_paths: list[str], plan_path: Path | None = None, out_root: Path = ROOT):
    results = []
    for p in result_paths:
        results += [json.loads(line) for line in Path(p).read_text(encoding="utf-8").splitlines() if line.strip()]
    meta = load_blocks()
    summ = aggregate(results, meta)
    plan = json.loads(Path(plan_path).read_text()) if plan_path and Path(plan_path).exists() else None
    pairs = _pair_table(results)
    out_dir = Path(out_root) / "analysis" / "synth"
    out_dir.mkdir(parents=True, exist_ok=True)
    failing = {}
    for blk, row in summ.items():
        bad = {s: v for s, v in row["stages"].items() if v["state"] in ("fail", "partial")}
        if bad or row["builder"] == "missing":
            failing[blk] = {"builder": row["builder"], "stages": bad,
                            "examples": {s: _fail_examples(results, blk, s) for s in bad},
                            "follow_up": meta.get(blk, {}).get("follow_up"), "pending": meta.get(blk, {}).get("pending")}
    totals = {s: {k: sum(1 for r in results if r["stages"].get(s, {}).get("status") == k)
                  for k in ("pass", "fail", "error", "not_run", "not_covered")} for s in STAGES}
    secs = sum(r.get("seconds", 0) for r in results)
    (out_dir / "summary.json").write_text(json.dumps({"cases": len(results), "totals": totals, "blocks": summ,
                                                      "pairs_covered": len(pairs),
                                                      "pairs_total": plan["pairs_total"] if plan else None},
                                                     indent=1, default=_json_default))
    (out_dir / "failing.json").write_text(json.dumps(failing, indent=1))
    with open(out_dir / "results.jsonl", "w", encoding="utf-8") as fh:  # every case, traces stripped
        for r in sorted(results, key=lambda r: r["id"]):
            r = json.loads(json.dumps(r))
            for st in r["stages"].values():
                st.get("checks", {}).pop("trace", None)
            fh.write(json.dumps(r, separators=(",", ":")) + "\n")
    _write_synth_results(results, summ, totals, pairs, plan, secs, failing, Path(out_root))
    _write_coverage(summ, meta, Path(out_root))
    return summ, failing


def _rate(v):
    if v["rate"] is None:
        return MARK[v["state"]]
    return f"{MARK[v['state']]} {100 * v['rate']:.0f}% ({v['n']})"


def _write_synth_results(results, summ, totals, pairs, plan, secs, failing, out_root=ROOT):
    lines = ["# Synthetic test results (ledger #49)", "",
             "Generated by `uv run python engine/synth.py report` from the `synth` workflow (parallel shards).",
             "Zero Tripo credits: every case is composed from the building blocks with known parameters "
             "(`engine/synth.py`, `knowledge/coverage/building_blocks.yaml`).", "",
             f"- Cases: **{len(results)}**"
             + (f" (plan seed {plan['seed']}; {len(pairs)} of {plan['pairs_total']} compatible block pairs exercised)"
                if plan else ""),
             f"- Compute: {secs / 60:.0f} CPU-minutes", "",
             "## Stage totals", "", "| stage | pass | fail | error | not run | not covered |", "|---|---|---|---|---|---|"]
    for s in STAGES:
        t = totals[s]
        lines.append(f"| {s} | {t['pass']} | {t['fail']} | {t['error']} | {t['not_run']} | {t['not_covered']} |")
    lines += ["", "What each stage checks: see the module docstring of `engine/synth.py`. "
              "`not_run`: the module or the recorded readings are not merged yet. `not_covered`: no engine builder.", "",
              "## Per-block accuracy", "", "| block | builder | cases | " + " | ".join(STAGES) + " |",
              "|---|---|---|" + "---|" * len(STAGES)]
    for blk, row in summ.items():
        lines.append(f"| `{blk}` | {row['builder']} | {row['cases']} | "
                     + " | ".join(_rate(row["stages"][s]) for s in STAGES) + " |")
    lines += ["", "Legend: ✅ ≥ 95 % · 🟡 60–95 % · ❌ < 60 % · ⬜ not covered (no builder) · · not run. "
              "(n) = cases the stage ran on.", "", "## Failures by block", ""]
    for blk, f in failing.items():
        if not f["stages"]:
            continue
        lines.append(f"### `{blk}`")
        for s, v in f["stages"].items():
            lines.append(f"- **{s}**: {v['fail'] + v['error']} of {v['n']} failed")
            for e in f["examples"].get(s, []):
                lines.append(f"  - {e}")
        lines.append("")
    worst = sorted(((p, a) for p, a in pairs.items() if a[0] < a[1]), key=lambda x: x[1][0] / x[1][1])[:15]
    if worst:
        lines += ["## Weakest block pairs (build + repair + castability all right)", "",
                  "| pair | ok / cases |", "|---|---|"]
        lines += [f"| `{a}` × `{b}` | {ok}/{n} |" for (a, b), (ok, n) in worst]
    (out_root / "analysis" / "SYNTH_RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_coverage(summ, meta, out_root=ROOT):
    lines = ["# Coverage map: what the engine can and cannot do (ledger #49)", "",
             "One row per construction building block (`knowledge/coverage/building_blocks.yaml`), one column per "
             "engine stage. Measured by the synthetic tests (`engine/synth.py`, `analysis/SYNTH_RESULTS.md`), "
             "not claimed. Regenerated by `uv run python engine/synth.py report`.", "",
             "Builder: **built** = an engine module builds it · **composed** = built from engine primitives inside "
             "`engine/synth.py`, no engine builder yet · **ai_form** = the visible form comes from Tripo, the engine "
             "repairs and merges it · **missing** = nothing builds it.", "",
             "| block | slot | builder | engine module | " + " | ".join(STAGES) + " | issues |",
             "|---|---|---|---|" + "---|" * len(STAGES) + "---|"]
    for blk, row in summ.items():
        m = meta.get(blk, {})
        eng = str(m.get("engine") or "—").replace("|", "/")
        lines.append(f"| `{blk}` | {m.get('slot', '?')} | {row['builder']} | {eng[:70]} | "
                     + " | ".join(MARK[row["stages"][s]["state"]] for s in STAGES) + " | "
                     + " ".join(m.get("issues", [])) + " |")
    lines += ["", "Legend: ✅ passes (≥ 95 % of its cases) · 🟡 partial (60–95 %) · ❌ fails (< 60 %) · ⬜ not covered "
              "(no builder, or never synthesised) · · not run yet (module or recorded readings pending).", "",
              "## Reading the map", "",
              "- The Tripo step itself is not in this matrix: it is tested once per design on the fixed hard benchmark "
              "(`analysis/BENCHMARK_POLICY.md`), through the cache (`engine/tripo_cache.py`).",
              "- `understand` is scored from recorded readings of the synthetic renders (ledger #35); until those exist "
              "it shows `·`. `recommend` runs `engine/recommend.py` on the ground-truth spec.",
              "- `render` uses the judge's preview renderer: `engine/render.py` (Blender Cycles) takes minutes per view, so "
              "it is measured by its own workflow (`analysis/RENDER_RESULTS.md`), not on hundreds of synthetic cases.", ""]
    (out_root / "analysis" / "COVERAGE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def rescore_understand(result_paths: list[str]) -> int:
    """Score the understand stage of finished results against analysis/synth/readings.json (readings are recorded
    after a run, from its renders; only the build is repeated, to get the ground-truth spec)."""
    readings = json.loads(READINGS.read_text(encoding="utf-8")).get("readings", {}) if READINGS.exists() else {}
    meta, n = load_blocks(), 0
    for path in result_paths:
        rows = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
        plan = {case_key(c): c for c in json.loads((ROOT / "analysis" / "synth" / "plan.json").read_text())["cases"]}
        for r in rows:
            if r["key"] not in readings or r["key"] not in plan:
                continue
            c = plan[r["key"]]
            b = build_case(c, meta)
            r["stages"]["understand"] = check_understand(c, b, readings)
            r["block_status"] = _attribute(r, b.covered)
            n += 1
        Path(path).write_text("".join(json.dumps(r, default=_json_default) + "\n" for r in rows), encoding="utf-8")
    return n


def contact_sheet(render_paths: list[str], out: Path, plan_path: Path | None = None, tile: int = 220):
    """One labelled render per building block (the plainest case containing it), so anyone can see what was
    tested. Renders are the preview renderer's until engine/render.py is merged."""
    from PIL import Image, ImageDraw
    by_id = {Path(p).stem: p for p in render_paths}
    plan = json.loads(Path(plan_path or ROOT / "analysis" / "synth" / "plan.json").read_text())
    picks = []
    for blk in plan["blocks"]:
        for c in sorted((c for c in plan["cases"] if blk in c["blocks"] and c["id"] in by_id),
                        key=lambda c: (len(c["blocks"]), c["id"])):
            picks.append((blk, c))
            break
    cols = 6
    rows = math.ceil(len(picks) / cols)
    sheet = Image.new("RGB", (cols * tile, rows * (tile + 30)), "white")
    d = ImageDraw.Draw(sheet)
    for i, (blk, c) in enumerate(picks):
        im = Image.open(by_id[c["id"]]).convert("RGB")
        im = im.crop((0, 0, im.height, im.height)).resize((tile, tile))
        x, y = (i % cols) * tile, (i // cols) * (tile + 30)
        sheet.paste(im, (x, y))
        d.text((x + 4, y + tile + 2), blk, fill="black")
        d.text((x + 4, y + tile + 15), f"{c['id']} ({len(c['blocks'])} blocks)", fill="gray")
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=85)
    return out


# =============================================================================================================
# CLI
# =============================================================================================================

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("plan")
    a.add_argument("--n", type=int, default=320)
    a.add_argument("--seed", type=int, default=49)
    a.add_argument("--out", default=str(ROOT / "analysis" / "synth" / "plan.json"))
    b = sub.add_parser("run")
    b.add_argument("--plan", default=str(ROOT / "analysis" / "synth" / "plan.json"))
    b.add_argument("--shard", type=int, default=0)
    b.add_argument("--shards", type=int, default=1)
    b.add_argument("--out", default="synth_out")
    b.add_argument("--only", default="")
    b.add_argument("--no-renders", action="store_true")
    c = sub.add_parser("report")
    c.add_argument("--results", nargs="+", required=True)
    c.add_argument("--plan", default=str(ROOT / "analysis" / "synth" / "plan.json"))
    e = sub.add_parser("rescore-understand")
    e.add_argument("--results", nargs="+", required=True)
    d = sub.add_parser("sheet")
    d.add_argument("--renders", nargs="+", required=True)
    d.add_argument("--out", default=str(ROOT / "analysis" / "synth" / "contact_sheet.jpg"))
    a = ap.parse_args(argv)
    if a.cmd == "rescore-understand":
        print(rescore_understand(sorted({p for pat in a.results for p in glob.glob(pat)})), "cases re-scored")
        return
    if a.cmd == "sheet":
        paths = sorted({p for pat in a.renders for p in glob.glob(pat)})
        print(contact_sheet(paths, Path(a.out)))
        return
    if a.cmd == "plan":
        plan = make_plan(a.n, a.seed)
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(plan, indent=1))
        print(f"{plan['n']} cases, {len(plan['blocks'])} blocks, {plan['pairs_total']} block pairs → {a.out}")
    elif a.cmd == "run":
        plan = json.loads(Path(a.plan).read_text())
        only = set(filter(None, a.only.split(",")))
        print(run(plan, a.shard, a.shards, Path(a.out), only, renders=not a.no_renders))
    else:
        paths = sorted({p for pat in a.results for p in glob.glob(pat)})
        summ, failing = report(paths, Path(a.plan))
        print(f"{len(summ)} blocks; failing or missing: {', '.join(failing) or 'none'}")


if __name__ == "__main__":
    main()
