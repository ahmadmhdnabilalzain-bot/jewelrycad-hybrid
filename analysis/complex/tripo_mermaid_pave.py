"""The production case: pavé rebuilt on a real Tripo mesh of the mermaid ring.

usage: uv run python analysis/complex/tripo_mermaid_pave.py <mermaid-single.glb> <out dir>

The GLB is release complex-multiview / mermaid-single.glb (Tripo V3 image-to-model, preprocessed
training photo + autofix; analysis/multiview/MULTIVIEW_RESULTS.md). It is scaled to the designer's
29.83 mm height, repaired (engine/repair.py), a ribbon of melted pavé is picked with
surface_pave.grow_region from one seed point (as a click or the understanding step would give), and
surface_pave lays 1.1 melee on it with the AI seat depth (0.33 × D under the melted stone tops), skin 0.9
and an open back. Writes <out>/tripo_mermaid_pave.json and the paved STL.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'engine'))
import repair  # noqa: E402
import seats  # noqa: E402
import surface_pave as sp  # noqa: E402

SEED = (2.52, 6.00, 5.65)  # on the lower-right ribbon of the head, in the repaired mesh's frame


def main(glb, out):
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    mesh, rep = repair.repair(repair.scale_to(repair.load_mesh(glb, units='none'), 29.83))
    mask = sp.grow_region(mesh, SEED, 5.0)
    region = sp.SurfaceRegion(mesh, mask, spacing=0.05, smooth=1.0)
    st = sp.surface_pave(region, 1.1, skin=0.9, back='open')
    metal, chips = sp.apply(mesh, [st])
    man = seats.trimesh_to_manifold(metal)
    skin = sp.skin_under(metal, st)
    skin = skin[np.isfinite(skin)]
    res = {'repair': {k: rep[k] for k in ('path', 'watertight', 'volume_mm3', 'faces_out')},
           'region_faces': int(mask.sum()), 'report': st.meta['report'],
           'bodies': len([p for p in man.decompose() if p.volume() > 1e-3]), 'chips_dropped': chips,
           'skin_p10_p50_p90': np.percentile(skin, [10, 50, 90]).round(3).tolist(),
           'skin_fraction_ge_0.55': round(float(np.mean(skin >= 0.55)), 3),
           'gems': len(seats.stone_solids([st])), 'seconds': round(time.time() - t0, 1)}
    metal.export(out / 'tripo_mermaid_paved.stl')
    (out / 'tripo_mermaid_pave.json').write_text(json.dumps(res, indent=1))
    print(json.dumps(res))


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
