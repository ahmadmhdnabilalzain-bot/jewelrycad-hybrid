"""Self-check for tools/gate_generate.py (offline, no credits, no network).

- plan: exactly the benchmark designs without a gate source; holdouts first; a `new` design is blocked until it
  has a recorded bench reading (#181); every ready design has a recorded reading the gate can load
- resolve_photos: holdout by name, training by sha256 (a renamed copy is found), bench by id only when its
  manifest status is ok; nothing named like a target is ever used
- the spend caps: never more than MAX_PER_RUN, the run's budget or TOTAL_BUDGET over all runs; cache hits cost 0
- source_lines: only designs with a GLB and an uploaded photo, in the launch gate's sources.yaml format
"""
import json
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gate_generate as G
import judge  # engine/, on the path via gate_generate
import launch_gate as L

TOTAL = G.SETS['benchmark'].credits

# --- plan on the real benchmark ---------------------------------------------------------------------------------
rows = G.plan()
bench_ids = [d['id'] for d in yaml.safe_load(G.BENCHMARK.read_text())['designs']]
have = set(yaml.safe_load(G.SOURCES.read_text())['sources'])
assert {r['id'] for r in rows} == set(bench_ids) - have, 'plan must list exactly the designs with no gate source'
groups = [G.GROUP_ORDER.index(r['group']) for r in rows]
assert groups == sorted(groups), 'holdouts first, then bench, training pairs, new'
for r in rows:
    if r['group'] in ('bench-complex-v1', 'new'):
        assert bool(r['blocked']) == (r['id'] not in G._readings(G.BENCH_READINGS)), r
    if not r['blocked']:
        assert r['reading'] in L.READINGS, r
        assert L.readings_for(r['id'], r['reading'])[r['id']]['spec'], r['id']
        assert 'target' not in (r['photo'] or '').lower()
    if r['group'] in ('blind-holdout-v1', 'training-data-v1') and not r['blocked']:
        assert r['sha256'] and len(r['sha256']) == 64, r
ready = [r for r in rows if not r['blocked']]

# --- regen (#228): a design with a mesh, generated again from a one-copy upload, under new file names -------------
rg = G.plan(regen=['pavedome'])
assert len(rg) == len(rows) + 1
pd = rg[-1]
assert pd['id'] == 'pavedome_1c' and pd['design'] == 'pavedome' and pd['copies'] == 3, pd
assert pd['group'] == 'training-data-v1' and pd['reading'] == 'understanding' and pd['sha256'] and not pd['blocked']
assert all(r['copies'] == G.copies_of(G._readings(G.UNDERSTANDING).get(r['id']) or
                                      G._readings(G.BENCH_READINGS).get(r['id'])) for r in rows)
# ready may be empty: once every design with a photo has its mesh, only the blocked ones are left
# every design still missing is blocked for want of a photo or a recorded reading (#181), never silently skipped
assert all('photo' in r['blocked'] or 'reading' in r['blocked'] for r in rows if r['blocked']), rows
assert len(ready) * G.CREDITS_PER_DESIGN <= TOTAL, 'the plan fits the issue #177 budget'

