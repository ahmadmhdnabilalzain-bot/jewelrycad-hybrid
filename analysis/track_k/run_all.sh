#!/usr/bin/env bash
# Track K: rebuild the engine's pieces, measure them and the designer files with the same tools, judge and render.
# Usage: bash analysis/track_k/run_all.sh DESIGNER_DIR WORK_DIR
#   DESIGNER_DIR holds 91.stl, EE1.stl, EE2.stl, 20.stl (release asset 658310593; never the H holdout files)
# The files are big: every step runs alone (CPU only, Blender Cycles for the renders).
set -euo pipefail
D="$1"; W="$2"; mkdir -p "$W"
cd "$(dirname "$0")/../.."
PY=".venv/bin/python"
$PY analysis/track_k/build.py "$W" ee strip91 link20 rigid cuff strips
# the designer's link out of 20.stl (its one watertight body, 83 mm³), the engine strip in 91's frame
$PY -I - "$D/20.stl" "$W/designer_link20.stl" <<'EOF'
import sys, numpy as np, trimesh, manifold3d as m3d
m = trimesh.load(sys.argv[1], process=False, force="mesh"); m = trimesh.Trimesh(m.vertices, m.faces, process=True)
man = m3d.Manifold(m3d.Mesh(vert_properties=np.array(m.vertices, np.float32), tri_verts=np.array(m.faces, np.uint32)))
b = max((x for x in man.decompose() if 50 < x.volume() < 150), key=lambda x: x.volume()).to_mesh()
trimesh.Trimesh(np.asarray(b.vert_properties)[:, :3], np.asarray(b.tri_verts)).export(sys.argv[2])
EOF
M="$PY analysis/track_k/measure.py"
$M link "$W/designer_link20.stl" "$W/m_designer_link20.json" --castability
$M link "$W/link20.stl" "$W/m_link20.json" --castability --gate
$M strip "$D/91.stl" "$W/m_designer_91.json" --castability
$M strip "$W/strip91.stl" "$W/m_strip91.json" --castability --gate --shift-x -103.09
$M bangle_half "$D/EE1.stl" "$W/m_designer_EE1.json" --castability
$M bangle_half "$W/ee_bangle_top_cast.stl" "$W/m_ee_top.json" --castability --gate
$M bangle_half "$D/EE2.stl" "$W/m_designer_EE2.json" --castability --bottom
$M bangle_half "$W/ee_bangle_bottom_cast.stl" "$W/m_ee_bottom.json" --castability --gate --bottom
$PY analysis/track_k/judge_pairs.py "$W/judge.json" link20 "$W/designer_link20.stl" "$W/link20.stl" \
    strip91 "$D/91.stl" "$W/strip91.stl" EE1 "$D/EE1.stl" "$W/ee_bangle_top_cast.stl" EE2 "$D/EE2.stl" "$W/ee_bangle_bottom_cast.stl"
$PY analysis/track_k/sections.py analysis/track_k
