"""LAUNCH GATE part C (founder ledger #54, issue #196, analysis/LAUNCH_GATE.md §5): the engine must be at least as
good as the designer, at high-jewelry house level, on every axis.

For every photo whose designer STL we have (29 training pairs; the 7 spent holdouts H1-H7, whose designer files are read
only by the workflow's c_score job), the engine's job output from the photo (cached Tripo mesh, 0 credits) is measured
against the designer file, both rendered the same way and both measured the same way:

    axis                   metric (engine vs designer)                                         not worse when
    fidelity               vision rubric vs the photo (judge.py weighted 0-4), recorded         eng >= des - 0.25
    surface                finish_metrics surface_noise_um, edge_crispness                      noise <= des*1.25+1 µm; crisp >= des-0.05
    stone_setting          seats found / stones read, seat Ø and depth CV                       cov >= des-0.10; cv <= des+0.05
    castability            castability verdict PASS 2 / WARN 1 / FAIL 0                         eng >= des
    weight                 18k grams, rings normalised to the order's ID; no thickness FAIL      eng <= des*1.10
    wearability            ID exact (engine order), sharp convex edges on the surface           ID ±0.05; sharp <= des+0.01
    render                 render judge (recorded rubric mean 1-5; metrics verdict otherwise)   eng >= des - 0.25
    house_finish           symmetry error (when the designer is symmetric), bead/prong size     sym <= des+0.05 mm;
                           and spacing CV, seat depth CV; and the absolute house bar             cv <= des+0.05; house PASS
    detail                 detail_metrics (ledger #57, issue #280): faces/mm², chord error,      detail_metrics.not_worse
                           detail edge and smallest resolvable feature of the delivered STL     (its SLACK per metric)

plus a blind A/B judge (engine/ab_judge.py): both pieces unlabelled and in random order; the judge picks the better
piece for a factory and for a buyer and the better finish. And a house check: our render against public catalogue
shots of high-jewelry gold pieces (analysis/launch_gate/part_c/house_reference.yaml; a quality reference only).

Part C passes only when every pair ran (not_runnable is a FAILURE, never a skip), no axis is worse beyond its
tolerance on any pair, every engine output is at the house bar, the judge prefers the designer on <= 50 % of the
pairs (factory and buyer), and the house check says indistinguishable.

usage (tools/launch_gate.py c-* subcommands, .github/workflows/launch-gate.yml part C jobs):
    launch_gate.py c-plan    --out gate/c_plan.json
    launch_gate.py c-fetch   --id rg154 --dir gate/c_in/rg154                    # cached mesh + photo
    launch_gate.py c-designer --dir gate/designer                               # training designer STLs
    launch_gate.py c-run     --id rg154 --dir gate/c_in/rg154 --designer gate/designer --out gate/c_out/rg154
    launch_gate.py c-score   --id H1 --engine gate/c_out/H1 --designer-stl T.stl --out ...  # the c_score job only
    launch_gate.py c-report  --plan gate/c_plan.json --results gate/c_out --out gate/c_report
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'tools'))
import gate_rules as GR  # noqa: E402
from gate_rules import Outcome  # noqa: E402

PART_C = ROOT / 'analysis' / 'launch_gate' / 'part_c'
PAIRS = PART_C / 'pairs.yaml'
JUDGMENTS = PART_C / 'judgments.json'              # fidelity: judge.py rubric, keys "<id>:engine" / "<id>:designer"
RENDER_JUDGMENTS = PART_C / 'render_judgments.json'  # render_judge rubric, same keys
AB_JUDGMENTS = PART_C / 'ab_judgments.json'        # {"ab": {id: ...}, "house": {id: ...}}
HOUSE_REFERENCE = PART_C / 'house_reference.yaml'
READINGS = ROOT / 'analysis' / 'understanding' / 'readings.json'
RING_SIZE, KARAT, WEIGHT = {'us': 7}, 18, 'recommended'   # the benchmark order (part A)
MAX_ATTEMPTS = 3
JOB_FILES = ('result.json', 'job')  # what marks a folder as the output of an earlier `run`
FIDELITY_VIEWS = 4                  # the views the fidelity judge sees next to the photo
MAX_DESIGNER_PREFERRED = 0.50

TOL = {
    'fidelity': 0.25,            # rubric weighted 0-4
    'noise_ratio': 1.25, 'noise_abs_um': 1.0,
    'crispness': 0.05,
    'seat_coverage': 0.10,
    'cv': 0.05,
    'weight_ratio': 1.10,
    'id_mm': 0.05,
    'sharp': 0.01,
    'render': 0.25,              # render rubric mean 1-5
    'symmetry_mm': 0.05,
    'symmetric_score': 0.90,     # the designer file counts as symmetric at this mirror score (share within tol)
}
CAST_RANK = {'pass': 2, 'warn': 1, 'fail': 0}


class NotRunnable(Exception):
    """No cached mesh, photo or designer file for the pair: a FAILURE of the gate, never a skip."""


# ---------------------------------------------------------------------------------------------------------
# The pairs
# ---------------------------------------------------------------------------------------------------------

def _yaml(p):
    return yaml.safe_load(Path(p).read_text())


def _norm(name: str) -> str:
    return name.split('__')[-1].replace('_', ' ').lower()


def pair_of_file(name: str) -> str | None:
    """The training pair a designer STL file name belongs to (None for any other file)."""
    want = _norm(name)
    for pid, row in _yaml(PAIRS)['pairs'].items():
        names = row['stl'] if isinstance(row['stl'], list) else [row['stl']]
        if want in {_norm(n) for n in names}:
            return pid
    return None


def plan() -> dict:
    d = _yaml(PAIRS)
    rows = []
    for pid, r in d['pairs'].items():
        rows.append({'id': pid, 'kind': 'training', 'piece': r['piece'], 'stl': r['stl'], 'source': r['mesh'],
                     'runnable': r['mesh'] is not None,
                     'reason': None if r['mesh'] else 'no cached Tripo mesh of this photo (never generated)'})
    for pid, r in d['holdouts'].items():
        rows.append({'id': pid, 'kind': 'holdout', 'piece': r['piece'], 'stl': None, 'source': r['mesh'],
                     'runnable': r['mesh'] is not None, 'reason': None if r['mesh'] else 'no cached Tripo mesh'})
    return {'pairs': rows, 'tolerances': TOL,
            'incomplete': GR.set_problems('training pairs', list(d['pairs']), GR.TRAINING_PAIR_IDS)
            + GR.set_problems('holdout pairs', list(d['holdouts']), GR.HOLDOUT_IDS)}


def restrict(pl: dict, only: list[str]) -> dict:
    """The plan of a partial run: the pairs among `only`. It can never pass."""
    if not only:
        return pl
    return pl | {'pairs': [r for r in pl['pairs'] if r['id'] in only],
                 'incomplete': [*pl['incomplete'], f'a partial run: only {", ".join(only)}']}


def _gh_download(release: str, pattern: str, dest: Path):
    if 'target' in pattern.lower():
        raise SystemExit(f'{pattern}: part C never downloads holdout targets outside the workflow\'s c_score job')
    subprocess.run(['gh', 'release', 'download', release, '-p', pattern, '-D', str(dest), '--clobber'], check=True)


def fetch(pair_id: str, dest: Path) -> list[Path]:
    """The cached mesh and its uploaded photo (gh CLI, GH_TOKEN). Targets are refused."""
    row = next((r for r in plan()['pairs'] if r['id'] == pair_id), None)
    if row is None or not row['runnable']:
        raise SystemExit(f'{pair_id}: not runnable')
    dest.mkdir(parents=True, exist_ok=True)
    s = row['source']
    for n in (s['glb'], s['photo']):
        _gh_download(s['release'], n, dest)
    wrong = GR.input_problem(s, dest)
    if wrong:
        raise SystemExit(f'{pair_id}: {wrong}')
    return [dest / s['glb'], dest / s['photo']]


def designer_stls(extracted: Path, dest: Path) -> dict:
    """Copy every training pair's designer STL found under `extracted` (training_originals.zip with its nested
    zips and rars extracted) to dest/<pair>.stl; r46's two cast parts are joined into one file."""
    import trimesh
    dest.mkdir(parents=True, exist_ok=True)
    found = {}
    files = [p for p in extracted.rglob('*') if p.suffix.lower() == '.stl']
    for pid, r in _yaml(PAIRS)['pairs'].items():
        names = r['stl'] if isinstance(r['stl'], list) else [r['stl']]
        hits = []
        for n in names:
            m = [p for p in files if _norm(p.name) == _norm(n)]
            if pid == 'sunflower':  # '1.stl' also names files inside other vendor zips: the 2.38 M-face original
                m = sorted(m, key=lambda p: -p.stat().st_size)[:1]
            if m:
                hits.append(m[0])
        if len(hits) != len(names):
            continue
        out = dest / f'{pid}.stl'
        if len(hits) == 1:
            shutil.copy(hits[0], out)
        else:
            trimesh.util.concatenate([trimesh.load(h, force='mesh') for h in hits]).export(out)
        found[pid] = out.name
    (dest / 'designer.json').write_text(json.dumps(found, indent=1))
    return found


