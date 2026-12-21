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
# Used only for the SHAPE of the Fresnel curve (how the colour whitens towards grazing angles): F82 / F0 per
# channel of the dominant metal, applied to the measured F0.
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


def gold(karat: str, colour: str) -> dict:
    """{'f0', 'f82', 'lab', 'label'} for a karat ('14k'…'22k') and colour ('yellow', 'rose', 'white')."""
    if colour == "white":
        lab = GOLD_LAB[("rhodium", "white")]
        base = "rh"
        label = f"{karat} white gold (rhodium plated)"
    else:
        lab = GOLD_LAB[(karat, colour)]
        base = "au"
        label = f"{karat} {colour} gold"
    f0 = lab_to_linear_srgb(*lab)
    n, k = NK[base]
    ratio = conductor_fresnel(n, k, 82.0) / conductor_fresnel(n, k, 0.0)
    f82 = np.clip(f0 * ratio, 0, 1)
    return {"f0": tuple(round(float(x), 4) for x in f0), "f82": tuple(round(float(x), 4) for x in f82),
            "lab": lab, "label": label}


# Polish: a mirror polish. 0.045 read satin on the smooth panther flank next to the old render (#296 local proofs); 0.025 with harder softbox edges reads polished.
POLISH_ROUGHNESS = 0.025

# ---------------------------------------------------------------------------------------------------------
# 2. Gems
# ---------------------------------------------------------------------------------------------------------
# n_D (589 nm) and Abbe number V = (n_D - 1) / (n_F - n_C). Diamond n_C/n_D/n_F 2.410/2.417/2.435 (GIA,
# V ≈ 55); the other Abbe numbers are from the B-G dispersions published by GIA and the gemmological tables
# (diamond 0.044, CZ 0.060, moissanite 0.104, corundum 0.018, beryl 0.014; C-F ≈ 0.6 x B-G), so
# CZ V ≈ 33, moissanite V ≈ 26, corundum V ≈ 71, beryl V ≈ 69. Moissanite is birefringent (0.043); rendered as
# its ordinary ray. Colour: the light that survives 1 mm of stone (Beer-Lambert absorption), `density` scales it.
# `fire`: the share of the stone's light rendered through the per-channel (dispersed) lobes; diamond-class
# stones get more, as their fire is what a catalogue shot shows. Pink looks (pink sapphire, morganite, pink
# CZ) are distinct: morganite is a pale peach-pink beryl, pink sapphire a saturated pink corundum.
GEMS = {
    "diamond": {"n": 2.417, "abbe": 55.0, "absorb": (1.0, 1.0, 1.0), "density": 0.0, "fire": 0.30},
    "lab_diamond": {"n": 2.417, "abbe": 55.0, "absorb": (1.0, 1.0, 1.0), "density": 0.0, "fire": 0.30},
    "cubic_zirconia": {"n": 2.17, "abbe": 33.0, "absorb": (1.0, 1.0, 1.0), "density": 0.0, "fire": 0.36},
    "moissanite": {"n": 2.648, "abbe": 26.0, "absorb": (1.0, 1.0, 0.975), "density": 0.05, "fire": 0.42},
    "sapphire": {"n": 1.766, "abbe": 71.0, "absorb": (0.10, 0.25, 0.88), "density": 1.1, "fire": 0.10},
    "ruby": {"n": 1.766, "abbe": 71.0, "absorb": (0.88, 0.04, 0.14), "density": 1.1, "fire": 0.10},
    "emerald": {"n": 1.577, "abbe": 69.0, "absorb": (0.12, 0.72, 0.32), "density": 0.9, "fire": 0.08},
    "pink_sapphire": {"n": 1.766, "abbe": 71.0, "absorb": (0.95, 0.42, 0.66), "density": 0.7, "fire": 0.10},
    "morganite": {"n": 1.585, "abbe": 69.0, "absorb": (0.98, 0.70, 0.68), "density": 0.6, "fire": 0.08},
    "pink_cz": {"n": 2.17, "abbe": 33.0, "absorb": (0.97, 0.55, 0.72), "density": 0.6, "fire": 0.30},
    # a pale peach-pink CZ (morganite's colour in CZ's optics): W2's "pale pink" ovals, champagne / peach CZ
    "peach_cz": {"n": 2.17, "abbe": 33.0, "absorb": (0.98, 0.72, 0.66), "density": 0.45, "fire": 0.30},
    "amethyst": {"n": 1.544, "abbe": 69.0, "absorb": (0.60, 0.25, 0.80), "density": 0.7, "fire": 0.06},
    "citrine": {"n": 1.544, "abbe": 69.0, "absorb": (0.95, 0.65, 0.15), "density": 0.6, "fire": 0.06},
    "aquamarine": {"n": 1.577, "abbe": 69.0, "absorb": (0.55, 0.85, 0.95), "density": 0.5, "fire": 0.06},
    "peridot": {"n": 1.654, "abbe": 55.0, "absorb": (0.55, 0.85, 0.15), "density": 0.6, "fire": 0.06},
}
GEM_ALIASES = {"cz": "cubic_zirconia", "zirconia": "cubic_zirconia", "lab_grown_diamond": "lab_diamond",
               "lab_grown": "lab_diamond", "pink": "pink_sapphire", "pink_zirconia": "pink_cz",
               "champagne_cz": "peach_cz"}
