"""Fine detail below 0.5 mm in the customer job (#135, CB13; the rebuild itself is #76's engine/surface_detail.py).

Image-to-3D melts lettering, intaglio and crisp relief walls into a soft dip (CB13's SECRET DOORS reads as noise,
details 2/4). #76 rebuilt that layer the way a designer draws it, but only in the research runner
(analysis/fine_detail/run.py), so the delivered STL still carried the melted layer. This module is that runner's
analysis and build (moved here unchanged; run.py imports them) plus `rebuild`, the job step's guarded entry:

    rebuild(mesh, rgb, alpha, reading) -> (mesh, report)

The reading is the fine-detail reading of the photo (where the face is, stroke polarity, the lettering's text and
layout, grooves): recorded by the vision reader in development (analysis/fine_detail/readings.json, ledger #35),
the Anthropic reader at launch. The rebuild runs in judge.canonical_frame, the frame the readings were recorded in
(a reading's sectors are angles on the face's uv axes, which follow the world axes), and the result is mapped back.

It is kept only when every guard holds, else the job delivers its input unchanged (Unchanged):
  - one closed body, as many bodies as the input;
  - castability no worse than the input's (engine/castability.py, the verdict rank);
  - every re-set word reads back off the built mesh (surface_detail.read_text), so no wrong letters ship;
  - nothing within the finger hole changes (the cut is on the face; the bore is checked anyway).
"""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi

import judge as J
import surface_detail as SD

ROOT = Path(__file__).resolve().parents[1]
READINGS = ROOT / 'analysis' / 'fine_detail' / 'readings.json'
_RANK = {'pass': 0, 'warn': 1, 'fail': 2}
HALO_MM = 0.35       # CB13's recorded halo: the old letters' soft edge goes, the sculpt beside them stays


class Unchanged(Exception):
    """The rebuild ran but a guard failed: the job keeps its mesh (the reason is the report)."""


def recorded_reading(design_id: str) -> dict | None:
    """The recorded fine-detail reading of a design's photo (development, ledger #35), or None."""
    data = json.loads(READINGS.read_text())
    return data.get('pieces', data).get(design_id)