def extract_training(zip_path: Path, ex: Path) -> Path:
    """training_originals.zip → ex/originals, its nested vendor zips → ex/extracted/<zip>, rars unpacked in place.
    unzip exits 1-2 on this archive's non-UTF-8 member names (a warning: every file is extracted), so its exit code
    is not trusted; an archive that yields no STL at all is the error."""
    (ex / 'extracted').mkdir(parents=True, exist_ok=True)  # unzip -d makes one level, never the parents
    subprocess.run(['unzip', '-q', '-o', str(zip_path), '-d', str(ex / 'originals')], check=False)
    for z in sorted((ex / 'originals').glob('*.zip')):
        subprocess.run(['unzip', '-q', '-o', str(z), '-d', str(ex / 'extracted' / z.stem)], check=False)
    for rar in (ex / 'extracted').rglob('*.rar'):
        subprocess.run(['unar', '-q', '-f', '-o', str(rar.parent), str(rar)], check=False)
    if not any(p.suffix.lower() == '.stl' for p in ex.rglob('*')):
        raise RuntimeError(f'{zip_path.name}: nothing extracted')
    return ex


def fetch_designer(dest: Path) -> dict:
    """Download training-data-v1/training_originals.zip, extract it (nested zips, rars) and keep the pair STLs."""
    work = dest / '_work'
    work.mkdir(parents=True, exist_ok=True)
    _gh_download('training-data-v1', 'training_originals.zip', work)
    _gh_download('training-data-v1', 'training.sha256', work)
    subprocess.run(['bash', '-c', 'grep training_originals training.sha256 | sha256sum -c -'],
                   cwd=work, check=True)
    ex = extract_training(work / 'training_originals.zip', work / 'x')
    found = designer_stls(ex, dest)
    shutil.rmtree(work, ignore_errors=True)
    return found


# ---------------------------------------------------------------------------------------------------------
# Measuring one piece
# ---------------------------------------------------------------------------------------------------------

def reading(pair_id: str) -> dict:
    r = json.loads(READINGS.read_text())['readings'][pair_id]
    return r.get('spec', r)


def stones_read(spec: dict) -> int:
    """Stones the photo reading counts that sit in a seat (every setting family holds its stone in a seat)."""
    return int(sum(int(s.get('count') or 0) for s in spec.get('stones') or []))


def is_ring(spec: dict) -> bool:
    return (spec.get('piece') or {}).get('category') == 'ring'


def ring_id(mesh) -> float | None:
    try:
        import shank
        return float(shank.measure_id(mesh))
    except Exception:
        return None


def grams_18k(mesh, volume_mm3: float | None = None) -> float | None:
    import weight
    v = volume_mm3 if volume_mm3 is not None else (float(abs(mesh.volume)) if mesh.is_volume else None)
    return round(weight.weight_g(v, '18k'), 3) if v else None


