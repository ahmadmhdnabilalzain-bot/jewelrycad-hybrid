"""The LAUNCH GATE, parts A and B, inside Claude sessions (ledger #50, #63, #64; analysis/LAUNCH_GATE.md §3b).

The same gate as .github/workflows/launch-gate.yml (tools/launch_gate.py does every design's job and the report), run
without GitHub Actions: in one or several 15 GB / 4-core cloud sessions, each taking a shard of the 49 (+ part B)
designs. Cached meshes only: 0 Tripo calls, 0 credits; the recorded judge (vision=recorded).

    uv run python tools/launch_gate_local.py plan  --shards 5                  # which design goes to which shard
    uv run python tools/launch_gate_local.py fetch --shard 2/5                 # cached mesh + photo over REST
    uv run python tools/launch_gate_local.py run   --shard 2/5 --run r18       # the guarded jobs, one at a time
    uv run python tools/launch_gate_local.py run   --only rg154,CB18 --run dry # or a named subset
    uv run python tools/launch_gate_local.py merge --out jobs/launch_gate/r18/report analysis/launch_gate/local/r18

`run` writes one shard bundle, `analysis/launch_gate/local/<run>/shard-<i>-of-<n>.json` (every design's result.json
plus its wall time and peak memory), rewritten after every design so an interrupted session resumes with `--resume`.
A session commits its bundle on its own branch; `merge` reads the bundles of every shard (files or directories),
checks they ran on one engine commit, and writes the workflow's report (launch_gate.json, LAUNCH_GATE_REPORT.md,
issues.json) plus RESULTS.md in the format of analysis/launch_gate/RESULTS.md and timings.json (the per-design cost
that balances the next run's shards, analysis/launch_gate/local_timings.json).

Memory (a 15 GB container): every design runs in its own child process under an address-space cap (`--mem-cap-gb`,
default 13: a runaway step raises MemoryError inside its attempt and the ladder goes on, as the workflow's 52 GB
`ulimit -v`), and a watchdog samples the child's whole process tree and kills it above `--kill-gb` (default 14), so
the session itself survives; that design is then `crashed`, a failure, as on a lost runner.

Downloads go through the REST API (`gh api`; `gh release download` and GraphQL are blocked by the session proxy) into
data/launch_gate/in (gitignored). Holdout targets are refused, as in `launch_gate.fetch`. Nothing is uploaded, no
issue is opened and no workflow is started: publishing the merged report is the coordinator's step.
"""
from __future__ import annotations

import json
import os
import resource
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import launch_gate as G  # noqa: E402

REPO = 'ahmadmhdnabilalzain-bot/jewelrycad-hybrid'
DATA = ROOT / 'data' / 'launch_gate'
BUNDLES = ROOT / 'analysis' / 'launch_gate' / 'local'
TIMINGS = ROOT / 'analysis' / 'launch_gate' / 'local_timings.json'
TIMINGS_C = ROOT / 'analysis' / 'launch_gate' / 'local_timings_c.json'
DEFAULT_COST = 1800.0      # seconds, for a design no earlier run has timed
KILL_AFTER_EXTRA = 3 * 3600  # max_seconds only stops NEW attempts; one pavé-heavy attempt runs ~1.5 h (CB04)
KIND = 'launch-gate-local-shard'
KIND_C = 'launch-gate-local-c-shard'
GB = 1024 ** 3


# ---------------------------------------------------------------------------------------------------------------
# shards
# ---------------------------------------------------------------------------------------------------------------
def parse_shard(s: str) -> tuple[int, int]:
    """'2/5' → (2, 5); shards count from 1."""
    try:
        i, n = (int(x) for x in s.split('/'))
    except ValueError:
        raise SystemExit(f'--shard {s!r}: expected i/n, e.g. 2/5') from None
    if not 1 <= i <= n:
        raise SystemExit(f'--shard {s!r}: i must be in 1..n')
    return i, n


def costs(path: Path = TIMINGS) -> dict[str, float]:
    if not path.exists():
        return {}
    return {k: float(v['seconds']) for k, v in json.loads(path.read_text()).get('designs', {}).items()
            if v.get('seconds')}


def heavy_ids(path: Path = TIMINGS) -> list[str]:
    """The pavé-heavy designs (the timings file's `heavy` list: an hour or more per attempt in surface_pave, or
    >= 4000 s on the 16-core workflow runner): one per shard, so no session holds two of them."""
    return list(json.loads(path.read_text()).get('heavy', [])) if path.exists() else []


def shard_ids(ids: list[str], n: int, cost: dict[str, float] | None = None, heavy=(),
              solo: bool = False) -> list[list[str]]:
    """n shards of the runnable ids. The heavy designs go first, one per shard (solo: alone in their shard, the
    other designs share the remaining shards); then the rest by the last measured wall time (greedy longest-first;
    unknown designs cost DEFAULT_COST). Deterministic: every session that computes it from the same commit gets
    the same split."""
    cost = cost or {}
    load, out = [0.0] * n, [[] for _ in range(n)]
    hv = sorted((d for d in ids if d in set(heavy)), key=lambda d: (-cost.get(d, DEFAULT_COST), d))
    for i, d in enumerate(hv):
        out[i % n].append(d)
        load[i % n] += cost.get(d, DEFAULT_COST)
    open_ = [j for j in range(n) if not (solo and out[j])] or list(range(n))
    for d in sorted((d for d in ids if d not in set(hv)), key=lambda d: (-cost.get(d, DEFAULT_COST), d)):
        k = min(open_, key=lambda j: (load[j], j))
        out[k].append(d)
        load[k] += cost.get(d, DEFAULT_COST)
    order = {d: i for i, d in enumerate(ids)}
    return [sorted(s, key=order.get) for s in out]


