"""Phase 4 calibration: regenerate findings, links, bars and bangles from the rules and compare them with the
designer training files (release training-data-v1).

usage: uv run python analysis/phase4/calibrate.py --orig DIR --designer DIR [--out analysis/phase4/calibration.json]
  --orig      training_originals.zip extracted (GLBR-0013/0020/0031.stl, GPD-0006.stl, 12#10010P.stl, …/122.stl)
  --designer  training_designer_stl.zip extracted (1 KOCANLi.stl, 50.stl, 51.stl, 91.stl, EE1.stl, EE2.stl, TAKIM 6.stl)

Designer values are measured here on the STL (manifold3d union per body) where marked "measured"; the rest are
the analysts' measurements in analysis/pairs/*.md and analysis/A1_…, A2_… notes (marked "notes").
"""

import argparse
import json
import sys
import time
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
import bracelet as B  # noqa: E402
import findings as F  # noqa: E402

ROWS = []


def row(design, item, designer, engine, unit="mm", source="notes", tol=None, note=""):
    d = {"design": design, "item": item, "designer": designer, "engine": engine, "unit": unit, "source": source,
         "note": note}
    if isinstance(designer, (int, float)) and isinstance(engine, (int, float)) and designer:
        d["delta"] = round(engine - designer, 3)
        d["delta_pct"] = round(100 * (engine - designer) / designer, 1)
        if tol is not None:
            d["within"] = abs(engine - designer) <= tol
            d["tol"] = tol
    ROWS.append(d)
    print(json.dumps(d), flush=True)


def shells(path):
    """Closed shells of an STL as manifolds (open or non-manifold shells are reported and skipped)."""
    m = trimesh.load(str(path), force="mesh", process=False)
    m.merge_vertices()
    parts = m.split(only_watertight=False)
    good, bad = [], 0
    for p in parts:
        man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(p.vertices, np.float32),
                                    tri_verts=np.asarray(p.faces, np.uint32)))
        if man.status() == m3d.Error.NoError and man.volume() > 1e-6:
            good.append(man)
        else:
            bad += 1
    return good, bad, m


def bodies(path):
    """Union of the closed shells, split into connected bodies."""
    good, bad, m = shells(path)
    u = m3d.Manifold.batch_boolean(good, m3d.OpType.Add)
    return u, u.decompose(), bad, m


def ext(man):
    b = man.bounding_box()
    return [round(b[3] - b[0], 2), round(b[4] - b[1], 2), round(b[5] - b[2], 2)]


def glbr0031(orig):
    u, parts, bad, _ = bodies(orig / "GLBR-0031.stl")
    vols = np.array([p.volume() for p in parts])
    med = np.median(vols[vols > 20])
    links = [p for p, v in zip(parts, vols) if abs(v - med) < 0.1 * med]
    lv = float(np.median([p.volume() for p in links]))
    row("GLBR-0031", "identical links in the file", 28, len(links), "count", "measured")
    row("GLBR-0031", "union volume, whole file", 1990.8, round(u.volume(), 1), "mm3", "measured",
        note="pair note union 1990.8; open shells skipped: %d" % bad)
    eng = B.line_link(5.0, "princess", "box_tab")
    row("GLBR-0031", "link volume (union)", round(lv, 2), round(eng.manifold.volume(), 2), "mm3", "measured",
        note="engine link carries a 1.81 trimmed tab; designer ships the 6.93 stock tab")
    le = np.median([ext(p) for p in links], axis=0)
    ee = ext(eng.manifold)
    row("GLBR-0031", "link across (Y)", float(le[1]), ee[1], source="measured", tol=0.5)
    row("GLBR-0031", "link height (Z)", float(le[2]), ee[2], source="measured", tol=0.5)
    row("GLBR-0031", "top frame along × across", "5.07 × 5.85", "%.2f × %.2f" % eng.dims["frame"])
    row("GLBR-0031", "tab section", "1.00 × 0.80", "%.2f × %.2f" % eng.dims["tab"])
    row("GLBR-0031", "eye hole", "1.00 × 0.80 (line-to-line)", "%.2f × %.2f" % eng.dims["eye"],
        note="engine adds 0.3 per side (CONVENTIONS §5)")
    row("GLBR-0031", "pitch", 5.3, eng.pitch, tol=0.2, note="engine ≥ frame + 0.3 so links never touch")
    row("GLBR-0031", "link-to-link gap, assembled", 0.0, B.link_clearances(eng)["link_to_link"],
        note="designer 0 (bench fit)")
    lb = B.line_bracelet(165.0, 5.0, "princess", "box_tab")
    row("GLBR-0031", "links for a 165 mm order", 28, lb.n_links, "count", note="designer 28 links + 3-station clasp")
    row("GLBR-0031", "achieved length for 165", 165.0, lb.length_mm, tol=eng.pitch / 2)
    vol = sum(m.volume() for _, m in lb.layout)
    row("GLBR-0031", "18k weight, whole bracelet", 30.86, F.weight_g(vol, 18), "g", "notes",
        note="engine clasp is one box + tongue; the designer's is a double + single box")
    row("GLBR-0031", "22k weight, whole bracelet", None, F.weight_g(
        sum(m.volume() for _, m in B.line_bracelet(165.0, 5.0, "princess", "box_tab", karat=22).layout), 22), "g",
        "engine", note="22k: tab, posts, frames karat-scaled")
    return {"link_volume": lv}