def measure_piece(mesh, spec: dict, stl_path: Path | None = None, castability: bool = True) -> dict:
    """Every per-axis number of one piece (engine output or designer file), the same way for both."""
    import finish_metrics as F
    t0 = time.time()
    out = {'finish': F.measure(mesh, ring=False)}
    n_read = stones_read(spec)
    seats = out['finish'].get('seat_count') or 0
    out['stones_read'] = n_read
    out['seat_coverage'] = round(min(1.0, seats / n_read), 3) if n_read else None
    out['volume_mm3'] = round(float(abs(mesh.volume)), 3) if mesh.is_volume else None
    out['grams_18k'] = grams_18k(mesh, out['volume_mm3'])
    if is_ring(spec):
        out['id_mm'] = ring_id(mesh)
    if castability:
        import castability as C
        try:
            src = str(stl_path) if stl_path else np.asarray(mesh.triangles, np.float64)
            rep, _ = C.analyse(src, kind='ring' if is_ring(spec) else 'pendant', scale=1.0 if stl_path is None else None)
            out['castability'] = {'verdict': rep.get('verdict'),
                                  'checks': {k: v.get('verdict') for k, v in (rep.get('checks') or {}).items()},
                                  'reason': rep.get('reason')}
            # the union volume of the closed solid: a designer file of several shells (stones, parts) still weighs
            cv = ((rep.get('checks') or {}).get('weight') or {}).get('volume_mm3')
            if cv:
                out['volume_mm3'], out['grams_18k'] = cv, grams_18k(mesh, cv)
        except Exception as e:
            out['castability'] = {'verdict': 'fail', 'error': f'{type(e).__name__}: {e}'[:300]}
    out['house'] = F.house_level(out['finish'], castability=(out.get('castability') or {}).get('verdict'))
    import detail_metrics as DM
    out['detail'] = DM.measure(mesh)
    out['seconds'] = round(time.time() - t0, 1)
    return out


def normalised_grams(m: dict, target_id: float | None) -> float | None:
    """18k grams; a ring at another size is scaled by its mid-band circumference ratio (band ~1.6 mm thick), so a
    designer ring made at US 5 or 9 is compared with the engine's US 7 at the same size."""
    g = m.get('grams_18k')
    if g is None or not target_id or not m.get('id_mm'):
        return g
    return round(g * (target_id + 1.6) / (m['id_mm'] + 1.6), 3)


# ---------------------------------------------------------------------------------------------------------
# Rendering and sheets
# ---------------------------------------------------------------------------------------------------------

def render_piece(mesh, gems, out: Path, name: str) -> dict:
    """Blender (render.render_job, karat gold, the same preset for both pieces); without Blender, judge.render_mesh
    point-splat views (labelled as such: the render axis then cannot certify catalogue)."""
    import render as R
    out.mkdir(parents=True, exist_ok=True)
    if R.find_blender() is not None:
        files = R.render_job(mesh, gems, out, metal='yellow', karat='18k', name=name)
        rep = json.loads((out / 'render_report.json').read_text())  # the two-option summary (#302, #346)
        views = []
        for opt in rep.get('options') or {}:
            orep = json.loads((out / opt / 'render_report.json').read_text())
            views += [{'option': opt, **{k: v.get(k) for k in ('view', 'png', 'verdict')}} for v in orep.get('views', [])]
        return {'renderer': 'blender', 'files': [str(Path(f).relative_to(out)) for f in files], 'views': views,
                'gate': {opt: o.get('gate') for opt, o in (rep.get('options') or {}).items()}}
    import judge as J
    from PIL import Image
    views = {'hero': (35, 25, 0), 'front': (0, 0, 0), 'side': (90, 0, 0), 'top': (0, 89, 0)}
    files = []
    for v, im in zip(views, J.render_mesh(mesh, list(views.values()), size=768, n_points=800_000, metal='yellow')):
        Image.fromarray(im).save(out / f'{v}.png')
        files.append(f'{v}.png')
    return {'renderer': 'judge.render_mesh (no Blender)', 'files': files, 'views': [], 'gate': None}


def bound_judgment(path: Path, section: str, key: str, inputs_sha256: list[str]) -> tuple[dict | None, str]:
    """(the recorded judgment of `key`, '') only when it was made on exactly these images, else (None, why). A
    judgment of an earlier build says nothing about this one."""
    rec = json.loads(path.read_text()).get(section, {}).get(key) if path.exists() else None
    if rec is None:
        return None, 'no recorded judgment'
    if not inputs_sha256 or rec.get('inputs_sha256') != inputs_sha256:
        return None, 'the recorded judgment is of other images, not of this output'
    return rec, ''


def judge_render_files(out: Path, files: list, key: str) -> dict:
    """render_judge's metrics on every view, with the recorded rubric when one was made on this hero view."""
    import render_judge as RJ
    from PIL import Image
    sha = [GR.file_sha256(out / f) for f in files]
    rec, _ = bound_judgment(RENDER_JUDGMENTS, 'judgments', key, sha[:1])
    vision = RJ.parse_render_judgment(rec, rec.get('judge', 'recorded')) if rec else None
    vs = []
    for i, f in enumerate(files):
        v = RJ.judge_render(Image.open(out / f).convert('RGB'), vision if i == 0 else None)
        vs.append({'file': f, 'verdict': v.verdict, 'reasons': v.reasons[:5],
                   'object_noise': (v.signals.get('precheck', {}).get('values') or {}).get('object_noise')})
    return {'views': vs, 'hero_verdict': vs[0]['verdict'] if vs else None, 'views_sha256': sha,
            **_render_vision(vision)}


def _render_vision(vision) -> dict:
    import render_judge as RJ
    return {'vision_mean': round(vision.mean, 3) if vision else None,
            'vision_verdict': RJ.render_rubric_verdict(vision) if vision else None,
            'judge': vision.provider if vision else None}


def fidelity_sheet(photo: Path, render_dir: Path, files: list, out: Path) -> Path:
    """Photo first, then up to 4 views: what the vision judge reads for design fidelity."""
    import render as R
    out.parent.mkdir(parents=True, exist_ok=True)
    cells = [photo] + [render_dir / f for f in files[:4]]
    return R.contact_sheet(cells, out, cols=5, cell=512, labels=['photo'] + [Path(f).stem for f in files[:4]])


# ---------------------------------------------------------------------------------------------------------
# The engine side
# ---------------------------------------------------------------------------------------------------------

def engine_output(job_dir: Path) -> tuple[Path | None, dict]:
    """The delivered files, or (escalated job) the closest attempt that exported an STL."""
    import verify as V
    rep = json.loads((job_dir / 'job_report.json').read_text()) if (job_dir / 'job_report.json').exists() else {}
    cands = [job_dir / 'delivery'] + [job_dir / 'attempts' / f"{a['attempt']:02d}" for a in sorted(
        rep.get('attempts', []), key=lambda a: (len((a.get('verify') or {}).get('failing') or ['x'] * 99),
                                                a.get('attempt', 0)))]
    for d in cands:
        if not d.is_dir():
            continue
        try:
            return V.JobView(d).stl_path(), {'dir': str(d.relative_to(job_dir)), 'status': rep.get('status')}
        except Exception:
            continue
    return None, {'status': rep.get('status')}


