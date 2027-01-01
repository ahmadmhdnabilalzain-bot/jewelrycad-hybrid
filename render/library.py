"""The render library (issue #296, ledger #58/#60): what Matrix Gold and Rhino (V-Ray / KeyShot) ship as their
material and studio libraries, rebuilt from free and legal sources only. Plain data plus the small amount of
colour math that turns it into renderer inputs; engine/render.py reads it, render/scene.py never imports it.

1. GOLD: the colour of every karat and colour we sell (ledger #38/#40: always gold; 18k, 21k, 22k, rarely 14k),
   from the MEASURED CIELAB of the standard gold colours, not from mixing the pure metals' optical constants.
2. GEMS: refractive index, dispersion (Abbe number) and body colour per stone type the customer can pick
   (ledger #43: diamond, lab diamond, cubic zirconia, moissanite, sapphire, ruby, emerald, pink looks).
3. STUDIOS: light-tent and catalogue softbox presets (a seamless sweep, softboxes, strip boxes and black flags,
   placed in the camera's frame so every view is lit the same way).
4. HDRIS: CC0 studio HDRIs from Poly Haven (polyhaven.com, licence CC0 1.0), fetched by the render runner.

Units: lengths in camera distances (studio rigs) or mm (sweep). Colours are linear Rec.709 / sRGB primaries.
"""
from __future__ import annotations

import math

import numpy as np

# ---------------------------------------------------------------------------------------------------------
# 1. Gold
# ---------------------------------------------------------------------------------------------------------
# Why measured colour: render.py used to mix the pure metals' complex refractive indices (Johnson & Christy 1972)
# by mass fraction. Optical constants of alloys do not mix linearly, and the result was an 18k yellow with
# F0 = (0.946, 0.789, 0.462): green/red 0.83, a lemon-olive gold that every dark reflection turned khaki (the
# founder's "Windows 98" look; render.py then had to pull the hue back in post with keep_hue / catalogue_tone).
# Gold colour is DEFINED by its measured CIELAB (ISO 8654, colours 0N-5N; D65, 10° observer, specular included),
# so that is what we render: CIELAB → linear sRGB is the alloy's normal-incidence reflectance F0.
#
# Sources (values as printed in them; reference only):
# - ISO 8654:2017 "Colours of gold alloys - Definition, range of colours and designation" (2N-18 pale yellow,
#   3N-18 yellow, 4N-18 pink, 5N-18 red; the CIELAB box of each colour).
# - D. P. Cretu & E. van der Lingen, "Coloured gold alloys", Gold Bulletin 32 (1999) 115-126.
# - R. M. German, M. M. Guzowski, D. C. Wright, "The colour of gold-silver-copper alloys", Gold Bulletin 13 (1980)
#   113-116 (the ternary colour map the karat entries below are read from).
# - Rhodium plate (white gold as sold): Rh F0 from Weaver et al., Physics Data 18-1 (1981).
# The CIELAB centre of each standard box is used. 21k and 22k are not ISO colours; they are the German et al.
# map's values for the casting compositions in engine/karat.py (21k 87.5 Au / 3.75 Ag / 8.75 Cu,
# 22k 91.6 / 5.0 / 3.4). These numbers are approximate to about ±1 ΔE (the boxes are ±1-2 wide); a factory
# colour chip is the final word, and analysis/RENDER_LIBRARY.md records where each value came from.
GOLD_LAB = {
    # (karat, colour): (L*, a*, b*)
    ("14k", "yellow"): (86.0, 1.0, 23.5),
    ("18k", "yellow"): (85.0, 3.0, 28.5),   # 3N-18, the standard 18k yellow
    ("21k", "yellow"): (85.0, 4.5, 32.0),
    ("22k", "yellow"): (84.5, 5.0, 34.0),
    ("14k", "rose"): (83.5, 8.0, 18.0),
    ("18k", "rose"): (83.0, 9.0, 19.0),     # 5N-18 red ("rose" in the trade)
    ("21k", "rose"): (83.5, 8.5, 23.0),
    ("22k", "rose"): (84.0, 8.0, 26.0),
    ("pale", "yellow"): (87.5, 1.5, 24.5),  # 2N-18
    ("pink", "rose"): (84.5, 6.5, 21.0),    # 4N-18
    ("rhodium", "white"): (89.0, 0.0, 1.5),
}
WHITE_BLUISH = 0.0  # rhodium reads neutral to very slightly warm; no blue cast

_XYZ_TO_SRGB = np.array([[3.2404542, -1.5371385, -0.4985314],
                         [-0.9692660, 1.8760108, 0.0415560],
                         [0.0556434, -0.2040259, 1.0572252]])
_D65 = (0.95047, 1.0, 1.08883)


