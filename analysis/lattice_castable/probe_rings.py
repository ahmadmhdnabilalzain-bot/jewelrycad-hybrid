"""Quick probe (#279): CB09's flower without stones at given ring readings, refined silhouette IoU at the photo's pose.

    uv run python analysis/lattice_castable/probe_rings.py <data dir> <out dir> '<json list of variants>'

Each variant is {"name", optional "rings": [...], "rd": {...}, "phase", "scale"}: the rings replace
READINGS['CB09']['rings'], "rd" overrides any other reading (width_frac_R, ...).
Only the flower's geometry and the IoU, so a reading change (phase offset, reach) is checked in minutes, not a full
regen run. The judgment of record is still regen.py's.
"""
import copy
import json
import sys
from pathlib import Path

import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'analysis' / 'lattice_castable'))
import regen as RG  # noqa: E402  (sets the engine paths)
import bench_complex as B  # noqa: E402


def main(data, out, variants):
    data, out = Path(data), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    ai, frame = RG.canonical(trimesh.load(data / 'eval' / 'CB09_repaired.stl', force='mesh'))
    photo = B.photo_of(data, 'CB09')
    rows = []
    for v in json.loads(variants):
        rd = copy.deepcopy(RG.READINGS['CB09'])
        rd['rings'] = v.get('rings', rd['rings'])
        rd.update(v.get('rd', {}))  # any other reading, e.g. width_frac_R
        _, build, _ = RG.head_lotus(ai, frame, rd)
        ring, _, _ = build(v.get('phase', 10.5), scale=v.get('scale', 1.0))
        info = B.judge_sheet(ring, photo, out / f"probe_{v['name']}.jpg", v['name'], frame=RG.RING, refine=True)
        rows.append({'name': v['name'], 'iou': info['silhouette_refined']['iou'], 'pose': info['silhouette_refined']})
        ring.export(out / f"probe_{v['name']}.stl")
        print(json.dumps(rows[-1]), flush=True)
    (out / 'probe.json').write_text(json.dumps(rows, indent=1))


if __name__ == '__main__':
    main(*sys.argv[1:])