def c_runnable_ids(only: str = '') -> list[str]:
    """Part C: the runnable pairs (training + holdouts), or the runnable ones among `only`."""
    import launch_gate_c as C
    ids = [r['id'] for r in C.plan()['pairs'] if r['runnable']]
    want = [w for w in only.replace(',', ' ').split() if w]
    bad = [w for w in want if w not in ids]
    if bad:
        raise SystemExit(f'not runnable part C pairs: {bad}')
    return [i for i in ids if i in want] if want else ids


def select(shard: str | None, only: str, part: str = 'ab',
           solo: bool = False) -> tuple[list[str], tuple[int, int] | None]:
    ids = c_runnable_ids(only) if part == 'c' else G.runnable_ids(G.plan(), only)
    if shard:
        i, n = parse_shard(shard)
        tf = TIMINGS_C if part == 'c' else TIMINGS
        return shard_ids(ids, n, costs(tf), heavy_ids(tf), solo)[i - 1], (i, n)
    return ids, None


# ---------------------------------------------------------------------------------------------------------------
# inputs over REST
# ---------------------------------------------------------------------------------------------------------------
def _gh(*args: str, out=None) -> str:
    r = subprocess.run(['gh', 'api', *args], check=True, stdout=out or subprocess.PIPE,
                       stderr=subprocess.PIPE, text=out is None)
    return r.stdout if out is None else ''


def release_assets(tag: str, cache: Path = DATA / 'releases') -> dict[str, dict]:
    """{name: {id, size}} of a release's assets (REST, paginated), cached per tag for the session."""
    f = cache / f'{tag}.json'
    if f.exists():
        return json.loads(f.read_text())
    rid = _gh(f'repos/{REPO}/releases/tags/{tag}', '-q', '.id').strip()
    assets = {}
    for page in range(1, 100):  # paged by hand: `--paginate` follows numeric-id links the session proxy refuses
        rows = _gh(f'repos/{REPO}/releases/{rid}/assets?per_page=100&page={page}',
                   '-q', '.[] | "\\(.id) \\(.size) \\(.name)"')
        for line in rows.splitlines():
            aid, size, name = line.split(' ', 2)
            assets[name] = {'id': int(aid), 'size': int(size)}
        if len(rows.splitlines()) < 100:
            break
    cache.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(assets, indent=1))
    return assets


def fetch(design_id: str, dest: Path) -> list[Path]:
    """The cached mesh and its photo (as launch_gate.fetch, over REST). Holdout targets are refused."""
    s = G._yaml(G.SOURCES)['sources'].get(design_id)
    if s is None:  # part B: the fresh set names its own release
        s = next((d['source'] for d in G.plan()['designs'] if d['id'] == design_id and d['part'] == 'B'), None)
    if s is None:
        raise SystemExit(f'{design_id}: not runnable (no source)')
    return [download(s['release'], name, dest) for name in (s['glb'], s['photo'])]


def download(release: str, name: str, dest: Path) -> Path:
    """One release asset over REST (skipped when a file of the same size is there). Holdout targets are refused."""
    if 'target' in name.lower():
        raise SystemExit(f'{name}: the launch gate never downloads holdout targets')
    a = release_assets(release).get(name)
    if a is None:
        raise SystemExit(f'{name} is not an asset of release {release}')
    dest.mkdir(parents=True, exist_ok=True)
    p = dest / name
    if not (p.exists() and p.stat().st_size == a['size']):
        tmp = p.with_suffix(p.suffix + '.part')
        with open(tmp, 'wb') as fh:
            _gh('-H', 'Accept: application/octet-stream', f"repos/{REPO}/releases/assets/{a['id']}", out=fh)
        if tmp.stat().st_size != a['size']:
            raise SystemExit(f'{name}: downloaded {tmp.stat().st_size} B, expected {a["size"]} B')
        tmp.rename(p)
    return p


def c_fetch(pair_id: str, dest: Path) -> list[Path]:
    """Part C: the pair's cached mesh and photo (as launch_gate_c.fetch, over REST)."""
    import launch_gate_c as C
    row = next((r for r in C.plan()['pairs'] if r['id'] == pair_id), None)
    if row is None or not row['runnable']:
        raise SystemExit(f'{pair_id}: not runnable')
    s = row['source']
    return [download(s['release'], n, dest) for n in (s['glb'], s['photo'])]


def c_designer(dest: Path = DATA / 'designer') -> dict:
    """Part C: the training pairs' designer STLs (as launch_gate_c.fetch_designer, over REST; needs unzip + unar).
    Holdout targets are never fetched: the holdouts' designer side is phase0 `score-c` (blind protocol)."""
    import launch_gate_c as C
    if (dest / 'designer.json').exists():
        return json.loads((dest / 'designer.json').read_text())
    work = DATA / 'designer_work'
    z = download('training-data-v1', 'training_originals.zip', work)
    download('training-data-v1', 'training.sha256', work)
    subprocess.run(['bash', '-c', 'grep training_originals training.sha256 | sha256sum -c -'], cwd=work, check=True)
    found = C.designer_stls(C.extract_training(z, work / 'x'), dest)
    subprocess.run(['rm', '-rf', str(work / 'x')], check=False)  # the zip stays: a re-extract needs no download
    return found


