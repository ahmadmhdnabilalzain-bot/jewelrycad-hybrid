"""Factory casting reports → castability rule candidates + regression cases (PLAN Phase 6.3, issue #133).

There is no test factory (ledger #30), so a customer's factory reporting a casting problem is the only feedback
from real casting. Each report becomes:

1. a re-check of the delivered file: engine/castability.py re-run on the delivered STL and engine/verify.py
   (castability, ring_id, watertight) on the job;
2. the answer to "should a check have caught it?": the category maps to the checks that cover that defect,
   and to the feature measured there (CATEGORIES);
3. a **rule candidate**: the check, the value measured at the reported spot, the current floor, and the floor
   that would have stopped this file. A candidate NEVER changes a floor by itself. `proven_guard` first shows how
   many of the 47 production-proven designer files (analysis/castability/out, founder rule #23, #80) the floor
   would FAIL. Only a candidate with 0 such files may then be applied, in a PR that carries that proof;
4. for a piece built in code, a **regression case** in the regression suite (engine/regression.py; kind `field_report`):
   the STL plus the level the check must reach. The suite is a public release, so a customer's file never goes there:
   the PR that applies a candidate carries a synthetic piece with the same defect instead.

A report lives in the web app's private storage (web/lib/reports.ts). The GitHub issue labelled `field-report` holds
its opaque id and nothing else, and so does this repository: the files, the measurements and the answer travel only
between the app and this process (GET and POST /api/engine/reports/<id> with the engine's secret).

usage:
    uv run python engine/field_report.py recheck --issue 123     # ENGINE_APP_URL, ENGINE_CALLBACK_SECRET, GITHUB_TOKEN
    uv run python engine/field_report.py recheck --report-id <uuid>
    uv run python engine/field_report.py run --report r.json --job-dir jobs/x --out fr/   # a piece of your own
    uv run python engine/field_report.py guard --feature thickness.prong --floor 0.40
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ENGINE = Path(__file__).resolve().parent
ROOT = ENGINE.parent
sys.path.insert(0, str(ENGINE))

import contract  # noqa: E402
import pieces  # noqa: E402

PROVEN_REPORTS = ROOT / 'analysis' / 'castability' / 'out'   # the 47 designer files' castability reports
LABEL = 'field-report'
STEP_MM = 0.02        # a candidate floor sits this much above the value that broke, rounded up to 0.01 mm
NEAR_MM = 2.0         # a location within this distance of the reported spot counts as that spot
LEVELS = {'pass': 0, 'warn': 1, 'fail': 2}

# What the factory picks, in plain language → the checks that should have caught it and the feature measured.
# feature: 'thickness.<class>' (castability thin patches of that class), 'thickness.thin' (the thinnest wire or
# plate patch: where metal stops flowing first), 'flow.starved_mass' (a thick mass fed only through a thinner
# neck, as modulus mass / modulus neck: the neck freezes first and the mass shrinks without feed metal, which is
# shrinkage porosity), 'flow.hot_feeders' (feeders one part needs), 'print.min_feature', 'ring_id', or None
# (every castability check, no single floor).
CATEGORIES = {
    'porosity': {'label': 'Porosity (holes or bubbles in the metal)', 'checks': ['flow', 'thickness'],
                 'feature': 'flow.starved_mass'},
    'incomplete_fill': {'label': 'Incomplete fill (the metal did not reach everywhere)',
                        'checks': ['thickness', 'flow', 'print'], 'feature': 'thickness.thin'},
    'broken_prong': {'label': 'Broken or bent prong', 'checks': ['thickness', 'clearance'],
                     'feature': 'thickness.prong'},
    'stone_loose': {'label': 'Stone loose or fell out', 'checks': ['thickness', 'clearance'],
                    'feature': 'thickness.prong'},
    'size_wrong': {'label': 'Wrong ring size', 'checks': ['ring_id'], 'feature': 'ring_id'},
    'surface_defect': {'label': 'Surface defect (rough, pitted, lines)', 'checks': ['print', 'flow'],
                       'feature': 'print.min_feature'},
    'print_failed': {'label': 'The resin print failed', 'checks': ['print'], 'feature': 'print.min_feature'},
    'other': {'label': 'Other', 'checks': ['thickness', 'flow', 'print', 'clearance'], 'feature': None},
}
# the part the factory points at (optional) → castability's region class
PART_CLASS = {'prong': 'prong', 'bead': 'prong', 'shank': 'shank', 'band': 'shank', 'filigree': 'wire',
              'openwork': 'wire', 'wall': 'plate', 'gallery': 'plate', 'head': None, 'stone': 'prong', 'other': None}


# ---------------------------------------------------------------- the report

def parse_issue(body: str) -> str:
    """The report id in the ```json block of a `field-report` issue. Everything else in the issue is ignored."""
    for m in re.finditer(r'```json\s*(\{.*?\})\s*```', body or '', re.DOTALL):
        try:
            d = json.loads(m.group(1))
        except json.JSONDecodeError:
            continue
        if isinstance(d, dict) and re.fullmatch(r'[0-9a-f-]{36}', str(d.get('report_id', ''))):
            return d['report_id']
    raise ValueError('no ```json block with a report_id in the issue body')


