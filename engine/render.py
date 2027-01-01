"""Photoreal catalogue renders of the actual cast mesh (PLAN Phase 3b).

The customer approves these images before the production files are released, so they are made from the same
metal mesh that goes into the STL, plus the gem solids from the 3DM Stones layer (`engine/seats.py`
`stone_solids`, or `export.Stone` placements). Quality is judged by `judge.judge_render_quality`, which is
calibrated on the designers' own studio renders (analysis/JUDGE_CALIBRATION.md §4).

Split in two:
- this module (plain Python, no Blender): posing, gem facet meshes, materials, the camera and light math,
  the scene config, running Blender, and judging the output. `engine/test_render.py` checks it offline.
- `render/scene.py`: the Blender (Cycles) side. It reads the JSON config written here and only builds
  and renders what it says.

Blender comes from the official `bpy` wheel on PyPI (5.1.2, cp313 manylinux_2_28), installed into its own
virtualenv (`render/requirements.txt`), so the engine environment stays light and CI never downloads 400 MB.
A Blender binary works too: set `BLENDER=/path/to/blender`. See analysis/RENDER_RESULTS.md for why.

    uv run python engine/render.py ring.stl --metal gold_rose --preset final --out renders/ring
    uv run python engine/render.py job.3dm --metal platinum --views hero,top --turntable 24
"""
from __future__ import annotations

import argparse
import functools
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judge as J  # noqa: E402
import render_judge as RJ  # noqa: E402
import export  # noqa: E402
from export import Stone, _frame  # noqa: E402
from render_gems import cut_mesh  # noqa: E402
from render_normals import corner_normals  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "render"))
import library as LIB  # noqa: E402
SCENE_SCRIPT = ROOT / "render" / "scene.py"

# ---------------------------------------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------------------------------------

# Metal F0 colours (linear sRGB, normal-incidence reflectance) and F82 edge tints. Pure-metal values are the
# measured ones published in the CC0 database physicallybased.info and in Hoffman, "Physics and Math of
# Shading" (SIGGRAPH 2015 course): gold (1.00, 0.77, 0.34), silver (0.97, 0.96, 0.92), copper (0.95, 0.64,
# 0.54), platinum (0.67, 0.64, 0.59), rhodium (0.78, 0.78, 0.76). Alloys are mixed by mass fraction
# (18k yellow 75 Au/12.5 Ag/12.5 Cu, 18k rose 75 Au/22 Cu/3 Ag) and white gold is rhodium plated, as sold.
# Roughness 0.05–0.08 is a mirror polish with the slight bloom of a buffed surface.
METALS = {
    # yellow gold (#162, render_judge exit rounds 1-2): the old cream (0.94, 0.81, 0.57) read khaki/beige on smooth
    # polished forms, where one bounce shows the base colour as it is. The 18k alloy's own F0 mix (0.99, 0.78, 0.44,
    # alloy_f0 below) fixed those, but deep texture compounds its low green/red over several bounces and the mermaid
    # turned peach-pink. Between the two: the alloy's saturation (blue/red 0.46) with green/red 0.835
    # roughness 0.04 (was 0.07): crisper highlight edges, so smooth sculpture keeps the calibrated sharpness (panther
    # hero 0.123 -> 0.130 on white; floor 0.1287, exit round 3). At 0.03 the textured dragon's inner shank mirrors
    # its own contact shadow on the table as crushed black (clip_low 0.006-0.011 > 0.0058, round 4)
    # colour depth (exit round 5): a warm, darker studio (world tint, white 0.2, power 0.22) did not fix the smooth
    # panther flank and pushed the pendant under the luma floor and the earring to cream (2/5). The measured cause:
    # a smooth surface shows ONE bounce of `color`, display saturation ~0.28 (olive/khaki, cream), while textured
    # pieces compound bounces to ~0.55 (catalogue). Development now adds the missing bounces (`deepen_sat`,
    # see `deepen`); the studio is back at the round-4 setting (4/5)
    # sharpen up to 0.6 (exit round 7): the smooth panther's top view missed the on-white sharpness floor on the
    # published PNG (0.125 < 0.1287); output sharpening, metered per view, lifts the soft views (see `sharpen_meter`)
    # keep_hue (exit rounds 7-9): the smooth panther flank's mid-tones still read olive/khaki at the right saturation,
    # because they sit at hue 45.5 deg, greener than the alloy F0's own 41.5; development pulls them to 42 (`keep_hue`)
    "gold_yellow": {"label": "yellow gold (14k–18k)", "color": (0.97, 0.81, 0.45), "tint": (1.0, 0.85, 0.49),
                    "roughness": 0.04, "exposure": -0.6, "light_size": 0.4, "light_power": 0.4,
                    "world": {"white": 0.4}, "deepen_sat": 0.48, "sharpen": 0.6,
                    "keep_hue": 42.0, "catalogue_tone": (40.0, 0.40)},
    "gold_rose": {"label": "18k rose gold", "color": (0.95, 0.62, 0.53), "tint": (1.0, 0.80, 0.70),
                  "roughness": 0.07, "exposure": 0.0,
                  # the mass-fraction n,k mix (alloy_nk) leaves 18k rose nearly as yellow as 18k yellow (F0 hue 36.6
                  # against 41 deg: real alloys' constants do not mix linearly); catalogue rose reads ~19 deg (H2)
                  "catalogue_tone": (20.0, 0.38)},
    # white gold sharpen + lift (#241): the plain polished D band of the rebuilt fivestone bar ring (a clean CAD
    # band, nothing but smooth metal) missed the on-white sharpness floor on 7/8 final views (0.08-0.12 < 0.1287)
    # and mirrored the dark studio as pure black in the crease behind the bar (clip_low 0.006 > 0.0058), so no
    # hero view was catalogue and the alternate angles were never shot. Metered sharpening and a shadow toe
    # (`lift`) fix both: the toe took clip_low to 0, but at yellow's 0.6 the hero and three-quarter views still
    # sat at 0.126/0.125 on the final job (maxed out); 0.8 reaches 0.134/0.132 (1.0 starts to outline dark
    # reflections, see SHARPEN_SIGMA)
    "gold_white": {"label": "18k white gold (rhodium plated)", "color": (0.78, 0.78, 0.76),
                   "tint": (0.92, 0.92, 0.91), "roughness": 0.06, "exposure": -0.7, "light_size": 0.3,
                   "light_power": 0.2, "world": {"white": 0.75}, "sharpen": 0.8, "lift": (0.03, 0.08)},
    "platinum": {"label": "platinum 950", "color": (0.67, 0.64, 0.59), "tint": (0.86, 0.84, 0.80),
                 "roughness": 0.07, "exposure": -0.45, "light_size": 0.4, "light_power": 0.35,
                 "world": {"white": 0.6}},
    "silver_925": {"label": "silver 925", "color": (0.96, 0.95, 0.92), "tint": (0.99, 0.98, 0.96),
                   "roughness": 0.06, "exposure": -1.0, "light_size": 0.3, "light_power": 0.2,
                   "world": {"white": 0.75}},
}
# Karat-aware gold (ledger #38/#40/#42: always gold, 18k/21k/22k, rarely 14k; the customer picks the karat).
# The colour families above are tuned against the judge at 18k; a karat shifts the hue relative to its family's
# 18k reference by the ratio of the alloys' mass-fraction F0 mixes (Au, Ag, Cu values above). So 22k yellow is
# deeper and warmer than 18k, 14k yellow paler and greener, 14k rose redder. Typical casting compositions
# (Au/Ag/Cu wt %, Zn-free; knowledge/expert/gold_production): white gold is rhodium plated as sold, so every
# white karat renders as the plating.
_F0 = {"au": (1.00, 0.77, 0.34), "ag": (0.97, 0.96, 0.92), "cu": (0.95, 0.64, 0.54)}
GOLD_ALLOYS = {
    "yellow": {"22k": (91.6, 5.0, 3.4), "21k": (87.5, 3.75, 8.75), "18k": (75.0, 12.5, 12.5),
               "14k": (58.5, 25.0, 16.5)},
    "rose": {"22k": (91.6, 1.0, 7.4), "21k": (87.5, 1.5, 11.0), "18k": (75.0, 3.0, 22.0),
             "14k": (58.5, 7.0, 34.5)},
}
GOLD_KARATS = ("22k", "21k", "18k", "14k")


def alloy_f0(au: float, ag: float, cu: float) -> np.ndarray:
    w = np.array([au, ag, cu], float)
    w /= w.sum()
    return w @ np.array([_F0["au"], _F0["ag"], _F0["cu"]])


def _karat_gold(colour: str, karat: str) -> dict:
    fam = METALS[f"gold_{colour}"]
    m = {**fam, "family": f"gold_{colour}", "karat": karat}
    if colour in GOLD_ALLOYS:
        ratio = alloy_f0(*GOLD_ALLOYS[colour][karat]) / alloy_f0(*GOLD_ALLOYS[colour]["18k"])
        m["color"] = tuple(round(float(min(1.0, c * r)), 4) for c, r in zip(fam["color"], ratio))
        m["tint"] = tuple(round(float(min(1.0, c * r)), 4) for c, r in zip(fam["tint"], ratio))
        m["label"] = f"{karat} {colour} gold"
    else:
        m["label"] = f"{karat} white gold (rhodium plated)"
    return m


for _c in ("yellow", "rose", "white"):
    for _k in GOLD_KARATS:
        METALS[f"gold_{_k}_{_c}"] = _karat_gold(_c, _k)

# Physically based metal (#194, ledger #53: "physically correct gold, complex IOR per karat"). Complex refractive
# index n + ik of the pure metals at the three colour channels (~650 / 550 / 450 nm): gold, silver and copper from
# Johnson & Christy, "Optical constants of the noble metals", Phys. Rev. B 6, 4370 (1972); rhodium from Weaver et
# al., Physics Data 18-1 (1981). An alloy is mixed by mass fraction (the same casting compositions as GOLD_ALLOYS),
# which gives normal-incidence reflectances of 18k yellow (0.946, 0.789, 0.462), 22k (0.943, 0.791, 0.420),
# 14k (0.950, 0.808, 0.522) and 18k rose (0.943, 0.747, 0.440): 22k deeper and warmer, 14k paler, rose pinker.
# Cycles renders it with the Metallic BSDF's physical-conductor Fresnel, so the edge colour and the fall-off at
# grazing angles come from the measured constants rather than from a tinted base colour. White gold is rhodium
# plated, as sold.
NK = {"au": ((0.166, 0.430, 1.400), (3.150, 2.455, 1.880)), "ag": ((0.140, 0.120, 0.130), (4.150, 3.340, 2.600)),
      "cu": ((0.214, 1.020, 1.240), (3.670, 2.580, 2.400)), "rh": ((2.200, 1.900, 1.600), (5.400, 4.900, 4.400)),
      "pt": ((2.370, 2.060, 1.830), (4.260, 3.720, 3.180))}


def alloy_nk(au: float, ag: float, cu: float) -> tuple[tuple, tuple]:
    """(n, k) per colour channel of a gold alloy, mixed by mass fraction."""
    w = np.array([au, ag, cu], float)
    w /= w.sum()
    n = w @ np.array([NK[m][0] for m in ("au", "ag", "cu")])
    k = w @ np.array([NK[m][1] for m in ("au", "ag", "cu")])
    return tuple(round(float(x), 4) for x in n), tuple(round(float(x), 4) for x in k)


def conductor_f0(n, k) -> np.ndarray:
    n, k = np.asarray(n, float), np.asarray(k, float)
    return ((n - 1) ** 2 + k ** 2) / ((n + 1) ** 2 + k ** 2)


POLISH_ROUGHNESS = 0.035  # mirror polish (ledger #54: no curvature noise on plain metal)
for _k in GOLD_KARATS:
    for _c in ("yellow", "rose"):
        METALS[f"gold_{_k}_{_c}"]["nk"] = alloy_nk(*GOLD_ALLOYS[_c][_k])
    METALS[f"gold_{_k}_white"]["nk"] = NK["rh"]
METALS["gold_yellow"]["nk"] = alloy_nk(*GOLD_ALLOYS["yellow"]["18k"])
METALS["gold_rose"]["nk"] = alloy_nk(*GOLD_ALLOYS["rose"]["18k"])
METALS["gold_white"]["nk"] = NK["rh"]
METALS["platinum"]["nk"] = NK["pt"]
METALS["silver_925"]["nk"] = NK["ag"]

# export.py alloy keys and job.py colours → render metals
METAL_ALIASES = {"gold_24k": "gold_22k_yellow", "gold_10k": "gold_14k_yellow", "yellow": "gold_yellow",
                 "rose": "gold_rose", "white": "gold_white", "platinum_950": "platinum", "silver": "silver_925",
                 **{f"gold_{k}_white_{a}": f"gold_{k}_white" for k in GOLD_KARATS for a in ("pd", "ni")}}

# Judge calibration limit (analysis/JUDGE_CALIBRATION.md §4): the 18 designer studio renders that define
# "catalogue" are all rose gold, so the `saturation` range (0.094–0.289) is rose gold's. Each metal keeps the side
# of it that still means something and drops the side rose gold cannot calibrate:
# - neutral metals (white gold, platinum, silver) are correctly near 0: the floor ("metal colour present") is
#   dropped, the ceiling (no colour cast) is kept;
# - yellow gold is more saturated than rose by nature (deepest in textured, interreflecting surfaces): the floor
#   is kept, the ceiling is dropped.
# Every report also carries the strict verdict on the unmodified ranges.
NEUTRAL_METALS = {"gold_white", "platinum", "silver_925"}


def metal_family(metal: str) -> str:
    """The tuned colour family of a metal: gold_22k_yellow → gold_yellow."""
    k = metal_key(metal)
    return METALS[k].get("family", k)


def judge_ranges(metal: str) -> tuple[dict, list]:
    """The judge's calibrated ranges for this metal, and which bounds were dropped (see above)."""
    ranges = dict(J.RENDER_RANGES)
    lo, hi = ranges["saturation"]
    k = metal_family(metal)
    if k in NEUTRAL_METALS:
        ranges["saturation"] = (0.0, hi)
        return ranges, ["saturation floor"]
    if k == "gold_yellow":
        ranges["saturation"] = (lo, 1.0)
        return ranges, ["saturation ceiling"]
    return ranges, []


def metal_key(metal: str, karat: str | int | None = None) -> str:
    """Render metal key. `karat` (18, "21k", …) with a bare colour or family gives the karat alloy."""
    k = METAL_ALIASES.get(metal, metal)
    if karat is not None and k in ("gold_yellow", "gold_rose", "gold_white"):
        k = f"gold_{int(str(karat).lower().rstrip('k'))}k_{k.split('_')[1]}"
    if k not in METALS:
        raise ValueError(f"unknown metal {metal!r}; one of {sorted(METALS)} or {sorted(METAL_ALIASES)}")
    return k


def gem_key(material: str) -> str:
    """Render gem key: render/library.py's stone types (aliases resolved). An unknown stone is an error."""
    return LIB.gem_key(material)


# ---------------------------------------------------------------------------------------------------------
# Presets and views
# ---------------------------------------------------------------------------------------------------------

PRESETS = {
    # fast look-dev and approval drafts
    "preview": {"size": 1024, "samples": 48, "adaptive_threshold": 0.03, "max_bounces": 16, "glossy": 8,
                "transmission": 8, "denoise": True},
    # what the verdict is taken from (engine/render_schedule.py): a draft's size, never a deliverable
    "check": {"size": 1024, "samples": 48, "adaptive_threshold": 0.03, "clamp_indirect": 8.0, "max_bounces": 16,
              "glossy": 8, "transmission": 8, "denoise": True},
    # the catalogue hero (#194: 3000 px or more, the piece ~3300 px across): 4000 px on the long side with
    # OpenImageDenoise on albedo and normal passes. 16 samples (RJ-01): against 32 at this size the denoised pictures
    # differ by 0.7/255 on average with the same brightness on stones and gold, for 55 % of the time. (16 darkened the
    # stones of a 1536 px picture, so the smaller presets keep theirs.)
    # sweep_px: the paper behind it, drawn finer than the other views' (render/scene.py SWEEP_PX)
    "final": {"size": 4000, "sweep_px": 768, "samples": 16, "adaptive_threshold": 0.05, "clamp_indirect": 8.0, "max_bounces": 16, "glossy": 8,
              "transmission": 16, "denoise": True},
    # the other catalogue views: FOUNDER_INSTRUCTIONS row 53 wants every customer picture 3000 px or more
    "catalogue": {"size": 3000, "samples": 16, "adaptive_threshold": 0.05, "clamp_indirect": 8.0, "max_bounces": 16,
                  "glossy": 8, "transmission": 16, "denoise": True},
    # the gold-v1 deliverable (#162): 2048 px
    "final_2k": {"size": 2048, "samples": 128, "adaptive_threshold": 0.015, "max_bounces": 16, "glossy": 8,
                 "transmission": 16, "denoise": True},
}