def engine_gems(stl: Path):
    """The job's gems from its 3DM (render.load_3dm), [] when none."""
    import render as R
    for p in sorted(stl.parent.glob('*.3dm')):
        try:
            return R.load_3dm(p)[1]
        except Exception:
            continue
    return []


def run_engine(pair_id: str, src: Path, out: Path, vision_mode: str = 'recorded', job_kwargs: dict | None = None,
               reading_mode: str = 'recorded', new_attempt_seconds: float = GR.NEW_ATTEMPT_SECONDS) -> dict:
    """The guarded customer job on the cached mesh (0 Tripo calls), base ladder only (part A runs the escalation).
    job_kwargs go to run_job (e.g. {'cad': True}, #334)."""
    import launch_gate as G
    import retry
    row = next(r for r in plan()['pairs'] if r['id'] == pair_id)
    s = row['source']
    glb, photo = src / s['glb'], src / s['photo']
    reader = G.photo_reader(pair_id, {'reading': 'understanding'}, photo, reading_mode)
    vision = None
    if vision_mode == 'anthropic':
        import judge
        vision = judge.AnthropicVisionProvider()
    stone = G.pick_stone(reader.read(None, key=pair_id))
    rep = retry.guarded_job(photo, RING_SIZE, KARAT, WEIGHT, stone, out / 'job', glb=glb, vision=vision,
                            vision_key=pair_id, max_tripo_calls=0, escalation_tripo_calls=0, escalate=False,
                            max_attempts=MAX_ATTEMPTS, max_seconds=new_attempt_seconds, record_regression=False,
                            spec_key=pair_id, understand_provider=reader, design=pair_id, **(job_kwargs or {}))
    return {'status': rep.get('status'), 'stone_type': stone, 'failing': rep.get('failing', []),
            'attempts': len(rep.get('attempts', []))}


def measure_engine(pair_id: str, out: Path, photo: Path | None) -> dict:
    import trimesh
    spec = reading(pair_id)
    stl, where = engine_output(out / 'job')
    if stl is None:
        return {'outcome': Outcome.NO_OUTPUT, 'where': where}
    mesh = trimesh.load(stl, force='mesh', process=True)
    gems = engine_gems(stl)
    res = {'where': where, 'stl': stl.name, 'stl_sha256': GR.file_sha256(stl), 'gems': len(gems)}
    res['metrics'] = measure_piece(mesh, spec, None)
    jr = json.loads((out / 'job' / 'job_report.json').read_text())
    res['order_id_mm'] = (jr.get('order') or {}).get('target_id_mm') or _first_order_id(out / 'job')
    pkg = out / 'engine_pkg'
    pkg.mkdir(parents=True, exist_ok=True)
    shutil.copy(stl, pkg / 'engine.stl')
    for p in stl.parent.glob('*.3dm'):
        shutil.copy(p, pkg / 'engine.3dm')
        break
    # both render options for the engine (ledger #53): metal + stones, and metal only (the A/B uses metal only:
    # the designer files carry no stones)
    res['render_stones'] = render_piece(mesh, gems, out / 'render_engine_stones', f'{pair_id}-engine') if gems \
        else None
    res['render'] = render_piece(mesh, [], out / 'render_engine', f'{pair_id}-engine-metal')
    res['render_judge'] = judge_render_files(out / 'render_engine', res['render']['files'], f'{pair_id}:engine')
    if photo is not None and res['render']['files']:
        fidelity_sheet(photo, out / 'render_engine', res['render']['files'], out / 'sheets' / f'{pair_id}_engine.jpg')
    return res


def _first_order_id(job_dir: Path):
    import job
    return round(job.target_id_mm(RING_SIZE), 4)


# ---------------------------------------------------------------------------------------------------------
# The designer side and the comparison
# ---------------------------------------------------------------------------------------------------------

def measure_designer(pair_id: str, stl: Path, out: Path, photo: Path | None) -> dict:
    import finish_metrics as F
    mesh = F.load(stl)
    res = {'stl': stl.name, 'stl_sha256': GR.file_sha256(stl), 'metrics': measure_piece(mesh, reading(pair_id), stl)}
    res['render'] = render_piece(mesh, [], out / 'render_designer', f'{pair_id}-designer')
    res['render_judge'] = judge_render_files(out / 'render_designer', res['render']['files'], f'{pair_id}:designer')
    if photo is not None and res['render']['files']:
        fidelity_sheet(photo, out / 'render_designer', res['render']['files'],
                       out / 'sheets' / f'{pair_id}_designer.jpg')
    return res


def fidelity_score(key: str, side: dict) -> tuple[float | None, str | None, str]:
    """(weighted rubric score 0-4, the judge, why there is none) for the views of one measured side."""
    import judge as J
    sha = (side.get('render_judge') or {}).get('views_sha256') or []
    rec, why = bound_judgment(JUDGMENTS, 'judgments', key, sha[:FIDELITY_VIEWS])
    if rec is None:
        return None, None, f'{key}: {why}'
    j = J.parse_judgment(rec, rec.get('judge', 'recorded'))
    return round(j.weighted, 3), j.provider, ''


def _axis(eng, des, ok, why, **extra):
    return {'engine': eng, 'designer': des, 'ok': bool(ok), 'why': why} | extra


