"""Fine detail below 0.5 mm (issue #76) on real pieces: the bench signets/engraved pieces (cached Tripo meshes,
release bench-complex-v1, no new credits) and the training designer files Stark and Rg112.

    uv run python analysis/fine_detail/run.py inspect  DATA [--only CB13,...]
    uv run python analysis/fine_detail/run.py build    DATA [--only ...]
    uv run python analysis/fine_detail/run.py calibrate DATA [--only rg112,stark]

DATA holds bench/<id>_repaired.stl + bench/<id>.input.png and train/<files of readings.json>. Outputs go to
analysis/fine_detail/out/ (small json + jpg, committed) and DATA/out/ (STLs, uploaded to release fine-detail).

inspect   pose, face, rectified photo, stroke masks and the mesh's own heightmap: what the reading is made from
build     readings.json layers → surface_detail → castability + judge sheets (before / after) + measurements
calibrate designer file = the answer: its detail is measured, the head is melted the way image-to-3D melts it
          (analysis/complex/melt.py), the detail is rebuilt from the designer's photo, and the two are compared
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "analysis" / "complex"))

import judge as J  # noqa: E402
import surface_detail as SD  # noqa: E402
from scipy import ndimage as ndi  # noqa: E402

READINGS = json.loads((HERE / "readings.json").read_text())


# --- loading -------------------------------------------------------------------------------------

def load_piece(data: Path, pid: str):
    """(mesh in the canonical frame, photo RGB, photo alpha/None, reading). Rings: z = finger axis, +y = head."""
    import repair as R
    rd = READINGS["pieces"][pid]
    import trimesh
    if rd["source"] in ("bench", "bench_new"):
        mesh = R.load_mesh(data / "bench" / f"{pid}_repaired.stl", units="none")
        photo = data / "bench" / f"{pid}.input.png"
    else:
        mesh = R.load_mesh(data / "train" / rd["stl"], units="auto")
        photo = data / "train" / rd["photo"]
    mesh = trimesh.Trimesh(mesh.vertices, mesh.faces, process=True)  # STL: merge the per-face vertices
    if not mesh.is_watertight:
        mesh, _ = R.repair(mesh, floor=False)
    pts, _ = J.sample_surface(mesh, 200_000, 0)
    feats = J.geometry_features(mesh)
    bore = J.find_bore(pts) if feats.is_ring else None
    F = J.canonical_frame(pts, bore)
    c = bore["center"] if bore is not None else pts.mean(0)
    T = np.eye(4)
    T[:3, :3] = F
    T[:3, 3] = -F @ c
    mesh = mesh.copy()
    mesh.apply_transform(T)
    rgb, alpha = photo_rgb(photo, rd)
    return mesh, rgb, alpha, rd


def photo_rgb(path: Path, rd: dict):
    """The preprocessed photo (engine/preprocess.py): the bench input.png already is; training photos are
    preprocessed here the same way. Returns RGB float and alpha."""
    import preprocess as P
    im = Image.open(path)
    if im.mode != "RGBA" or rd["source"] not in ("bench", "bench_new"):
        pre = P.preprocess(path, background="transparent")
        im = pre.image
    a = np.asarray(im.convert("RGBA"), float) / 255
    return a[..., :3], a[..., 3]


def gray_of(rgb):
    return rgb @ np.array([0.30, 0.59, 0.11])


# --- the analysis common to every stage ----------------------------------------------------------

def analyse(mesh, rgb, alpha, rd, pitch=0.025):
    """Pose, face, grid, heightmap, rectified texture and its high-pass."""
    face_rd = rd.get("face", {})
    pts, _ = J.sample_surface(mesh, 400_000, 1)
    pmask = alpha > 0.5
    kw = dict(band=face_rd.get("band", 2.0), max_turn_deg=face_rd.get("max_turn_deg", 35.0),
              inset=face_rd.get("inset", 0.15))
    if "up" in face_rd:  # the reading names the face's direction
        face = SD.top_face(mesh, np.asarray(face_rd["up"], float), **kw)
        pose, cands = SD.register(pts, pmask, facing=face.n), []
    else:
        face, pose, cands = SD.find_face(mesh, pts, pmask, **kw)
    grid = SD.Grid(face.lo, face.hi, pitch)
    hm = SD.heightmap(mesh, face, grid)
    # the reference surface h over the region that is rebuilt: the top a cut goes into ('upper', intaglio)
    # or the field a relief stands on ('lower')
    fl_rings = flatten_rings(face, rd)
    # the region h is fitted over (and the motif read in): the flatten region, else 'surface_region'
    # (a sunk panel inside its frame that keeps its sculpt), else the footprint
    sr = rd.get("surface_region")
    sr_rings = fl_rings or (flatten_rings(face, {"flatten": sr}) if sr else None)
    region = SD._raster(sr_rings, grid) if sr_rings else face.footprint_mask(grid)
    env = rd.get("envelope", "upper" if rd.get("polarity", "dark") == "dark" else "lower")
    face, hm = face.refit(grid, hm, region, env)
    gray = gray_of(rgb)
    tex, valid, ppm = SD.rectify(gray, pose, face, grid, hm, mesh_pts=pts)
    sig = rd.get("hp_sigma_mm", 0.8) / pitch
    hp = SD.highpass(tex, valid, sig)
    # the AI mesh's own soft relief pins the residual shift of the photo on the face
    rel = SD.highpass(SD._fill_nan(hm), valid, sig)
    sign = 1 if rd.get("polarity", "dark") == "dark" else -1
    shift, z = SD.align_shift(hp, rel, valid, int(round(rd.get("max_shift_mm", 0.6) / pitch)), sign)
    if z >= rd.get("shift_min_z", 5.0):
        hp = ndi.shift(hp, shift, order=0, mode="constant")
    else:
        shift = (0, 0)
    fp_valid = face.footprint_mask(grid) & np.isfinite(hm)
    return {"face": face, "grid": grid, "hm": hm, "pose": pose, "tex": tex, "valid": valid, "ppm": ppm,
            "hp": hp, "pts": pts, "shift": shift, "shift_z": z, "gray": gray, "pmask": pmask, "fp_valid": fp_valid,
            "face_candidates": cands, "flatten_rings": fl_rings, "region_rings": sr_rings}


def region_rings(face, frac):
    """uv rings of a box given as fractions of the face extent, as seen in the sheets (x right, y down)."""
    x0, y0, x1, y1 = frac
    u0, u1 = face.lo[0] + x0 * (face.hi[0] - face.lo[0]), face.lo[0] + x1 * (face.hi[0] - face.lo[0])
    v1, v0 = face.hi[1] - y0 * (face.hi[1] - face.lo[1]), face.hi[1] - y1 * (face.hi[1] - face.lo[1])
    return [np.array([[u0, v0], [u1, v0], [u1, v1], [u0, v1]])]


def flatten_rings(face, rd):
    """The region rebuilt to h (readings 'flatten'): True → the footprint, {'inset_mm'} → the footprint
    shrunk (a table inside its bezel), {'region_frac'} → a box on the face (a patch on a sculpt)."""
    import manifold3d as m3d
    fl = rd.get("flatten", True)
    if fl is True:
        return face.footprint
    if not fl:
        return None
    cs = SD.cross_section(face.footprint)
    if "inset_mm" in fl:
        cs = cs.offset(-fl["inset_mm"], m3d.JoinType.Round)
    if "region_frac" in fl:
        cs = cs ^ SD.cross_section(region_rings(face, fl["region_frac"]))
    return [np.asarray(p) for p in cs.to_polygons()]


def split_strokes(A, rd):
    """Stroke masks: from the AI mesh's soft relief, from the photo, and their combination (the relief says
    where, the photo sharpens it near there). Returns {'relief', 'photo', 'both'} and the face centre."""
    g, face = A["grid"], A["face"]
    mode = "intaglio" if rd.get("polarity", "dark") == "dark" else "relief"
    fpv = A["fp_valid"]
    if A.get("region_rings"):
        fpv = fpv & SD._raster(A["region_rings"], g)
    rel = SD.relief_strokes(A["hm"], fpv, g.pitch, mode, thr_mm=rd.get("relief_thr_mm", 0.06),
                            edge=rd.get("edge", 0.25), absolute=rd.get("relief_absolute", False))
    pho = SD.strokes(A["hp"], A["valid"], rd.get("polarity", "dark"), thr=rd.get("thr", 1.0), pitch=g.pitch,
                     min_area=rd.get("min_area", 0.03), edge=rd.get("edge", 0.25))
    both = rel | (pho & ndi.binary_dilation(rel, iterations=int(round(0.3 / g.pitch))))
    U, V = g.centres()
    fp = face.footprint_mask(g)
    centre = rd.get("centre", (float(U[fp].mean()), float(V[fp].mean())))
    A["relief_strokes"], A["photo_strokes"] = rel, pho
    return {"relief": rel, "photo": pho, "both": both}, centre


def segment_mask(A, centre, seg):
    """A word's strokes: the radial band [r0, r1] mm and the angular sector [a0, a1]° about the centre."""
    g = A["grid"]
    U, V = g.centres()
    rr = np.hypot(U - centre[0], V - centre[1])
    m = np.ones(g.shape, bool)
    if "band_mm" in seg:
        m &= (rr >= seg["band_mm"][0]) & (rr <= seg["band_mm"][1])
    if "sector_deg" in seg:
        a = np.degrees(np.arctan2(V - centre[1], U - centre[0]))
        a0, a1 = seg["sector_deg"]
        m &= ((a - a0) % 360) <= ((a1 - a0) % 360)
    if "region_frac" in seg:
        m &= SD._raster(region_rings(A["face"], seg["region_frac"]), g)
    return m