# Fixed catalogue angles: (azimuth, elevation) in degrees. Azimuth 0 = camera in front (-Y) looking +Y,
# positive azimuth swings to the right (+X); elevation is above the floor. Rings stand on the shank with the
# finger axis along Y, so "front" looks through the ring; "side" and "profile" are turned 70-75° towards the
# finger axis (head height, gallery: an exact 90° side view of a thin band is a sliver); "top" looks down on the
# stones from 70°, so the band still reads as a ring.
VIEWS = {
    "ring": {"hero": (35, 22), "front": (0, 10), "three_quarter_left": (-35, 22), "side": (70, 15),
             "profile": (75, 5), "top": (0, 70), "back_three_quarter": (145, 28), "low_hero": (25, 6)},
    # bracelets lie flat, as the designers photograph them; low angles would show only the edge
    "bracelet": {"hero": (20, 38), "front": (0, 30), "three_quarter_left": (-30, 38), "side": (90, 32),
                 "high": (10, 60), "top": (0, 90), "back_three_quarter": (160, 40)},
    # pendants and earrings stand facing the camera (bail up). No straight-down "top": on an upright piece it
    # shows only the top edge (sharpness 0.05-0.07 against the judge's 0.129 floor on the 12#10010P pendant and
    # a drop earring); a low hero (20, -12) shows the face and its relief instead (0.15-0.17, catalogue).
    "pendant": {"front": (0, 4), "hero": (25, 12), "three_quarter_left": (-25, 12), "side": (75, 8),
                "high": (0, 35), "low_hero": (20, -12), "back": (180, 4)},
}
VIEWS["earring"] = VIEWS["pendant"]
# a brooch (or pin) faces the camera as worn; its pin and catch are part of what is sold, so two views show the back
# Slants are shallow: a broad polished face turned 25 degrees mirrors the dark panel and renders 70 % dark.
VIEWS["brooch"] = {"front": (0, 4), "hero": (10, 8), "three_quarter_left": (-10, 8), "side": (75, 8),
                   "high": (0, 20), "low_hero": (12, -10), "back": (180, 4), "back_three_quarter": (150, 10)}
# Alternate angles for render_job: rendered only when the design has too few catalogue views, the way a
# photographer re-shoots an angle that doesn't work (a smooth flank seen edge-on, a blown highlight). Each one is
# still judged; only catalogue views are ever offered.
ALT_VIEWS = {
    "ring": {"three_quarter_high": (40, 38), "three_quarter_left_high": (-40, 38), "back_left": (-145, 28),
             "front_high": (0, 32)},
    "bracelet": {"hero_left": (-20, 50), "back": (180, 38), "low": (30, 22)},
    "pendant": {"three_quarter_high": (35, 25), "three_quarter_left_low": (-25, -10), "back_three_quarter": (150, 10)},
}
ALT_VIEWS["earring"] = ALT_VIEWS["pendant"]
ALT_VIEWS["brooch"] = {"three_quarter_high": (35, 25), "three_quarter_left_low": (-25, -10), "back_left": (-150, 15)}
# from below, for the picture check only (RENDER-07): seats, galleries and drain holes that no catalogue view shows. A
# pendant's is its back
UNDER_VIEWS = {"ring": {"underside": (30, -38)}, "bracelet": {"underside": (30, -45)}, "pendant": {"underside": (155, -20)}}
UNDER_VIEWS["earring"] = UNDER_VIEWS["brooch"] = UNDER_VIEWS["pendant"]
# views that can open the approval page (render_01), in order of preference
HERO_VIEWS = {"ring": ("hero", "low_hero", "three_quarter_left"), "bracelet": ("hero", "three_quarter_left", "front"),
              "pendant": ("front", "hero", "three_quarter_left")}
HERO_VIEWS["earring"] = HERO_VIEWS["brooch"] = HERO_VIEWS["pendant"]
JOB_MIN_VIEWS, JOB_MAX_VIEWS = 6, 8  # web/ENGINE_CONTRACT.md build: 6-8 angles
TURNTABLE_PERCENT = 40  # turntable frames only feed a 640 px GIF
TURNTABLE_ELEVATION = {"ring": 20, "bracelet": 35, "pendant": 8, "earring": 8, "brooch": 8}

# Khronos PBR Neutral keeps the metal's base colour through the highlights (AgX greys rose gold out) and is
# made for product shots; it ships with Blender 4.2+.
VIEW_TRANSFORM = "Khronos PBR Neutral"

FRAMING = {"area": 0.36, "max_side": 0.78, "lens_mm": 100.0, "sensor_mm": 36.0}
REFRAME = {**FRAMING, "area": 0.30, "max_side": 0.70}


# ---------------------------------------------------------------------------------------------------------
# Pose: every piece is put into one render frame (mm, Z up, front = -Y), resting on the floor z = 0
# ---------------------------------------------------------------------------------------------------------

def _surface_points(mesh: trimesh.Trimesh, n: int = 60000) -> np.ndarray:
    """Area-uniform surface samples (vertex density varies wildly between CAD and AI meshes)."""
    return J.sample_surface(mesh, n)[0]


def piece_kind(mesh: trimesh.Trimesh) -> str:
    """ring / bracelet / pendant from geometry: a finger bore of ring size makes a ring; a piece longer than
    45 mm a bracelet; anything else is shown upright like a pendant."""
    bore = J.find_bore(_surface_points(mesh))
    lo, hi = J.RING_ID_RANGE_MM
    if bore is not None and lo <= 2 * bore["radius"] <= hi:
        return "ring"
    return "bracelet" if mesh.extents.max() > 45 else "pendant"


def pose_matrix(mesh: trimesh.Trimesh, kind: str) -> np.ndarray:
    """4x4 transform from the file's coordinates into the render frame.

    - ring: the export convention (finger axis Y, head +Z) is kept as is when the mesh already follows it;
      otherwise the judge's canonical ring frame is used (any AI mesh pose).
    - bracelet: laid flat, thinnest PCA axis up (the designers' STLs already lie flat in XY).
    - pendant / earring: thinnest axis towards the camera, longest axis up (bail on top for the export
      convention, where pendants lie flat with the bail towards +Y).
    - brooch: faces the camera as the file draws it (face +Z, top +Y, pin behind), never turned onto its long side.
    """
    sub = _surface_points(mesh)
    R = np.eye(3)
    if kind == "ring":
        bore = J.find_bore(sub)
        if bore is not None:
            cf = J.canonical_frame(sub, bore)  # rows: x, y = head, z = finger axis
            conventional = abs(cf[2] @ [0, 1, 0]) > 0.95 and cf[1] @ [0, 0, 1] > 0.7
            if not conventional:
                R = np.stack([-cf[0], cf[2], cf[1]])
    else:
        ext = sub.max(0) - sub.min(0)
        flat_xy = ext[2] <= 0.6 * min(ext[0], ext[1])
        if flat_xy:
            # keep the file's own in-plane orientation; long side along X
            R = np.eye(3) if ext[0] >= ext[1] or kind == "brooch" else np.array([[0, 1.0, 0], [-1.0, 0, 0], [0, 0, 1.0]])
        else:
            _, vt = J._pca_frame(sub)
            R = vt.copy()  # x largest, y middle, z thinnest
        if kind in ("pendant", "earring"):
            # stand it up: long axis (x) → up (+Z), thin axis (z) → towards the camera (-Y), middle → -X.
            # For a flat file with the bail towards +Y this puts the bail on top and the face (+Z) to camera.
            R = np.array([[0, -1.0, 0], [0, 0, -1.0], [1.0, 0, 0]]) @ R
        elif kind == "brooch":
            R = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]]) @ R
    if np.linalg.det(R) < 0:
        R[0] *= -1
    q = np.asarray(mesh.vertices, float) @ R.T  # exact bounds: the piece must touch the floor
    lo, hi = q.min(0), q.max(0)
    t = -np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
    M = np.eye(4)
    M[:3, :3], M[:3, 3] = R, t
    return M


# ---------------------------------------------------------------------------------------------------------
# Gem solids for rendering: faceted, so the stones sparkle (the 3DM placement solids are smooth revolves)
# ---------------------------------------------------------------------------------------------------------

UPRIGHT_KINDS = ("pendant", "earring", "brooch")


def frame_pose(mesh: trimesh.Trimesh, kind: str) -> np.ndarray:
    """4x4 transform of a piece that is in the engine/cad frame already: no pose guess. A ring stands and a bracelet lies as
    built; a flat piece is built face +Z, top +Y (cad/necklaces.py, cad/pendant_build.py) and is stood up to face the camera
    (-Y). On the floor (z = 0), or the sweep hides what is under it (H3's band bottom, 2026-10-27)."""
    M = np.eye(4)
    if kind in UPRIGHT_KINDS:
        M[:3, :3] = [[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]]
    q = np.asarray(mesh.vertices, float) @ M[:3, :3].T
    lo, hi = q.min(0), q.max(0)
    M[:3, 3] = -np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
    return M


def stone_render_mesh(stone: Stone) -> trimesh.Trimesh:
    """The render solid of one placed stone, in the stone's own file coordinates. A cabochon is the very body the files
    hold (`export.cabochon_mesh`), so a dome measured off a photo (`extra['dome_mm']`) is drawn at its height."""
    if stone.shape == 'cabochon':
        return export.cabochon_mesh(stone, 96, 24)
    m = cut_mesh(stone.shape, *stone.dims)
    x, y, d = _frame(stone)
    T = np.eye(4)
    T[:3, 0], T[:3, 1], T[:3, 2], T[:3, 3] = x, y, d, np.asarray(stone.position, float)
    return m.apply_transform(T)


def stone_from_solid(solid: trimesh.Trimesh, shape: str | None = None, material: str | None = None) -> Stone:
    """Recover a stone's placement (girdle centre, table normal, size) from a closed gem solid, e.g. one
    from `seats.stone_solids` or the 3DM Stones layer. The table normal is the principal axis whose two
    ends differ: the table end is a flat face, the culet end a single point."""
    meta = getattr(solid, "metadata", {}) or {}
    v = np.asarray(solid.vertices, float)
    c = v.mean(0)
    _, s, vt = np.linalg.svd(v - c, full_matrices=False)
    # the symmetry axis is the principal axis with the most distinct singular value
    gaps = [abs(s[k] - s[(k + 1) % 3]) + abs(s[k] - s[(k + 2) % 3]) for k in range(3)]
    if meta.get("stone_d") or (shape or "round") == "round":
        ax = vt[int(np.argmax(gaps))]
    else:
        ax = vt[2]  # fancy shapes: thinnest axis
    h = (v - c) @ ax
    near_top = np.sum(h > h.max() - 0.02 * np.ptp(h))
    near_bot = np.sum(h < h.min() + 0.02 * np.ptp(h))
    if near_bot > near_top:  # the flat table is at the end with many vertices
        ax, h = -ax, -h
    radial = (v - c) - np.outer(h, ax)
    rr = np.linalg.norm(radial, axis=1)
    widest = rr > rr.max() * 0.985
    zg = float(np.median(h[widest]))
    centre = c + zg * ax
    shape = shape or meta.get("shape") or "round"
    if shape == "round":
        dims = (float(meta.get("stone_d") or 2 * rr.max()),)
        x_axis = None
    else:
        e = [vt[k] for k in range(3) if abs(vt[k] @ ax) < 0.9]
        x_axis = tuple(e[0])
        L = float(np.ptp((v - c) @ e[0]))
        W = float(np.ptp((v - c) @ np.cross(ax, e[0])))
        dims = (L, W)
    return Stone(shape, dims, tuple(centre), tuple(ax), meta.get("setting", "prong"), x_axis,
                 material or meta.get("material", "diamond"))


def stones_from_manifest(path) -> list[Stone]:
    """Stones from an export `<stem>_manifest.json` (stone_placements)."""
    data = json.loads(Path(path).read_text())
    out = []
    for p in data.get("stone_placements", []):
        size = p["size_mm"][:1] if p["shape"] == "round" else p["size_mm"]
        out.append(Stone(p["shape"], tuple(size), tuple(p["position"]), tuple(p["direction"]),
                         p.get("setting", "prong"), p.get("x_axis"), p.get("material", "diamond")))
    return out


def load_3dm(path) -> tuple[trimesh.Trimesh, list[Stone]]:
    """Metal mesh (layer Metal) and stones (layer Stones) from an export.py 3DM. Stone placements are read
    from the object geometry (Brep control points or mesh vertices) plus the user text shape/size/material."""
    import rhino3dm

    model = rhino3dm.File3dm.Read(str(path))
    layers = {i: lay.FullPath for i, lay in enumerate(model.Layers)}
    metal, stones = [], []
    for obj in model.Objects:
        layer = layers.get(obj.Attributes.LayerIndex, "")
        g = obj.Geometry
        if layer == "Metal" and isinstance(g, rhino3dm.Mesh):
            metal.append(_rhino_mesh_to_trimesh(g))
        elif layer == "Stones":
            ut = dict(obj.Attributes.GetUserStrings())
            shape = ut.get("shape", "round")
            if isinstance(g, rhino3dm.Mesh):
                st = stone_from_solid(_rhino_mesh_to_trimesh(g), shape, ut.get("material"))
            else:  # round Brep: sample the revolved surface
                pts = _brep_points(g)
                st = stone_from_solid(trimesh.Trimesh(pts, process=False), "round", ut.get("material"))
            size = ut.get("size_mm")
            if size:
                dims = tuple(float(s) for s in size.lower().split("x"))
                st = Stone(st.shape, dims if st.shape != "round" else dims[:1], st.position, st.direction,
                           ut.get("setting", st.setting), st.x_axis, st.material)
            stones.append(st)
    if not metal:
        raise ValueError(f"{path}: no mesh on layer Metal")
    return trimesh.util.concatenate(metal), stones


def _rhino_mesh_to_trimesh(g) -> trimesh.Trimesh:
    v = np.array([[p.X, p.Y, p.Z] for p in g.Vertices])
    f = []
    for i in range(len(g.Faces)):
        a, b, c, d = g.Faces[i]
        f.append((a, b, c))
        if c != d:
            f.append((a, c, d))
    return trimesh.Trimesh(v, np.array(f), process=False)


def _brep_points(brep, n: int = 24) -> np.ndarray:
    pts = []
    for face in brep.Faces:
        srf = face.UnderlyingSurface()
        u0, u1 = srf.Domain(0).T0, srf.Domain(0).T1
        w0, w1 = srf.Domain(1).T0, srf.Domain(1).T1
        for u in np.linspace(u0, u1, n):
            for w in np.linspace(w0, w1, n):
                p = srf.PointAt(u, w)
                pts.append((p.X, p.Y, p.Z))
    return np.unique(np.round(np.array(pts), 6), axis=0)


# ---------------------------------------------------------------------------------------------------------
# Cameras and lights
# ---------------------------------------------------------------------------------------------------------

def view_dir(az_deg: float, el_deg: float) -> np.ndarray:
    """Unit vector from the target towards the camera."""
    az, el = math.radians(az_deg), math.radians(el_deg)
    return np.array([math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)])


def look_rotation(az_deg: float, el_deg: float) -> np.ndarray:
    """Camera-to-world rotation (columns = camera right, up, back) in Blender's convention: the camera looks
    down its local -Z with +Y up. Image up is world +Z, or for a top-down view the far side of the piece."""
    back = view_dir(az_deg, el_deg)
    fwd = -back
    az = math.radians(az_deg)
    up = np.array([0, 0, 1.0]) if abs(el_deg) < 80 else np.array([-math.sin(az), math.cos(az), 0.0])
    right = np.cross(fwd, up)
    right /= np.linalg.norm(right)
    true_up = np.cross(right, fwd)
    return np.stack([right, true_up, back], 1)


def project(points: np.ndarray, eye: np.ndarray, R: np.ndarray, lens_mm: float, sensor_mm: float) -> np.ndarray:
    """Points → image coordinates as a fraction of the (square) frame width, centre 0, +v up."""
    q = (points - eye) @ R
    depth = -q[:, 2]
    if np.any(depth <= 1e-9):
        raise ValueError("point behind the camera")
    k = lens_mm / sensor_mm
    return np.c_[q[:, 0] / depth * k, q[:, 1] / depth * k]


@dataclass
class Camera:
    name: str
    az: float
    el: float
    location: np.ndarray
    rotation: np.ndarray  # 3x3 camera-to-world
    lens_mm: float
    sensor_mm: float
    shift: tuple  # Blender shift_x, shift_y (fraction of the frame width)
    distance: float
    target: np.ndarray
    bbox: tuple = ()  # projected (umin, umax, vmin, vmax) before the shift
    aspect: float = 1.0  # frame width / height; the sensor spans the long side

    def to_json(self) -> dict:
        return {"name": self.name, "az": self.az, "el": self.el, "location": self.location.tolist(),
                "rotation": self.rotation.tolist(), "lens_mm": self.lens_mm, "sensor_mm": self.sensor_mm,
                "shift": list(self.shift), "distance": self.distance, "aspect": self.aspect}


