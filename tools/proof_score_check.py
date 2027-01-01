"""One delivery judged, in a process of its own (tools/proof_score.py starts it after proof_score_build.py): castable,
machines and weights from the delivered files, and the readers' pack. This process never imports the agent's code.

The metal judged is the metal of the delivered STL, read from disk. What an STL cannot hold (which stone is which, claws
as pushed over, enamel, bought parts, the camera) comes as plain data from the run of the delivered build.py, and that
run is held to the delivered files: a build that does not give this STL and these stones is a failure, not a source.
Nothing the agent wrote about the result (sign_off.json, grams, verdicts) is believed; it is only compared.
"""
from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'tools')]

import numpy as np  # noqa: E402

import bench_exam  # noqa: E402
import export  # noqa: E402
import final_check  # noqa: E402
import proof_run  # noqa: E402
import proof_score_piece  # noqa: E402
import seats  # noqa: E402
import weight  # noqa: E402
from bench import judging, machines, split, stone_plan, versions  # noqa: E402

VERSIONS = ('standard', 'lightweight')
SAME_VOLUME = 0.005          # share: the STL is the built metal cleaned for export, never more than this apart
SAME_EXTENT_MM = 0.1
SAME_PLACE_MM = 0.05         # a stone of the build and of the manifest
SAME_GRAMS = 0.01            # g: the record's weight against the STL's own
SAME_SIZE_MM = 0.02          # a stone's own dimensions, build against manifest
OUTSIDE = 0.005              # share of the lighter metal that may lie outside the standard one
DESIGN = 'scored'            # never the build's own name: it becomes a path when the sign-off writes its files
SHOWN = 3                    # failing lines carried into the table


class Refused(Exception):
    """The delivery does not hold what it must; the message is the reason printed for this photo."""


def one_file(folder: Path, pattern: str) -> Path:
    if (whole := split.whole_file(folder, pattern)) is not None:
        return whole
    found = sorted(folder.glob(pattern))
    if len(found) != 1:
        raise Refused(f'{folder.name}/: {len(found)} files match {pattern}, one is needed')
    return found[0]


def record_of(delivery: Path) -> dict:
    """versions.json as the agent wrote it (bench.versions.two_versions)."""
    path = delivery / 'versions.json'
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        raise Refused(f'versions.json is missing or not JSON ({type(error).__name__})') from error
    if not isinstance(data, dict) or not isinstance(data.get('standard'), dict):
        raise Refused('versions.json has no "standard" block')
    return data


def _same_stone(built, delivered) -> bool:
    """Everything a setter orders and sets by."""
    if (built.shape, built.material, built.setting) != (delivered.shape, delivered.material, delivered.setting):
        return False
    if len(built.dims) != len(delivered.dims) or not np.abs(np.subtract(built.dims, delivered.dims)).max() <= SAME_SIZE_MM:
        return False
    turn = np.dot(built.direction, delivered.direction) / np.linalg.norm(built.direction) / np.linalg.norm(delivered.direction)
    return bool(np.linalg.norm(np.subtract(built.position, delivered.position)) <= SAME_PLACE_MM and turn > 0.999)


def same_stones(built: list, delivered: list | None) -> None:
    if len(built) != len(delivered or []):
        raise Refused(f'the build has {len(built)} stones, the delivered manifest {len(delivered or [])}')
    left = list(delivered or [])
    for stone in built:
        found = next((i for i, other in enumerate(left) if _same_stone(stone, other)), None)
        if found is None:
            raise Refused(f'the delivered manifest has no {stone.shape} of {stone.dims} where the build sets one')
        left.pop(found)


def as_exported(piece) -> list:
    """The build's stones as the export writes them: an unsaid 'diamond' takes the order's stone."""
    return stone_plan.marked(piece.stones, piece.order.stone, piece.order.before_casting)