def compare(pair_id: str, eng: dict, des: dict) -> dict:
    """Per-axis verdicts: engine not worse than the designer beyond TOL. A number the engine side cannot produce
    (no recorded judgment, no measurement) fails its axis: "could not verify" is never a pass."""
    e, d = eng['metrics'], des['metrics']
    ef, df = e['finish'], d['finish']
    ax = {}
    (fe, je, we), (fd, jd, wd) = (fidelity_score(f'{pair_id}:{s}', x) for s, x in (('engine', eng), ('designer', des)))
    ax['fidelity'] = _axis(fe, fd, fe is not None and fd is not None and fe >= fd - TOL['fidelity'],
                           '; '.join(w for w in (we, wd) if w) if fe is None or fd is None else
                           f"rubric {fe} vs {fd} (tol {TOL['fidelity']})", judges=[je, jd])
    n_e, n_d = ef.get('surface_noise_um'), df.get('surface_noise_um')
    c_e, c_d = ef.get('edge_crispness'), df.get('edge_crispness')
    ok_n = n_e is not None and n_d is not None and n_e <= n_d * TOL['noise_ratio'] + TOL['noise_abs_um']
    ok_c = c_d is None or (c_e is not None and c_e >= c_d - TOL['crispness'])
    ax['surface'] = _axis({'noise_um': n_e, 'crispness': c_e}, {'noise_um': n_d, 'crispness': c_d}, ok_n and ok_c,
                          f'noise {n_e} vs {n_d} µm; edge crispness {c_e} vs {c_d}')
    cov_e, cov_d = e.get('seat_coverage'), d.get('seat_coverage')
    oks = []
    if cov_d is not None:
        oks.append(cov_e is not None and cov_e >= cov_d - TOL['seat_coverage'])
    for k in ('seat_d_cv', 'seat_depth_cv'):
        if df.get(k) is not None:
            oks.append(ef.get(k) is not None and ef[k] <= df[k] + TOL['cv'])
    ax['stone_setting'] = _axis({'coverage': cov_e, 'seat_d_cv': ef.get('seat_d_cv'), 'seat_depth_cv': ef.get('seat_depth_cv'),
                                 'seats': ef.get('seat_count')},
                                {'coverage': cov_d, 'seat_d_cv': df.get('seat_d_cv'), 'seat_depth_cv': df.get('seat_depth_cv'),
                                 'seats': df.get('seat_count')},
                                all(oks), f"{e.get('stones_read')} stones read; seats {ef.get('seat_count')} vs "
                                f"{df.get('seat_count')}" if e.get('stones_read') else 'no stones in the reading')
    ce, cd = (e.get('castability') or {}).get('verdict'), (d.get('castability') or {}).get('verdict')
    ax['castability'] = _axis(ce, cd, ce in CAST_RANK and CAST_RANK[ce] >= CAST_RANK.get(cd, 0), f'{ce} vs {cd}')
    tid = eng.get('order_id_mm')
    ge, gd = normalised_grams(e, tid), normalised_grams(d, tid)
    thick_fail = ((e.get('castability') or {}).get('checks') or {}).get('thickness') == 'fail'
    ax['weight'] = _axis(ge, gd, ge is not None and gd is not None and ge <= gd * TOL['weight_ratio'] and not thick_fail,
                         f'18k {ge} g vs {gd} g' + (' at the order ID' if tid and e.get('id_mm') else '')
                         + ('; engine thickness FAIL (under the gauge floor)' if thick_fail else ''))
    se, sd = ef.get('sharp_edge_share'), df.get('sharp_edge_share')
    id_ok = True
    id_why = ''
    if tid and is_ring(reading(pair_id)):
        id_ok = e.get('id_mm') is not None and abs(e['id_mm'] - tid) <= TOL['id_mm']
        id_why = f"; ID {e.get('id_mm')} vs order {tid}"
    ax['wearability'] = _axis({'sharp': se, 'id_mm': e.get('id_mm')}, {'sharp': sd, 'id_mm': d.get('id_mm')},
                              id_ok and se is not None and sd is not None and se <= sd + TOL['sharp'],
                              f'sharp convex edges {se} vs {sd}{id_why}')
    re, rd = eng['render_judge'], des['render_judge']
    if re.get('vision_mean') is not None and rd.get('vision_mean') is not None:
        ok_r = re['vision_mean'] >= rd['vision_mean'] - TOL['render']
        why = f"render rubric {re['vision_mean']} vs {rd['vision_mean']}"
    else:
        rank = {'CATALOGUE': 2, 'ACCEPTABLE': 1, 'REJECT': 0}
        ok_r = False
        why = (f"no recorded render judgment (metrics: {re.get('hero_verdict')} vs {rd.get('hero_verdict')}); "
               "could not verify")
        if re.get('hero_verdict') and rd.get('hero_verdict') and rank[re['hero_verdict']] < rank[rd['hero_verdict']]:
            why = f"metrics verdict {re['hero_verdict']} < {rd['hero_verdict']}"
    ax['render'] = _axis(re.get('vision_mean') or re.get('hero_verdict'), rd.get('vision_mean') or rd.get('hero_verdict'),
                         ok_r, why, judges=[re.get('judge'), rd.get('judge')])
    oks, why = [], []
    if (df.get('symmetry_score') or 0) >= TOL['symmetric_score']:
        oks.append(ef.get('symmetry_error_mm') is not None
                   and ef['symmetry_error_mm'] <= df['symmetry_error_mm'] + TOL['symmetry_mm'])
        why.append(f"symmetry {ef.get('symmetry_error_mm')} vs {df.get('symmetry_error_mm')} mm")
    for k in ('repeated_size_cv', 'repeated_spacing_cv'):
        if df.get(k) is not None:
            oks.append(ef.get(k) is not None and ef[k] <= df[k] + TOL['cv'])
            why.append(f"{k} {ef.get(k)} vs {df.get(k)}")
    oks.append(e['house']['passed'])
    why.append('house bar ' + ('PASS' if e['house']['passed'] else 'FAIL: ' + ', '.join(e['house']['failing'])))
    ax['house_finish'] = _axis({k: ef.get(k) for k in ('symmetry_error_mm', 'repeated_size_cv', 'repeated_spacing_cv')},
                               {k: df.get(k) for k in ('symmetry_error_mm', 'repeated_size_cv', 'repeated_spacing_cv')},
                               all(oks), '; '.join(why), engine_house=e['house'], designer_house=d['house'])
    import detail_metrics as DM
    de, dd = e.get('detail'), d.get('detail')
    if de and dd:
        nw = DM.not_worse(de, dd)
        why = ('not worse on density, chord error, detail edge and resolvable feature' if nw['pass'] else
               'worse: ' + '; '.join(f'{k} {a} vs {b}' for k, (a, b) in nw['worse'].items()))
        ax['detail'] = _axis(de, dd, nw['pass'], why, printer=DM.printer_ready(de))
    else:  # a result stored before the axis existed: could not verify = fail (re-run the pair)
        ax['detail'] = _axis(de, dd, False, 'detail not measured (result predates the axis); could not verify')
    return ax


def ab(pair_id: str, out: Path, eng: dict, des: dict) -> dict:
    """The blind A/B sheet (metal-only hero renders) and, when recorded, the judgment decoded with the key."""
    import ab_judge as A
    key = A.order(pair_id)
    side = {'engine': out / 'render_engine' / eng['render']['files'][0],
            'designer': out / 'render_designer' / des['render']['files'][0]}
    sheet = A.sheet(side[key['A']], side[key['B']], out / 'sheets' / f'{pair_id}_ab.jpg')
    return decode_ab(pair_id, {'sheet': sheet.name, 'sheet_sha256': GR.file_sha256(sheet), 'key': key},
                     eng['render_judge']['views_sha256'][:1])


