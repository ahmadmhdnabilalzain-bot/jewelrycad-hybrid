"""How to make this piece: the working guide for a new worker, a PDF of its own beside the spec sheet. The general steps,
their figures and safety come from knowledge/expert/workshop_process/steps.yaml; the piece's own facts from the code and
from its making.yaml (agent/MAKING_YAML.md). Nothing is filled in: what is not given is said to be missing, and a guide
with anything missing is headed NOT COMPLETE."""
from __future__ import annotations

import csv
import io
import re
from pathlib import Path
from types import SimpleNamespace
from xml.sax.saxutils import escape

import numpy as np
import trimesh
import yaml

import export
import weight
from bench import guide_drawings, how_made, making as making_file, split

ROOT = Path(__file__).resolve().parents[2]
PRINTERS = ROOT / 'knowledge' / 'expert' / 'gold_production' / 'printers.csv'
STEPS = ROOT / 'knowledge' / 'expert' / 'workshop_process' / 'steps.yaml'
QUESTIONS = ROOT / 'knowledge' / 'open_questions.yaml'
GOLD, CAST, OTHER, LINE = (235, 190, 90), (170, 170, 185), (150, 190, 230), (60, 90, 200)

# every word the guide prints of its own, in one place, for the other languages later
WORDS = {
    'title': 'How to make this piece', 'incomplete': 'NOT COMPLETE: read the list of what is missing before you start.',
    'waxes': 'Wax parts to print', 'bought': 'Parts not cast (bought or made by hand)', 'order': 'The steps, in order',
    'parts': 'The parts', 'head': ['No.', 'Part', 'Quantity', 'Made how', 'Metal', 'Grams each'], 'files': 'Files to print',
    'blank': ': ______________', 'this_alloy': 'Your alloy', 'alloy_sheet': 'alloy sheet', 'which': "maker's sheet (ask the master which)", 'see': 'see the', 'fit': 'fit', 'stands': 'How each part stands on the plate, as in its file',
    'cast': 'cast from wax', 'hand': 'made by hand', 'ready': 'bought ready made', 'before': 'Before you start',
    'do': 'What you do', 'tools': 'Tools', 'materials': 'Materials', 'chemicals': 'Chemicals', 'figures': 'Figures', 'time': 'Time',
    'check': 'Stop and check', 'stop': 'Stop and call the master if', 'wrong': 'What goes wrong, and the cure',
    'safety': 'Safety', 'shop': 'Shop practice, to be confirmed by your foreman.', 'open': 'Not confirmed: ask the master', 'piece_facts': 'For this piece', 'drawing': 'Drawing at true size',
    'print_true': 'Print this page at 100 %. The bar below is 10 mm: measure it before you use the drawing.',
    'join': 'Join', 'joins_of': 'The joins, one by one', 'before_join': 'before', 'after_join': 'after: the red faces meet',
    'end': 'Last check, tick and sign', 'shop_list': 'Shop practice steps, for one experienced worker to sign',
    'sources': 'Sources (grade A best, C weakest)', 'missing': 'Missing from this guide',
    'unconfirmed': '(not confirmed by two sources)',
}


def pick(steps: list, facts: dict) -> list:
    """The steps this piece needs. facts: karat, colour, cast (how many waxes), joins (set of `how`), hinges, stones,
    finish (set), harden."""
    needed = {
        's07_rubber_mould_and_wax': False,                  # the printed wax route; rubber only where an order asks
        's19_fit_dry': facts['cast'] > 1,
        's20_prepolish_hidden': bool(facts['joins']),
        's21_solder_and_laser': bool(facts['joins'] & {'solder', 'laser weld'}),
        's22_rivets_pins_hinges': bool(facts['hinges'] or facts['joins'] & {'rivet', 'press', 'screw'}),
        's23_harden_18k': facts['harden'],
        's25_set_stones': bool(facts['stones']),
        's28_blacken_enamel_plate': bool(facts['finish']),
    }
    return [s for s in steps if needed.get(s['id'], True) and 'printed_wax' in s['applies']['route']
            and facts['karat'] in s['applies']['karat']]


# ------------------------------------------------------------------------------------------------------- pictures

