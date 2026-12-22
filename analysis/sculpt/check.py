"""Verify a finished solid (mm) and print one JSON line:

    uv run python analysis/sculpt/check.py MESH [--json OUT] [--kind ring|pendant]

watertight, consistent winding, manifold3d status, bodies with their volumes, volume, engine/castability.analyse
(verdict per check, thickness p1) and the finger-hole diameter (null when there is none; engine/pipeline.canonicalise,
else sculpt.figure_frame). The mesh is read as it is, vertices merged, nothing repaired. A GLB (unitless) is scaled to
the job's nominal 22 mm first (job.load_glb), so its sizes and volume are not the ring's."""
import json
import multiprocessing
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'analysis' / 'sculpt'))
import numpy as np  # noqa: E402


def _cast(tris, kind, out):
    import castability as C
    try:
        with open('/proc/self/oom_score_adj', 'w') as f:
            f.write('1000')  # short of memory, the kernel takes this process first
    except OSError:
        pass
    rep, _ = C.analyse(tris, kind=kind, scale=1.0)  # as analysis/sculpt/run.py calls it
    checks = rep.get('checks', {})
    th = (checks.get('thickness', {}) or {}).get('thickness_mm') or {}
    out.send({'verdict': rep.get('verdict'), 'kind': rep.get('kind'),
              'checks': {k: (v or {}).get('verdict') for k, v in checks.items()},
              'reasons': {k: v['reasons'][:4] for k, v in checks.items() if v and v.get('reasons')},
              'reason': rep.get('reason'), 'thickness_p1_mm': th.get('p1'),
              'volume_mm3': (checks.get('weight') or {}).get('volume_mm3')})


def castability(tris, kind):
    """In its own process: repair-lite on a multi-million-face mesh that is not a solid can run out of memory, and
    the rest of the report must survive that."""
    ctx = multiprocessing.get_context('spawn')
    rx, tx = ctx.Pipe(duplex=False)
    p = ctx.Process(target=_cast, args=(tris, kind, tx))
    p.start()
    tx.close()
    try:
        res = rx.recv()
    except EOFError:
        res = None
    p.join()
    return res or {'verdict': None, 'reason': f'castability did not finish (exit {p.exitcode}; -9 is out of memory)'}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    opts = {}
    for k in ('--json', '--kind'):
        if k in argv:
            i = argv.index(k)
            opts[k] = argv[i + 1]
            del argv[i:i + 2]
    path = Path(argv[0])
    t0 = time.time()
    import castability as C
    import manifold3d as mf
    import sheet
    glb = path.suffix.lower() in ('.glb', '.gltf')
    if glb:  # unitless: the job's nominal size, so castability samples a ring and not a 1 mm speck
        import job as J
        m = J.load_glb(path)
        m = sheet.trimesh.Trimesh(np.asarray(m.vertices), np.asarray(m.faces), process=False)
        m.merge_vertices()
    else:
        m = sheet.load_mesh(path)
    row = {'mesh': str(path), 'faces': len(m.faces), 'extents': np.round(m.extents, 3).tolist(),
           'watertight': bool(m.is_watertight), 'winding_consistent': bool(m.is_winding_consistent)}
    use = np.bincount(m.edges_unique_inverse)  # faces per edge; a closed 2-manifold has exactly 2 everywhere
    row['open_edges'], row['edges_over_2_faces'] = int((use == 1).sum()), int((use > 2).sum())
    man = None
    if C._closed(np.asarray(m.faces)):  # manifold3d can segfault on open input
        man = mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32),
                                  tri_verts=np.asarray(m.faces, np.uint32)))
        row['manifold_status'] = man.status().name
        if man.status() != mf.Error.NoError:
            man = None
    else:
        row['manifold_status'] = 'not closed (not built)'
    if man is not None:
        vols = sorted((b.volume() for b in man.decompose()), reverse=True)
        row['volume_mm3'] = round(man.volume(), 3)
    else:  # connected components; an open one has no volume
        parts = m.split(only_watertight=False)
        vols = sorted((float(p.volume) if p.is_watertight else None for p in parts),
                      key=lambda v: -abs(v or 0))
        row['volume_mm3'] = None
    row['bodies'] = len(vols)
    row['body_volumes_mm3'] = [None if v is None else round(v, 4) for v in vols[:20]]
    _, hole, how = sheet.finger_frame(m)
    row['finger_hole_mm'] = None if hole is None else round(float(hole), 3)
    row['finger_hole_how'] = how  # 'shank (bore cleared)': metal stands inside the finger hole
    kind = opts.get('--kind') or ('ring' if hole is not None else None)
    row['castability'] = castability(np.asarray(m.triangles, np.float64), kind)
    row['seconds'] = round(time.time() - t0, 1)
    line = json.dumps(row, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o))
    if '--json' in opts:
        Path(opts['--json']).write_text(line + '\n')
    print(line)


if __name__ == '__main__':
    main()