def validate(d: dict) -> dict:
    cat = str(d.get('category', '')).strip().lower().replace(' ', '_')
    if cat not in CATEGORIES:
        raise ValueError(f"unknown category {d.get('category')!r}; one of {', '.join(CATEGORIES)}")
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', str(d.get('report_id', ''))):
        raise ValueError(f"bad report_id {d.get('report_id')!r}")
    out = dict(d, category=cat, report_id=str(d['report_id']))
    piece = str(d.get('piece') or '').strip().lower() or None
    out['piece'] = piece if piece in pieces.PIECES else None
    part = str(d.get('part') or '').strip().lower() or None
    out['part'] = part if part in PART_CLASS else None
    if d.get('near_mm') is not None:   # a spot in the delivered file's own frame (mm), when the report gives one
        out['near_mm'] = [float(x) for x in d['near_mm']][:3]
    return out


# ---------------------------------------------------------------- the delivered job

class ReportApi(contract.App):
    """The web app's API for one casting report (web/ENGINE_CONTRACT.md)."""
    PART = 'reports'

    def fetch(self, dest) -> dict:
        """The validated report, with the delivered STL and job_report.json written to dest/."""
        d = self.order()
        want = [f for f in d.get('files', []) if f['name'].lower().endswith('.stl') or f['name'] == 'job_report.json']
        if not any(f['name'].lower().endswith('.stl') for f in want):
            raise FileNotFoundError('the report has no delivered STL')
        for f in want:
            path = contract.download(f['url'], Path(dest) / Path(f['name']).name)
            if f.get('sha256') and contract.sha256_file(path) != f['sha256']:
                raise OSError(f"{f['name']} is not the file that was delivered")
        return validate({k: v for k, v in d.items() if k not in ('files', 'photos', 'result')})

    def answer(self, res: dict):
        """The re-check, back into the app's private storage: the people who run the shop read it there."""
        keep = {k: res[k] for k in ('category_label', 'caught', 'castability', 'checks_for_category', 'measured',
                                    'candidate', 'expect', 'at', 'seconds')}
        self._json('result', 'POST', '', json.loads(json.dumps(dict(keep, summary=comment_md(res)), default=_plain)))


def issue_body(number: int) -> str:
    url = f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/issues/{int(number)}"
    status, raw, _ = contract.http('GET', url, headers={'Authorization': f"Bearer {os.environ['GITHUB_TOKEN']}",
                                                        'Accept': 'application/vnd.github+json'})
    if status != 200:
        raise contract.NotAccepted('issue', status)
    return json.loads(raw)['body']


def recheck(report_id: str, **api) -> dict:
    """One customer's report, end to end. Nothing of it is printed or kept: the log and the repository are public."""
    app = ReportApi(report_id, **api)
    with tempfile.TemporaryDirectory() as tmp:
        report = app.fetch(Path(tmp) / 'job')
        with contract.private_output(Path(tmp) / 'log.txt'):
            res = run(report, Path(tmp) / 'job')
    app.answer(res)
    return res