def lab_to_linear_srgb(L: float, a: float, b: float) -> np.ndarray:
    fy = (L + 16) / 116
    fx, fz = fy + a / 500, fy - b / 200

    def f(t):
        return t ** 3 if t ** 3 > 0.008856 else (t - 16 / 116) / 7.787

    xyz = np.array([_D65[0] * f(fx), _D65[1] * f(fy), _D65[2] * f(fz)])
    return np.clip(_XYZ_TO_SRGB @ xyz, 0.0, 1.0)


def linear_srgb_to_lab(rgb) -> tuple[float, float, float]:
    xyz = np.linalg.solve(_XYZ_TO_SRGB, np.asarray(rgb, float))

    def f(t):
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116

    fx, fy, fz = (f(xyz[i] / _D65[i]) for i in range(3))
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


# Pure-metal complex refractive index (n, k) at ~650 / 550 / 450 nm (Johnson & Christy 1972; Rh: Weaver 1981).
# Used only for the SHAPE of the Fresnel curve (how the colour whitens towards grazing angles), `edge_tint`, applied to
# the measured F0. (The dominant metal's F82 / F0 per channel gave copper-red golds more blue than green at the edge, a
# violet rim.)
NK = {"au": ((0.166, 0.430, 1.400), (3.150, 2.455, 1.880)),
      "rh": ((2.200, 1.900, 1.600), (5.400, 4.900, 4.400))}


def conductor_fresnel(n, k, theta_deg: float) -> np.ndarray:
    """Unpolarised Fresnel reflectance of a conductor (n + ik) at incidence theta, per channel."""
    n, k = np.asarray(n, float), np.asarray(k, float)
    c = math.cos(math.radians(theta_deg))
    s2 = 1 - c * c
    a2b2 = np.sqrt((n * n - k * k - s2) ** 2 + 4 * n * n * k * k)
    a = np.sqrt(np.maximum((a2b2 + n * n - k * k - s2) / 2, 0))
    rs = (a2b2 + c * c - 2 * a * c) / (a2b2 + c * c + 2 * a * c)
    rp = rs * (a2b2 * c * c + s2 * s2 - 2 * a * c * s2) / (a2b2 * c * c + s2 * s2 + 2 * a * c * s2)
    return (rs + rp) / 2


F82_COS = 1 / 7  # cos(81.8 deg), where the F82 model takes its second reflectance (Kutz, Hasan, Edmondson 2021)


def schlick(f0, cos_theta: float) -> np.ndarray:
    f0 = np.asarray(f0, float)
    return f0 + (1 - f0) * (1 - cos_theta) ** 5


def edge_tint(metal: str) -> np.ndarray:
    """The "Edge Tint" of the F82 metal model: how far a real metal (NK) falls below Schlick's curve at 82 deg. The model
    MULTIPLIES the curve by it. Given the wanted reflectance itself instead (RENDER-12), 18k yellow reflected 0.80 / 0.57 /
    0.38 there, a brown rim on every edge; pure gold keeps within 2 % of the curve."""
    n, k = NK[metal]
    at82 = conductor_fresnel(n, k, math.degrees(math.acos(F82_COS)))
    return np.clip(at82 / schlick(conductor_fresnel(n, k, 0.0), F82_COS), 0.0, 1.0)


def f82_reflectance(f0, tint, cos_theta: float) -> np.ndarray:
    """What the renderer's F82 metal reflects at one angle (Cycles, "F82 Tint")."""
    at82 = schlick(f0, F82_COS)
    b = at82 * (1 - np.asarray(tint, float)) / (F82_COS * (1 - F82_COS) ** 6)
    return np.clip(schlick(f0, cos_theta) - b * cos_theta * (1 - cos_theta) ** 6, 0.0, 1.0)


def gold(karat: str, colour: str) -> dict:
    """{'f0', 'f82', 'edge_tint', 'lab', 'label'} for a karat ('14k'…'22k') and colour ('yellow', 'rose', 'white').
    edge_tint is the parent metal's (`edge_tint`), f82 the reflectance the alloy then has at 82 deg."""
    if colour == "white":
        lab = GOLD_LAB[("rhodium", "white")]
        base = "rh"
        label = f"{karat} white gold (rhodium plated)"
    else:
        lab = GOLD_LAB[(karat, colour)]
        base = "au"
        label = f"{karat} {colour} gold"
    f0 = lab_to_linear_srgb(*lab)
    tint = edge_tint(base)
    f82 = tint * schlick(f0, F82_COS)
    return {"f0": tuple(round(float(x), 4) for x in f0), "f82": tuple(round(float(x), 4) for x in f82),
            "edge_tint": tuple(round(float(x), 4) for x in tint), "lab": lab, "label": label}