def poly_rings(face, pts):
    """uv ring of a polygon given as fractions of the face extent, as seen in the sheets (x right, y down)."""
    lo, hi = face.lo, face.hi
    return [np.array([[lo[0] + x * (hi[0] - lo[0]), hi[1] - y * (hi[1] - lo[1])] for x, y in pts])]


def crisp_layer(A, L):
    """readings 'crisp' layer → surface_detail.crisp_relief over the bars whose walls are soft
    (wall_width > RULES['soft_wall_min']); a bar whose wall is already a step keeps the AI's sculpt."""
    g, face = A["grid"], A["face"]
    region = None
    if "region_poly_frac" in L:
        region = SD._raster(poly_rings(face, L["region_poly_frac"]), g)
    elif "region_frac" in L:
        region = SD._raster(region_rings(face, L["region_frac"]), g)
    labels, base = SD.raised_strokes(A["hm"], A["fp_valid"], g.pitch, region,
                                     **{k: L[k] for k in ("open_mm", "min_height", "edge_frac") if k in L})
    walls = SD.wall_width(A["hm"], labels, base, g.pitch)
    soft_min = L.get("soft_wall_min", SD.RULES["soft_wall_min"])
    soft = [w["bar"] for w in walls if w["wall_mm"] > soft_min]
    A["crisp"] = {"labels": labels, "base": base, "walls": walls, "soft": soft}
    rep = {"walls_before": walls, "soft_wall_min_mm": soft_min, "rebuilt": soft}
    if not soft:
        rep["kept"] = "every bar's wall is already a step: the AI's version is kept"
        return {"kind": "crisp", "cutters": [], "retainers": [], "report": rep}
    sel = np.where(np.isin(labels, soft), labels, 0)
    cut, ret, r = SD.crisp_relief(face, g, A["hm"], sel, A["fp_valid"],
                                  **{k: L[k] for k in ("halo", "chamfer") if k in L})
    rep.update(r)
    return {"kind": "crisp", "cutters": cut, "retainers": ret, "report": rep}