def glbr0013(orig):
    u, parts, bad, _ = bodies(orig / "GLBR-0013.stl")
    vols = np.array(sorted([p.volume() for p in parts]))
    big = vols[vols > 8]
    row("GLBR-0013", "bodies ≥ 8 mm³ (links + clasp parts)", 25, int(len(big)), "count", "measured",
        note="25 links in 5 families; clasp parts are smaller or larger")
    # families told apart by link width (Y): the frame across + 0.02 (designer frames: round 3.68, oval 4.69×3.20,
    # pear 5.20×3.22, emerald 3.46×2.70, heart 3.62×3.61). Designer links carry the 8.13 stock bar (3.70 mm³);
    # the engine's bar is trimmed, so the stock bar's extra length is added back for the comparison.
    fam = {}
    for p in parts:
        e = ext(p)
        if p.volume() > 8 and e[0] > 10:
            fam.setdefault(e[1], []).append(p.volume())
    eng = {"round 4.0": B.line_link(4.0, "round", "bar"), "emerald 4×3": B.line_link(4.0, "emerald", "bar", stone_w=3.0),
           "oval 5×3.5": B.line_link(5.0, "oval", "bar", stone_w=3.5), "pear 5.5×3.5": B.line_link(5.5, "pear", "bar", stone_w=3.5)}
    want = {"round 4.0": 3.70, "emerald 4×3": 2.98, "oval 5×3.5": 3.23}
    for name, lk in eng.items():
        bar_fix = (8.13 - lk.dims["tab_len"]) * 0.70 * 0.65
        v = lk.manifold.volume() + bar_fix
        if name in want and want[name] in fam:
            row("GLBR-0013", f"link volume, {name} (+ stock bar)", round(float(np.median(fam[want[name]])), 2),
                round(v, 2), "mm3", "measured", tol=None, note="family width %.2f" % want[name])
        else:
            row("GLBR-0013", f"link volume, {name} (+ stock bar)", "families 22.7 / 23.1 / 25.2", round(v, 2), "mm3",
                "measured", note="pear / heart family not told apart by width")
    cyc = [("oval", 5.0, 3.5), ("pear", 5.5, 3.5), ("emerald", 4.0, 3.0), ("round", 4.0, 4.0), ("round", 4.0, 4.0)]
    lb = B.line_bracelet(180.0, style="bar", cycle=cyc)
    row("GLBR-0013", "links for a 180 mm order (photo C ≈ 170–180)", 25, lb.n_links, "count", "notes",
        note="5-shape cycle; heart built as a round 4.0")
    row("GLBR-0013", "18k weight, whole bracelet", 10.25, F.weight_g(sum(m.volume() for _, m in lb.layout), 18), "g",
        "notes", tol=1.0)
    lk = B.line_link(4.0, "round", "bar")
    row("GLBR-0013", "bar section", "0.70 × 0.65", "%.2f × %.2f" % lk.dims["tab"])
    row("GLBR-0013", "hinge blocks from the setting centre", 1.70, lk.dims["block_at"], tol=0.01)
    row("GLBR-0013", "pitch (round 4.0)", 6.9, lk.pitch, tol=0.4, note="designer 6.5–7.3 from the photo")
    row("GLBR-0013", "link-to-link gap, assembled", 0.0, B.link_clearances(lk)["link_to_link"])
    row("GLBR-0013", "union volume, whole file", 661.3, round(u.volume(), 1), "mm3", "measured")


