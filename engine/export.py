"""Factory deliverables: metal STL, Rhino 3DM (metal + gem solids on layers) and a one-page PDF spec sheet.

usage (library):
    deliver(job_dir, metal_mesh, stones, meta)          # writes everything below into job_dir
    export_stl(mesh, path)
    export_3dm(metal_mesh, stones, findings, meta, path, brep_parts=())
    spec_sheet(meta, mesh, stones, path)

Conventions: millimetres, finger axis = Y, head towards +Z (as in the training STLs).
`meta` keys (all optional): design, metal (a DENSITY key), ring_size_us or inner_diameter_mm, min_wall_mm
(from the checks step; estimated here when absent), notes.
Format description: analysis/EXPORT_FORMAT.md.
"""
import json
import math
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import manifold3d
import numpy as np
import rhino3dm
import trimesh
from PIL import Image, ImageDraw

DENSITY = {'gold_24k': 19.32, 'gold_18k_yellow': 15.5, 'gold_14k_yellow': 13.1,
           'gold_10k': 11.5, 'silver_925': 10.36, 'platinum_950': 20.7}  # g/cm3
METAL_LABEL = {'gold_24k': '24k gold', 'gold_18k_yellow': '18k yellow gold', 'gold_14k_yellow': '14k yellow gold',
               'gold_10k': '10k gold', 'silver_925': 'Silver 925', 'platinum_950': 'Platinum 950'}
DIAMOND_DENSITY = 3.52  # g/cm3; carat estimates assume diamond

# gem proportions as a fraction of the girdle width: table, crown height, girdle thickness, pavilion depth
CUTS = {'round': (0.57, 0.162, 0.03, 0.431), 'oval': (0.55, 0.14, 0.03, 0.43), 'pear': (0.55, 0.14, 0.03, 0.43),
        'marquise': (0.55, 0.14, 0.03, 0.43), 'cushion': (0.60, 0.15, 0.03, 0.50),
        'princess': (0.70, 0.10, 0.03, 0.60), 'emerald': (0.65, 0.12, 0.03, 0.45),
        'baguette': (0.65, 0.10, 0.03, 0.45)}
LAYERS = [('Metal', (212, 175, 55)), ('Stones', (185, 225, 255)), ('Findings', (160, 160, 160)),
          ('Reference', (255, 90, 90))]


@dataclass
class Stone:
    """A gem solid placed in its seat. size_mm: (d,) for round, (L, W) otherwise.
    position = girdle centre; direction = table normal (out of the seat); x_axis = length direction."""
    shape: str
    size_mm: tuple
    position: tuple
    direction: tuple = (0.0, 0.0, 1.0)
    setting: str = 'prong'
    x_axis: tuple | None = None
    material: str = 'diamond'
    extra: dict = field(default_factory=dict)

    @property
    def dims(self):
        s = tuple(float(v) for v in np.atleast_1d(self.size_mm))
        return (s[0], s[0]) if len(s) == 1 else s[:2]

    @property
    def size_label(self):
        L, W = self.dims
        return f'{L:.2f}' if self.shape == 'round' else f'{L:.2f}x{W:.2f}'

    @property
    def name(self):
        return f'{self.shape} {self.size_label} mm'


# ---------------------------------------------------------------- sizes and metal report

def ring_sizes(meta):
    """US / EU / inner diameter from meta['ring_size_us'] or meta['inner_diameter_mm'] (None if neither)."""
    if meta.get('inner_diameter_mm') is not None:
        d = float(meta['inner_diameter_mm'])
    elif meta.get('ring_size_us') is not None:
        d = 11.63 + 0.8128 * float(meta['ring_size_us'])
    else:
        return None
    return {'us': round((d - 11.63) / 0.8128, 2), 'eu': round(math.pi * d, 1), 'inner_diameter_mm': round(d, 2)}


def _manifold(mesh):
    return manifold3d.Manifold(manifold3d.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                                               tri_verts=np.asarray(mesh.faces, np.uint32)))


