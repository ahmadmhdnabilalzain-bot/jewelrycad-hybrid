"""bench/corrections.py: a part the picture shows that cannot be made is replaced, told, and excused at its place only.
    python engine/bench/test_corrections.py
"""
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import trimesh
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import final_check

from bench import break_through, camera, corrections, judging, reading, versions
from bench.checklist import Order
from bench.piece import Piece
from jeweller import judge, likeness

PX = 20                                                            # per mm
GOLD, GROUND = (200, 160, 60), (64, 64, 64)
CAM = camera.facing((600, 600), 1 / PX, (300, 300))                # straight on: +X right, +Y up
CLASP = {'part': 'clasp', 'element': 'clasp', 'shows': 'a closed ring where the clasp should be',
         'why': 'it has no tongue or spring, so it cannot be opened', 'built': 'a box clasp of the same width',
         'asked': False, 'box': [100, 100, 150, 150]}


def given(*rows, **more) -> dict:
    return {'kind': 'bracelet.tennis', 'worn': 'on a wrist', 'metal': '18k yellow', 'size': 'not given',
            'elements': [{'name': 'not in the vocabulary', 'words': 'clasp', 'count': 1, 'technique': 'plain', 'role': 'main'}],
            'corrections': list(rows), **more}


def read(*rows):
    return reading.parse(given(*rows), 'r.yaml').corrections


def refused(row: dict, said: str) -> None:
    try:
        read(row)
    except reading.ReadingError as e:
        assert said in str(e), f'{said!r} not in {e}'
    else:
        raise AssertionError(f'not refused: {row}')


def at(*box, part: str = 'clasp') -> tuple:
    return read(CLASP | {'box': list(box), 'part': part})


# ---- the reading ----

def test_a_reading_carries_its_corrections_and_none_is_none():
    (c,) = read(CLASP)
    assert (c.part, c.element, c.asked, c.box) == ('clasp', 'clasp', False, (100, 100, 150, 150))
    assert reading.parse(given(), 'r.yaml').corrections == ()


def test_a_row_that_says_less_than_it_must_is_refused():
    refused({k: v for k, v in CLASP.items() if k != 'why'}, "missing ['why']")
    refused({k: v for k, v in CLASP.items() if k != 'box'}, "missing ['box']")
    refused(CLASP | {'part': 'everything'}, 'part must be one of')
    refused(CLASP | {'element': 'shank.plain'}, 'no element of this reading')
    refused(CLASP | {'box': [100, 100, 90, 150]}, 'box must be')
    refused(CLASP | {'box': [0, 0, 1.5, 3]}, 'box must be')
    refused(CLASP | {'asked': True}, 'question')
    refused(CLASP | {'question': 'Which?'}, 'question')
    refused(CLASP | {'extra': 1}, 'unknown')


def test_lettering_is_never_guessed():
    refused(CLASP | {'part': 'lettering'}, 'never guessed')
    assert read(CLASP | {'part': 'lettering', 'asked': True, 'question': 'What does it say?'})[0].asked


def test_at_most_eight_rows():
    try:
        read(*[CLASP] * 9)
    except reading.ReadingError as e:
        assert 'at most 8' in str(e), e
    else:
        raise AssertionError('nine taken')


# ---- the bounds ----

def block() -> np.ndarray:
    """A piece of 400 x 400 px in a 600 px photo."""
    mask = np.zeros((600, 600), bool)
    mask[100:500, 100:500] = True
    return mask


def test_a_box_is_at_most_a_tenth_and_all_boxes_a_fifth():
    assert corrections.faults(at(100, 100, 220, 220), block()) == []                       # 9 % of the piece
    wide = corrections.faults(at(100, 100, 260, 260), block())                             # 16 %
    assert len(wide) == 1 and 'a tenth' in wide[0] and 'ask the customer' in wide[0], wide
    three = read(*[CLASP | {'box': [x, 100, x + 120, 220]} for x in (100, 230, 360)])     # 27 % together
    said = corrections.faults(three, block())
    assert len(said) == 1 and 'a fifth' in said[0], said


def test_a_thin_piece_cannot_be_excused_by_a_box_of_mostly_background():
    ring = block()
    ring[110:490, 110:490] = False                             # a thin frame: the box round one side holds much of it
    said = corrections.faults(at(100, 100, 500, 120), ring)    # 2 % of the area, a quarter of the metal
    assert len(said) == 1 and 'a tenth' in said[0], said