# ---------------------------------------------------------------------------------------------------------------
# one design in a child process, with its memory watched
# ---------------------------------------------------------------------------------------------------------------
def _tree_rss(pid: int) -> int:
    """Resident bytes of a process and all its descendants (/proc)."""
    kids: dict[int, list[int]] = {}
    for d in os.listdir('/proc'):
        if not d.isdigit():
            continue
        try:
            ppid = int(Path(f'/proc/{d}/stat').read_text().rsplit(')', 1)[1].split()[1])
        except (OSError, IndexError, ValueError):
            continue
        kids.setdefault(ppid, []).append(int(d))
    total, todo = 0, [pid]
    page = os.sysconf('SC_PAGE_SIZE')
    while todo:
        p = todo.pop()
        try:
            total += int(Path(f'/proc/{p}/statm').read_text().split()[1]) * page
        except (OSError, IndexError, ValueError):
            pass
        todo += kids.get(p, [])
    return total


def watch(cmd: list[str], env: dict, log: Path, mem_cap_gb: float, kill_gb: float, timeout_s: float,
          period: float = 1.0) -> dict:
    """Run cmd in its own process group under RLIMIT_AS = mem_cap_gb; sample the tree's RSS every `period` s and kill
    the group above kill_gb or after timeout_s. → {exit, seconds, peak_rss_gb, killed}."""
    cap = int(mem_cap_gb * GB) if mem_cap_gb else None

    def pre():
        os.setsid()
        if cap:
            resource.setrlimit(resource.RLIMIT_AS, (cap, cap))

    t0 = time.time()
    with open(log, 'ab') as fh:
        proc = subprocess.Popen(cmd, env=env, stdout=fh, stderr=subprocess.STDOUT, preexec_fn=pre, cwd=ROOT)
    peak, killed, done = 0, None, threading.Event()

    def stop(sig, _frame):  # the child has its own session: a stopped runner takes its design down with it
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        raise SystemExit(128 + sig)

    old = {sg: signal.signal(sg, stop) for sg in (signal.SIGTERM, signal.SIGINT)} \
        if threading.current_thread() is threading.main_thread() else {}

    def sample():
        nonlocal peak, killed
        while not done.wait(period):
            rss = _tree_rss(proc.pid)
            peak = max(peak, rss)
            why = (f'tree RSS {rss / GB:.1f} GB > {kill_gb} GB' if rss > kill_gb * GB else
                   f'wall time > {timeout_s:.0f} s' if time.time() - t0 > timeout_s else None)
            if why and killed is None:
                killed = why
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

    th = threading.Thread(target=sample, daemon=True)
    th.start()
    try:
        _, status, ru = os.wait4(proc.pid, 0)
    finally:
        for sg, h in old.items():
            signal.signal(sg, h)
    done.set()
    th.join()
    proc.returncode = os.waitstatus_to_exitcode(status)
    return {'exit': proc.returncode, 'seconds': round(time.time() - t0, 1),
            'peak_rss_gb': round(max(peak, ru.ru_maxrss * 1024) / GB, 2), 'killed': killed}


def child(design_id: str, src: Path, out: Path, vision: str, max_seconds: float, part: str = 'ab',
          cad: bool = False, cad_only: bool = False, no_render: bool = False, cad_judge: str = 'session') -> int:
    """In the child process: the workflow's `launch_gate.py run` (or part C's `c-run`) for one design."""
    import faulthandler
    faulthandler.enable()  # a native crash (an OCC segfault) leaves its Python stack in the design's log
    kw = ({'cad': True} if cad else {}) | ({'cad_only': True} if cad_only else {}) \
        | ({'final_render': False} if no_render else {}) | ({'judge': None} if cad_judge == 'none' else {}) or None
    if part == 'c':
        import launch_gate_c as C
        C.MAX_SECONDS = min(C.MAX_SECONDS, max_seconds)
        des = DATA / 'designer'
        res = C.run(design_id, src, des if des.exists() else None, out, vision, job_kwargs=kw)
        print(json.dumps({k: res.get(k) for k in ('id', 'outcome', 'reason', 'seconds')}))
        return 0
    G.MAX_SECONDS = max_seconds
    res = G.run(design_id, src, out, vision, job_kwargs=kw)
    print(json.dumps({k: res.get(k) for k in ('id', 'outcome', 'failing', 'attempts', 'seconds')}))
    return 0