def delivered_stl(job_dir: Path) -> Path:
    import verify
    return verify.JobView(job_dir).stl_path()


# ---------------------------------------------------------------- the re-check

def _located(locs, near):
    if near is None or not locs:
        return locs
    near = np.asarray(near, float)
    d = [float(np.linalg.norm(np.clip(near, l['bbox_min'], l['bbox_max']) - near)) for l in locs]
    return [l for l, x in zip(locs, d) if x <= NEAR_MM]


def _ratio(mass: dict) -> float:
    return round(mass['modulus_mass_mm'] / max(mass['modulus_neck_mm'], 1e-6), 2)


def measure(rep: dict, feature: str | None, part=None, near=None) -> dict | None:
    """The value of `feature` at the reported spot of a castability report: {class, value_mm|value, location,
    level, current floors}. The spot is the reported point (near), else the thinnest patch of the part's class,
    else the thinnest of the feature's class anywhere."""
    import castability as C
    c = rep.get('checks') or {}
    if feature is None or feature == 'ring_id' or not c:
        return None
    if feature == 'flow.starved_mass':
        fl = c['flow']
        ms = [dict(x, centre_mm=x['centre'], bbox_min=x['centre'], bbox_max=x['centre'])
              for x in fl.get('isolated_masses', []) if x.get('porosity_risk')]
        ms = _located(ms, near) or ms
        if not ms:
            return {'feature': feature, 'value': None, 'level': 'pass', 'location': None,
                    'hot_feeders': fl.get('hot_spot_sprues_max_per_part')}
        lo = max(ms, key=_ratio)
        return {'feature': feature, 'value': _ratio(lo), 'level': 'fail' if fl['verdict'] == 'fail' else 'warn',
                'mass_volume_mm3': lo['mass_volume_mm3'], 'severe': lo.get('severe'), 'starved_masses': len(ms),
                'location': {k: lo[k] for k in ('centre', 'mass_thickness_mm', 'modulus_mass_mm', 'modulus_neck_mm')}}
    if feature == 'flow.hot_feeders':
        fl = c['flow']
        limit, _ = C.proven_max('flow.hot_feeders', C.MAX_FEEDERS)
        return {'feature': feature, 'value': int(fl.get('hot_spot_sprues_max_per_part', 0)),
                'limit': round(limit, 2), 'level': fl['verdict'], 'masses': fl.get('n_isolated_masses'),
                'porosity_risks': fl.get('porosity_risks', fl.get('n_isolated_masses')),
                'location': (fl.get('isolated_masses') or [None])[0]}
    if feature == 'print.min_feature':
        locs = [l for l in c['print'].get('min_feature_locations', []) if l.get('kind') != 'tip']
        locs = _located(locs, near) or locs
        th = C.THRESHOLDS['print_min_feature']
        if not locs:
            return {'feature': feature, 'class': 'any', 'value_mm': None, 'level': 'pass', 'warn_mm': th['warn'],
                    'fail_mm': th['fail'], 'location': None}
        lo = min(locs, key=lambda l: l['thickness_mm'])
        return {'feature': feature, 'class': 'any', 'value_mm': lo['thickness_mm'], 'level': lo['level'],
                'warn_mm': th['warn'], 'fail_mm': th['fail'], 'location': lo}
    th = c['thickness']
    cls = feature.split('.', 1)[1]
    if PART_CLASS.get(part):
        cls = PART_CLASS[part]
    locs = [l for l in th.get('locations', []) if l.get('kind') != 'tip']
    if cls == 'thin':
        thin = [l for l in locs if l['class'] in ('wire', 'plate', 'structural')]
        cls = min(thin, key=lambda l: l['thickness_mm'])['class'] if thin else 'wire'
    mine = [l for l in locs if l['class'] == cls]
    mine = _located(mine, near) or mine
    floors = C.THRESHOLDS[cls]
    out = {'feature': f'thickness.{cls}', 'class': cls, 'warn_mm': floors['warn'], 'fail_mm': floors['fail']}
    if mine:
        lo = min(mine, key=lambda l: l['thickness_mm'])
        return out | {'value_mm': lo['thickness_mm'], 'level': lo['level'], 'location': lo}
    # nothing under the engine floor in that class: the thinnest the class gets, unflagged
    v = None
    if cls == 'prong' and th.get('prongs'):
        v = th['prongs']['thickness_min_p50'][0]
    elif cls == 'shank' and (th.get('shank') or {}).get('thickness_mm'):
        v = th['shank']['thickness_mm']
    elif (th.get('class_thickness_p5_p50') or {}).get(cls):
        v = th['class_thickness_p5_p50'][cls][0]
    return out | {'value_mm': v, 'level': 'pass', 'location': None}


