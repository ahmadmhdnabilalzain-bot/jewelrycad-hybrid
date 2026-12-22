"""Run: uv run python engine/test_factory_notes.py  (the casting schedule, warnings and carats on the factory's sheet)"""
import csv
import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import export as E
import factory_notes as FN
import final_check as FC
import gem_weight as GW
import stone_policy as SP
from test_final_check import mesh_of, solitaire

META = {'design': 'note', 'metal': 'gold_18k_yellow', 'inner_diameter_mm': 17.3, 'min_wall_mm': 1.0}
ROW = {'shape': 'round', 'size_mm': [5.0, 5.0], 'setting': 'prong', 'cast_in_place': True}
notes_of = lambda out: FC.pdf_text(out['pdf'])


def casting(out, declared):
    return FC.check_casting(json.loads(Path(out['manifest']).read_text()), out['pdf'], declared)


# 1. one schedule for all stones: the coldest limits, texts that differ kept with their stones
rules = [SP.construction_rules(t, 'round', 1.5, 18, 'pave') for t in ('cz', 'sapphire')]
assert all(r['cast_in_place'] for r in rules)
block = FN.casting_schedule(rules)
assert block['burnout_max_c'] == 630 and block['flask_max_c'] == min(r['casting']['flask_max_c'] for r in rules)
assert 'cz: ' in block['investment'] and 'sapphire: ' in block['investment'], block['investment']
assert FN.casting_schedule([SP.construction_rules('ruby', 'oval', 5, 22, 'bezel')]) is None     # set after casting
assert FN.casting_of_rows([ROW], 'cz', 18, 'yellow')['burnout_max_c'] == 630
try:        # an emerald in the resin is destroyed by the burnout: no sheet, no delivery
    FN.casting_of_rows([ROW], 'emerald', 18, 'yellow')
    raise AssertionError('a row cast in place against the policy must stop the sheet')
except ValueError as e:
    assert 'emerald' in str(e)
assert 'standard burnout' in FN.standard_casting(18, 'yellow', True) and '630' not in FN.standard_casting(18, 'yellow', True)

# 2. a warning loses the repo's own file names, nothing else
assert FN.plain_warning('no micro-pave below 1.0 mm (use melee) (knowledge/expert/x/engine_defaults.yaml gold)') == \
    'no micro-pave below 1.0 mm (use melee)'

metal, stones = solitaire()
mesh = mesh_of(metal)
with tempfile.TemporaryDirectory() as tmp:
    # 3. set after casting: no block, nothing to check
    out = E.deliver(Path(tmp) / 'a', mesh, stones, META)
    assert casting(out, False) == [] and FN.TITLE not in notes_of(out)
    # 4. cast in place with the schedule: on the PDF and in the manifest. Without it: refused
    for s in stones:
        s.extra['cast_in_place'] = True
    good = META | {'casting': FN.casting_of_rows([ROW], 'cz', 18, 'yellow'), 'warnings': ['prong 0.70 mm is thin in 22k'],
                   'handwork': ['satin (fine brushed): finish after casting; polished edges'],
                   'thinnest_spot_mm': 0.42}
    out = E.deliver(Path(tmp) / 'b', mesh, stones, good)
    text = notes_of(out)
    assert [r.status for r in casting(out, True)] == [FC.PASS], casting(out, True)
    for words in (FN.TITLE, 'Burnout max 630', 'never quench hot', 'NO boric acid', 'prong 0.70 mm is thin in 22k',
                  '0.42 mm at the thinnest graded spot', 'polishing allowance added 0 mm', 'before the bore is polished',
                  'Finish and handwork after casting', 'satin'):
        assert words in text, (words, text)
    bare = E.deliver(Path(tmp) / 'c', mesh, stones, META)
    assert [r.status for r in casting(bare, True)] == [FC.FAIL] and 'no casting schedule' in casting(bare, True)[0].reason
    man = json.loads(Path(out['manifest']).read_text())
    assert FC.check_casting(man, bare['pdf'], True)[0].status == FC.FAIL                 # the sheet itself does not say it
    assert FC.check_casting(man, None, True)[0].status == FC.FAIL
    assert FC.check_casting(man, out['pdf'], False)[0].status == FC.FAIL                 # the job says set after casting
    hot = man | {'casting': man['casting'] | {'burnout_max_c': 750}}
    assert 'too hot' in FC.check_casting(hot, out['pdf'], True)[0].reason

# 5. carats: a CZ weighs 5.8 / 3.52 of the diamond of its size, and an unknown material is an error, not a diamond
ct = lambda shape, size, material='diamond': E.carat(E.Stone(shape, size, (0, 0, 0), material=material))
assert abs(ct('round', (6.5,), 'cubic_zirconia') / ct('round', (6.5,)) - 5.8 / 3.52) < 1e-6
try:
    ct('round', (6.5,), 'kryptonite')
    raise AssertionError('an unknown stone was weighed')
except ValueError as e:
    assert 'kryptonite' in str(e)
# against the chart's one complete series (ids ending in ddb*): within 10 % for every cut and size
rows = {}
with GW.CHART.open(encoding='utf-8') as f:
    for r in csv.DictReader(f):
        m = re.match(r'mmct_(\w+?)_([\d.]+)ct_ddb\w*?(?:_([LW]))?$', r['id'])
        if m and m[1] in E.CUTS:
            rows.setdefault((m[1], float(m[2])), {})[m[3] or 'W'] = float(r['value'])
assert len(rows) > 40, len(rows)
off = {k: ct(k[0], (v.get('L', v['W']), v['W'])) / k[1] - 1 for k, v in rows.items()}
assert max(map(abs, off.values())) < 0.105, {k: round(v, 3) for k, v in off.items() if abs(v) >= 0.105}
print('ok', len(rows), 'chart rows, worst', round(max(map(abs, off.values())), 3))