def min_wall_estimate(mesh, samples=3000, seed=0):
    """Wall thickness between opposing walls, in mm: inward rays from area-weighted surface samples, kept only
    when the hit face faces back (normals within ~45° of anti-parallel), so rays that cross a fillet or run into
    an adjacent face at a concave corner do not count. Returns the 1st percentile (a robust minimum)."""
    pts, fi = trimesh.sample.sample_surface(mesh, samples, seed=seed)
    n = mesh.face_normals[fi]
    o = pts - n * 1e-4
    loc, ri, ti = mesh.ray.intersects_location(o, -n, multiple_hits=False)
    keep = np.einsum('ij,ij->i', mesh.face_normals[ti], n[ri]) < -0.7
    t = np.linalg.norm(loc - o[ri], axis=1)[keep]
    return float(np.percentile(t, 1)) if len(t) else None


def metal_report(mesh, meta=None):
    """Volume (manifold3d), watertight status, weight per alloy, overall size and minimum wall."""
    meta = meta or {}
    man = _manifold(mesh)
    watertight = man.status() == manifold3d.Error.NoError and bool(mesh.is_watertight)
    vol = float(man.volume()) if watertight else float(abs(mesh.volume))
    wall = meta.get('min_wall_mm')
    return {'volume_mm3': round(vol, 3), 'watertight': watertight, 'bodies': int(mesh.body_count),
            'weights_g': {k: round(vol * rho / 1000, 2) for k, rho in DENSITY.items()},
            'extents_mm': [round(float(e), 2) for e in mesh.extents],
            'min_wall_mm': round(float(wall if wall is not None else min_wall_estimate(mesh) or 0), 2),
            'min_wall_source': 'checks' if wall is not None else 'estimated: 1st pct of opposing-wall rays'}


# ---------------------------------------------------------------- gem solids

def _outline(shape, L, W, n=64):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    c, s = np.cos(t), np.sin(t)
    if shape in ('round', 'oval'):
        return np.c_[L / 2 * c, W / 2 * s]
    if shape == 'marquise':
        return np.c_[L / 2 * c, W / 2 * s * np.abs(s) ** 0.5]
    if shape == 'pear':  # round end at -x, point at +x
        return np.c_[L / 2 * c, W / 2 * s * np.where(c > 0, np.abs(s) ** 0.5, 1)]
    if shape == 'cushion':
        e = 2 / 4
        return np.c_[L / 2 * np.sign(c) * np.abs(c) ** e, W / 2 * np.sign(s) * np.abs(s) ** e]
    k = {'emerald': 0.15 * W, 'princess': 0.02 * W}.get(shape, 0.0)  # corner chamfer
    a, b = L / 2, W / 2
    poly = np.array([(a, -b + k), (a, b - k), (a - k, b), (-a + k, b), (-a, b - k), (-a, -b + k),
                     (-a + k, -b), (a - k, -b)])
    seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[poly, poly[:1]], axis=0), axis=1))]
    u = np.linspace(0, seg[-1], n, endpoint=False)
    closed = np.r_[poly, poly[:1]]
    return np.c_[np.interp(u, seg, closed[:, 0]), np.interp(u, seg, closed[:, 1])]


def _frame(stone):
    d = np.asarray(stone.direction, float)
    d /= np.linalg.norm(d)
    x = np.asarray(stone.x_axis if stone.x_axis is not None else ((1, 0, 0) if abs(d[0]) < 0.9 else (0, 1, 0)), float)
    x = x - d * (x @ d)
    x /= np.linalg.norm(x)
    return x, np.cross(d, x), d


def gem_mesh(stone, n=64):
    """Closed faceted gem solid (table, crown, girdle, pavilion to a culet point) as a trimesh."""
    L, W = stone.dims
    table, crown, girdle, pav = (f * W for f in CUTS.get(stone.shape, CUTS['round']))
    o = _outline(stone.shape, L, W, n)
    z_t, z_g = girdle / 2 + crown, girdle / 2
    rings = [np.c_[o * table / W, np.full(n, z_t)], np.c_[o, np.full(n, z_g)], np.c_[o, np.full(n, -z_g)]]
    v = np.vstack(rings + [[(0, 0, z_t)], [(0, 0, -z_g - pav)]])
    top, bot = 3 * n, 3 * n + 1
    i = np.arange(n)
    j = (i + 1) % n
    f = [np.c_[np.full(n, top), i, j]]
    for r in range(2):
        a, b = r * n + i, r * n + j
        f += [np.c_[a, a + n, b], np.c_[b, a + n, b + n]]
    f.append(np.c_[np.full(n, bot), 2 * n + j, 2 * n + i])
    x, y, d = _frame(stone)
    world = np.asarray(stone.position, float) + v[:, :1] * x + v[:, 1:2] * y + v[:, 2:] * d
    m = trimesh.Trimesh(world, np.vstack(f), process=True)
    trimesh.repair.fix_normals(m)
    return m


