"""Run: uv run python tools/test_launch_gate.py (offline: the guarded job is a stub; plan, sources, readings,
judgments, outcomes, the report and the follow-up issues run for real)."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import launch_gate as G  # noqa: E402


def pinned_sources(tmp, folders):
    """sources.yaml with the hashes of the stand-in files in `folders` ({design id: folder}), used from now on."""
    import yaml
    d = yaml.safe_load(G.SOURCES.read_text())
    for i, folder in folders.items():
        for k in ('glb', 'photo'):
            d['sources'][i][f'{k}_sha256'] = G.GR.file_sha256(folder / d['sources'][i][k])
    f = tmp / 'sources.yaml'
    f.write_text(yaml.safe_dump(d))
    G.SOURCES = f


def test_plan():
    pl = G.plan()
    every = G.runnable_ids(pl)
    assert G.runnable_ids(pl, '') == every and G.runnable_ids(pl, f'{every[1]}, {every[0]}') == every[:2]
    try:
        G.runnable_ids(pl, 'no-such-design')
        raise AssertionError('an unknown id must stop a partial run')
    except SystemExit:
        pass
    assert G.restrict(pl, '') is pl
    part = G.restrict(pl, f'{every[0]},dragon', pairs=['dragon'])     # dragon is a pair of part C only
    assert [d['id'] for d in part['designs']] == every[:1] and part['only'] == [every[0], 'dragon']
    for bad in ('no-such-design', 'dragon'):        # unknown, or a pair that part C cannot run
        try:
            G.restrict(pl, bad)
            raise AssertionError(f'{bad} must stop a partial run')
        except SystemExit:
            pass
    ids = [d['id'] for d in pl['designs']]
    assert len([d for d in pl['designs'] if d['part'] == 'A']) == 49 and len(set(ids)) == len(ids)
    run = {d['id'] for d in pl['designs'] if d['runnable']}
    assert {'H1', 'CB01', 'mermaid'} <= run and 'H4' in run and 'N1' in run  # N1: a new design, meshed in #181
    for d in pl['designs']:  # never a holdout target, and every runnable design has a reading
        if d['runnable']:
            assert 'target' not in json.dumps(d['source']).lower()
            assert G.readings_for(d['id'], d['source']['reading'])[d['id']]['spec']
    assert pl['fresh']['min'] == 15
    print(f"plan: {len(ids)} designs, {len(run)} runnable on cached meshes")


def test_fetch_refuses_targets():
    try:
        G.fetch('N99', Path(tempfile.mkdtemp()))
    except SystemExit as e:
        assert 'not runnable' in str(e)
    else:
        raise AssertionError('N99 has no cached mesh')


def test_rebuilt_form_judgments():
    """#146/#254: a design's judgments carry the judgment of a form the engine rebuilt ('N1+channel_band'); verify
    replays it only on an attempt that rebuilt those regions."""
    import judge
    j = G.judgments_for('N1', 'gate')
    assert set(j) == {'N1', 'N1+channel_band'}, set(j)
    assert judge.rubric_verdict(judge.parse_judgment(j['N1+channel_band'])) == judge.MATCH
    assert G.judgments_for('N1', 'none') is None
    j = G.judgments_for('CB11', 'bench')  # #146: a bench design carries its rebuilt form's judgment too
    assert set(j) == {'CB11', 'CB11+envelope'}, set(j)
    assert judge.rubric_verdict(judge.parse_judgment(j['CB11'])) == judge.PARTIAL
    assert judge.rubric_verdict(judge.parse_judgment(j['CB11+envelope'])) == judge.MATCH
    print('rebuilt-form judgments: N1 carries N1+channel_band, CB11 carries CB11+envelope')


def test_every_runnable_design_has_a_judgment():
    """#142: a design with no recorded judgment can never pass design_match (verify never assumes a match), so every
    runnable part-A design carries one; mermaid's Tripo form was judged in analysis/launch_gate/judgments.json."""
    import judge
    missing = [d['id'] for d in G.plan()['designs']
               if d['runnable'] and G.judgments_for(d['id'], d['source'].get('judgment', 'none')) is None]
    assert not missing, missing
    j = G.judgments_for('mermaid', 'gate')
    assert judge.rubric_verdict(judge.parse_judgment(j['mermaid'])) == judge.MATCH, j
    print('mermaid: recorded judgment of its Tripo form (MATCH)')