def candidate(m: dict | None, category: str, ring: dict | None = None) -> dict:
    """The floor that would have stopped this file. Never applied here (module docstring, step 3)."""
    if category == 'size_wrong':
        r = ring or {}
        if r.get('status') not in ('pass', 'fail'):
            return {'kind': 'none', 'note': 'the size of this piece was not measured: measure the file by hand'}
        return {'kind': 'sizing', 'check': 'ring_id', 'measured_mm': r.get('measured_mm'),
                'target_mm': r.get('target_mm'), 'tolerance_mm': r.get('tolerance_mm'), 'proposed': None,
                'status': r.get('status'),
                'note': ('the delivered ID is within tolerance, so the file was right: look at the casting '
                         'shrinkage allowance and the factory\'s sizing (not a castability floor)')
                if r.get('status') == 'pass' else 'the delivered ID is off: the ring_id gate let it through'}
    if m is None:
        return {'kind': 'none', 'note': 'no single feature for this category: see the per-check levels'}
    if m['feature'] == 'flow.starved_mass':
        if m['value'] is None:
            return {'kind': 'none', 'feature': m['feature'],
                    'note': 'castability found every thick mass fed: look at the sprue tree and the burnout'}
        return {'kind': 'limit', 'feature': m['feature'], 'measured': m['value'], 'current': None,
                'proposed': math.floor(m['value'] * 0.95 * 100) / 100,
                'note': 'a starved mass whose modulus is this many times its neck\'s would FAIL (today: WARN with '
                        'its own feeder point)'}
    if m['feature'] == 'flow.hot_feeders':
        v = m['value']
        if v > m['limit']:
            return {'kind': 'already_fails', 'feature': m['feature'], 'measured': v, 'current': m['limit']}
        return {'kind': 'limit', 'feature': m['feature'], 'measured': v, 'current': m['limit'],
                'proposed': max(0, v - 1), 'note': 'a part needing this many feeders would FAIL'}
    v = m.get('value_mm')
    if v is None:
        return {'kind': 'none', 'feature': m['feature'], 'note': 'the feature was not measured on this file'}
    if v < m['fail_mm']:
        return {'kind': 'already_fails', 'feature': m['feature'], 'measured_mm': v, 'current_fail_mm': m['fail_mm']}
    prop = math.ceil(round((v + STEP_MM) * 100, 6)) / 100
    return {'kind': 'floor', 'feature': m['feature'], 'class': m.get('class'), 'measured_mm': v,
            'current_fail_mm': m['fail_mm'], 'current_warn_mm': m['warn_mm'], 'proposed_fail_mm': prop,
            'proposed_warn_mm': max(m['warn_mm'], prop)}


# ---------------------------------------------------------------- the proven-file guard (founder rule #23)

def proven_reports(out=PROVEN_REPORTS) -> dict:
    """The designer files' castability reports (the same set analysis/castability/proven_floors.py uses)."""
    reps = {}
    for f in sorted(Path(out).glob('*.json')):
        if f.name == 'summary.json':
            continue
        r = json.loads(f.read_text())
        if 'tripo/' not in (r.get('file') or '') and r.get('verdict') not in (None, 'error'):
            reps[f.stem] = r
    return reps