def gem_brep(stone):
    """Round stones only: an exact NURBS solid revolved from the brilliant profile (rhino3dm.Brep)."""
    R = stone.dims[0] / 2
    table, crown, girdle, pav = (f * 2 * R for f in CUTS['round'])
    x, _, d = _frame(stone)
    c = np.asarray(stone.position, float)
    pt = lambda r, h: rhino3dm.Point3d(*(c + r * x + h * d))
    prof = rhino3dm.Polyline([pt(0, girdle / 2 + crown), pt(table / 2, girdle / 2 + crown), pt(R, girdle / 2),
                              pt(R, -girdle / 2), pt(0, -girdle / 2 - pav)])
    axis = rhino3dm.Line(pt(0, -2 * R), pt(0, 2 * R))
    rev = rhino3dm.RevSurface.Create(prof.ToNurbsCurve(), axis, 0, 2 * math.pi)
    return rhino3dm.Brep.CreateFromRevSurface(rev, False, False)


def carat(stone):
    rho = DIAMOND_DENSITY if stone.material == 'diamond' else stone.extra.get('density', DIAMOND_DENSITY)
    return gem_mesh(stone).volume * rho / 1000 / 0.2


def stone_table(stones):
    """Stones grouped by (shape, size, setting): rows of dicts with count and carat estimates."""
    rows = {}
    for s in stones:
        k = (s.shape, s.size_label, s.setting, s.material)
        r = rows.setdefault(k, {'shape': s.shape, 'size_mm': s.size_label, 'setting': s.setting,
                                'material': s.material, 'count': 0, 'ct_each': round(carat(s), 3)})
        r['count'] += 1
    for r in rows.values():
        r['ct_total'] = round(r['ct_each'] * r['count'], 3)
    return list(rows.values())


# ---------------------------------------------------------------- B-Rep parts (CadQuery / OCP)

def brep_to_mesh(shape, tol=0.005, ang_tol=0.1):
    """Tessellate a CadQuery Shape/Workplane (anything with .tessellate(tol, angTol)) into a trimesh."""
    shape = shape.val() if hasattr(shape, 'val') else shape
    verts, tris = shape.tessellate(tol, ang_tol)
    v = np.array([p.toTuple() if hasattr(p, 'toTuple') else tuple(p) for p in verts], float)
    return trimesh.Trimesh(v, np.asarray(tris, int), process=True)


# ---------------------------------------------------------------- writers

