"""Scoreboard v1 (ledger #66, R1): where the full-CAD engine stands against the launch gate, from the run folders.

One command reproduces every table of analysis/scoreboard/README.md:

    uv run python tools/scoreboard.py --run sb1

Inputs (all written by the run, nothing judged here; R2: no agent grades its own build):
  analysis/launch_gate/local/<run>/*.json       the shard bundles of `launch_gate_local.py run
                                                --no-render --cad-judge none` (part A, every design's result.json)
  jobs/launch_gate/<run>/                       the job folders (gitignored, in the session that ran them): when
                                                present, `collect` re-reads them into analysis/scoreboard/<run>/
                                                details.json (each attempt's intent templates, CAD failure, compare
                                                sheets, crash stack); otherwise the committed details.json is used
  analysis/scoreboard/<run>/measure/*.json      the designer-file comparison (analysis/designer_vs_ours/scripts/
                                                measure.py on the designer STL and on our CAD STL, training pairs)
  analysis/scoreboard/hybrid_run5.json          the hybrid (mesh path) engine, launch-gate run 5, for comparison (D2)

Outputs: analysis/scoreboard/scoreboard.json and the generated section of analysis/scoreboard/README.md (between
the `scoreboard:begin` / `scoreboard:end` markers).

Outcomes: delivered | pending_gpu (every check that ran passed; the render and the photo-vs-CAD design match are
pending: GPU renders come after Phase 0 step 0.2, the judge is the independent path) | escalated | crashed |
not_runnable. Only `delivered` passes the gate; pending_gpu is not a pass.

Missing builders: a design's missing pieces are every element of its CAD intent that no `cad.plan` builder covers
(read statically from the saved intent, so all of them, not only the first one the build stopped at), every element
of its photo reading that the intent dropped (a signet table, an engraving: `dropped_elements`), plus the CAD failure the run hit (a PlanGap, a CAD step error, no CAD path for the piece type, a crash). A design counts toward a
builder in the ranked list only when that builder is its LAST missing piece; the full counts are shown beside it.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import gate_rules as GR  # noqa: E402

OUT = ROOT / 'analysis' / 'scoreboard'
BUNDLES = ROOT / 'analysis' / 'launch_gate' / 'local'
JOBS = ROOT / 'jobs' / 'launch_gate'
README = OUT / 'README.md'
BEGIN, END = '<!-- scoreboard:begin (tools/scoreboard.py writes this section) -->', '<!-- scoreboard:end -->'

# the templates engine/cad/plan.py `build` turns into metal (its dispatch; a template outside it raises PlanGap)
BUILT_TEMPLATES = ('shank.', 'head.prong_4', 'head.prong_6', 'head.bezel', 'head.halo', 'head.cluster',
                   'ornament.rope', 'ornament.flower', 'head.figurative', 'ornament.butterfly', 'head.none_openwork',
                   'head.halo.gallery', 'head.cluster.gallery', 'ornament.milgrain')
CASCADE = ('design_match', 'castability', 'ring_id', 'weight', 'stone_seats', 'watertight', 'render_quality')
PENDING_CHECKS = ('design_match', 'render_quality')

# a missing piece -> the building block (knowledge/coverage/building_blocks.yaml) it belongs to, first match wins
BLOCK_RULES = [
    (r'pendant', 'piece.pendant'), (r'earring|ear_hook|ear hook', 'piece.earring_stud'),
    (r'bracelet|bangle', 'piece.bangle'), (r'necklace', 'piece.pendant'),
    (r'figurative|sculpt|organic', 'sculpted.organic'), (r'lattice', 'lattice.grid'),
    (r'filigree|scroll', 'filigree.scroll'), (r'openwork|pierc|motif outline', 'openwork.pierced'),
    (r'engrav|groove|letter', 'engraving.groove'), (r'textur', 'texture.surface'),
    (r'signet', 'head.signet'), (r'channel', 'head.channel'), (r'tension', 'head.tension'),
    (r'\bbar\b|head\.bar', 'head.bar'), (r'halo', 'head.halo'), (r'cluster', 'head.cluster'),
    (r'bezel|collet', 'head.bezel'), (r'prong|claw|_rail', 'head.prong'),
    (r'pav', 'pave.freeform'), (r'twist', 'shank.twisted'), (r'split|bypass|\.arm', 'shank.split'),
    (r'bail', 'finding.bail'), (r'jump', 'finding.jump_ring'), (r'post', 'finding.ear_post'),
    (r'hinge', 'link.hinge'), (r'clasp|chain|link', 'link.chain_clasp'), (r'shank|band', 'shank.classic'),
]


def block_of(piece: str, blocks: list[str]) -> str:
    """The building block a missing piece maps to; a design's own benchmark block when one matches."""
    s = piece.lower()
    for pat, b in BLOCK_RULES:
        if re.search(pat, s):
            fam = b.split('.')[0]
            own = [x for x in blocks if x == b] or [x for x in blocks if x.startswith(fam + '.')]
            return own[0] if own else b
    return 'cad.assembly'