def file_value(rep: dict, feature: str):
    """The most extreme value of `feature` a stored report shows, for the guard. Thickness: the thinnest non-tip
    patch of the class (castability keeps the 25 worst, fails first, then thinnest), the measured prongs / solid
    shank, and the class's 5th percentile when the patch list was truncated (conservative: it can only add
    files to the guard's FAIL list)."""
    c = rep.get('checks') or {}
    if not c:
        return None
    if feature == 'flow.hot_feeders':
        return c['flow'].get('hot_spot_sprues_max_per_part')
    if feature == 'flow.starved_mass':
        v = [_ratio(x) for x in c['flow'].get('isolated_masses', []) if x.get('porosity_risk')]
        return max(v) if v else None
    if feature == 'print.min_feature':
        v = [l['thickness_mm'] for l in c['print'].get('min_feature_locations', []) if l.get('kind') != 'tip']
        return min(v) if v else None
    cls = feature.split('.', 1)[1]
    th = c['thickness']
    v = [l['thickness_mm'] for l in th.get('locations', []) if l['class'] == cls and l.get('kind') != 'tip']
    if cls == 'prong' and th.get('prongs'):
        v.append(th['prongs']['thickness_min_p50'][0])
    if cls == 'shank' and (th.get('shank') or {}).get('construction') == 'solid':
        v.append(th['shank']['thickness_mm'])
    if th.get('n_locations', 0) > len(th.get('locations', [])) and (th.get('class_thickness_p5_p50') or {}).get(cls):
        if (th.get('class_area_mm2') or {}).get(cls, 0) >= 1.0:   # a class the file really has
            v.append(th['class_thickness_p5_p50'][cls][0])
    return min(v) if v else None


def proven_guard(feature: str, proposed, reports=None) -> dict:
    """How many proven designer files the proposed floor (thickness/print, mm) or limit (feeders) would FAIL.
    ok only with 0. Measured from the committed reports, so it runs offline in seconds."""
    reports = proven_reports() if reports is None else reports
    up = feature.startswith('flow.')   # larger is worse: feeders, starved-mass ratio
    worse = (lambda x: x >= proposed) if feature == 'flow.starved_mass' else \
        (lambda x: x > proposed) if up else (lambda x: x < proposed)
    fails, closest = [], None
    for name, r in reports.items():
        x = file_value(r, feature)
        if x is None:
            continue
        if worse(x):
            fails.append({'file': name, 'value': x})
        if closest is None or (x > closest['value'] if up else x < closest['value']):
            closest = {'file': name, 'value': x}
    fails.sort(key=lambda f: f['value'], reverse=up)
    return {'feature': feature, 'proposed': proposed, 'files': len(reports), 'fail': len(fails), 'ok': not fails,
            'failing_files': fails[:10], 'most_extreme_proven': closest}


# ---------------------------------------------------------------- one report, end to end

def _check_level(rep, name):
    return ((rep.get('checks') or {}).get(name) or {}).get('verdict', 'pass')