def same_metal(built, delivered) -> None:
    volume = abs(delivered.volume - built.volume) / built.volume
    extent = float(np.abs(np.sort(np.ptp(delivered.bounds, 0)) - np.sort(np.ptp(built.bounds, 0))).max())
    if not (volume <= SAME_VOLUME and extent <= SAME_EXTENT_MM):
        raise Refused(f'the STL is not the build: volume {100 * volume:.2f} % and size {extent:.2f} mm apart')


def held_to_order(piece, order: dict):
    """The piece's order with the run's kind, karat and size: the customer's order, not the builder's. The colour of the gold
    stays the build's: it is read on the photo, as an order (tools/proof_run.py) names none."""
    kind = bench_exam.ORDER_KIND[order['kind']] if order['kind'] in proof_run.KINDS else None   # the proof's own six
    if kind is None:
        raise Refused(f"a {order['kind']} is not one of the proof's kinds")
    if piece.order.kind != kind or piece.order.bangle != (order['kind'] == 'bangle'):
        raise Refused(f"built as a {'bangle' if piece.order.bangle else piece.order.kind}, the order is a {order['kind']}")
    if order.get('length_mm') and not piece.order.bangle and piece.order.built_length_mm is None:
        raise Refused(f"a {order['kind']} of {order['length_mm']} mm, and the build does not say what length it built")
    return replace(piece.order, karat=order['karat'], design=DESIGN,      # it names the files
                   inner_diameter_mm=order.get('inner_diameter_mm') or piece.order.inner_diameter_mm,
                   length_mm=order.get('length_mm') or piece.order.length_mm)


def outside_share(light, standard) -> float:
    """The share of the lighter metal that the standard one does not have: metal only comes out."""
    added = seats.trimesh_to_manifold(light) - seats.trimesh_to_manifold(standard)
    return abs(added.volume()) / abs(light.volume)


def lighter_than(light, standard) -> None:
    saved = abs(standard.volume) - abs(light.volume)
    if not saved >= versions.LEAST_SAVED_MM3:                  # little is still offered (founder, row 122)
        raise Refused(f'saves {100 * saved / abs(standard.volume):.1f} % of the gold: it is not a lighter version')
    extent = float(np.abs(np.ptp(light.bounds, 0) - np.ptp(standard.bounds, 0)).max())
    if not (extent <= SAME_EXTENT_MM and outside_share(light, standard) <= OUTSIDE):
        raise Refused('is not the same piece with metal taken out')


def read_metal(stl: Path):
    """The delivered metal; refused in plain words when it is no closed solid, which the sign-off cannot even weigh."""
    metal = final_check.read_stl(stl)
    if not len(metal.faces):
        raise Refused('the STL does not read')
    closed = final_check.check_closed(export.stl_topology(stl))
    if closed.status == final_check.FAIL:
        raise Refused(f'not castable: {closed.line()}')
    return metal


def check_version(piece, folder: Path, scratch: Path, photo, standard_metal=None) -> dict:
    """One weight: its files read from disk, then the whole sign-off on that metal, with its search for holes the photo
    does not show (bench.break_through)."""
    stl, threedm = one_file(folder, '*.stl'), one_file(folder, '*.3dm')
    manifest = json.loads(one_file(folder, '*_manifest.json').read_text(encoding='utf-8'))
    pdf = one_file(folder, '*_spec.pdf')
    metal = read_metal(stl)
    stones = final_check.placements(manifest) or []
    same_stones(as_exported(piece), stones)
    if standard_metal is None:
        same_metal(piece.metal, metal)
        read = piece
    else:
        lighter_than(metal, standard_metal)
        read = replace(piece, as_set=versions._set_form(piece, metal))      # the same claws, less the metal taken out
    files = [*final_check.check_3dm(metal, final_check.read_3dm(threedm), stones),
             *final_check.check_casting(manifest, pdf, piece.order.before_casting)]
    signed = versions.standard(replace(read, metal=metal), scratch, photo)
    failing = [f'delivered files: {r.line()}' for r in files if r.status == 'fail'] + signed['failing']
    grams = round(abs(metal.volume) * weight.density(piece.order.karat, piece.order.colour) / 1000, 3)
    made_by = signed['machines']
    yes = {'printers': sorted(machines.usable_printers(made_by)),            # those whose pattern casting can fill
           'casters': sorted(n for n, a in made_by['casters'].items() if a['answer'] == 'yes')}
    return {'castable': signed['castable'] and not failing, 'failing': failing[:SHOWN], 'failing_count': len(failing),
            'grams': grams, **yes}