def decode_ab(pair_id: str, res: dict, hero_sha256: list[str]) -> dict:
    """Fold the A/B judgment of this sheet and the house judgment of this hero view (if any) into an A/B record,
    decoded with its key."""
    import ab_judge as A
    res = {k: v for k, v in res.items() if k in ('sheet', 'sheet_sha256', 'key')}
    rec, why = bound_judgment(AB_JUDGMENTS, 'ab', pair_id, [res['sheet_sha256']] if res.get('sheet_sha256') else [])
    if rec:
        j = A.parse_ab(rec, rec.get('judge', 'recorded'))
        res |= {'choices': j.choices, 'preferred': j.preferred(res['key']), 'reason': j.reason, 'judge': j.provider}
    else:
        res['unjudged'] = why
    rec, why = bound_judgment(AB_JUDGMENTS, 'house', pair_id, hero_sha256)
    if rec:
        h = A.parse_house(rec, rec.get('judge', 'recorded'))
        res['house'] = {'finish': h.finish, 'render': h.render, 'indistinguishable': h.indistinguishable,
                        'reason': h.reason, 'judge': h.provider}
    else:
        res['house_unjudged'] = why
    return res


def pair_outcome(res: dict) -> Outcome:
    """The outcome of a measured pair. What the customer never received, or received late, is no pass, however good
    the closest attempt measures."""
    if (res.get('job') or {}).get('status') != 'delivered':
        return Outcome.NOT_DELIVERED
    axes = res.get('axes')
    if axes and not all(a['ok'] for a in axes.values()):
        return Outcome.WORSE
    timed, _ = GR.timed_outcome(Outcome.PASS, res['job']['seconds'], res['job'].get('tripo_seconds'))
    return timed if axes or timed != Outcome.PASS else Outcome.ENGINE_ONLY


def run(pair_id: str, src: Path, designer_dir: Path | None, out: Path, vision_mode: str = 'recorded',
        engine_runner=None, job_kwargs: dict | None = None, *, nonce: str | None = None,
        reading_mode: str = 'recorded', new_attempt_seconds: float = GR.NEW_ATTEMPT_SECONDS) -> dict:
    """One pair: the engine job, both sides measured and rendered, the comparison and the A/B sheet."""
    row = next((r for r in plan()['pairs'] if r['id'] == pair_id), None)
    if row is None:
        raise SystemExit(f'{pair_id}: not a part C pair')
    out = GR.fresh_dir(Path(out), JOB_FILES)
    kw, conditions = GR.job_conditions(vision_mode, reading_mode, job_kwargs or {})
    res = {'id': pair_id, 'kind': row['kind'], 'piece': row['piece'], 'run': GR.identity(nonce).as_dict(),
           'conditions': conditions}
    GR.write_json(out / 'result.json', res | {'outcome': Outcome.CRASHED, 'reason': 'killed before it finished'})
    t0 = time.time()
    try:
        if not row['runnable']:
            raise NotRunnable(row['reason'])
        wrong = GR.input_problem(row['source'], src)
        if wrong:
            raise NotRunnable(wrong)
        photo = src / row['source']['photo']
        job = engine_runner(pair_id, src, out, vision_mode) if engine_runner else \
            run_engine(pair_id, src, out, vision_mode, kw, reading_mode, new_attempt_seconds)
        res['job'] = job | {'seconds': time.time() - t0, 'tripo_seconds': row['source'].get('tripo_seconds')}
        res['engine'] = measure_engine(pair_id, out, photo)
        if res['engine'].get('outcome') == Outcome.NO_OUTPUT:
            res['outcome'] = Outcome.NO_OUTPUT
        else:
            if row['kind'] == 'training':  # a holdout's designer side is scored apart (LAUNCH_GATE.md §5)
                stl = (designer_dir / f'{pair_id}.stl') if designer_dir else None
                if stl is None or not stl.exists():
                    raise NotRunnable(f'designer STL for {pair_id} not found in {designer_dir}')
                res['designer'] = measure_designer(pair_id, stl, out, photo)
                res['axes'] = compare(pair_id, res['engine'], res['designer'])
                res['ab'] = ab(pair_id, out, res['engine'], res['designer'])
            res['outcome'] = pair_outcome(res)
    except NotRunnable as e:
        res |= {'outcome': Outcome.NOT_RUNNABLE, 'reason': str(e)}
    except Exception as e:
        res |= {'outcome': Outcome.CRASHED, 'reason': f'{type(e).__name__}: {e}'[:400]}
    res['seconds'] = round(time.time() - t0, 1)
    GR.write_json(out / 'result.json', res)
    return res


def score_holdout(pair_id: str, engine_out: Path, designer_stl: Path, out: Path) -> dict:
    """c-score: the holdout's designer side, against the engine result made BEFORE the target was opened."""
    res = json.loads((engine_out / 'result.json').read_text())
    try:
        res['designer'] = measure_designer(pair_id, designer_stl, engine_out, None)
        res['axes'] = compare(pair_id, res['engine'], res['designer'])
        res['ab'] = ab(pair_id, engine_out, res['engine'], res['designer'])
        res['outcome'] = pair_outcome(res)
    except Exception as e:
        res |= {'outcome': Outcome.CRASHED, 'reason': f'c-score: {type(e).__name__}: {e}'[:400]}
    GR.write_json(out / 'result.json', res)
    return res


# ---------------------------------------------------------------------------------------------------------
# The house reference (quality reference only, never a design to copy)
# ---------------------------------------------------------------------------------------------------------

def og_image(html: str) -> str | None:
    """The page's main product image: og:image (either attribute order), else twitter:image."""
    import re
    for prop in ('og:image', 'twitter:image'):
        for pat in (rf'<meta[^>]+(?:property|name)=["\']{prop}["\'][^>]*content=["\']([^"\']+)',
                    rf'<meta[^>]+content=["\']([^"\']+)["\'][^>]*(?:property|name)=["\']{prop}["\']'):
            m = re.search(pat, html, re.I)
            if m:
                return m.group(1).replace('&amp;', '&')
    return None