def test_run_and_report(tmp):
    src = tmp / 'in' / 'CB01'
    src.mkdir(parents=True)
    (src / 'CB01.glb').write_bytes(b'glTF')
    (src / 'CB01.input.png').write_bytes(b'png')
    committed = G.SOURCES
    wrong = G.run('CB01', src, tmp / 'x')  # other bytes than the plan names: the job never starts
    assert wrong['outcome'] == 'not_runnable' and 'another file' in wrong['reason'], wrong
    pinned_sources(tmp, {'CB01': src})
    seen = {}

    def fake(photo, size, karat, weight, stone, job_dir, **kw):
        seen.update(kw, stone=stone)
        return {'status': 'escalated', 'failing': ['stone_seats'], 'attempts': [
            {'status': 'failed', 'verify': {'failing': ['stone_seats', 'design_match']}},
            {'status': 'failed', 'phase': 'escalation', 'strategy': 'region_surface_pave'}],
            'follow_up': {'title': 't'}}
    nonce = 'run-1'
    r = G.run('CB01', src, tmp / 'out' / 'CB01', guarded=fake, nonce=nonce)
    assert r['outcome'] == 'escalated' and r['escalation'] == ['region_surface_pave'], r
    assert seen['max_tripo_calls'] == 0 and seen['escalation_tripo_calls'] == 0 and seen['vision'] is not None
    assert seen['blocks'] and seen['spec_key'] == 'CB01'
    r2 = G.run('H1', tmp / 'in' / 'H1', tmp / 'out' / 'H1', guarded=fake, nonce=nonce)
    assert r2['outcome'] == 'not_runnable', r2

    def ok(*a, **kw):
        return {'status': 'delivered', 'attempts': [{'status': 'passed', 'verify': {'failing': []}}]}
    (tmp / 'in' / 'CB02').mkdir()
    for n in ('CB02.glb', 'CB02.input.png'):
        (tmp / 'in' / 'CB02' / n).write_bytes(b'x')
    cb02 = tmp / 'in' / 'CB02'
    pinned_sources(tmp, {'CB02': cb02})
    clean = {'problems': [], 'stl_sha256': 'x'}
    r3 = G.run('CB02', cb02, tmp / 'out' / 'CB02', guarded=ok, nonce=nonce, recheck=lambda d: clean)
    assert r3['outcome'] == 'pass' and r3['delivery'] == clean and r3['run']['nonce'] == nonce, r3
    # "delivered" is believed only when the files on disk pass again
    bad = G.run('CB02', cb02, tmp / 'x', guarded=ok, recheck=lambda d: {'problems': ['watertight: open edges']})
    assert bad['outcome'] == 'bad_delivery' and 'open edges' in bad['reason'], bad
    assert G.run('CB02', cb02, tmp / 'x', guarded=ok)['outcome'] == 'bad_delivery'  # the job wrote no files at all

    def lost_file(*a, **kw):
        raise FileNotFoundError('delivery/ring.stl')
    r4 = G.run('CB02', cb02, tmp / 'x', guarded=lost_file)
    assert r4['outcome'] == 'crashed', r4  # a file the engine lost is a crash, not a missing input

    G.SOURCES = committed
    res = G.report(G.plan() | {'run': G.GR.identity(nonce).as_dict()}, tmp / 'out', tmp / 'rep')
    a = res['parts']['A']
    assert res['verdict'] == 'FAIL' and a['pass'] == 1 and a['escalated'] == 1 and a['failures'] == 48, a
    # CB01 escalated, CB02 passed, H1 ran with no files (not_runnable); the other runnable designs left no result
    n_run = sum(1 for d in G.plan()['designs'] if d['part'] == 'A' and d['runnable'])
    assert a['crashed'] == n_run - 3 and a['not_runnable'] == 49 - n_run + 1, (a, n_run)
    lost = next(r for r in res['results'] if r['id'] == 'CB03')  # runnable, but its job left no result
    assert lost['outcome'] == 'crashed' and 'died' in lost['reason'], lost
    unrunnable = {d['id'] for d in G.plan()['designs'] if d['part'] == 'A' and not d['runnable']}
    assert all(r['outcome'] == 'not_runnable' for r in res['results'] if r['id'] in unrunnable)
    assert not res['parts']['B']['passed'] and res['parts']['B']['assembled'] == '0/15'
    assert any('part B: 0 of 15' in x for x in res['incomplete']), res['incomplete']
    assert 'pave.freeform' in res['failing_blocks'] and 'CB02' not in sum(res['failing_blocks'].values(), [])
    iss = json.loads((tmp / 'rep' / 'issues.json').read_text())
    assert all(i['labels'] == ['follow-up', 'launch-gate'] for i in iss) and len({i['title'] for i in iss}) == len(iss)
    ran_fail = {b for r in res['results'] if r['outcome'] in ('escalated', 'crashed') for b in r['blocks']}
    assert 'without a cached Tripo mesh' in iss[0]['title'] and len(iss) == 1 + len(ran_fail), [i['title'] for i in iss]
    md = (tmp / 'rep' / 'LAUNCH_GATE_REPORT.md').read_text()
    assert '**FAIL**' in md and '| CB02 |' in md
    print(f"report: {res['verdict']}, part A {a['pass']}/{a['designs']} pass, {len(iss)} follow-up issues")


