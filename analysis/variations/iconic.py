"""Two iconic-style source designs for the Phase 3c calibration, built from the knowledge base (no photo, no
credits): procedural meshes from the `distinctive` elements in
`knowledge/expert/design_vocabulary/brand_markers.yaml`, rendered with engine/judge.py's studio renderer.

  love_bangle   cartier.love style: flat-profile rigid OVAL band with low raised rims + a row of evenly spaced
                flat slotted screw-head motifs on the outer face
  quatrefoil    vca.alhambra style: quatrefoil outline + beaded rim + flat inlaid centre (white mother-of-pearl)

Run: cd engine && uv run python ../analysis/variations/iconic.py   → analysis/variations/sources/*.png + specs
"""
import json
import math
import os
import sys

import numpy as np
import trimesh
from PIL import Image
from shapely.geometry import Point
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
import judge as J  # noqa: E402


def swept_band(a=29.0, b=24.0, width=6.1, thick=2.4, rim=0.25, n=360):
    """Oval band: a closed profile (radial offset, axial z) swept around an ellipse in the XY plane."""
    w, t = width / 2, thick
    prof = [(0, -w), (t, -w), (t + rim, -w + 0.35), (t + rim, -w + 0.75), (t, -w + 0.9), (t, w - 0.9),
            (t + rim, w - 0.75), (t + rim, w - 0.35), (t, w), (0, w)]
    m = len(prof)
    verts = []
    for i in range(n):
        u = 2 * math.pi * i / n
        p = np.array([a * math.cos(u), b * math.sin(u)])
        nrm = np.array([math.cos(u) / a, math.sin(u) / b])
        nrm /= np.linalg.norm(nrm)
        for r, z in prof:
            q = p + r * nrm
            verts.append((q[0], q[1], z))
    faces = []
    for i in range(n):
        for j in range(m):
            a0, a1 = i * m + j, i * m + (j + 1) % m
            b0, b1 = ((i + 1) % n) * m + j, ((i + 1) % n) * m + (j + 1) % m
            faces += [(a0, b0, a1), (a1, b0, b1)]
    return trimesh.Trimesh(np.array(verts), np.array(faces), process=True)


def screw_head(r=1.35, h=0.5, slot=0.3):
    """A flat slotted screw head, axis +z, sitting on z=0: two half discs with a slot between them."""
    halves = []
    for s in (-1, 1):
        c = trimesh.creation.cylinder(radius=r, height=h, sections=48)
        box = trimesh.creation.box(extents=(2 * r + 1, 2 * r + 1, h + 1))
        box.apply_translation((0, s * (r + 0.5 + slot / 2), 0))
        halves.append(trimesh.boolean.intersection([c, box], engine="manifold"))
    m = trimesh.util.concatenate(halves)
    m.apply_translation((0, 0, h / 2))
    return m


def love_bangle():
    a, b, thick = 29.0, 24.0, 2.4
    parts = [swept_band(a, b, thick=thick)]
    for k in range(10):
        u = 2 * math.pi * (k + 0.5) / 10
        p = np.array([a * math.cos(u), b * math.sin(u)])
        nrm = np.array([math.cos(u) / a, math.sin(u) / b])
        nrm /= np.linalg.norm(nrm)
        q = p + (thick - 0.05) * nrm
        s = screw_head()
        # local z → outward normal; local y (slot direction) → band axis z, rotated a little per screw
        tang = np.array([-nrm[1], nrm[0], 0])
        R = np.eye(4)
        R[:3, 0], R[:3, 1], R[:3, 2] = tang, (0, 0, 1), (nrm[0], nrm[1], 0)
        s.apply_transform(trimesh.transformations.rotation_matrix(math.radians(35 + 23 * k), (0, 0, 1)))
        s.apply_transform(R)
        s.apply_translation((q[0], q[1], 0))
        parts.append(s)
    return trimesh.util.concatenate(parts)


def quatrefoil():
    lobe_r, off, depth = 5.6, 4.6, 2.0
    outline = unary_union([Point(x, y).buffer(lobe_r, 128) for x, y in ((off, 0), (-off, 0), (0, off), (0, -off))])
    inner = outline.buffer(-1.5)
    frame = trimesh.creation.extrude_polygon(outline.difference(inner), depth)
    back = trimesh.creation.extrude_polygon(outline, 0.8)
    beads = []
    ring = outline.buffer(-0.75).exterior
    for d in np.arange(0, ring.length, 0.95):
        p = ring.interpolate(d)
        s = trimesh.creation.icosphere(subdivisions=2, radius=0.42)
        s.apply_translation((p.x, p.y, depth + 0.05))
        beads.append(s)
    bail = trimesh.creation.torus(major_radius=1.6, minor_radius=0.45, major_sections=48, minor_sections=16)
    bail.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, (0, 1, 0)))
    bail.apply_translation((0, outline.bounds[3] + 1.3, depth / 2))
    inlay = trimesh.creation.extrude_polygon(inner.buffer(-0.05), depth - 0.25)
    return trimesh.util.concatenate([frame, back, bail] + beads), inlay