# a technique family of the reading -> the intent templates that carry it; a family that is not here has no builder.
# setting.* and pave.* are stone settings: their carrier is the head and the seats, judged by verify.stone_seats.
TECHNIQUE_CARRIERS = {'relief': ('head.figurative', 'ornament.flower', 'ornament.butterfly'),
                      'openwork': ('head.none_openwork', 'shank.openwork'), 'milgrain': ('ornament.milgrain',),
                      'twisted_wire': ('ornament.rope', 'shank.twisted'), 'setting': ('head.', 'shank.'),
                      'pave': ('head.', 'shank.')}


def dropped_elements(spec: dict | None, templates: list[str]) -> list[str]:
    """What the photo reading saw and the intent does not carry at all. Without this a signet built as a plain band
    lists nothing as missing."""
    if not spec or not templates:
        return []
    out = []
    head = (spec.get('head') or {}).get('style')
    if head and not head.startswith('head.none'):
        family = head.split('_')[0]                       # head.signet_table -> head.signet
        if not any(t.startswith(family) for t in templates):
            out.append(f'dropped from the reading: {head}')
    for technique in spec.get('techniques') or []:
        carriers = TECHNIQUE_CARRIERS.get(technique.split('.')[0], ())
        if not any(t.startswith(carriers) for t in templates if carriers):
            out.append(f'dropped from the reading: {technique}')
    return out


def built(template: str) -> bool:
    return any(template == t or (t.endswith('.') and template.startswith(t)) for t in BUILT_TEMPLATES)


# -------------------------------------------------------------------------------------------------------------
# collect: the job folders -> details.json (small, committed)
# -------------------------------------------------------------------------------------------------------------
def crash_stack(log: Path) -> dict | None:
    """The native crash in a design's log (faulthandler): the fatal error and the innermost engine frame."""
    if not log.exists():
        return None
    t = log.read_text(errors='replace')
    m = re.search(r'Fatal Python error: ([^\n]+)', t)
    if not m:
        return None
    frames = re.findall(r'File "([^"]+)", line (\d+) in (\w+)', t[m.end():])
    eng = [f for f in frames if '/engine/' in f[0]]
    step = re.findall(r'\[job\] (\w+) \.\.\.', t[:m.start()])
    f = eng[0] if eng else (frames[0] if frames else None)
    return {'error': m.group(1).strip(), 'step': step[-1] if step else None,
            'where': f"{Path(f[0]).relative_to(ROOT) if str(f[0]).startswith(str(ROOT)) else f[0]}:{f[1]} {f[2]}"
            if f else None, 'stack': [f"{Path(x[0]).name}:{x[1]} {x[2]}" for x in frames[:6]]}


def collect(run: str, jobs: Path) -> dict:
    out = {}
    for d in sorted((jobs / 'out').glob('*')):
        atts = []
        for rep in sorted(d.glob('job/attempts/*/job_report.json')):
            a = rep.parent
            r = json.loads(rep.read_text())
            intent = a / 'cad' / 'intent.json'
            it = json.loads(intent.read_text()) if intent.exists() else None
            steps = {s['step']: s for s in r.get('steps', [])}
            cmp = [{'step': k, 'status': s.get('status'),
                    'sheet': str((a / s['report']['sheet']).relative_to(ROOT))
                    if isinstance(s.get('report'), dict) and s['report'].get('sheet') else None,
                    'judge': s['report'].get('judge') if isinstance(s.get('report'), dict) else None}
                   for k, s in steps.items() if k.startswith('compare_')]
            stl = sorted(a.glob('*.stl')) + sorted(a.glob('**/*.stl'))
            atts.append({
                'attempt': a.name, 'construction': r.get('construction'), 'status': r.get('status'),
                'error': r.get('error'), 'cad_escalation': r.get('cad_escalation'),
                'templates': [e['template'] for e in it['elements']] if it else None,
                'stones': len(it.get('stones') or []) if it else None,
                'failed_steps': [{'step': k, 'report': str(s.get('report'))[:300]} for k, s in steps.items()
                                 if s.get('status') == 'failed'],
                'compare': cmp, 'stl': str(stl[0].relative_to(ROOT)) if stl else None,
                'grams': (r.get('output') or {}).get('grams'), 'seconds': r.get('seconds')})
        out[d.name] = {'attempts': atts, 'crash': crash_stack(jobs / 'logs' / f'{d.name}.log')}
    path = OUT / run / 'details.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1, default=str))
    return out