def run_one(design_id: str, run_dir: Path, a, part: str = 'ab') -> dict:
    """Fetch, then the guarded job (part C: the pair) in a watched child. → {result, metrics}."""
    src = DATA / ('c_in' if part == 'c' else 'in') / design_id
    out = run_dir / ('c_out' if part == 'c' else 'out') / design_id
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    try:
        (c_fetch if part == 'c' else fetch)(design_id, src)
    except (SystemExit, subprocess.CalledProcessError) as e:  # the design job never ran: the report shows it
        msg = getattr(e, 'stderr', None) or str(e)
        print(f'{design_id}: fetch failed: {msg}', file=sys.stderr)
    fetch_s = round(time.time() - t0, 1)
    env = os.environ | {
        'REGRESSION_SUITE_DIR': str(run_dir / 'regression_items'),
        'JEWELRY_MODELS': os.environ.get('JEWELRY_MODELS', str(DATA / 'models')),
        # fewer glibc arenas and BLAS threads: less address space under the cap, 4 cores in the container
        'MALLOC_ARENA_MAX': os.environ.get('MALLOC_ARENA_MAX', '2'),
        'OMP_NUM_THREADS': os.environ.get('OMP_NUM_THREADS', '4'),
        'OPENBLAS_NUM_THREADS': os.environ.get('OPENBLAS_NUM_THREADS', '4'),
        'PYTHONUNBUFFERED': '1'}
    cmd = [sys.executable, str(Path(__file__).resolve()), '_child', '--id', design_id, '--src', str(src),
           '--out', str(out), '--vision', a.vision, '--max-seconds', str(a.max_seconds), '--part', part] \
        + (['--cad'] if a.cad else []) + (['--cad-only'] if a.cad_only else []) \
        + (['--no-render'] if a.no_render else []) + ['--cad-judge', a.cad_judge]
    m = watch(cmd, env, run_dir / 'logs' / f"{'c-' if part == 'c' else ''}{design_id}.log", a.mem_cap_gb, a.kill_gb,
              a.kill_after if a.kill_after else a.max_seconds + KILL_AFTER_EXTRA)
    m['fetch_seconds'] = fetch_s
    f = out / 'result.json'
    res = json.loads(f.read_text()) if f.exists() else {
        'id': design_id, 'outcome': 'crashed', 'status': 'crashed', 'failing': [],
        'reason': f"the design process exited {m['exit']} before writing its result"}
    if m['killed']:  # the child was killed by the watchdog: its first-written 'crashed' result says so
        res.update(outcome='crashed', status='crashed', reason=f"killed in-session: {m['killed']}")
        f.write_text(json.dumps(res, indent=1, default=str))
    return {'result': res, 'metrics': m}


# ---------------------------------------------------------------------------------------------------------------
# a shard run → one bundle
# ---------------------------------------------------------------------------------------------------------------
ENGINE_PATHS = ('engine', 'knowledge', 'tools/launch_gate.py', 'tools/launch_gate_c.py')


def engine_tree(rev: str = 'HEAD') -> str | None:
    """The git tree hashes of what a gate job runs (ENGINE_PATHS) at rev: two commits that differ only elsewhere
    (this runner, the docs) run the same gate, so their shards merge. None when rev is not in this clone."""
    r = subprocess.run(['git', 'rev-parse'] + [f'{rev}:{p}' for p in ENGINE_PATHS], cwd=ROOT, capture_output=True,
                       text=True)
    out = r.stdout.split()
    return ' '.join(o[:12] for o in out) if r.returncode == 0 and len(out) == len(ENGINE_PATHS) else None


def _tree_of(b: dict) -> str:
    """A bundle's engine: its recorded tree, else the tree of its commit, else the commit itself."""
    return b.get('engine_tree') or engine_tree(b['engine_sha']) or b['engine_sha']


def engine_sha() -> tuple[str, bool]:
    sha = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(['git', 'status', '--porcelain', '--untracked-files=no', '--',
                                 'engine', 'tools', 'knowledge'], cwd=ROOT,
                                capture_output=True, text=True).stdout.strip())
    return sha, dirty


def bundle_path(run: str, shard: tuple[int, int] | None, bundles: Path = BUNDLES, part: str = 'ab') -> Path:
    name = f'shard-{shard[0]}-of-{shard[1]}.json' if shard else 'subset.json'
    return bundles / run / (f'c-{name}' if part == 'c' else name)


def cad_supported() -> bool:
    """Whether this checkout's run_job has the full-CAD path (its `cad` argument, #334)."""
    import inspect
    sys.path.insert(0, str(ROOT / 'engine'))
    import job
    return 'cad' in inspect.signature(job.run_job).parameters