def test_fresh_set_rules():
    head = G.GR.identity().engine_sha
    sources = G._yaml(G.SOURCES)['sources']
    good = {'min_designs': 15, 'frozen_at': head, 'designs': [
        {'id': f'F{i:02d}', 'piece': G.GR.PIECES[i % len(G.GR.PIECES)], 'photo_sha256': f'{i:064d}',
         'glb_sha256': f'{i:063d}a'} for i in range(15)]}
    assert G.fresh_problems(good, {'CB01'}) == []

    def problems(**change):
        d0 = change.pop('first', {})
        f = good | change
        return ' | '.join(G.fresh_problems(f | {'designs': [f['designs'][0] | d0] + f['designs'][1:]}, {'CB01'}))
    assert '14 of 15' in problems(designs=good['designs'][:14])
    assert '14 of 15' in problems(designs=good['designs'][:14], min_designs=3)  # the file cannot lower the minimum
    for piece in G.GR.PIECES:  # the product is any jewelry: a kind of piece that nobody tested cannot launch
        others = [d if d['piece'] != piece else d | {'piece': next(p for p in G.GR.PIECES if p != piece)} for d in good['designs']]
        assert f'no design of these pieces: {piece}' in problems(designs=others), piece
    assert 'unknown piece: F00 (brooch)' in problems(first={'piece': 'brooch'})
    assert 'unknown piece: F00 (None)' in problems(first={'piece': None})
    assert 'frozen_at is empty' in problems(frozen_at=None)
    assert 'not in the history' in problems(frozen_at='0' * 40)
    assert 'ids already used: CB01' in problems(first={'id': 'CB01'})
    for moving in ('HEAD', 'main', head[:12], head.upper(), f'{head}~0', 7):  # a name that moves is no freeze
        assert 'full 40-character commit id' in problems(frozen_at=moving), moving
    for seen_in in ('H1', 'CB01', 'N1', 'rg154', 'mermaid'):  # every release of the benchmark, spent holdouts included
        for k in ('photo_sha256', 'glb_sha256'):
            assert f'{k} already used: F00' in problems(first={k: sources[seen_in][k]}), (seen_in, k)
    pairs = G._yaml(G.PAIRS)
    known = json.loads(G.KNOWN_INPUTS.read_text())
    superseded = [next(h for h, w in known.items() if w == name) for name in
                  ('gate-meshes/pavedome.glb', 'gate-meshes/pavedome.input.png', 'complex-multiview/dragon-single.glb',
                   'phase0-tripo/H1.glb')]
    part_c = [p['mesh'][k] for g in ('pairs', 'holdouts') for p in pairs[g].values() if p['mesh']
              for k in ('photo_sha256', 'glb_sha256')]
    for h in part_c + superseded:
        assert 'photo_sha256 already used: F00' in problems(first={'photo_sha256': h}), h
        assert 'glb_sha256 already used: F00' in problems(first={'glb_sha256': h}), h
    original = json.loads(G.READINGS['understanding'].read_text())['readings']['rg158']['photo_sha256']
    assert 'photo_sha256 already used: F00' in problems(first={'photo_sha256': original})
    for bad in (None, 'abc', 'x' * 64):
        assert 'no photo_sha256 of 64 hex digits: F00' in problems(first={'photo_sha256': bad}), bad
    print('fresh set: size, piece types, freeze commit, new ids and new photos are checked')