# -------------------------------------------------------------------------------------------------------------
# one design's row
# -------------------------------------------------------------------------------------------------------------
def gap_of(esc: dict | None) -> str | None:
    """The CAD failure as one line: 'cad_build: PlanGap: no builder for X'."""
    if not esc:
        return None
    why = esc.get('why')
    why = why if isinstance(why, str) else json.dumps(why)[:200] if why else ''
    return f"{esc.get('step')}: {why}"[:240]


def missing_pieces(det: dict, spec: dict | None = None) -> list[str]:
    """Every missing piece of the design: unbuilt intent templates (all of them) + what the intent dropped from the
    reading + the CAD failure the run hit."""
    miss = []
    for a in det.get('attempts', []):
        for t in a.get('templates') or []:
            if not built(t) and f'builder: {t}' not in miss:
                miss.append(f'builder: {t}')
    miss += dropped_elements(spec, next((a['templates'] for a in det.get('attempts', []) if a.get('templates')), []))
    if det.get('crash'):
        c = det['crash']
        miss.append(f"crash: {c.get('where') or c.get('step')} ({c.get('error')})")
    for a in det.get('attempts', [])[:1]:  # the first attempt: the job as the engine runs it
        esc = a.get('cad_escalation')
        if not esc:
            continue
        why = esc.get('why') if isinstance(esc.get('why'), str) else json.dumps(esc.get('why'))
        m = re.search(r'no builder for ([\w.]+)', why or '')
        if m:
            k = f'builder: {m.group(1)}'
        elif 'no CAD path for' in (why or ''):
            k = f"CAD path: {why.split('no CAD path for a ', 1)[-1].strip()}"
        elif 'PlanGap' in (why or ''):
            k = 'PlanGap: ' + re.sub(r'\s+', ' ', why.split('PlanGap:', 1)[-1]).strip()[:120]
        else:
            k = f"{esc.get('step')}: {re.sub(r'\s+', ' ', why or '')[:120]}"
        if k not in miss:
            miss.append(k)
    return miss


def row(d: dict, res: dict | None, det: dict, hybrid: dict, measure: dict, spec: dict | None = None) -> dict:
    blocks = d['blocks']
    r = {'id': d['id'], 'piece': d['piece'], 'group': d['group'], 'desc': d.get('desc'), 'blocks': blocks}
    if res is None:
        res = {'outcome': 'not_runnable' if not d['runnable'] else 'crashed',
               'reason': d.get('reason') or 'no result in the bundles'}
    o = {'pass': 'delivered', 'render_pending': 'pending_gpu'}.get(res['outcome'], res['outcome'])
    failing = list(res.get('failing') or [])
    atts = det.get('attempts', [])
    first = atts[0] if atts else {}
    cad_fail = gap_of(first.get('cad_escalation'))
    if det.get('crash'):
        c = det['crash']
        check = f"crashed in {c.get('step')}: {c.get('error')}"
    elif o == 'pending_gpu':
        check = '—'
    elif 'job' in failing or cad_fail:
        check = f"job: CAD failed ({cad_fail})" if cad_fail else f"job: {first.get('error') or 'run_job failed'}"
    elif failing:
        check = ', '.join(f for f in failing if f not in PENDING_CHECKS) or ', '.join(failing)
    else:
        check = res.get('reason') or '—'
    miss = missing_pieces(det, spec) if o != 'delivered' else []
    sheets = [s for s in [det.get('sheet')] if s] or \
        [c['sheet'] for a in atts for c in a.get('compare', []) if c.get('sheet')]
    answered = [c for a in atts for c in a.get('compare', []) if c.get('status') == 'ok']
    cad_built = any(a.get('construction') == 'full_cad' for a in atts)
    if sheets:
        judge = f"judge pending ({len(sheets)} sheet{'s' if len(sheets) > 1 else ''})"
    elif cad_built:
        judge = 'judge pending (no sheet: compare skipped)'
    else:
        judge = 'nothing to judge (no CAD build)'
    r.update(outcome=o, failing=failing, failing_check=check, cad_failure=cad_fail,
             missing=miss, missing_blocks=[block_of(m, blocks) for m in miss],
             construction=sorted({a.get('construction') for a in atts if a.get('construction')}),
             attempts=res.get('attempts'), seconds=res.get('seconds'), sheets=sheets,
             session_answers=len(answered), judge=judge, render='pending GPU' if cad_built else '—',
             reason=res.get('reason'), hybrid_run5=hybrid.get(d['id']), measure=measure.get(d['id']))
    return r