def frame_camera(points: np.ndarray, name: str, az: float, el: float, framing: dict = FRAMING,
                 distance: float | None = None, center: bool = True) -> Camera:
    """Place a camera on the (az, el) ray through the bounding-box centre at the distance where the projected
    bounding box covers `framing['area']` of the frame (no side above `max_side`), then centre the piece with
    lens shift. These are the judge's `fill` and `center_offset` criteria, met by construction."""
    lens, sensor = framing["lens_mm"], framing["sensor_mm"]
    target = (points.min(0) + points.max(0)) / 2
    R = look_rotation(az, el)
    back = R[:, 2]
    radius = float(np.linalg.norm(points - target, axis=1).max())

    def extent(dist):
        uv = project(points, target + dist * back, R, lens, sensor)
        return uv[:, 0].min(), uv[:, 0].max(), uv[:, 1].min(), uv[:, 1].max()

    def too_close(dist):
        u0, u1, v0, v1 = extent(dist)
        w, h = u1 - u0, v1 - v0
        return w * h > framing["area"] or max(w, h) > framing["max_side"]

    if distance is None:
        lo, hi = radius * 1.05, radius * 1000
        for _ in range(60):
            mid = math.sqrt(lo * hi)
            lo, hi = (mid, hi) if too_close(mid) else (lo, mid)
        distance = hi
    u0, u1, v0, v1 = extent(distance)
    shift = ((u0 + u1) / 2, (v0 + v1) / 2) if center else (0.0, 0.0)
    return Camera(name, az, el, target + distance * back, R, lens, sensor, tuple(float(s) for s in shift),
                  float(distance), target, (u0, u1, v0, v1))


# Catalogue framing (#194, founder: "as if it's very small resolution"; renders-gold-v1's mermaid covered 19 % of
# its square frame): the frame takes the piece's own proportions (within ASPECT_RANGE) and the piece's projected box
# fills FILL of it on its tighter side, so a 4000 px render puts ~3300 px across the piece.
FILL = 0.84
# from a 1:3 portrait to a 3:1 banner: a bracelet section (54 x 18 mm) in a near-square frame filled 23-36 % of it
# (#194 run 2), a ring's side view 42-59 %; the long side stays the preset's size
ASPECT_RANGE = (1 / 3, 3.0)


def fit_camera(points: np.ndarray, name: str, az: float, el: float, fill: float = FILL,
               aspect_range=ASPECT_RANGE, lens_mm: float = FRAMING["lens_mm"],
               sensor_mm: float = FRAMING["sensor_mm"]) -> Camera:
    """A camera on the (az, el) ray whose frame has the piece's aspect (clamped) and in which the piece's projected
    box fills `fill` of the frame on its tighter side, centred by lens shift. Projected coordinates are fractions of
    the frame's long side (Blender sensor fit AUTO)."""
    target = (points.min(0) + points.max(0)) / 2
    R = look_rotation(az, el)
    back = R[:, 2]
    radius = float(np.linalg.norm(points - target, axis=1).max())

    def extent(dist):
        uv = project(points, target + dist * back, R, lens_mm, sensor_mm)
        return uv[:, 0].min(), uv[:, 0].max(), uv[:, 1].min(), uv[:, 1].max()

    u0, u1, v0, v1 = extent(radius * 20)
    aspect = float(np.clip((u1 - u0) / max(v1 - v0, 1e-9), *aspect_range))
    span = (1.0, 1.0 / aspect) if aspect >= 1 else (aspect, 1.0)

    def ratio(dist):
        u0, u1, v0, v1 = extent(dist)
        return max((u1 - u0) / span[0], (v1 - v0) / span[1])

    lo, hi = radius * 1.05, radius * 1000
    for _ in range(60):
        mid = math.sqrt(lo * hi)
        lo, hi = (mid, hi) if ratio(mid) > fill else (lo, mid)
    u0, u1, v0, v1 = extent(hi)
    return Camera(name, az, el, target + hi * back, R, lens_mm, sensor_mm, ((u0 + u1) / 2, (v0 + v1) / 2), float(hi),
                  target, (u0, u1, v0, v1), aspect)


def resolution(long_side: int, aspect: float) -> tuple[int, int]:
    return (long_side, int(round(long_side / aspect))) if aspect >= 1 else (int(round(long_side * aspect)), long_side)


# Depth of field (ledger #53: "sharp focus with a very slight depth of field"). Focus on the piece's centre; the
# f-number is set so the nearest and farthest points of the piece blur by DOF_BLUR_PX on the render. Blender reads
# scene units as metres, so the f-number is the one that gives that blur in these units (a macro lens at f/32-f/45
# in the real millimetre scene).
DOF_BLUR_PX = 1.6


def dof_for(cam: Camera, points: np.ndarray, long_side_px: int, blur_px: float = DOF_BLUR_PX) -> dict:
    d = float(np.linalg.norm(cam.location - cam.target))
    depth = (points - cam.location) @ (-cam.rotation[:, 2])
    delta = float(max(d - depth.min(), depth.max() - d))
    f = cam.lens_mm / 1000.0  # Blender: lens mm → metres = scene units
    c = blur_px * cam.sensor_mm / long_side_px / 1000.0
    fstop = f * f * delta / (c * d * max(d - f, 1e-6))
    return {"focus": d, "fstop": float(max(fstop, 0.01))}


# Studio rig in the camera's frame (x right, y up, z towards the camera), in units of the camera distance.
# A large overhead softbox and two side strips give the long white reflections on polished metal; a low front
# card fills the inside of the shank. The lights turn with the camera so every view is lit the same way.
LIGHT_RIG = [
    {"name": "key", "pos": (-0.55, 0.75, 0.55), "size": (0.9, 0.6), "power": 1.0},
    {"name": "strip_right", "pos": (0.85, 0.25, 0.20), "size": (0.25, 1.0), "power": 0.6},
    {"name": "strip_left", "pos": (-0.85, 0.10, -0.10), "size": (0.25, 1.0), "power": 0.45},
    {"name": "top", "pos": (0.0, 1.0, -0.25), "size": (1.0, 1.0), "power": 0.8},
    {"name": "front_fill", "pos": (0.0, 0.15, 1.0), "size": (1.4, 0.9), "power": 0.6},
    # black cards (flags): seen only in reflections and through the gems, never by the camera or in shadows.
    # They draw the dark bands that make polished metal and diamonds read as polished. Wide and soft-edged
    # (`soft`: fade over that fraction of the half-size, per axis): a hard card edge mirrored by a tessellated
    # band showed the facets as a jagged dark mark (#162).
    # The side flags keep a near-hard edge: fully soft ones lowered the strongest gradients on smooth sculpture
    # under the judge's sharpness floor (panther hero 0.121 < 0.1287, exit round 3)
    {"name": "card_left", "pos": (-0.45, 0.05, 0.85), "size": (0.25, 1.4), "card": True, "soft": (0.15, 0.1)},
    {"name": "card_right", "pos": (0.40, 0.10, 0.90), "size": (0.15, 1.4), "card": True, "soft": (0.15, 0.1)},
    # the low card is a mid grey: large flat faces turned slightly down towards the camera mirror it whole, and at
    # the dark level they rendered as black slabs (the pendant's bit end-faces, #162)
    {"name": "card_low", "pos": (0.0, -0.45, 0.80), "size": (1.6, 0.2), "card": True, "soft": (0.2, 0.6),
     "level": 0.15},
    # bright card around the camera: a flat face turned to the camera mirrors the space behind it, which was the
    # dark side of the studio (the pendant's bit end-faces rendered near-black, #162)
    {"name": "card_camera", "pos": (0.0, 0.0, 1.15), "size": (0.7, 0.7), "card": True, "soft": (0.6, 0.6),
     "level": 0.9},
]
WORLD = {"strength": 1.0, "white": 0.3}
CARD_LEVEL = 0.02  # dark card radiance: dark grey, not black, so a large flat face mirroring a card is not crushed
WORLD_REF_VIEW = (0.0, 22.0)  # the HDRI is seen from every camera as from this view: the lighting turns with it


def world_rotation(cam_rotation: np.ndarray, ref=WORLD_REF_VIEW) -> np.ndarray:
    """Rotation applied to the world lookup vector (Blender Mapping node, type Point) so the environment
    sits around each camera exactly as around the reference view: world → camera → reference frame."""
    return look_rotation(*ref) @ cam_rotation.T
# A broad flat polished face mirrors one patch of the tent, and where that patch is a black flag the picture shows a dark
# brown plate (.72 of a pendant's metal). The photographer then moves a white card into the mirror: the tent is turned
# round that view until the face shows a lit gradient. A piece without such a face is lit as before.
FACE_SHARE = .30        # of the metal's area in the picture, to call it the face of the view
FACE_DARK = .5          # of the sweep's white: a mirror direction darker than this draws the face dark
FACE_GRADIENT = .10     # (p95 - p5) / p95 of the levels across the face: less is one flat colour
FACE_GRADIENT_SET = .50 # what a turned tent must give: the picture's own spread is well under the levels'
FACE_LEVELS = (.6, 2.5)  # the median the turned tent must give: lit, not burnt out
TURNS = sorted(((yaw, pitch) for yaw in range(-70, 71, 5) for pitch in range(-45, 46, 5)),
               key=lambda t: (abs(t[0]) + abs(t[1]), abs(t[1]), t))


@functools.cache
def _tent_level() -> np.ndarray:
    return LIB.tent_envmap(MATRIX_STUDIO, 720)[..., 0] / LIB.SWEEP_WHITE


def _flat_face(metal: trimesh.Trimesh, cam: "Camera"):
    """(points spread evenly over it, normal) of the broad flat face this camera sees, or None."""
    n, centre, area = metal.face_normals, metal.triangles_center, metal.area_faces
    seen = np.clip(np.einsum("ij,ij->i", n, cam.location - centre) / np.linalg.norm(cam.location - centre, axis=1), 0, None)
    shown = area * seen
    keys, of = np.unique(np.round(n, 2), axis=0, return_inverse=True)
    sums = np.bincount(of.ravel(), shown, len(keys))
    best = int(np.argmax(sums))
    if shown.sum() <= 0 or sums[best] / shown.sum() < FACE_SHARE:
        return None
    on = of.ravel() == best
    rng = np.random.default_rng(0)
    pick = rng.choice(np.nonzero(on)[0], 2000, p=area[on] / area[on].sum())
    a, b = rng.random((2, len(pick), 1))
    a, b = np.where(a + b > 1, 1 - a, a), np.where(a + b > 1, 1 - b, b)
    v0, v1, v2 = np.moveaxis(metal.triangles[pick], 1, 0)
    return v0 + a * (v1 - v0) + b * (v2 - v0), n[on][0]


def face_levels(metal: trimesh.Trimesh, cam: "Camera", turn: np.ndarray, face=None) -> np.ndarray:
    """What the flat face of this view mirrors, point by point, with the tent turned by `turn`."""
    points, normal = face or _flat_face(metal, cam)
    view = cam.location - points
    view /= np.linalg.norm(view, axis=1, keepdims=True)
    mirrored = 2 * (view @ normal)[:, None] * normal - view
    d = mirrored @ (turn @ world_rotation(cam.rotation)).T
    env = _tent_level()
    u = (0.5 - np.arctan2(d[:, 1], d[:, 0]) / (2 * np.pi)) % 1
    v = 0.5 + np.arcsin(np.clip(d[:, 2], -1, 1)) / np.pi
    return env[np.minimum((v * env.shape[0]).astype(int), env.shape[0] - 1), (u * env.shape[1]).astype(int) % env.shape[1]]


def _spread(levels: np.ndarray) -> float:
    lo, hi = np.percentile(levels, [5, 95])
    return float((hi - lo) / max(hi, 1e-9))


def tent_turn(metal: trimesh.Trimesh, cam: "Camera") -> np.ndarray:
    """The turn of the tent for this view: none, unless a broad flat face would be drawn dark or as one flat colour."""
    face = _flat_face(metal, cam)
    if face is None:
        return np.eye(3)

    def lit(levels, gradient=FACE_GRADIENT) -> bool:
        return (levels < FACE_DARK).mean() < .02 and _spread(levels) >= gradient
    if lit(face_levels(metal, cam, np.eye(3), face)):
        return np.eye(3)
    for yaw, pitch in TURNS:
        turn = Rotation.from_euler("zx", (yaw, pitch), degrees=True).as_matrix()
        levels = face_levels(metal, cam, turn, face)
        if lit(levels, FACE_GRADIENT_SET) and FACE_LEVELS[0] <= np.median(levels) <= FACE_LEVELS[1]:
            return turn
    return np.eye(3)


LIGHT_POWER = 25.0  # watts per (distance in scene units)^2; 1 unit = 1 mm, so Blender sees metres

# The catalogue studio (#194, ledger #53/#54: "contrasty, sculpted reflections, dark and light bands, not a flat,
# washed, uniformly yellow surface"). How high-jewellery product shots are lit: a dark room, so polished gold mirrors
# deep tones everywhere except where a softbox is; one large overhead softbox, two tall strip boxes at the sides
# for the bright vertical bands that model a shank, a small rim box behind for the edges, and a weak low front fill
# so the inside of the band is not black. The background is not lit at all: the piece is rendered on a transparent
# film and composited onto a seamless light-grey sweep with its soft contact shadow (`catalogue_composite`).
# Positions are in the camera frame (x right, y up, z towards the camera), in camera distances; the rig turns with
# the camera, so every view is lit the same way.
STUDIO = os.environ.get("JOB_RENDER_STUDIO", "matrix")  # "matrix" (#296 library), "catalogue" (#194), "legacy" (#162)
CATALOGUE_RIG = [
    {"name": "key", "pos": (-0.25, 1.0, 0.25), "size": (1.3, 0.9), "power": 1.0},
    {"name": "strip_left", "pos": (-1.0, 0.25, -0.05), "size": (0.22, 1.5), "power": 0.75},
    {"name": "strip_right", "pos": (1.0, 0.35, 0.1), "size": (0.22, 1.5), "power": 0.9},
    {"name": "rim", "pos": (0.25, 0.55, -1.0), "size": (0.9, 0.45), "power": 0.6},
    {"name": "front_fill", "pos": (0.0, -0.15, 1.0), "size": (1.1, 0.35), "power": 0.18},
    # no white card around the lens for the stones (a gem_only card, scene.py add_card, is still supported): the
    # stones mirrored it back as an even grey table (#194, H1); they see the sectored tent of the world instead
]
# gem_white: what rays through a stone see (scene.py gradient_world): white sectors overhead between dark cards
CATALOGUE_WORLD = {"gradient": {"below": 0.02, "horizon": 0.08, "above": 0.40, "gem_white": 1.5, "gem_sectors": 6,
                                "gem_dark": 0.04}}
CATALOGUE_POWER = 30.0


def rig_for(cam: Camera, rig=None, power_scale: float | None = None, size_scale: float = 1.0) -> list[dict]:
    """World placement of each rig light for one camera: location, rotation (pointing at the target) and
    power scaled with distance², so the irradiance on the piece is the same in every view and scale."""
    rig = LIGHT_RIG if rig is None else rig
    power_scale = LIGHT_POWER if power_scale is None else power_scale
    out = []
    for L in rig:
        p = cam.target + cam.distance * (cam.rotation @ np.asarray(L["pos"], float))
        back = p - cam.target
        back /= np.linalg.norm(back)
        up = np.array([0, 0, 1.0]) if abs(back[2]) < 0.95 else cam.rotation[:, 1]
        right = np.cross(up, back)
        right /= np.linalg.norm(right)
        rot = np.stack([right, np.cross(back, right), back], 1)  # light emits along its local -Z
        d = float(np.linalg.norm(p - cam.target))
        if L.get("card"):
            out.append({"name": L["name"], "location": p.tolist(), "rotation": rot.tolist(), "card": True,
                        "size": [s * cam.distance for s in L["size"]], "power": 0.0,
                        "level": L.get("level", CARD_LEVEL), "soft": list(L.get("soft", (0.0, 0.0))),
                        "gem_only": bool(L.get("gem_only", False))})
            continue
        out.append({"name": L["name"], "location": p.tolist(), "rotation": rot.tolist(),
                    "size": [s * size_scale * cam.distance for s in L["size"]],
                    "power": L["power"] * power_scale * d * d, "illuminate_only": bool(L.get("lamp"))})
    return out


# ---------------------------------------------------------------------------------------------------------
# Scene config
# ---------------------------------------------------------------------------------------------------------

def default_hdri() -> str | None:
    """Poly Haven `studio_small_01` (CC0, Greg Zaal), the 1k studio HDRI that ships with Blender as
    datafiles/studiolights/world/studio.exr; found next to the bpy module or the Blender binary."""
    env = os.environ.get("JEWELRY_HDRI")
    if env:
        return env
    for base in _blender_datafile_roots():
        p = base / "studiolights" / "world" / "studio.exr"
        if p.exists():
            return str(p)
    return None