# --- photo resolution on a synthetic tree ------------------------------------------------------------------------
with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    src, work = td / 'src', td / 'work'
    (src / 'holdout').mkdir(parents=True)
    (src / 'training' / 'a' / 'b').mkdir(parents=True)
    (src / 'bench').mkdir(parents=True)
    (src / 'holdout' / 'H9.png').write_bytes(b'holdout-photo')
    (src / 'holdout' / 'H9_target.png').write_bytes(b'never')
    (src / 'training' / 'a' / 'b' / 'renamed.png').write_bytes(b'training-photo')
    (src / 'bench' / 'CB98.jpg').write_bytes(b'bench-photo')
    (src / 'bench' / 'CB99.jpg').write_bytes(b'bench-photo-2')
    (src / 'bench' / 'N10.png').write_bytes(b'new-photo')  # new public designs are fetched into the bench zip
    (src / 'bench' / 'N11.png').write_bytes(b'new-photo-2')
    sha = G.sha256(src / 'training' / 'a' / 'b' / 'renamed.png')
    test_rows = [
        {'id': 'H9', 'group': 'blind-holdout-v1', 'photo': 'H9.png', 'sha256': None, 'reading': 'understanding',
         'blocked': None},
        {'id': 'tp1', 'group': 'training-data-v1', 'photo': 'Original.png', 'sha256': sha,
         'reading': 'understanding', 'blocked': None},
        {'id': 'tp2', 'group': 'training-data-v1', 'photo': 'gone.png', 'sha256': '0' * 64,
         'reading': 'understanding', 'blocked': None},
        {'id': 'CB98', 'group': 'bench-complex-v1', 'photo': 'CB98.*', 'sha256': None, 'reading': 'bench',
         'blocked': None},
        {'id': 'CB99', 'group': 'bench-complex-v1', 'photo': 'CB99.*', 'sha256': None, 'reading': 'bench',
         'blocked': None},
        {'id': 'N9', 'group': 'new', 'photo': None, 'sha256': None, 'reading': None, 'blocked': 'no photo'},
        {'id': 'N10', 'group': 'new', 'photo': 'N10.*', 'sha256': None, 'reading': 'bench', 'blocked': None},
        {'id': 'N11', 'group': 'new', 'photo': 'N11.*', 'sha256': None, 'reading': 'bench', 'blocked': None},
    ]
    out = {r['id']: r for r in G.resolve_photos(test_rows, work, src, bench_ok={'CB98', 'N10'})}
    assert out['H9']['file'] == 'H9.png' and (work / 'photos' / 'H9.png').read_bytes() == b'holdout-photo'
    assert out['tp1']['file'] == 'tp1.png', 'training photos are found by their recorded sha256'
    assert out['tp2']['blocked'] and 'file' not in out['tp2']
    assert out['CB98']['file'] == 'CB98.jpg'
    assert out['CB99']['blocked'], 'a bench photo whose fetch status is not ok is never used'
    assert out['N9']['blocked'] and 'file' not in out['N9']
    assert out['N10']['file'] == 'N10.png', 'a fetched new design resolves from the bench zip'
    assert out['N11']['blocked'], 'a new design whose fetch status is not ok is never used'
    assert not any('target' in p.name for p in (work / 'photos').iterdir())
    assert json.loads((work / 'photos.json').read_text())

    # queue + spend accounting
    tripo = work / 'tripo'
    tripo.mkdir()
    (tripo / 'H9.glb').write_bytes(b'glTF')
    (tripo / 'H9.input.png').write_bytes(b'png')
    (tripo / 'H9.task.json').write_text(json.dumps({'credits_consumed': 50}))
    (tripo / 'tp1.task.json').write_text(json.dumps({'cache_hit': 'abc', 'credits_consumed': 40}))
    ready_rows, todo, new = G.queue(work)
    assert [r['id'] for r in ready_rows] == ['H9', 'tp1', 'CB98', 'N10']
    assert todo == ['tp1', 'CB98', 'N10'] and new == ['CB98', 'N10'], (todo, new)
    assert G.spent_so_far(tripo) == 50, 'a cache hit costs 0; a paid task its own credits_consumed'
    assert G.queue(work, only=['CB98'])[1] == ['CB98']
    (tripo / 'CB98.started.json').write_text('{}')
    assert G.spent_so_far(tripo) == 50 + G.CREDITS_PER_DESIGN, 'a request without an answer may have been charged'
    (tripo / 'CB98.started.json').unlink()

    # the paid run: an unclear answer ends it, before any other design is paid for
    import tripo_generate as T
    asked = []

    def unclear(base, i, *a, **k):
        asked.append(i)
        raise T.TripoUnknownCharge('no answer')
    keep = {n: getattr(T, n) for n in ('api_key', 'pick_base', 'balance', 'preprocess_photo', 'generate')}
    T.api_key, T.pick_base, T.balance = lambda: 'k', lambda hdr: 'base', lambda *a: 1000.0
    T.preprocess_photo, T.generate = lambda *a, **k: None, unclear
    try:
        assert G.stage_tripo(work, 480, TOTAL, only=['CB98', 'N10']) == 1 and asked == ['CB98'], asked
        asked.clear()
        assert G.stage_tripo(work, 480, 0, only=['CB98', 'N10']) == 0 and asked == [], 'no approved credits, no payment'
    finally:
        for n, f in keep.items():
            setattr(T, n, f)

    # source lines: only designs with a GLB and the uploaded photo; parseable as the gate's sources format
    lines = G.source_lines(work)
    assert len(lines) == 1 and lines[0].startswith('  H9: '), lines
    entry = yaml.safe_load('sources:\n' + '\n'.join(lines))['sources']['H9']
    assert entry == {'release': G.SETS['benchmark'].release, 'glb': 'H9.glb', 'photo': 'H9.input.png', 'glb_sha256': G.sha256(tripo / 'H9.glb'),
                     'photo_sha256': G.sha256(tripo / 'H9.input.png'), 'reading': 'understanding', 'judgment': 'none'}, entry
    # a design with a recorded judgment (analysis/launch_gate/judgments.json) is verified against it
    jf = Path(td) / 'judgments.json'
    jf.write_text(json.dumps({'judgments': {'H9': {'verdict': 'match'}}}))
    assert 'judgment: gate}' in G.source_lines(work, judgments=jf)[0]
    # a regenerated design: its sources.yaml line keeps the benchmark id and points at the new files
    rows_now = json.loads((work / 'photos.json').read_text())
    rows_now.append({'id': 'H9_1c', 'design': 'H9', 'group': 'blind-holdout-v1', 'reading': 'understanding',
                     'blocked': None, 'file': 'H9.png', 'copies': 3})
    (work / 'photos.json').write_text(json.dumps(rows_now))
    (tripo / 'H9_1c.glb').write_bytes(b'glTF')
    (tripo / 'H9_1c.input.png').write_bytes(b'png')
    regen_line = [x for x in G.source_lines(work) if 'H9_1c' in x]
    assert len(regen_line) == 1 and regen_line[0].startswith('  H9: '), regen_line
    e = yaml.safe_load('sources:\n' + regen_line[0])['sources']['H9']
    assert e['glb'] == 'H9_1c.glb' and e['photo'] == 'H9_1c.input.png' and e['judgment'] == 'none', e