# -------------------------------------------------------------------------------------------------------------
# the scoreboard
# -------------------------------------------------------------------------------------------------------------
def load_results(run: str) -> tuple[dict, list[dict], dict]:
    """(the worst result per design, the bundles, the one engine they ran on): the launch gate's own rules."""
    import launch_gate_local as L
    bs = L.load_bundles([BUNDLES / run])
    if any(not b.get('identity') for b in bs):
        raise SystemExit(f'run {run}: a bundle does not say which run and engine made it; run it again')
    engine, _ = L.merged_identity(bs, allow_mixed=False)
    return L.gather(bs, GR.AB_OUTCOMES)[0], bs, engine


def ranked(rows: list[dict]) -> list[dict]:
    """Missing builders by designs unblocked: `last` = designs whose ONLY missing piece it is; `full` = all."""
    full, last = Counter(), Counter()
    who, block = {}, {}
    for r in rows:
        for m, b in zip(r['missing'], r['missing_blocks']):
            full[m] += 1
            who.setdefault(m, []).append(r['id'])
            block.setdefault(m, Counter())[b] += 1
        if len(r['missing']) == 1:
            last[r['missing'][0]] += 1
    out = [{'missing': m, 'block': block[m].most_common(1)[0][0], 'unblocks_last': last[m], 'in_designs': full[m],
            'designs': who[m]} for m in full]
    return sorted(out, key=lambda x: (-x['unblocks_last'], -x['in_designs'], x['missing']))


def reading_of(d: dict) -> dict | None:
    import launch_gate as G
    if not d['source']:
        return None
    return G.readings_for(d['id'], d['source']['reading'])[d['id']]['spec']


def scoreboard(run: str, jobs: Path | None = None) -> dict:
    import launch_gate as G
    jobs = jobs or JOBS / run
    details = collect(run, jobs) if (jobs / 'out').exists() else \
        json.loads((OUT / run / 'details.json').read_text()) if (OUT / run / 'details.json').exists() else {}
    sj = OUT / run / 'sheets' / 'sheets.json'
    for k, v in (json.loads(sj.read_text()) if sj.exists() else {}).items():
        details.setdefault(k, {})['sheet'] = v.get('sheet')
    res, bs, engine = load_results(run)
    hyb = OUT / 'hybrid_run5.json'
    hybrid = json.loads(hyb.read_text())['designs'] if hyb.exists() else {}
    mfile = OUT / run / 'measure' / 'summary.json'
    measure = json.loads(mfile.read_text())['pairs'] if mfile.exists() else {}
    pl = G.plan()
    rows = [row(d, res.get(d['id']), details.get(d['id'], {}), hybrid, measure, reading_of(d))
            for d in pl['designs'] if d['part'] == 'A']
    tot = Counter(r['outcome'] for r in rows)
    meta = {'run': run, 'engine_sha': engine['engine_sha'], 'dirty': engine['dirty'],
            'options': [json.loads(o) for o in sorted({json.dumps(b['options'], sort_keys=True) for b in bs})],
            'limits': bs[0].get('limits'), 'host': bs[0].get('host'),
            'bundles': [b['_file'] for b in bs], 'tripo_calls': sum(b.get('tripo_calls', 0) for b in bs)}
    out = {'meta': meta, 'totals': {'designs': len(rows), **{k: tot.get(k, 0) for k in (
        'delivered', 'pending_gpu', 'escalated', 'crashed', 'not_runnable')},
        'other': sum(n for k, n in tot.items() if k not in (
            'delivered', 'pending_gpu', 'escalated', 'crashed', 'not_runnable')),
        'failures': len(rows) - tot.get('delivered', 0)},
        'hybrid_run5_totals': Counter(v['outcome'] for v in hybrid.values()) if hybrid else None,
        'missing_builders': ranked(rows), 'designs': rows}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'scoreboard.json').write_text(json.dumps(out, indent=1, default=str))
    write_readme(out)
    return out