# wavelengths of the three render channels (nm) and of the Abbe lines
_WL = (610.0, 550.0, 465.0)
_C, _D, _F = 656.3, 589.3, 486.1


def gem_iors(n_d: float, abbe: float) -> tuple[float, float, float]:
    """Per-channel IOR from n_D and V with a two-term Cauchy fit n(λ) = A + B / λ² through n_D and n_F - n_C."""
    dn = (n_d - 1) / abbe
    B = dn / (1 / _F ** 2 - 1 / _C ** 2)
    A = n_d - B / _D ** 2
    return tuple(round(A + B / w ** 2, 4) for w in _WL)


def gem(name: str) -> dict:
    k = (name or "diamond").lower().replace(" ", "_").replace("-", "_")
    k = GEM_ALIASES.get(k, k)
    g = GEMS.get(k, GEMS["diamond"])
    return {**g, "ior": gem_iors(g["n"], g["abbe"]), "key": k if k in GEMS else "diamond"}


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
#   ("rect", az0, az1, el0, el1, level, soft)  a softbox, strip box or black flag (az wraps)
#   ("disc", az, el, radius, level, soft)      an octabox, or the dark lens of the camera
# plus lamps that light only the sweep (the shadow under the piece); the metal never sees them.
STUDIOS = {
    # the default: a light tent with three tilted panels (top, left, right), a rim strip behind, black flags
    # between them and a dark floor band, as KeyShot's "Three Panels Tilted" / a jewellery light tent
    "tent": {
        "label": "light tent: three tilted panels, rim strip, black flags",
        "env": [
            ("base", (0.03, 0.05, 0.16)),
            ("disc", -20.0, 70.0, 30.0, 9.0, 4.0),           # overhead octabox, slightly camera-left
            ("rect", -110.0, -58.0, -30.0, 58.0, 6.0, 3.5),  # left panel, down to the table
            ("rect", 58.0, 102.0, -30.0, 52.0, 7.5, 3.5),   # right panel, down to the table
            ("rect", 140.0, 220.0, 14.0, 34.0, 4.0, 3.0),    # rim strip behind the piece
            ("rect", 115.0, 245.0, -25.0, 12.0, 0.9, 14.0),  # the tent's back wall, softly lit
            ("rect", -30.0, 30.0, -34.0, 38.0, 0.38, 14.0),   # front fill: the white card around the lens, to the table
            ("rect", -180.0, 180.0, -90.0, -34.0, 0.38, 12.0),  # the white table under and around the piece
            ("disc", 0.0, 22.0, 6.0, 0.12, 4.0),             # the camera's dark lens
        ],
        "lamps": [
            {"name": "lamp_key", "pos": (-0.25, 1.3, 0.35), "size": (0.6, 0.6), "power": 1.0},
            {"name": "lamp_fill", "pos": (0.6, 0.4, 1.0), "size": (1.0, 1.0), "power": 0.35},
        ],
        # what rays leaving a stone see: the same tent, its panels brighter (the photographer's white cards
        # around a diamond); dark sectors kept, so facets alternate white and black
        "gem_gain": 2.6, "gem_sectors": 12, "gem_dark": 0.08,
        "diffuse_strength": 0.25,  # how much of the tent lights the sweep (the rest: the lamps, for the shadow)
    },
}
SWEEP_WHITE = 1.6  # the lit sweep's linear radiance with the lamps below (measured on the probe render)
ENV_REF_EL = 22.0  # the map is authored as seen from a camera at elevation 22° (render.py WORLD_REF_VIEW)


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
        if e[0] == "rect":
            _, a0, a1, e0, e1, lvl, soft = e
            if a0 == -180.0 and a1 == 180.0:
                fa = np.ones_like(az)
            else:
                c, hw = (a0 + a1) / 2, (a1 - a0) / 2
                d = np.abs((az - c + 180) % 360 - 180)
                fa = _smooth((hw - d) / soft + 0.5)
            ec, eh = (e0 + e1) / 2, (e1 - e0) / 2
            fe = _smooth((eh - np.abs(el - ec)) / soft + 0.5)
            w = fa * fe
        else:
            _, a, e_, rad, lvl, soft = e
            # angular distance between (az, el) and (a, e_)
            p1, p2 = np.radians(el), np.radians(e_)
            dl = np.radians(az - a)
            cosd = np.sin(p1) * np.sin(p2) + np.cos(p1) * np.cos(p2) * np.cos(dl)
            d = np.degrees(np.arccos(np.clip(cosd, -1, 1)))
            w = _smooth((rad - d) / soft + 0.5)
        img = img * (1 - w) + lvl * w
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
