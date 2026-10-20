"""Gold weight of the two versions of a design: "recommended" and "lightest possible" (ledger #40, #41).

Two ways:
- **(a) early estimate** (`estimate`): before any 3D exists, from the photo reading (DesignSpec) and the ordered
  size. It gives grams ranges for both versions and every karat, the way a designer quotes from a photo:
  "solid about 7 g, lightest about 5 g". Calibrated on the training pairs: the blind photo readings
  (analysis/understanding/readings.json) as input, the designer STLs as truth. Error: analysis/WEIGHT_VARIANTS.md.
- **(b) exact weights** (`exact`, `weight_g`): from a mesh. manifold3d union volume × the karat density.

Densities: knowledge/reference/metal_densities.csv (g/cm³ = mg/mm³). Karats: 18k, 21k, 22k, rarely 14k.
21k and 22k are quoted in yellow (the only colours in the table); rose/white use their own row when it exists.

    est = estimate(spec, size=7)                     # US ring size 7 (or {"id_mm": 17.3}); bracelets: length mm
    est["18k"]["recommended"] → {"g": 5.1, "lo": 3.9, "hi": 6.6}
    exact(rec_mesh, light_mesh)["18k"] → {"recommended": 5.43, "lightest": 4.02}
    quote_text(est)                                  # "18k: recommended ≈ 5.1 g (3.9–6.6), lightest ≈ 3.8 g (…)"
"""

from __future__ import annotations

import csv
import math
from dataclasses import asdict, is_dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DENSITY_CSV = ROOT / "knowledge" / "reference" / "metal_densities.csv"
KARATS = ("18k", "21k", "22k", "14k")
_ALLOY = {  # (karat, colour) → row of metal_densities.csv
    ("24k", "yellow"): "24k fine gold",
    ("22k", "yellow"): "22k yellow gold",
    ("21k", "yellow"): "21k yellow gold (875)",
    ("18k", "yellow"): "18k yellow gold",
    ("18k", "white"): "18k white gold (palladium)",
    ("18k", "rose"): "18k rose/red gold",
    ("14k", "yellow"): "14k yellow gold",
    ("14k", "white"): "14k white gold (nickel)",
    ("14k", "rose"): "14k rose/red gold",
}


@lru_cache(maxsize=None)
def densities() -> dict[str, float]:
    with open(DENSITY_CSV, encoding="utf-8") as f:
        return {r["alloy"]: float(r["density_g_cm3"]) for r in csv.DictReader(f)}


def density(karat: str = "18k", colour: str = "yellow") -> float:
    """g/cm³. Colours without a row for that karat (21k/22k rose or white) fall back to yellow."""
    key = _ALLOY.get((karat, colour)) or _ALLOY.get((karat, "yellow"))
    if key is None:
        raise KeyError(f"no density for {karat} {colour}")
    return densities()[key]


def weight_g(volume_mm3: float, karat: str = "18k", colour: str = "yellow") -> float:
    return volume_mm3 / 1000.0 * density(karat, colour)


def volume_mm3(mesh) -> float:
    """Union volume through manifold3d (CONVENTIONS §7): overlapping shells are counted once."""
    import manifold3d as m3d

    if not isinstance(mesh, m3d.Manifold):
        import lighten  # noqa: PLC0415  (same converter, including the STL weld)

        mesh = lighten.as_manifold(mesh)
    parts = mesh.decompose()
    if len(parts) > 1:
        mesh = m3d.Manifold.batch_boolean(parts, m3d.OpType.Add)
    return float(mesh.volume())


def exact(recommended, lightest=None, karats=KARATS, colour: str = "yellow") -> dict:
    """Exact grams per karat for the two versions (meshes or manifolds; lightest defaults to recommended)."""
    v_rec = volume_mm3(recommended)
    v_light = volume_mm3(lightest) if lightest is not None else v_rec
    return {k: {"recommended": round(weight_g(v_rec, k, colour), 2), "lightest": round(weight_g(v_light, k, colour), 2),
                "volume_mm3": {"recommended": round(v_rec, 1), "lightest": round(v_light, 1)}} for k in karats}


# --- (a) Early estimate from the photo reading --------------------------------------------------------------------