# -------------------------------------------------------------------------------------------------------------
# markdown
# -------------------------------------------------------------------------------------------------------------
def esc(s) -> str:
    return str(s if s not in (None, '') else '—').replace('|', '\\|').replace('\n', ' ')


def tables(sb: dict) -> str:
    t, m = sb['totals'], sb['meta']
    L = [f"Run `{m['run']}`, engine `{m['engine_sha'][:9]}`"
         f"{' (dirty)' if m['dirty'] else ''}, options {json.dumps(m['options'])}; "
         f"Tripo calls {m['tripo_calls']}. Generated by `uv run python tools/scoreboard.py --run {m['run']}`.", '',
         '### Totals (part A, 49 designs)', '',
         '| Designs | Delivered | Pending GPU render + judge | Escalated | Crashed | Not runnable | Other '
         '(over time, bad delivery, stale, declined) | Failures |', '|---|---|---|---|---|---|---|---|',
         f"| {t['designs']} | {t['delivered']} | {t['pending_gpu']} | {t['escalated']} | {t['crashed']} | "
         f"{t['not_runnable']} | {t['other']} | **{t['failures']}** |", '']
    h = sb.get('hybrid_run5_totals')
    if h:
        L += [f"Hybrid engine (mesh path), launch-gate run 5 for comparison: "
              + ', '.join(f'{k} {v}' for k, v in sorted(h.items())) + '.', '']
    L += ['### Missing builders, ranked by designs each would unblock', '',
          'A design counts in **unblocks** only when this is its LAST missing piece; **in designs** is the full count.',
          '', '| # | Missing piece | Block | Unblocks (last piece) | In designs | Designs |', '|---|---|---|---|---|---|']
    for i, x in enumerate(sb['missing_builders'], 1):
        L.append(f"| {i} | {esc(x['missing'])} | `{x['block']}` | **{x['unblocks_last']}** | {x['in_designs']} | "
                 f"{', '.join(x['designs'])} |")
    L += ['', '### Per design', '',
          '| Design | Piece | Blocks | Outcome | Failing check | Missing builder(s) | Render | Judge (design match) | '
          'Hybrid run 5 |', '|---|---|---|---|---|---|---|---|---|']
    for r in sb['designs']:
        hy = r.get('hybrid_run5') or {}
        L.append(f"| {r['id']} | {r['piece']} | {' '.join(b for b in r['blocks'] if not b.startswith('piece.'))} | "
                 f"{r['outcome']} | {esc(r['failing_check'])} | "
                 f"{esc('; '.join(f'{a} (`{b}`)' for a, b in zip(r['missing'], r['missing_blocks'])))} | "
                 f"{r['render']} | {esc(r['judge'])} | {esc(hy.get('outcome'))}"
                 f"{' (inputs changed)' if hy.get('inputs_changed') else ''} |")
    ms = [r for r in sb['designs'] if r.get('measure')]
    if ms:
        L += ['', '### Designer-file comparison (training pairs, analysis/designer_vs_ours/scripts/measure.py)', '',
              '| Pair | Ours | Surface mm² ours / designer | Gauge p50 mm ours / designer | 18k g ours / designer | '
              'Watertight ours / designer | Castability ours / designer | Detail not worse |',
              '|---|---|---|---|---|---|---|---|']
        for r in ms:
            x = r['measure']
            L.append(f"| {r['id']} | {esc(x.get('ours_from'))} | {esc(x.get('area'))} | {esc(x.get('gauge_p50'))} | "
                     f"{esc(x.get('grams'))} | {esc(x.get('watertight'))} | {esc(x.get('castability'))} | "
                     f"{esc(x.get('not_worse'))} |")
    return '\n'.join(L) + '\n'


