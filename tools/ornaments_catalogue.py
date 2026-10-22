"""Catalogue sheet of the ornaments library (FULL-CAD track E, #292): every builder in engine/cad/ornaments.py with
its variants, built as exact OCC solids, tessellated at the export chord and rendered in karat gold by the job's own
Blender scene (engine/render.py), one hero view each, on one sheet.

    uv run python tools/ornaments_catalogue.py OUT_DIR [--no-render]

Writes OUT_DIR/catalogue.json (per variant: valid, solids, volume, faces, the builder's gauges) and, with Blender,
OUT_DIR/renders/<variant>/*.png and OUT_DIR/catalogue.jpg (the contact sheet).
"""
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
import numpy as np  # noqa: E402

import cad.ornaments as O  # noqa: E402


def arc(r: float = 6.0, a0: float = -60, a1: float = 60, n: int = 40, z: float = 0.0):
    t = np.radians(np.linspace(a0, a1, n))
    return np.stack([r * np.sin(t), r * (1 - np.cos(t)), np.full(n, z)], 1)


def circle(r: float, n: int = 60):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.stack([r * np.cos(t), r * np.sin(t), np.zeros(n)], 1)


PANEL = [(0, 0), (12, 0), (12, 8), (0, 8)]
OVAL = [(6 + 6 * math.cos(a), 4 + 4 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 48, endpoint=False)]

VARIANTS = [
    ("wire 0.62 outline", lambda: O.wire(arc(), 0.62)),
    ("wire 0.28 infill", lambda: O.wire(arc(), 0.28)),
    ("rope 2 × 0.6", lambda: O.rope(arc(), 0.6, 2)),
    ("rope 3 × 0.5", lambda: O.rope(arc(), 0.5, 3)),
    ("rope ring 2 × 0.6", lambda: O.rope(circle(5.0), 0.6, 2, closed=True)),
    ("twisted 0.6", lambda: O.twisted(arc(), 0.6)),
    ("wheat 1.2", lambda: O.wheat(arc())),
    ("milgrain 0.5 ring", lambda: O.milgrain(circle(5.0), 0.5)),
    ("milgrain 0.65 ring", lambda: O.milgrain(circle(5.0), 0.65)),
    ("granule pyramid 4", lambda: O.granule_pyramid(4)),
    ("granule pyramid 6", lambda: O.granule_pyramid(6)),
    ("C-scroll", lambda: O.scroll(2.0)),
    ("C-scroll flat wire", lambda: O.scroll(2.0, flat=True)),
    ("S-scroll", lambda: O.s_scroll(1.6)),
    ("filigree panel", lambda: O.filigree_panel(PANEL)),
    ("filigree oval", lambda: O.filigree_panel(OVAL)),
    ("leaf", lambda: O.leaf()),
    ("leaf long", lambda: O.leaf(9.0, 3.2, curl=0.9)),
    ("petal", lambda: O.petal()),
    ("flower 5", lambda: O.flower(5)),
    ("flower 6 × 2 layers", lambda: O.flower(6, layers=2)),
    ("lattice diamond", lambda: O.lattice_panel(PANEL, "diamond", 2.0)),
    ("lattice grid", lambda: O.lattice_panel(PANEL, "grid", 2.0)),
    ("lattice hex", lambda: O.lattice_panel(PANEL, "hex", 2.4)),
]


def engraved_plate():
    import cadquery as cq
    plate = cq.Solid.makeBox(12, 8, 1.6)
    lines, _, _ = O_texture_scroll()
    curves = [np.c_[q, np.full(len(q), 1.6)] for q in lines]
    return O.engrave(plate, curves, width=0.3, depth=0.25)


def O_texture_scroll():
    """A small running scroll laid out in the plate (the same generator the band engraving uses)."""
    try:
        import texture as TX
        lines, P, info = TX.scroll_band(12.0, 1.4, 6.6, repeat=6.0)
        return [q[(q[:, 0] > 0.5) & (q[:, 0] < 11.5)] for q in lines if len(q) > 3], P, info
    except Exception:  # texture.py not on this base yet (PR #233): straight graver lines
        return [np.stack([np.linspace(1, 11, 30), np.full(30, y)], 1) for y in (2.0, 4.0, 6.0)], None, None


VARIANTS.append(("engraved plate", engraved_plate))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    render = "--no-render" not in argv
    out = Path([a for a in argv if not a.startswith("--")][0])
    out.mkdir(parents=True, exist_ok=True)
    rows, pngs, labels = [], [], []
    for name, fn in VARIANTS:
        t = time.time()
        row = {"variant": name}
        try:
            part = fn()
            s = part.shape
            row.update(valid=bool(s.isValid()), solids=len(s.Solids()), volume_mm3=round(float(s.Volume()), 3),
                       meta={k: v for k, v in part.meta.items() if k != "source"})
            mesh = O.to_mesh(s, chord=0.005)
            row.update(faces=int(len(mesh.faces)), watertight=bool(mesh.is_watertight),
                       grams_18k=round(float(mesh.volume) * 15.5e-3, 3))
            if render:
                import render as R
                slug = "".join(c if c.isalnum() else "_" for c in name)
                job = R.RenderJob(mesh, [], "gold_yellow", kind="pendant", preset="preview", views=["hero"],
                                  name=slug)
                rr = R.render(job, out / "renders" / slug, judge=False)
                png = out / "renders" / slug / Path(rr["views"][0]["png"]).name
                pngs.append(png)
                labels.append(name)
        except Exception as e:  # reported on the sheet's json, never hidden
            row["error"] = f"{type(e).__name__}: {e}"
        row["seconds"] = round(time.time() - t, 1)
        rows.append(row)
        print(json.dumps(row), flush=True)
    (out / "catalogue.json").write_text(json.dumps(rows, indent=1))
    if render and pngs:
        import render as R
        R.contact_sheet(pngs, out / "catalogue.png", cols=5, cell=512, labels=labels)
        from PIL import Image
        Image.open(out / "catalogue.png").convert("RGB").save(out / "catalogue.jpg", quality=88)
    bad = [r["variant"] for r in rows if r.get("error") or not r.get("valid") or r.get("solids") != 1]
    print(f"{len(rows) - len(bad)}/{len(rows)} variants are one valid solid; failing: {bad}")


if __name__ == "__main__":
    main()