def export_stl(mesh, path):
    """Binary STL in mm."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    mesh.export(path, file_type='stl')
    return path


def _rhino_mesh(m):
    rm = rhino3dm.Mesh()
    for x, y, z in np.asarray(m.vertices, float):
        rm.Vertices.Add(x, y, z)
    for a, b, c in np.asarray(m.faces, int):
        rm.Faces.AddFace(int(a), int(b), int(c))
    rm.Normals.ComputeNormals()
    rm.Compact()
    return rm


def _attr(layer, name, text):
    a = rhino3dm.ObjectAttributes()
    a.LayerIndex = layer
    a.Name = name
    for k, v in text.items():
        a.SetUserString(str(k), str(v))
    return a


def _meta_text(meta, report):
    sizes = ring_sizes(meta) or {}
    t = {'design': meta.get('design', ''), 'units': 'mm', 'metal': meta.get('metal', ''),
         'volume_mm3': report['volume_mm3'], 'watertight': report['watertight']}
    t.update({f'ring_size_{k}': v for k, v in sizes.items()})
    t.update({f'weight_g_{k}': v for k, v in report['weights_g'].items()})
    return t


def export_3dm(metal_mesh, stones, findings, meta, path, brep_parts=(), report=None):
    """Rhino 3DM (version 8, mm). Layers Metal / Stones / Findings / Reference.
    findings and brep_parts: iterables of (name, geometry); findings are trimeshes, brep_parts CadQuery
    shapes (meshed onto Metal::Exact parts, plus a STEP sidecar next to `path` for the exact B-Rep)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    report = report or metal_report(metal_mesh, meta)
    text = _meta_text(meta, report)
    f = rhino3dm.File3dm()
    f.Settings.ModelUnitSystem = rhino3dm.UnitSystem.Millimeters
    f.Settings.ModelAbsoluteTolerance = 0.001
    f.ApplicationName = 'jewelrycad-hybrid engine/export.py'
    for k, v in text.items():
        f.Strings[k] = str(v)
    idx = {}
    for name, col in LAYERS:
        lay = rhino3dm.Layer()
        lay.Name = name
        lay.Color = (*col, 255)
        idx[name] = f.Layers.Add(lay)

    f.Objects.AddMesh(_rhino_mesh(metal_mesh), _attr(idx['Metal'], f"metal {meta.get('metal', '')}".strip(), text))

    for i, s in enumerate(stones, 1):
        st = {'shape': s.shape, 'size_mm': s.size_label, 'setting': s.setting, 'material': s.material,
              'carat_est': round(carat(s), 4), 'index': i}
        a = _attr(idx['Stones'], s.name, st)
        brep = gem_brep(s) if s.shape == 'round' else None
        if brep is not None and brep.IsSolid:
            f.Objects.AddBrep(brep, a)
        else:
            f.Objects.AddMesh(_rhino_mesh(gem_mesh(s)), a)

    for name, m in findings or ():
        f.Objects.AddMesh(_rhino_mesh(m), _attr(idx['Findings'], name, {'kind': 'finding'}))

    brep_parts = list(brep_parts or ())
    if brep_parts:
        sub = rhino3dm.Layer()
        sub.Name = 'Exact parts'
        sub.ParentLayerId = f.Layers[idx['Metal']].Id
        sub.Visible = False  # already unioned into the metal mesh; shown on demand
        sub_i = f.Layers.Add(sub)
        for name, shape in brep_parts:
            note = {'source': 'CadQuery B-Rep, meshed at 0.005 mm'}
            if hasattr(shape, 'val') or hasattr(shape, 'exportStep'):
                step = path.with_name(f'{path.stem}_{name}.step')
                (shape.val() if hasattr(shape, 'val') else shape).exportStep(str(step))
                note['exact_step'] = step.name
            f.Objects.AddMesh(_rhino_mesh(brep_to_mesh(shape)), _attr(sub_i, name, note))

    if not f.Write(str(path), 8):
        raise OSError(f'rhino3dm failed to write {path}')
    return path


# ---------------------------------------------------------------- previews and spec sheet

VIEWS = {'top': ((0, 0, 1), (0, 1, 0)), 'front': ((0, -1, 0.0), (0, 0, 1)),
         'side': ((1, 0, 0), (0, 0, 1)), 'iso': ((0.55, -0.6, 0.6), (0, 0, 1))}
METAL_RGB = {'silver_925': (205, 208, 212), 'platinum_950': (215, 215, 218)}