def write_readme(sb: dict):
    body = tables(sb)
    text = README.read_text() if README.exists() else f'# Scoreboard v1\n\n{BEGIN}\n{END}\n'
    if BEGIN not in text:
        text += f'\n{BEGIN}\n{END}\n'
    pre, rest = text.split(BEGIN, 1)
    post = rest.split(END, 1)[1] if END in rest else ''
    README.write_text(f'{pre}{BEGIN}\n{body}{END}{post}')


def best_cad_attempt(job_dir: Path) -> Path | None:
    """The attempt the scoreboard shows the judge: the one the job ended on (pending / delivered), else its closest
    one (best_attempt), else the first full-CAD attempt."""
    rep = json.loads((job_dir / 'job_report.json').read_text()) if (job_dir / 'job_report.json').exists() else {}
    order = [rep.get(k) for k in ('pending_attempt', 'delivered_attempt', 'best_attempt') if rep.get(k) is not None]
    cands = [job_dir / 'attempts' / f'{n:02d}' for n in order] + sorted((job_dir / 'attempts').glob('*'))
    for a in cands:
        f = a / 'job_report.json'
        if f.exists() and json.loads(f.read_text()).get('construction') == 'full_cad' and \
                (a / 'cad' / 'intent.json').exists():
            return a
    return None


def sheets(run: str, only: str = '', jobs: Path | None = None) -> dict:
    """The photo-vs-CAD compare sheet (engine/cad/compare.sheet, the job's own: hero/front/top preview renders
    beside the photo and its zooms) of every design's best full-CAD attempt, for the independent judge (R2). The
    build is re-made from the attempt's saved intent (cad.plan.build, seconds), so the stones are on the sheet; a
    design whose intent needs the sketch (head.figurative) is shown from its exported STL, metal only. Nothing is
    judged here. → analysis/scoreboard/<run>/sheets/<id>.jpg + sheets.json."""
    sys.path.insert(0, str(ROOT / 'engine'))
    import shutil
    import trimesh
    import render as R
    import job as J
    from cad import compare as C, plan as P
    jobs = jobs or JOBS / run
    dest = OUT / run / 'sheets'
    dest.mkdir(parents=True, exist_ok=True)
    index = json.loads((dest / 'sheets.json').read_text()) if (dest / 'sheets.json').exists() else {}
    want = [w for w in only.replace(',', ' ').split() if w]
    for d in sorted((jobs / 'out').glob('*')):
        if want and d.name not in want:
            continue
        a = best_cad_attempt(d / 'job')
        if a is None:
            index[d.name] = {'sheet': None, 'why': 'no full-CAD attempt'}
            continue
        rep = json.loads((a / 'job_report.json').read_text())
        colour = (rep.get('order') or {}).get('gold_colour') or 'yellow'
        karat = (rep.get('order') or {}).get('karat') or '18k'
        intent = json.loads((a / 'cad' / 'intent.json').read_text())
        try:
            asm, _ = P.build(intent, karat=int(str(karat).rstrip('k')))
            mesh, gems, how = P.to_mesh(asm), [s.to_export() for s in asm.stones()], 'intent rebuilt, with stones'
        except Exception as e:  # e.g. a figurative head needs the sketch: the delivered metal, no stones
            stl = next(iter(sorted(a.glob('*.stl'))), None)
            if stl is None:
                index[d.name] = {'sheet': None, 'why': f'no STL and the intent does not rebuild: {e}'[:200]}
                continue
            mesh, gems, how = trimesh.load(stl, force='mesh'), [], f'exported STL, metal only ({type(e).__name__})'
        photo = a / 'input' / 'preprocessed.png'
        photo = photo if photo.exists() else next(iter(sorted((a / 'input').glob('*'))))
        out = jobs / 'sheets' / d.name
        t0 = __import__('time').time()
        job = R.RenderJob(mesh, list(gems), R.metal_key(colour, karat), kind='ring', preset='preview',
                          views=list(J.COMPARE_VIEWS), name=f'{d.name}_compare', conventional=True)
        R.render(job, out, judge=False)
        sheet, sha = C.sheet(photo, [out / f'{v}.png' for v in J.COMPARE_VIEWS], out / 'sheet.jpg')
        shutil.copy(sheet, dest / f'{d.name}.jpg')
        index[d.name] = {'sheet': str((dest / f'{d.name}.jpg').relative_to(ROOT)), 'attempt': a.name, 'how': how,
                         'build_digest': C.build_digest(mesh, gems), 'stones': len(gems), 'sheet_sha256': sha,
                         'judge': 'pending (independent judge, R2)',
                         'seconds': round(__import__('time').time() - t0, 1)}
        (dest / 'sheets.json').write_text(json.dumps(index, indent=1))
        print(d.name, index[d.name], flush=True)
    (dest / 'sheets.json').write_text(json.dumps(index, indent=1))
    return index