# Polish: a mirror polish. 0.045 read satin on the smooth panther flank next to the old render (#296 local proofs); 0.025 with harder softbox edges reads polished.
POLISH_ROUGHNESS = 0.025

# The finish of a hand-polished casting, drawn by the shader (render/scene.py polish_normal), never in the geometry: a
# polishing wheel breaks every razor edge by a few hundredths of a millimetre and leaves the flats a micron or two off
FINISH = {"edge_mm": 0.05, "edge_samples": 4, "wave_mm": 1.6, "wave_um": 2.5}
# A jewellery light tent stands this far from the piece. An environment map is infinitely far away, so a flat band mirrored
# one single point of it, an even blank tone no photograph has; the shader adds the parallax of the real distance.
TENT_MM = 120.0

# ---------------------------------------------------------------------------------------------------------
# 2. Gems
# ---------------------------------------------------------------------------------------------------------
# n_D (589 nm) and Abbe number V = (n_D - 1) / (n_F - n_C). Diamond n_C/n_D/n_F 2.410/2.417/2.435 (GIA,
# V ≈ 55); the other Abbe numbers are from the B-G dispersions published by GIA and the gemmological tables
# (diamond 0.044, CZ 0.060, moissanite 0.104, corundum 0.018, beryl 0.014; C-F ≈ 0.6 x B-G), so
# CZ V ≈ 33, moissanite V ≈ 26, corundum V ≈ 71, beryl V ≈ 69. Moissanite is birefringent (0.043); rendered as
# its ordinary ray. Colour: the light that survives 1 mm of stone (Beer-Lambert absorption), `density` scales it.
# `absorb` is the light left after 1 mm at `density` 1, in a stone GEM_COLOUR_MM across. No channel may die out over the
# ~2.5 stone sizes a ray travels inside: with red and green at zero a sapphire glowed in the monitor's own blue.
# `fire`: the share of the stone's light rendered through the per-channel (dispersed) lobes; diamond-class
# stones get more, as their fire is what a catalogue shot shows. Pink looks (pink sapphire, morganite, pink
# CZ) are distinct: morganite is a pale peach-pink beryl, pink sapphire a saturated pink corundum.
GEM_COLOUR_MM = 8.0  # stones are matched by eye: a smaller stone of the same parcel is as deep in colour
GEMS = {
    "diamond": {"n": 2.417, "abbe": 55.0, "absorb": (1.0, 1.0, 1.0), "density": 0.0, "fire": 0.04},
    "lab_diamond": {"n": 2.417, "abbe": 55.0, "absorb": (1.0, 1.0, 1.0), "density": 0.0, "fire": 0.04},
    "cubic_zirconia": {"n": 2.17, "abbe": 33.0, "absorb": (1.0, 1.0, 1.0), "density": 0.0, "fire": 0.13},
    "moissanite": {"n": 2.648, "abbe": 26.0, "absorb": (1.0, 1.0, 0.975), "density": 0.05, "fire": 0.15},
    "sapphire": {"n": 1.766, "abbe": 71.0, "absorb": (0.55, 0.66, 0.9), "density": 0.8, "fire": 0.03},
    "ruby": {"n": 1.766, "abbe": 71.0, "absorb": (0.93, 0.58, 0.66), "density": 0.9, "fire": 0.03},
    "emerald": {"n": 1.577, "abbe": 69.0, "absorb": (0.7, 0.92, 0.8), "density": 0.8, "fire": 0.03},
    "pink_sapphire": {"n": 1.766, "abbe": 71.0, "absorb": (0.97, 0.74, 0.86), "density": 0.8, "fire": 0.03},
    "morganite": {"n": 1.585, "abbe": 69.0, "absorb": (0.985, 0.88, 0.87), "density": 0.6, "fire": 0.03},
    "pink_cz": {"n": 2.17, "abbe": 33.0, "absorb": (0.97, 0.55, 0.72), "density": 0.6, "fire": 0.10},
    # a pale peach-pink CZ (morganite's colour in CZ's optics): W2's "pale pink" ovals, champagne / peach CZ
    "peach_cz": {"n": 2.17, "abbe": 33.0, "absorb": (0.98, 0.72, 0.66), "density": 0.45, "fire": 0.10},
    "amethyst": {"n": 1.544, "abbe": 69.0, "absorb": (0.84, 0.72, 0.93), "density": 0.8, "fire": 0.02},
    "citrine": {"n": 1.544, "abbe": 69.0, "absorb": (0.97, 0.86, 0.55), "density": 0.8, "fire": 0.02},
    "aquamarine": {"n": 1.577, "abbe": 69.0, "absorb": (0.55, 0.85, 0.95), "density": 0.5, "fire": 0.02},
    "peridot": {"n": 1.654, "abbe": 55.0, "absorb": (0.86, 0.95, 0.55), "density": 0.7, "fire": 0.02},
    # the other stones of the knowledge tables (stone_policy.STONE_TYPES, knowledge/expert/stone_types): n_D and
    # dispersion from the gemmological tables, colour the trade's typical stone
    "yellow_diamond": {"n": 2.417, "abbe": 55.0, "absorb": (0.98, 0.90, 0.38), "density": 0.6, "fire": 0.10},
    "brown_diamond": {"n": 2.417, "abbe": 55.0, "absorb": (0.86, 0.66, 0.42), "density": 0.6, "fire": 0.09},
    "pink_diamond": {"n": 2.417, "abbe": 55.0, "absorb": (0.98, 0.74, 0.82), "density": 0.5, "fire": 0.10},
    "blue_diamond": {"n": 2.417, "abbe": 55.0, "absorb": (0.62, 0.80, 0.97), "density": 0.5, "fire": 0.10},
    "yellow_sapphire": {"n": 1.766, "abbe": 71.0, "absorb": (0.97, 0.80, 0.18), "density": 0.7, "fire": 0.03},
    "green_sapphire": {"n": 1.766, "abbe": 71.0, "absorb": (0.72, 0.88, 0.76), "density": 0.9, "fire": 0.03},
    "purple_sapphire": {"n": 1.766, "abbe": 71.0, "absorb": (0.84, 0.66, 0.92), "density": 0.9, "fire": 0.03},
    "orange_sapphire": {"n": 1.766, "abbe": 71.0, "absorb": (0.97, 0.8, 0.5), "density": 0.8, "fire": 0.03},
    "white_sapphire": {"n": 1.766, "abbe": 71.0, "absorb": (1.0, 1.0, 1.0), "density": 0.0, "fire": 0.05},
    "spinel": {"n": 1.718, "abbe": 60.0, "absorb": (0.94, 0.6, 0.68), "density": 0.8, "fire": 0.04},
    "blue_spinel": {"n": 1.728, "abbe": 60.0, "absorb": (0.62, 0.74, 0.91), "density": 0.8, "fire": 0.04},
    "pink_spinel": {"n": 1.718, "abbe": 60.0, "absorb": (0.97, 0.72, 0.82), "density": 0.8, "fire": 0.04},
    "green_spinel": {"n": 1.728, "abbe": 60.0, "absorb": (0.7, 0.9, 0.8), "density": 0.9, "fire": 0.04},
    "white_spinel": {"n": 1.728, "abbe": 60.0, "absorb": (1.0, 1.0, 1.0), "density": 0.0, "fire": 0.05},
    "garnet": {"n": 1.760, "abbe": 48.0, "absorb": (0.66, 0.05, 0.06), "density": 1.2, "fire": 0.03},
    "rhodolite": {"n": 1.760, "abbe": 48.0, "absorb": (0.9, 0.55, 0.74), "density": 1.0, "fire": 0.03},
    "spessartine": {"n": 1.800, "abbe": 48.0, "absorb": (0.97, 0.78, 0.45), "density": 0.8, "fire": 0.04},
    "tsavorite": {"n": 1.740, "abbe": 44.0, "absorb": (0.66, 0.93, 0.7), "density": 0.9, "fire": 0.04},
    "demantoid": {"n": 1.888, "abbe": 26.0, "absorb": (0.8, 0.95, 0.62), "density": 0.8, "fire": 0.12},
    "tanzanite": {"n": 1.695, "abbe": 40.0, "absorb": (0.72, 0.68, 0.94), "density": 0.8, "fire": 0.03},
    "topaz": {"n": 1.620, "abbe": 74.0, "absorb": (1.0, 1.0, 1.0), "density": 0.0, "fire": 0.03},
    "blue_topaz": {"n": 1.620, "abbe": 74.0, "absorb": (0.42, 0.80, 0.96), "density": 0.6, "fire": 0.03},
    "pink_topaz": {"n": 1.620, "abbe": 74.0, "absorb": (0.97, 0.58, 0.68), "density": 0.6, "fire": 0.03},
    "yellow_topaz": {"n": 1.620, "abbe": 74.0, "absorb": (0.97, 0.70, 0.22), "density": 0.6, "fire": 0.03},
    "rose_quartz": {"n": 1.544, "abbe": 69.0, "absorb": (0.97, 0.76, 0.80), "density": 0.5, "fire": 0.02},
    "green_quartz": {"n": 1.544, "abbe": 69.0, "absorb": (0.60, 0.86, 0.58), "density": 0.5, "fire": 0.02},
    "rock_crystal": {"n": 1.544, "abbe": 69.0, "absorb": (1.0, 1.0, 1.0), "density": 0.0, "fire": 0.02},
    "smoky_quartz": {"n": 1.544, "abbe": 69.0, "absorb": (0.62, 0.46, 0.32), "density": 0.7, "fire": 0.02},
    "tourmaline": {"n": 1.624, "abbe": 60.0, "absorb": (0.66, 0.88, 0.74), "density": 0.9, "fire": 0.03},
    "pink_tourmaline": {"n": 1.624, "abbe": 60.0, "absorb": (0.96, 0.7, 0.8), "density": 0.8, "fire": 0.03},
    "blue_tourmaline": {"n": 1.624, "abbe": 60.0, "absorb": (0.55, 0.92, 0.94), "density": 0.7, "fire": 0.03},
    "alexandrite": {"n": 1.746, "abbe": 71.0, "absorb": (0.7, 0.86, 0.8), "density": 0.9, "fire": 0.03},
    "chrysoberyl": {"n": 1.746, "abbe": 71.0, "absorb": (0.88, 0.84, 0.26), "density": 0.7, "fire": 0.03},
    "zircon": {"n": 1.950, "abbe": 41.0, "absorb": (0.55, 0.86, 0.95), "density": 0.5, "fire": 0.10},
    "apatite": {"n": 1.634, "abbe": 80.0, "absorb": (0.24, 0.76, 0.84), "density": 0.7, "fire": 0.02},
    "amber": {"n": 1.540, "abbe": 60.0, "absorb": (0.93, 0.52, 0.08), "density": 0.6, "fire": 0.02},
    # opaque and translucent stones: a polished body with a diffuse colour (linear), no light through it.
    # `sheen`: thickness (nm) of the film that gives nacre and opal their orient
    "onyx": {"n": 1.540, "body": (0.004, 0.004, 0.005), "roughness": 0.06},
    # its level bands show as rings on a round cabochon: (share of the half width, linear colour) from the middle out,
    # read on the Met's photo DP-12990-011; `body` is their mean, for a renderer that draws one colour
    "banded_agate": {"n": 1.540, "body": (0.27, 0.23, 0.22), "roughness": 0.06, "rings": (
        (0.00, (0.030, 0.008, 0.004)), (0.42, (0.030, 0.008, 0.004)), (0.53, (0.055, 0.016, 0.007)), (0.60, (0.11, 0.040, 0.016)),
        (0.63, (0.20, 0.080, 0.035)), (0.655, (0.86, 0.86, 0.87)), (0.835, (0.86, 0.86, 0.87)), (0.848, (0.16, 0.060, 0.018)),
        (0.880, (0.16, 0.060, 0.018)), (0.895, (0.78, 0.81, 0.84)), (1.00, (0.76, 0.80, 0.84)))},
    "black_diamond": {"n": 2.417, "body": (0.008, 0.008, 0.009), "roughness": 0.03},
    "hematite": {"n": 2.900, "body": (0.020, 0.020, 0.023), "roughness": 0.08},
    "pearl": {"n": 1.530, "body": (0.86, 0.80, 0.73), "roughness": 0.22, "translucent": 0.25, "sheen": 330.0},
    "mother_of_pearl": {"n": 1.530, "body": (0.82, 0.80, 0.76), "roughness": 0.16, "translucent": 0.15, "sheen": 420.0},
    "opal": {"n": 1.450, "body": (0.74, 0.78, 0.80), "roughness": 0.05, "translucent": 0.35, "sheen": 520.0},
    "black_opal": {"n": 1.450, "body": (0.020, 0.045, 0.085), "roughness": 0.05, "sheen": 520.0},
    "fire_opal": {"n": 1.450, "abbe": 60.0, "absorb": (0.98, 0.40, 0.06), "density": 0.7, "fire": 0.02},
    "moonstone": {"n": 1.520, "body": (0.70, 0.74, 0.82), "roughness": 0.08, "translucent": 0.40, "sheen": 280.0},
    "turquoise": {"n": 1.610, "body": (0.045, 0.47, 0.50), "roughness": 0.18},
    "malachite": {"n": 1.750, "body": (0.008, 0.20, 0.075), "roughness": 0.10},
    "lapis_lazuli": {"n": 1.500, "body": (0.012, 0.030, 0.21), "roughness": 0.14},
    "coral": {"n": 1.490, "body": (0.70, 0.085, 0.045), "roughness": 0.16},
    "carnelian": {"n": 1.535, "body": (0.42, 0.060, 0.012), "roughness": 0.08, "translucent": 0.15},
    "jade": {"n": 1.660, "body": (0.050, 0.33, 0.10), "roughness": 0.10, "translucent": 0.20},
}
GEM_ALIASES = {"cz": "cubic_zirconia", "zirconia": "cubic_zirconia", "lab_grown_diamond": "lab_diamond",
               "lab_grown": "lab_diamond", "pink": "pink_sapphire", "pink_zirconia": "pink_cz",
               "champagne_cz": "peach_cz", "white_diamond": "diamond", "champagne_diamond": "brown_diamond",
               "black_onyx": "onyx", "almandine": "garnet", "pyrope": "garnet", "red_garnet": "garnet",
               "orange_garnet": "spessartine", "green_garnet": "tsavorite", "grossular": "tsavorite",
               "purple_garnet": "rhodolite", "red_spinel": "spinel", "paraiba": "blue_tourmaline",
               "green_tourmaline": "tourmaline", "white_topaz": "topaz", "blue_sapphire": "sapphire",
               "green_emerald": "emerald", "purple_amethyst": "amethyst", "yellow_amethyst": "citrine",
               "pink_amethyst": "rose_quartz", "green_amethyst": "green_quartz", "white_amethyst": "rock_crystal",
               "quartz": "rock_crystal", "jadeite": "jade", "nephrite": "jade", "lapis": "lapis_lazuli",
               "white_opal": "opal", "blue_tanzanite": "tanzanite", "green_peridot": "peridot",
               "blue_aquamarine": "aquamarine", "red_ruby": "ruby", "pink_ruby": "pink_sapphire",
               "red_sapphire": "ruby", "purple_tanzanite": "tanzanite",
               # the names engine/stone_policy.py gives the order's stone types
               "diamond_natural": "diamond", "diamond_lab": "lab_diamond", "lab_corundum": "sapphire",
               "spinel_lab": "spinel"}