def build_one(mesh, A, rd):
    """readings layers → (Setting, report, layouts, masks)."""
    masks, centre = split_strokes(A, rd)
    g, face = A["grid"], A["face"]
    layers, layouts, taken = [], [], np.zeros(g.shape, bool)
    for L in rd.get("layers", []):
        if L["kind"] != "lettering":
            continue
        src = masks[L.get("from", "both")]
        words = []
        for seg in L.get("segments", [L]):
            sm = src & segment_mask(A, centre, seg)
            if sm.sum() * g.pitch ** 2 < 0.2:
                print(f"lettering {seg['text']!r}: no strokes in its band", flush=True)
                continue
            # an arc is fitted about the face centre; a line about its own strokes
            words.append({"text": seg["text"], "target": sm, "kind": seg.get("layout", "arc"),
                          "centre": seg.get("centre", centre if seg.get("layout", "arc") == "arc" else None),
                          "font": L.get("font"), "sides": tuple(seg.get("sides", ("outer", "inner"))),
                          "direction_deg": seg.get("direction_deg")})
        if not words:
            continue
        # the caps of the words of a reading: opt-in ("shared_cap": true), the second word within 0.8-1.0 x the anchor's
        # (fit_words). Runs 8-9 (#76) pinned every word to one cap and made both real pieces worse, FINE_DETAIL.md §6
        # the fit score: "dice" (default), "centreline" (blind to stroke width) or "cleaned" (letter_mask first;
        # FINE_DETAIL.md §8-9), opt-in per reading
        lays, fit_rep = SD.fit_words(words, g, shared=L.get("shared_cap", False), metric=L.get("fit_metric", "dice"))
        fit_rep["metric"] = L.get("fit_metric", "dice")
        A.setdefault("fit_words", []).append(fit_rep)
        for w in words:  # what letter_mask keeps of each word's band, whatever the metric (save_letters, #76 item 2)
            kw = {k: w[k] for k in ("centre", "direction_deg") if k in w}
            A.setdefault("letter_masks", []).append((w["target"], SD.letter_mask(w["target"], g, w["kind"], **kw)))
        print("lettering fit", fit_rep, flush=True)
        for w, lay in zip(words, lays):
            taken |= ndi.binary_dilation(SD._raster(lay.rings(), g) | w["target"], iterations=int(round(0.25 / g.pitch)))
            if "around_mm" in L:  # rebuild only a halo round the letters; the emblem beside them stays
                import manifold3d as m3d
                lay.space_max = L.get("space_max_mm")  # a crowded arc word stays in its sector; the build keeps to it too
                lay.space(min(SD.RULES["web_min"], 0.3))  # final spacing before the halo is drawn
                halo = SD.cross_section(lay.rings()).offset(L["around_mm"], m3d.JoinType.Round)
                A["flatten_rings"] = (A.get("flatten_rings") or []) + [np.asarray(q) for q in halo.to_polygons()]
            layouts.append(lay)
            layers.append({"kind": "lettering", "layout": lay, "mode": L.get("mode", "intaglio"),
                           **({"depth": L["depth"]} if "depth" in L else {})})
    for L in rd.get("layers", []):
        kind = L["kind"]
        if kind == "lettering":
            continue
        if kind == "crisp":  # raised bars the AI kept in place: rebuilt only where their walls are measurably soft
            layers.append(crisp_layer(A, L))
            continue
        if kind == "motif":
            m = masks[L.get("from", "relief")] & ~taken
            if "region_frac" in L:
                m &= SD._raster(region_rings(face, L["region_frac"]), g)
            if "band_mm" in L:
                m &= segment_mask(A, centre, L)
            if "monoline" in L:  # bar strokes (a monogram): the centre line swept to a uniform width
                from skimage.morphology import skeletonize
                sk = SD._prune(skeletonize(m), int(round(0.3 / g.pitch)))
                m = ndi.distance_transform_edt(~sk) * g.pitch <= L["monoline"] / 2
            m = SD.castable_mask(m, g.pitch)
            lay_m = {"kind": "motif", "rings": SD.mask_to_rings(m, g), "mode": L.get("mode", "intaglio"),
                     **{k: L[k] for k in ("depth", "technique") if k in L}}
            if L.get("depth") == "auto" and m.any():
                # as proud as the AI made it (its p90 over the strokes), so the rebuilt strokes are crisp,
                # not lower than the soft ones
                lay_m["depth"] = float(np.clip(np.percentile(SD._fill_nan(A["hm"])[m], 90), 0.3, 0.8))
            if "around_mm" in L:  # flatten only a halo round these strokes: the sculpt beside them stays
                import manifold3d as m3d
                halo = SD.cross_section(lay_m["rings"]).offset(L["around_mm"], m3d.JoinType.Round)
                A["flatten_rings"] = (A.get("flatten_rings") or []) + [np.asarray(q) for q in halo.to_polygons()]
            layers.append(lay_m)
        else:
            layers.append(dict(L))
    setting, rep = SD.build_detail(mesh, face, layers, flatten_face=A.get("flatten_rings") or False)
    rep["layouts"] = [lay.to_json() for lay in layouts]
    rep["fit_words"] = A.get("fit_words", [])
    st = masks["both"] | masks["relief"]
    return setting, rep, layouts, (st, taken, masks)