def test_delivery_is_opened_again(tmp):
    """The files on disk decide: a sound solitaire passes; torn, of another size, short of its stone, or with a 3DM that
    is missing or does not open, it does not."""
    import test_verify as TV
    import trimesh
    job = tmp / 'job'

    def problems(change=None, order=None):
        d = TV.make_job(job / 'delivery')
        names = TV.delivery(cast_in_place=True)['files']
        if change:
            change(d / names['stl'], d / names['3dm'])
        TV.edit_report(d, solitaire_reading)
        if order:
            TV.edit_report(d, order)
        return ' | '.join(G.recheck_delivery(job)['problems'])

    def solitaire_reading(rep):  # the weight is predicted from a whole reading
        rep['steps'][0]['report']['spec'].update(
            piece={'category': 'ring', 'type': 'ring.solitaire'}, metal={'colour': 'yellow'},
            shank={'style': 'shank.plain', 'profile': 'profile.flat', 'width_class': 'medium'})

    def tear(stl, _):
        mesh = trimesh.load(stl)
        mesh.update_faces([i > 40 for i in range(len(mesh.faces))])
        mesh.export(stl)

    def second_stone(rep):
        rep['steps'][0]['report']['spec']['stones'][0]['count'] = 2
    assert problems() == '', problems()
    assert 'ring_id' in problems(order=lambda rep: rep['order'].update(target_id_mm=18.0))
    assert 'watertight' in problems(tear)
    assert 'stones.count' in problems(order=second_stone)
    assert '3dm' in problems(lambda _, model: model.write_bytes(b'cut off'))
    assert '3dm' in problems(lambda _, model: model.unlink())
    print('delivery: opened again from disk (castability, ring ID, closed solid, 3DM, weight, stones)')


def test_benchmark_is_whole_and_pinned():
    part_a = [d for d in G.plan()['designs'] if d['part'] == 'A']
    assert G.benchmark_problems(part_a) == [] and G.plan()['incomplete'] == []
    swapped = part_a[:-1] + [part_a[-1] | {'id': 'X1'}]
    assert G.benchmark_problems(swapped) == [f"benchmark: missing {part_a[-1]['id']}", 'benchmark: not in the set X1']
    bare = part_a[0] | {'source': {k: v for k, v in part_a[0]['source'].items() if k != 'photo_sha256'}}
    assert G.benchmark_problems([bare] + part_a[1:]) == [f'no recorded photo and mesh sha256: {bare["id"]}']


def test_fetch_checks_the_files(tmp):
    keep, G.subprocess = G.subprocess, type('S', (), {'run': staticmethod(
        lambda cmd, check: (tmp / cmd[cmd.index('-p') + 1]).write_bytes(b'swapped on the release'))})
    try:
        G.fetch('CB01', tmp)
        raise AssertionError('a release asset that is not the pinned file must be refused')
    except SystemExit as e:
        assert 'another file' in str(e), e
    finally:
        G.subprocess = keep


if __name__ == '__main__':
    test_plan()
    test_benchmark_is_whole_and_pinned()
    with tempfile.TemporaryDirectory() as t:
        test_fetch_checks_the_files(Path(t))
    test_fresh_set_rules()
    test_fetch_refuses_targets()
    test_rebuilt_form_judgments()
    test_every_runnable_design_has_a_judgment()
    with tempfile.TemporaryDirectory() as t:
        test_run_and_report(Path(t))
    with tempfile.TemporaryDirectory() as t:
        test_delivery_is_opened_again(Path(t))
    print('test_launch_gate: OK')