def glbr0020(orig):
    u, parts, bad, _ = bodies(orig / "GLBR-0020.stl")
    row("GLBR-0020", "segments", 5, len([p for p in parts if p.volume() > 10]), "count", "measured")
    seq = "POM EPO MOP EMO PEM".replace(" ", "")
    size = {"P": ("pear", 4.35, 3.36), "O": ("oval", 3.70, 2.70), "M": ("marquise", 6.02, 2.70),
            "E": ("emerald", 3.36, 2.40)}
    sb = B.station_bar([size[c] for c in seq])
    row("GLBR-0020", "bar length", 60.2, sb.bar_len, source="measured" if False else "notes", tol=3.0,
        note="engine spaces the groups so every non-rivet gap is ≥ 0.3 (%s between groups)"
        % sb.dims["group_gap_pitch"][:1])
    vol = sum(m.volume() for _, m in sb.segments)
    row("GLBR-0020", "union volume", round(u.volume(), 1), round(vol, 1), "mm3", "measured")
    row("GLBR-0020", "rivet pin Ø / eye waist", "0.80 / 0.90", "%.2f / %.2f" % (sb.dims["pin_d"], sb.dims["eye_waist"]))
    row("GLBR-0020", "non-rivet gaps between segments", "touching", min(sb.dims["assembled_segment_gaps"]))
    row("GLBR-0020", "chain per side for 177.8 + 10.25 lobster", None, sb.chain_per_side, note="bought chain")


def gpd0006(orig):
    u, parts, bad, _ = bodies(orig / "GPD-0006.stl")
    row("GPD-0006", "union volume, whole pendant", 73.8, round(u.volume(), 1), "mm3", "measured")
    bail = F.rabbit_ear_bail()
    row("GPD-0006", "bail volume (2 ears + block)", round(2 * 12.149 + 2.263, 2), round(bail.manifold().volume(), 2),
        "mm3", "notes", note="census: ears 12.149 each, block 2.263")
    row("GPD-0006", "bail void front-back × height", "2.8 × 3.6", "%.1f × %.1f" % (bail.dims["void_front_back"],
                                                                             bail.dims["void_height"]))
    row("GPD-0006", "ear wire", "1.1 × 0.91 (eq. Ø 1.0)", "Ø %.2f" % bail.dims["wire_eq_d"])
    row("GPD-0006", "bail top above the block centre", round(7.49 - 2.27, 2), bail.dims["top_above_block_centre"],
        tol=0.3, note="census: block centre y 2.27, bail top y 7.49")
    b22 = F.rabbit_ear_bail(karat=22)
    row("GPD-0006", "ear wire at 22k", None, b22.dims["wire_eq_d"], note="round multiplier 1.23")


def neck10010(orig):
    good, bad, _ = shells(orig / "12#10010P.stl")
    rings = [s for s in good if np.allclose(sorted(ext(s)), [0.7, 2.2, 2.2], atol=0.15) and s.genus() == 1]
    gaps = [F.min_gap(a, b, 1.0) for i, a in enumerate(rings) for b in rings[i + 1:]]
    row("12#10010P", "flat ring ↔ jump ring gap (designer file)", 0.039, round(min(gaps), 3) if gaps else None, source="measured",
        note="%d ring-sized shells found" % len(rings))
    flat, jr = F.flat_ring_bail()
    row("12#10010P", "flat ring OD / ID / thick", "2.2 / 1.0 / 0.7", "%.1f / %.1f / %.1f" % (flat.dims["od"],
                                                                                         flat.dims["id"], flat.dims["thick"]))
    flat_c, jr_c = F.flat_ring_bail(cast_jump_ring=True)
    row("12#10010P", "gap when cast in place", 0.039, jr_c.dims["gap_to_flat_ring"], tol=None,
        note="both rings opened to ID %.1f to reach ≥ 0.3" % flat_c.dims["id"])
    row("12#10010P", "gap as designed (bought jump ring)", 0.039, jr.dims["gap_to_flat_ring"],
        note="not cast together: the jump ring is bought")


def earring122(orig):
    e = F.drop_eye()
    row("122", "top eye OD / ID / wire", "3.1 / 1.6 / 0.8", "%.1f / %.1f / %.1f" % (e.dims["od"], e.dims["id"], e.dims["wire"]),
        note="designer OD 3.1 vs ID + 2 × wire = 3.2: the eye is slightly flattened")
    p = next(orig.glob("e122/**/122.stl"))
    u, parts, bad, _ = bodies(p)
    big = sorted([round(x.volume(), 2) for x in parts], reverse=True)[:3]
    row("122", "bodies (hoops) volumes", "2 hoops", str(big), "mm3", "measured")
    if len(parts) >= 2:
        ps = sorted(parts, key=lambda x: -x.volume())
        row("122", "hoop interlock gap", 0.62, round(F.min_gap(ps[0], ps[1], 2.0), 3), source="measured", tol=0.05)