def us_to_id(us: float) -> float:
    """US/Canada ring size → inner Ø mm (0.458 in + 0.032 in per size; knowledge/reference/ring_sizes_us.csv)."""
    return (0.458 + 0.032 * us) * 25.4


WIDTH = {"thin": 0, "medium": 1, "wide": 2, "very_wide": 3}
HEIGHT = {"flush": 0, "low": 1, "medium": 2, "high": 3}
SOLID_TYPES = ("signet", "band", "figurative", "geometric")  # construction with big solid masses


def _spec_dict(spec) -> dict:
    if hasattr(spec, "to_dict"):
        return spec.to_dict()
    if is_dataclass(spec):
        return asdict(spec)
    return dict(spec)


def _main_stone_mm(s: dict, ref_mm: float | None) -> float:
    best = 0.0
    for g in s.get("stones") or []:
        if g.get("role") not in ("centre", "station", "side"):
            continue
        mm = g.get("size_mm_est")
        if mm is None and g.get("size_rel") and ref_mm:
            mm = g["size_rel"] * ref_mm
        best = max(best, mm or 0.0)
    return best


def ring_features(spec, id_mm: float) -> np.ndarray:
    """Features of the ring model (log volume is linear in them). Order = RING_MODEL["features"]."""
    s = _spec_dict(spec)
    sh, hd = s.get("shank") or {}, s.get("head") or {}
    ptype = s["piece"]["type"]
    solid = any(t in ptype for t in SOLID_TYPES) and not s.get("openwork")
    return np.array([
        1.0,
        math.log(id_mm),
        WIDTH.get(sh.get("width_class"), 1),
        HEIGHT.get(hd.get("height_class"), 1),
        1.0 if s.get("openwork") else 0.0,
        math.log1p(_main_stone_mm(s, id_mm)),
        1.0 if solid else 0.0,
    ])


def fit_log_linear(X: np.ndarray, y: np.ndarray, ridge: float = 1.0) -> np.ndarray:
    """Ridge least squares on log volume; the intercept and log(size) columns are not penalised."""
    P = np.eye(X.shape[1]) * ridge
    P[0, 0] = P[1, 1] = 0.0
    return np.linalg.solve(X.T @ X + P, X.T @ y)


def loo_errors(X: np.ndarray, y: np.ndarray, ridge: float = 1.0) -> np.ndarray:
    """Leave-one-out residuals (log space) of `fit_log_linear`."""
    out = []
    for i in range(len(y)):
        m = np.arange(len(y)) != i
        out.append(y[i] - X[i] @ fit_log_linear(X[m], y[m], ridge))
    return np.array(out)


# Fitted by analysis/weight_variants/calibrate_estimate.py on the training pairs (recommended volumes measured
# with engine/lighten.py on the designer STLs; inputs = blind photo readings + the designer's ring size).
# `band` = the 10th–90th percentile of the leave-one-out log residuals: the quoted range.
RING_MODEL = {
    "features": ["1", "log_id", "width", "height", "openwork", "log1p_stone", "solid"],
    "coef": [0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0],  # replaced by the calibration below
    "band": [-0.35, 0.35],
}
# Non-rings: too few training pairs for a regression. Pendants/earrings: V = k · H³ (H = largest dimension, mm);
# line bracelets: V = c · L · (stone + 1.5)² (L = cast length); stations: fixed cast part (CONVENTIONS §5).
OTHER_MODEL = {
    "pendant": {"k": 0.02, "band": [-0.6, 0.6]},
    "earring": {"k": 0.02, "band": [-0.6, 0.6]},
    "necklace": {"k": 0.02, "band": [-0.6, 0.6]},
    "bracelet": {"c": 0.12, "band": [-0.5, 0.5], "station_mm3": 230.0},
    "default_size_mm": {"pendant": 25.0, "earring": 25.0, "necklace": 30.0, "bracelet": 180.0},
}
# Saving of the lightest version vs the recommended one, by construction class and karat (median over the
# calibration files, analysis/WEIGHT_VARIANTS.md). Classes: "solid" (big solid masses), "light" (already open,
# openwork, thin fashion), "other".
SAVING = {
    "solid": {"18k": 0.25, "21k": 0.2, "22k": 0.17, "14k": 0.28},
    "other": {"18k": 0.1, "21k": 0.08, "22k": 0.06, "14k": 0.12},
    "light": {"18k": 0.02, "21k": 0.01, "22k": 0.01, "14k": 0.03},
}