MEASURE = ROOT / 'analysis' / 'designer_vs_ours' / 'scripts' / 'measure.py'
DESIGNER = ROOT / 'data' / 'launch_gate' / 'designer'


def training_pairs() -> dict:
    """Part C's runnable TRAINING pairs (a cached mesh and a designer STL in training_originals.zip). The blind
    holdouts H1-H7 are never in it: their designer files (holdout_targets) are never opened."""
    import yaml
    pairs = yaml.safe_load((ROOT / 'analysis' / 'launch_gate' / 'part_c' / 'pairs.yaml').read_text())['pairs']
    return {k: v for k, v in pairs.items() if v.get('mesh') and not k.startswith('H')}


def _m(path: Path, out: Path, kind: str, designer: Path | None = None) -> dict:
    import subprocess
    import trimesh
    sha = GR.file_sha256(path)
    old = json.loads(out.read_text()) if out.exists() else {}
    if old.get('seconds') is not None and old.get('stl_sha256') == sha:
        return old
    out.unlink(missing_ok=True)  # numbers of another file must not survive a failed measurement
    ext = float(max(trimesh.load(path, force='mesh', process=False).extents))
    scale = ['--scale', '10'] if ext < 8 else []  # a file in cm (analysis/units/report.md: max extent < 8 mm)
    cmd = [sys.executable, str(MEASURE), str(path), str(out), '--kind', kind] + scale + \
        (['--designer', str(designer)] if designer else [])
    done = subprocess.run(cmd, check=False, cwd=ROOT)
    if done.returncode or not out.exists():
        return {'error': f'measure.py exited {done.returncode} on {path.name}'}
    res = json.loads(out.read_text()) | {'stl_sha256': sha}
    GR.write_json(out, res)
    return res


def measure(run: str, only: str = '', jobs: Path | None = None) -> dict:
    """The designer-file comparison (agent 15's analysis/designer_vs_ours/scripts/measure.py, the same calls on
    both sides) for every runnable training pair: the designer STL, and our best full-CAD attempt's exported STL
    when the CAD path built one. → analysis/scoreboard/<run>/measure/{d,o}_<id>.json + summary.json."""
    jobs = jobs or JOBS / run
    dest = OUT / run / 'measure'
    dest.mkdir(parents=True, exist_ok=True)
    want = [w for w in only.replace(',', ' ').split() if w]
    summ = json.loads((dest / 'summary.json').read_text())['pairs'] if (dest / 'summary.json').exists() else {}
    for pid, p in training_pairs().items():
        if want and pid not in want:
            continue
        kind = 'ring' if p['piece'].startswith('ring') else 'pendant'
        stl = DESIGNER / f'{pid}.stl'
        d = _m(stl, dest / f'd_{pid}.json', kind) if stl.exists() else {'error': 'designer STL not fetched'}
        a = best_cad_attempt(jobs / 'out' / pid / 'job') if (jobs / 'out' / pid).exists() else None
        ours = next(iter(sorted(a.glob('*.stl'))), None) if a else None
        o = _m(ours, dest / f'o_{pid}.json', kind, dest / f'd_{pid}.json') if ours else None
        summ[pid] = summary(d, o, a.name if a else None)
        (dest / 'summary.json').write_text(json.dumps({'pairs': summ}, indent=1))
        print(pid, summ[pid], flush=True)
    (dest / 'summary.json').write_text(json.dumps({'pairs': summ}, indent=1))
    return summ


def _nw(x) -> str | None:
    if not isinstance(x, dict):
        return None
    return 'yes' if x.get('pass') else 'no: ' + ', '.join(sorted(x.get('worse') or {}))


