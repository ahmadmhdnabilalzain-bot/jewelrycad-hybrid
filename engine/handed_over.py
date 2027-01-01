"""A job folder the jeweller agent handed over -> the delivery the app sells (analysis/audit_2026-12-23/app_to_agent.md).

Only the folder is read (order.json, result.json, handover/try_N), so it does not matter who worked it: the agent, or a
session playing it. The delivery it writes is the one `contract.finished_build` reads from the older pipeline, so the
same rules decide whether it may be sold.

Nothing is sold without the catalogue renders of the delivered file (two sets, 4000 px). Drawing them is a step of its
own, so a faster machine can take it later; it goes on where it was stopped:

    PYTHONPATH=engine uv run python engine/handed_over.py <job folder> [--version lightest]
"""
from __future__ import annotations

import hashlib
import json
import math
import shutil
from pathlib import Path

VERSIONS = {'recommended': ('standard', ''), 'lightest': ('lightweight', 'lightest_')}   # app's name: (folder, file prefix)
DOWNLOADS = ('stl', '3dm', 'pdf')
# render.py has no necklace views; a necklace lies flat, as a bracelet does
RENDER_KIND = {'ring': 'ring', 'bracelet': 'bracelet', 'bangle': 'bracelet', 'necklace': 'bracelet', 'pendant': 'pendant',
               'earrings': 'earring', 'cufflinks': 'earring', 'tie_bar': 'pendant', 'brooch': 'brooch',
               'head_ornament': 'brooch'}       # a brooch's views face the camera and show the back
PRESET = 'final'          # what the delivery's report names: the hero's preset; the other views are 3000 px (RJ-01)
SAME_MM, SAME_G = 0.05, 0.01


class NotDeliverable(Exception):
    """The folder may not be sold as this order."""


class PicturesLate(Exception):
    """The pictures outlasted their time. The signed-off files are untouched; a later `render` goes on where it was."""


def order_of(order: dict, size: dict | None) -> dict:
    """The app's order (every change applied, `size` as contract.size_of gives it) -> the agent's order.json fields."""
    import job
    import pieces
    from bench import start
    piece = order.get('piece_type')
    out = {'stone': order.get('stone_type') or 'cz'}
    if order.get('gold_colour'):
        out['colour'] = order['gold_colour']
    if piece and piece != 'auto':
        said = pieces.ordered(piece)
        # the bench has no kind of its own for these: each is another kind to its sign-off and pictures
        out |= {'bangle': {'kind': 'bracelet', 'bangle': True}, 'anklet': {'kind': 'bracelet'},
                'armlet': {'kind': 'bracelet', 'bangle': True, 'piece_type': 'bracelet.armlet'},
                'hand_chain': {'kind': 'bracelet', 'piece_type': 'bracelet.hand_chain'},
                'belt': {'kind': 'bracelet', 'piece_type': 'bracelet.belt'},
                'toe_ring': {'kind': 'ring', 'piece_type': 'ring.toe'},
                'bodice_ornament': {'kind': 'brooch', 'piece_type': 'brooch.bodice'}}.get(piece, {'kind': piece})
        if said.category == 'head_ornament':
            out |= {'kind': said.category, 'piece_type': f'{said.category}.{piece}'}
    if size and 'length_mm' in size:
        if out.get('bangle'):
            out['inner_diameter_mm'] = size['length_mm'] / math.pi
        else:
            out['length_mm'] = size['length_mm']
    elif size:
        out['inner_diameter_mm'] = job.target_id_mm(size)
    try:                        # never a guessed metal: the order is asked (after "that is not made", which comes first)
        out['karat'] = f'{start.karat_of(order)}k'
    except ValueError as e:
        raise NotDeliverable(f'which gold? {e}') from e
    return out


def sized(order: dict, size: dict | None) -> None:
    """Refuses an order for a piece that is worn to a size and gives none."""
    import pieces
    name = order.get('piece_type')
    if size is None and name and name != 'auto' and (piece := pieces.ordered(name)).size:
        what = 'ring size' if piece.size == 'ring' else 'length'
        raise NotDeliverable(f'what {what}? The order for a {piece.noun} gives none, and none is guessed')


# an open camera line: the piece is not sold until a person has settled it (an angle not judged does not hold it)
HOLDS = ('OPEN: camera not proven', 'OPEN: the build differs from the photo')


def _same(a, b) -> bool:
    if isinstance(b, float):
        return isinstance(a, (int, float)) and abs(a - b) <= SAME_MM
    return a == b


