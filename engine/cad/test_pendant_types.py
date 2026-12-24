"""Every pendant type of brief 04, from a reading to one closed solid with an attached bail that hangs straight.

Cases: every recorded pendant reading, plus one written reading for each brief type the records do not cover.
Run: uv run python -P engine/cad/test_pendant_types.py [name ...]   (writes pictures to $PENDANT_RENDERS if set)
"""
from __future__ import annotations

import glob
import json
import os
import resource
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

from cad import pendant_intent as PI  # noqa: E402
from cad import plan as CP  # noqa: E402
from cad.types import PlanGap  # noqa: E402
from export import STL_INTEGRITY, clean_for_stl, stl_ok  # noqa: E402
from understand import parse_spec  # noqa: E402

MAX_TILT_DEG = 5.0
RECORDS = ("analysis/understanding/readings*.json", "analysis/synth/readings.json", "analysis/variations/specs/*.json")


def recorded() -> dict:
    """{name: spec dict} of every recorded pendant reading (the first record of a key wins)."""
    out: dict = {}
    for pattern in RECORDS:
        for f in sorted(glob.glob(str(ROOT / pattern))):
            with open(f, encoding="utf-8") as fh:
                data = json.load(fh)
            readings = {Path(f).stem: data} if "spec" in data else data.get("readings", data)
            for key, rec in readings.items():
                spec = rec.get("spec", rec) if isinstance(rec, dict) else None
                if isinstance(spec, dict) and spec.get("piece", {}).get("category") == "pendant":
                    out.setdefault(key, spec)
    return out


def _stone(role: str, shape: str, count: int, **kw) -> dict:
    return {"role": role, "shape": shape, "count": count, "arrangement": kw.pop("arrangement", "single"),
            "setting": kw.pop("setting", "prong"), "size_ref": "piece_width", "size_rel": None,
            "size_mm_est": kw.pop("mm", None), **kw}


def _written(ptype: str, *, motifs=(), stones=(), findings=(), notes="", openwork=False) -> dict:
    return {"piece": {"category": "pendant", "type": ptype, "subtypes": []},
            "view": {"angle": "front", "copies": 1, "photo_kind": "studio_render"}, "styles": [], "motifs": list(motifs),
            "techniques": [], "stones": list(stones), "shank": None, "head": None, "symmetry": "mirror",
            "openwork": openwork, "metal": {"colour": "yellow", "secondary": None, "finish": ["high_polish"]},
            "findings": [{"type": t, "detail": ""} for t in findings], "brand_markers": [], "concept": [],
            "variable": [], "confidence": 1.0, "notes": notes, "schema_version": 1}


CENTRE = _stone("centre", "round", 1, mm=6.0, prongs=4)
WRITTEN = {
    "solitaire": _written("pendant.solitaire", stones=[CENTRE]),
    "solitaire_bezel": _written("pendant.solitaire", stones=[_stone("centre", "oval", 1, mm=7.0, setting="bezel")]),
    "solitaire_pear_hidden": _written("pendant.solitaire", stones=[_stone("centre", "pear", 1, mm=8.0)],
                                      findings=["bail.hidden"]),
    "halo": _written("pendant.solitaire", stones=[CENTRE, _stone("halo", "round", 16, mm=1.3, arrangement="halo")]),
    "cluster": _written("pendant.solitaire", stones=[_stone("centre", "round", 1, mm=4.0, prongs=4),
                                                   _stone("side", "round", 6, mm=2.2, arrangement="cluster")]),
    "geometric_pierced": _written("pendant.geometric", notes="Pierced octagon pendant.", openwork=True),
    "geometric_solid": _written("pendant.geometric", notes="Hexagon pendant."),
    "letter": _written("pendant.charm", notes="Initial letter pendant 'M'."),
    "name": _written("pendant.charm", notes="Script nameplate reading 'Sara'."),
    "key": _written("pendant.charm.key"),
    "cross": _written("pendant.charm", motifs=["custom:cross"], findings=["bail.fixed"]),
    "jump_ring": _written("pendant.charm", motifs=["custom:coin"], findings=["bail.jump_ring_fixed"]),
    "tube": _written("pendant.medallion", findings=["bail.enhancer"]),
    "rabbit_ear": _written("pendant.charm", motifs=["custom:heart"], findings=["bail.v_rabbit_ear"]),
    "heart": _written("pendant.charm", motifs=["custom:heart"]),
    "heart_pierced": _written("pendant.charm", motifs=["custom:heart"], openwork=True),
    "coin": _written("pendant.medallion", motifs=["custom:coin"]),
    "medallion_back_loop": _written("pendant.medallion", notes="Disc medallion with a loop at the back."),
    "locket": _written("pendant.locket"),
    "bar": _written("pendant.bar"),
}