def lighter_exists(piece, standard_metal, scratch: Path, photo) -> bool:
    """Does the engine's own lightening give a castable version after all? Then the reason given for none does not hold."""
    metal, _ = versions.lighter_metal(replace(piece, metal=standard_metal))
    if metal is None:
        return False
    lighter = replace(piece, metal=metal, as_set=versions._set_form(piece, metal))
    return versions.standard(lighter, scratch, photo)['castable']


def check(spec: dict) -> dict:
    delivery, work, out = Path(spec['delivery']), Path(spec['work']), Path(spec['out'])
    record = record_of(delivery)
    seen = json.loads((work / 'guard.json').read_text(encoding='utf-8'))
    result: dict = {'problems': [f'build.py {what}' for what in seen]}
    piece = proof_score_piece.load(work)
    if piece.photo_stones is None:
        raise Refused('photo_stones is None: the stones counted on the photo are required ([] for none)')
    piece = replace(piece, order=held_to_order(piece, spec['order']))
    standard_metal = None
    for name in VERSIONS:
        folder = delivery / name
        if not folder.is_dir():
            if name == 'standard':
                raise Refused('no standard/ folder with the STL')
            reason = str(record.get('lightweight_reason') or '').strip()
            result['lightweight_reason'] = reason
            grams = result.get('standard', {}).get('grams')
            heavy = bench_exam.missing_weight(grams, None) if grams is not None else None
            if heavy:
                result['problems'].append(heavy)
            elif not reason:
                result['problems'].append('no lightweight version and no reason why none is safe')
            elif (standard_metal is not None and result['standard']['castable']
                  and lighter_exists(piece, standard_metal, out / 'signed' / 'recheck', spec['photo'])):
                result['problems'].append('no lightweight version, but the engine makes a castable one')
            continue
        try:
            result[name] = got = check_version(piece, folder, out / 'signed' / name, spec['photo'], standard_metal)
        except Refused as error:
            result['problems'].append(f'{name}: {error}')
            continue
        if name == 'standard':
            standard_metal = final_check.read_stl(one_file(folder, '*.stl'))
        said = (record.get(name) or {}).get('grams')
        if said is None or not abs(float(said) - got['grams']) <= SAME_GRAMS:
            result['problems'].append(f"{name}: the record says {said} g, the STL weighs {got['grams']} g")
        if not got['castable']:
            result['problems'].append(f"{name} not castable: {'; '.join(got['failing'])}")
        result['problems'] += [f'{name}: no {group[:-1]} says yes' for group in ('printers', 'casters') if not got[group]]
    if standard_metal is not None:                                  # the readers see the delivered metal
        shown = replace(piece, metal=standard_metal)
        (out / 'card.txt').write_text(judging.pack(spec['photo'], shown, out / 'pack'), encoding='utf-8')
    return result


def main(argv: list[str]) -> int:
    spec = json.loads(Path(argv[0]).read_text(encoding='utf-8'))
    out = Path(spec['out'])
    try:
        result = check(spec)
    except Refused as error:
        result = {'problems': [str(error)]}
    except Exception as error:  # a delivery that breaks the check is a failed photo, with its traceback in the log
        import traceback
        traceback.print_exc()
        result = {'problems': [f'the check stopped: {type(error).__name__} (see check.log)']}
    (out / 'result.json').write_text(json.dumps(result, indent=1, default=str), encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