def _read(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as e:
        raise NotDeliverable(f'{path.name} cannot be read: {e}') from e


def _version(folder: Path, told: dict, order: dict, out: Path, prefix: str) -> dict:
    """One version's files, checked and copied flat into `out` -> {stl, 3dm, pdf, manifest: name, grams: {karat: g}}."""
    import trimesh
    import weight
    if _read(folder / 'sign_off.json').get('castable') is not True:
        raise NotDeliverable(f'{folder.name}: the checker did not pass it')
    if parts := [k for k in told['files'] if k.startswith('stl_')]:
        raise NotDeliverable(f'{folder.name}: cast in {len(parts)} part files and the app hands over one stl, 3dm and pdf: '
                             'selling the joined file alone would send the caster the piece not for casting')
    names = {}
    for key in (*DOWNLOADS, 'manifest'):
        source = folder / Path(told['files'][key]).name
        if not source.is_file() or not source.stat().st_size:
            raise NotDeliverable(f'{folder.name}: the {key} file is missing')
        names[key] = prefix + source.name
        shutil.copyfile(source, out / names[key])
    mesh = trimesh.load(out / names['stl'], force='mesh')
    grams = weight.exact(mesh, colour=order.get('colour') or 'yellow')
    checked = told['weight']['cast_g']
    found = grams[order['karat']]['recommended']
    if abs(found - checked) > SAME_G:
        raise NotDeliverable(f'{folder.name}: the STL weighs {found} g, the checker signed off {checked} g')
    # the customer is quoted on the finished gold: the chains, rings and pins are not in the stl
    bought, colour = told['weight'].get('bought_g', 0.0), order.get('colour') or 'yellow'
    per = bought / weight.density(order['karat'], colour)
    return names | {'grams': {k: round(v['recommended'] + per * weight.density(k, colour), 2) for k, v in grams.items()}}


def _signed_off(job_dir: Path) -> tuple[Path, dict]:
    """(the accepted try, its handover.json)."""
    made = _read(job_dir / 'result.json')
    if made.get('status') != 'delivered':
        raise NotDeliverable(f'the agent did not deliver: {made.get("status")!r}')
    attempt = job_dir / 'handover' / Path(made['folder']).name      # never a path the folder names elsewhere
    rep = _read(attempt / 'handover.json')
    if rep.get('accepted') is not True:
        raise NotDeliverable('the hand-over was not accepted')
    said = attempt / 'reading.yaml'
    if said.is_file() and 'locket' in said.read_text(encoding='utf-8').lower() and not rep.get('shut_mm'):
        raise NotDeliverable('a locket is cast with its lid laid clear of the case, and this hand-over records no shut_mm: '
                             'it cannot be checked or pictured shut')
    return attempt, rep


def _recorded(folder: Path, scale: float) -> list:
    """The seats this version records (jeweller.handover.keep_seats); none for an earlier hand-over."""
    import seats
    from jeweller.handover import SEATS
    rows = _read(folder / SEATS) if (folder / SEATS).is_file() else []
    found = seats.seats_from_data(rows)
    for i, ((kind, shape, L, W, extra), pose) in enumerate(found):
        pose[:, 3] *= scale
        found[i] = (kind, shape, L * scale, W * scale, extra), pose
    return found


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render(job_dir: Path, version: str = 'recommended', by: float | None = None) -> Path:
    """Draw the catalogue renders of one signed-off version from its STL and stone placements -> their folder.
    `by` (time.time()): Blender is stopped then and PicturesLate is raised, before the run itself is killed."""
    import deadline
    import render as R
    import trimesh
    attempt, rep = _signed_off(job_dir)
    worked = _read(job_dir / 'order.json')
    told = rep if version == 'recommended' else rep.get('lightweight')
    if not told:
        raise NotDeliverable(f'no lightweight version: {rep.get("lightweight_reason")}')
    folder = attempt / VERSIONS[version][0]
    stl, manifest, rhino = (folder / Path(told['files'][k]).name for k in ('stl', 'manifest', '3dm'))
    cells = sum(row['cells'] for row in _read(manifest).get('inlays', ()))
    fills = R.inlays_from_3dm(rhino)      # enamel and onyx are never in the STL: the 3DM holds them
    if len(fills) != cells:
        raise NotDeliverable(f'{rhino.name} holds {len(fills)} inlay fills, the manifest lists {cells}')
    kind = RENDER_KIND['bangle' if worked.get('bangle') else worked['kind']]
    out = attempt / 'catalogue' / version
    scale = _read(manifest).get('scale_applied', 1.0)      # a shrink allowance is in the STL alone

    # seats=[]: no search by shape (it finds false seats on a signed piece); the seats the piece records are asked
    def draw():
        mesh = trimesh.load(stl, force='mesh')
        mesh.metadata['seats'] = _recorded(folder, scale)
        if rep.get('shut_mm'):      # a locket is cast with its lid laid clear of the case, and pictured shut
            from cad import locket
            mesh = locket.shut(mesh, rep['shut_mm'])
        R.render_job(mesh, R.stones_from_manifest(manifest), out,
                     metal=worked.get('colour') or 'yellow', karat=worked['karat'], kind=kind,
                     invent_stones=False, seats=[], conventional=kind == 'ring', inlays=fills,
                     photo_stones=rep.get('photo_stones'))

    if by is None:
        draw()
    else:
        try:
            deadline.watched(draw, by)
        except deadline.Stopped as e:
            if not e.out_of_time:
                raise
            raise PicturesLate(f'the {version} pictures are not finished, {e}; the signed-off files are kept') from e
    (out / 'drawn.sha256').write_text(_sha256(stl), encoding='utf-8')
    return out


def _renders(drawn: Path, stl: Path, into: Path, version: str) -> list[str]:
    """Copy the renders of `stl` that passed the gate into `into`; both sets, or none are sold."""
    mark = drawn / 'drawn.sha256'
    if not mark.is_file() or mark.read_text(encoding='utf-8') != _sha256(stl):
        raise NotDeliverable(f'there are no catalogue renders of the {version} file yet: '
                             f'run engine/handed_over.py on the folder with --version {version}')
    pictures = []
    for which in _read(drawn / 'render_report.json')['options']:    # no metal-only set for a piece with no stones
        found = sorted((drawn / which).glob('render_*.png'))
        if not found:
            raise NotDeliverable(f'no catalogue render of the {which} set passed the gate')
        (into / 'renders' / which).mkdir(parents=True, exist_ok=True)
        for source in found:
            pictures.append(f'renders/{which}/{source.name}')
            shutil.copyfile(source, into / pictures[-1])
    return pictures


def moved(before, after, tol_mm: float = 0.05, points: int = 20000) -> dict:
    """What differs between two solids in the same coordinates: the share of each surface that lies more than `tol_mm`
    from the other, how far at most, and the box around it."""
    import trimesh
    out = {}
    for name, surface, other in (('new_or_moved', after, before), ('gone_or_moved', before, after)):
        p, _ = trimesh.sample.sample_surface(surface, points, seed=1)
        d = trimesh.proximity.closest_point(other, p)[1]
        far = p[d > tol_mm]
        out[name] = {'share': round(len(far) / points, 4), 'max_mm': round(float(d.max()), 3),
                     'box': [far.min(0).round(2).tolist(), far.max(0).round(2).tolist()] if len(far) else None}
    return out


def _standard_stl(job_dir: Path) -> Path:
    attempt, rep = _signed_off(job_dir)
    return attempt / 'standard' / Path(rep['files']['stl']).name


def moved_since_accepted(job_dir: Path) -> dict:
    """`moved`, from the accepted piece this change round started from to what it delivers."""
    import trimesh
    load = lambda path: trimesh.load(path, force='mesh')
    return moved(load(job_dir / 'accepted.stl'), load(_standard_stl(job_dir)))


def keep_accepted(job_dir: Path, to: Path) -> None:
    """The delivered piece's script, reading, order and standard STL -> `to`, for the next change round."""
    attempt, _ = _signed_off(job_dir)
    shutil.rmtree(to, ignore_errors=True)
    to.mkdir(parents=True)
    sizes = [attempt / 'sizes.yaml'] if (attempt / 'sizes.yaml').is_file() else []   # build.py takes its sizes from it
    for source in (attempt / 'build.py', attempt / 'reading.yaml', job_dir / 'order.json', *sizes):
        shutil.copyfile(source, to / source.name)
    shutil.copyfile(_standard_stl(job_dir), to / 'piece.stl')


def signed_off_files(job_dir: Path, order: dict, size: dict | None) -> tuple[Path, dict, dict, dict, dict]:
    """The STL, 3DM and sheet of both versions are the ones signed off, for this order; no picture is needed to say so.
    -> (the accepted try, its handover.json, order.json, the order's fields, what each version was signed off with)."""
    attempt, rep = _signed_off(job_dir)
    sized(order, size)
    worked, wanted = _read(job_dir / 'order.json'), order_of(order, size)
    wrong = [f'{k} {worked.get(k)!r}, ordered {v!r}' for k, v in wanted.items() if not _same(worked.get(k), v)]
    if wrong:
        raise NotDeliverable(f'the folder is not this order: {"; ".join(wrong)}')
    if any(worked.get(k) != v for k, v in rep['order'].items()):
        raise NotDeliverable('order.json was changed after the hand-over: hand over again')
    if not rep.get('lightweight'):
        raise NotDeliverable(f'no lightweight version, and both weights are owed: {rep.get("lightweight_reason")}')
    told = {'recommended': rep['measured'] | {'files': rep['files']}, 'lightest': rep['lightweight']}
    for name, (folder, _) in VERSIONS.items():
        for path in told[name]['files'].values():
            file = attempt / folder / Path(path).name
            if not file.is_file() or _sha256(file) != rep['sha256'].get(f'{folder}/{file.name}'):
                raise NotDeliverable(f'{folder}/{file.name} is missing or was changed after the hand-over')
    return attempt, rep, worked, wanted, told


def delivery(job_dir: Path, order: dict, size: dict | None, out: Path) -> tuple[dict, dict, list[dict]]:
    """Write `out`/delivery from the handed-over `job_dir`. -> (the report contract.finished_build reads, what the result
    says besides, the files that go with it)."""
    from bench.look import on_white
    attempt, rep, worked, wanted, told = signed_off_files(job_dir, order, size)
    shutil.rmtree(out, ignore_errors=True)
    into = out / 'delivery'
    into.mkdir(parents=True)

    versions = {name: _version(attempt / folder, told[name], worked, into, prefix)
                for name, (folder, prefix) in VERSIONS.items()}
    version = order.get('weight_version') or 'recommended'
    ordered = versions[version]
    grams = {k: {name: versions[name]['grams'][k] for name in VERSIONS} for k in ordered['grams']}
    pictures = _renders(attempt / 'catalogue' / version, attempt / VERSIONS[version][0] / Path(told[version]['files']['stl']).name,
                        into, version)

    notes = rep['measured'].get('notes') or []
    ring_size = wanted.get('inner_diameter_mm') if wanted.get('kind') == 'ring' else None
    (into / 'job_report.json').write_text(json.dumps({
        'order': {'karat': worked['karat'], **({'target_id_mm': ring_size} if ring_size else {})},   # field_report.py
        'output': {'files': {k: ordered[k] for k in DOWNLOADS}, 'renders': pictures, 'grams': grams},
        'steps': [{'step': 'render', 'report': {'preset': PRESET}}],
        'changes': rep.get('changes') or []}, indent=1), encoding='utf-8')
    cast = {'status': 'warn', 'reason': '; '.join(notes)} if notes else {'status': 'pass'}
    report = {'delivered_attempt': 1, 'attempts': [{'attempt': 1, 'verify': {'checks': {'castability': cast}}}]}

    extra = {'versions': {name: {k: v[k] for k in DOWNLOADS} for name, v in versions.items()}}
    for key, source in (('factory_page', attempt / 'FACTORY.md'), ('comparison', attempt / 'sheet.png')):
        if not source.is_file():
            raise NotDeliverable(f'{source.name} is missing')
        shutil.copyfile(source, into / source.name)
        extra[key] = source.name
    signed = _read(attempt / VERSIONS['recommended'][0] / 'sign_off.json')
    if rep.get('corrections'):                  # what the customer is shown before paying
        extra['corrections'] = rep['corrections']
    extra['held'] = [line for line in signed.get('remarks', []) if line.startswith(HOLDS)]
    also = [v[k] for v in versions.values() for k in DOWNLOADS] + [extra['factory_page'], extra['comparison']]
    for source in sorted((attempt / 'pictures').glob('*.png')):      # the workshop's own: to compare, never as renders
        also.append(f'comparison_{source.name}')
        on_white(source).save(into / also[-1])
    return report, extra, [{'name': n, 'path': str(into / n)} for n in also]


def main(argv=None) -> None:
    import argparse
    ap = argparse.ArgumentParser(description='Draw the catalogue renders of a handed-over job folder.')
    ap.add_argument('job_dir', type=Path)
    ap.add_argument('--version', choices=tuple(VERSIONS), default='recommended')
    a = ap.parse_args(argv)
    print(render(a.job_dir, a.version))


if __name__ == '__main__':
    main()