# Readings that ask for work this route has no builder for: it must say what, not build the piece without it.
REFUSED = {"CB10": ("engraving.hand", "texture.florentine", "motif.acanthus", "7 x round"),
           "quatrefoil": ("milgrain", "motif.quatrefoil")}
BODIES = {"locket": 2}  # a case and a lid; every other case is one casting


def stones_wanted(spec) -> int:
    return sum(g.count for g in spec.stones)


def check(name: str, raw: dict, renders: str | None) -> list:
    """Failures of one case (empty when it passes)."""
    spec = parse_spec(raw)
    intent = PI.design(spec)
    if any(e.template == "pendant.figure" for e in intent.elements):
        print(f"SKIP {name}: a sculpted figure needs the 3D sketch and the general body (brief 01)")
        return []
    t0 = time.time()
    asm, info = CP.build(intent, karat=18)
    mesh = CP.to_mesh(asm)
    clean, rep = clean_for_stl(mesh, bodies=BODIES.get(name, 1))
    problems = stl_ok(rep["topology"], STL_INTEGRITY | {"bodies": BODIES.get(name, 1)})
    rods, bodies = rep["rods"], rep["topology"]["bodies"]
    tilt = asm.meta.get("tilt_deg")
    placed = len(asm.stones())
    fails = []
    if problems:
        fails.append(f"STL: {problems}")
    if rods:
        fails.append(f"{rods} support rods added by the STL clean")
    if bodies != BODIES.get(name, 1):
        fails.append(f"{bodies} bodies")
    if tilt is None or tilt > MAX_TILT_DEG:
        fails.append(f"tilt {tilt} deg")
    if not any(p.role == "finding" for p in asm.parts):
        fails.append("no bail part")
    if stones_wanted(spec) != placed:
        fails.append(f"{placed} stones placed, reading has {stones_wanted(spec)}")
    ext = [round(float(v), 1) for v in clean.extents]
    print(f"{'PASS' if not fails else 'FAIL'} {name}: {[e.template for e in intent.elements]} {ext} mm, "
          f"{abs(clean.volume):.0f} mm3, tilt {tilt}, {placed} stones, {len(clean.faces)} faces, "
          f"{time.time() - t0:.1f} s" + ("" if not fails else f" -> {fails}"))
    if renders:
        _render(clean, Path(renders) / f"{name}.png")
    return fails


def _render(mesh, path: Path) -> None:
    """Front, side and three-quarter views, for the look-at-it rule."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    path.parent.mkdir(parents=True, exist_ok=True)
    tri = mesh.vertices[mesh.faces]
    light = (mesh.face_normals @ [0.35, 0.45, 0.82]).clip(0, 1)
    colours = plt.cm.copper(0.25 + 0.75 * light)
    fig = plt.figure(figsize=(12, 4))
    for i, (elev, azim) in enumerate(((90, -90), (0, 0), (55, -60))):
        ax = fig.add_subplot(1, 3, i + 1, projection="3d")
        ax.add_collection3d(Poly3DCollection(tri, facecolors=colours, linewidths=0))
        mid, half = mesh.bounds.mean(axis=0), mesh.extents.max() / 2
        ax.set_xlim(mid[0] - half, mid[0] + half)
        ax.set_ylim(mid[1] - half, mid[1] + half)
        ax.set_zlim(mid[2] - half, mid[2] + half)
        ax.view_init(elev=elev, azim=azim)
        ax.set_axis_off()
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def main(names: list) -> None:
    cases = {**recorded(), **WRITTEN}
    renders = os.environ.get("PENDANT_RENDERS")
    failed = {}
    for name in names or cases:
        try:
            fails = check(name, cases[name], renders)
            fails += ["built, though it is listed in REFUSED"] if name in REFUSED else []
        except PlanGap as e:
            fails = [f"refused without naming {want}" for want in REFUSED.get(name, ("why (not in REFUSED)",))
                     if want not in str(e)]
            print(f"{'FAIL' if fails else 'PASS'} {name}: refused, {e}")
        except Exception as e:  # report every case before failing the run
            fails = [f"{type(e).__name__}: {e}"]
            print(f"FAIL {name}: {fails[0]}")
        if fails:
            failed[name] = fails
    peak_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    print(f"{len(names or cases) - len(failed)}/{len(names or cases)} passed, peak memory {peak_mb:.0f} MB")
    assert not failed, f"failed: {list(failed)}"


if __name__ == "__main__":
    main(sys.argv[1:])
