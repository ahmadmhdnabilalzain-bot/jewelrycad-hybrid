"""Complex designs, hidden sides: Tripo single-image vs multiview on figurative TRAINING pairs.

usage: uv run python tools/complex_multiview.py probe|generate|score
Ran in the retired workflow complex-multiview (git history), which extracts the 3 training pairs into data/multiview/ and
fetches earlier outputs from the release `complex-multiview` into multiview/ first.

Both routes get the same input: the Phase 0b winner, engine/preprocess.py output (<name>.input.png) with
enable_image_autofix, model v3.1, detailed geometry, no texture. Only the route differs:
- single:    image-to-model                                    (1 paid task)
- multiview: image-to-multiview → multiview-to-model (task_id)  (2 paid tasks)

Budget (hard, from analysis/multiview/request.json, defaults below): at most MAX_TASKS paid tasks and BUDGET
credits over all runs. Every paid step writes its task file before polling (tools/tripo_generate.py), so a
rerun resumes instead of paying again; designs whose GLB exists are skipped. Before each paid step:
  tasks so far (task files present) + 1 ≤ MAX_TASKS,
  spent + this step's cost ≤ BUDGET, and balance ≥ that cost, where
  spent = credits_consumed of this experiment's task files (a task file without it — unfinished or failed —
  counts at its estimate) and this step's cost = the observed credits_consumed of the same step type, else the
  estimate. The account is shared with other sessions, so balance deltas are logged (multiview/ledger.json)
  but not used as the spend.
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import tripo_generate as tg  # noqa: E402

DATA = ROOT / 'data' / 'multiview'
OUT = ROOT / 'multiview'
REQUEST = ROOT / 'analysis' / 'multiview' / 'request.json'
PAIRS = {  # name → (training photo, designer STL); all in release training-data-v1 / training_originals.zip
    'mermaid': ('03c2b934-d270-4dbc-a571-7c00d794006f.png', 'mermaid.stl'),  # goddess-of-the-sea.zip → .rar
    'panther': ('1.jpg', '03.stl'),
    'dragon': ('1 (1).jpg', 'dragon.stl'),
}
MODEL = 'v3.1-20260211'
AUTOFIX = True
MAX_TASKS, BUDGET = 8, 320.0
# planning estimates per paid step until a step of the same type has been observed (docs publish no price)
ESTIMATE = {'image-to-model': 40.0, 'image-to-multiview': 40.0, 'multiview-to-model': 60.0}
PLAN = ['mermaid:multiview', 'mermaid:single', 'panther:single', 'panther:multiview', 'dragon:single']
STEPS = {'single': ['image-to-model'], 'multiview': ['image-to-multiview', 'multiview-to-model']}


def request():
    r = json.loads(REQUEST.read_text()) if REQUEST.exists() else {}
    return {'plan': r.get('plan', PLAN), 'max_tasks': min(MAX_TASKS, r.get('max_tasks', MAX_TASKS)),
            'budget': min(BUDGET, float(r.get('budget', BUDGET)))}


def task_files():
    return sorted(OUT.glob('*.task.json'))  # <hid>.task.json and <hid>.mv.task.json: one per paid task


def step_of(path):
    n = path.name
    return 'image-to-multiview' if n.endswith('.mv.task.json') else \
        'multiview-to-model' if '-multiview.' in n else 'image-to-model'


def observed():
    """Observed credits per step type (max over finished tasks)."""
    seen = {}
    for p in task_files():
        c = json.loads(p.read_text()).get('credits_consumed')
        if c is not None:
            seen[step_of(p)] = max(seen.get(step_of(p), 0.0), float(c))
    return seen


def cost(step):
    return observed().get(step, ESTIMATE[step])


def ledger():
    p = OUT / 'ledger.json'
    return json.loads(p.read_text()) if p.exists() else {'events': []}


def save_ledger(lg):
    (OUT / 'ledger.json').write_text(json.dumps(lg, indent=1))


def remaining(plan):
    """Paid steps still to do for the plan, in order: [(hid, step)]."""
    todo = []
    for item in plan:
        name, route = item.split(':')
        hid = f'{name}-{route}'
        if (OUT / f'{hid}.glb').exists():
            continue
        for step in STEPS[route]:
            f = OUT / (f'{hid}.mv.task.json' if step == 'image-to-multiview' else f'{hid}.task.json')
            if not f.exists():
                todo.append((hid, step))
    return todo


def spent_so_far(lg=None, bal_now=None):
    """Credits of this experiment's paid tasks (unfinished or failed ones at their estimate)."""
    total = 0.0
    for p in task_files():
        c = json.loads(p.read_text()).get('credits_consumed')
        total += float(c) if c is not None else ESTIMATE[step_of(p)]
    return total