# --- pictures ------------------------------------------------------------------------------------

def _u8(a):
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def grid_img(a, lo=None, hi=None):
    """A uv raster as an image, +v up (as seen from outside the face)."""
    a = np.asarray(a, float)
    if lo is None:
        lo, hi = np.nanpercentile(a, 1), np.nanpercentile(a, 99)
    return _u8((a[::-1] - lo) / max(1e-9, hi - lo) * 255)


def photo_crop(rgb, pose, face, margin=0.25, size=640):
    ring = max(face.footprint, key=lambda r: abs(SD._ring_area(r)))  # the outline, not a hole
    P = face.to3d(ring[:, 0], ring[:, 1], 0.0)
    uv, _ = pose.project(P)
    lo, hi = uv.min(0), uv.max(0)
    pad = (hi - lo).max() * margin
    box = [int(max(0, lo[0] - pad)), int(max(0, lo[1] - pad)), int(min(rgb.shape[1], hi[0] + pad)),
           int(min(rgb.shape[0], hi[1] + pad))]
    im = Image.fromarray((rgb * 255).astype(np.uint8)).crop(box)
    im.thumbnail((size, size), Image.LANCZOS)
    return im


def zoom_render(mesh, pose, face, size=640, metal="yellow", n=3_000_000):
    """Point-splat render (judge.render_points) of the face neighbourhood from the photo-matched view."""
    import trimesh
    u, v, w = face.uvw(mesh.triangles_center)
    sel = (u > face.lo[0] - 1.5) & (u < face.hi[0] + 1.5) & (v > face.lo[1] - 1.5) & (v < face.hi[1] + 1.5) & (w > -4)
    sub = mesh.submesh([np.nonzero(sel)[0]], append=True)
    P, fid = trimesh.sample.sample_surface(sub, n, seed=2)
    N = sub.face_normals[fid]
    ring = max(face.footprint, key=lambda r: abs(SD._ring_area(r)))  # the outline, not a hole
    Q = face.to3d(ring[:, 0], ring[:, 1], 0.0) @ pose.R.T
    lo, hi = Q[:, :2].min(0), Q[:, :2].max(0)
    frame = (float((lo[0] + hi[0]) / 2), float((lo[1] + hi[1]) / 2), float(max(hi - lo) / 2 * 1.2))
    img, _ = J.render_points(P, N, pose.R, size, metal=metal, frame=frame)
    return Image.fromarray(img)