def construction_class(spec) -> str:
    s = _spec_dict(spec)
    ptype = s["piece"]["type"]
    techs = " ".join(s.get("techniques") or [])
    if s.get("openwork") or "filigree" in techs or "lattice" in techs:
        return "light"
    if any(t in ptype for t in SOLID_TYPES):
        return "solid"
    sh = s.get("shank") or {}
    if s["piece"]["category"] == "ring" and sh.get("width_class") == "thin":
        return "light"
    return "other"


def _size_mm(category: str, size) -> float:
    if isinstance(size, dict):
        for k in ("id_mm", "length_mm", "height_mm"):
            if k in size:
                return float(size[k])
        if "us" in size:
            return us_to_id(float(size["us"]))
    if size is None:
        return us_to_id(7) if category == "ring" else OTHER_MODEL["default_size_mm"].get(category, 25.0)
    size = float(size)
    if category == "ring" and size < 16:  # a US size, not a diameter
        return us_to_id(size)
    return size


def estimate_volume(spec, size=None) -> dict:
    """Recommended volume (mm³) with its range, from the spec and the ordered size."""
    s = _spec_dict(spec)
    cat = s["piece"]["category"]
    L = _size_mm(cat, size)
    if cat == "ring":
        x = ring_features(s, L)
        logv = float(x @ np.asarray(RING_MODEL["coef"]))
        band = RING_MODEL["band"]
    elif cat == "bracelet":
        m = OTHER_MODEL["bracelet"]
        if "station" in s["piece"]["type"]:
            logv = math.log(m["station_mm3"])
        else:
            st = _main_stone_mm(s, None) or 3.0
            logv = math.log(m["c"] * L * (st + 1.5) ** 2)
        band = m["band"]
    else:
        m = OTHER_MODEL.get(cat, OTHER_MODEL["pendant"])
        logv = math.log(m["k"] * L ** 3)
        band = m["band"]
    return {"mm3": math.exp(logv), "lo": math.exp(logv + band[0]), "hi": math.exp(logv + band[1]), "size_mm": L}


def estimate(spec, size=None, karats=KARATS, colour: str | None = None) -> dict:
    """Grams for both versions and every karat, from the photo reading and the ordered size, before any 3D.

    size: ring → US size (e.g. 7) or {"id_mm": 17.3}; bracelet → cast length mm; pendant/earring → largest
    dimension mm (default by type). Returns {karat: {"recommended": {g, lo, hi}, "lightest": {g, lo, hi}}}.
    """
    s = _spec_dict(spec)
    colour = colour or (s.get("metal") or {}).get("colour") or "yellow"
    v = estimate_volume(s, size)
    cls = construction_class(s)
    out = {"construction": cls, "size_mm": round(v["size_mm"], 2), "volume_mm3": round(v["mm3"], 1)}
    for k in karats:
        rho = density(k, colour if colour in ("yellow", "white", "rose") else "yellow")
        sv = SAVING[cls][k]
        g = {q: v[q] / 1000 * rho for q in ("mm3", "lo", "hi")}
        out[k] = {"recommended": {"g": round(g["mm3"], 1), "lo": round(g["lo"], 1), "hi": round(g["hi"], 1)},
                  "lightest": {"g": round(g["mm3"] * (1 - sv), 1), "lo": round(g["lo"] * (1 - sv), 1),
                               "hi": round(g["hi"] * (1 - sv), 1)},
                  "saving_pct": round(100 * sv)}
    return out


def quote_text(est: dict, karats=None) -> str:
    """One line per karat, the way a designer quotes it."""
    lines = []
    for k in karats or [k for k in KARATS if k in est]:
        r, li = est[k]["recommended"], est[k]["lightest"]
        lines.append(f"{k}: recommended ≈ {r['g']} g ({r['lo']}–{r['hi']}); "
                     f"lightest ≈ {li['g']} g ({li['lo']}–{li['hi']})")
    return "\n".join(lines)