def house_images(dest: Path, timeout: float = 30.0) -> list[dict]:
    """Resolve and download each reference's product image (run time only; kept out of the repo and the releases),
    with the render judge's deterministic image statistics (resolution, object noise, clipped highlights): the
    render-calibration numbers of a real high-jewelry catalogue shot. An unreachable page is listed, never dropped."""
    import http.cookiejar
    import urllib.request
    import render_judge as RJ
    from PIL import Image
    dest.mkdir(parents=True, exist_ok=True)
    # a cookie jar: some house sites set a session cookie on a redirect and loop without it (graff.com)
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    hdr = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36',
           'Accept-Language': 'en'}
    rows = []
    for i, r in enumerate(_yaml(HOUSE_REFERENCE)['references']):
        row = {k: r.get(k) for k in ('house', 'name', 'ref', 'product_page')}
        try:
            html = opener.open(urllib.request.Request(r['product_page'], headers=hdr),
                               timeout=timeout).read().decode('utf-8', 'replace')
            url = r.get('image_url') or og_image(html)
            if not url:
                raise ValueError('no og:image on the page')
            url = url if url.startswith('http') else 'https:' + url if url.startswith('//') else url
            data = opener.open(urllib.request.Request(url, headers=hdr), timeout=timeout).read()
            f = dest / f'ref_{i:02d}.png'
            Image.open(__import__('io').BytesIO(data)).convert('RGB').save(f)
            pc = RJ.precheck(Image.open(f))
            row |= {'image_url': url, 'file': f.name, 'precheck': {'passed': pc.passed, 'values': pc.values}}
        except Exception as e:
            row['error'] = f'{type(e).__name__}: {e}'[:200]
        rows.append(row)
    (dest / 'house.json').write_text(json.dumps(rows, indent=1, default=str))
    return rows


# ---------------------------------------------------------------------------------------------------------
# The report
# ---------------------------------------------------------------------------------------------------------

def refresh(r: dict) -> dict:
    """Recompute the house grade, the axes and the A/B decode of a stored result from its measurements."""
    import finish_metrics as F
    for side in ('engine', 'designer'):
        m = (r.get(side) or {}).get('metrics')
        if m:
            m['house'] = F.house_level(m['finish'], castability=(m.get('castability') or {}).get('verdict'))
            if r[side].get('render_judge'):  # render judgments recorded after the run apply now
                r[side]['render_judge'] = _rejudge(r[side]['render_judge'], f"{r['id']}:{side}")
    if (r.get('engine') or {}).get('metrics') and (r.get('designer') or {}).get('metrics'):
        r['axes'] = compare(r['id'], r['engine'], r['designer'])
        if r.get('ab'):
            r['ab'] = decode_ab(r['id'], r['ab'], (r['engine'].get('render_judge') or {}).get('views_sha256', [])[:1])
        if r['outcome'] in (Outcome.PASS, Outcome.WORSE):
            r['outcome'] = pair_outcome(r)
    return r


def _rejudge(rj: dict, key: str) -> dict:
    """The stored render-judge summary with the vision rubric recorded now for this hero view (or none)."""
    import render_judge as RJ
    rec, _ = bound_judgment(RENDER_JUDGMENTS, 'judgments', key, (rj.get('views_sha256') or [])[:1])
    return rj | _render_vision(RJ.parse_render_judgment(rec, rec.get('judge', 'recorded')) if rec else None)


# what tools/launch_gate_judge.py writes: fidelity, render, and the blind A/B with the house check
JUDGMENT_FILES = ('judgments.json', 'render_judgments.json', 'ab_judgments.json')
AXES = ('fidelity', 'surface', 'stone_setting', 'castability', 'weight', 'wearability', 'render', 'house_finish',
        'detail')


def use_judgments(folder: Path, nonce: str) -> dict[str, str]:
    """The judge step's three files replace the committed ones for this report → their sha256. A missing file, or a
    judgment of another run, is an error: old judgments must never stand in."""
    global JUDGMENTS, RENDER_JUDGMENTS, AB_JUDGMENTS
    missing = [n for n in JUDGMENT_FILES if not (folder / n).exists()]
    if missing:
        raise SystemExit(f'{folder}: the judge step left no {", ".join(missing)}')
    JUDGMENTS, RENDER_JUDGMENTS, AB_JUDGMENTS = (folder / n for n in JUDGMENT_FILES)
    for n in JUDGMENT_FILES:
        for section, records in json.loads((folder / n).read_text()).items():
            strange = [k for k, r in records.items() if r.get('run') != nonce]
            if strange:
                raise SystemExit(f'{folder / n}, {section}: not judged in this run ({nonce}): {", ".join(strange)}')
    return {n: GR.file_sha256(folder / n) for n in JUDGMENT_FILES}


def report(pl: dict, results: Path, out: Path, judgments: Path | None = None) -> dict:
    if judgments:
        pl = pl | {'judgments_sha256': use_judgments(judgments, pl['run']['nonce'])}
    return build_report(pl, GR.load_results(results, pl.get('run'), GR.C_OUTCOMES), out)


def _missing_pair(p: dict) -> dict:
    return {'id': p['id'], 'kind': p['kind'], 'piece': p['piece'],
            'outcome': Outcome.CRASHED if p['runnable'] else Outcome.NOT_RUNNABLE,
            'reason': p['reason'] or 'no result: the pair job died (runner lost, memory or time)'}


def ab_shares(judged: list[dict]) -> dict:
    """{question: how often the blind judge preferred each side}."""
    pref = {}
    for q in ('factory', 'buyer', 'finish'):
        v = [r['ab']['preferred'][q] for r in judged]
        pref[q] = {'engine': v.count('engine'), 'designer': v.count('designer'), 'tie': v.count('tie'), 'n': len(v),
                   'designer_share': round(v.count('designer') / len(v), 3) if v else None}
    return pref


def not_live(compared: list[dict]) -> int:
    """Compared pairs with at least one judgment that did not come from the live API judge."""
    def judges(r):
        a = r.get('ab') or {}
        return [*r['axes']['fidelity']['judges'], *r['axes']['render']['judges'],
                a.get('judge'), (a.get('house') or {}).get('judge')]
    return sum(not all(GR.is_live(j) for j in judges(r)) for r in compared)