def run_shard(a, part: str = 'ab') -> Path:
    if a.cad_only and not a.cad:
        raise SystemExit('--cad-only needs --cad')
    if a.cad and not cad_supported():
        raise SystemExit('--cad: this checkout\'s engine/job.run_job has no `cad` argument (the full-CAD path, #334)')
    ids, shard = select(a.shard, a.only, part, a.solo)
    sha, dirty = engine_sha()
    path = Path(a.bundle) if a.bundle else bundle_path(a.run, shard, part=part)
    run_dir = ROOT / 'jobs' / 'launch_gate' / a.run
    (run_dir / 'logs').mkdir(parents=True, exist_ok=True)
    b = json.loads(path.read_text()) if a.resume and path.exists() else {}
    if b and _tree_of(b) != engine_tree():
        raise SystemExit(f"{path}: ran on {b.get('engine_sha')}, this checkout ({sha}) runs another engine: --resume "
                         "needs the same engine")
    b = b or {'kind': KIND_C if part == 'c' else KIND, 'run': a.run, 'shard': list(shard) if shard else None, 'only': a.only or None,
              'engine_sha': sha, 'engine_tree': engine_tree(), 'dirty': dirty, 'vision': a.vision, 'cad': a.cad,
              'cad_only': a.cad_only, 'final_render': not a.no_render, 'cad_judge': a.cad_judge,
              'tripo_calls': 0,
              'host': {'cpus': os.cpu_count(), 'mem_gb': round(os.sysconf('SC_PHYS_PAGES')
                                                               * os.sysconf('SC_PAGE_SIZE') / GB, 1)},
              'limits': {'mem_cap_gb': a.mem_cap_gb, 'kill_gb': a.kill_gb, 'max_seconds': a.max_seconds,
                         'kill_after': a.kill_after or a.max_seconds + KILL_AFTER_EXTRA},
              'ids': ids, 'results': {}, 'metrics': {},
              'started': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    path.parent.mkdir(parents=True, exist_ok=True)
    print(f"{a.run} shard {a.shard or '-'}: {len(ids)} designs on {sha[:9]}{' (dirty)' if dirty else ''}: "
          f"{' '.join(ids)}", flush=True)
    if part == 'c' and any(not d.startswith('H') for d in ids):
        print(f'designer STLs: {len(c_designer())} pairs', flush=True)
    for d in ids:
        if d in b['results']:
            print(f'{d}: done already (--resume)', flush=True)
            continue
        r = run_one(d, run_dir, a, part)
        b['results'][d], b['metrics'][d] = r['result'], r['metrics']
        b['finished'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        path.write_text(json.dumps(b, indent=1, default=str))
        m = r['metrics']
        print(f"{d}: {r['result']['outcome']} {', '.join(r['result'].get('failing') or []) or r['result'].get('reason') or ''} | "
              f"{m['seconds']:.0f} s, peak {m['peak_rss_gb']:.2f} GB{', KILLED ' + m['killed'] if m['killed'] else ''}",
              flush=True)
    if not ids:
        path.write_text(json.dumps(b, indent=1, default=str))
    return path


# ---------------------------------------------------------------------------------------------------------------
# merge the shards → the workflow's report + RESULTS.md
# ---------------------------------------------------------------------------------------------------------------
def load_bundles(paths: list[Path], kind: str = KIND) -> list[dict]:
    files = []
    for p in paths:
        files += sorted(Path(p).glob('*.json')) if Path(p).is_dir() else [Path(p)]
    out = []
    for f in files:
        b = json.loads(f.read_text())
        if b.get('kind') == kind:
            out.append(b | {'_file': str(f)})
    if not out:
        raise SystemExit(f'no shard bundles in {", ".join(map(str, paths))}')
    return out


def merge(paths: list[Path], out: Path, allow_mixed: bool = False, only: str = '') -> dict:
    bs = load_bundles(paths)
    shas = sorted({b['engine_sha'] for b in bs})
    if len({_tree_of(b) for b in bs}) > 1 and not allow_mixed:
        raise SystemExit(f'the shards ran on different engine commits {shas}: the gate needs one commit '
                         '(--allow-mixed to merge anyway, for a look only)')
    if len({bool(b.get('cad')) for b in bs}) > 1 and not allow_mixed:
        raise SystemExit('some shards ran with --cad and some without: one construction path per gate run')
    results, metrics, owner = {}, {}, {}
    for b in sorted(bs, key=lambda b: b.get('finished') or ''):  # a later re-run of a design wins
        for d, r in b['results'].items():
            results[d], metrics[d], owner[d] = r, b['metrics'].get(d, {}), b['_file']
    pl = G.plan()
    want = set(G.runnable_ids(pl, only))
    pl['designs'] = [d for d in pl['designs'] if not only or d['id'] in want]
    missing = sorted(want - set(results))
    ns = {tuple(b['shard'])[1] for b in bs if b.get('shard')}
    have = sorted(tuple(b['shard']) for b in bs if b.get('shard'))
    rdir = out / 'results'
    for d, r in results.items():
        (rdir / d).mkdir(parents=True, exist_ok=True)
        (rdir / d / 'result.json').write_text(json.dumps(r | {'seconds': r.get('seconds')}, indent=1, default=str))
    os.environ['GITHUB_SHA'] = shas[0] if len(shas) == 1 else '+'.join(s[:9] for s in shas)
    res = G.report(pl, rdir, out)
    meta = {'shas': shas, 'dirty': any(b.get('dirty') for b in bs), 'bundles': [b['_file'] for b in bs],
            'shards': have, 'n': sorted(ns), 'missing': missing, 'vision': sorted({b['vision'] for b in bs}),
            'host': bs[0].get('host'), 'limits': bs[0].get('limits'), 'run': sorted({b['run'] for b in bs}),
            'partial': bool(only) or any(b.get('only') for b in bs), 'cad': any(b.get('cad') for b in bs)}
    timings = {'engine_sha': os.environ['GITHUB_SHA'], 'designs': {
        d: {'seconds': m.get('seconds'), 'peak_rss_gb': m.get('peak_rss_gb'), 'outcome': results[d]['outcome']}
        for d, m in sorted(metrics.items())}}
    (out / 'timings.json').write_text(json.dumps(timings, indent=1))
    (out / 'RESULTS.md').write_text(results_md(res, metrics, meta))
    (out / 'merge.json').write_text(json.dumps(meta, indent=1))
    if missing:
        print(f'WARNING: {len(missing)} runnable designs have no result in these bundles (counted as crashed): '
              f'{" ".join(missing)}', file=sys.stderr)
    return res | {'merge': meta}


def results_md(res: dict, metrics: dict, meta: dict) -> str:
    """analysis/launch_gate/RESULTS.md's format: verdict, the part table, what passed, the blockers largest first,
    then every design with its wall time and peak memory. The 'what it means' column is the coordinator's to write."""
    a, b = res['parts']['A'], res['parts']['B']
    sha = ', '.join(f'`{s[:7]}`' for s in meta['shas']) + (' (uncommitted engine changes)' if meta['dirty'] else '')
    rows = res['results']
    passed = [r['id'] for r in rows if r['outcome'] == 'pass']
    tot = sum(m.get('seconds') or 0 for m in metrics.values())
    peak = max((m.get('peak_rss_gb') or 0 for m in metrics.values()), default=0)
    L = ['# Launch gate: current numbers', '',
         f"**Verdict: {res['verdict']} ({'partial ' if meta['partial'] else ''}in-session run "
         f"{', '.join(meta['run'])}: {len(meta['bundles'])} bundle(s)"
         f"{' of ' + '/'.join(map(str, meta['n'])) if meta['n'] else ''}, {len(metrics)} designs reported).** "
         f"`tools/launch_gate_local.py` in Claude sessions ({meta['host']['cpus']} cores, {meta['host']['mem_gb']} GB; "
         f"address-space cap {meta['limits']['mem_cap_gb']} GB, kill at {meta['limits']['kill_gb']} GB), engine {sha}, "
         f"{res['at']}. Construction: {'full CAD (--cad)' if meta.get('cad') else 'mesh path'}. "
         f"Judge: {', '.join(meta['vision'])}. Cached meshes only: 0 Tripo calls, 0 credits. "
         f"Total design time {tot / 3600:.1f} h, peak memory {peak:.1f} GB.", '']
    if meta['missing']:
        L += [f"**Missing shards:** {len(meta['missing'])} runnable designs have no result yet and count as crashed: "
              f"{', '.join(meta['missing'])}.", '']
    L += ['| Part | Designs | Pass | Escalated | Not runnable | Failures | Verdict |',
          '|---|---|---|---|---|---|---|']
    for name, p, extra in (('A: stratified hard benchmark', a, ''),
                           ('B: fresh never-seen set', b, f" ({b['assembled']} assembled)")):
        L.append(f"| {name}{extra} | {p['designs']} | **{p['pass']}** | {p['escalated']} | "
                 f"{p['not_runnable']} | **{p['failures']}** | {'PASS' if p['passed'] else 'FAIL'} |")
    L += ['', f"**Passed (delivered, every check green):** {', '.join(passed) or 'none'}."
          + (f" Crashed: {', '.join(r['id'] for r in rows if r['outcome'] == 'crashed')}."
             if any(r['outcome'] == 'crashed' for r in rows) else ''), '',
          '## What blocks it, largest first', '', '| # | Blocker | Designs | What it means |', '|---|---|---|---|']
    groups: dict[str, list[dict]] = {}
    for r in rows:
        if r['outcome'] in G.FAILURES:
            for k in (r.get('failing') if r['outcome'] == 'escalated' and r.get('failing') else [r['outcome']]):
                groups.setdefault(k if r['outcome'] == 'escalated' else r['outcome'], []).append(r)
    for i, (k, rs) in enumerate(sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])), 1):
        why = '; '.join(dict.fromkeys(str(r.get('reasons', {}).get(k) or r.get('reason') or '')[:160]
                                      for r in rs if r.get('reasons', {}).get(k) or r.get('reason')))
        L.append(f"| {i} | **`{k}`** | {len(rs)}: {', '.join(r['id'] for r in rs)} | {why or '—'} |")
    if not groups:
        L.append('| — | none | 0 | |')
    L += ['', '## Per design', '',
          '| Design | Part | Piece | Outcome | First failing | Final failing | Escalation run | Attempts | Wall s | '
          'Peak GB |', '|---|---|---|---|---|---|---|---|---|---|']
    for r in rows:
        m = metrics.get(r['id'], {})
        L.append(f"| {r['id']} | {r['part']} | {r['piece']} | {r['outcome']} | "
                 f"{', '.join(r.get('first_failing') or []) or '—'} | "
                 f"{', '.join(r.get('failing') or []) or (r.get('reason') or '—')} | "
                 f"{', '.join(r.get('escalation') or []) or '—'} | {r.get('attempts', '—')} | "
                 f"{m.get('seconds', '—')} | {m.get('peak_rss_gb', '—')} |")
    return '\n'.join(L) + '\n'