def run(report: dict, job_dir, *, out=None, suite=None, reports=None, kind=None) -> dict:
    """Re-check the delivered job for a validated report; write the rule candidate, the guard and (when `suite`)
    the regression case. Returns the result (also written to out/field_report.json)."""
    import castability as C
    import trimesh
    import verify as V
    t0 = time.time()
    job_dir = Path(job_dir)
    cat = CATEGORIES[report['category']]
    stl = delivered_stl(job_dir)
    jr = json.loads((job_dir / 'job_report.json').read_text()) if (job_dir / 'job_report.json').exists() else {}
    order = dict(jr.get('order') or {})
    if report.get('target_id_mm') is not None:
        order.setdefault('target_id_mm', float(report['target_id_mm']))
    tm = trimesh.load(stl, force='mesh', process=True)
    if kind is None:
        kind = 'ring' if order.get('target_id_mm') or report.get('piece') == 'ring' else None
    rep, _ = C.analyse(np.asarray(tm.triangles, np.float64), kind=kind, scale=1.0)   # engine STLs are mm (#89)
    # verify on the same castability report (no second analysis)
    steps = list(jr.get('steps') or [])
    if report.get('piece') and not any(x.get('step') == 'understand' for x in steps):   # the web's piece type
        category = pieces.named(report['piece']).category
        steps.append({'step': 'understand', 'report': {'spec': {'piece': {'category': category}}}})
    vrep = dict(jr, order=order, status='delivered', steps=steps + [{'step': 'castability', 'report': rep}])
    vd = V.verify(job_dir, report=vrep, mesh=tm, checks=('castability', 'ring_id', 'watertight'), write=False)
    ver = {c.name: {'status': c.status, 'reason': c.reason, 'data': c.data} for c in vd.checks}
    m = measure(rep, cat['feature'], report.get('part'), report.get('near_mm'))
    levels = {k: (ver['ring_id']['status'] if k == 'ring_id' else _check_level(rep, k)) for k in cat['checks']}
    spot = (m or {}).get('level')
    caught = spot if spot in ('warn', 'fail') else max(levels.values(), key=LEVELS.get, default='pass')
    ring = dict((ver.get('ring_id') or {}).get('data') or {}, status=(ver.get('ring_id') or {}).get('status'))
    if ring.get('measured_mm') is None:  # the gate passes a piece without a finger hole: nobody measured its size
        ring['status'] = None
    if report['category'] == 'size_wrong':
        caught = {'fail': 'fail', 'pass': 'file_in_tolerance'}.get(ring['status'], 'not_measured')
    cand = candidate(m, report['category'], ring)
    if cand['kind'] == 'floor':
        cand['guard'] = proven_guard(cand['feature'], cand['proposed_fail_mm'], reports)
    elif cand['kind'] == 'limit':
        cand['guard'] = proven_guard(cand['feature'], cand['proposed'], reports)
    res = {'report': report, 'category_label': cat['label'], 'stl': stl.name, 'kind': rep.get('kind'),
           'castability': {'verdict': rep.get('verdict'),
                           'checks': {k: v['verdict'] for k, v in (rep.get('checks') or {}).items()},
                           'reasons': {k: v.get('reasons', [])[:4] for k, v in (rep.get('checks') or {}).items()}},
           'verify': ver, 'checks_for_category': levels, 'measured': m,
           'caught': 'missed' if caught == 'pass' else caught, 'candidate': cand,
           'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    res['expect'] = expectation(res)
    if suite is not None:
        res['regression_item'] = record_case(res, stl, job_dir, suite)
    res['seconds'] = round(time.time() - t0, 1)
    if out is not None:
        out = Path(out)
        out.mkdir(parents=True, exist_ok=True)
        (out / 'field_report.json').write_text(json.dumps(res, indent=1, default=_plain))
        (out / 'COMMENT.md').write_text(comment_md(res))
    return res


def expectation(res: dict) -> dict:
    """What the engine must do on this file from now on: the check, the class/spot and the level. FAIL when the
    candidate passes the proven guard (applying it makes the file fail), else at least WARN."""
    cand, m = res['candidate'], res['measured'] or {}
    if cand['kind'] == 'sizing':
        # a file inside the gate stays inside it (the measurement is guarded); an off file must FAIL the gate
        return {'check': 'ring_id', 'level': 'pass' if cand.get('status') == 'pass' else 'fail',
                'target_mm': cand.get('target_mm')}
    if cand['kind'] == 'none':
        return {'check': res['report']['category'], 'level': 'warn', 'checks': list(res['checks_for_category'])}
    lvl = 'fail' if cand['kind'] == 'already_fails' or (cand.get('guard') or {}).get('ok') else 'warn'
    loc = m.get('location') or {}
    return {'check': cand['feature'], 'class': m.get('class'), 'level': lvl,
            'near_mm': loc.get('centre'), 'value': cand.get('measured_mm', cand.get('measured'))}


def met(rep: dict, expect: dict, ring_status=None) -> tuple[str, bool]:
    """(level reached, met?) of a castability report against a case's expectation."""
    chk = expect['check']
    if chk == 'ring_id':   # the size gate: exactly the expected outcome, either way
        lvl = ring_status or 'pass'
        return lvl, lvl == expect['level']
    elif chk in CATEGORIES:
        lvl = max((_check_level(rep, k) for k in expect.get('checks', [])), key=LEVELS.get, default='pass')
    elif chk == 'flow.hot_feeders':
        lvl = _check_level(rep, 'flow')
    elif chk == 'flow.starved_mass':
        lvl = (measure(rep, chk, None, expect.get('near_mm')) or {}).get('level') or 'pass'
    else:
        m = measure(rep, chk, None, expect.get('near_mm'))
        lvl = (m or {}).get('level') or 'pass'
        if m and m.get('location') is None:
            lvl = 'pass'
    return lvl, LEVELS[lvl] >= LEVELS[expect['level']]


# ---------------------------------------------------------------- regression cases (engine/regression.py)

def case_id(report: dict) -> str:
    return f"fr-{report['report_id'][:12]}-{report['category']}"


def record_case(res: dict, stl: Path, job_dir: Path, suite) -> str:
    """<suite>/<id>/: item.json (kind field_report), the delivered STL, field_report.json."""
    iid = case_id(res['report'])
    d = Path(suite) / iid
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy(stl, d / 'delivered.stl')
    (d / 'field_report.json').write_text(json.dumps(res, indent=1, default=_plain))
    item = {'id': iid, 'kind': 'field_report', 'design': f"field report: {res['category_label']}",
            'report_id': res['report']['report_id'], 'category': res['report']['category'],
            'order': {'target_id_mm': (res['verify'].get('ring_id') or {}).get('data', {}).get('target_mm'),
                      'karat': res['report'].get('karat')},
            'expect': res['expect'], 'stl': 'delivered.stl', 'piece_kind': res.get('kind'),
            'status': 'field_report', 'meshes': [], 'strategies': [], 'attempts': 0,
            'failing_first': [res['expect']['check']], 'failing_final': [res['expect']['check']],
            'recorded_at': res['at']}
    (d / 'item.json').write_text(json.dumps(item, indent=1, default=_plain))
    return iid


def rerun_case(item: dict) -> dict:
    """regression.rerun_item for a field case: castability (and ring_id) again on the stored STL; `ok` once the
    engine reaches the expected level at the reported spot."""
    import castability as C
    import trimesh
    d = Path(item['_dir'])
    t0 = time.time()
    try:
        tm = trimesh.load(d / item.get('stl', 'delivered.stl'), force='mesh', process=True)
        kind = 'ring' if item.get('piece_kind') == 'ring' else None
        ring_status = None
        if item['expect']['check'] == 'ring_id':
            import verify as V
            vd = V.verify(d, report={'order': item.get('order') or {}, 'status': 'delivered'}, mesh=tm,
                          checks=('ring_id',), write=False)
            ring_status, rep = vd.checks[0].status, {}
        else:
            rep, _ = C.analyse(np.asarray(tm.triangles, np.float64), kind=kind, scale=1.0)
        lvl, ok = met(rep, item['expect'], ring_status)
        status, failing = ('caught' if ok else f'{lvl} (needs {item["expect"]["level"]})'), [] if ok else [
            f"{item['expect']['check']}: {lvl}, needs {item['expect']['level']}"]
    except Exception as e:  # a crash is an engine failure, recorded as such
        status, failing, ok = 'crashed', [f'{type(e).__name__}: {e}'[:300]], False
    return {'id': item['id'], 'design': item.get('design'), 'baseline': 'field_report', 'status': status,
            'outcome': 'ok' if ok else 'still_failing', 'failing': failing, 'attempts': 0, 'vision': 'none',
            'seconds': round(time.time() - t0, 1)}


# ---------------------------------------------------------------- the issue comment

CAUGHT_MD = {'missed': 'missed it', 'not_measured': 'did not measure the size',
             'file_in_tolerance': 'delivered a file inside the size gate'}


def comment_md(res: dict) -> str:
    r, cand, m = res['report'], res['candidate'], res['measured'] or {}
    lines = [f"**Field report: {res['category_label']}** `{r['report_id']}`"
             + (f" ({r.get('karat')})" if r.get('karat') else '') + '.', '',
             f"- Castability re-run on `{res['stl']}`: **{(res['castability']['verdict'] or '?').upper()}** "
             f"({', '.join(f'{k} {v}' for k, v in res['castability']['checks'].items())}).",
             f"- Checks for this category: {', '.join(f'{k} {v}' for k, v in res['checks_for_category'].items())}. "
             f"The engine **{CAUGHT_MD.get(res['caught']) or 'flagged it as ' + res['caught'].upper()}**."]
    if m.get('value_mm') is not None or m.get('value') is not None:
        loc = m.get('location') or {}
        lines.append(f"- Measured {m['feature']}: {m.get('value_mm', m.get('value'))}"
                     + (' mm' if 'value_mm' in m else '') + (f" at {loc.get('centre')}" if loc else '')
                     + f" (level {m.get('level')}).")
    if cand['kind'] == 'floor':
        g = cand['guard']
        worst = ', '.join(f"{f['file']} {f['value']}" for f in g['failing_files'][:5])
        lines.append(f"- **Rule candidate:** {cand['feature']} fail floor {cand['current_fail_mm']} → "
                     f"**{cand['proposed_fail_mm']} mm** (warn {cand['current_warn_mm']} → {cand['proposed_warn_mm']}).")
        lines.append(f"- Proven-file guard: **{g['fail']} of {g['files']}** designer files would FAIL"
                     + (f' ({worst})' if g['fail'] else '')
                     + ('. It may be applied in a PR with this proof.' if g['ok'] else '. **Rejected**: a floor that '
                        'fails a proven file is a wrong floor (founder rule #23); the case stays at WARN.'))
    elif cand['kind'] == 'limit':
        g = cand['guard']
        lines.append(f"- **Rule candidate:** {cand['feature']} "
                     + (f"limit {cand['current']} → **{cand['proposed']}**. " if cand.get('current') is not None
                        else f"(today WARN) FAILs from **{cand['proposed']}** (measured {cand['measured']}). ")
                     + f"Proven-file guard: **{g['fail']} of {g['files']}** designer files would FAIL"
                     + ('.' if g['ok'] else f" (e.g. {g['failing_files'][0]['file']} {g['failing_files'][0]['value']}): "
                        '**rejected**; the case stays at WARN.'))
    elif cand['kind'] == 'already_fails':
        lines.append(f"- The current floor already FAILS this ({cand.get('measured_mm', cand.get('measured'))}): "
                     'the file should never have been delivered. Check the job\'s castability step.')
    else:
        lines.append(f"- No floor candidate: {cand.get('note')}.")
    e = res['expect']
    lines.append(f"- {'Regression case `' + res['regression_item'] + '`' if 'regression_item' in res else 'Expected'}: "
                 f"{e['check']} {'must stay' if e['level'] == 'pass' else 'must reach'} "
                 f"**{e['level'].upper()}** on this file.")
    lines.append('\nNo floor is changed by this run; a candidate is applied only in a PR that carries the guard.')
    return '\n'.join(lines) + '\n'


def _plain(o):
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, Path):
        return str(o)
    return str(o)


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description='Factory casting reports → rule candidates + regression cases.')
    sub = ap.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('recheck', help="a customer's report, read from and answered to the web app")
    which = c.add_mutually_exclusive_group(required=True)
    which.add_argument('--issue', type=int)
    which.add_argument('--report-id')
    r = sub.add_parser('run', help='a report and a job folder of your own')
    r.add_argument('--report', required=True)
    r.add_argument('--job-dir', required=True)
    r.add_argument('--out', required=True)
    r.add_argument('--suite', help='write a regression case into this suite folder: it is published')
    g = sub.add_parser('guard')
    g.add_argument('--feature', required=True)
    g.add_argument('--floor', type=float, required=True)
    a = ap.parse_args(argv)
    if a.cmd == 'guard':
        print(json.dumps(proven_guard(a.feature, a.floor), indent=1))
        return 0
    if a.cmd == 'recheck':
        try:
            recheck(a.report_id or parse_issue(issue_body(a.issue)))
        except Exception as e:  # its text can hold something of the order, and this log is public
            contract.say('recheck_failed', error=contract.describe(e))
            return 1
        contract.say('recheck_stored')
        return 0
    res = run(validate(json.loads(Path(a.report).read_text())), a.job_dir, out=a.out, suite=a.suite)
    print(comment_md(res))
    return 0


if __name__ == '__main__':
    sys.exit(main())