def gray_of(rgb):
    return rgb @ np.array([0.30, 0.59, 0.11])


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
    shrunk (a table inside its bezel), {'region_frac'} → a box on the face (a patch on a sculpt). Absent → None:
    only a halo round the re-cut strokes (halo_mm), so detail the reading does not list is not planed off."""
    import manifold3d as m3d
    fl = rd.get("flatten", False)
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


def halo_mm(L, rd):
    """How far round a layer's strokes the face is rebuilt: the layer's 'around_mm'; HALO_MM when the reading says
    nothing about flattening; None when its 'flatten' decides."""
    return L.get("around_mm", None if "flatten" in rd else HALO_MM)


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
                raise Unchanged(f"lettering {seg['text']!r}: no strokes in its band; a piece without one of its "
                                'words is not delivered')
            # an arc is fitted about the face centre; a line about its own strokes
            words.append({"text": seg["text"], "target": sm, "kind": seg.get("layout", "arc"),
                          "centre": seg.get("centre", centre if seg.get("layout", "arc") == "arc" else None),
                          "font": L.get("font"), "sides": tuple(seg.get("sides", ("outer", "inner"))),
                          "direction_deg": seg.get("direction_deg")})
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
            if (around := halo_mm(L, rd)) is not None:  # only a halo round the letters; the emblem beside them stays
                import manifold3d as m3d
                lay.space_max = L.get("space_max_mm")  # a crowded arc word stays in its sector; the build keeps to it too
                lay.space(min(SD.RULES["web_min"], 0.3))  # final spacing before the halo is drawn
                halo = SD.cross_section(lay.rings()).offset(around, m3d.JoinType.Round)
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
            if (around := halo_mm(L, rd)) is not None:  # only a halo round these strokes: the sculpt beside them stays
                import manifold3d as m3d
                halo = SD.cross_section(lay_m["rings"]).offset(around, m3d.JoinType.Round)
                A["flatten_rings"] = (A.get("flatten_rings") or []) + [np.asarray(q) for q in halo.to_polygons()]
            layers.append(lay_m)
        else:
            layers.append(dict(L))
    setting, rep = SD.build_detail(mesh, face, layers, flatten_face=A.get("flatten_rings") or False)
    rep["layouts"] = [lay.to_json() for lay in layouts]
    rep["fit_words"] = A.get("fit_words", [])
    st = masks["both"] | masks["relief"]
    return setting, rep, layouts, (st, taken, masks)


def _castability(mesh, kind):
    import castability as C
    rep, _ = C.analyse(np.asarray(mesh.triangles, np.float64), kind=kind, scale=1.0)
    return str(rep.get('verdict'))


def _bore(mesh, finger_id, axis=1):
    """Distance from the finger axis (job frame: axis Y through the origin) to the nearest metal, mm."""
    if not finger_id:
        return None
    P = np.asarray(mesh.vertices)
    r = np.hypot(*np.delete(P, axis, axis=1).T)
    return float(2 * r.min())


def rebuild(mesh, rgb, alpha, rd: dict, kind: str = 'ring', finger_id: float | None = None):
    """The reading's fine-detail layers rebuilt on `mesh` (the job's canonical frame). Returns (mesh, report);
    raises Unchanged when a guard fails (the job then keeps its input)."""
    import trimesh
    if not any(L.get('kind') == 'lettering' or L.get('kind') == 'motif' or L.get('kind') == 'crisp'
               for L in rd.get('layers', [])):
        raise Unchanged('the reading has no detail layer to rebuild')
    m0 = trimesh.Trimesh(mesh.vertices, mesh.faces, process=True)
    pts, _ = J.sample_surface(m0, 200_000, 0)
    feats = J.geometry_features(m0)
    bore = J.find_bore(pts) if feats.is_ring else None
    F = J.canonical_frame(pts, bore)
    c = bore['center'] if bore is not None else pts.mean(0)
    T = np.eye(4)
    T[:3, :3] = F
    T[:3, 3] = -F @ c
    work = m0.copy()
    work.apply_transform(T)
    A = analyse(work, rgb, alpha, rd)
    setting, rep, layouts, _ = build_one(work, A, rd)
    if rep.get('verdict') == 'fail':                    # a layer the reading asks for was refused (SF-04)
        raise Unchanged(f"a detail layer was refused: {'; '.join(map(str, rep.get('notes') or []))}")
    built = SD.apply(work, [setting])
    face, g = A['face'], A['grid']
    depth = max([L.get('depth_mm', 0) for L in rep['layers']] + [0.15])
    # raised letters stand above the face and cut ones below it: each word is measured on its own side
    modes = [L['mode'] for L in rep['layers'] if L['kind'] == 'lettering']
    meas = {m: SD.measure(built, face, g, min(depth, 0.3), mode=m) for m in dict.fromkeys(modes or ['intaglio'])}
    reads = [SD.read_text(meas[m][1], g, lay) for lay, m in zip(layouts, modes, strict=True)]
    built.apply_transform(np.linalg.inv(T))
    report = {'pose_iou': A['pose'].to_json().get('iou'), 'photo_px_per_mm': round(float(A['ppm']), 2),
              'layers': rep['layers'], 'layouts': rep['layouts'],
              'read_back': [{'text': lay.text, 'read': r.get('read')} for lay, r in zip(layouts, reads)],
              'measured': [{k: d[k] for k in ('mode', 'depth_mm', 'stroke') if k in d} for d, _, _ in meas.values()],
              'volume_change_mm3': round(float(built.volume - m0.volume), 3)}
    bodies0, bodies1 = int(m0.body_count), int(built.body_count)
    report |= {'watertight': bool(built.is_watertight), 'bodies': bodies1}
    if not built.is_watertight or bodies1 > bodies0:
        raise Unchanged(json.dumps(report | {'reason': f'not one closed body ({bodies1} bodies, watertight '
                                                       f'{built.is_watertight})'}, default=str))
    wrong = [r for r in report['read_back'] if _norm(r['read']) != _norm(r['text'])]
    if wrong:
        raise Unchanged(json.dumps(report | {'reason': f'the re-set words do not read back: {wrong}'}, default=str))
    b0, b1 = _bore(m0, finger_id), _bore(built, finger_id)
    if b0 is not None and abs(b1 - b0) > 0.01:
        raise Unchanged(json.dumps(report | {'reason': f'the bore moved: {b0:.3f} → {b1:.3f} mm'}, default=str))
    c0, c1 = _castability(m0, kind), _castability(built, kind)
    report['castability'] = {'before': c0, 'after': c1}
    if _RANK.get(c1, 2) > _RANK.get(c0, 2):
        raise Unchanged(json.dumps(report | {'reason': f'castability worse: {c0} → {c1}'}, default=str))
    report['applied'] = True
    return built, report


def _norm(s) -> str:
    """Spaces and the way an accent is stored do not count; capitals and small letters do."""
    return ''.join(unicodedata.normalize('NFC', str(s or '')).split())
