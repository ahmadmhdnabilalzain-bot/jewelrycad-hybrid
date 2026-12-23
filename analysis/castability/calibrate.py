"""Calibration run of engine/castability.py on every training STL (release training-data-v1) and the 7 raw
Tripo GLBs (release phase0-tripo). Heavy: run it in the cloud, never on the laptop.

usage: uv run python analysis/castability/calibrate.py <data_dir> [--jobs 2] [--only NAME ...] [--repaired] [--karat 22] [--shard K/N]
<data_dir> holds designer/ originals/ extracted/ (the unzipped training zips; the mermaid .rar unpacked with unar)
and tripo/ (H*.glb plus the H*.json score files, whose ai_scale_factor gives the GLB → mm scale).
Each file runs in its own process (manifold3d can crash on hostile input). Writes out/<name>.json per file,
out/summary.json, and heatmaps for the files listed in HEATMAPS. With --karat K the reports go to out_<K>k/ with
the SOFT_KARAT warnings (issue #34); compare them with out/ using karat_check.py."""
import argparse
import glob
import hashlib
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parents[1] / 'engine'
OUT = HERE / 'out'
REPAIRED = False

# piece type per file, from the analyses in analysis/*/notes.md; None = ring (auto-detect the finger hole)
KIND = {
    '1 KOCANLi': 'pendant', '20': 'figurative parts', '50': 'necklace', '51': 'necklace', '91': 'bracelet',
    'EE1': 'bangle', 'EE2': 'bangle', 'TAKIM 6': 'bangle', '12#10010P': 'earring', 'GLBR-0013': 'bracelet',
    'GLBR-0020': 'bracelet', 'GLBR-0031': 'bracelet', 'GPD-0006': 'pendant', '3alola-earning1': 'pendant',
    '3alola-earning1-without': 'pendant', '02': 'ring head', '122': 'earring',
    '122 with casting supports, printing supports': 'earring + sprue tree',
    'H4': 'bracelet', 'H5': 'necklace', 'H7': 'earring',
}
HEATMAPS = {'011', '1 (158)', '03', '12#10010P', '122', 'H1', 'EE1', 'dragon', '91'}


def files(data):
    out = sorted(glob.glob(f'{data}/designer/*.stl')) + sorted(glob.glob(f'{data}/originals/*.stl'))
    out += sorted(glob.glob(f'{data}/extracted/**/*.stl', recursive=True))
    return out


def run_one(path, scale=None, kind=None, png=False, karat=None):
    name = Path(path).stem
    src = repr(path)
    pre = ''
    if REPAIRED:
        # as engine/pipeline.py does it: repair.repair (floor off for designer files), then analyse kind=None
        pre = (f"import repair as R, numpy as np\n"
               f"m, _ = R.repair(R.load_mesh({path!r}), floor=False)\n"
               f"src = np.asarray(m.triangles)\n")
        src, kind, scale = 'src', None, 1.0
    code = (f"import sys, json; sys.path.insert(0, {str(ENGINE)!r}); import castability as C\n" + pre +
            f"rep, F = C.analyse({src}, kind={kind!r}, scale={scale!r}, karat={karat!r}, designer_file=True)\n"
            f"rep['file'] = rep.get('file') or {path!r}\n"
            f"json.dump(rep, open({str(OUT / (name + '.json'))!r}, 'w'), indent=1, default=C._json_default)\n"
            f"if F is not None and {png!r}: C.heatmap(F, {str(OUT / (name + '_heat.png'))!r}, {name!r})\n")
    r = subprocess.run([sys.executable, '-I', '-W', 'ignore', '-c', code], capture_output=True, text=True)
    if r.returncode:
        err = (r.stderr.strip().splitlines() or [f'rc={r.returncode}'])[-1]
        json.dump({'file': path, 'verdict': 'error', 'error': err}, open(OUT / (name + '.json'), 'w'))
    return name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('data')
    ap.add_argument('--jobs', type=int, default=2)
    ap.add_argument('--only', nargs='*')
    ap.add_argument('--repaired', action='store_true',
                    help='run engine/repair.py first, as the Phase 1 pipeline does; writes out_repaired/ (no Tripo)')
    ap.add_argument('--karat', type=int, default=None)
    ap.add_argument('--shard', default=None, help="K/N: run every N-th file (by size, largest first) from K")
    a = ap.parse_args()
    global OUT, REPAIRED
    if a.repaired:
        OUT, REPAIRED = HERE / 'out_repaired', True
    if a.karat:
        OUT = OUT.parent / (OUT.name + f'_{a.karat}k')
    OUT.mkdir(exist_ok=True)
    jobs, seen = [], {}
    for f in files(a.data):
        h = hashlib.md5(open(f, 'rb').read()).hexdigest()
        name = Path(f).stem
        if h in seen:
            print(f'duplicate: {f} = {seen[h]}')
            continue
        seen[h] = f
        jobs.append((f, None, KIND.get(name, None), name in HEATMAPS and not a.karat, a.karat))
    for g in [] if REPAIRED else sorted(glob.glob(f'{a.data}/tripo/H*.glb')):
        name = Path(g).stem
        sc = json.load(open(g[:-4] + '.json'))['ai_scale_factor']
        jobs.append((g, sc, KIND.get(name, 'ring'), name in HEATMAPS and not a.karat, a.karat))
    if a.only:
        jobs = [j for j in jobs if Path(j[0]).stem in a.only]
    if a.shard:
        k, n = map(int, a.shard.split('/'))
        jobs = sorted(jobs, key=lambda j: -os.path.getsize(j[0]))[k::n]
    with ThreadPoolExecutor(a.jobs) as ex:
        for name in ex.map(lambda j: run_one(*j), jobs):
            r = json.load(open(OUT / (name + '.json')))
            print(name, r['verdict'], {k: v['verdict'] for k, v in r.get('checks', {}).items()}, r.get('seconds'),
                  flush=True)


if __name__ == '__main__':
    main()