# wavelengths of the three render channels (nm) and of the Abbe lines
_WL = (610.0, 550.0, 465.0)
_C, _D, _F = 656.3, 589.3, 486.1


def gem_iors(n_d: float, abbe: float) -> tuple[float, float, float]:
    """Per-channel IOR from n_D and V with a two-term Cauchy fit n(λ) = A + B / λ² through n_D and n_F - n_C."""
    dn = (n_d - 1) / abbe
    B = dn / (1 / _F ** 2 - 1 / _C ** 2)
    A = n_d - B / _D ** 2
    return tuple(round(A + B / w ** 2, 4) for w in _WL)


def gem_key(name: str) -> str:
    """The GEMS key of a stone's material name. A stone this library does not know is an error: it used to render as a
    diamond, a picture of a piece nobody ordered (RENDER-09)."""
    k = str(name or "").lower().strip().replace(" ", "_").replace("-", "_")
    k = GEM_ALIASES.get(k, k)
    if k not in GEMS:
        raise ValueError(f"no render material for the stone {name!r}; add it to GEMS in render/library.py. "
                         f"Known: {sorted(GEMS)}")
    return k


def coloured_gem(stone_type: str, colour: str) -> str | None:
    """The GEMS key of `stone_type` in `colour`, when the stone comes in that colour ("garnet", "green": tsavorite)."""
    base = GEM_ALIASES.get(stone_type, stone_type)
    if colour == "white" and GEMS.get(base, {}).get("density") == 0.0:
        return base  # clear as it is (a lab diamond stays one)
    named = f"{colour}_{base.removeprefix('lab_')}"
    named = GEM_ALIASES.get(named, named)
    return named if named in GEMS else None