def render_views(meshes, out_dir, size=600, names=VIEWS):
    """Flat-shaded orthographic previews (painter's algorithm), one PNG per view.
    meshes: list of (trimesh, rgb). Simple stand-ins until the Blender renders exist."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tris = np.vstack([m.triangles for m, _ in meshes])
    nrm = np.vstack([m.face_normals for m, _ in meshes])
    col = np.vstack([np.tile(c, (len(m.faces), 1)) for m, c in meshes]).astype(float)
    ss = 2
    paths = []
    for name in names:
        eye, up = (np.asarray(v, float) for v in VIEWS[name])
        eye /= np.linalg.norm(eye)
        right = np.cross(up, eye)
        right /= np.linalg.norm(right)
        up2 = np.cross(eye, right)
        P = np.stack([tris @ right, tris @ up2], -1)
        depth = (tris @ eye).mean(1)
        lo, hi = P.reshape(-1, 2).min(0), P.reshape(-1, 2).max(0)
        scale = 0.9 * size * ss / max(hi - lo)
        P = (P - (lo + hi) / 2) * scale * [1, -1] + size * ss / 2
        light = eye + 0.6 * up2 + 0.3 * right
        light /= np.linalg.norm(light)
        shade = 0.25 + 0.75 * np.clip(nrm @ light, 0, 1)
        spec = np.clip(nrm @ light, 0, 1) ** 24 * 80
        rgb = np.clip(col * shade[:, None] + spec[:, None], 0, 255).astype(int)
        img = Image.new('RGB', (size * ss, size * ss), (255, 255, 255))
        dr = ImageDraw.Draw(img)
        facing = nrm @ eye > 0
        for k in np.argsort(depth):
            if facing[k]:
                dr.polygon([tuple(p) for p in P[k]], fill=tuple(rgb[k]))
        p = out_dir / f'{name}.png'
        img.resize((size, size), Image.LANCZOS).save(p)
        paths.append(p)
    return paths


def _preview_meshes(mesh, stones, meta):
    m = mesh if len(mesh.faces) <= 300_000 else mesh.simplify_quadric_decimation(face_count=300_000)
    out = [(m, METAL_RGB.get(meta.get('metal'), (222, 184, 92)))]
    out += [(gem_mesh(s), (190, 225, 250)) for s in stones]
    return out


def spec_sheet(meta, mesh, stones, path, previews=None, report=None):
    """One-page A4 PDF: size, metal, weights per alloy, stone list, dimensions, wall, watertight, previews."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm as MM
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.platypus import Frame, KeepInFrame, Paragraph, Spacer, Table, TableStyle
    from reportlab.platypus import Image as RLImage

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    report = report or metal_report(mesh, meta)
    if previews is None:
        previews = render_views(_preview_meshes(mesh, stones, meta), path.parent / 'previews')
    st = getSampleStyleSheet()
    grid = TableStyle([('GRID', (0, 0), (-1, -1), 0.4, colors.grey), ('FONTSIZE', (0, 0), (-1, -1), 8.5),
                       ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#eeeeee')),
                       ('VALIGN', (0, 0), (-1, -1), 'MIDDLE')])

    cell = st['Normal'].clone('cell', fontSize=8.5, leading=10)

    def table(rows, widths):
        rows = [[Paragraph(str(v), cell) for v in r] for r in rows]
        t = Table(rows, colWidths=[w * MM for w in widths], hAlign='LEFT')
        t.setStyle(grid)
        return t

    sizes = ring_sizes(meta)
    metal = meta.get('metal')
    ex = report['extents_mm']
    summary = [['Item', 'Value'],
               ['Ring size', f"US {sizes['us']:g} / EU {sizes['eu']:g} / ID {sizes['inner_diameter_mm']:.2f} mm"
                if sizes else 'n/a'],
               ['Metal', METAL_LABEL.get(metal, metal or 'not specified')],
               ['Overall size (X x Y x Z)', f'{ex[0]:.2f} x {ex[1]:.2f} x {ex[2]:.2f} mm'],
               ['Metal volume', f"{report['volume_mm3']:.1f} mm³"],
               ['Minimum wall', f"{report['min_wall_mm']:.2f} mm ({report['min_wall_source']})"],
               ['Watertight (manifold3d)', 'yes' if report['watertight'] else 'NO: repair before casting'],
               ['Bodies', str(report['bodies'])]]
    ws = report['weights_g']
    weights = [['Alloy'] + [f'<b>{METAL_LABEL[k]}</b>' if k == metal else METAL_LABEL[k] for k in ws],
               ['Density g/cm³'] + [f'{DENSITY[k]:.2f}' for k in ws],
               ['Est. weight g'] + [f'<b>{w:.2f}</b>' if k == metal else f'{w:.2f}' for k, w in ws.items()]]
    rows = stone_table(stones)
    stones_t = [['Shape', 'Size mm', 'Count', 'Setting', 'Material', 'Est. ct each', 'Est. ct total']] + [
        [r['shape'], r['size_mm'], r['count'], r['setting'], r['material'], f"{r['ct_each']:.3f}",
         f"{r['ct_total']:.3f}"] for r in rows] + (
        [['Total', '', sum(r['count'] for r in rows), '', '', '', f"{sum(r['ct_total'] for r in rows):.3f}"]]
        if rows else [['(no stones)', '', '', '', '', '', '']])

    w_img = 43
    imgs = [RLImage(str(p), width=w_img * MM, height=w_img * MM) for p in previews[:4]]
    caps = [Paragraph(f'<font size=7>{Path(p).stem}</font>', st['Normal']) for p in previews[:4]]
    story = [Paragraph(f"Factory spec sheet: {meta.get('design', 'design')}", st['Title']),
             Paragraph(f"Units mm · finger axis Y · generated {date.today().isoformat()} by jewelrycad-hybrid. "
                       'Files: metal STL (cast), 3DM (metal + gem solids on layers). Stones are not part of the '
                       'cast STL.', st['Normal']),
             Spacer(1, 4 * MM),
             table(summary, [50, 130]), Spacer(1, 3 * MM),
             Paragraph('<b>Estimated metal weight per alloy</b> (ordered metal in bold)', st['Normal']),
             Spacer(1, 1.5 * MM), table(weights, [24] + [26] * len(ws)),
             Spacer(1, 4 * MM), Paragraph('<b>Stones to buy and set</b>', st['Normal']), Spacer(1, 1.5 * MM),
             table(stones_t, [20, 18, 13, 49, 20, 30, 30]), Spacer(1, 4 * MM),
             Table([imgs, caps], colWidths=[(w_img + 2) * MM] * len(imgs), hAlign='LEFT') if imgs else Spacer(1, 1)]
    if meta.get('notes'):
        story += [Spacer(1, 3 * MM), Paragraph(f"Notes: {meta['notes']}", st['Normal'])]
    story += [Spacer(1, 3 * MM), Paragraph(
        '<font size=7>Weights are estimates: metal volume × alloy density (casting loss and sprues not included). '
        'Carats assume the modelled cut proportions. Previews are simple renders of the delivered mesh.</font>',
        st['Normal'])]
    c = Canvas(str(path), pagesize=A4)
    c.setTitle(f"Spec sheet {meta.get('design', '')}")
    Frame(15 * MM, 12 * MM, A4[0] - 30 * MM, A4[1] - 24 * MM).addFromList(
        [KeepInFrame(A4[0] - 32 * MM, A4[1] - 26 * MM, story, mode='shrink')], c)
    c.showPage()
    c.save()
    return path