def _blender_datafile_roots():
    import glob
    py = os.environ.get("JEWELRY_BPY_PYTHON")
    cands = []
    if py:
        cands += glob.glob(str(Path(py).resolve().parents[1] / "lib" / "python3*" / "site-packages" / "bpy" / "*" / "datafiles"))
    try:
        import importlib.util
        spec = importlib.util.find_spec("bpy")
        if spec and spec.origin:
            cands += glob.glob(str(Path(spec.origin).parent / "*" / "datafiles"))
    except (ImportError, ValueError):
        pass
    b = os.environ.get("BLENDER") or shutil.which("blender")
    if b:
        cands += glob.glob(str(Path(b).resolve().parent / "*" / "datafiles"))
    return [Path(c) for c in cands]


@dataclass
class RenderJob:
    metal_mesh: trimesh.Trimesh
    stones: list = field(default_factory=list)  # export.Stone
    metal: str = "gold_yellow"
    kind: str | None = None
    preset: str = "final"
    views: list | None = None  # names from VIEWS[kind]; None = all
    turntable: int = 0  # frames; 0 = none
    floor: bool | None = None  # soft contact shadow (None = rings and bracelets)
    name: str = "design"
    exposure: float = 0.0  # stops added after metering (retry ladder: engine/retry.py plan_rerender)
    reframe: bool = False  # frame the piece smaller (retry ladder, for fill / edge_touch / center_offset)
    show_stones: bool = True  # False: the metal-only option, framed and lit exactly as the stones option
    studio: str | None = None  # None = STUDIO
    conventional: bool = False  # the mesh is in the export convention already (a CAD ring, engine/cad FRAME): no
    #                             pose guess (a spiral or an eternity ring has no head for the guess to find)
    inlays: list = field(default_factory=list)  # (inlay_key, fill mesh): laid in after casting, hidden with the stones


def _rig_args(mk: str) -> dict:
    m = METALS[mk]
    return {"power_scale": LIGHT_POWER * m.get("light_power", 1.0), "size_scale": m.get("light_size", 1.0)}


MATRIX_STUDIO = os.environ.get("JOB_RENDER_TENT", LIB.DEFAULT_STUDIO)
MATRIX_POWER = 95.0  # lamp watts per (camera distance in scene units)^2 for the sweep
ENVMAP_WIDTH = 2048
# a photographic CC0 studio under the painted tent (real detail in the reflections); off by default until a
# runner look-dev round sets it (the HDRIs cannot be fetched in the cloud sessions where the tent was tuned)
HDRI_WEIGHT = float(os.environ.get("JEWELRY_HDRI_WEIGHT", "0"))


def studio_hdri() -> str | None:
    """The Poly Haven studio HDRI for the tent's photographic layer: $JEWELRY_STUDIO_HDRI (a file), or the first
    library.HDRIS slug present in $JEWELRY_HDRI_DIR (the render runner downloads them there). None = tent only."""
    f = os.environ.get("JEWELRY_STUDIO_HDRI")
    if f and Path(f).exists():
        return f
    d = os.environ.get("JEWELRY_HDRI_DIR")
    if d:
        for slug in LIB.HDRIS:
            p = Path(d) / f"{slug}_2k.exr"
            if p.exists():
                return str(p)
    return None


MELEE_FIRE = 0.35  # share of the stone's fire that small stones keep
MELEE_MM = 2.5  # stones under this size render as clear stones without dispersion lobes (matrix studio)
MATRIX_FILL = 0.76  # the piece's projected box spans 76 % of the square frame (#296: the piece fills 70-80 %)


def metal_colour(mk: str) -> str:
    fam = METALS[mk].get("family", mk)
    return {"gold_yellow": "yellow", "gold_rose": "rose", "gold_white": "white"}.get(fam, "white")


def cyc_matrix(cam: "Camera", size: float) -> np.ndarray:
    """The sweep's placement for one camera: its wall (local +Y) behind the piece as seen from the camera, its floor
    at z = 0 under the piece's centre; render/scene.py add_cyc builds it in piece-size units already."""
    h = cam.rotation[:, 2].copy()
    h[2] = 0.0
    if np.linalg.norm(h) < 1e-6:
        h = -cam.rotation[:, 1]
        h[2] = 0.0
    h /= np.linalg.norm(h)
    y = -h  # towards the wall
    x = np.cross(y, [0, 0, 1.0])
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 2] = x, y, (0, 0, 1.0)
    M[:3, 3] = (cam.target[0], cam.target[1], 0.0)
    return M


def render_device() -> str:
    """$JEWELRY_CYCLES_DEVICE: "CPU" (the default) or "GPU". Never guessed from the hardware: a GPU costs money, so it
    is used only where someone asked for it, and scene.py stops when it is asked for and missing."""
    d = os.environ.get("JEWELRY_CYCLES_DEVICE", "").strip().upper() or "CPU"
    if d not in ("CPU", "GPU"):
        raise ValueError(f"JEWELRY_CYCLES_DEVICE={d!r}: CPU or GPU")
    return d


def render_threads() -> int:
    """$JEWELRY_RENDER_THREADS: the most CPU threads a render takes; 0 (the default) = every core."""
    return int(os.environ.get("JEWELRY_RENDER_THREADS", "0"))


def gem_config(key: str, size: float) -> dict:
    """The scene.py material of one stone group (`gem_key`, with the "__melee" suffix for small stones) whose stones are
    `size` mm across."""
    g = LIB.gem(key.split("__")[0])
    if "body" in g:
        return {"type": "opaque_gem", **g}
    g["density"] *= LIB.GEM_COLOUR_MM / size
    return {"type": "gem", **g, **({"fire": g["fire"] * MELEE_FIRE} if key.endswith("__melee") else {})}


def inlay_key(info: dict) -> str:
    """The look (bench.finish.material) of one fill from its 3DM record: enamel_<colour>, onyx, mother_of_pearl or a
    stone. engine/inlays.py names the material and the colour apart; a bench fill's material already names both."""
    from bench import finish
    material, colour = str(info.get("material") or ""), str(info.get("colour") or "")
    key = f"enamel_{colour}" if material in ("enamel", "lacquer") else material
    try:
        finish.material(key)
    except (KeyError, ValueError) as e:
        raise ValueError(f"inlay of material {material!r}, colour {colour!r}: no look for it") from e
    return key


def inlay_config(key: str) -> dict:
    """The scene.py material of the fills of one `inlay_key`."""
    from bench import finish
    m = finish.material(key)
    if key.startswith("enamel_") and "Transmission Weight" in m:
        return {"type": "gem", "ior": [m["IOR"]] * 3, "fire": 0.0, "absorb": list(finish.clear_absorb(key[7:])), "density": 1.0}
    if "Transmission Weight" in m:
        return gem_config(LIB.gem_key(key), LIB.GEM_COLOUR_MM)
    return {"type": "opaque_gem", "body": list(m["Base Color"][:3]), "roughness": m["Roughness"], "n": m["IOR"],
            "polarised": True}


def inlays_from_3dm(path) -> list[tuple[str, trimesh.Trimesh, dict]]:
    """The fills on layer Inlays of an export.py 3DM, as export takes them: (name, mesh, {material, colour..})."""
    import rhino3dm

    model = rhino3dm.File3dm.Read(str(path))
    if model is None:
        raise ValueError(f"{path}: not a readable 3DM")
    layers = {i: lay.FullPath for i, lay in enumerate(model.Layers)}
    return [(o.Attributes.Name, _rhino_mesh_to_trimesh(o.Geometry), dict(o.Attributes.GetUserStrings()))
            for o in model.Objects if layers.get(o.Attributes.LayerIndex) == "Inlays"]


def sweep_camera(c: "Camera", size: float) -> dict:
    """What scene.py needs to place the sweep for one camera. A camera under the table's top looks at the paper's
    underside: the whole frame was blank (RENDER-01: the pendant's low views), so there the sweep is not in the picture
    and `develop_matrix` lays the piece on the same white."""
    return {"cyc_matrix": cyc_matrix(c, size).tolist(), "sweep": bool(c.location[2] > 0.0)}


