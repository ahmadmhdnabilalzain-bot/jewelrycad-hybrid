"""How this piece is made, for the worker who makes it: the spec sheet's section after its overview (agent/skills/
assembly.md, order of work). Every line comes from what the piece declares; a fact it does not carry is MISSING, said so
on the sheet and in the sign-off's notes, never filled in."""
from __future__ import annotations

import re
from collections import Counter

import numpy as np

import export
import seats
import weight
from bench import split

TITLE = 'How this piece is made'
AFTER_TITLE = 'Technical notes for casting and finishing'
MISSING = 'not stated: ask the designer'
WARNS = re.compile(r"\b(never|do not|don't|no heat|core pin)\b", re.I)
FEEDERS = re.compile(r'^\W*(feeders?|sprues?)\b', re.I)     # a line about them, not one that only mentions them
HEAT = re.compile(r'solder|braz|laser|weld', re.I)
JOINS = re.compile(r'\b(solder|laser|weld|pin|rivet|screw|press|fit|hang|join)', re.I)


def _grams(order, mesh, said=None) -> float | None:
    if said is None:
        return abs(mesh.volume) * weight.density(order.karat, order.colour) / 1000
    dense = export.DENSITY.get(said, split.OTHER_DENSITY.get(said))
    return None if dense is None else abs(mesh.volume) * dense / 1000


def _mm(extents) -> str:
    return ' x '.join(f'{v:.1f}' for v in extents)


def _words(name: str) -> str:
    """A part's name as a worker reads it: 'screw_back_2' is 'screw back'."""
    return re.sub(r'( [0-9]+| [LR])+$', '', name.replace('_', ' ')).strip()


def _noun(said: str) -> str:
    """The word a designer's line calls a part by: 'screw post' is 'post', 'pivot pin left, 18k wire' is 'pin'."""
    words = [w for w in re.findall(r'[a-z]+', said.lower().split(',')[0]) if w not in ('left', 'right', 'top', 'bottom')]
    return words[-1] if words else said.lower()


def _lines(found: list) -> str:
    return '; '.join(line.rstrip('. ') for line in found)


def _bought(order, findings, assembly, remarks, missing: list) -> list[dict]:
    """One row for each different bought or hand-made part, with how it is kept in."""
    listed = [dict(e) for e in getattr(assembly, 'bought', ()) if e.get('item')]
    fixed = {name: f'fixed in: {how}' for name, how in order.bushes}
    plates = {name: f'welded in ({how}), dressed flush and polished' for name, how in order.closed_by}
    alike: dict = {}
    for name, mesh in findings:
        key = (_words(name), round(abs(mesh.volume), 2), tuple(np.round(sorted(mesh.extents), 1)))
        alike.setdefault(key, []).append((name, mesh))
    threaded = {n for c in getattr(assembly, 'closures', ()) if getattr(c, 'holds', '') == 'thread'
                for n in (*c.moves, c.thread.male)}
    formed = {p.name for p in getattr(assembly, 'pins', ()) if p.formed}
    rows = []
    for (said, *_), found in alike.items():
        name, mesh = found[0]
        entry = next((e for e in listed if set(said.split()) <= set(e['item'].split())), None)
        if entry:
            listed.remove(entry)
        metal = mesh.metadata.get('metal')
        grams = _grams(order, mesh, metal)
        told = [r for r in remarks if re.search(rf'\b{_noun(said)}s?\b', r, re.I)]
        kept = plates.get(name) or fixed.get(name) or (entry or {}).get('note')
        named = [s for r in told for s in re.split(r'(?<=[.;])\s', r) if re.search(rf'\b{_noun(said)}s?\b', s, re.I)]
        hot = bool(HEAT.search(kept or ' '.join(named)))
        if not kept and told:
            kept = f'as the designer says below (the lines about the {_noun(said)})'
        if not kept and name in threaded:
            kept = 'held by a screw thread: screw it home'
        if not kept and name in formed:
            kept = 'push it in, then form its end so that it stays'
        if not kept:
            missing.append(f'how the {said} is kept in')
        item = entry['item'] if entry else said
        by_hand = name in plates or re.search(r'\b(wire|sheet)\b', item)
        rows.append({'part': item, 'count': len(found),
                     'how': 'made from wire or sheet by hand' if by_hand else 'bought',
                     'metal': metal.replace('_', ' ') if metal else f'{order.karat} {order.colour} gold',
                     'size': (entry or {}).get('spec') or f'{_mm(mesh.extents)} mm', 'kept': kept or MISSING,
                     'weight': MISSING if grams is None else f'{grams:.2f}', 'hot': hot})
    for e in listed:                       # ordered by the designer and not modelled
        if not e.get('note'):
            missing.append(f'how the {e["item"]} is kept in')
        rows.append({'part': e['item'], 'count': e.get('qty', 1),
                     'how': 'made from wire or sheet by hand' if re.search(r'\b(wire|sheet)\b', e['item']) else 'bought',
                     'metal': f'{e["karat"]}k' if e.get('karat') else MISSING, 'size': e.get('spec') or MISSING,
                     'kept': e.get('note') or MISSING, 'weight': '-', 'hot': bool(HEAT.search(e.get('note') or ''))})
    if order.chain_bought_mm:
        told = _lines([r for r in remarks if 'chain' in r.lower()])
        if not told:
            missing.append('how the chain is fixed on')
        rows.append({'part': 'chain', 'count': 1, 'how': 'bought', 'metal': f'{order.karat} {order.colour} gold',
                     'size': f'{order.chain_bought_mm:g} mm long', 'kept': told or MISSING, 'weight': '-', 'hot': bool(HEAT.search(told))})
    return [{'number': f'B{i}', **row, 'file': 'no file'} for i, row in enumerate(rows, 1)]


