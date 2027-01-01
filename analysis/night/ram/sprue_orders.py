"""The ram's sprue plan with its rods united in several orders. A plan that passes in one order only is luck: near the limit of .5 mm3 the answer turns with the order.

    cd analysis/opus_sculptor_ram && PYTHONPATH=../../engine:. python -P ../night/ram/sprue_orders.py solid|hollow <casting.stl> [0 1 2 3]

The casting is the signed STL (mm, as worn): agent/pieces/met547771/build.py <photo> <folder> makes both; the lightweight one is "hollow". 0 is the order of metal.FEEDERS
itself, every other number a seed. About 4 minutes and 9 GB an order: nothing beside it. Ends with 1 when an order does not pass.

Seen on 1 January 2027: one light casting, same volume to .001 mm3, same five sprues. From the field the STL was written from: pass, pass. From the signed STL: warn
(1.85 mm3 at the right horn), warn (1.15). So the order of the vertices alone turns the answer too."""
import gc
import random
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

import castability  # noqa: E402
import metal  # noqa: E402
from agent.pieces.met547771 import build  # noqa: E402


def main(kind, stl, *seeds):
    cast = trimesh.load(stl, process=False)
    cast = trimesh.Trimesh(cast.vertices @ build.TURN + build.ORIGIN, cast.faces, process=True)      # as worn -> the sculptor's own frame, where FEEDERS stand
    named, bad = metal.FEEDERS, 0
    for seed in map(int, seeds or (0, 1, 2, 3)):
        metal.FEEDERS = random.Random(seed).sample(named, len(named)) if seed else named
        tree, _ = metal.fed(cast, kind)
        flow = castability.analyse(tree.triangles, kind='pendant', karat=18, scale=1.0)[0]['checks']['flow']
        del tree
        gc.collect()
        bad += flow['verdict'] != 'pass'
        print(kind, 'order', seed, flow['verdict'], [(np.round(m['centre'], 1).tolist(), m['mass_volume_mm3']) for m in flow['isolated_masses'] if m['mass_volume_mm3'] > .15], flush=True)
    return int(bad > 0)


if __name__ == '__main__':
    if len(sys.argv) < 3 or sys.argv[1] not in ('solid', 'hollow'):
        raise SystemExit(__doc__)
    raise SystemExit(main(*sys.argv[1:]))