def gem(name: str) -> dict:
    """A stone's material: a clear stone (`ior` per channel, `absorb`, `fire`) or an opaque one (`body`)."""
    k = gem_key(name)
    g = GEMS[k]
    return {**g, "key": k} if "body" in g else {**g, "ior": gem_iors(g["n"], g["abbe"]), "key": k}


# ---------------------------------------------------------------------------------------------------------
# 3. Studios: light tent and catalogue softboxes
# ---------------------------------------------------------------------------------------------------------
# How a jewellery catalogue shot is lit (and how Matrix Gold's "Studio" scenes and KeyShot's "Three Panels Tilted"
# environment are built): the piece sits on a white seamless sweep inside a light tent; large diffused panels
# above and at the sides give the long white reflections that model polished metal, black flags between them give
# the dark bands that make it read as polished (gold without dark reflections reads as flat yellow plastic), and
# a weak fill near the lens keeps the faces turned to the camera from going black. The stones see a bright tent
# with dark sectors (the photographer's black cards), which is what gives a diamond its white/black contrast.
#
# Cards ("card": True) are what the metal and stones MIRROR: emitters only reflection and refraction rays see
# (level = radiance relative to the sweep's white). Lamps ("lamp": True) light the sweep and cast the shadows,
# and the metal does not see them. Positions in the camera frame (x right, y up, z towards the camera), in
# camera distances; size (w, h) likewise; soft = edge fade as a fraction of the half-size per axis.
# Each studio is an environment map painted with these elements (degrees; az = horizontal angle from the camera's
# own direction, + towards the camera's right; el = elevation above the table), levels relative to the sweep's
# white (1.0 = as bright as the lit paper), soft = edge fade in degrees:
#   ("base", (below, horizon, zenith))         the tent's walls and the table, by elevation
#   ("rect", az0, az1, el0, el1, level, soft[, fall])  a softbox, strip box or black flag (az wraps)
#   ("disc", az, el, radius, level, soft[, fall])      an octabox, or the dark lens of the camera
#   ("grade", az_half, el, el_half, soft, ramp, k)     the card in front, graded: times 1-k to 1+k from el-ramp to el+ramp
#   ("card", az, az_half, el0, el1, level, soft)      a light card: raises what is darker to `level`, dims nothing
# fall: the share of its level a box loses from its hot centre to its rim. An evenly lit panel turned every flat face
# of a band into one blank white area; a real softbox falls off, and the face shows a gradient.
# plus lamps that light only the sweep (the shadow under the piece); the metal never sees them.
STUDIOS = {
    # the default: a light tent with three tilted panels (top, left, right), a rim strip behind, black flags
    # between them and a dark floor band, as KeyShot's "Three Panels Tilted" / a jewellery light tent
    "tent": {
        "label": "light tent: three tilted panels, rim strip, black flags",
        "env": [
            ("base", (0.03, 0.05, 0.16)),
            ("disc", -20.0, 70.0, 32.0, 14.0, 6.0, 0.65),           # overhead octabox, slightly camera-left
            ("rect", -112.0, -56.0, -30.0, 58.0, 9.5, 5.0, 0.7),  # left panel, down to the table
            ("rect", 56.0, 104.0, -30.0, 52.0, 11.0, 5.0, 0.7),    # right panel, down to the table
            ("rect", 140.0, 220.0, 14.0, 34.0, 6.0, 4.0, 0.5),      # rim strip behind the piece
            ("rect", 115.0, 245.0, -25.0, 12.0, 1.4, 14.0),  # the tent's back wall, softly lit
            ("rect", -34.0, 34.0, -34.0, 42.0, 3.4, 16.0, 0.8),  # front fill: the white card around the lens, to the table
            ("rect", -180.0, 180.0, -90.0, -34.0, 1.2, 12.0),  # the white table under and around the piece
            ("disc", 0.0, 22.0, 6.0, 0.5, 5.0),              # the camera's dark lens
            # light running to dark across what a face square to the lens mirrors (a front view's flat side face
            # rendered one even tan under the plain card: metal_contrast 0.08)
            ("grade", 30.0, 2.0, 30.0, 8.0, 12.0, 0.6),
            # two light cards, in front and round the sides and back: between the softboxes the tent mirrored 0.05, and a
            # flat polished face turned into it read as dark olive-brown gold (V 0.4). The metals keep their hue at any
            # brightness, so only light mends it. Dimmer than this a face goes dark again, brighter the metal goes flat
            ("card", 0.0, 75.0, -34.0, 90.0, 0.3, 8.0),
            ("card", 180.0, 110.0, -34.0, 90.0, 0.45, 8.0),
            # the two black flags, behind the piece low and high: a face mirrors them only at a grazing angle, so they
            # draw the dark edges polished metal has and never fill a face that looks at the lens. The low one stops under
            # the horizon: reaching 10 degrees it filled the top face of a bar seen from low down, which read as black
            ("rect", 135.0, 225.0, -34.0, -4.0, 0.04, 8.0),
            ("rect", 130.0, 230.0, 55.0, 90.0, 0.04, 8.0),
        ],
        "lamps": [
            {"name": "lamp_key", "pos": (-0.25, 1.3, 0.35), "size": (0.6, 0.6), "power": 1.0},
            {"name": "lamp_fill", "pos": (0.6, 0.4, 1.0), "size": (1.0, 1.0), "power": 0.35},
        ],
        # what rays leaving a stone see: the same tent, its panels brighter (the photographer's white cards
        # around a diamond); dark sectors kept, so facets alternate white and black
        "gem_gain": 1.8, "gem_sectors": 12, "gem_dark": 0.08,
        "diffuse_strength": 0.25,  # how much of the tent lights the sweep (the rest: the lamps, for the shadow)
    },
}
SWEEP_WHITE = 1.6  # the lit sweep's linear radiance with the lamps below (measured on the probe render)
ENV_REF_EL = 22.0  # the map is authored as seen from a camera at elevation 22° (render.py WORLD_REF_VIEW)