def _stones(stones) -> list[tuple[str, str | None, bool]]:
    """(the words, set before which part, set in the wax) for each kind of stone."""
    found = Counter((s.shape, s.size_label, s.material, s.setting, s.extra.get('set_before'),
                     bool(s.extra.get('cast_in_place'))) for s in stones)
    return [(f'{n} {shape} {size} mm {material.replace("_", " ")}, {setting or "setting " + MISSING}', before, in_wax)
            for (shape, size, material, setting, before, in_wax), n in found.items()]


def build(order, metal, plan=None, stones=(), findings=(), assembly=None, plated=(), fills=(), remarks=(),
          meta: dict | None = None) -> dict:
    """The section as plain data. plan: the castings (bench.split.Plan) where the piece is in parts, None where its file
    is the one casting."""
    meta = meta or {}
    remarks = [str(r) for r in remarks]
    missing: list[str] = []
    gold = export.METALS[order.metal]
    hinges = list(getattr(assembly, 'hinges', ()))
    closing = list(getattr(assembly, 'closures', ()))
    links = list(getattr(assembly, 'links', ()))
    things = 2 if order.kind in split.PAIRS else 1
    loose, said_remarks, apart = 0, [], None

    if plan is None:
        bodies = split._bodies(metal)
        if len(bodies) > things and split._groups(bodies, things) > things:
            loose = len(bodies)
            said_remarks.append(f'how made: {loose} loose bodies in one file, no castings declared')
        # an assembly names its cast bodies, one closed casting each (cad.bracelets.model.Piece.parts)
        if loose and len(named := getattr(assembly, 'parts', ())) == loose:
            parts = tuple((n, seats.manifold_to_trimesh(m)) for n, m in named)
            apart = split.Plan(parts, 'assembled', (), (), ())
    one_file = export.stl_name(meta, order.design.replace(' ', '_'))
    if plan is None and apart is None:
        row = {'number': 1, 'part': 'the whole piece', 'count': 1, 'how': 'cast from wax', 'metal': gold['label'],
               'size': None, 'weight': None, 'file': one_file, 'kept': ''}
        rows, cast, different = [row], things, 1
    else:
        rows = []
        shown = apart or plan
        for i, ((name, mesh), times) in enumerate(zip(shown.parts, split._times(shown)), 1):
            lies = split.casting_position(mesh, split._seam_normal(shown, name))
            rows.append({'number': i, 'part': name, 'count': times, 'how': 'cast from wax', 'metal': gold['label'],
                         'size': f'{_mm(lies.extents)} mm', 'weight': f'{_grams(order, mesh):.2f}',
                         'file': one_file if apart else split.part_name(order, plan, i, name, mesh, times), 'kept': ''})
        cast, different = sum(split._times(shown)), len(split.parts_list(order, shown)[0])
    bought = _bought(order, findings, assembly, remarks, missing)
    number = sum(r['count'] for r in bought)

    extra = ''
    if bought:
        kind = 'bought or hand-made' if any(r['how'] != 'bought' for r in bought) or hinges else 'bought'
        extra = f', plus {number} {kind} part{"s" * (number != 1)}'
        if any(r.lower().startswith('bought') for r in remarks):
            extra += ' shown in the model (read what the designer says below for all that is to be bought)'
    if apart:
        headline = (f'Cast in {cast} pieces ({different} different){extra}. All are in one STL file: the designer gives '
                    'no file for each piece.')
        missing.append('a file for each piece to be cast')
    elif loose:
        headline = (f'The file holds {loose} separate pieces and the designer declares no castings. '
                    f'How many are cast: {MISSING}{extra}.')
        rows[0]['part'] = f'one file with {loose} separate pieces'
        missing.append(f'the file holds {loose} separate pieces and declares no castings')
    else:
        headline = f'Cast in {cast} piece{"s" * (cast != 1)} ({different} different){extra}.'
    why = ''
    if plan is None and not loose and cast == 1:
        if hinges or closing or links:
            why = 'One casting is enough: the designer declares its moving parts cast in place, in the one file.'
        else:
            why = ('One casting is enough: nothing on it is declared to move, it is one gold colour and no other casting '
                   'is joined to it.')
    elif things == 2 and cast == 2:
        why = 'These are the two of a pair.'

    stone_kinds = _stones(stones)
    plan = plan or apart
    joint = plan.joint if plan is not None else None
    seams = plan.seams if joint in ('soldered', 'laser welded') else ()
    several = plan is not None and cast > 1 and joint is not None
    steps = []

    def moulded():
        for name, mesh in (plan.parts if plan is not None else (('', metal),)):
            shaded = split.mould(mesh)['shaded']
            yield name, shaded

    shut = [(name, shaded) for name, shaded in moulded() if shaded > split.SHADED_TOLD]
    if not shut:
        mould = 'The mould check also allows a rubber mould (print one master first, the wax is injected in it).'
    else:
        who = ', '.join(f'{name or "the piece"} ({shaded:.0%} of the skin shaded)' for name, shaded in shut)
        mould = (f'A two-part rubber mould does not reach all of {who}: print the wax directly, or the mould maker cuts '
                 'round it or cores it.')
    steps.append(f'Wax: print each pattern in castable wax from its file. {mould}')
    if in_wax := [words for words, _, waxed in stone_kinds if waxed]:
        steps.append(f'Set in the wax before casting: {"; ".join(in_wax)}. Burn out by the casting schedule in the '
                     'technical notes.')
    feeders = _lines([r for r in remarks if FEEDERS.search(r)])
    steps.append(f'Cast in {gold["label"]}. The files have no feeders (sprues): the caster adds them.'
                 + (f' The designer says: {feeders}.' if feeders else ''))
    steps.append('Cut off the feeders and clean each piece.'
                 + (' Then fit the parts together dry, with no solder, and check they sit right.' if several else ''))
    if seams:
        steps.append('Pre-polish every face that a joint will hide.')
    for words, before, waxed in stone_kinds:
        if before and not waxed:
            steps.append(f'Set the stones before {before} goes on over them: {words}.')
    how = {'soldered': 'Solder', 'laser welded': 'Laser weld'}.get(joint)
    for a, b, _ in seams:
        steps.append(f'{how} {a} to {b}.')
    for line in (plan.unsolved if plan is not None else ()):
        steps.append(f'Joint not solved: {line}. Ask the designer.')
        missing.append(line)
    fitting = lambda row: f'{row["count"]} x {row["part"]} (B{row["number"][1:]}): {row["kept"].rstrip(".")}'
    theirs = any(r.startswith('Join') for r in remarks)      # the designer's own order: no order of ours beside it
    if theirs and bought:
        listed = '; '.join(f'{row["count"]} x {row["part"]} (B{row["number"][1:]})' for row in bought)
        steps.append(f"Fit the bought and hand-made parts in the designer's order of joining, given below: {listed}.")
    if not theirs and (hot := [row for row in bought if row['hot']]):
        steps.append(f'Fix on by heat, before any stone that heat harms is near it: {"; ".join(map(fitting, hot))}.')
    for h in hinges:
        steps.append(f'Hinge: {" and ".join(h.moves)} turns on the hinge. Try it: it must swing without force.')
    hard = [c.name for c in closing if getattr(c.spring, 'state', '') == 'hardened']
    for name in hard:
        steps.append(f'Harden the spring of {name} (age harden) after the last soldering and before polishing.')
    if not hard and any(re.search(r'\bharden', r, re.I) for r in remarks):      # asked for in words only
        steps.append("Harden (heat treatment), as the designer's line about hardening below says.")
    steps.append('Polish.')
    for words, before, waxed in stone_kinds:
        if not before and not waxed:
            steps.append(f'Set the stones: {words}.')
    for name, _ in fills:
        steps.append(f'Fill with {name.replace("_", " ")} after casting and polishing.')
    if not theirs and (cold := [row for row in bought if not row['hot']]):
        steps.append(f'Fit last: {"; ".join(map(fitting, cold))}.')
    plating = [line for line in _plating(plated)]
    if order.colour == 'white':
        plating.insert(0, 'Rhodium plate')
    steps += [f'Plating: {line}.' for line in plating]
    checks = []
    if hinges or links or (joint == 'assembled' and cast > 1 and closing):
        checks.append('every hinge and link moves freely')
    checks += [f'{c.name} closes and holds' for c in closing]
    if order.inner_diameter_mm:
        checks.append(f'inner diameter {order.inner_diameter_mm:g} mm')
    elif order.length_mm:
        word = 'length' if order.kind in ('bracelet', 'necklace') else 'size'
        checks.append(f'{word} {order.length_mm:g} mm')
    elif order.bangle and getattr(assembly, 'size_mm', 0):
        checks.append(f'inner size {assembly.size_mm:g} mm')
    else:
        checks.append(f'size: {MISSING}')
        missing.append('the size')
    checks.append(f'hallmark stamp {meta.get("stamp") or gold["stamp"]}')
    steps.append(f'Check: {"; ".join(checks)}.')

    if plan is not None and cast > things and not (seams or hinges or links or closing or bought
                                                   or any(JOINS.search(r) for r in remarks)):
        missing.append('how the parts are held together')
        steps.insert(-1, f'How the parts are held together: {MISSING}.')
    told = [r for r in remarks if JOINS.search(r) and not FEEDERS.search(r) and not WARNS.search(r)]

    told += [n for n in map(str, getattr(assembly, 'notes', ())) if JOINS.search(n) and n not in told]   # a clasp's fitting
    warnings = [f'{name}: no heat after the spring is hardened (only a laser weld far from the spring).' for name in hard]
    for c in closing:
        state = getattr(c.spring, 'state', None)
        if state == 'cold worked':
            warnings.append(f'{c.name}: the spring is cold worked: do not anneal it, keep heat off it.')
        elif c.spring is not None and state != 'hardened':
            warnings.append(f'{c.name}: the spring is left as cast: do not bend it to fit.')
    if seams and any(before for _, before, _ in stone_kinds):
        warnings.append('Stones are set before a joint: laser weld it, or put a heat shield on the stones.')
    if any(not before and not waxed for _, before, waxed in stone_kinds):
        warnings.append('Finish all soldering before you set the other stones: no torch on a set stone.')
    warnings += [r for r in remarks if WARNS.search(r) and not FEEDERS.search(r)]
    return {'headline': headline, 'why': why, 'rows': rows + bought, 'steps': steps, 'designer': told,
            'warnings': warnings, 'missing': list(dict.fromkeys(missing)), 'remarks': said_remarks, 'picture': None,
            'apart': apart}