# ---------------------------------------------------------------------------------------------------------------
# part C: merge, and the judge inputs for the one dispatched real-judge step (tools/launch_gate_judge.py)
# ---------------------------------------------------------------------------------------------------------------
JUDGMENT_FILES = {'judgments.json': 'JUDGMENTS', 'render_judgments.json': 'RENDER_JUDGMENTS',
                  'ab_judgments.json': 'AB_JUDGMENTS'}


def c_merge(paths: list[Path], out: Path, judgments: Path | None = None, allow_mixed: bool = False,
            only: str = '') -> dict:
    """Part C shard bundles → PART_C_REPORT.md + part_c.json (launch_gate_c.report). With `judgments`, the three
    judgment files there (the dispatched real-judge step's output) replace the recorded ones of
    analysis/launch_gate/part_c for this report."""
    import launch_gate_c as C
    bs = load_bundles(paths, KIND_C)
    shas = sorted({b['engine_sha'] for b in bs})
    if len({_tree_of(b) for b in bs}) > 1 and not allow_mixed:
        raise SystemExit(f'the part C shards ran on different engine commits {shas}')
    results, metrics = {}, {}
    for b in sorted(bs, key=lambda b: b.get('finished') or ''):
        results |= b['results']
        metrics |= b['metrics']
    rdir = out / 'results'
    for d, r in results.items():
        (rdir / d).mkdir(parents=True, exist_ok=True)
        (rdir / d / 'result.json').write_text(json.dumps(r, indent=1, default=str))
    if judgments:
        for name, attr in JUDGMENT_FILES.items():
            if (Path(judgments) / name).exists():
                setattr(C, attr, Path(judgments) / name)
    pl = C.plan()
    if only:
        want = set(c_runnable_ids(only))
        pl['pairs'] = [r for r in pl['pairs'] if r['id'] in want]
    os.environ['GITHUB_SHA'] = shas[0] if len(shas) == 1 else '+'.join(s[:9] for s in shas)
    res = C.report(pl, rdir, out)
    (out / 'timings_c.json').write_text(json.dumps({'engine_sha': os.environ['GITHUB_SHA'], 'designs': {
        d: {'seconds': m.get('seconds'), 'peak_rss_gb': m.get('peak_rss_gb'), 'outcome': results[d].get('outcome')}
        for d, m in sorted(metrics.items())}}, indent=1))
    missing = sorted({r['id'] for r in pl['pairs'] if r['runnable']} - set(results))
    if missing:
        print(f'WARNING: {len(missing)} runnable pairs have no result (counted as crashed): {" ".join(missing)}',
              file=sys.stderr)
    return res


