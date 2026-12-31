"""Our pieces the casting check refuses today, each with its place and measure. A mended piece turns its test red: take
its line out then. No piece's record is touched to make this green.

Run from engine/: PYTHONPATH=. python -P test_known_refused.py"""

import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path += [str(HERE / 'bench'), str(HERE.parent / 'tools')]

import numpy as np                                                              # noqa: E402
import yaml                                                                     # noqa: E402
from PIL import Image                                                           # noqa: E402

import bench_exam                                                               # noqa: E402
import final_check as F                                                         # noqa: E402

FEATHER = F.check_feather_edges
# piece: (check, its measure in mm of feather, where)
KNOWN = {
    'sunflower': (FEATHER, 2.08, (-5.17, -4.84, 10.47)),       # 0.03 thick
    'panther': (FEATHER, 2.08, (-4.24, -0.35, 7.61)),          # 0.05 thick
    'rehearsal_r2': (FEATHER, 4.23, (-1.40, -23.14, -0.48)),   # 0.06 thick
    'met446732': (FEATHER, 1.26, (-25.32, -22.67, -2.02)),     # a reeding fin 0.07 thick
    'rg158': (FEATHER, 1.00, (-1.82, 1.71, 9.23)),             # a wire bore breaking the face, 0.01
}


def photo(name: str, folder: Path, tmp: Path) -> Path | None:
    if name == 'met446732':                                    # its build takes none; a stand-in would be refused
        return None
    row = {r['id']: r for r in bench_exam.P.load_set(bench_exam.KNOWN)}.get(name)
    if row is None and (folder / 'photo.yaml').exists():
        row = yaml.safe_load((folder / 'photo.yaml').read_text())
    if row is None:                                            # a piece drawn from a brief: no photo is read
        Image.new('RGB', (800, 800), 'white').save(tmp / 'blank.png')
        return tmp / 'blank.png'
    return bench_exam.P.fetch_file(row['photo'], bench_exam.P.DATA / 'in' / name)


def refused(name: str) -> None:
    check, measure, where = KNOWN[name]
    folder = HERE.parent / 'agent' / 'pieces' / name
    with tempfile.TemporaryDirectory() as tmp:
        metal = bench_exam.load_build(folder)(photo(name, folder, Path(tmp))).metal
    surface = F._surface(metal)
    got = check(metal, surface)
    assert got.status == F.FAIL, f'{name} now passes {got.name}: take its line out of KNOWN'
    # a piece with mirrored faults may name either side, so the place is compared without its signs
    at = np.array(got.where.strip('()').split(','), float)
    assert abs(got.value - measure) < .1 and np.abs(np.abs(at) - np.abs(where)).max() < .5, \
        f'{name}: the worst place moved: {got.value:.2f} at {got.where}, listed {measure} at {where}'


def one(name: str) -> bool:
    try:
        refused(name)
        print(f'test_{name}_is_known_refused ok', flush=True)
        return True
    except AssertionError as e:
        print(f'test_{name}_is_known_refused FAILED {e}', flush=True)
        return False


if __name__ == '__main__':
    if sys.argv[1:]:
        sys.exit(0 if all([one(name) for name in sys.argv[1:]]) else 1)
    # each piece in a run of its own, two at a time: one after the other takes 20 minutes, three need more than a CI machine's memory
    with ThreadPoolExecutor(2) as pool:
        codes = list(pool.map(lambda name: subprocess.run([sys.executable, '-P', __file__, name]).returncode, KNOWN))
    sys.exit(1 if any(codes) else 0)