def _plating(plated) -> list[str]:
    from bench import finish  # imports much of the engine
    return [line.rstrip('.') for line in finish.plating_lines(plated)]


def story(found: dict, folder, report: dict, metal: str, paragraph, table) -> list:
    """The section's flowables. paragraph(text, style name) and table(rows, widths in mm): export.spec_sheet's own."""
    from reportlab.lib.units import mm as MM
    from reportlab.lib.utils import ImageReader
    from reportlab.platypus import Image, Spacer

    out = [paragraph(TITLE, 'Heading1'), paragraph(found['headline'], 'Heading3')]
    if found.get('guide'):
        out.append(paragraph(f'Step by step for the workshop: {found["guide"]}', 'Normal'))
    if found['why']:
        out.append(paragraph(found['why'], 'Normal'))
    if found['picture']:
        path = str(folder / found['picture'])
        wide, high = ImageReader(path).getSize()
        scale = min(150 * MM / wide, 105 * MM / high)
        out += [Spacer(1, 2 * MM), Image(path, width=wide * scale, height=high * scale)]
    rows = [['No.', 'Part', 'Qty', 'Made how', 'Metal', 'Size', 'Weight g each', 'File']]
    for r in found['rows']:
        size = r['size'] or f'{_mm(report["extents_mm"])} mm'
        grams = r['weight'] or f'{report["weights_g"][metal]:.2f}'
        rows.append([r['number'], r['part'], r['count'], r['how'], r['metal'], size, grams, r['file']])
    out += [Spacer(1, 3 * MM), table(rows, [11, 27, 9, 24, 24, 27, 15, 43]), paragraph('Steps, in this order', 'Heading3')]
    out += [paragraph(f'{i}. {step}', 'Normal') for i, step in enumerate(found['steps'], 1)]
    if found['designer']:
        out.append(paragraph('The designer also says', 'Heading3'))
        out += [paragraph(f'• {line}', 'Normal') for line in found['designer']]
    if found['warnings']:
        out.append(paragraph('These spoil the piece if you miss them', 'Heading3'))
        out += [paragraph(f'• {line}', 'Normal') for line in found['warnings']]
    if found['missing']:
        out.append(paragraph('Missing from this sheet', 'Heading3'))
        out += [paragraph(f'• {line}: {MISSING}', 'Normal') for line in found['missing']]
    return out