def build_scene(job: RenderJob, work: Path, out_dir: Path) -> dict:
    """Write the meshes (npz) into `work` and return the JSON scene for render/scene.py."""
    kind = job.kind or piece_kind(job.metal_mesh)
    studio = job.studio or STUDIO
    mx = studio == "matrix"  # the #296 library studio: light tent, measured gold, a real sweep
    cat = studio == "catalogue" or mx
    if job.conventional:
        M = frame_pose(job.metal_mesh, kind)
    else:
        M = pose_matrix(job.metal_mesh, kind)
    metal = job.metal_mesh.copy().apply_transform(M)
    work.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    np.savez(work / "metal.npz", V=metal.vertices.astype(np.float32), F=metal.faces.astype(np.int32),
             N=corner_normals(metal.vertices, metal.faces))
    mk = metal_key(job.metal)
    mat = {"type": "metal", **{k: METALS[mk][k] for k in ("color", "tint", "roughness")}}
    if mx:
        g = LIB.gold(METALS[mk].get("karat", "18k"), metal_colour(mk))
        mat = {"type": "metal", "f0": g["f0"], "edge_tint": g["edge_tint"], "roughness": LIB.POLISH_ROUGHNESS,
               "finish": {**LIB.FINISH, "tent_mm": LIB.TENT_MM,
                         "centre": metal.bounds.mean(axis=0).tolist()}}
    elif cat and METALS[mk].get("nk"):
        mat.update(nk=METALS[mk]["nk"], roughness=POLISH_ROUGHNESS)
    objects = [{"name": "metal", "mesh": str(work / "metal.npz"), "material": mat}]
    by_gem: dict[str, list] = {}
    across: dict[str, list] = {}  # each group's stone sizes (mm)
    for s in job.stones:
        # melee (small stones) render with a share of the fire (MELEE_FIRE) when the studio is matrix: at their size it
        # is sampling noise that OIDN leaves as coloured speckle in the seats (#296, mermaid at 100 %); catalogue
        # melee read as white sparkle, the fire stays on the larger stones
        k = gem_key(s.material) + ("__melee" if mx and max(s.dims) < MELEE_MM else "")
        by_gem.setdefault(k, []).append(stone_render_mesh(s).apply_transform(M))
        across.setdefault(k, []).append(max(s.dims))
    allpts = [metal.vertices]
    for g, ms in sorted(by_gem.items()):
        gm = trimesh.util.concatenate(ms)
        allpts.append(gm.vertices)  # framed with the stones in both options: the two sets match view for view
        if not job.show_stones:
            continue
        np.savez(work / f"gem_{g}.npz", V=gm.vertices.astype(np.float32), F=gm.faces.astype(np.int32))
        objects.append({"name": f"gem_{g}", "mesh": str(work / f"gem_{g}.npz"),
                        "material": gem_config(g, float(np.median(across[g])))})
    by_inlay: dict[str, list] = {}
    for key, fill in job.inlays:
        by_inlay.setdefault(key, []).append(fill.copy().apply_transform(M))
    for key, ms in sorted(by_inlay.items()):
        im = trimesh.util.concatenate(ms)
        allpts.append(im.vertices)
        if not job.show_stones:  # the metal alone: its cells empty, as its seats are
            continue
        np.savez(work / f"inlay_{key}.npz", V=im.vertices.astype(np.float32), F=im.faces.astype(np.int32))
        objects.append({"name": f"inlay_{key}", "mesh": str(work / f"inlay_{key}.npz"), "material": inlay_config(key)})
    pts = np.vstack(allpts)
    hull = trimesh.convex.convex_hull(pts[:: max(1, len(pts) // 200000)]).vertices  # framing uses the hull
    views = {**VIEWS[kind], **ALT_VIEWS.get(kind, {}), **UNDER_VIEWS.get(kind, {})}
    names = job.views or list(VIEWS[kind])
    preset = PRESETS[job.preset]
    st = LIB.STUDIOS[MATRIX_STUDIO] if mx else None
    rig = (st.get("cards", []) + [{**l, "lamp": True} for l in st["lamps"]]) if mx else CATALOGUE_RIG if cat else None
    rig_kw = {"power_scale": MATRIX_POWER} if mx else {"power_scale": CATALOGUE_POWER} if cat else _rig_args(mk)
    size = float(np.ptp(pts, 0).max())
    cams = []
    for n in names:
        if n not in views:
            raise ValueError(f"view {n!r} not in {list(views)} for a {kind}")
        if mx:
            c = fit_camera(hull, n, *views[n], fill=MATRIX_FILL * (0.88 if job.reframe else 1.0),
                           aspect_range=(1.0, 1.0))
        elif cat:
            c = fit_camera(hull, n, *views[n], fill=FILL * (0.85 if job.reframe else 1.0))
        else:
            c = frame_camera(hull, n, *views[n], framing=REFRAME if job.reframe else FRAMING)
        cam = {**c.to_json(), "out": str(out_dir / f"{n}.png"), "lights": rig_for(c, rig, **rig_kw),
               "world_rotation": world_rotation(c.rotation).tolist()}
        if cat:
            cam["resolution"] = resolution(preset["size"], c.aspect)
            cam["dof"] = dof_for(c, hull, preset["size"])
        if mx:
            cam["world_rotation"] = (tent_turn(metal, c) @ world_rotation(c.rotation)).tolist()
            cam |= sweep_camera(c, size) | {"mask_out": str(work / "masks" / f"{n}.png")}
        cams.append(cam)
    if job.turntable:
        el = TURNTABLE_ELEVATION[kind]
        tt = [frame_camera(hull, f"turn_{i:03d}", 360 * i / job.turntable, el, center=False)
              for i in range(job.turntable)]
        dist = max(c.distance for c in tt)  # one distance for every frame: the piece must not breathe
        for c in tt:
            c = frame_camera(hull, c.name, c.az, c.el, distance=dist, center=False)
            cams.append({**c.to_json(), "out": str(out_dir / "turntable" / f"{c.name}.png"),
                         "lights": rig_for(c, rig, **rig_kw), "percent": TURNTABLE_PERCENT,
                         "world_rotation": world_rotation(c.rotation).tolist(),
                         **(sweep_camera(c, size) if mx else {})})
    for c in cams:
        c["linear_out"] = str(work / "linear" / f"{c['name']}.npy")
    floor = (job.floor if job.floor is not None else kind in ("ring", "bracelet")) and not mx
    if floor:
        for c in cams:
            c["shadow_out"] = str(work / "shadows" / f"{c['name']}.png")
    if mx:
        np.save(work / "envmap.npy", LIB.tent_envmap(MATRIX_STUDIO, ENVMAP_WIDTH))
        world = {"envmap": str(work / "envmap.npy"), "strength": 1.0,
                 "diffuse_strength": LIB.STUDIOS[MATRIX_STUDIO].get("diffuse_strength", 1.0),
                 "gem_sectors": LIB.STUDIOS[MATRIX_STUDIO].get("gem_sectors", 0),
                 "gem_gain": LIB.STUDIOS[MATRIX_STUDIO].get("gem_gain", 1.0),
                 "gem_dark": LIB.STUDIOS[MATRIX_STUDIO].get("gem_dark", 0.03)}
        hd = studio_hdri() if HDRI_WEIGHT > 0 else None
        if hd:
            world.update(hdri=hd, hdri_weight=HDRI_WEIGHT)
    world = world if mx else dict(CATALOGUE_WORLD) if cat else {"hdri": default_hdri(), **WORLD, **METALS[mk].get("world", {})}
    return {
        "name": job.name, "kind": kind, "metal": mk, "preset": job.preset, "studio": studio,
        "objects": objects,
        "floor": {"z": 0.0, "size": float(np.ptp(pts, 0).max() * 40), **SHADOW} if floor else None,
        "cyc": {k: v for k, v in LIB.CYC.items()} | {k: LIB.CYC[k] * size for k in ("width", "depth", "height",
                                                                                      "radius", "wall")} if mx else None,
        "world": world,
        "render": {**preset, "device": render_device(), "threads": render_threads(), "view_transform": VIEW_TRANSFORM, "look": "None",
                   "exposure": 0.0 if cat else METALS[mk]["exposure"], "seed": 0, "clip_start": 0.05,
                   "clip_end": float(np.ptp(pts, 0).max() * 200)},
        "cameras": cams,
        "pose": M.tolist(),
    }


def silhouette_mask(V: np.ndarray, F: np.ndarray, cam: dict, size) -> np.ndarray:
    """Boolean silhouette (rows top to bottom) of a posed mesh seen by a scene.json camera: every triangle projected
    with the camera's lens and shift and filled. `size`: the square side, or (height, width) of the image. Not
    occlusion-aware, which is what the gem containment check needs (a gem behind a prong is still inside)."""
    from PIL import Image, ImageDraw
    h, w = (size, size) if np.isscalar(size) else (int(size[0]), int(size[1]))
    L = max(h, w)  # projected coordinates are fractions of the long side
    uv = project(np.asarray(V, float), np.asarray(cam["location"]), np.asarray(cam["rotation"]), cam["lens_mm"],
                 cam["sensor_mm"])
    sx, sy = cam["shift"]
    xy = np.c_[(uv[:, 0] - sx) * L + w / 2, h / 2 - (uv[:, 1] - sy) * L]
    im = Image.new("1", (w, h), 0)
    dr = ImageDraw.Draw(im)
    for tri in xy[np.asarray(F)].reshape(-1, 6).tolist():  # plain floats: PIL takes them at twice the speed
        dr.polygon(tri, fill=1)
    return np.array(im, bool)


def object_masks(cfg: dict, cam: dict, size) -> tuple[np.ndarray | None, np.ndarray | None]:
    """(gem mask, metal mask) for one view, from the meshes build_scene wrote; (None, None) without gems."""
    gems = [o for o in cfg["objects"] if o["material"]["type"] == "gem"]
    if not gems:
        return None, None
    metal = [o for o in cfg["objects"] if o["material"]["type"] == "metal"]

    shape = (size, size) if np.isscalar(size) else tuple(size)
    union = lambda objs: np.logical_or.reduce([mesh_silhouette(o["mesh"], cam, shape) for o in objs])  # noqa: E731
    return union(gems), union(metal)


def mesh_silhouette(mesh: str, cam: dict, shape: tuple) -> np.ndarray:
    """`silhouette_mask` of a mesh file, kept for the next check of the same view (a 1 M triangle ring at 4000 px)."""
    camera = json.dumps({k: cam[k] for k in ("location", "rotation", "lens_mm", "sensor_mm", "shift")})
    return _mesh_silhouette(mesh, camera, tuple(int(x) for x in shape))


@functools.lru_cache(maxsize=4)
def _mesh_silhouette(mesh: str, camera: str, shape: tuple) -> np.ndarray:
    d = np.load(mesh)
    m = silhouette_mask(d["V"], d["F"], json.loads(camera), shape)
    m.flags.writeable = False
    return m


def _exr_shape(npy) -> tuple[int, int]:
    return tuple(np.load(npy, mmap_mode="r").shape[:2])


def _png_shape(png: Path) -> tuple[int, int]:
    from PIL import Image
    with Image.open(png) as im:
        return im.size[1], im.size[0]


def vision_provider(spec=None):
    """The render judge's vision provider: an RenderVisionProvider, a recorded-judgments JSON path, "anthropic"
    (launch, ledger #35), or None/"" (development default: $JOB_RENDER_VISION, else no vision)."""
    spec = os.environ.get("JOB_RENDER_VISION", "") if spec is None else spec
    if not spec:
        return None
    if not isinstance(spec, str):
        return spec
    if spec == "anthropic":
        return RJ.AnthropicRenderProvider()
    return RJ.RecordedRenderProvider(spec)


def view_verdict(metric_verdict: str, judged: RJ.RenderVerdict, has_vision: bool) -> str:
    """The gate's per-view verdict. A render_judge REJECT (failed pre-check, or vision) is never offered. With
    vision, only a render_judge CATALOGUE is catalogue; without it (development) the calibrated metrics decide,
    as before #162."""
    if judged.verdict == RJ.REJECT:
        return "reject"
    if has_vision:
        return "catalogue" if judged.verdict == RJ.CATALOGUE else "reject"
    return metric_verdict


# ---------------------------------------------------------------------------------------------------------
# Running Blender
# ---------------------------------------------------------------------------------------------------------

def find_blender() -> list[str] | None:
    """Command prefix that runs render/scene.py, or None when no Blender is available.
    Order: $BLENDER (binary), $JEWELRY_BPY_PYTHON (a python with the bpy wheel), this interpreter if it
    has bpy, `blender` on PATH, then render/.venv (made by render/setup.sh)."""
    b = os.environ.get("BLENDER")
    if b and Path(b).exists():
        return [b, "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(SCENE_SCRIPT), "--"]
    py = os.environ.get("JEWELRY_BPY_PYTHON")
    if py and Path(py).exists():
        return [py, str(SCENE_SCRIPT)]
    import importlib.util
    if importlib.util.find_spec("bpy") is not None:
        return [sys.executable, str(SCENE_SCRIPT)]
    b = shutil.which("blender")
    if b:
        return [b, "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(SCENE_SCRIPT), "--"]
    venv = ROOT / "render" / ".venv" / "bin" / "python"
    if venv.exists():
        os.environ.setdefault("JEWELRY_BPY_PYTHON", str(venv))
        return [str(venv), str(SCENE_SCRIPT)]
    return None


class BlenderError(RuntimeError):
    """Blender could not render a scene; the message ends with what Blender said last."""


def run_scene(cmd: list[str], cfg: dict, work: Path) -> dict:
    """render/scene.py on `cfg` in its own process; returns its timings and the device it used."""
    cfg["timings_out"] = str(work / "timings.json")
    scene = work / "scene.json"
    scene.write_text(json.dumps(cfg))
    run = subprocess.run([*cmd, str(scene)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    said = [x for x in run.stdout.splitlines() if x.strip() and "Warning" not in x]
    if run.returncode != 0:
        raise BlenderError(f"render {cfg['name']} ({', '.join(c['name'] for c in cfg['cameras'][:8])}): Blender stopped "
                           f"with code {run.returncode}: " + " | ".join(said[-6:])[-1500:])
    print("\n".join(x for x in said if x.startswith("[scene]")), flush=True)
    return json.loads((work / "timings.json").read_text())


# ---------------------------------------------------------------------------------------------------------
# Development: metering and the view transform, applied here to Blender's linear output
# ---------------------------------------------------------------------------------------------------------

METER_TARGET = 0.765  # mean display luminance of the piece: the median of the designers' studio renders
METER_RANGE = 2.0  # stops either side of the metal's base exposure
# Highlight priority (#261). A piece metered to METER_TARGET can still blow more of its pixels than the judge's
# clip_high ceiling (0.0427): the hollowed cuff CB22's hero clipped 6.4 % at luma 0.741, and the retry ladder's fixed
# -0.5 stop then fell under the 0.7067 luma floor. Most of those "blown" pixels are the silhouette: the judge
# composites the PNG on white and measures at 1024 px, so anti-aliased edge pixels blend into near-white, and an
# open-backed piece has far more silhouette than a solid one. A straight-colour meter cannot see that (CB22 hero:
# 3.6 % straight vs 6.4 % judged at the same exposure), so `highlight_priority` measures each candidate exposure
# with the judge itself (`judged`) and steps the exposure down until the judged blown share is under METER_CLIP,
# never to a judged mean luminance under METER_FLOOR. Views that do not clip are developed exactly as before.
METER_CLIP = 0.040  # judged clip_high the develop step allows (ceiling 0.0427; sharpening adds a little after)
METER_FLOOR = J.RENDER_RANGES["object_luma"][0] + 0.005  # the lowest judged mean luminance it goes to
METER_STEP = 0.05  # stops per highlight-priority step


def khronos_pbr_neutral(rgb: np.ndarray) -> np.ndarray:
    """Khronos PBR Neutral tone mapper (Khronos Group, 2024; the reference GLSL, vectorised): linear
    Rec.709 in, linear out. It keeps base colours exact up to 0.76 and only then compresses and desaturates,
    which is why it suits product shots. Blender ships it as the view transform of the same name."""
    start = 0.8 - 0.04
    desat = 0.15
    c = np.asarray(rgb, np.float64).copy()
    x = c.min(-1, keepdims=True)
    c -= np.where(x < 0.08, x - 6.25 * x * x, 0.04)
    peak = c.max(-1, keepdims=True)
    d = 1 - start
    new_peak = 1 - d * d / (peak + d - start)
    comp = c * (new_peak / np.maximum(peak, 1e-12))
    g = 1 - 1 / (desat * (peak - new_peak) + 1)
    comp = comp * (1 - g) + new_peak * g
    return np.where(peak < start, c, comp)


def srgb_encode(lin: np.ndarray) -> np.ndarray:
    lin = np.clip(lin, 0, 1)
    return np.where(lin <= 0.0031308, 12.92 * lin, 1.055 * np.power(lin, 1 / 2.4) - 0.055)


LUMA = np.array([0.2126, 0.7152, 0.0722])


# AgX (Troy Sobotka's view transform, Blender's default since 4.0; ledger #53: "AgX / Filmic, no clipped highlights,
# no crushed blacks"). The minimal closed form of it (the inset/outset matrices, a log2 encoding from -12.47 to
# +4.03 EV around middle grey and the default sigmoid fitted as a 6th-order polynomial), as published with the
# reference GLSL implementations of AgX. Highlights roll off to white instead of clipping, and a bright gold
# reflection desaturates towards white the way film does. AGX_LOOK is a mild "punchy" look (power, saturation):
# base AgX greys yellow gold.
_AGX_IN = np.array([[0.842479062253094, 0.0423282422610123, 0.0423756549057051],
                    [0.0784335999999992, 0.878468636469772, 0.0784336],
                    [0.0792237451477643, 0.0791661274605434, 0.879142973793104]])
_AGX_OUT = np.array([[1.19687900512017, -0.0528968517574562, -0.0529716355144438],
                     [-0.0980208811401368, 1.15190312990417, -0.0980434501171241],
                     [-0.0990297440797205, -0.0989611768448433, 1.15107367264116]])
AGX_EV = (-12.47393, 4.026069)
AGX_LOOK = {"power": 1.3, "saturation": 1.45}


def agx(rgb: np.ndarray, look: dict | None = AGX_LOOK) -> np.ndarray:
    """Linear Rec.709 → display-referred sRGB-encoded RGB in [0, 1] through AgX (and `look`)."""
    v = np.asarray(rgb, np.float64) @ _AGX_IN
    lo, hi = AGX_EV
    v = (np.clip(np.log2(np.maximum(v, 1e-10)), lo, hi) - lo) / (hi - lo)
    x2 = v * v
    x4 = x2 * x2
    v = 15.5 * x4 * x2 - 40.14 * x4 * v + 31.96 * x4 - 6.868 * x2 * v + 0.4298 * x2 + 0.1191 * v - 0.00232
    if look:
        luma = (v @ LUMA)[..., None]
        v = np.maximum(v, 0) ** look.get("power", 1.0)
        luma = np.maximum(luma, 0) ** look.get("power", 1.0)
        v = luma + look.get("saturation", 1.0) * (v - luma)
    v = np.maximum(v, 0) @ _AGX_OUT
    lin = np.maximum(v, 0) ** 2.2  # the AgX display encoding back to linear, then the sRGB curve
    return srgb_encode(lin)


def agx_curve(v: np.ndarray) -> np.ndarray:
    """AgX's sigmoid alone: scene-linear value → display-linear value in [0, 1] (log2 encoding around middle
    grey from AGX_EV, the default 6th-order fit, the AgX display decoding)."""
    lo, hi = AGX_EV
    x = (np.clip(np.log2(np.maximum(v, 1e-10) / 0.18 * 0.18), lo, hi) - lo) / (hi - lo)
    x2 = x * x
    x4 = x2 * x2
    y = 15.5 * x4 * x2 - 40.14 * x4 * x + 31.96 * x4 - 6.868 * x2 * x + 0.4298 * x2 + 0.1191 * x - 0.00232
    return np.clip(y, 0, 1) ** 2.2


AGX_WHITE_KNEE = 0.62  # display-linear value from which the hottest highlights go towards white (a softbox core)
AGX_WHITE_MAX = 0.85  # how far towards white the brightest pixel goes


CATALOGUE_CHROMA = 2.4  # the look's initial saturation gain (display values), see agx_gold
CATALOGUE_SAT_MAX = 0.70  # its saturation ceiling


def agx_gold(rgb: np.ndarray, chroma: float = CATALOGUE_CHROMA) -> np.ndarray:
    """AgX's tone curve applied to the max-RGB norm (#296). Plain AgX desaturates every bright colour towards white
    ("path to white"): measured 18k gold F0 at a normal exposure came out (189, 168, 125), a khaki beige with
    saturation 0.34, where catalogue gold reads ~0.55-0.6; that and the old greenish F0 were the founder's
    "Windows 98" gold. Here the curve maps the brightest channel and the other channels keep their ratio to it,
    so the alloy's hue and chroma survive, highlights still roll off without clipping, and only the cores of the
    softbox reflections (display value over AGX_WHITE_KNEE) go towards white, as they do on a photograph."""
    c = np.maximum(np.asarray(rgb, np.float64), 0)
    n = c.max(-1, keepdims=True)
    nd = agx_curve(n)
    out = c / np.maximum(n, 1e-10) * nd
    out = srgb_encode(out)
    if chroma != 1.0:
        # the catalogue look, on the display values: saturation (1 - min/max) through a soft curve that lifts pale
        # tones by `chroma` and levels off at CATALOGUE_SAT_MAX, so already deep colours (22k, gold mirrored in gold
        # in a cavity, a ruby) are not pushed to garish orange-red; hue and the brightest channel are kept
        mx = out.max(-1, keepdims=True)
        sat = 1 - out.min(-1, keepdims=True) / np.maximum(mx, 1e-10)
        s2 = CATALOGUE_SAT_MAX * (1 - np.exp(-chroma * sat / CATALOGUE_SAT_MAX))
        out = mx - (mx - out) * (s2 / np.maximum(sat, 1e-6))
    # path to white last: the cores of the softbox reflections go towards white, as on a photograph
    w = (np.clip((nd - AGX_WHITE_KNEE) / (1 - AGX_WHITE_KNEE), 0, 1) ** 2) * AGX_WHITE_MAX
    return out * (1 - w) + srgb_encode(nd) * w


VIEW = {"catalogue": "agx", "legacy": "khronos"}


def develop(linear: np.ndarray, exposure: float = 0.0, view: str = "khronos") -> np.ndarray:
    """Premultiplied linear RGBA → straight-alpha display RGBA in [0, 1] at `exposure` stops, through the
    Khronos PBR Neutral (legacy studio) or AgX (catalogue studio) view transform."""
    a = linear[..., 3:4]
    col = linear[..., :3] / np.maximum(a, 1e-6) * 2.0 ** exposure
    rgb = agx(col) if view == "agx" else srgb_encode(khronos_pbr_neutral(col))
    return np.concatenate([rgb, np.clip(a, 0, 1)], -1)


CAT_METER_TARGET = 0.56  # catalogue studio: dark bands pull the mean down; the light bands sit near 0.9-0.95
CAT_CLIP_MAX = 0.025  # share of the piece blown out (> 0.98) a catalogue view may have (render_judge allows 0.03)
CAT_PROTECT_STEP, CAT_PROTECT_STEPS, CAT_PROTECT_LUMA = 0.15, 8, 0.47


def meter(linear: np.ndarray, base: float = 0.0, target: float = METER_TARGET, span: float = METER_RANGE,
          view: str = "khronos") -> float:
    """Exposure (stops) at which the piece's mean display luminance is `target`, within base ± span.
    The same thing a camera's spot meter does on the piece; the background is transparent and ignored."""
    sub = linear[:: max(1, linear.shape[0] // 512), :: max(1, linear.shape[1] // 512)]
    m = sub[..., 3] > 0.5
    if m.sum() < 20:
        return base
    px = sub[m]

    def lum(e):
        return float((develop(px[None], e, view)[0, :, :3] @ LUMA).mean())

    lo, hi = base - span, base + span
    if lum(lo) >= target:
        return lo
    if lum(hi) <= target:
        return hi
    for _ in range(30):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if lum(mid) < target else (lo, mid)
    return (lo + hi) / 2


def judged(linear: np.ndarray, e: float) -> tuple[float, float]:
    """(clip_high, object_luma) of the view developed at `e`, measured as the judge measures the published PNG."""
    from PIL import Image
    d = develop(linear, e)
    m = J.render_quality_metrics(Image.fromarray(np.clip(d * 255 + 0.5, 0, 255).astype(np.uint8), "RGBA"))
    return m.get("clip_high", 0.0), m.get("object_luma", 1.0)


def highlight_priority(linear: np.ndarray, e: float, lo: float, clip: float = METER_CLIP,
                       floor: float = METER_FLOOR) -> float:
    """`e` lowered in METER_STEP stops while the judged blown share is over `clip`, never to a judged mean luminance
    under `floor` nor below `lo`; `e` itself when the view does not clip."""
    c, _ = judged(linear, e)
    while c > clip and e - METER_STEP >= lo:
        c2, l2 = judged(linear, e - METER_STEP)
        if l2 < floor:
            break
        e, c = e - METER_STEP, c2
    return e


# Colour depth of coloured gold (#162, exit round 5). Every glossy bounce multiplies by the alloy's F0, so deep
# texture (beads, scales) compounds to a rich gold (display saturation 0.54-0.59 on the catalogue mermaid, dragon
# and pendant), while a large smooth surface shows a single bounce of the white studio: saturation ~0.28, judged
# olive/khaki or cream (panther flank, earring bars). `deepen` adds the missing bounces in development, as a
# filter (F0 / max F0) ** t on the metal pixels, with t metered per view (like the exposure) so the median
# mid-tone saturation reaches the metal's `deepen_sat`. Pieces already that deep get t = 0 and are unchanged;
# stones keep their own colour (metal mask); neutral metals have no `deepen_sat`. Specular highlights are kept: the
# filter fades out between display luma DEEPEN_KNEE / 2 and DEEPEN_KNEE (at the view's undeepened exposure), as the
# white lights' cores stay near-white on real gold. Deepening them too cost the smooth panther 0.006-0.010 of
# highlight-edge sharpness and dropped its hero under the calibrated floor (exit round 6: 0.120 < 0.1287).
DEEPEN_MAX = 3.0  # at most three extra bounces
DEEPEN_KNEE = 0.8
MIDTONES = (0.5, 0.9)  # display value (max channel) of the pixels whose saturation is metered


def midtone_saturation(display_rgb: np.ndarray) -> float:
    """Median HSV saturation of the mid-tone pixels (N x 3 display RGB); 1.0 when there are none."""
    v = display_rgb.max(-1)
    mid = (v > MIDTONES[0]) & (v < MIDTONES[1])
    if mid.sum() < 20:
        return 1.0
    return float(np.median(1 - display_rgb[mid].min(-1) / v[mid]))


def deepen(linear: np.ndarray, color, t: float, mask: np.ndarray | None = None,
           exposure: float | None = None) -> np.ndarray:
    """`t` extra bounces of the metal `color` on premultiplied linear RGBA (only where `mask`, if given). With
    `exposure` (the view's undeepened metered exposure) highlights brighter than DEEPEN_KNEE are left as they are."""
    if t <= 0:
        return linear
    out = linear.astype(np.float64, copy=True)
    tt = np.full(out.shape[:-1], float(t))
    if exposure is not None:
        y = (out[..., :3] / np.maximum(out[..., 3:4], 1e-6)) @ LUMA * 2.0 ** exposure
        tt *= np.clip((DEEPEN_KNEE - y) / (0.5 * DEEPEN_KNEE), 0.0, 1.0)
    if mask is not None:
        tt = np.where(mask, tt, 0.0)
    out[..., :3] *= (np.asarray(color, np.float64) / max(color)) ** tt[..., None]
    return out


def deepen_meter(linear: np.ndarray, color, target: float, base: float = 0.0, mask: np.ndarray | None = None,
                 meter_target: float = METER_TARGET, exposure: float | None = None) -> float:
    """Extra bounces t in [0, DEEPEN_MAX] at which the metered view's mid-tone metal saturation reaches `target`."""
    step = max(1, linear.shape[0] // 512)
    sub = linear[::step, ::step]
    m = sub[..., 3] > 0.5
    if mask is not None:
        m &= mask[::step, ::step]
    if m.sum() < 20:
        return 0.0

    def sat(t):
        d = deepen(sub, color, t, exposure=exposure)
        return midtone_saturation(develop(d[m][None], meter(d, base, meter_target))[0, :, :3])

    if sat(0.0) >= target:
        return 0.0
    if sat(DEEPEN_MAX) <= target:
        return DEEPEN_MAX
    lo, hi = 0.0, DEEPEN_MAX
    for _ in range(12):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if sat(mid) < target else (lo, mid)
    return round((lo + hi) / 2, 3)


# Output sharpening (#162, exit round 7). A large smooth surface (the panther's flank) mirrors soft studio cards,
# so its highlight edges are gradients and the view misses the calibrated on-white sharpness floor (0.1287) by
# 0.004-0.012 on the published PNG, contact shadow included. A luminance unsharp mask in development, the way a
# product photographer sharpens for output: the same offset on R, G and B (hue kept), only inside the opaque
# piece (the soft silhouette and the background are untouched). At 0.5-0.6 no halo shows at 100 %; at 1.0 the dark
# reflections start to get outlined.
SHARPEN_SIGMA = 1.5 / 2048  # Gaussian sigma as a fraction of the frame width
SHARPEN_CLAMP = (0.03, 0.97)  # display luma the offset never pushes a pixel past (judge clip_low < 0.02, clip_high > 0.98)
# Metered per view, like the exposure: only a view softer than SHARPEN_TARGET (the judge's sharpness on white, before
# the contact shadow, which costs ~0.01) is sharpened, and only as much as it needs, up to the metal's `sharpen`.
# Applied to every view at 0.6 (exit round 8) it crushed the textured dragon's dark reflections (clip_low 0.007 >
# 0.0058 on 7/8 views) and pushed the pendant over the sharpness ceiling (0.32 > 0.2944); those views measure
# 0.19-0.23 unsharpened and now get 0.
SHARPEN_TARGET = 0.145


def sharpen(rgba: np.ndarray, amount: float) -> np.ndarray:
    """Unsharp mask on the luminance of straight-alpha display RGBA in [0, 1]; `amount` 0 returns it as is."""
    if amount <= 0:
        return rgba
    from scipy import ndimage
    a = rgba[..., 3]
    y = rgba[..., :3] @ LUMA
    sigma = SHARPEN_SIGMA * rgba.shape[1]
    blur = ndimage.gaussian_filter(y * a, sigma) / np.maximum(ndimage.gaussian_filter(a, sigma), 1e-6)
    # never into the clip zones: a dark reflection pushed under display luma 0.03 reads as crushed black (the
    # dragon's inner shank: clip_low 0.007 > 0.0058 in exit round 8), a highlight over 0.97 as blown
    d = np.clip(amount * (y - blur), np.minimum(0.0, SHARPEN_CLAMP[0] - y), np.maximum(0.0, SHARPEN_CLAMP[1] - y))
    out = rgba.copy()
    out[..., :3] = np.clip(rgba[..., :3] + (d * (a > 0.99))[..., None], 0, 1)
    return out


# Shadow toe for white metals (#241). A mirror-polished white band reflects the dark studio as pure black lines
# (display luma < 0.02, the judge's clip_low) wherever it faces away from the softboxes; a product photographer
# lifts those to a deep grey in development. `lift` = (floor, knee): display luma in [0, knee] is mapped linearly
# onto [floor, knee] on the opaque piece only, hue kept; above the knee nothing changes. (0.03, 0.08) on the
# fivestone band: clip_low 0.0064 -> 0, the reflection still reads as a dark line.
def lift(rgba: np.ndarray, toe: tuple | None) -> np.ndarray:
    """Straight-alpha display RGBA with the piece's darkest tones raised onto [floor, knee]; None returns it."""
    if not toe:
        return rgba
    floor, knee = toe
    y = rgba[..., :3] @ LUMA
    y2 = floor + y * (knee - floor) / knee
    dark = (y < knee) & (rgba[..., 3] > 0.99)
    rgb = np.where((y > 1e-6)[..., None], rgba[..., :3] * (y2 / np.maximum(y, 1e-6))[..., None], floor)
    out = rgba.copy()
    out[..., :3] = np.clip(np.where(dark[..., None], rgb, rgba[..., :3]), 0, 1)
    return out


def sharpen_meter(rgba: np.ndarray, amount_max: float, target: float = SHARPEN_TARGET) -> float:
    """`sharpen` amount in [0, amount_max] at which the view's sharpness on white reaches `target` (0 if it is
    already there)."""
    if amount_max <= 0:
        return 0.0

    def sharp(k):
        x = sharpen(rgba, k)
        return J.render_quality_metrics(x[..., :3] * x[..., 3:] + (1 - x[..., 3:]))["sharpness"]

    if sharp(0.0) >= target:
        return 0.0
    if sharp(amount_max) <= target:
        return amount_max
    lo, hi = 0.0, amount_max
    for _ in range(6):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if sharp(mid) < target else (lo, mid)
    return round(hi, 3)


# Hue of coloured gold (#162, exit rounds 7-9). After colour depth the smooth panther flank had the catalogue
# saturation (0.48) but its mid-tones sat at hue 45.5 deg (HSV, H = 60 (G - B) / (R - B)), greener than the 18k F0's
# own 41.5 deg: as a large surface mirrors the dimmer studio the tone mapper and the sRGB curve lift green over red,
# and a big mid-value area at that hue reads olive/khaki/mustard (vision metal 3, rounds 7-9). `keep_hue` lowers G
# on the metal's mid-tones and shadows only, towards the metal's `keep_hue` (42 deg for every yellow karat: the
# karats' own F0 hues span only 41.7-43.3), fully below display value HUE_RAMP[0] and fading out at HUE_RAMP[1] so
# highlight cores stay as rendered, with each pixel's luma kept: exposure and sharpness are unchanged (panther on
# white 0.1451 -> 0.1452). Pixels already that warm are left alone, so it never pushes towards rose (round 2's
# failure); at 40 deg the flank turns tan. Measured on the round-9 PNGs: panther hero mid-tones 45.5 -> 42.7 deg,
# top 45.4 -> 43.1, mermaid 43.6 -> 42.0, dragon 44.7 -> 42.5, earring 45.7 -> 42.6, pendant 44.7 -> 42.5.
HUE_RAMP = (0.75, 1.0)


def alloy_hue(color) -> float:
    """HSV hue (degrees) of an RGB colour with R >= G >= B, e.g. a gold F0."""
    r, g, b = color
    return 60.0 * (g - b) / max(r - b, 1e-6)


def keep_hue(rgba: np.ndarray, hue: float | None, mask: np.ndarray | None = None) -> np.ndarray:
    """Straight-alpha display RGBA: the warm mid-tones and shadows (R >= G >= B) greener than `hue` get G lowered
    towards it (luma kept), only where `mask` if given. `hue` None returns it as is."""
    if hue is None:
        return rgba
    out = rgba.copy()
    c = out[..., :3]
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    v = c.max(-1)
    ok = (out[..., 3] > 0) & (r >= g) & (g >= b) & (r - b > 0.05)
    if mask is not None:
        ok &= mask
    w = np.clip((HUE_RAMP[1] - v) / (HUE_RAMP[1] - HUE_RAMP[0]), 0.0, 1.0) * ok
    g2 = g + w * (np.minimum(g, b + hue / 60.0 * (r - b)) - g)
    c2 = np.stack([r, g2, b], -1)
    c2 *= ((c @ LUMA) / np.maximum(c2 @ LUMA, 1e-6))[..., None]
    out[..., :3] = np.clip(c2, 0, 1)
    return out


# Catalogue gold tone (#194). AgX keeps the highlights from clipping but greys the gold's mid-tones: the rebuilt H1
# read hue 43.9 deg, saturation 0.27 (olive, pale) where its own catalogue photo reads 37.8 deg, 0.36, and the
# 18k F0 itself is 41.5 deg, 0.54. `catalogue_tone` lifts the chroma of the metal's warm mid-tones and shadows to the
# metal's target saturation (metered on the image, at most CAT_CHROMA_MAX) and then pulls the hue with `keep_hue`,
# luma kept, highlight cores (HUE_RAMP) and stones untouched.
CAT_CHROMA_MAX = 1.6


def catalogue_tone(rgba: np.ndarray, tone: tuple | None, mask: np.ndarray | None = None) -> np.ndarray:
    """`tone` = (hue deg, saturation): straight-alpha display RGBA, the metal (`mask`, else every opaque pixel)."""
    if not tone:
        return rgba
    hue, sat = tone
    out = rgba.copy()
    c = out[..., :3]
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    v = c.max(-1)
    ok = (out[..., 3] > 0) & (r >= g) & (g >= b) & (r - b > 0.05)
    if mask is not None:
        ok &= mask
    mid = ok & (v > 0.25) & (v < HUE_RAMP[0])
    if mid.sum() < 50:
        return keep_hue(rgba, hue, mask)
    now = float(np.median(((r - b) / np.maximum(v, 1e-6))[mid]))
    k = float(np.clip(sat / max(now, 1e-3), 1.0, CAT_CHROMA_MAX))
    w = (np.clip((HUE_RAMP[1] - v) / (HUE_RAMP[1] - HUE_RAMP[0]), 0.0, 1.0) * ok)[..., None]
    y = (c @ LUMA)[..., None]
    c2 = y + (1 + w * (k - 1)) * (c - y)
    out[..., :3] = np.clip(c2, 0, 1)
    return keep_hue(out, hue, mask)


def develop_png(npy: Path, png: Path, base: float = 0.0, metering: bool = True, offset: float = 0.0,
                target: float = METER_TARGET, depth: tuple | None = None, sharp: float = 0.0,
                view: str = "khronos", hue: float | None = None, hue_mask: np.ndarray | None = None,
                tone: tuple | None = None, toe: tuple | None = None) -> float:
    """`depth` = (color, t, mask, exposure): `deepen` the linear image first (t from `deepen_meter`).
    `sharp`: the most `sharpen` the developed image may get (metered by `sharpen_meter`).
    `hue`, `hue_mask`: `keep_hue` on the developed image, before sharpening; `tone`: `catalogue_tone` there.
    `toe`: the metal's `lift` (legacy studio)."""
    from PIL import Image
    lin = np.load(npy)
    if depth is not None:
        lin = deepen(lin, *depth)
    if view == "agx":
        e = (meter(lin, base, target, view=view) if metering else base) + offset
        out = develop(lin, e, view)
        out = catalogue_tone(out, tone, hue_mask) if tone else keep_hue(out, hue, hue_mask)
        if view == "agx" and metering:
            # expose for the highlights, as a photographer does: polished rods and big stones mirror the key box as
            # solid white (gold-v1 earring 7-11 % clipped, pendant up to 9 %); step down while too much of the piece
            # clips, never below CAT_PROTECT_LUMA on its mean
            for _ in range(CAT_PROTECT_STEPS):
                y = out[..., :3] @ LUMA
                obj = out[..., 3] > 0.5
                if not obj.any() or (y[obj] > 0.98).mean() <= CAT_CLIP_MAX or y[obj].mean() < CAT_PROTECT_LUMA:
                    break
                e -= CAT_PROTECT_STEP
                out = develop(lin, e, view)
                out = catalogue_tone(out, tone, hue_mask) if tone else keep_hue(out, hue, hue_mask)
            out = catalogue_shoulder(catalogue_levels(out))
    else:
        e = (highlight_priority(lin, meter(lin, base, target), base - METER_RANGE) if metering else base) + offset
        out = lift(keep_hue(develop(lin, e), hue, hue_mask), toe)
    out = sharpen(out, sharpen_meter(out, sharp))
    png.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(out * 255 + 0.5, 0, 255).astype(np.uint8), "RGBA").save(png)
    return e


# Levels (#194, run 2: the braided ee_bangle's range p98-p2 0.62-0.72 against the catalogue's >= 0.75 at a mean of
# 0.56 and nothing clipped: a fine texture is all mid-tones). A retoucher's contrast: when the piece's range is under
# CAT_LEVELS_RANGE, its luma is stretched about its own mean to that range (at most CAT_LEVELS_MAX x), every channel
# scaled by the pixel's luma change so the hue stays.
CAT_LEVELS_RANGE, CAT_LEVELS_MAX = 0.78, 1.25


# Highlight shoulder (#194 run 3: the 3alola earring's polished rods and big stone still clipped 4-6 % with the
# exposure at its CAT_PROTECT_LUMA floor). When more than CAT_CLIP_MAX of the piece is still blown out, the luma
# from CAT_KNEE to white is mapped onto CAT_KNEE to CAT_WHITE (249/255), as a retoucher's highlight recovery: the
# speculars stay the brightest thing in the frame, their shape kept, and the mid-tones untouched.
CAT_KNEE, CAT_WHITE = 0.85, 0.975


def catalogue_shoulder(rgba: np.ndarray) -> np.ndarray:
    obj = rgba[..., 3] > 0.5
    y = rgba[..., :3] @ LUMA
    if not obj.any() or (y[obj] > 0.98).mean() <= CAT_CLIP_MAX:
        return rgba
    y2 = np.where(y > CAT_KNEE, CAT_KNEE + (np.minimum(y, 1.0) - CAT_KNEE) * (CAT_WHITE - CAT_KNEE) / (1 - CAT_KNEE), y)
    out = rgba.copy()
    out[..., :3] = np.clip(rgba[..., :3] * (y2 / np.maximum(y, 1e-6))[..., None], 0, 1)
    return out


def catalogue_levels(rgba: np.ndarray) -> np.ndarray:
    obj = rgba[..., 3] > 0.5
    if obj.sum() < 100:
        return rgba
    y = rgba[..., :3] @ LUMA
    lo, hi = np.percentile(y[obj], [2, 98])
    if hi - lo >= CAT_LEVELS_RANGE:
        return rgba
    k = min(CAT_LEVELS_RANGE / max(hi - lo, 1e-6), CAT_LEVELS_MAX)
    mu = float(y[obj].mean())
    y2 = np.clip(mu + k * (y - mu), 0, 1)
    out = rgba.copy()
    out[..., :3] = np.clip(rgba[..., :3] * (y2 / np.maximum(y, 1e-6))[..., None], 0, 1)
    return out


MIN_SEEN = 0.97  # the piece as the camera saw it against its projected silhouette, one pixel of edge forgiven


def seen_share(seen: np.ndarray, piece: np.ndarray) -> float:
    """1 when the camera saw exactly the posed piece; less what is missing and what is there but should not be. A
    pixel of edge does not count: a thin band is nearly all edge at 1024 px."""
    from scipy import ndimage
    missing = piece & ~ndimage.binary_dilation(seen)
    extra = seen & ~ndimage.binary_dilation(piece)
    return float(1 - (missing.sum() + extra.sum()) / max((seen | piece).sum(), 1))


def matrix_verdict(cfg: dict, cam: dict, png: Path, stones: bool) -> dict:
    """The #296 bar for one view of the matrix studio, catalogue or reject: resolution and the piece's size in pixels
    (render_judge CATALOGUE_*), the whole piece in the picture (the renderer's own object mask against the silhouette of
    the posed meshes, and a visible outline in the picture itself), the look inside render_judge.MATRIX_RANGES, and
    stones that touch the metal. Whether every stone sits in its own seat is measured on the solids, in 3D
    (engine/final_check.py); a picture cannot show it."""
    from PIL import Image
    im = np.asarray(Image.open(png).convert("RGB"))
    h, w = im.shape[:2]
    piece = piece_mask(cfg, cam, (h, w))
    seen_gems, seen_metal = seen_masks(cam, (h, w))
    seen = seen_gems | seen_metal
    share = seen_share(seen, piece)
    colour = metal_colour(cfg["metal"])
    lm = RJ.look_metrics(im, mask=piece, neutral=colour == "white", metal=seen_metal)
    lm["seen"] = round(share, 4)
    mc = RJ.matrix_check(lm, colour)
    fails = list(mc.failures)
    if share < MIN_SEEN:
        fails.append(f"seen {share:.3f} < {MIN_SEEN}: the picture does not show the whole piece, or shows more")
    lm["advisories"] = mc.values["advisories"]
    ys, xs = np.nonzero(piece)
    across = int(max(np.ptp(xs), np.ptp(ys)) + 1) if len(ys) else 0
    long_px, piece_px = pixel_floors(cfg.get("preset"))
    if max(w, h) < long_px:
        fails.append(f"resolution {max(w, h)} px < {long_px}")
    if across < piece_px:
        fails.append(f"piece {across} px across < {piece_px}")
    if stones:
        from scipy import ndimage
        from bench import finish
        for o in cfg["objects"]:
            if o["name"].startswith("gem_"):
                key = o["name"][4:].split("__")[0]
                own = ndimage.binary_erosion(seen_gems & mesh_silhouette(o["mesh"], cam, (h, w)))
                fails += [f"{key} stones {why}" for why in RJ.stone_failures(im / 255, own, finish.material(key))]
        gm, mm = object_masks(cfg, cam, (h, w))
        if gm is not None and gm.any():
            cont = RJ.gem_containment(gm, mm)
            lm["gem_contained"] = round(float(cont), 4)
            if cont < RJ.MIN_GEM_CONTAINED:
                fails.append(f"gem contained {cont:.3f} < {RJ.MIN_GEM_CONTAINED}")
    return {"verdict": "catalogue" if not fails else "reject", "failures": fails, "look": lm,
            "verdict_strict": "catalogue" if not fails else "reject", "piece_px": across}


LOOK_DEV_PRESETS = ("preview", "check")  # drafts: judged on the look at their own size, never a deliverable size
SCALED_FLOORS = (*LOOK_DEV_PRESETS, "catalogue")  # presets whose pixel floors follow their own size


def pixel_floors(preset: str | None) -> tuple[int, int]:
    """(long side, piece across) floors in px for a view. The deliverable presets keep the catalogue floors
    (render_judge CATALOGUE_MIN_*: 3000 / 2500 px); the 3000 px catalogue views and the look-dev presets scale them by
    their size against `final`, so a 1024 px preview is judged on its look and framing (768 / 640 px) as before #302,
    which rejected every preview view on resolution alone (#346)."""
    if preset in SCALED_FLOORS:
        k = PRESETS[preset]["size"] / PRESETS["final"]["size"]
        return round(RJ.CATALOGUE_MIN_LONG_SIDE_PX * k), round(RJ.CATALOGUE_MIN_PIECE_PX * k)
    return RJ.CATALOGUE_MIN_LONG_SIDE_PX, RJ.CATALOGUE_MIN_PIECE_PX


def piece_mask(cfg: dict, cam: dict, shape) -> np.ndarray:
    """Silhouette of every object (metal and stones) in one view."""
    camera = json.dumps({k: cam[k] for k in ("location", "rotation", "lens_mm", "sensor_mm", "shift")})
    h, w = int(shape[0]), int(shape[1])
    bits = _piece_bits(tuple(o["mesh"] for o in cfg["objects"]), camera, (h, w))
    return np.unpackbits(bits, count=h * w).reshape(h, w).view(bool)


@functools.lru_cache(maxsize=64)
def _piece_bits(meshes: tuple, camera: str, shape: tuple) -> np.ndarray:
    """`piece_mask` packed to a bit a pixel: every view is developed before any is judged, and both need it."""
    cam = json.loads(camera)
    return np.packbits(np.logical_or.reduce([mesh_silhouette(m, cam, shape) for m in meshes]))


MATRIX_CLIP_MAX = 0.03  # share of the piece's metal allowed to render pure white (the softboxes' cores)


LOOK_CHROMA = {"yellow": CATALOGUE_CHROMA, "rose": 2.3, "white": 1.0}  # per gold colour (rose 2.3: rg188 at 1.9 read pastel next to the old render, #296), white neutral


# the lit sweep's linear radiance, for views without the sweep: measured 6.3 to 9.2 on eight views of the tent. At the
# paper's nominal 1.6 a view from below came out 2.5 stops brighter than its neighbours, white gold burnt to paper white
SWEEP_RADIANCE = 8.0


def sweep_exposure(radiance: float) -> float:
    """Exposure (stops) at which a white of this linear radiance displays at library.BACKGROUND_DISPLAY."""
    lo, hi = -8.0, 8.0
    for _ in range(40):
        mid = (lo + hi) / 2
        v = float(agx_gold(np.full((1, 3), radiance) * 2.0 ** mid)[0] @ LUMA)
        lo, hi = (mid, hi) if v < LIB.BACKGROUND_DISPLAY else (lo, mid)
    return (lo + hi) / 2


def seen_masks(cam: dict, shape) -> tuple[np.ndarray, np.ndarray]:
    """(stones, metal): the pixels where the camera really saw them (scene.py render_object_mask)."""
    from PIL import Image
    px = np.asarray(Image.open(cam["mask_out"]).convert("RGB"))
    if px.shape[:2] != tuple(shape):
        raise ValueError(f"{cam['name']}: the object mask is {px.shape[:2]}, the picture {tuple(shape)}")
    return px[..., 0] > 127, px[..., 1] > 127


def develop_matrix(npy: Path, png: Path, cfg: dict, cam: dict, offset: float = 0.0,
                   exposure: float | None = None) -> float:
    """The #296 studio's development: exposed for the white sweep, as a photographer exposes a light tent (the
    sweep's unshadowed median displays at library.BACKGROUND_DISPLAY), then AgX. No colour or contrast fixes after
    the render: the gold's colour is its measured colour and the contrast is the studio's. Writes an opaque RGB PNG
    (the customer's image) and returns the exposure in stops."""
    from PIL import Image
    lin = np.load(npy)
    rgb = lin[..., :3]
    if not cam["sweep"]:  # no paper in the frame: the piece on the sweep's white, at the sweep's exposure
        rgb = rgb + (1 - lin[..., 3:4]) * SWEEP_RADIANCE
        exposure = sweep_exposure(SWEEP_RADIANCE) + offset if exposure is None else exposure
    if exposure is None:
        h, w = rgb.shape[:2]
        piece = piece_mask(cfg, cam, (h, w))
        from scipy import ndimage
        near = ndimage.binary_dilation(piece[::4, ::4], iterations=max(2, w // 64))
        near = np.kron(near, np.ones((4, 4), bool))[:h, :w]
        y = rgb[~near] @ LUMA
        exposure = sweep_exposure(float(np.percentile(y, 60)) if y.size else SWEEP_RADIANCE) + offset
    out = agx_gold(rgb * 2.0 ** exposure, LOOK_CHROMA.get(metal_colour(cfg["metal"]), 1.0))
    gm = seen_masks(cam, rgb.shape[:2])[0] if cam.get("mask_out") else None
    if gm is not None and gm.any():
        # the stones keep their own colour: the catalogue chroma is a gold look, and on a diamond it only turns the
        # fire's sampling noise into purple and green speckle
        from scipy import ndimage
        gm = ndimage.binary_erosion(gm, iterations=1)
        plain = agx_gold(rgb[gm] * 2.0 ** exposure, 1.0)
        out[gm] = plain
    png.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(out * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(png)
    return exposure


SHADOW_OPACITY = 0.2  # the designers' ring shadows darken the white by ~0.1 at most; the catcher's are full strength
SHADOW = {"shadow_percent": 25, "shadow_samples": 32, "albedo": 0.8}
SHADOW_BLUR = 1 / 80  # Gaussian radius as a fraction of the frame: the designers' shadows are soft and faint


def composite_shadow(png: Path, shadow_png: Path, opacity: float = SHADOW_OPACITY) -> None:
    """Put the contact shadow (a small shadow-catcher render: black with alpha = shadow) under the piece,
    in place: upscaled, slightly blurred, scaled to `opacity`, then the piece composited over it."""
    from PIL import Image, ImageFilter
    im = Image.open(png).convert("RGBA")
    sh = Image.open(shadow_png).convert("RGBA").getchannel("A").resize(im.size, Image.BICUBIC)
    sh = sh.filter(ImageFilter.GaussianBlur(im.size[0] * SHADOW_BLUR))
    a_s = np.asarray(sh, np.float32) / 255 * opacity
    px = np.asarray(im, np.float32) / 255
    a_o = px[..., 3]
    a = a_o + a_s * (1 - a_o)
    rgb = px[..., :3] * (a_o / np.maximum(a, 1e-6))[..., None]  # shadow colour is black
    out = np.dstack([rgb, a])
    Image.fromarray(np.clip(out * 255 + 0.5, 0, 255).astype(np.uint8), "RGBA").save(png)
    Path(shadow_png).unlink()


# The catalogue background (ledger #53: "a soft contact shadow on a clean white or light-grey seamless
# background"): a light-grey sweep, a touch brighter behind the piece and darker towards the bottom corners.
BG_CENTRE, BG_EDGE = 0.975, 0.925


def catalogue_background(w: int, h: int) -> np.ndarray:
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.hypot((x - w / 2) / (0.75 * max(w, h)), (y - 0.42 * h) / (0.75 * max(w, h)))
    v = BG_EDGE + (BG_CENTRE - BG_EDGE) * np.clip(1 - r * r, 0, 1)
    return np.repeat(v[..., None], 3, axis=2)


def catalogue_composite(png: Path, out: Path | None = None) -> Path:
    """The RGBA view (piece + contact shadow) over the catalogue sweep, as an opaque PNG: what the customer sees."""
    from PIL import Image
    px = np.asarray(Image.open(png).convert("RGBA"), np.float32) / 255
    bg = catalogue_background(px.shape[1], px.shape[0])
    a = px[..., 3:]
    rgb = px[..., :3] * a + bg * (1 - a)
    out = out or png.with_name(png.stem + "_catalogue.png")
    Image.fromarray(np.clip(rgb * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(out)
    return out


def white_composite(png: Path, out: Path | None = None, quality: int = 92) -> Path:
    """The RGBA render on a seamless white background (JPEG), for sheets and web pages without alpha."""
    from PIL import Image
    im = Image.open(png).convert("RGBA")
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    bg.alpha_composite(im)
    out = out or png.with_suffix(".jpg")
    bg.convert("RGB").save(out, quality=quality)
    return out


SHEET_CELL = 1500  # founder: "as if it's very small resolution": the sheets show each view at 1500 px


def contact_sheet(pngs: list[Path], out: Path, cols: int = 4, cell: int = 512, labels: list[str] | None = None,
                  background: bool = False) -> Path:
    """Views side by side, `cell` px each (on the catalogue sweep when `background`, else white)."""
    from PIL import Image, ImageDraw
    cols = min(cols, max(1, len(pngs)))
    rows = math.ceil(len(pngs) / cols)
    sheet = Image.new("RGB", (cols * cell, rows * cell), "white")
    dr = ImageDraw.Draw(sheet)
    from PIL import ImageFont
    try:
        font = ImageFont.load_default(size=max(12, cell // 40))  # legible at 1500 px tiles
    except TypeError:  # Pillow < 10.1
        font = ImageFont.load_default()
    for i, p in enumerate(pngs):
        im = Image.open(p).convert("RGBA")
        if background:
            px = np.asarray(im, np.float32) / 255
            a = px[..., 3:]
            bgv = catalogue_background(px.shape[1], px.shape[0])
            bg = Image.fromarray(np.clip((px[..., :3] * a + bgv * (1 - a)) * 255 + 0.5, 0, 255).astype(np.uint8))
        else:
            bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
            bg.alpha_composite(im)
            bg = bg.convert("RGB")
        # fit the cell (up or down) and centre it on the view's own corner colour, so a portrait view fills its
        # tile instead of sitting small in a white corner
        k = cell / max(bg.size)
        bg = bg.resize((max(1, round(bg.width * k)), max(1, round(bg.height * k))), Image.LANCZOS)
        x, y = (i % cols) * cell, (i // cols) * cell
        sheet.paste(Image.new("RGB", (cell, cell), bg.getpixel((0, 0))), (x, y))
        sheet.paste(bg, (x + (cell - bg.width) // 2, y + (cell - bg.height) // 2))
        if labels:
            dr.text((x + cell // 60, y + cell // 80), labels[i], fill=(90, 90, 90), font=font)
    sheet.save(out, quality=88)
    return out


def turntable_gif(frames: list[Path], out: Path, size: int = 640, fps: int = 15) -> Path:
    from PIL import Image
    ims = []
    for p in frames:
        im = Image.open(p).convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        bg.alpha_composite(im)
        bg = bg.convert("RGB")
        bg.thumbnail((size, size))
        ims.append(bg)
    ims[0].save(out, save_all=True, append_images=ims[1:], duration=int(1000 / fps), loop=0, optimize=True)
    return out


def vision_views(cameras: list[dict], kind: str) -> list[str]:
    """The two views of a set the vision rubric looks at (RENDER-16): the hero and the next one."""
    names = sorted((c["name"] for c in cameras), key=lambda n: n not in HERO_VIEWS[kind][:1])
    return names[:2]


def vision_row(row: dict, vision, png: Path, metal: str, stones: bool, name: str) -> dict:
    """One view's row with the rubric's opinion (render_judge.RENDER_RUBRIC): a REJECT blocks the view, whatever the
    measured look says; the rubric never turns a measured reject into a pass."""
    from PIL import Image
    judged = vision.judge_render(Image.open(png), metal, stones, key=f"{name}/{row['view']}")
    verdict = RJ.render_rubric_verdict(judged)
    out = {**row, "vision": {"verdict": verdict, "scores": judged.scores, "defects": judged.defects}}
    if verdict == RJ.REJECT:
        out["verdict"] = "reject"
        out["failures"] = row["failures"] + [f"vision: {judged.reason or 'rejected'}"]
    return out


DESIGN_PASS_SHARE = 0.75  # share of a design's views that must be catalogue, the hero view always among them


def design_verdict(views: list[dict]) -> dict:
    """Gate for one design: catalogue when its first (hero/front) view passes and at least 75 % of its views
    pass. The approval page shows only the passing views, so the customer never sees a rejected image."""
    ok = [v["view"] for v in views if v.get("verdict") == "catalogue"]
    passed = bool(views) and views[0].get("verdict") == "catalogue" and len(ok) >= DESIGN_PASS_SHARE * len(views)
    return {"verdict": "catalogue" if passed else "reject", "approval_views": ok}


# Views developed and judged at once after Blender has finished (numpy, scipy and zlib let go of the interpreter, so
# they share the cores); not more, a view at 4000 px holds about 1.5 GB while it is worked on.
POST_WORKERS = min(3, os.cpu_count() or 1)


def per_view(fn, cameras: list[dict]) -> dict:
    """{view name: fn(camera)}, POST_WORKERS at a time."""
    with ThreadPoolExecutor(POST_WORKERS) as pool:
        return dict(zip((c["name"] for c in cameras), pool.map(fn, cameras)))


def render(job: RenderJob, out_dir, keep_work: bool = False, judge: bool = True, vision=None) -> dict:
    """Render every view of `job` into out_dir (RGBA PNGs) and judge each one. Returns the report dict that is
    also written to out_dir/render_report.json. Each view goes through render_judge (pre-checks, gem containment
    from the posed meshes, the vision rubric when `vision` is a provider); see `view_verdict`."""
    out_dir = Path(out_dir)
    cmd = find_blender()
    if cmd is None:
        raise RuntimeError("Blender not found: run render/setup.sh, or set BLENDER or JEWELRY_BPY_PYTHON")
    work = Path(tempfile.mkdtemp(prefix="render_"))
    try:
        t0 = time.time()
        cfg = build_scene(job, work, out_dir)
        mx = cfg.get("studio") == "matrix"
        cat = cfg.get("studio") == "catalogue"
        t1 = time.time()
        timings = run_scene(cmd, cfg, work)
        exposures, depths, turn = {}, {}, None
        mt = METALS[cfg["metal"]]
        target = mt.get("meter", METER_TARGET)
        stills = [c for c in cfg["cameras"] if not c["name"].startswith("turn_")]
        developed = per_view(lambda c: develop_matrix(Path(c["linear_out"]), Path(c["out"]), cfg, c,
                                                      offset=job.exposure), stills) if mx else {}
        for c in cfg["cameras"]:
            base = cfg["render"]["exposure"]
            depth = None
            if mx:
                if c["name"].startswith("turn_") and turn is not None:
                    e = develop_matrix(Path(c["linear_out"]), Path(c["out"]), cfg, c, exposure=turn[0])
                elif c["name"].startswith("turn_"):
                    e = develop_matrix(Path(c["linear_out"]), Path(c["out"]), cfg, c, offset=job.exposure)
                    turn = (e,)
                else:
                    e = developed[c["name"]]
            elif cat:  # physically based gold in a dark studio: no colour deepening or output sharpening needed
                tone = mt.get("catalogue_tone")
                mm = object_masks(cfg, c, _exr_shape(c["linear_out"]))[1] if tone else None
                if c["name"].startswith("turn_"):
                    if turn is None:
                        turn = (meter(np.load(c["linear_out"]), base, CAT_METER_TARGET, view="agx"),)
                    e = develop_png(Path(c["linear_out"]), Path(c["out"]), turn[0] + job.exposure, metering=False,
                                    view="agx", tone=tone, hue_mask=mm)
                else:
                    e = develop_png(Path(c["linear_out"]), Path(c["out"]), base, offset=job.exposure,
                                    target=CAT_METER_TARGET, view="agx", tone=tone, hue_mask=mm)
            elif c["name"].startswith("turn_"):  # one exposure and depth for the whole turntable, from its first frame
                if turn is None:
                    lin = np.load(c["linear_out"])
                    t = 0.0
                    e0 = meter(lin, base, target)
                    if mt.get("deepen_sat"):
                        t = deepen_meter(lin, mt["color"], mt["deepen_sat"], base, None, target, e0)
                    turn = (meter(deepen(lin, mt["color"], t, exposure=e0), base, target), t, e0)
                depth = (mt["color"], turn[1], None, turn[2]) if turn[1] else None
                e = develop_png(Path(c["linear_out"]), Path(c["out"]), turn[0] + job.exposure, metering=False,
                                depth=depth, sharp=mt.get("sharpen", 0.0), hue=mt.get("keep_hue"), toe=mt.get("lift"))
            else:
                mm = None
                if mt.get("deepen_sat"):
                    lin = np.load(c["linear_out"])
                    mm = object_masks(cfg, c, lin.shape[:2])[1]  # metal only: stones keep their colour
                    e0 = meter(lin, base, target)
                    t = deepen_meter(lin, mt["color"], mt["deepen_sat"], base, mm, target, e0)
                    depth = (mt["color"], t, mm, e0) if t else None
                    depths[c["name"]] = t
                e = develop_png(Path(c["linear_out"]), Path(c["out"]), base, offset=job.exposure, target=target,
                                depth=depth, sharp=mt.get("sharpen", 0.0), hue=mt.get("keep_hue"), hue_mask=mm,
                                toe=mt.get("lift"))
            exposures[c["name"]] = round(e, 3)
            if c.get("shadow_out"):
                composite_shadow(Path(c["out"]), Path(c["shadow_out"]))
        report = {"name": job.name, "kind": cfg["kind"], "studio": cfg.get("studio"), "metal": cfg["metal"],
                  "metal_label": METALS[cfg["metal"]]["label"],
                  "preset": job.preset, "stones": len(job.stones), "faces": int(len(job.metal_mesh.faces)),
                  "device": timings["device"],
                  "prepare_s": round(t1 - t0, 2), "scene_build_s": timings.get("build_s"), "views": []}
        verdicts = per_view(lambda c: matrix_verdict(cfg, c, Path(c["out"]), len(job.stones) > 0 and job.show_stones),
                            stills) if judge and mx else {}
        for c in stills:
            png = Path(c["out"])
            row = {"view": c["name"], "png": png.name, "seconds": timings["views"].get(c["name"]),
                   "sweep_px": timings.get("sweep_px", {}).get(c["name"]),  # None: no sweep behind this view
                   "exposure": exposures[c["name"]], "deepen": depths.get(c["name"], 0.0)}
            if judge and mx:
                row.update(verdicts[c["name"]])
                if vision is not None and job.show_stones and c["name"] in vision_views(cfg["cameras"], cfg["kind"]):
                    row = vision_row(row, vision, png, METALS[cfg["metal"]]["label"], bool(job.stones), job.name)
            elif judge:
                ranges, exempt = judge_ranges(cfg["metal"])
                if cat:
                    ranges, exempt = RJ.catalogue_ranges(metal_family(cfg["metal"]) in NEUTRAL_METALS), []
                q = J.judge_render_quality(png, ranges)
                strict = J.judge_render_quality(png)
                gm, mm = object_masks(cfg, c, _png_shape(Path(c["out"])))
                vj = None
                if vision is not None:
                    from PIL import Image
                    vj = vision.judge_render(Image.open(png), METALS[cfg["metal"]]["label"], bool(job.stones),
                                             key=f"{job.name}/{c['name']}")
                rj = RJ.judge_render(png, vj, ranges=ranges, gem_mask=gm, metal_mask=mm)
                verdict = view_verdict(q.verdict, rj, vj is not None)
                cp_fail = []
                if cat:
                    cp = RJ.catalogue_precheck(png)
                    cp_fail = cp.failures
                    row["catalogue_precheck"] = cp.values
                    if cp_fail:
                        verdict = "reject"
                row.update(verdict=verdict, metric_verdict=q.verdict,
                           failures=q.failures + [f for f in rj.reasons if f not in q.failures] + cp_fail,
                           metrics=q.metrics, exempt=exempt, verdict_strict=strict.verdict,
                           render_judge={"verdict": rj.verdict, "reasons": rj.reasons,
                                         "precheck": rj.signals["precheck"]["values"] | {
                                             "failures": rj.signals["precheck"]["failures"]}})
                row["render_judge"]["precheck"].pop("metrics", None)
            report["views"].append(row)
        frames = [Path(c["out"]) for c in cfg["cameras"] if c["name"].startswith("turn_")]
        if frames:
            report["turntable"] = {"frames": len(frames), "gif": turntable_gif(frames, out_dir / "turntable.gif").name,
                                   "seconds": round(sum(timings["views"].get(c["name"], 0) for c in cfg["cameras"]
                                                        if c["name"].startswith("turn_")), 1)}
        report["render_s"] = round(sum(v["seconds"] or 0 for v in report["views"]), 1)
        if judge:
            report["catalogue"] = sum(v["verdict"] == "catalogue" for v in report["views"])
            report["gate"] = design_verdict(report["views"])
        stills = [out_dir / v["png"] for v in report["views"]]
        if stills:
            contact_sheet(stills, out_dir / "sheet.jpg", labels=[v["view"] for v in report["views"]],
                          cell=SHEET_CELL if cat else 512, background=cat)
        (out_dir / "render_report.json").write_text(json.dumps(report, indent=1))
        return report
    finally:
        if keep_work:
            print("work dir:", work)
        else:
            shutil.rmtree(work, ignore_errors=True)


def job_renders(report: dict, out_dir) -> list[Path]:
    """The web contract's names (web/ENGINE_CONTRACT.md `build`): render_01.png … render_NN.png, hero first.
    When the design passes the gate only its passing views are offered (the customer never sees a rejected
    image); when it fails, every view is offered so engine/verify.py sees the failures and the retry ladder
    re-renders. Each file is a copy of the view PNG; render_report.json maps the names back to the views."""
    out_dir = Path(out_dir)
    gate = report.get("gate") or {}
    by = {v["view"]: v for v in report["views"]}
    if gate.get("verdict") == "catalogue":
        views = [by[n] for n in gate["approval_views"]]
    else:
        views = list(report["views"])
    first = gate.get("hero") or "hero"
    hero = next((i for i, v in enumerate(views) if v["view"] == first), 0)
    views = views[hero:hero + 1] + views[:hero] + views[hero + 1:]
    files = []
    for i, v in enumerate(views, 1):
        f = out_dir / f"render_{i:02d}.png"
        if report.get("studio") == "catalogue":
            catalogue_composite(out_dir / v["png"], f)  # the customer's image: on the seamless sweep, opaque
        else:
            shutil.copyfile(out_dir / v["png"], f)
        v["file"] = f.name
        files.append(f)
    report["renders"] = [f.name for f in files]
    (out_dir / "render_report.json").write_text(json.dumps(report, indent=1))
    return files


OPTIONS = ("with_stones", "metal_only")  # founder, ledger #53: "the render should be in 2 options"


def job_piece(mesh, gems, metal: str = "yellow", karat=None, name: str = "design", kind: str | None = None,
              stone_material: str | None = None, seats=None, invent_stones: bool = True, exposure: float = 0.0,
              reframe: bool = False, conventional: bool = False, inlays=(), photo_stones: int | None = None):
    """The render_schedule.Piece of a job: its metal key, its kind, its stones and fills (`render_job` says how)."""
    import render_schedule as RS
    import seat_stones as SS
    material = stone_material or (gems[0].material if gems else "diamond")
    stones, seats_found = SS.fill(mesh, list(gems or []), material=gem_key(material), seats=seats, invent=invent_stones,
                                  **({"fills": [fill for _, fill, _ in inlays]} if inlays else {}),
                                  **({} if photo_stones is None else {"photo_stones": photo_stones}))
    return RS.Piece(mesh, stones, metal_key(metal, karat), kind or piece_kind(mesh), name, float(exposure), bool(reframe),
                    bool(conventional), seats_found, [(inlay_key(info), fill) for _, fill, info in inlays])


def render_job(mesh, gems, out_dir, metal: str = "yellow", karat=None, preset: str | None = None,
               exposure: float = 0.0, reframe: bool = False, turntable: int = 0, name: str = "design",
               kind: str | None = None, vision=None, stone_material: str | None = None, seats=None,
               options=OPTIONS, views: list | None = None, invent_stones: bool = True,
               conventional: bool = False, inlays=(), photo_stones: int | None = None) -> list[Path]:
    """The catalogue renders of a job on this machine (render_schedule.render_catalogue): the cast mesh + its
    `export.Stone` gems → two sets (ledger #53): out_dir/with_stones/render_01.png … (a gem in every seat) and
    out_dir/metal_only/render_01.png … (the metal with its seats, prongs and holes empty by design), hero first, plus
    render_report.json with every view's verdict, the design gate and the seat check (#194: seats found vs stones
    placed; an empty seat in the with-stones set is not catalogue). Pictures already there for the same build are kept.
    gems: the job's stone placements; when there are none, a stone of `stone_material` goes into every seat that
    `seat_stones.detect_seats` finds (designer STLs, uploads). `metal` is a job.py gold colour (yellow/rose/white), a
    render key or an export alloy key; `karat` picks the karat alloy. preset (or $JOB_RENDER_PRESET): one preset for
    every view; by default the schedule's own sizes, a 4000 px hero and 3000 px views. `exposure` and `reframe` come
    from the retry ladder. `vision`: see `vision_provider` (default $JOB_RENDER_VISION). invent_stones=False
    (engine/job.py, #285): only the job's own placements, a seat without one stays empty and fails the gate.
    conventional=True: the mesh is already in the engine/cad FRAME, so no pose guess (`frame_pose`: a flat piece is built
    face +Z, top +Y, and is stood up).
    turntable: frames of a turntable GIF, from the first option. inlays: the fills of the cells, as export takes them
    ((name, mesh, info)); they are drawn with the stones. photo_stones: the count on the order's photo; fewer gems
    than that are not catalogue (seat_stones.fill)."""
    import render_schedule as RS
    piece = job_piece(mesh, gems, metal, karat, name, kind, stone_material, seats, invent_stones, exposure, reframe,
                      conventional, inlays, photo_stones)
    preset = preset or os.environ.get("JOB_RENDER_PRESET") or None
    files, _ = RS.render_catalogue(piece, out_dir, vision_provider(vision), preset, options, views)
    if turntable:
        spin = piece.job(options[0], preset or RS.VIEW_PRESET, [RS.catalogue_shots(piece.kind)[0].view])
        spin.turntable = turntable
        with tempfile.TemporaryDirectory(prefix="turntable_") as work:
            rep = render(spin, work, judge=False)
            shutil.copyfile(Path(work) / rep["turntable"]["gif"], Path(out_dir) / options[0] / "turntable.gif")
    return files


def job_gate(views: list[dict], kind: str) -> dict:
    """render_job's gate: a hero-class view (HERO_VIEWS) is catalogue and at least JOB_MIN_VIEWS views are, so the
    approval page always has 6-8 catalogue images, hero first. approval_views: the hero, then the other catalogue
    views in render order, at most JOB_MAX_VIEWS."""
    ok = [v["view"] for v in views if v.get("verdict") == "catalogue"]
    hero = next((h for h in HERO_VIEWS.get(kind, ("hero",)) if h in ok), None)
    approval = ([hero] + [n for n in ok if n != hero])[:JOB_MAX_VIEWS] if hero else []
    passed = hero is not None and len(ok) >= JOB_MIN_VIEWS
    return {"verdict": "catalogue" if passed else "reject", "hero": hero, "approval_views": approval,
            "catalogue_views": len(ok), "rule": f"a hero view and >= {JOB_MIN_VIEWS} catalogue views"}


def load_job(path, metal: str, **kw) -> RenderJob:
    """A RenderJob from a mesh file (STL/GLB/OBJ/PLY), an export 3DM, or an export package folder
    (`*_metal.stl` + `*_manifest.json`)."""
    p = Path(path)
    stones: list = []
    if p.is_dir():
        stl = next(p.glob("*_metal.stl"))
        man = next(p.glob("*_manifest.json"), None)
        mesh = trimesh.load(stl, force="mesh")
        stones = stones_from_manifest(man) if man else []
    elif p.suffix.lower() == ".3dm":
        mesh, stones = load_3dm(p)
    else:
        mesh = trimesh.load(p, force="mesh")
        man = kw.pop("manifest", None)
        if man:
            stones = stones_from_manifest(man)
    kw.pop("manifest", None)
    return RenderJob(mesh, stones, metal, name=kw.pop("name", None) or p.stem, **kw)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("input", help="mesh (STL/GLB/OBJ/PLY), export .3dm, or export package folder")
    ap.add_argument("--metal", default="gold_yellow", help=f"{sorted(METALS)} (or an export alloy key)")
    ap.add_argument("--karat", help="14k/18k/21k/22k: the karat alloy of the --metal colour")
    ap.add_argument("--preset", default="final", choices=sorted(PRESETS))
    ap.add_argument("--kind", choices=sorted(VIEWS), help="default: detected from the geometry")
    ap.add_argument("--views", help="comma-separated view names (default: all for the kind)")
    ap.add_argument("--turntable", type=int, default=0, help="number of turntable frames (0 = none)")
    ap.add_argument("--manifest", help="export manifest JSON with stone placements (for a bare STL)")
    ap.add_argument("--name")
    ap.add_argument("--no-floor", action="store_true")
    ap.add_argument("--out", required=True)
    ap.add_argument("--keep-work", action="store_true")
    a = ap.parse_args(argv)
    job = load_job(a.input, metal_key(a.metal, a.karat), kind=a.kind, preset=a.preset, turntable=a.turntable, manifest=a.manifest,
                   views=a.views.split(",") if a.views else None, floor=False if a.no_floor else None, name=a.name)
    rep = render(job, a.out, keep_work=a.keep_work)
    for v in rep["views"]:
        print(f"{v['view']:20s} {v.get('verdict', ''):10s} {v['seconds'] or 0:7.1f}s  {'; '.join(v.get('failures', []))}")
    print(f"catalogue {rep.get('catalogue')}/{len(rep['views'])}, render {rep['render_s']} s → {a.out}")
    return rep


if __name__ == "__main__":
    main()