def build_report(pl: dict, got: dict[str, dict], out: Path) -> dict:
    """Aggregate → part_c.json, PART_C_REPORT.md. FAIL: a pair failed or a judged rule is broken. INCOMPLETE: nothing
    failed, but something is unjudged, recorded, partial or still to be scored."""
    out.mkdir(parents=True, exist_ok=True)
    # re-judged at report time: the current bar, tolerances and recorded judgments apply
    rows = [refresh(got.get(p['id']) or _missing_pair(p)) for p in pl['pairs']]
    compared = [r for r in rows if r.get('axes')]
    axes = {a: {'ok': sum(r['axes'][a]['ok'] for r in compared), 'n': len(compared)} for a in AXES}
    judged = [r for r in compared if (r.get('ab') or {}).get('preferred')]
    pref = ab_shares(judged)
    house_j = [r['ab']['house'] for r in compared if (r.get('ab') or {}).get('house')]
    eng_house = [r for r in rows if (r.get('engine') or {}).get('metrics')]
    counts = {str(o): sum(r['outcome'] == o for r in rows) for o in GR.C_OUTCOMES}
    failures = sum(r['outcome'] not in (Outcome.PASS, Outcome.ENGINE_ONLY) for r in rows)
    designer_wins = [q for q in ('factory', 'buyer') if (pref[q]['designer_share'] or 0) > MAX_DESIGNER_PREFERRED]
    told_apart = sum(not h['indistinguishable'] for h in house_j)
    broken = [f'the blind judge prefers the designer on more than half of the pairs ({q})' for q in designer_wins] \
        + ([f'{told_apart} engine finishes are told apart from the house reference'] if told_apart else [])
    n = len(compared)
    incomplete = GR.run_problems(pl, rows) + [w for w, bad in (
        ('no pair was compared', not n),
        ("the judgments are not this run's judge step (no judgments_sha256)", not pl.get('judgments_sha256')),
        (f"{counts['engine_only']} holdouts still need their designer side scored", counts['engine_only']),
        (f'{n - len(judged)} compared pairs have no blind A/B judgment of these outputs', n - len(judged)),
        (f'{n - len(house_j)} compared pairs have no house judgment of these outputs', n - len(house_j)),
        (f'{not_live(compared)} compared pairs were not judged by the live judge', not_live(compared))) if bad]
    run_id = pl.get('run') or {}
    res = {'verdict': GR.verdict(failures + len(broken), incomplete), 'incomplete': incomplete, 'broken_rules': broken,
           'counts': counts, 'failures': failures, 'axes': axes, 'ab': pref,
           'ab_ok': bool(n) and len(judged) == n and not designer_wins,
           'house_judged': len(house_j), 'house_indistinguishable': len(house_j) - told_apart,
           'house_ok': bool(n) and len(house_j) == n and not told_apart,
           'engine_house_level': {'passed': sum(r['engine']['metrics']['house']['passed'] for r in eng_house),
                                  'n': len(eng_house)},
           'results': rows, 'tolerances': pl.get('tolerances', TOL), 'run': run_id,
           'judgments_sha256': pl.get('judgments_sha256'), 'engine_sha': run_id.get('engine_sha'),
           'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    GR.write_json(out / 'part_c.json', res)
    (out / 'PART_C_REPORT.md').write_text(markdown(res))
    return res


def _fmt(v):
    if isinstance(v, dict):
        return ', '.join(f'{k} {_fmt(x)}' for k, x in v.items() if x is not None) or '—'
    return '—' if v is None else str(v)


def markdown(res: dict) -> str:
    c = res['counts']
    L = [f"# Launch gate part C: **{res['verdict']}**", '',
         f"Engine `{res.get('engine_sha') or 'unknown'}`, {res['at']}. Rule (analysis/LAUNCH_GATE.md §5): every pair "
         "with a designer STL runs, the engine is not worse than the designer on any axis beyond the tolerance, every "
         "engine output is at the house bar, the blind judge prefers the designer on ≤ 50 % of the pairs, and our "
         "finish is indistinguishable from the high-jewelry reference. Cached meshes only, 0 Tripo credits.", '',
         '| Pairs | ' + ' | '.join(k.replace('_', ' ').capitalize() for k in c) + ' | Failures |',
         '|---' * (len(c) + 2) + '|',
         f"| {len(res['results'])} | " + ' | '.join(map(str, c.values())) + f" | **{res['failures']}** |", '',
         *[f'- Broken rule: {x}.' for x in res['broken_rules']],
         *[f'- Cannot decide a launch: {x}.' for x in res['incomplete']], '',
         '## Per axis (pairs where the engine is not worse)', '', '| Axis | Not worse | Compared |', '|---|---|---|']
    L += [f"| {a} | {v['ok']} | {v['n']} |" for a, v in res['axes'].items()]
    eh = res['engine_house_level']
    L += ['', f"Engine outputs at the absolute house bar: **{eh['passed']}/{eh['n']}**.", '',
          '## Blind A/B judge', '', '| Question | Engine preferred | Designer preferred | Tie | Judged | Designer share |',
          '|---|---|---|---|---|---|']
    L += [f"| {q} | {v['engine']} | {v['designer']} | {v['tie']} | {v['n']} | {v['designer_share']} |"
          for q, v in res['ab'].items()]
    L += ['', f"House reference (finish indistinguishable from VCA / Cartier / Graff / Bulgari catalogue shots): "
              f"{res['house_indistinguishable']}/{res['house_judged']} judged.", '',
          '## Per pair', '', '| Pair | Kind | Piece | Outcome | ' + ' | '.join(AXES) + ' | A/B (factory, buyer) |',
          '|---|---|---|---|' + '---|' * (len(AXES) + 1)]
    for r in res['results']:
        ax = r.get('axes') or {}
        cells = [('✅' if ax[a]['ok'] else '❌') if a in ax else '—' for a in AXES]
        p = (r.get('ab') or {}).get('preferred') or {}
        L.append(f"| {r['id']} | {r['kind']} | {r['piece']} | {r['outcome']}"
                 f"{(': ' + str(r.get('reason'))[:80]) if r.get('reason') else ''} | " + ' | '.join(cells)
                 + f" | {p.get('factory', '—')}, {p.get('buyer', '—')} |")
    L += ['', '## Axis detail', '']
    for r in res['results']:
        if not r.get('axes'):
            continue
        L += [f"### {r['id']}", '', '| Axis | Engine | Designer | Verdict |', '|---|---|---|---|']
        L += [f"| {a} | {_fmt(v['engine'])} | {_fmt(v['designer'])} | {'not worse' if v['ok'] else 'WORSE'}: {v['why']} |"
              for a, v in r['axes'].items()]
        L.append('')
    return '\n'.join(L) + '\n'
