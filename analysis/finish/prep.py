"""A raw Tripo GLB → the mesh finish.apply receives in the job (#197): job.load_glb (nominal 22 mm), job.step_repair
(Tripo floor sheets on), then the ring frame (finger axis Y, head +Z, bore at the origin) scaled so the bore is US 7
(17.3 mm): pipeline.canonicalise when it finds the finger hole, else sculpt.figure_frame's bore (figures whose
tail or paw crosses the bore). A piece with no bore at all keeps the nominal size, turned so its plainest side is
down (sculpt.figure_frame 'flat'), and is scaled to `max_extent_mm` when given (the designer piece's size)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
import numpy as np  # noqa: E402

US7_MM = 17.3


def prepare(glb, max_extent_mm=None):
    import job as J
    import pipeline as P
    import sculpt as S
    m = J.load_glb(glb)
    m, rep = J.step_repair(m, True)
    info = {'repair_watertight': bool(rep.get('watertight')), 'faces_repaired': len(m.faces)}
    c, rp = P.canonicalise(m)
    if rp['source'] == 'shank' and 12 < rp['id_mm'] < 25:
        m, k, how = c, US7_MM / rp['id_mm'], 'pipeline.canonicalise'
    else:
        fr = S.figure_frame(m, 'ring')
        if fr.kind == 'ring':
            m.apply_transform(P.to_canonical(np.asarray(fr.center), np.asarray(fr.axis), np.asarray(fr.up)))
            k, how = US7_MM / (2 * fr.radius), 'sculpt.figure_frame bore'
        else:
            k = (max_extent_mm / float(m.extents.max())) if max_extent_mm else 1.0
            how = 'no bore: nominal size' if not max_extent_mm else f'no bore: designer size {max_extent_mm} mm'
    m.apply_scale(k)
    info.update(frame=how, scale=round(float(k), 4), extents_mm=np.round(m.extents, 2).tolist(),
                ring=not how.startswith('no bore'))
    return m, info


if __name__ == '__main__':
    mesh, inf = prepare(sys.argv[1])
    print(inf)
    mesh.export(sys.argv[2])