def _draw(meshes, size, eye=(1.0, 0.8, 1.0), scale=None, middle=None):
    """(picture, point -> pixel) of [(mesh, colour)] on a white square of `size` px, flat shaded."""
    from PIL import Image, ImageDraw

    eye = np.asarray(eye, float) / np.linalg.norm(eye)
    right = np.cross((0.0, 1.0, 0.0), eye)
    right /= np.linalg.norm(right)
    up = np.cross(eye, right)
    light = (eye + 0.6 * up + 0.3 * right) / np.linalg.norm(eye + 0.6 * up + 0.3 * right)
    tri = np.concatenate([m.triangles for m, _ in meshes])
    normal = np.concatenate([m.face_normals for m, _ in meshes])
    colour = np.concatenate([np.tile(c, (len(m.faces), 1)) for m, c in meshes])
    flat = np.stack([tri @ right, -(tri @ up)], -1)
    lo, hi = flat.reshape(-1, 2).min(0), flat.reshape(-1, 2).max(0)
    scale, centre = scale or 0.84 * size / max(hi - lo), (lo + hi) / 2 if middle is None else np.array((middle @ right, -(middle @ up)))
    img = Image.new('RGB', (size, size), (255, 255, 255))
    pen = ImageDraw.Draw(img)
    seen = normal @ eye > 0
    tone = 0.25 + 0.75 * np.maximum(normal @ light, 0.0)
    for k in np.argsort((tri @ eye).mean(1)):
        if seen[k]:
            pen.polygon([tuple(q) for q in (flat[k] - centre) * scale + size / 2],
                        fill=tuple(int(v) for v in colour[k] * tone[k]))
    return img, lambda p: (np.array((p @ right, -(p @ up))) - centre) * scale + size / 2


def _number(pen, at, n, font):
    x, y = float(at[0]), float(at[1])
    pen.ellipse([x - 24, y - 24, x + 24, y + 24], fill=(255, 255, 255), outline=(0, 0, 0), width=3)
    pen.text((x, y), str(n), fill=(0, 0, 0), font=font, anchor='mm')