def designer_files(dd):
    # KOCANLı: flat loop ID 2.1, wire 0.65 (A2 notes, medium confidence)
    e = F.drop_eye(2.1, 0.65)
    row("KOCANLı", "hanging loop OD / ID / wire", "3.4 / 2.1 / 0.65", "%.2f / %.2f / %.2f" % (e.dims["od"], e.dims["id"],
                                                                                           e.dims["wire"]))
    k = next(dd.glob("1 KOCAN*.stl"))
    u, parts, bad, _ = bodies(k)
    row("KOCANLı", "union volume", 265.5, round(u.volume(), 1), "mm3", "measured")
    # 50/51: connection eyes 0.7–1.0 holes through the piece (A2)
    row("50/51", "connection eye hole", "0.7–1.0 (holes in the piece)", "1.6 (cast eye ring, 122)",
        note="CONFLICT kept: the engine adds a ring eye; the designer drilled holes for 0.6–0.7 jump rings")
    for f in ("50.stl", "51.stl"):
        u, parts, bad, _ = bodies(dd / f)
        row(f[:-4], "separate station bodies", 6 if f == "50.stl" else 5, len([p for p in parts if p.volume() > 5]),
            "count", "measured", note="kept separate, never unioned (CONVENTIONS §7.9)")
    # 91: repeat-not-scale length rule
    u, parts, bad, m = bodies(dd / "91.stl")
    length = float(m.extents.max())
    n = round((length - 17.5) / 6.0)
    row("91", "length reproduced by N × 6.0 + clasp 17.5", round(length, 1), round(n * 6.0 + 17.5, 1), source="measured",
        tol=3.0, note="N = %d links" % n)
    # EE1/EE2 hinged bangle (A1 notes) and TAKIM 6 cuff
    bg = B.bangle((60.3, 50.8), 10.5, kind="hinged")
    sec = (bg.parts[0][1] + bg.parts[1][1]).slice(0.0) if False else None
    del sec
    h = bg.dims["hinge"]
    row("EE1/EE2", "hinge pin hole", 2.21, h["hole"], tol=0.02)
    row("EE1/EE2", "wall around the pin", 0.9, h["wall"], tol=0.1)
    row("EE1/EE2", "knuckle OD (4.0 × 5.1 block)", 4.0, h["od"], tol=0.2)
    row("EE1/EE2", "halves gap (split, hinge, clasp)", 0.0, bg.dims["halves_gap"], note="designer halves overlap 3 mm at the hinge")
    inner = _inner_oval(bg)
    row("EE1/EE2", "inner oval major", 60.3, inner[0], tol=0.05)
    row("EE1/EE2", "inner oval minor", 50.8, inner[1], tol=0.05)
    ee = [bodies(dd / f)[0] for f in ("EE1.stl", "EE2.stl")]
    row("EE1/EE2", "volume per half incl. runner", "1048.5 / 1004.9", "%.1f / %.1f" % tuple(x.volume() for x in ee),
        "mm3", "measured", note="engine bangle here is a plain 1.6 band: the visible braid comes from the AI mesh")
    cuff = B.bangle((59.8, 51.0), 10.5, kind="cuff")
    row("TAKIM 6", "cuff gap", 27.8, cuff.dims["gap"], tol=0.01)
    row("bangle sizes", "medium oval fits wrist", 165.0, round(B.ellipse_perimeter(30.15, 25.4) - 9.8, 1),
        note="S / M / L = %s / %s / %s" % (B.oval_for_wrist(size="S"), B.oval_for_wrist(size="M"), B.oval_for_wrist(size="L")))


def _inner_oval(bg):
    """Least-squares x²/A² + z²/B² = 1 over the inner boundary of the mid-width section (split and clasp zones
    within 2 mm of z = 0 excluded)."""
    pts = []
    for _, m in bg.parts:
        for poly in m.rotate([-90, 0, 0]).slice(0.0).to_polygons():
            pts.append(np.asarray(poly))
    p = np.vstack(pts)
    r = np.hypot(p[:, 0] / 30.15, p[:, 1] / 25.4)
    q = p[(r < 1.01) & (np.abs(p[:, 1]) > 2.0)]
    M = np.c_[q[:, 0] ** 2, q[:, 1] ** 2]
    inv = np.linalg.lstsq(M, np.ones(len(q)), rcond=None)[0]
    return round(float(2 / np.sqrt(inv[0])), 2), round(float(2 / np.sqrt(inv[1])), 2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--orig", required=True, type=Path)
    ap.add_argument("--designer", required=True, type=Path)
    ap.add_argument("--out", default=str(ROOT / "analysis" / "phase4" / "calibration.json"))
    a = ap.parse_args()
    t = time.time()
    for fn in (glbr0031, glbr0013, glbr0020, gpd0006, neck10010, earring122):
        fn(a.orig)
    designer_files(a.designer)
    Path(a.out).write_text(json.dumps({"rows": ROWS, "seconds": round(time.time() - t, 1)}, indent=1, default=str))


if __name__ == "__main__":
    main()