HOT_CORE = 0.6  # radius of a softbox's hot centre, as a share of its half-size


def _smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def tent_envmap(studio: str = "tent", width: int = 2048) -> np.ndarray:
    """(H, W, 3) linear equirectangular map of a studio, rows bottom to top (Blender image order), in Blender's
    world convention (u = 0.5 - atan2(y, x) / 2π, v = 0.5 + elevation / π), authored for a camera at azimuth 0
    (on -Y, looking +Y) and elevation ENV_REF_EL; engine/render.py turns it with every camera."""
    H, W = width // 2, width
    u = (np.arange(W) + 0.5) / W
    v = (np.arange(H) + 0.5) / H
    phi = (0.5 - u) * 2 * np.pi  # atan2(y, x)
    el = np.degrees((v - 0.5) * np.pi)[:, None] * np.ones((1, W))
    # horizontal angle from the camera's direction (-Y), + towards camera right (+X)
    x, y = np.cos(phi), np.sin(phi)
    az = np.degrees(np.arctan2(x, -y))[None, :] * np.ones((H, 1))
    img = np.zeros((H, W))
    for e in STUDIOS[studio]["env"]:
        if e[0] == "base":
            lo, mid, hi = e[1]
            img[:] = np.where(el < 0, lo + (mid - lo) * _smooth(1 + el / 25.0), mid + (hi - mid) * _smooth(el / 70.0))
            continue
        if e[0] == "grade":
            _, half, ec, eh, soft, ramp, k = e
            m = np.clip(1 - (np.abs(az) - half + 4) / soft, 0, 1) * np.clip(1 - (np.abs(el - ec) - eh + 4) / soft, 0, 1)
            img *= 1 + m * k * np.clip((el - ec) / ramp, -1, 1)
            continue
        if e[0] == "card":
            _, c, hw, e0, e1, lvl, soft = e
            d = np.abs((az - c + 180) % 360 - 180)
            w = _smooth((hw - d) / soft + 0.5) * _smooth(((e1 - e0) / 2 - np.abs(el - (e0 + e1) / 2)) / soft + 0.5)
            img = np.maximum(img, lvl * w)
            continue
        if e[0] == "rect":
            _, a0, a1, e0, e1, lvl, soft, *fall = e
            c, hw = (a0 + a1) / 2, (a1 - a0) / 2
            d = np.abs((az - c + 180) % 360 - 180)
            fa = np.ones_like(az) if hw == 180.0 else _smooth((hw - d) / soft + 0.5)
            ec, eh = (e0 + e1) / 2, (e1 - e0) / 2
            fe = _smooth((eh - np.abs(el - ec)) / soft + 0.5)
            w = fa * fe
            r2 = (d / hw) ** 2 + ((el - ec) / eh) ** 2
        else:
            _, a, e_, rad, lvl, soft, *fall = e
            # angular distance between (az, el) and (a, e_)
            p1, p2 = np.radians(el), np.radians(e_)
            dl = np.radians(az - a)
            cosd = np.sin(p1) * np.sin(p2) + np.cos(p1) * np.cos(p2) * np.cos(dl)
            d = np.degrees(np.arccos(np.clip(cosd, -1, 1)))
            w = _smooth((rad - d) / soft + 0.5)
            r2 = (d / rad) ** 2
        img = img * (1 - w) + lvl * (1 - (fall[0] if fall else 0.0) * (1 - np.exp(-r2 / HOT_CORE ** 2))) * w
    return np.repeat((img * SWEEP_WHITE)[..., None], 3, axis=2).astype(np.float32)