def parts_picture(items: list):
    """The whole piece above with each part's number in a circle where it sits, and every part below by itself, cast or
    not, as large as its cell. items: (number, plain name, mesh, cast)."""
    from PIL import Image, ImageDraw, ImageFont

    width, cell, across = 1500, 500, 3
    font = ImageFont.load_default(size=34)
    whole, to = _draw([(m, GOLD if cast else OTHER) for _, _, m, cast in items], width)
    img = Image.new('RGB', (width, width + -(-len(items) // across) * (cell + 50)), (255, 255, 255))
    img.paste(whole, (0, 0))
    pen = ImageDraw.Draw(img)
    placed = []
    for i, (n, name, mesh, cast) in enumerate(items):
        corner = np.array((i % across * cell, width + i // across * (cell + 50)))
        one, _ = _draw([(mesh, CAST if cast else OTHER)], cell)
        img.paste(one, (int(corner[0]), int(corner[1]) + 50))
        target = to(mesh.bounds.mean(0))
        # the circle stands beside the part, clear of the circles before it
        at = target + (90 if target[0] > width / 2 else -90, 0)
        while any(np.linalg.norm(at - other) < 56 for other in placed):
            at = at + (0, 56)
        at = np.clip(at, 30, width - 30)
        placed.append(at)
        pen.line([tuple(at), tuple(target)], fill=LINE, width=3)
        pen.ellipse([tuple(target - 6), tuple(target + 6)], fill=LINE)
        _number(pen, at, n, font)
        _number(pen, corner + (32, 32), n, font)
        pen.text(tuple(corner + (68, 32)), name, fill=(0, 0, 0), font=font, anchor='lm')
    return img


def investment_picture():
    """Our own line drawing: weigh the powder under extraction, mix, vacuum, pour down the flask wall."""
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new('RGB', (1600, 440), (255, 255, 255))
    d = ImageDraw.Draw(img)
    font, k = ImageFont.load_default(size=30), (0, 0, 0)
    for i, words in enumerate(('1 weigh, extraction on', '2 mix', '3 vacuum', '4 pour down the wall')):
        x = i * 400
        d.text((x + 200, 400), words, fill=k, font=font, anchor='mm')
    d.polygon([(90, 40), (310, 40), (250, 100), (150, 100)], outline=k, width=5)             # hood
    d.line([(200, 40), (200, 8)], fill=k, width=5)
    for x in (160, 200, 240):
        d.line([(x, 190), (x, 130)], fill=k, width=3)
        d.polygon([(x - 8, 140), (x + 8, 140), (x, 120)], fill=k)
    d.chord([130, 170, 270, 280], 0, 180, outline=k, width=5)                                # bowl
    d.rectangle([100, 290, 300, 350], outline=k, width=5)                                    # scale
    d.text((200, 320), 'scale', fill=k, font=font, anchor='mm')
    d.chord([500, 120, 700, 340], 0, 180, outline=k, width=5)                                # mixing bowl
    d.line([(600, 60), (600, 290)], fill=k, width=7)
    d.ellipse([565, 270, 635, 310], outline=k, width=5)
    d.arc([540, 60, 660, 130], 200, 340, fill=k, width=4)
    d.arc([900, 60, 1100, 260], 180, 360, fill=k, width=5)                                   # bell
    d.line([(900, 160), (900, 320)], fill=k, width=5)
    d.line([(1100, 160), (1100, 320)], fill=k, width=5)
    d.line([(870, 320), (1130, 320)], fill=k, width=8)
    d.chord([945, 210, 1055, 310], 0, 180, outline=k, width=5)
    for x, y in ((975, 245), (1000, 220), (1030, 238), (995, 190)):
        d.ellipse([x - 7, y - 7, x + 7, y + 7], outline=k, width=3)                          # bubbles
    d.rectangle([1360, 150, 1500, 330], outline=k, width=5)                                  # flask
    d.line([(1430, 330), (1430, 210)], fill=k, width=6)                                      # tree
    for y, way in ((230, -1), (230, 1), (275, -1), (275, 1)):
        d.line([(1430, y + 20), (1430 + 35 * way, y)], fill=k, width=5)
    d.line([(1250, 60), (1330, 100), (1370, 140)], fill=k, width=5)                          # jug and stream
    d.polygon([(1225, 30), (1310, 70), (1280, 120), (1215, 80)], outline=k, width=5)
    d.line([(1370, 140), (1372, 300)], fill=k, width=8)
    return img


SEAM, TOUCH = (230, 40, 30), 0.25         # the colour of the faces that meet; mm within which two parts count as meeting


def _seam_faces(mesh, other):
    """(the mesh cut finer near `other`, which of its faces lie on it)."""
    from scipy.spatial import cKDTree

    cloud = cKDTree(np.asarray(trimesh.sample.sample_surface_even(other, 40000, seed=0)[0]))
    reach = cloud.query(mesh.triangles_center)[0]
    longest = np.linalg.norm(mesh.triangles - np.roll(mesh.triangles, 1, axis=1), axis=2).max(1)
    near = reach < TOUCH + longest                  # a long triangle may touch with its middle far off
    if near.any():
        close = mesh.submesh([np.nonzero(near)[0]], append=True)
        v, f = trimesh.remesh.subdivide_to_size(close.vertices, close.faces, 0.35, max_iter=12)
        fine = trimesh.Trimesh(v, f, process=False)
        rest = mesh.submesh([np.nonzero(~near)[0]], append=True) if (~near).any() else None
        mesh = trimesh.util.concatenate([fine, rest]) if rest is not None else fine
    return mesh, cloud.query(mesh.triangles_center)[0] < TOUCH


def join_pictures(put, into, size=700):
    """(before: the two parts apart with an arrow, after: together, whether they meet in the model)."""
    from PIL import ImageDraw

    way = put.bounds.mean(0) - into.bounds.mean(0)
    way = way / np.linalg.norm(way) if np.linalg.norm(way) > 1e-6 else np.array((0.0, 0.0, 1.0))
    side = np.cross(way, (0.3, 1.0, 0.2) if abs(way[1]) < 0.9 else (1.0, 0.0, 0.3))
    side /= np.linalg.norm(side)
    eye = side + 0.55 * way                          # from a little on the side the part comes from: the seat is seen
    if eye[2] < 0 and abs(way[2]) < 0.7:
        eye = -side + 0.55 * way
    (a, on_a), (b, on_b) = _seam_faces(put, into), _seam_faces(into, put)
    split_up = lambda m, on, shift: [(m.submesh([np.nonzero(pick)[0]], append=True).apply_translation(shift), colour)
                                     for pick, colour in ((on, SEAM), (~on, GOLD)) if pick.any()]
    gap = 0.4 * float(max(put.extents.max(), into.extents.max()))
    before, to = _draw(split_up(a, on_a, way * gap) + split_up(b, on_b, (0, 0, 0)), size, eye)
    tail, tip = to(put.bounds.mean(0) + way * gap), to(into.bounds.mean(0) + way * float(np.abs(way) @ into.extents) / 2)
    off = np.array((0.28 * size if (tail[0] + tip[0]) / 2 < size / 2 else -0.28 * size, 0.0))
    tail, tip = tail + off, tip + off
    if np.linalg.norm(tip - tail) > 20:
        pen, along = ImageDraw.Draw(before), (tip - tail) / np.linalg.norm(tip - tail)
        across = np.array((-along[1], along[0]))
        pen.line([tuple(tail), tuple(tip - along * 20)], fill=(0, 0, 0), width=7)
        pen.polygon([tuple(tip), tuple(tip - along * 34 + across * 18), tuple(tip - along * 34 - across * 18)], fill=(0, 0, 0))
    after, _ = _draw(split_up(a, on_a, (0, 0, 0)) + split_up(b, on_b, (0, 0, 0)), size, eye)
    return before, after, bool(on_a.any() and on_b.any())


def stood(mesh, normal=None):
    """The part as its file stands it on the plate (bench.split)."""
    return split.casting_position(mesh, normal)


def plate_picture(lies, size=600):
    """One part standing on a plate, z up."""
    turn = trimesh.transformations.rotation_matrix(-np.pi / 2, (1, 0, 0))
    part = lies.copy().apply_translation(-np.append(lies.bounds.mean(0)[:2], 0))
    wide = 1.5 * float(max(lies.extents))
    plate = trimesh.creation.box((wide, wide, 0.04 * wide))
    plate.apply_translation((0, 0, -0.021 * wide))
    v, f = trimesh.remesh.subdivide_to_size(plate.vertices, plate.faces, wide / 12)
    ground, part = trimesh.Trimesh(v, f, process=False).apply_transform(turn), part.apply_transform(turn)
    return _draw([(ground, (215, 215, 215)), (part, CAST)], size, (0.8, 0.7, 1.0))[0]


def _view_picture(items):
    return _draw([(m, GOLD if cast else OTHER) for _, _, m, cast in items], 1200)[0]


# step id -> picture; steps pictured from the piece itself (plate, joins) are not here
PICTURES = {'s11_invest': lambda items: investment_picture(),
            **{step: (lambda items, step=step: guide_drawings.picture(step)) for step in guide_drawings.PANELS}}


# ------------------------------------------------------------------------------------------------------- the guide

def _facts(piece, making: dict) -> SimpleNamespace:
    order = piece.order
    cast = list(getattr(piece, 'parts', ()) or ())
    if not cast and not isinstance(getattr(piece, 'castings', ()), str):
        cast = [(c[0], c[1]) for c in getattr(piece, 'castings', ())]
    cast = cast or [('piece', piece.metal)]
    names = making.get('names') or {}
    plain = lambda n: names.get(n) or how_made._words(n)
    gold = export.METALS[order.metal]['label']
    times = getattr(piece, 'times', None) or (1,) * len(cast)
    files = getattr(piece, 'files', None) or {}
    items, rows, missing = [], [], []
    for i, (name, mesh) in enumerate(cast, 1):
        if not (file := files.get(name)):           # a sign-off gives the names; without one they are worked out
            file = (split.part_name(order, split.given_plan(order, tuple(cast)), i, name, mesh, times[i - 1])
                    if len(cast) > 1 else export.stl_name({'metal': order.metal}, order.design))
        grams = abs(mesh.volume) * weight.density(order.karat, order.colour) / 1000
        items.append((i, plain(name), mesh, True))
        rows.append([i, plain(name), times[i - 1], WORDS['cast'], gold, f'{grams:.2f}', file])
    drawings = making.get('drawings') or {}
    for j, (name, mesh) in enumerate(piece.findings, len(cast) + 1):
        drawing = drawings.get(name)
        if not drawing:
            missing.append(f'{plain(name)}: it is not cast and has no drawing')
        ready = bool(drawing and drawing.get('bought'))
        metal = ((drawing or {}).get('stock') or {}).get('metal', gold)
        grams = abs(mesh.volume) * weight.density(order.karat, order.colour) / 1000
        items.append((j, plain(name), mesh, False))
        rows.append([j, plain(name), 1, WORDS['ready'] if ready else WORDS['hand'], metal, f'{grams:.2f}', '-'])
    missing += [f'plain name of {n}' for n, _ in (*cast, *piece.findings) if n not in names]
    joins = making.get('joins') or []
    stones = list(piece.stones)
    closing = getattr(piece.assembly, 'closures', ())
    finish = {name for name, _ in piece.fills} if getattr(piece, 'fills', ()) else set()
    if order.colour == 'white' or getattr(piece, 'plated', ()):
        finish.add('plating')
    facts = {'karat': order.karat, 'cast': sum(times), 'joins': {j['how'] for j in joins},
             'hinges': getattr(piece.assembly, 'hinges', ()), 'stones': stones, 'finish': finish,
             'harden': any(getattr(c.spring, 'state', '') == 'hardened' for c in closing)}
    return SimpleNamespace(cast=cast, named=[*cast, *piece.findings], items=items, rows=rows, missing=missing, facts=facts, joins=joins, plain=plain, stones=stones)


def _own_lines(step_id: str, got, making: dict) -> list[str]:
    """What this piece itself says at one step."""
    plain = got.plain
    if step_id in ('s01_check_file', 's02_place_on_plate', 's03_print'):
        return [f'{row[2]} x part {row[0]}, {row[1]}: file {row[6]}' for row in got.rows if row[6] != '-']
    if step_id in ('s05_remove_support_wax', 's15_break_out', 's20_prepolish_hidden'):
        lines = [f'Wash out {plain(w["casting"])}: {w["where"]}, through {w["way_out"]}.' for w in making.get('wash_out') or ()]
        if step_id == 's20_prepolish_hidden':
            lines = [str(v) for v in (making.get('finish') or {}).get('before_joining', ())]
        return lines
    if step_id in ('s19_fit_dry', 's21_solder_and_laser', 's22_rivets_pins_hinges'):
        wanted = ('rivet', 'press', 'screw') if step_id == 's22_rivets_pins_hinges' else ('solder', 'laser weld')
        return [f'{n}. {j["how"]} {plain(j["put"])} into {plain(j["into"])}: {j["where"]}'
                + (f'; {j["grade"]} solder' if j.get('grade') else '') + (f'; set by eye: {j["set_by_eye"]}' if j.get('set_by_eye') else '')
                for n, j in enumerate((j for j in got.joins if j['how'] in wanted), 1)]
    if step_id == 's26_polish':
        finish = making.get('finish') or {}
        return [f'{k.replace("_", " ")}: {", ".join(map(str, v))}' for k, v in finish.items() if k != 'before_joining']
    if step_id == 's25_set_stones':
        return [f'{s.shape} {s.size_label} mm {s.material.replace("_", " ")}, {s.setting}' for s in got.stones]
    if step_id == 's30_last_checks':
        return ([f'{(making.get("close") or {}).get("how")}'] if making.get('close') else []) + list(making.get('warnings') or ())
    return []


def _brands(said: str) -> set:
    """The maker names of the printers file, so that none is written here. A word the steps also write small
    (casting) is an ordinary word and stays."""
    with PRINTERS.open(encoding='utf-8', newline='') as f:
        names = {(row['applies_to'] or '').split(' ')[0] for row in csv.DictReader(f)}
    return {n for n in names if len(n) > 2 and n[:1].isupper() and n.isalpha() and not re.search(rf'\b{n.lower()}\b', said)}


def _unbranded(text: str, brands: set) -> str:
    """The worker's text: no maker's name, no metal this piece is not, in brackets or out of them."""
    text = re.sub(r'\s*\((?=[^()]*(?:\b[A-Z][a-z]+|[Pp]latinum))[^()]*\)', '', str(text))
    for brand in brands:
        text = re.sub(rf'\b{brand}\b *', '', text)
    return text.strip()


def _fits(line: str, stones) -> bool:
    """False for a line only about stones on a piece with none. Safety lines are not asked."""
    return bool(stones) or not re.search(r'\bstones?\b', line, re.I) \
        or bool(re.search(r'\b(steel|parts?|weight)\b', line, re.I))


def _other_alloy(about: str, order) -> bool:
    """A figure that is about another karat or another colour of gold than this piece's."""
    karats = re.findall(r'\b(\d\d)k\b', about)
    if karats and order.karat.rstrip('k') not in karats:
        return True
    colours = set(re.findall(r'\b(yellow|white|rose)(?= gold)|(?<=\dk )(yellow|white|rose)\b', about))
    colours = {a or b for a, b in colours}
    if re.search(r'(palladium|nickel)[ -]white|white gold', about):
        colours.add('white')
    return bool(colours) and order.colour not in colours


def _sheet(step: dict, about: str) -> str:
    """Which maker's sheet has the figure, and a line for the master to write it on, once."""
    words = lambda t: set(re.findall(r'[a-z]{4,}', str(t).lower()))
    sheets = step.get('maker_sheet') or ()
    best = max(sheets, key=lambda m: len(words(about) & words(f'{m["sheet"]} {m["read"]}')), default=None)
    return f'{WORDS["see"]} {best["sheet"] if best else WORDS["which"]}{WORDS["blank"]}'


def _plates(piece, got) -> list:
    """(picture, caption) of every casting as it stands on the plate: from its written file where the sign-off gave
    one, which is the truth; none for a single casting, whose file the code does not stand for the printer."""
    cast = got.cast
    if len(cast) < 2:
        return []
    written, plan = getattr(piece, 'stls', None) or {}, None
    if piece.order.joint:
        plan = split.given_plan(piece.order, tuple(cast))
    out = []
    for number, (name, mesh) in enumerate(cast, 1):
        lies = (trimesh.load(written[name]) if name in written
                else stood(mesh, split._seam_normal(plan, name) if plan else None))
        x, y, z = lies.extents
        out.append((plate_picture(lies), f'{number}: {got.plain(name)}, {x:.1f} x {y:.1f} x {z:.1f} mm ({z:.1f} high)'))
    return out


def write(piece, making: dict, path, steps_file=STEPS, lacking=(), weight='standard') -> dict:
    """The guide at `path`; {'path', 'steps': ids, 'missing': lines}. lacking: what the sign-off already knows is missing."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm as MM
    from reportlab.platypus import (CondPageBreak, Flowable, Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                    Table, TableStyle)

    book = yaml.safe_load(Path(steps_file).read_text(encoding='utf-8'))
    questions = {q.get('row'): q for q in yaml.safe_load(QUESTIONS.read_text(encoding='utf-8'))['questions']}
    making = making_file.of(making, weight)
    got = _facts(piece, making)
    steps = pick(book['steps'], got.facts)
    meshes = {name: mesh for name, mesh in got.named}
    plates = _plates(piece, got)
    joins = [(n, j, join_pictures(meshes[j['put']], meshes[j['into']])) for n, j in enumerate(got.joins, 1)
             if j['put'] in meshes and j['into'] in meshes]
    by_hand = ('solder', 'laser weld')
    shown = {'s19_fit_dry': joins, 's21_solder_and_laser': [x for x in joins if x[1]['how'] in by_hand],
             's22_rivets_pins_hinges': [x for x in joins if x[1]['how'] not in by_hand]}
    missing = [*lacking, *got.missing]
    missing += [f'join {n}: {got.plain(j["put"])} and {got.plain(j["into"])} do not meet in the model' for n, j, p in joins if not p[2]]
    missing += [f'step {n}, {s["title"]}: no picture yet' for n, s in enumerate(steps, 1) if s['id'] not in PICTURES and not shown.get(s['id'])
                and not (s['id'] == 's02_place_on_plate' and plates)]

    ids = {s['id']: s for s in steps}
    if 's08_sprues_and_tree' in ids:
        missing.append('where the gates and feeders go on each part: the code does not set them yet')
    if (weigh := ids.get('s09_weigh_wax_and_gold')) and not any(piece.order.karat in str(f['for']) for f in weigh['figures']):
        missing.append(f'grams of {piece.order.karat} gold for each gram of wax: no source gives it')

    body = ParagraphStyle('body', fontName='Helvetica', fontSize=11, leading=14)
    head = ParagraphStyle('head', parent=body, fontName='Helvetica-Bold', fontSize=16, leading=20, spaceAfter=6, keepWithNext=1)
    sub = ParagraphStyle('sub', parent=body, fontName='Helvetica-Bold', fontSize=12, leading=15, spaceBefore=6, keepWithNext=1)
    title = ParagraphStyle('title', parent=head, fontSize=24, leading=30)
    wide = 180 * MM

    numbers, brands = {}, _brands(str(book['steps']))          # source key -> its small number, in the order first used

    def p(text, style=body, src=()):
        marks = ', '.join(str(numbers.setdefault(k, len(numbers) + 1)) for k in src)
        return Paragraph(escape(str(text)) + (f'<super> {marks}</super>' if marks else ''), style)

    def listed(lines, numbered=False):
        return [p(f'{f"{i}." if numbered else "•"} {line}') for i, line in enumerate(lines, 1)]

    def said(lines):
        """The steps file's lines as this worker reads them."""
        own = (re.sub(r'\s*\([^()]*\)', lambda m: '' if _other_alloy(m[0], piece.order) else m[0], str(x)) for x in lines)
        return [_unbranded(x, brands) for x in own if _fits(x, got.stones) and not _other_alloy(x, piece.order)]

    def grid(rows, widths, frame=False):
        t = Table([[v if isinstance(v, list) else p(v) for v in r] for r in rows], colWidths=[w * MM for w in widths],
                  splitByRow=1, repeatRows=0 if frame else 1)
        t.setStyle(TableStyle([('GRID', (0, 0), (-1, -1), 0.6, colors.black), ('VALIGN', (0, 0), (-1, -1), 'TOP')]))
        return t

    def framed(lines, thick=1.5):
        t = Table([[line] for line in lines], colWidths=[wide], splitByRow=1)
        t.setStyle(TableStyle([('BOX', (0, 0), (-1, -1), thick, colors.black)]))
        return t

    def picture(img, most_wide=wide, most_high=200 * MM):
        buffer = io.BytesIO()
        img.save(buffer, 'PNG')
        buffer.seek(0)
        scale = min(most_wide / img.width, most_high / img.height)
        return Image(buffer, width=img.width * scale, height=img.height * scale)

    class TrueSize(Flowable):
        """A part's wire or sheet drawing at 1:1, with a 10 mm bar."""
        def __init__(self, points, closed):
            super().__init__()
            self.points = np.asarray(points, float) - np.min(points, 0)
            self.closed = closed
            self.width, self.height = (self.points.max(0) + (2, 14)) * MM

        def draw(self):
            c = self.canv
            line = c.beginPath()
            at = (self.points + (1, 12)) * MM
            line.moveTo(*at[0])
            for q in at[1:]:
                line.lineTo(*q)
            if self.closed:
                line.close()
            c.setLineWidth(0.8)
            c.drawPath(line)
            c.line(1 * MM, 4 * MM, 11 * MM, 4 * MM)
            for x in (1, 11):
                c.line(x * MM, 3 * MM, x * MM, 5 * MM)
            c.setFont('Helvetica', 11)
            c.drawString(13 * MM, 3 * MM, '10 mm')

    not_cast = len(piece.findings)
    story = [p(f'{WORDS["title"]}: {making.get("title") or piece.order.kind.capitalize()} {piece.order.design}', title)]
    if missing:
        story.append(framed([p(WORDS['incomplete'], sub)], 2.5))
    story += [Spacer(1, 3 * MM), picture(_view_picture(got.items), 110 * MM, 100 * MM),
              p(f'{WORDS["waxes"]}: {got.facts["cast"]}. {WORDS["bought"]}: {not_cast}.'
                + (f' Make {making["make"]} of this piece.' if making.get('make', 1) > 1 else ''), sub),
              p(WORDS['order'], sub)]
    glance = [f'{n}. {s["title"]}' + ''.join(f' ({_unbranded(t["what"], brands)}: {t["value"]} {t["unit"]})' for t in s['time']
                                              if t.get('settled') is not False and _fits(t['what'], got.stones))
              for n, s in enumerate(steps, 1)]
    half = (len(glance) + 1) // 2
    story += [grid([[[p(line) for line in glance[:half]], [p(line) for line in glance[half:]]]], [90, 90], frame=True),
              PageBreak(), p(WORDS['parts'], head), picture(parts_picture(got.items), wide, 250 * MM),
              PageBreak(), p(WORDS['parts'], head),
              grid([WORDS['head'], *(row[:6] for row in got.rows)], [12, 60, 22, 34, 32, 20]),
              p(WORDS['files'], sub), *[p(f'{row[0]}: {row[6]}') for row in got.rows if row[6] != '-']]

    for n, s in enumerate(steps, 1):
        story += [PageBreak(), p(f'Step {n}. {s["title"]}', head)]
        if s['id'] in PICTURES:
            story += [picture(PICTURES[s['id']](got.items), wide, 70 * MM)]
        if s.get('shop_practice'):
            story.append(framed([p(WORDS['shop'], sub)]))
        if s.get('safety_say'):
            story += [Spacer(1, 2 * MM), framed([p(s['safety_say'], sub)], 2.5)]
        if s['id'] == 's02_place_on_plate' and plates:
            cells = [[picture(img, 58 * MM, 58 * MM), p(caption)] for img, caption in plates]
            cells += [''] * (-len(cells) % 3)
            story += [p(WORDS['stands'], sub), grid([cells[i:i + 3] for i in range(0, len(cells), 3)], [60, 60, 60], frame=True)]
        for number, j, (first, last, _) in shown.get(s['id']) or ():
            story += [CondPageBreak(105 * MM), p(f'{WORDS["join"]} {number}: {WORDS["fit"] if s["id"] == "s19_fit_dry" else j["how"]} {got.plain(j["put"])} into {got.plain(j["into"])}', sub),
                      grid([[[picture(first, 88 * MM, 80 * MM), p(WORDS['before_join'])],
                             [picture(last, 88 * MM, 80 * MM), p(WORDS['after_join'])]]], [90, 90], frame=True),
                      p(j['where'] + (f'; {j["grade"]} solder' if j.get('grade') else '')
                        + (f'; set by eye: {j["set_by_eye"]}' if j.get('set_by_eye') else ''))]
        if s['id'] != 's19_fit_dry' and (own := _own_lines(s['id'], got, making)) and not shown.get(s['id']):
            story += [p(WORDS['piece_facts'], sub), framed([p(line) for line in own])]
        for heading, lines, numbered in ((WORDS['before'], s['before_you_start'], False), (WORDS['do'], s['do'], True),
                                         *((v['name'], v['do'], True) for v in s.get('variants') or ())):
            if lines := said(lines):
                story.append(KeepTogether([p(_unbranded(heading, brands), sub), *listed(lines, numbered)]))
        doubted = [f'{f["value"]} {f["unit"]}' for f in (*s['figures'], *s['time']) if f.get('settled') is False]
        given = {(f.get('value'), f.get('unit')) for f in s['figures']}

        def figure(f):
            about = str(f.get('for', f.get('what', '')))
            value = _sheet(s, about) if f.get('settled') is False else f'{f.get("value", "")} {f.get("unit", "")}'.strip()
            return p(f'{_unbranded(about, brands)}: {value}', src=f.get('src', ()))

        def chemical(c):
            if c.get('settled') is False:
                return p(f'{_unbranded(c["name"], brands)}: {_sheet(s, c["name"])}', src=c.get('src', ()))
            told_ = (str(c[k]) for k in ('strength', 'temperature', 'time', 'use') if c.get(k))
            told_ = '; '.join(_sheet(s, c['name']) if any(d in t for d in doubted) else _unbranded(t, brands) for t in told_)
            return p(f'{_unbranded(c["name"], brands)}: {told_}', src=c.get('src', ()))

        def about(f):
            text = f'{f.get("for", f.get("what", ""))} {f.get("when", "")}'
            return _fits(text, got.stones) and not _other_alloy(text, piece.order)
        box = [(WORDS['tools'], [p(x) for x in said(s['tools'])]), (WORDS['materials'], [p(x) for x in said(s['materials'])]),
               (WORDS['chemicals'], [chemical(c) for c in s['chemicals']
                                      if not _other_alloy(f'{c["name"]} {c.get("use", "")}', piece.order)]),
               (WORDS['figures'], [figure(f) for f in s['figures'] if about(f)]),
               (WORDS['time'], [figure(f) for f in s['time'] if about(f) and (f.get('value'), f.get('unit')) not in given])]
        named = [f for f in s['figures'] if re.search(r'\b\d\dk\b', str(f.get('for', '')))]
        if named and not any(about(f) for f in named):          # the step has figures by alloy and none is this one
            alloy = export.METALS[piece.order.metal]['label']
            alloy = f'{piece.order.karat} {piece.order.colour} gold' if 'gold' in alloy else alloy
            box.insert(3, (WORDS['this_alloy'], [p(f'{alloy}: {WORDS["see"]} {WORDS["alloy_sheet"]}{WORDS["blank"]}')]))
        if rows := [[k, v] for k, v in box if v]:
            story += [Spacer(1, 2 * MM), grid(rows, [30, 150], frame=True)]
        story += [p(WORDS['check'], sub), framed([p(f'[ ] {x}') for x in said(s['good'])] + [p(WORDS['stop'], sub)]
                                                 + [p(f'• {x}') for x in said(s['stop_if'])])]
        if wrong := said(f'{w["problem"]}: {w["cure"]}' for w in s['wrong']):
            story.append(KeepTogether([p(WORDS['wrong'], sub), *listed(wrong)]))
        safety = [p(f'• {line["line"]}' + ('' if line.get('settled') else f' {WORDS["unconfirmed"]}'), src=line.get('src', ()))
                  for line in s.get('safety_lines') or ()]
        safety = safety or listed(f'{k}: {v}' for k, v in s['safety'].items() if v)
        story += [p(WORDS['safety'], sub), *safety] if safety else []
        if opened := [questions.get(row, {}) for row in s.get('open') or ()]:
            story += [p(WORDS['open'], sub), *listed(q.get('question') or q.get('to_close') or q.get('row', '') for q in opened)]
        if not s.get('sources_for_do') and not s.get('shop_practice'):
            story.append(p(WORDS['shop']))
        for k in s.get('sources_for_do') or ():
            numbers.setdefault(k, len(numbers) + 1)

    for name, mesh in piece.findings:
        d = (making.get('drawings') or {}).get(name)
        if not d:
            continue
        story += [PageBreak(), p(f'{got.plain(name)}: {WORDS["drawing"] if not d.get("bought") else WORDS["ready"]}', head)]
        if d.get('bought'):
            story.append(p(d['bought']))
            continue
        stock = d['stock']
        story += [p(f'{stock["form"]}, {stock["metal"]}, {stock["size_mm"]} mm, {stock["temper"]}'
                    + (f', cut {d["cut_mm"]} mm' if d.get('cut_mm') else '')),
                  *listed([f'{b["say"]}: radius {b["radius_mm"]} mm' for b in d.get('bends', ())]),
                  *listed(d['how'], True), p(WORDS['print_true']), Spacer(1, 4 * MM),
                  TrueSize(d.get('outline') or d['path'], 'outline' in d)]

    story += [PageBreak(), p(WORDS['end'], head),
              *[p(f'[ ] {x}') for x in said(steps[-1]['good'])], *[p(f'[ ] {x}') for x in _own_lines('s30_last_checks', got, making)],
              Spacer(1, 6 * MM), p('Name: ______________________   Date: ______________   Signed: ______________________'),
              p(WORDS['shop_list'], sub),
              *[p(f'[ ] Step {n}. {s["title"]}') for n, s in enumerate(steps, 1) if s.get('shop_practice')],
              p('Name: ______________________   Signed: ______________________')]
    if missing:
        story += [p(WORDS['missing'], sub), *listed(missing)]
    story += [p(WORDS['sources'], sub),
              *[p(f'{i}. {book["sources"][k]["name"]}, grade {book["sources"][k]["grade"]}') for k, i in numbers.items() if k in book['sources']]]

    def page(canvas, doc):
        canvas.setFont('Helvetica', 11)
        canvas.drawString(15 * MM, 8 * MM, f'{piece.order.design}: {WORDS["title"].lower()}')
        canvas.drawRightString(A4[0] - 15 * MM, 8 * MM, f'page {doc.page}')

    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=15 * MM, rightMargin=15 * MM, topMargin=12 * MM,
                      bottomMargin=16 * MM, title=f'{WORDS["title"]}: {piece.order.design}').build(story, onFirstPage=page, onLaterPages=page)
    return {'path': Path(path), 'steps': [s['id'] for s in steps], 'missing': missing}