def sheet(panels, labels, path, cell=480, cols=3, title=""):
    rows = math.ceil(len(panels) / cols)
    canvas = Image.new("RGB", (cols * cell, rows * (cell + 22) + 24), "white")
    d = ImageDraw.Draw(canvas)
    d.text((6, 4), title, fill="black")
    for k, (im, lab) in enumerate(zip(panels, labels)):
        im = im.convert("RGB")
        im.thumbnail((cell, cell), Image.LANCZOS)
        x, y = (k % cols) * cell, 24 + (k // cols) * (cell + 22)
        canvas.paste(im, (x + (cell - im.width) // 2, y + 20 + (cell - im.height) // 2))
        d.text((x + 4, y + 4), lab, fill="black")
    canvas.save(path, quality=88)


# --- stages ---------------------------------------------------------------------------------------

def stage_inspect(data, pid):
    mesh, rgb, alpha, rd = load_piece(data, pid)
    A = analyse(mesh, rgb, alpha, rd)
    masks, centre = split_strokes(A, rd)
    st = masks["both"]
    g = A["grid"]
    letters = np.zeros_like(st)
    for L in rd.get("layers", []):
        for seg in (L.get("segments", [L]) if L["kind"] == "lettering" else []):
            letters |= st & segment_mask(A, centre, seg)
    motif = st & ~letters
    hs = SD.hillshade(A["hm"], g.pitch)
    rgbm = np.stack([st * 255, letters * 255, motif * 255], -1)[::-1]
    full = Image.fromarray((rgb * 255).astype(np.uint8))
    cmpm = np.stack([A["photo_strokes"] * 255, A["relief_strokes"] * 255, np.zeros_like(st)], -1)[::-1]
    panels = [full, photo_crop(rgb, A["pose"], A["face"]), grid_img(np.where(A["valid"], A["tex"], np.nan)),
              grid_img(np.clip(A["hp"], -4, 4), -4, 4), Image.fromarray(hs), _u8(cmpm), _u8(rgbm),
              zoom_render(mesh, A["pose"], A["face"], metal=rd.get("metal", "yellow"))]
    labels = ["photo (preprocessed)", "photo (face crop)", "photo rectified onto the face (uv, +v up)",
              "high-pass (dark < 0 < bright)", "AI mesh heightmap over the face fit",
              "strokes: red photo, green mesh relief, yellow both", "used: red all, green letters band, blue motif",
              "AI mesh, photo-matched view (zoom)"]
    sheet(panels, labels, OUT / f"{pid}_inspect.jpg",
          cols=4, cell=420, title=f"{pid} inspect: pose IoU {A['pose'].iou:.3f}, {A['ppm']:.1f} photo px/mm on the face, "
                f"shift {A['shift']} (z {A['shift_z']:.1f})")
    U, V = g.centres()
    info = {"id": pid, "pose": A["pose"].to_json(), "face": A["face"].to_json(), "photo_px_per_mm": round(A["ppm"], 2),
            "valid_fraction": round(float(A["valid"].mean()), 3), "shift_px": list(A["shift"]),
            "shift_z": round(A["shift_z"], 2), "centre": [round(float(x), 3) for x in centre],
            "strokes": SD.stroke_stats(st, g.pitch), "face_extent_mm": (A["face"].hi - A["face"].lo).round(2).tolist(),
            "face_candidates": A["face_candidates"]}
    if st.any():
        rr = np.hypot(U - centre[0], V - centre[1])[st]
        info["stroke_radius_hist_mm"] = np.histogram(rr, bins=np.arange(0, 12.5, 0.5))[0].tolist()
    return info


def cast_summary(mesh, path, kind="ring"):
    import castability as CA
    mesh.export(path)
    rep, F = CA.analyse(str(path), kind=kind, scale=1.0, max_points=2_000_000)
    from bench_complex import cast_summary as cs
    return {"verdict": rep["verdict"], "checks": {k: v.get("verdict") for k, v in rep.get("checks", {}).items()},
            "summary": cs(rep)}, F


def save_letters(A, pid):
    """<pid>_letters.png: per lettering word, the band's strokes (red) and what letter_mask keeps of them (yellow)."""
    if not A.get("letter_masks"):
        return
    rows = [np.stack([t, k, np.zeros_like(t)], -1)[::-1] for t, k in A["letter_masks"]]
    w = max(r.shape[1] for r in rows)
    rows = [np.pad(r, ((0, 4), (0, w - r.shape[1]), (0, 0)), constant_values=0.3) for r in rows]
    Image.fromarray((np.concatenate(rows, 0) * 255).astype(np.uint8)).save(OUT / f"{pid}_letters.png")


def stage_build(data, pid):
    t0 = time.time()
    mesh, rgb, alpha, rd = load_piece(data, pid)
    A = analyse(mesh, rgb, alpha, rd)
    setting, rep, layouts, (st, letters, masks) = build_one(mesh, A, rd)
    save_letters(A, pid)
    out = SD.apply(mesh, [setting])
    face, g = A["face"], A["grid"]
    res = {"id": pid, "pose": A["pose"].to_json(), "photo_px_per_mm": round(A["ppm"], 2), "build": rep,
           "watertight": bool(out.is_watertight), "bodies": int(out.body_count),
           "faces": len(out.faces), "volume_change_mm3": round(float(out.volume - mesh.volume), 3)}
    depth = max([L.get("depth_mm", 0) for L in rep["layers"]] + [0.15])
    meas, smask, hm2 = SD.measure(out, face, g, min(depth, 0.3))
    res["measured"] = meas
    reads = [SD.read_text(smask, g, lay) for lay in layouts]
    res["read_back"] = reads
    if "crisp" in A:  # the raised bars' walls on the built mesh, the same bars and field as before
        C = A["crisp"]
        res["crisp_walls_after"] = SD.wall_width(hm2, C["labels"], C["base"], g.pitch)
    dout = data / "out"
    dout.mkdir(exist_ok=True)
    kind = rd.get("cast_kind", "ring")
    res["castability_before"], _ = cast_summary(mesh, dout / f"{pid}_before.stl", kind)
    res["castability_after"], Fa = cast_summary(out, dout / f"{pid}_detail.stl", kind)
    if Fa is not None:
        import castability as CA
        CA.heatmap(Fa, str(OUT / f"{pid}_heat_after.png"), f"{pid} with fine detail")
    # sheets: the bench judge layout (before and after) and the zoom sheet
    from bench_complex import judge_sheet
    photo = OUT / f"{pid}_photo.png"
    Image.fromarray((np.dstack([rgb, alpha]) * 255).astype(np.uint8), "RGBA").save(photo)
    metal = rd.get("metal", "yellow")
    judge_sheet(out, photo, OUT / f"{pid}_sheet_after.jpg", f"{pid} with fine detail", metal)
    judge_sheet(mesh, photo, OUT / f"{pid}_sheet_before.jpg", f"{pid} as generated", metal)
    photo.unlink()
    hs0, hs1 = SD.hillshade(A["hm"], g.pitch), SD.hillshade(hm2, g.pitch)
    fit = np.zeros(g.shape + (3,), np.uint8)
    fit[..., 0] = st * 255
    for lay in layouts:
        fit[..., 1] |= (SD._raster(lay.rings(), g) * 255).astype(np.uint8)
    sheet([photo_crop(rgb, A["pose"], face), zoom_render(mesh, A["pose"], face, metal=metal),
           zoom_render(out, A["pose"], face, metal=metal), _u8(fit[::-1]), Image.fromarray(hs0), Image.fromarray(hs1)],
          ["photo (face crop)", "AI mesh as generated (photo-matched view)", "with fine detail (same view)",
           "photo strokes (red) vs re-set lettering (green)", "heightmap before", "heightmap after"],
          OUT / f"{pid}_detail.jpg",
          title=f"{pid}: read back {[r['read'] for r in reads]}; strokes {meas['stroke'].get('stroke_width_mm')}; "
                f"depth {meas.get('depth_mm')}")
    res["seconds"] = round(time.time() - t0, 1)
    return res


def stage_calibrate(data, pid):
    """Known answer: the designer's own detail vs the detail rebuilt on its melted head from its photo."""
    from melt import melt
    t0 = time.time()
    mesh, rgb, alpha, rd = load_piece(data, pid)
    # the designer's detail, measured on the designer mesh with the same face machinery
    A0 = analyse(mesh, rgb, alpha, rd)
    face, g = A0["face"], A0["grid"]
    hm0 = SD.heightmap(mesh, face, g)
    lv = SD._fill_nan(hm0)
    fp = ndi.binary_erosion(face.footprint_mask(g), iterations=8)
    mode = rd.get("calib_mode", "intaglio")
    truth = (lv < -0.1) & fp if mode == "intaglio" else (lv > 0.1) & fp
    tvals = lv[truth]
    designer = {"stroke": SD.stroke_stats(truth, g.pitch, inside=fp),
                "depth_mm": {"p50": round(float(np.median(np.abs(tvals))), 3),
                             "p90": round(float(np.percentile(np.abs(tvals), 90)), 3)} if truth.any() else None}
    # melt the head the way image-to-3D does (form at ~1 mm, everything under 0.3 gone), keep the rest
    corners = np.array([face.to3d(u, v, w) for u in (face.lo[0], face.hi[0]) for v in (face.lo[1], face.hi[1])
                        for w in (-2.5, 1.5)])
    box = (corners.min(0) - 0.5, corners.max(0) + 0.5)
    melted = melt(mesh, box=box)
    A = analyse(melted, rgb, alpha, rd)
    A["face"], A["grid"] = face, g  # same face frame: the comparison is cell by cell
    A["hm"] = SD.heightmap(melted, face, g)
    A["fp_valid"] = face.footprint_mask(g) & np.isfinite(A["hm"])
    A["flatten_rings"] = A0["flatten_rings"]
    tex, valid, ppm = SD.rectify(A["gray"], A["pose"], face, g, A["hm"], mesh_pts=A["pts"])
    sig = rd.get("hp_sigma_mm", 0.8) / g.pitch
    A["hp"], A["valid"] = SD.highpass(tex, valid, sig), valid
    setting, rep, layouts, (st, letters, masks) = build_one(melted, A, rd)
    save_letters(A, pid)
    rebuilt = SD.apply(melted, [setting])
    depth = max([L.get("depth_mm", 0) for L in rep["layers"]] + [0.15])
    meas, smask, hm2 = SD.measure(rebuilt, face, g, min(depth, 0.3), mode=mode)
    inter = (smask & truth).sum()
    iou = float(inter / max(1, (smask | truth).sum()))
    # tolerance IoU: a cell counts if the other mask is within 0.15 mm (registration + raster)
    tol = int(round(0.15 / g.pitch))
    near_t = ndi.binary_dilation(truth, iterations=tol)
    near_s = ndi.binary_dilation(smask, iterations=tol)
    prec = float((smask & near_t).sum() / max(1, smask.sum()))
    rec = float((truth & near_s).sum() / max(1, truth.sum()))
    dout = data / "out"
    dout.mkdir(exist_ok=True)
    res = {"id": pid, "designer": designer, "rebuilt": meas, "build": rep, "pose": A["pose"].to_json(),
           "photo_px_per_mm": round(ppm, 2), "mask_iou": round(iou, 3),
           "precision_0.15": round(prec, 3), "recall_0.15": round(rec, 3),
           "melted_detail_left": SD.stroke_stats((SD._fill_nan(SD.heightmap(melted, face, g)) < -0.1) & fp
                                                 if mode == "intaglio" else
                                                 (SD._fill_nan(SD.heightmap(melted, face, g)) > 0.1) & fp, g.pitch)}
    # lettering: read back off the rebuilt mesh (legible?) and off the DESIGNER's own letters with the
    # fitted layout (is it where the designer put it, in the same letters?)
    res["read_back"] = [SD.read_text(smask, g, lay) for lay in layouts]
    res["read_designer_with_layout"] = [SD.read_text(truth, g, lay) for lay in layouts]
    res["castability_designer"], _ = cast_summary(mesh, dout / f"{pid}_designer.stl")
    res["castability_rebuilt"], _ = cast_summary(rebuilt, dout / f"{pid}_rebuilt.stl")
    hsm = SD.hillshade(SD.heightmap(melted, face, g), g.pitch)
    cmp_ = np.stack([truth * 255, smask * 255, np.zeros_like(truth)], -1)[::-1]
    sheet([photo_crop(rgb, A["pose"], face), Image.fromarray(SD.hillshade(hm0, g.pitch)), Image.fromarray(hsm),
           Image.fromarray(SD.hillshade(hm2, g.pitch)), _u8(cmp_), zoom_render(rebuilt, A["pose"], face)],
          ["designer photo (face crop)", "designer heightmap (the answer)", "melted (what image-to-3D keeps)",
           "rebuilt from the photo", "designer (red) vs rebuilt (green), yellow = both", "rebuilt, photo view"],
          OUT / f"{pid}_calibrate.jpg",
          title=f"{pid} calibration: IoU {iou:.2f}, precision {prec:.2f} / recall {rec:.2f} at 0.15 mm")
    res["seconds"] = round(time.time() - t0, 1)
    return res


CREDIT_CAP = 80  # issue #76 budget for new Tripo generations (bench pieces never generated before)


def stage_generate(data, pid):
    """A bench signet/engraved piece the benchmark never generated (bench-complex-v1 stopped at 12): Tripo
    v3.1 Ultra on the preprocessed photo, exactly the bench's request, through the Tripo cache (paid once;
    every later run is a cache hit at 0 credits), then the bench's own evaluate path (nominal size →
    engine/repair.py). Spend is capped at CREDIT_CAP over all runs (credits.json, each task's own
    credits_consumed)."""
    import repair as R
    import tripo_generate as T
    from bench_complex import MODEL, NOMINAL_MM
    rd = READINGS["pieces"][pid]
    ledger_p = HERE / "credits.json"
    ledger = json.loads(ledger_p.read_text()) if ledger_p.exists() else {"cap": CREDIT_CAP, "tasks": {}}
    spent = sum(float(v.get("credits") or 0) for v in ledger["tasks"].values())
    tr = data / "tripo"
    tr.mkdir(exist_ok=True)
    from bench_complex import photo_of
    photo = T.preprocess_photo(pid, photo_of(data, pid), tr)
    hdr = {"Authorization": f"Bearer {T.api_key()}"}
    base = T.pick_base(hdr)

    def guard(step):
        if spent + 40 > CREDIT_CAP:
            raise RuntimeError(f"credit cap: {spent:.0f} spent + 40 > {CREDIT_CAP}")

    T.generate(base, pid, photo, MODEL, hdr, tr, autofix=True, before_paid=guard)
    task = json.loads((tr / f"{pid}.task.json").read_text())
    hit = bool(task.get("cache_hit"))
    if pid not in ledger["tasks"]:
        ledger["tasks"][pid] = {"task_id": task.get("task_id"), "credits": 0 if hit else task.get("credits_consumed", 40),
                                "cache_hit": hit}
        ledger_p.write_text(json.dumps(ledger, indent=1))
    raw = R.scale_to(R.load_mesh(tr / f"{pid}.glb", units="none"), NOMINAL_MM[rd["category"]])
    fixed, rep = R.repair(raw)
    (data / "bench").mkdir(exist_ok=True)
    fixed.export(data / "bench" / f"{pid}_repaired.stl")
    import shutil
    shutil.copy(photo, data / "bench" / f"{pid}.input.png")
    (data / "out").mkdir(exist_ok=True)
    shutil.copy(tr / f"{pid}.glb", data / "out" / f"{pid}.glb")
    return {"id": pid, "cache_hit": hit, "credits": ledger["tasks"][pid]["credits"],
            "spent_total": sum(float(v.get("credits") or 0) for v in ledger["tasks"].values()),
            "repair": {k: rep.get(k) for k in ("watertight", "shells_in", "shells_out", "faces_out")}}


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["generate", "inspect", "build", "calibrate"])
    ap.add_argument("data")
    ap.add_argument("--only", default="")
    a = ap.parse_args(argv)
    OUT.mkdir(exist_ok=True)
    data = Path(a.data)
    ids = [k for k, v in READINGS["pieces"].items() if a.stage in v.get("stages", ["inspect", "build"])
           and (not a.only or k in a.only.split(","))]
    fn = {"generate": stage_generate, "inspect": stage_inspect, "build": stage_build,
          "calibrate": stage_calibrate}[a.stage]
    path = OUT / f"{a.stage}.json"
    done = json.loads(path.read_text()) if path.exists() else {}
    for pid in ids:
        try:
            r = fn(data, pid)
        except Exception as e:  # noqa: BLE001 - one piece failing is a result, not a crash
            import traceback
            traceback.print_exc()
            r = {"id": pid, "error": repr(e)[:400]}
        print(json.dumps(r, default=str), flush=True)
        done[pid] = r
        path.write_text(json.dumps(done, indent=1, default=str))


if __name__ == "__main__":
    main(sys.argv[1:])