def c_pack(run: str, out_zip: Path, only: str = '', cdir: Path | None = None, c_in: Path | None = None) -> dict:
    """What the real judge reads, for every compared pair of an in-session part C run: the photo, each side's
    metal-only views (fidelity: photo + up to 4 views; render: the hero view) and the blind A/B sheet. No file
    name says which side is the engine: sides are folders x/ and y/ in the A/B order, and the order key stays here
    (ab_judge.order). → the manifest."""
    import zipfile
    import ab_judge as A
    import launch_gate_c as C
    cdir = cdir or ROOT / 'jobs' / 'launch_gate' / run / 'c_out'
    c_in = c_in or DATA / 'c_in'
    want = set(c_runnable_ids(only)) if only else None
    rows = {r['id']: r for r in C.plan()['pairs']}
    man = {'run': run, 'engine_sha': engine_sha()[0], 'pairs': {}}
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_zip, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(cdir.glob('*/result.json')):
            r = json.loads(f.read_text())
            pid, d = r['id'], f.parent
            if want is not None and pid not in want or not (r.get('engine') or {}).get('render'):
                continue
            photo = c_in / pid / rows[pid]['source']['photo']
            key = A.order(pid)
            ent = {'photo': f'{pid}/photo{photo.suffix}', 'sides': {}}
            z.write(photo, ent['photo'])
            for slot, label in (('x', key['A']), ('y', key['B'])):  # x = sheet A, y = sheet B
                side = r.get(label) or {}
                files = (side.get('render') or {}).get('files') or []
                if not files:
                    continue
                rd = d / ('render_engine' if label == 'engine' else 'render_designer')
                names = []
                for i, fn in enumerate(files[:4]):
                    arc = f'{pid}/{slot}/view{i}{Path(fn).suffix}'
                    z.write(rd / fn, arc)
                    names.append(arc)
                ent['sides'][slot] = {'views': names, 'hero': names[0], 'record_as': f'{pid}:{label}',
                                      'house': label == 'engine'}
            ab = (r.get('ab') or {}).get('sheet')
            if ab and (d / 'sheets' / ab).exists():
                ent['ab'] = f'{pid}/ab.jpg'
                z.write(d / 'sheets' / ab, ent['ab'])
            man['pairs'][pid] = ent
        z.writestr('manifest.json', json.dumps(man, indent=1))
    return man