def summary(d: dict, o: dict | None, attempt: str | None) -> dict:
    """The comparison's headline fields (analysis/designer_vs_ours tables), 'ours / designer'."""
    def f(x, *path, nd=2):
        for k in path:
            x = (x or {}).get(k) if isinstance(x, dict) else None
        return round(x, nd) if isinstance(x, (int, float)) and not isinstance(x, bool) else x

    def pair(*path, nd=2):
        return f"{f(o, *path, nd=nd) if o else '—'} / {f(d, *path, nd=nd)}"
    gp = lambda m: (((m or {}).get('thickness_mm') or {}).get('area_weighted_p10_p50_p90') or [None] * 3)  # noqa: E731
    g18 = lambda m: next(iter((((m or {}).get('weight') or {}).get('grams_18k') or {}).values()), None)  # noqa: E731
    return {'ours_from': f'attempt {attempt}' if o else 'no CAD build', 'triangles': pair('triangles', nd=0),
            'area': pair('detail', 'area_mm2', nd=0), 'gauge_p50': f"{gp(o)[1] if o else '—'} / {gp(d)[1]}",
            'gauge_p10_p50_p90': {'ours': gp(o) if o else None, 'designer': gp(d)},
            'grams': f"{g18(o) if o else '—'} / {g18(d)}",
            'watertight': pair('watertight_trimesh'), 'castability': pair('castability', 'verdict'),
            'printer_ready': pair('detail', 'printer_ready', 'pass'),
            'turn_p95': pair('detail', 'turn_surface_deg'), 'chord_um': pair('detail', 'chord_um'),
            'resolvable_mm': pair('detail', 'resolvable_mm'), 'quality_gate': pair('quality_gate', 'verdict'),
            'not_worse': _nw(((o or {}).get('detail') or {}).get('not_worse_than_designer')),
            'error': d.get('error') or (o or {}).get('error')}


def hybrid_from(results_dir: Path, old_sources: Path, run_id: str = '39500670191') -> dict:
    """analysis/scoreboard/hybrid_run5.json from launch-gate run 5's per-design results (release `launch-gate`,
    result-<run>-<id>.json) and analysis/launch_gate/sources.yaml as it was at run 5's engine: a design whose cached
    inputs (mesh, photo, reading, recorded judgment) changed since, or that had none then, is flagged."""
    import yaml
    import launch_gate as G
    old = yaml.safe_load(old_sources.read_text())['sources']
    new = yaml.safe_load(G.SOURCES.read_text())['sources']
    out = {}
    for d in G.plan()['designs']:
        if d['part'] != 'A':
            continue
        f = results_dir / f"result-{run_id}-{d['id']}.json"
        r = json.loads(f.read_text()) if f.exists() else None
        o = old.get(d['id'])
        changed = sorted(k for k in set(o or {}) | set(new.get(d['id']) or {})
                         if (o or {}).get(k) != (new.get(d['id']) or {}).get(k)) if o else None
        out[d['id']] = {'outcome': {'pass': 'delivered'}.get(r['outcome'], r['outcome']) if r else 'not_runnable',
                        'failing': r.get('failing') if r else [], 'attempts': r.get('attempts') if r else None,
                        'seconds': r.get('seconds') if r else None,
                        'inputs_changed': changed if changed else (None if o else 'no cached input at run 5')}
    res = {'run': run_id, 'engine_sha': '8c96046', 'source': 'release launch-gate, result-<run>-<id>.json',
           'note': 'mesh path (hybrid), recorded judge, catalogue renders on the 16-core workflow runner',
           'designs': out}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'hybrid_run5.json').write_text(json.dumps(res, indent=1))
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--run', required=True)
    ap.add_argument('--hybrid-from', help='rebuild hybrid_run5.json from this folder of run-5 result-*.json files')
    ap.add_argument('--hybrid-sources', help='sources.yaml as it was at run 5 (with --hybrid-from)')
    ap.add_argument('--jobs', help='the run\'s job folders (default jobs/launch_gate/<run>)')
    ap.add_argument('--sheets', action='store_true', help='render the compare sheets for the judge first (Blender)')
    ap.add_argument('--measure', action='store_true',
                    help='measure the training pairs first (designer STL vs our CAD STL, measure.py)')
    ap.add_argument('--only', default='', help='with --sheets / --measure: these designs only')
    a = ap.parse_args(argv)
    if a.sheets:
        sheets(a.run, a.only, Path(a.jobs) if a.jobs else None)
    if a.measure:
        measure(a.run, a.only, Path(a.jobs) if a.jobs else None)
    if a.hybrid_from:
        hybrid_from(Path(a.hybrid_from), Path(a.hybrid_sources))
    sb = scoreboard(a.run, Path(a.jobs) if a.jobs else None)
    print(tables(sb))
    return 0


if __name__ == '__main__':
    sys.exit(main())