DEFAULT_STUDIO = "tent"

# The sweep, in units of the piece's size (largest extent) except albedo/coat. Wall `wall` behind the piece.
CYC = {"width": 30.0, "depth": 12.0, "height": 14.0, "radius": 4.0, "wall": 6.0, "albedo": 0.85, "coat": 0.6,
       "coat_roughness": 0.04, "glossy": False}
# the sweep's white in the final image (display value of its unshadowed median), a Matrix-style light grey-white
BACKGROUND_DISPLAY = 0.945

# ---------------------------------------------------------------------------------------------------------
# 4. CC0 studio HDRIs (Poly Haven, licence CC0 1.0: polyhaven.com/license). Fetched by the render runner into
# $JEWELRY_HDRI_DIR; never committed (size) and never needed for the default procedural tent. Each is a real
# photographic studio, used as a low-weight layer under the cards so reflections carry a real studio's detail.
# ---------------------------------------------------------------------------------------------------------
HDRI_URL = "https://dl.polyhaven.org/file/ph-assets/HDRIs/exr/2k/{slug}_2k.exr"
HDRIS = {
    "studio_small_09": "octaboxes on a white infinity cyc, medium contrast",
    "studio_small_08": "large softboxes and octaboxes, low contrast, wraparound",
    "studio_small_03": "umbrella softbox and ceiling lamp, high contrast, deep blacks",
    "white_home_studio": "softbox and umbrella, neutral",
}