def test_a_box_outside_the_photo_is_refused():
    said = corrections.faults(at(580, 580, 700, 700), block())
    assert len(said) == 1 and 'outside the photo' in said[0], said


def test_the_excused_pixels_are_the_boxes_and_nothing_else():
    got = corrections.excused(at(100, 100, 150, 150), (300, 300), (600, 600))      # drawn at half size
    assert got[50:75, 50:75].all() and got.sum() == 625, got.sum()
    assert corrections.excused((), (300, 300), (600, 600)) is None


# ---- what the customer and the judge read ----

def test_the_customer_is_told_in_plain_words_and_asked_when_it_is_a_question():
    told = corrections.for_customer(read(CLASP))
    assert told == ['Changed from your picture: it shows a closed ring where the clasp should be; it has no tongue or '
                    'spring, so it cannot be opened. We make a box clasp of the same width instead.'], told
    (asked,) = corrections.for_customer(read(CLASP | {'asked': True, 'question': 'One clasp or two?'}))
    assert 'Please tell us: One clasp or two?' in asked and 'Unless you say otherwise we make' in asked, asked


# ---- the outline ----

def lobes(*missing: int) -> tuple[Image.Image, Piece]:
    """A photo of a 20 mm square with four tabs, and a build that lacks the tabs named. Each tab is 64 mm2
    of 656, so two that are gone break the standing floor (82 % covered) and one does not."""
    tabs = [(-18, -4, -10, 4), (10, -4, 18, 4), (-4, 10, 4, 18), (-4, -18, 4, -10)]      # x0, y0, x1, y1 mm
    im = Image.new('RGBA', (900, 900), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def px(x0, y0, x1, y1):
        return [450 + x0 * PX, 450 - y1 * PX, 450 + x1 * PX, 450 - y0 * PX]
    for r in [(-10, -10, 10, 10), *tabs]:
        d.rectangle(px(*r), fill=GOLD + (255,))
    boxes = []
    for r in [(-10, -10, 10, 10), *(t for i, t in enumerate(tabs) if i not in missing)]:
        mesh = trimesh.creation.box((r[2] - r[0], r[3] - r[1], 2))
        mesh.apply_translation(((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, 0))
        boxes.append(mesh)
    cam = camera.facing((900, 900), 1 / PX, (450, 450))
    made = Piece(trimesh.util.concatenate(boxes), [], Order('pendant', design='tabs'), cam, [])
    where = [[int(v) + s for v, s in zip(px(*t), (-4, -4, 4, 4))] for t in tabs]
    return im, made, where


def tabbed(where, *which: int) -> tuple:
    return read(*[CLASP | {'box': where[i]} for i in which])


def wrong_at(photo, made, rows) -> str | None:
    with tempfile.TemporaryDirectory() as d:
        photo.save(Path(d) / 'p.png')
        return likeness.against_photo(Path(d) / 'p.png', made, corrections=rows)[0]


def test_a_declared_part_is_not_counted_in_the_outline_and_an_undeclared_one_still_is():
    photo, made, where = lobes(0, 1, 2)
    assert wrong_at(photo, made, ()), 'three tabs gone must be refused'
    assert wrong_at(photo, made, tabbed(where, 0, 1, 2)) is None, 'all three declared'
    assert wrong_at(photo, made, tabbed(where, 0)), 'two of the three undeclared are still refused'
    assert wrong_at(photo, made, tabbed(where, 3)), 'a box at another place excuses nothing'


def test_the_outline_gap_leaves_out_the_declared_place_only():
    a = np.zeros((200, 200), bool)
    a[50:150, 50:150] = True
    b = a.copy()
    b[40:50, 60:80] = True
    skip = np.zeros_like(a)
    skip[30:55, 55:85] = True
    assert likeness.outline_gap(a, b) > likeness.outline_gap(a, b, skip) == 0
    b[150:165, 60:80] = True                                        # a second difference, not declared
    assert likeness.outline_gap(a, b, skip) > 0


# ---- openings and holes ----

def disc(*drills) -> Piece:
    round_ = trimesh.creation.cylinder(10, 2, sections=192)
    metal = trimesh.boolean.difference([round_, *drills], engine='manifold') if drills else round_
    return Piece(metal, [], Order('pendant', design='disc'), CAM, [])


def drill(x, y, wide):
    return trimesh.creation.cylinder(wide / 2, 9, sections=48, transform=trimesh.transformations.translation_matrix((x, y, 0)))


def shot(*holes) -> Image.Image:
    im = Image.new('RGB', (600, 600), GROUND)
    d = ImageDraw.Draw(im)
    for x, y, wide, colour in [(0, 0, 20, GOLD), *((*h, GROUND) for h in holes)]:
        u, v, r = 300 + x * PX, 300 - y * PX, wide / 2 * PX
        d.ellipse([u - r, v - r, u + r, v + r], fill=colour)
    return im


def around(x, y, mm=2.4) -> list:
    u, v, r = 300 + x * PX, 300 - y * PX, int(mm * PX / 2)
    return [int(u) - r, int(v) - r, int(u) + r, int(v) + r]


def test_an_opening_the_mend_closes_passes_only_where_declared():
    """The picture shows two see-through windows; the build closes both (merged links made whole). Each is named unless
    its own place is declared."""
    picture = shot((3, 1, 3), (-4, 0, 3))
    assert len(break_through.check(disc(), picture)['problems']) == 2
    one = break_through.check(disc(), picture, corrections=at(*around(3, 1, 3.4)))
    assert len(one['problems']) == 1 and '(220, 300) px' in one['problems'][0], one
    both = break_through.check(disc(), picture, corrections=read(*[CLASP | {'box': around(x, y, 3.4)}
                                                                    for x, y in ((3, 1), (-4, 0))]))
    assert both['problems'] == [], both


def test_an_opening_only_half_inside_the_box_is_still_judged():
    half = at(*around(4.5, 1, 3.4))
    found = break_through.check(disc(), shot((3, 1, 3)), corrections=half)['problems']
    assert len(found) == 1, found


def test_a_drill_the_picture_does_not_show_passes_only_where_declared():
    made = disc(drill(3, 1, .6), drill(-4, 0, .6))
    found = break_through.check(made, shot(), corrections=at(*around(3, 1)))['problems']
    assert len(found) == 1 and '(220, 300) px' in found[0], found


# ---- the spec sheet ----

def test_the_lines_reach_the_spec_sheet_and_the_sign_off():
    with tempfile.TemporaryDirectory() as d:
        rows = at(*around(3, 1))
        rep = versions.standard(disc(), d, corrections=rows)
        line = corrections.for_customer(rows)[0]
        assert line in rep['remarks'], rep['remarks']
        words = ' '.join(final_check.pdf_text(rep['files']['pdf']).split())
        assert 'Changed from your picture' in words and 'box clasp of the same width' in words, words[-900:]


# ---- the judge ----

def test_the_card_alone_is_unchanged_and_a_declared_part_is_named_with_its_limit():
    assert corrections.for_judge((), (600, 600)) == ''
    said = corrections.for_judge(at(60, 120, 90, 180), (600, 600))
    assert 'from 10 % to 15 % across and 20 % to 30 % down' in said, said
    assert 'inside that place only' in said and 'could in fact be made' in said and 'box clasp' in said, said


def test_the_second_jeweller_gets_the_declared_parts_and_only_then():
    seen = []

    class Model:
        def say(self, messages, system, **how):
            seen.append(messages[0]['content'])
            answer = {'elements': [{'grade': 'SAME', 'main': False, 'element': f'e{i}', 'photo': '', 'build': ''}
                                   for i in range(6)], 'worst': 'nothing', 'workmanship': 'nothing'}
            return {'stop_reason': 'end_turn', 'content': [{'type': 'text', 'text': json.dumps(answer)}], 'model': 'm'}
    with tempfile.TemporaryDirectory() as d:
        photo = Path(d) / 'p.png'
        shot().convert('RGBA').save(photo)
        judge.judge(Model(), photo, {'photo': photo}, {'grams': 1})
        plain = list(seen)
        seen.clear()
        judge.judge(Model(), photo, {'photo': photo}, {'grams': 1, 'declared': at(60, 120, 90, 180)})
    text = lambda content: ' '.join(b.get('text', '') for b in content)
    assert 'DECLARED' not in text(plain[0])
    assert 'DECLARED' in text(seen[0]) and 'box clasp' in text(seen[0]), text(seen[0])
    assert '"declared"' not in text(seen[0])                        # not among the measured facts


def test_the_judge_pack_frames_the_declared_place_on_both_halves():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        picture = Image.new('RGBA', (600, 600), (0, 0, 0, 0))
        ImageDraw.Draw(picture).ellipse([100, 100, 500, 500], fill=GOLD + (255,))
        picture.save(d / 'p.png')
        plain = judging.pack(d / 'p.png', disc(), d / 'a', size=300)
        told = judging.pack(d / 'p.png', disc(), d / 'b', size=300, corrections=at(*around(3, 1)))
        assert plain.replace(str(d / 'a'), str(d / 'b')) != told and 'DECLARED' in told and 'DECLARED' not in plain
        a, b = (np.asarray(Image.open(d / x / 'A.jpg').convert('RGB'), int) for x in 'ab')
        red = lambda im: ((im[..., 0] > 200) & (im[..., 1] < 70) & (im[..., 2] < 70))
        columns = np.nonzero(red(b).any(0))[0]
        assert not red(a).any() and columns.min() < b.shape[1] / 2 < columns.max(), 'both halves'


# ---- the hand-over ----

def test_the_hand_over_refuses_a_box_that_is_too_wide_before_anything_is_built():
    from jeweller import handover
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        for sub in ('bench', 'out'):
            (d / sub).mkdir()
        photo = d / 'photo.png'
        picture = Image.new('RGBA', (600, 600), (0, 0, 0, 0))
        ImageDraw.Draw(picture).rectangle([100, 100, 500, 500], fill=GOLD + (255,))
        picture.save(photo)
        (d / 'bench' / 'build.py').write_text('raise SystemExit("never run")')
        row = json.dumps(CLASP | {'box': [100, 100, 400, 400]})
        (d / 'bench' / 'reading.yaml').write_text(
            'kind: bracelet.tennis\nworn: wrist\nmetal: 18k yellow\nsize: not given\n'
            'elements:\n  - {name: not in the vocabulary, words: clasp, count: 1, technique: plain, role: main}\n'
            f'corrections:\n  - {row}\n')
        hand = handover.Handover(SimpleNamespace(folder=d / 'bench'), photo, {}, d / 'out', judge=None)
        got = hand.check(d / 'out', 'notes')
        assert not got['accepted'] and any('a tenth' in r for r in got['reasons']), got


def test_a_whole_hand_over_carries_the_change_to_the_record_the_sheet_the_page_and_the_judge():
    """Nothing of the checker stood in for (test_jeweller_handover): the picture shows a loose bead beside a ring with no
    stem to it, the build leaves it out and says so."""
    import test_jeweller as at
    import test_jeweller_handover as th
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        sent = th.photo_on_a_cloth(d)
        picture = Image.open(sent).convert('RGB')
        ImageDraw.Draw(picture).ellipse([100, 100, 160, 160], fill=(188, 148, 62))
        picture.save(sent, quality=95)
        j, _ = at.job(d, [], photo=sent)
        heard = []
        j.shop.handover.judge = lambda photo, pictures, facts: heard.append(facts) or {'same_piece': True}
        row = {'part': 'stone', 'element': 'setting.bezel_tube', 'shows': 'a loose bead floating beside the ring',
               'why': 'nothing holds it', 'built': 'the ring without it', 'asked': False, 'box': [92, 92, 168, 168]}
        (j.bench / 'build.py').write_text(th.BUILD)
        (j.bench / 'reading.yaml').write_text(th.READING + f'corrections:\n  - {json.dumps(row)}\n')
        (j.bench / 'sizes.yaml').write_text(th.SIZES)
        rep = j.shop.handover('set after casting')
        assert rep['accepted'], rep['reasons']
        (line,) = rep['corrections']
        assert line.startswith('Changed from your picture: it shows a loose bead'), line
        folder = Path(rep['folder'])
        for version in ('standard', 'lightweight'):
            signed = json.loads((folder / version / 'sign_off.json').read_text())
            assert line in signed['remarks'] and signed['castable'], (version, signed['remarks'])
        page = (folder / 'FACTORY.md').read_text()
        assert "## Changed from the customer's picture" in page and line in page, page
        assert [c.part for c in heard[0]['declared']] == ['stone'], heard


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