# --- the recorded judgments of the generated meshes: valid rubric judgments the launch gate can load ---------------
recorded = json.loads(G.JUDGMENTS.read_text())['judgments']
for i, v in recorded.items():
    judge.parse_judgment(v)
    if '+' in i:  # a rebuilt form's judgment ('N1+channel_band'): carried with its design's own
        continue
    assert L.judgments_for(i, 'gate') == {i: v} | {k: w for k, w in recorded.items() if k.startswith(i + '+')}
assert L.judgments_for('no-such-design', 'gate') is None
gate_entries = {k: e for k, e in (G._yaml(G.SOURCES).get('sources') or {}).items() if e.get('judgment') == 'gate'}
assert set(gate_entries) <= set(recorded), 'every judgment: gate entry has a recorded judgment'

# --- the other sets: every part C pair without a mesh can be generated, none is paid for without an approved budget -----
pairs = G.plan(which='pairs')
assert len(pairs) == 14 and not any(r['blocked'] for r in pairs), pairs
assert {r['id'] for r in pairs} == {r['id'] for r in G.missing_pairs()} and all(len(r['sha256']) == 64 for r in pairs)
assert [r['id'] for r in G.plan(which='fresh')] == [d['id'] for d in G.missing_fresh()]
assert G.SETS['pairs'].credits == G.SETS['fresh'].credits == 0
assert G.SETS['fresh'].release == yaml.safe_load(G.FRESH.read_text())['release']

# --- caps ---------------------------------------------------------------------------------------------------------
assert G.allowed(30, 10_000, 0, TOTAL) == G.MAX_PER_RUN, 'never more than 12 per run'
assert G.allowed(5, 120, 0, TOTAL) == 3, 'never more than the run budget'
assert G.allowed(12, 480, TOTAL - 80, TOTAL) == 2, 'never past the total budget over all runs'
assert G.allowed(12, 480, TOTAL, TOTAL) == 0
assert G.allowed(12, 480, TOTAL + 40, TOTAL) == 0
assert G.MAX_PER_RUN * G.CREDITS_PER_DESIGN <= 480 and TOTAL == 1300
assert G.MODEL == 'v3.1-20260211' and G.AUTOFIX, 'the one benchmark setting (BENCHMARK_POLICY.md rule 3)'

print(f'test_gate_generate: OK ({len(rows)} missing, {len(ready)} ready ≈ {len(ready) * 40} credits)')
