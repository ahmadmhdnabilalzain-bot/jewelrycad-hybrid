"""Everything a signing asks of this bangle that can be asked before it: the whole, then each of the eleven castings alone.

    .venv/bin/python -u agent/pieces/rehearsal_r5/full_check.py [standard] [light]      # from the repository's root; nothing heavy beside it (16 GB)

One line per answer, each with the seconds so far. A signing takes an hour; what fails here fails there.
"""
import gc
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'engine'), str(Path(__file__).parent)]
import build  # noqa: E402
import castability  # noqa: E402
import export  # noqa: E402
import final_check  # noqa: E402
import numpy as np  # noqa: E402
from bench import checklist, closures, facets, machines, nicks, setter, shown_loss, split  # noqa: E402

PHOTO = ROOT / 'data/proof/in/rehearsal_r5/photo'
GOLD = .01558                                       # g a mm3, 18k yellow
START = time.time()


def say(*a) -> None:
    print(*a, f'[{time.time() - START:.0f} s]', flush=True)


def ask(name: str, question) -> None:
    try:
        say(name, question())
    except Exception:
        traceback.print_exc()
        say(name, 'RAISED')
    gc.collect()


def one_casting(name: str, mesh, stones: list, order, expected) -> str:
    clean, pegs = export.clean_for_stl(mesh, bodies=1)
    surface = final_check._surface(mesh)
    hollow, feather = final_check.check_hollow_walls(mesh, surface, expected, stones), final_check.check_feather_edges(mesh, surface)
    cast, _ = castability.analyse(clean.triangles, kind='bracelet', karat=18, scale=1.0)
    table = machines.table(clean, order)
    return (f'{mesh.volume * GOLD:.2f} g, pegs {pegs["rods"]}, hollow {hollow.status} {hollow.value or ""} {hollow.where or ""}, feather {feather.status} {feather.where or ""}, '
            f'casting refuses {checklist.casting_failures(cast)}, feeders {cast["checks"]["flow"].get("hot_spot_grid")}, '
            f'printers {sum(v["answer"] == "yes" for v in table["printers"].values())}, no route {machines.no_route(table)}, '
            f'facets p95 {np.percentile(facets._graded(clean)[0], 95):.2f}, nicks {[(round(n["depth_mm"], 3), n["at"]) for n in nicks.find(clean)[:3]]}')


def main(weights: list) -> None:
    built = {}
    for w in weights:
        p = built[w] = build.build(PHOTO, light=w == 'light')
        say('==', w, 'built', round(p.metal.volume * GOLD, 2), 'g,', len(p.stones), 'stones,', len(p.castings), 'castings')
        clean, pegs = export.clean_for_stl(p.metal, bodies=p.order.bodies)
        say('pegs', pegs['rods'], 'facets p95', round(float(np.percentile(facets._graded(clean)[0], 95)), 2))
        ask('assembly', lambda: checklist.assembly_failures(p.order, p.assembly))
        ask('closures', lambda: closures.check(p.metal, p.order, p.assembly, p.findings, p.castings))
        ask('split', lambda: [(r.kind, r.why[:200]) for r in split.needed(p) if r.kind != 'bought'])
        ask('setter', lambda: setter.problems(clean, p.stones, None, setter.room(clean, p.stones, None))[0])
        order = checklist.Order('bracelet', '18k', 'yellow', bodies=1, bangle=True)
        expected = checklist.expected(order, None)
        for name, mesh, *_ in p.castings:
            ask('  part ' + name, lambda: one_casting(name, mesh, list(p.stones), order, expected))
    if len(built) == 2:
        ask('loss seen in the light one', lambda: [x.report() for x in shown_loss.find(built['standard'], built['light'])])
    print('END')


if __name__ == '__main__':
    main(sys.argv[1:] or ['standard', 'light'])