def deliver(job_dir, metal_mesh, stones=(), meta=None, findings=(), brep_parts=(), stem=None):
    """Write the full factory package into job_dir; returns {'stl', '3dm', 'pdf', 'previews', 'manifest'}."""
    meta = dict(meta or {})
    stones = list(stones)
    job_dir = Path(job_dir)
    stem = stem or str(meta.get('design', 'design')).replace(' ', '_')
    report = metal_report(metal_mesh, meta)
    previews = render_views(_preview_meshes(metal_mesh, stones, meta), job_dir / 'previews')
    out = {'stl': export_stl(metal_mesh, job_dir / f'{stem}_metal.stl'),
           '3dm': export_3dm(metal_mesh, stones, findings, meta, job_dir / f'{stem}.3dm', brep_parts, report),
           'pdf': spec_sheet(meta, metal_mesh, stones, job_dir / f'{stem}_spec.pdf', previews, report),
           'previews': previews}
    manifest = {'meta': meta, 'ring_size': ring_sizes(meta), 'metal': report, 'stones': stone_table(stones),
                'stone_placements': [{'name': s.name, 'shape': s.shape, 'size_mm': list(s.dims),
                                      'position': [round(float(v), 4) for v in s.position],
                                      'direction': [round(float(v), 4) for v in s.direction],
                                      'setting': s.setting} for s in stones],
                'files': {k: (Path(v).name if not isinstance(v, list) else [f'previews/{Path(p).name}' for p in v])
                          for k, v in out.items()}}
    out['manifest'] = job_dir / f'{stem}_manifest.json'
    out['manifest'].write_text(json.dumps(manifest, indent=1, default=str))
    return out
