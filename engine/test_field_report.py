"""Self-check of engine/field_report.py (issue #133) on synthetic factory reports: plain asserts, offline.

A synth ring with one planted thin prong (Ø0.38, under the 0.50 engine floor, above the 0.33 fail floor) is
reported as "broken prong": the re-check must find that prong, write a rule candidate on prong Ø, evaluate the
47-file proven guard, and write a regression case that engine/regression.py re-runs."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import field_report as FR
import regression
import shank


def ring(thin=0.38, r_in=8.6, wall=1.8, h=3.0):
    """A plain band (finger axis y) with a 4-claw head; claw 0 is Ø`thin`, the others Ø0.9."""
    band = (m3d.Manifold.cylinder(h, r_in + wall, r_in + wall, 128) -
            m3d.Manifold.cylinder(h + 2, r_in, r_in, 128).translate((0, 0, -1))).translate((0, 0, -h / 2))
    band = band.rotate((90, 0, 0))
    top = r_in + wall
    out = band + m3d.Manifold.cylinder(1.6, 2.6, 2.6, 64).translate((0, 0, top - 0.3))
    for k in range(4):
        a = np.pi / 4 + k * np.pi / 2
        d = thin if k == 0 else 0.9
        out = out + m3d.Manifold.cylinder(2.2, d / 2, d / 2, 24).translate((2.3 * np.cos(a), 2.3 * np.sin(a), top + 1.0))
    mg = out.to_mesh()
    return trimesh.Trimesh(mg.vert_properties[:, :3], mg.tri_verts)


def job(tmp, tm, name):
    d = Path(tmp) / name
    d.mkdir()
    tm.export(d / 'design_metal.stl')
    target = float(shank.measure_id(tm))
    (d / 'job_report.json').write_text(json.dumps({'status': 'delivered', 'order': {'target_id_mm': target, 'karat': 18},
                                                   'output': {'files': {'stl': 'design_metal.stl'}}}))
    return d, target


SECRET = 'test-secret'


class Shop:
    """The part of the web app a re-check talks to: the report, its files, the answer (web/lib/reports.ts)."""

    def __init__(self, files):
        self.files, self.sha, self.answers = files, {n: hashlib.sha256(b).hexdigest() for n, b in files.items()}, []
        shop = self

        class Handler(BaseHTTPRequestHandler):
            def reply(self, status, body=b''):
                self.send_response(status)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def allowed(self):
                return self.path == f'/api/engine/reports/{RID}' and self.headers['Authorization'] == f'Bearer {SECRET}'

            def do_GET(self):
                if self.path.startswith('/file/'):
                    return self.reply(200, shop.files[self.path[6:]])
                if not self.allowed():
                    return self.reply(401)
                files = [{'name': n, 'sha256': shop.sha[n], 'url': f'{shop.url}/file/{n}'} for n in shop.files]
                self.reply(200, json.dumps({**RAW, 'photos': [], 'result': None, 'files': files}).encode())

            def do_POST(self):
                if not self.allowed():
                    return self.reply(401)
                shop.answers.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
                self.reply(200, b'{"ok": true}')

            def log_message(self, *_):
                pass

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.url = f'http://127.0.0.1:{server.server_port}'
        threading.Thread(target=server.serve_forever, daemon=True).start()


reports = FR.proven_reports()
assert len(reports) == 47, len(reports)

# 1. the public issue carries an id and nothing else; the report itself is validated when the app hands it over
RID = 'a1b2c3d4-0001-4000-8000-000000000001'
assert FR.parse_issue(f'A factory reported a problem.\n\n```json\n{{"report_id":"{RID}"}}\n```\n') == RID
for bad in ('no block here', '```json\n{"job_id": "x", "category": "other"}\n```', '```json\n{"report_id": "../x"}\n```'):
    try:
        FR.parse_issue(bad)
        raise AssertionError(f'accepted {bad!r}')
    except ValueError:
        pass
RAW = {'report_id': RID, 'category': 'Broken prong', 'karat': '18k', 'printer': 'Asiga Max / castable wax', 'part': 'prong',
       'piece': 'ring', 'target_id_mm': None, 'text': 'claw snapped'}
rep = FR.validate(RAW)
assert rep['category'] == 'broken_prong' and rep['part'] == 'prong' and rep['report_id'] == RID, rep
for bad in ({'category': 'melted'}, {'report_id': '../x'}):
    try:
        FR.validate({**RAW, **bad})
        raise AssertionError(f'accepted {bad!r}')
    except ValueError:
        pass
print('1 parse: ok')

# 2. the guard: a prong floor above a proven file's prong fails it; below every proven value it passes
g = FR.proven_guard('thickness.prong', 0.60, reports)
assert not g['ok'] and any(f['file'] == 'GLBR-0020' for f in g['failing_files']), g
g = FR.proven_guard('thickness.prong', 0.30, reports)
assert g['ok'] and g['fail'] == 0 and g['files'] == 47, g
g = FR.proven_guard('flow.hot_feeders', 10, reports)   # dragon measures 13 feeders: a limit of 10 fails it
assert not g['ok'] and g['failing_files'][0]['file'] == 'dragon', g
print('2 guard: ok', g['fail'], 'files fail a 10-feeder limit')

with tempfile.TemporaryDirectory() as tmp:
    suite = Path(tmp) / 'suite'
    # 3. a planted thin prong, reported broken: found, candidate on prong Ø, guard run, case written
    d, target = job(tmp, ring(0.38), 'thin')
    res = FR.run(rep, d, out=Path(tmp) / 'out', suite=suite, reports=reports)
    m, cand = res['measured'], res['candidate']
    assert m['class'] == 'prong' and 0.33 < m['value_mm'] < 0.45 and m['level'] == 'warn', m
    assert res['caught'] == 'warn', res['caught']
    assert cand['kind'] == 'floor' and cand['feature'] == 'thickness.prong', cand
    assert cand['proposed_fail_mm'] > m['value_mm'] and cand['current_fail_mm'] == 0.33, cand
    assert cand['guard']['files'] == 47 and 'fail' in cand['guard'], cand['guard']
    assert res['verify']['ring_id']['status'] == 'pass' and res['verify']['watertight']['status'] == 'pass', res['verify']
    item_dir = suite / res['regression_item']
    item = json.loads((item_dir / 'item.json').read_text())
    assert item['kind'] == 'field_report' and (item_dir / 'delivered.stl').exists(), item
    assert item['expect']['level'] == ('fail' if cand['guard']['ok'] else 'warn'), (item['expect'], cand['guard'])
    md = (Path(tmp) / 'out' / 'COMMENT.md').read_text()
    assert 'prong' in md and 'guard' in md and 'Regression case' in md, md
    print('3 thin prong:', m['value_mm'], 'mm', res['caught'], '→ candidate', cand['proposed_fail_mm'],
          'guard', cand['guard']['fail'], '/', cand['guard']['files'], '→ case expects', item['expect']['level'])

    # 4. the regression suite re-runs the case: it passes only when the engine reaches the expected level
    r = regression.rerun_item(regression.load_items(suite)[0], Path(tmp) / 'rr')
    want_ok = item['expect']['level'] == 'warn'     # today the prong is a WARN
    assert (r['outcome'] == 'ok') == want_ok, (r, item['expect'])
    print('4 regression rerun:', r['outcome'], r['status'])

    # 5. a report the engine missed (all claws Ø0.9): candidate above 0.9 → the guard rejects it, case stays WARN
    d2, _ = job(tmp, ring(0.9), 'fine')
    res2 = FR.run(dict(rep, report_id='a1b2c3d4-0002'), d2, suite=suite, reports=reports)
    assert res2['caught'] == 'missed' and res2['measured']['level'] == 'pass', res2['measured']
    assert res2['candidate']['kind'] == 'floor' and not res2['candidate']['guard']['ok'], res2['candidate']
    assert res2['expect']['level'] == 'warn', res2['expect']
    print('5 missed:', res2['measured']['value_mm'], '→ candidate', res2['candidate']['proposed_fail_mm'], 'rejected by',
          res2['candidate']['guard']['fail'], 'proven files')

    # 6. wrong size on a file within tolerance: a sizing candidate, no floor
    res3 = FR.run(dict(rep, report_id='a1b2c3d4-0003', category='size_wrong', part=None), d2, reports=reports)
    assert res3['candidate']['kind'] == 'sizing' and res3['verify']['ring_id']['status'] == 'pass', res3['candidate']
    assert res3['caught'] == 'file_in_tolerance' and res3['expect'] == {'check': 'ring_id', 'level': 'pass',
                                                                        'target_mm': res3['candidate']['target_mm']}, res3
    print('6 size wrong:', res3['candidate']['measured_mm'], 'vs', res3['candidate']['target_mm'])

    # 6b. a wrong size on a piece whose size nobody measured (a pendant): never called "in tolerance"
    d4 = Path(tmp) / 'pendant'
    d4.mkdir()
    ring(0.9).export(d4 / 'design_metal.stl')
    res4 = FR.run(FR.validate({**RAW, 'category': 'size_wrong', 'piece': 'pendant'}), d4, reports=reports)
    assert res4['caught'] == 'not_measured' and res4['candidate']['kind'] == 'none', (res4['caught'], res4['candidate'])
    assert 'did not measure the size' in FR.comment_md(res4)
    assert res4['category_label'] == 'Wrong size', 'a pendant has no ring size'

    # 6c. a customer's report end to end against a stand-in for the shop: read with the secret, answered privately,
    # nothing of it in the public log, no file left behind
    shop = Shop({'design_metal.stl': (d / 'design_metal.stl').read_bytes(), 'job_report.json': (d / 'job_report.json').read_bytes()})
    env = {**os.environ, 'ENGINE_APP_URL': shop.url, 'ENGINE_CALLBACK_SECRET': SECRET, 'TMPDIR': tmp}
    before = sorted(p.name for p in Path(tmp).iterdir())
    done = subprocess.run([sys.executable, FR.__file__, 'recheck', '--report-id', RID], env=env, capture_output=True, text=True)
    assert done.returncode == 0 and json.loads(done.stdout) == {'event': 'recheck_stored'}, (done.stdout, done.stderr[-800:])
    assert sorted(p.name for p in Path(tmp).iterdir()) == before
    [answer] = shop.answers
    assert answer['caught'] == 'warn' and answer['candidate']['feature'] == 'thickness.prong', answer
    assert 'claw snapped' not in json.dumps(answer) and 'report' not in answer
    shop.files['design_metal.stl'] = shop.files['design_metal.stl'][:-50]      # not the file that was delivered
    done = subprocess.run([sys.executable, FR.__file__, 'recheck', '--report-id', RID], env=env, capture_output=True, text=True)
    assert done.returncode == 1 and 'recheck_failed' in done.stdout and len(shop.answers) == 1, done.stdout
    assert 'design_metal' not in done.stdout + done.stderr, done.stdout + done.stderr
    print('6c the shop: read, checked, answered, nothing published')
# 7. porosity: the starved mass at the spot (modulus mass / neck), a FAIL-from ratio, and the guard (proven file
# 20 ships a 7.18 mass on its neck, so 3.0 is rejected and 8.0 passes)
flow = {'verdict': 'warn', 'hot_spot_sprues_max_per_part': 3, 'isolated_masses': [
    {'centre': [0, -10, 3], 'mass_thickness_mm': 6.0, 'modulus_mass_mm': 1.0, 'modulus_neck_mm': 0.3125,
     'mass_volume_mm3': 166.0, 'porosity_risk': True, 'severe': True},
    {'centre': [0, -19, 0], 'mass_thickness_mm': 4.0, 'modulus_mass_mm': 0.66, 'modulus_neck_mm': 0.33,
     'mass_volume_mm3': 33.0, 'porosity_risk': True}]}
m = FR.measure({'checks': {'flow': flow, 'thickness': {}}}, 'flow.starved_mass', near=[0, -19.5, 0.5])
assert m['value'] == 2.0 and m['level'] == 'warn', m          # the reported spot, not the worst mass
m = FR.measure({'checks': {'flow': flow, 'thickness': {}}}, 'flow.starved_mass')
c = FR.candidate(m, 'porosity')
assert m['value'] == 3.2 and c['kind'] == 'limit' and c['proposed'] == 3.04, (m, c)
assert not FR.proven_guard('flow.starved_mass', c['proposed'], reports)['ok']
assert FR.proven_guard('flow.starved_mass', 8.0, reports)['ok']
print('7 porosity: ratio', m['value'], '→ candidate', c['proposed'], 'rejected by the guard; 8.0 passes')
print('test_field_report: all ok')