# ---------------------------------------------------------------------------------------------------------------
def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description='The launch gate (parts A/B) inside Claude sessions.')
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('plan', help='the shard split')
    p.add_argument('--shards', type=int, default=5)
    p.add_argument('--only', default='')
    p.add_argument('--solo', action='store_true', help='each heavy design alone in its shard')
    f = sub.add_parser('fetch', help='cached meshes + photos over REST')
    f.add_argument('--shard')
    f.add_argument('--only', default='')
    f.add_argument('--solo', action='store_true')
    run_args = argparse.ArgumentParser(add_help=False)
    r = run_args
    r.add_argument('--shard', help='i/n, e.g. 2/5')
    r.add_argument('--solo', action='store_true', help='the split of plan --solo (use the same in every session)')
    r.add_argument('--only', default='', help='these ids only (space or comma separated)')
    r.add_argument('--run', required=True, help='a run name, the same in every session (e.g. r18)')
    r.add_argument('--bundle', help=f'bundle file (default {BUNDLES.relative_to(ROOT)}/<run>/shard-i-of-n.json)')
    r.add_argument('--resume', action='store_true', help='skip the designs the bundle already has')
    r.add_argument('--vision', choices=('recorded',), default='recorded',
                   help='recorded judgments only (the launch run with the live judge needs the API secret)')
    r.add_argument('--mem-cap-gb', type=float, default=13.0, help='RLIMIT_AS per design (0 = none)')
    r.add_argument('--kill-gb', type=float, default=14.0, help='kill the design above this tree RSS')
    r.add_argument('--max-seconds', type=float, default=G.MAX_SECONDS, help='no new attempt after this')
    r.add_argument('--kill-after', type=float, default=0,
                   help=f'kill a design after this wall time (default max-seconds + {KILL_AFTER_EXTRA // 3600} h)')
    r.add_argument('--cad', action='store_true', help='the full-CAD path: run_job(cad=True), #334')
    r.add_argument('--cad-only', action='store_true',
                   help='with --cad: a CAD failure fails the attempt, no mesh-path fallback (run_job cad_only)')
    r.add_argument('--no-render', action='store_true',
                   help='no catalogue render: an attempt that passes the other checks ends render_pending '
                        '(guarded_job final_render=False; the scoreboard before GPU renders)')
    r.add_argument('--cad-judge', choices=('session', 'none'), default='session',
                   help="the CAD path's photo-vs-CAD judge (run_job judge): none = no compare loop in the job (the "
                        "scoreboard renders the compare sheets afterwards for the independent judge, R2)")
    sub.add_parser('run', parents=[run_args], help='the guarded jobs of one shard (or --only) → a shard bundle')
    m = sub.add_parser('merge', help='shard bundles → launch_gate.json, LAUNCH_GATE_REPORT.md, RESULTS.md')
    m.add_argument('bundles', nargs='+')
    m.add_argument('--out', required=True)
    m.add_argument('--only', default='', help='report on these ids only (a partial run)')
    m.add_argument('--allow-mixed', action='store_true')
    for name, hlp in (('c-plan', 'part C: the shard split of the pairs'),
                      ('c-fetch', 'part C: cached meshes, photos and the designer STLs over REST')):
        x = sub.add_parser(name, help=hlp)
        x.add_argument('--shards', type=int, default=5)
        x.add_argument('--shard')
        x.add_argument('--only', default='')
        x.add_argument('--solo', action='store_true')
    cr = sub.add_parser('c-run', parents=[run_args], help='part C pairs of one shard → a c-shard bundle')
    cm = sub.add_parser('c-merge', help='part C shard bundles → PART_C_REPORT.md, part_c.json')
    cm.add_argument('bundles', nargs='+')
    cm.add_argument('--out', required=True)
    cm.add_argument('--judgments', help='a folder with the real-judge step output (judgments.json, ...)')
    cm.add_argument('--only', default='')
    cm.add_argument('--allow-mixed', action='store_true')
    ck = sub.add_parser('c-pack', help='part C: the judge inputs (zip + manifest) for the dispatched judge step')
    ck.add_argument('--run', required=True)
    ck.add_argument('--out', required=True)
    ck.add_argument('--only', default='')
    c = sub.add_parser('_child')
    c.add_argument('--id', required=True)
    c.add_argument('--src', required=True)
    c.add_argument('--out', required=True)
    c.add_argument('--vision', default='recorded')
    c.add_argument('--max-seconds', type=float, default=G.MAX_SECONDS)
    c.add_argument('--part', choices=('ab', 'c'), default='ab')
    c.add_argument('--cad', action='store_true')
    c.add_argument('--cad-only', action='store_true')
    c.add_argument('--no-render', action='store_true')
    c.add_argument('--cad-judge', default='session')
    a = ap.parse_args(argv)
    if a.cmd == 'plan':
        ids = G.runnable_ids(G.plan(), a.only)
        cost, hv = costs(), heavy_ids()
        for i, s in enumerate(shard_ids(ids, a.shards, cost, hv, a.solo), 1):
            est = sum(cost.get(d, DEFAULT_COST) for d in s) / 3600
            print(f'{i}/{a.shards}: {len(s)} designs, ~{est:.1f} h: '
                  f'{" ".join(d + ("*" if d in hv else "") for d in s)}')
        print('* pavé-heavy (one per shard; analysis/launch_gate/local_timings.json `heavy`)')
    elif a.cmd == 'fetch':
        for d in select(a.shard, a.only, solo=a.solo)[0]:
            print(d, [str(x.relative_to(ROOT)) for x in fetch(d, DATA / 'in' / d)])
    elif a.cmd == 'run':
        print(run_shard(a))
    elif a.cmd == 'c-plan':
        ids = c_runnable_ids(a.only)
        for i, sh in enumerate(shard_ids(ids, a.shards, costs(TIMINGS_C), heavy_ids(TIMINGS_C), a.solo), 1):
            print(f'{i}/{a.shards}: {len(sh)} pairs: {" ".join(sh)}')
    elif a.cmd == 'c-fetch':
        ids = select(a.shard, a.only, 'c', a.solo)[0]
        for d in ids:
            print(d, [str(x.relative_to(ROOT)) for x in c_fetch(d, DATA / 'c_in' / d)])
        if any(not d.startswith('H') for d in ids):
            print('designer STLs:', len(c_designer()))
    elif a.cmd == 'c-run':
        print(run_shard(a, 'c'))
    elif a.cmd == 'c-merge':
        res = c_merge([Path(x) for x in a.bundles], Path(a.out), Path(a.judgments) if a.judgments else None,
                      a.allow_mixed, a.only)
        print((Path(a.out) / 'PART_C_REPORT.md').read_text())
        return 0 if res['verdict'] == 'PASS' else 1
    elif a.cmd == 'c-pack':
        man = c_pack(a.run, Path(a.out), a.only)
        print(f"{a.out}: {len(man['pairs'])} pairs")
    elif a.cmd == 'merge':
        res = merge([Path(x) for x in a.bundles], Path(a.out), a.allow_mixed, a.only)
        print((Path(a.out) / 'RESULTS.md').read_text())
        return 0 if res['verdict'] == 'PASS' else 1
    else:
        return child(a.id, Path(a.src), Path(a.out), a.vision, a.max_seconds, a.part, a.cad, a.cad_only,
                     a.no_render, a.cad_judge)
    return 0


if __name__ == '__main__':
    sys.exit(main())