def check(req, base, hdr, lg, hid, step):
    """Raises SystemExit unless this paid step fits every limit. Records the step in the ledger."""
    bal = tg.balance(base, hdr)
    lg.setdefault('balance_start', bal)
    spent, c, n = spent_so_far(lg, bal), cost(step), len(task_files())
    msg = (f'{hid} {step}: balance {bal}, spent {spent:.2f} of {req["budget"]:.0f}, this step ≈ {c:.0f}, '
           f'paid tasks {n} of {req["max_tasks"]}')
    lg['events'].append({'hid': hid, 'step': step, 'balance_before': bal, 'spent_before': round(spent, 2),
                         'estimate': c, 'tasks_before': n})
    save_ledger(lg)
    if n + 1 > req['max_tasks'] or spent + c > req['budget'] or bal < c:
        lg['events'][-1]['stopped'] = True
        save_ledger(lg)
        raise SystemExit(f'stop: {msg}')
    print(msg)


def probe():
    req = request()
    hdr = {'Authorization': f'Bearer {tg.api_key()}'}
    base = tg.pick_base(hdr)
    bal = tg.balance(base, hdr)
    lg = ledger()
    todo = remaining(req['plan'])
    need = sum(cost(s) for _, s in todo)
    spent = spent_so_far(lg, bal)
    n = len(task_files())
    print(f'plan {req["plan"]}')
    print(f'remaining paid steps: {todo}')
    print(f'probe: balance {bal}, spent so far {spent:.2f}, remaining need ≈ {need:.0f}, '
          f'tasks {n} + {len(todo)} of {req["max_tasks"]}, budget {req["budget"]:.0f}')
    ok = bal >= need and spent + need <= req['budget'] and n + len(todo) <= req['max_tasks']
    print('OK' if ok else 'SHORT: the plan does not fit; generate stops at the first step that does not fit')
    return 0 if ok else 1


def generate():
    req = request()
    OUT.mkdir(parents=True, exist_ok=True)
    hdr = {'Authorization': f'Bearer {tg.api_key()}'}
    base = tg.pick_base(hdr)
    lg = ledger()
    for item in req['plan']:
        name, route = item.split(':')
        hid = f'{name}-{route}'
        if (OUT / f'{hid}.glb').exists():
            print(f'{hid}: exists, skipped')
            continue
        photo = tg.preprocess_photo(name, DATA / PAIRS[name][0], OUT)  # shared by both routes
        gen = tg.generate if route == 'single' else tg.generate_multiview
        gen(base, hid, photo, MODEL, hdr, OUT, AUTOFIX,
            before_paid=lambda step, hid=hid: check(req, base, hdr, lg, hid, step))
        bal = tg.balance(base, hdr)
        lg['events'].append({'hid': hid, 'done': True, 'balance_after': bal,
                             'spent_total': round(spent_so_far(lg, bal), 2)})
        save_ledger(lg)
    bal = tg.balance(base, hdr)
    lg['balance_end'] = bal
    save_ledger(lg)
    print(f'done: balance {bal}, spent {spent_so_far(lg, bal):.2f}, paid tasks {len(task_files())}')


def seconds(hid):
    s = 0
    for f in (OUT / f'{hid}.mv.task.json', OUT / f'{hid}.task.json'):
        if f.exists():
            s += json.loads(f.read_text()).get('seconds') or 0
    return s


def credits(hid):
    c = 0.0
    for f in (OUT / f'{hid}.mv.task.json', OUT / f'{hid}.task.json'):
        if f.exists():
            c += float(json.loads(f.read_text()).get('credits_consumed') or 0)
    return c


def score():
    import score_multiview as sm
    rows = []
    for name, (_, stl) in PAIRS.items():
        ref = OUT / f'{name}-single.glb'  # one photo direction per photo, found on the single-image mesh
        for route in ('single', 'multiview'):
            hid = f'{name}-{route}'
            glb = OUT / f'{hid}.glb'
            if not glb.exists():
                continue
            r = sm.score(glb, DATA / stl, OUT / f'{name}.input.png', view_from=ref if ref.exists() else None,
                         overlay=OUT / f'{hid}_overlay.png')
            r = {'id': hid, 'photo': name, 'route': route, 'credits': credits(hid), 'seconds': seconds(hid), **r}
            (OUT / f'{hid}.score.json').write_text(json.dumps(r, indent=1))
            print(json.dumps(r), flush=True)
            rows.append(r)
    head = ('| photo | route | chamfer mm | F@0.2 | F@0.5 | F@1.0 | hidden mean mm | hidden recall@0.5 | '
            'visible recall@0.5 | far-half recall@0.5 | credits | s |\n|' + '---|' * 12)
    lines = [head] + [
        f"| {r['photo']} | {r['route']} | {r['chamfer_mm']} | {r['f@0.2']} | {r['f@0.5']} | {r['f@1.0']} | "
        f"{r['hidden'].get('mean_mm')} | {r['hidden'].get('recall@0.5')} | {r['visible'].get('recall@0.5')} | "
        f"{r['far_half'].get('recall@0.5')} | {r['credits']:.0f} | {r['seconds']} |" for r in rows]
    table = '\n'.join(lines)
    (OUT / 'scores.md').write_text(table + '\n')
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as f:
            f.write(table + '\n')


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    OUT.mkdir(parents=True, exist_ok=True)
    if cmd == 'probe':
        sys.exit(probe())
    elif cmd == 'generate':
        generate()
    elif cmd == 'score':
        score()
    else:
        sys.exit(__doc__)
