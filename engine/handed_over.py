"""A job folder the jeweller agent handed over -> the delivery the app sells (analysis/audit_2026-12-23/app_to_agent.md).

Only the folder is read (order.json, result.json, handover/try_N), so it does not matter who worked it: the agent, or a
session playing it. The delivery it writes is the one `contract.finished_build` reads from the older pipeline, so the
same rules decide whether it may be sold.
"""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

VERSIONS = {'recommended': ('standard', ''), 'lightest': ('lightweight', 'lightest_')}   # app's name: (folder, file prefix)
DOWNLOADS = ('stl', '3dm', 'pdf')
# The pictures are the workshop's own (bench/look.py, drawn from the delivered geometry), so nothing waits for catalogue
# renders. TODO: they are 900 px and one set; FOUNDER_INSTRUCTIONS rows 53 and 58 ask for catalogue renders in two sets.
NOTE = "The pictures are the workshop's own renders, not catalogue pictures."
SAME_MM, SAME_G = 0.05, 0.01


class NotDeliverable(Exception):
    """The folder may not be sold as this order."""


def order_of(order: dict, size: dict | None) -> dict:
    """The app's order (every change applied, `size` as contract.size_of gives it) -> the agent's order.json fields."""
    import job
    import pieces
    piece = order.get('piece_type')
    out = {'karat': order.get('karat') or '18k', 'stone': order.get('stone_type') or 'cz'}
    if order.get('gold_colour'):
        out['colour'] = order['gold_colour']
    if piece and piece != 'auto':
        pieces.named(piece)
        out |= {'kind': 'bracelet', 'bangle': True} if piece == 'bangle' else {'kind': piece}
    if size and 'length_mm' in size:
        if piece == 'bangle':
            out['inner_diameter_mm'] = size['length_mm'] / math.pi
        else:
            out['length_mm'] = size['length_mm']
    elif size:
        out['inner_diameter_mm'] = job.target_id_mm(size)
    return out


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
    return names | {'grams': {k: v['recommended'] for k, v in grams.items()}}


def delivery(job_dir: Path, order: dict, size: dict | None, out: Path) -> tuple[dict, dict, list[dict]]:
    """Write `out`/delivery from the handed-over `job_dir`. -> (the report contract.finished_build reads, what the result
    says besides, the files that go with it)."""
    from bench.look import on_white
    made = _read(job_dir / 'result.json')
    if made.get('status') != 'delivered':
        raise NotDeliverable(f'the agent did not deliver: {made.get("status")!r}')
    worked, wanted = _read(job_dir / 'order.json'), order_of(order, size)
    wrong = [f'{k} {worked.get(k)!r}, ordered {v!r}' for k, v in wanted.items() if not _same(worked.get(k), v)]
    if wrong:
        raise NotDeliverable(f'the folder is not this order: {"; ".join(wrong)}')
    attempt = job_dir / 'handover' / Path(made['folder']).name      # never a path the folder names elsewhere
    rep = _read(attempt / 'handover.json')
    if rep.get('accepted') is not True:
        raise NotDeliverable('the hand-over was not accepted')
    shutil.rmtree(out, ignore_errors=True)
    into = out / 'delivery'
    into.mkdir(parents=True)

    told = {'recommended': rep['measured'] | {'files': rep['files']}, 'lightest': rep.get('lightweight')}
    versions = {name: _version(attempt / folder, told[name], worked, into, prefix)
                for name, (folder, prefix) in VERSIONS.items() if told[name]}
    ordered = versions.get(order.get('weight_version') or 'recommended', versions['recommended'])
    grams = {k: {name: versions.get(name, versions['recommended'])['grams'][k] for name in VERSIONS}
             for k in versions['recommended']['grams']}          # no lighter version: both are the one there is

    (into / 'renders').mkdir()
    pictures = []
    for source in sorted((attempt / 'pictures').glob('*.png'), key=lambda p: (p.stem != 'photo', p.stem)):  # main first
        pictures.append(f'renders/workshop_{source.name}')
        on_white(source).save(into / pictures[-1])          # they are see-through, and the app's previews are not
    if not pictures:
        raise NotDeliverable('the workshop pictures are missing')

    notes = [*(rep['measured'].get('notes') or []), NOTE]
    (into / 'job_report.json').write_text(json.dumps({
        'output': {'files': {k: ordered[k] for k in DOWNLOADS},
                   'renders': pictures, 'grams': grams},
        'steps': [{'step': 'render', 'report': {'preset': 'workshop'}}],
        'changes': rep.get('changes') or []}, indent=1), encoding='utf-8')
    cast = {'status': 'warn', 'reason': '; '.join(notes)}
    report = {'delivered_attempt': 1, 'attempts': [{'attempt': 1, 'verify': {'checks': {'castability': cast}}}]}

    extra = {'pictures': 'workshop', 'versions': {name: {k: v[k] for k in DOWNLOADS} for name, v in versions.items()}}
    if rep.get('lightweight_reason'):
        extra['lightest_reason'] = rep['lightweight_reason']
    for key, source in (('factory_page', attempt / 'FACTORY.md'), ('comparison', attempt / 'sheet.png')):
        if not source.is_file():
            raise NotDeliverable(f'{source.name} is missing')
        shutil.copyfile(source, into / source.name)
        extra[key] = source.name
    also = [v[k] for v in versions.values() for k in DOWNLOADS] + [extra['factory_page'], extra['comparison']]
    return report, extra, [{'name': n, 'path': str(into / n)} for n in also]
