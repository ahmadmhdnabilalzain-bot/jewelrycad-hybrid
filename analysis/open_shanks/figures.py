"""Issue #70, remaining items on the cached benchmark meshes (no Tripo credits):
  3. wide rigid figures (CB01, CB03, CB09): relief left on the finger when the AI mesh is resized from its
     benchmark scale (the #119 run), against the nominal scale policy (shank.nominal_scale_id: the figure near the
     reference size, the shank absorbing the rest within the 0.3 mm gap rule);
  1. body-as-shank (CB05 tiger): the figure scaled by shank.liner_scale_id and a sizing liner fused inside it.

usage: uv run python analysis/open_shanks/figures.py <data_dir> [piece[@us,us...] ...]   (data_dir/bench as for run.py)
Writes analysis/open_shanks/results/figures_<piece>.json (figures_<piece>@<sizes>.json for a size subset: CB03 takes
~40 min per size, so its sizes run as separate processes)."""
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import OUT, S, cast, load, manifold_ok  # noqa: E402

US = (5, 7, 9, 12)
RELIEF = {'CB01': ('shank.bypass', True), 'CB03': ('shank.bypass', True), 'CB09': (None, True)}
LINER = ('CB05',)


def scaled(m, hole, id_to):
    out = m.copy()
    out.apply_translation(-hole.center)
    out.apply_scale(id_to / hole.id_mm)
    out.apply_translation(hole.center)
    return out


def relief_piece(name, m, sizes=US):
    style, open_ = RELIEF[name]
    hole = S.find_finger_hole(m)
    sectors, _ = S.detect_sectors(m, hole)
    widths = [w for _, w in sectors]
    fn = S.figure_relief_fn(m, hole, sectors)
    row = {'piece': name, 'id_bench': round(hole.id_mm, 4), 'sectors': sectors, 'ref_id': round(S.REF_ID_MM, 3),
           'sizes': []}
    print(name, row, flush=True)
    for us in sizes:
        tgt = S.ring_size_to_id(us=us)
        r = {'us': us, 'target': round(tgt, 4)}
        t0 = time.time()
        old = S.resize_shank(m, tgt, style=style, open_=open_)  # the #119 run: from the benchmark scale
        r['bench_relief'] = round(S.measured_relief(m, old), 3)
        r['bench_err'] = round(old.metadata['resize']['id_measured'] - tgt, 4)
        r['predicted_bench'] = round(fn(hole.id_mm, tgt), 3)
        r['scale_id_vertex'] = round(S.nominal_scale_id(tgt, relief_fn=fn), 4)  # figure_relief_fn (diagnostic)
        s = S.nominal_scale_id(tgt, widths)  # the job's policy: the worst-case sector_relief
        r['predicted'] = round(S.sector_relief(s / 2, tgt / 2, max(widths, default=0.0)), 3)
        r['predicted_vertex'] = round(fn(s, tgt), 3)
        m1 = scaled(m, hole, s)
        r['scale_id'] = round(s, 4)
        r['figure_vs_ref'] = round(s / S.REF_ID_MM, 4)  # 1.0 = the figure at the reference size
        r['figure_vs_scale_to_order'] = round(s / tgt, 4)  # the job before this: the whole piece scaled to the order
        if abs(s - tgt) > 0.005:
            new = S.resize_shank(m1, tgt, style=style, open_=open_)
            md = new.metadata['resize']
            r['relief'] = round(S.measured_relief(m1, new), 3)
            r['err'] = round(md['id_measured'] - tgt, 4)
            r['bodies'] = [md['bodies_before'], md['bodies_after']]
            r['manifold'] = manifold_ok(new)
            r['cast'] = cast(new, 'ring')['verdict']
        else:
            r.update(relief=0.0, err=round(S.measure_id(m1) - tgt, 4), note='scale equals the order: no resize')
        r['seconds'] = round(time.time() - t0, 1)
        row['sizes'].append(r)
        print(' ', r, flush=True)
    return row


def liner_piece(name, m):
    rng = (5.0, 30.0)
    hole = S.find_finger_hole(m, id_range=rng)
    row = {'piece': name, 'id_bench': round(hole.id_mm, 4), 'cast_in': cast(m, 'ring')['verdict'], 'sizes': []}
    print(name, row, flush=True)
    for us in US:
        tgt = S.ring_size_to_id(us=us)
        t0 = time.time()
        m1 = scaled(m, hole, S.liner_scale_id(tgt))
        out, rep = S.add_sizing_liner(m1, tgt)
        got = S.measure_id(out)
        r = {'us': us, 'target': round(tgt, 4), 'measured': round(got, 4), 'err': round(got - tgt, 4), **rep,
             'scale': round(S.liner_scale_id(tgt) / hole.id_mm, 4), 'bodies': len(S.solid_bodies(out)),
             'manifold': manifold_ok(out), 'volume_mm3': round(float(out.volume), 1),
             'cast': cast(out, 'ring')['verdict'], 'seconds': 0}
        r['seconds'] = round(time.time() - t0, 1)
        row['sizes'].append(r)
        print(' ', r, flush=True)
    return row


def main(argv):
    data = Path(argv[0])
    want = argv[1:] or list(LINER) + list(RELIEF)
    OUT.mkdir(parents=True, exist_ok=True)
    for arg in want:
        name, _, sub = arg.partition('@')
        sizes = tuple(float(x) if '.' in x else int(x) for x in sub.split(',')) if sub else US
        m = load([data / 'bench' / f'{name}_repaired.stl'])
        row = liner_piece(name, m) if name in LINER else relief_piece(name, m, sizes)
        (OUT / f'figures_{arg}.json').write_text(json.dumps(row, indent=1, default=str))


if __name__ == '__main__':
    main(sys.argv[1:])
