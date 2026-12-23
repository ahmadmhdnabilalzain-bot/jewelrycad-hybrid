"""Optional per-printer export profiles (issue #35): pixel check, light-STL trigger, STEP/IGES for JewelCAD shops.

usage (library):
    profile('asiga_pro4k')                     # dict from printer_profiles.yaml (+ 'name')
    pixel_check(0.05, 'asiga_pro4k')           # finest feature vs 2 x the printer pixel; warning or None
    needs_light(stl_path, 'asiga_pro4k')       # main STL over the profile's upload limit?
    mesh_to_solid(mesh) / export_step(mesh, path) / export_iges(mesh, path)

None of this changes the cast geometry: the universal export stays the default, and a profile only adds warnings
(designer floors stand; analysis/CONVENTIONS.md). No supports, orientation or sprues for any printer: the factory's
slicer does that (engine_defaults.yaml export.supports_sprues).
"""
from pathlib import Path

import numpy as np
import yaml

PROFILES_YAML = Path(__file__).resolve().parent.parent / 'knowledge/expert/gold_production/printer_profiles.yaml'
_DATA = yaml.safe_load(PROFILES_YAML.read_text(encoding='utf-8'))
PROFILES = _DATA['profiles']
DEFAULT_PRINTER = _DATA['default']
FLOOR = float(_DATA['pixel_floor_factor'])  # printer.generic.pixel_floor: detail below ~2 x pixel does not print
STEP_FACES = 20_000  # mesh-based STEP/IGES is ~2.5 kB per triangle: 20k faces ≈ 50 MB, ~10 s
EXTRA_FORMATS = ('step', 'iges')


def current_name(name):
    """Today's name of a printer that an older record may still call by its former one (`was` in the yaml)."""
    return next((new for new, p in PROFILES.items() if p.get('was') == name), name)


def profile(name=None):
    """The named profile (default generic_dlp_50um). Unknown names raise."""
    name = name or DEFAULT_PRINTER
    name = current_name(name)
    if name not in PROFILES:
        raise ValueError(f'unknown printer {name!r}; use one of {sorted(PROFILES)}')
    return {'name': name, **PROFILES[name]}


def required_xy_um(feature_mm):
    """The coarsest XY pixel that still prints a feature: feature / 2, in µm."""
    return round(float(feature_mm) * 1000 / FLOOR, 1)


def pixel_check(feature_mm, printer=None):
    """Finest feature vs the printer pixel. Returns {feature_mm, needs_xy_um, printer, xy_um, ok, warning};
    with no printer only the requirement is reported. Never a failure: ok=False just carries a warning."""
    out = {'feature_mm': round(float(feature_mm), 3), 'needs_xy_um': required_xy_um(feature_mm),
           'printer': None, 'xy_um': None, 'ok': True, 'warning': None}
    if printer is None:
        return out
    p = profile(printer)
    out.update(printer=p['name'], xy_um=p['xy_um'])
    if feature_mm * 1000 < FLOOR * p['xy_um']:
        out['ok'] = False
        out['warning'] = (f"finest feature {feature_mm:.2f} mm is under {FLOOR:g} x the {p['label']} pixel "
                          f"({p['xy_um']:g} µm): it may not print; use a printer with XY <= "
                          f"{out['needs_xy_um']:g} µm")
    return out


def pixel_note(check):
    """The spec-sheet line for a pixel_check result."""
    s = f"Finest feature {check['feature_mm']:.2f} mm: needs a printer with XY <= {check['needs_xy_um']:g} µm"
    if check['printer']:
        s += f" (target {profile(check['printer'])['label']}, {check['xy_um']:g} µm: " + \
             ('OK)' if check['ok'] else 'WARNING, may not print)')
    return s


def needs_light(stl_path, printer=None):
    """True when the main STL is over the profile's upload limit (default 5 MB)."""
    return Path(stl_path).stat().st_size / 2**20 > float(profile(printer)['max_upload_mb'])


def extra_formats(meta):
    """meta['extra_formats'] normalised to a list of 'step' / 'iges' ('stp'/'igs' accepted). Unknown names raise."""
    alias = {'stp': 'step', 'igs': 'iges'}
    out = []
    for f in (meta or {}).get('extra_formats') or ():
        f = alias.get(str(f).lower(), str(f).lower())
        if f not in EXTRA_FORMATS:
            raise ValueError(f'unknown extra format {f!r}; use {EXTRA_FORMATS}')
        if f not in out:
            out.append(f)
    return out


# ---------------------------------------------------------------- mesh -> B-Rep (STEP / IGES)

def mesh_to_solid(mesh):
    """A watertight triangle mesh as an OCC solid: one planar face per triangle, edges shared between neighbours
    (no sewing pass), so the shell is closed exactly when the mesh is. This is a mesh-based solid: AI mesh areas
    stay faceted in STEP/IGES; exact CadQuery parts are exported separately as their own STEP."""
    from OCP.BRep import BRep_Builder
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeVertex, \
        BRepBuilderAPI_MakeWire
    from OCP.gp import gp_Pnt
    from OCP.TopoDS import TopoDS, TopoDS_Shell, TopoDS_Solid

    verts = [BRepBuilderAPI_MakeVertex(gp_Pnt(*map(float, p))).Vertex() for p in np.asarray(mesh.vertices)]
    edges = {}
    b = BRep_Builder()
    shell = TopoDS_Shell()
    b.MakeShell(shell)
    for f in np.asarray(mesh.faces, int):
        w = BRepBuilderAPI_MakeWire()
        for a, c in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
            k = (min(a, c), max(a, c))
            if k not in edges:
                edges[k] = BRepBuilderAPI_MakeEdge(verts[k[0]], verts[k[1]]).Edge()
            w.Add(edges[k] if a < c else TopoDS.Edge_s(edges[k].Reversed()))
        b.Add(shell, BRepBuilderAPI_MakeFace(w.Wire(), True).Face())
    solid = TopoDS_Solid()
    b.MakeSolid(solid)
    b.Add(solid, shell)
    return solid


def _step_mesh(mesh, faces):
    return mesh if len(mesh.faces) <= faces else mesh.simplify_quadric_decimation(face_count=faces)


def export_step(mesh, path, faces=STEP_FACES):
    """STEP AP214 (mm) of the mesh-based solid, decimated to <= `faces` triangles first."""
    from OCP.Interface import Interface_Static
    from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    Interface_Static.SetCVal_s('write.step.unit', 'MM')
    w = STEPControl_Writer()
    w.Transfer(mesh_to_solid(_step_mesh(mesh, faces)), STEPControl_AsIs)
    if w.Write(str(path)) != 1:  # IFSelect_RetDone
        raise OSError(f'STEP write failed: {path}')
    return path


def export_iges(mesh, path, faces=STEP_FACES):
    """IGES 5.3 (mm, B-Rep faces mode) of the mesh-based solid, decimated to <= `faces` triangles first."""
    from OCP.IGESControl import IGESControl_Writer

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    w = IGESControl_Writer('MM', 1)  # 1 = B-Rep (MSBO) mode
    w.AddShape(mesh_to_solid(_step_mesh(mesh, faces)))
    w.ComputeModel()
    if not w.Write(str(path)):
        raise OSError(f'IGES write failed: {path}')
    return path
