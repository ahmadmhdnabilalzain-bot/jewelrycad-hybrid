"""Self-check for the open and non-circular shanks in engine/shank.py (issue #70; offline, plain asserts).
Run: uv run python engine/test_open_shank.py

Every family (bypass, coil, between-the-finger, toi-et-moi, split, double band, open cuff) is built at US 7 (cuff:
a 165 mm wrist), resized to one extreme size, US 5 or US 12 (cuff: a 150 mm wrist; CI time), and checked:
measured size within ±0.05 mm (rings: the inscribed ID; cuffs: the inner oval's minor axis), every rigid-sector vertex moved by exactly one translation (the head and the
terminals unchanged), the open gap kept, the piece still one watertight solid body. analysis/OPEN_SHANKS.md has
the full US 5/7/9/12 table and the real pieces."""
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shank as S  # noqa: E402

# 1. classification of each family from the geometry alone (toi-et-moi pearls hide their gap: DesignSpec open)
CASES = [  # family, expected class, shank.open, target (US size; cuff: wrist mm) - the extremes, alternating
    ('bypass', 'bypass', False, 12), ('coil', 'coil', False, 5), ('between', 'open', True, 12),
    ('open', 'open', True, 5), ('split', 'split', False, 12), ('double', 'double', False, 5),
    ('cuff', 'cuff', True, 150)]
for fam, want, open_, size in CASES:
    t0 = time.time()
    cuff = fam == 'cuff'
    cat = 'cuff' if cuff else 'ring'
    d = S.cuff_target_id(165, 1.2) if cuff else S.ring_size_to_id(us=7)
    m = S.make_open_shank(d, fam, **(dict(width=8.0, thick=2.0, terminal_r=5.0) if cuff else {}))
    assert m.is_watertight and len(S.solid_bodies(m)) == 1, fam
    rng = S.id_range_for(cat)
    hole = S.find_finger_hole(m, id_range=rng)
    size0 = S.piece_size(m, cat)
    assert abs(size0 - d) < (0.05 if cuff else 0.01), (fam, size0, d)  # the builder's inner circle / oval is exact
    prof = S.shank_profile(m, hole)
    cls = S.classify_shank(m, hole, prof, open_=open_, category=cat)
    assert cls['family'] == want, (fam, cls)
    sectors, _ = S.detect_sectors(m, hole, prof)
    assert sectors, f'{fam}: the terminals/head must be found rigid'
    gap0 = S.end_gap(m, hole, prof)
    for tgt in (S.cuff_target_id(size, 1.2) if cuff else S.ring_size_to_id(us=size),):
        out = S.resize_shank(m, tgt, category=cat, open_=open_)
        md = out.metadata['resize']
        got = S.piece_size(out, cat)
        rig = max(np.abs(out.vertices[k] - m.vertices[k] - L * np.asarray(dv)).max()
                  for k, L, dv in zip(md['rigid_masks'], md['lifts'], md['sector_dirs']))
        gap1 = md['gap_after']
        print(f'{fam:8s} -> {tgt:6.2f}: ID {got:.4f} err {got - tgt:+.4f}  rigid {rig:.1e}  gap {gap0} -> {gap1}  '
              f'bodies {md["bodies_before"]}->{md["bodies_after"]}  sectors {md["sectors"]}')
        assert abs(got - tgt) <= 0.05, f'{fam}: ID'
        assert rig < 1e-9, f'{fam}: the rigid sectors must only translate'
        assert md['bodies_after'] == 1 and S.union([out]).is_watertight, f'{fam}: one watertight body'
        if gap0 is not None:
            assert gap1 is not None and abs(gap1 - gap0) < 0.02, f'{fam}: gap {gap0} -> {gap1}'
    print(f'  {fam}: {time.time() - t0:.0f} s')

# 2. a closed one-strand ring still goes through resize_exact (unchanged behaviour)
d7 = S.ring_size_to_id(us=7)
band = S.make_shank(d7, 'classic', 2.5, 1.8, 2.5, 1.8, 0)
out = S.resize_shank(band, S.ring_size_to_id(us=9))
assert out.metadata['resize']['family'] == 'closed' and out.metadata['resize']['mode'] in ('rigid_head', 'all_around')
assert abs(S.measure_id(out) - S.ring_size_to_id(us=9)) <= 0.05

# 3. cuff sizing: the designer medium oval (60.3 x 50.8) fits a 165 mm wrist
assert abs(S.cuff_target_id(165, 60.3 / 50.8) - 50.8) < 0.05
print('open shank self-check passed')