def render_composite(parts, view, size=1024):
    """Render several (mesh, colour) parts in one frame; later parts are drawn over earlier ones."""
    pts_all = []
    for mesh, _ in parts:
        pts_all.append(J.sample_surface(mesh, 1_500_000, 0))
    R = J.view_rotation(*view)
    allp = np.concatenate([p for p, _ in pts_all]) @ R.T
    lo, hi = allp[:, :2].min(0), allp[:, :2].max(0)
    frame = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, max(hi - lo) / 2)
    out = np.full((size, size, 3), 255, np.uint8)
    for (pts, nrm), (_, col) in zip(pts_all, parts):
        img, mask = J.render_points(pts, nrm, R, size, metal="white" if col == "mop" else col, frame=frame)
        if col == "mop":  # matte nacre: soft light values with a faint pink-blue sheen, not a metal mirror
            lum = img[mask].astype(float).mean(1, keepdims=True)
            img[mask] = np.clip(np.array([228, 224, 222]) + 0.12 * (lum - 128) * np.array([1.0, 0.9, 1.1]), 0, 255)
        out[mask] = img[mask]
    return Image.fromarray(out)


SPECS = {
    "love_bangle": {
        "piece": {"category": "bracelet", "type": "bracelet.bangle.hinged", "subtypes": []},
        "view": {"angle": "three_quarter", "copies": 1, "photo_kind": "cad_render"},
        "styles": ["style.contemporary"], "motifs": ["custom:screw_head"], "techniques": [], "stones": [],
        "shank": None, "head": None, "symmetry": "polar", "openwork": False,
        "metal": {"colour": "yellow", "secondary": None, "finish": ["high_polish"]}, "findings": [],
        "brand_markers": ["cartier.love"], "concept": [], "variable": [], "confidence": 0.9,
        "notes": "Flat oval rigid bangle with low raised rims; 10 flat slotted screw heads evenly spaced on the "
                 "outer face. Iconic-style source built from brand_markers.yaml cartier.love distinctive elements.",
        "schema_version": 1},
    "quatrefoil": {
        "piece": {"category": "pendant", "type": "pendant.geometric", "subtypes": []},
        "view": {"angle": "front", "copies": 1, "photo_kind": "cad_render"},
        "styles": ["style.classic"], "motifs": ["motif.quatrefoil"], "techniques": ["milgrain"],
        "stones": [{"role": "centre", "shape": "cabochon", "count": 1, "arrangement": "single", "setting": "bezel",
                    "size_rel": None, "size_ref": "piece_width", "size_mm_est": 16.0,
                    "setting_detail": "flat inlay in a beaded frame", "prongs": None,
                    "colour": "white mother-of-pearl", "count_visible": None}],
        "shank": None, "head": None, "symmetry": "polar", "openwork": False,
        "metal": {"colour": "yellow", "secondary": None, "finish": ["high_polish"]},
        "findings": [{"type": "bail.fixed", "detail": "small loop at the top lobe"}],
        "brand_markers": ["vca.alhambra"], "concept": [], "variable": [], "confidence": 0.9,
        "notes": "Quatrefoil frame with a beaded rim and a flat white inlay. Iconic-style source built from "
                 "brand_markers.yaml vca.alhambra distinctive elements.",
        "schema_version": 1},
}


def main():
    src = os.path.join(HERE, "sources")
    os.makedirs(src, exist_ok=True)
    love = love_bangle()
    love.apply_transform(trimesh.transformations.rotation_matrix(-math.pi / 2, (1, 0, 0)))  # band axis → y (up)
    render_composite([(love, "yellow")], (10, 22, 0)).save(os.path.join(src, "love_bangle.png"))
    metal, inlay = quatrefoil()
    render_composite([(metal, "yellow"), (inlay, "mop")], (0, 12, 0)).save(
        os.path.join(src, "quatrefoil.png"))
    for k, spec in SPECS.items():
        with open(os.path.join(HERE, "specs", f"{k}.json"), "w", encoding="utf-8") as f:
            json.dump({"source": "iconic", "photo": f"sources/{k}.png",
                       "spec_from": "hand-written from brand_markers.yaml / variation_grammar.yaml examples",
                       "spec": spec}, f, indent=1)
    print("ok")


if __name__ == "__main__":
    main()
