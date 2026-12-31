"""bench/corrections.py: a part the picture shows that cannot be made is replaced, told, and excused at its place only.
    python engine/bench/test_corrections.py
"""
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

from dataclasses import replace

import numpy as np
import trimesh
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import final_check

from bench import break_through, camera, corrections, judging, look, reading, versions
from bench.test_chain_mend import chain
from bench.checklist import Order
from bench.piece import Piece
from jeweller import judge, likeness

PX = 20                                                            # per mm
GOLD, GROUND = (200, 160, 60), (64, 64, 64)
CAM = camera.facing((600, 600), 1 / PX, (300, 300))                # straight on: +X right, +Y up
CLASP = {'part': 'clasp', 'element': 'clasp', 'shows': 'a closed ring where the clasp should be',
         'why': 'it has no tongue or spring, so it cannot be opened', 'built': 'a box clasp of the same width',
         'rule': 'a clasp opens and catches (agent/skills/clasps.md)',
         'asked': False, 'box': [100, 100, 150, 150]}


def given(*rows, **more) -> dict:
    return {'kind': 'bracelet.tennis', 'worn': 'on a wrist', 'metal': '18k yellow', 'size': 'not given',
            'elements': [{'name': 'not in the vocabulary', 'words': 'clasp', 'count': 1, 'technique': 'plain', 'role': 'minor'}],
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
    refused({k: v for k, v in CLASP.items() if k != 'rule'}, "missing ['rule']")
    refused(CLASP | {'casting': 'two'}, 'casting')
    assert read(CLASP)[0].casting == 'one' and read(CLASP | {'casting': 'own'})[0].casting == 'own'


def test_stones_the_band_a_pair_and_writing_are_only_ever_asked_and_never_excused():
    for part in ('stone', 'band', 'pair', 'lettering'):
        refused(CLASP | {'part': part}, 'asked: yes')
        rows = read(CLASP | {'part': part, 'asked': True, 'question': 'As proposed?'})
        assert corrections.excused(rows, (600, 600), (600, 600)) is None, part


def test_the_main_form_stones_and_writing_are_never_declared_whatever_the_part_is_called():
    for element in ({'role': 'main'}, {'stones': 3}, {'words': 'maker\'s mark'}, {'words': 'engraved lettering'}):
        data = given(CLASP | {'part': 'other'})
        data['elements'][0] |= element
        data['corrections'][0]['element'] = data['elements'][0]['words']
        try:
            reading.parse(data, 'r.yaml')
        except reading.ReadingError as e:
            assert 'asked: yes' in str(e), e
        else:
            raise AssertionError(f'declared as a mend: {element}')
        data['corrections'][0] |= {'asked': True, 'question': 'May we?'}
        (c,) = reading.parse(data, 'r.yaml').corrections
        assert not c.excuses, element


def test_what_to_ask_before_payment_comes_from_the_reading_alone():
    data = given(CLASP, questions=['Which wrist size?'])
    got = reading.ask_before_paying(reading.parse(data, 'r.yaml'))
    assert [sorted(a) for a in got] == [['proposal', 'question', 'text']] * 2, got
    assert CLASP['shows'] in got[0]['text'] and CLASP['why'] in got[0]['text'], got
    assert got[0]['proposal'] == CLASP['built'] and got[0]['question'].endswith('?'), got
    assert got[1] == {'text': '', 'question': 'Which wrist size?', 'proposal': ''}, got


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
    assert len(wide) == 1 and 'a tenth' in wide[0] and 'asked: yes' in wide[0], wide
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


def test_a_fault_too_wide_becomes_a_question_and_excuses_nothing():
    wide = CLASP | {'box': [100, 100, 260, 260], 'asked': True, 'question': 'May we make it a box clasp?'}
    rows = read(wide)
    assert corrections.faults(rows, block()) == []                 # the photo is not refused: the customer is asked
    (kept,) = corrections.held(rows, block())
    assert not kept.excuses and corrections.excused((kept,), (600, 600), (600, 600)) is None
    three = read(*[CLASP | {'box': [x, 100, x + 120, 220], 'asked': True, 'question': 'So?'} for x in (100, 230, 360)])
    assert [c.excuses for c in corrections.held(three, block())] == [True, True, False]
    assert corrections.faults(three, block()) == []


def test_a_mend_cast_on_its_own_is_one_of_the_parts():
    own = read(CLASP | {'casting': 'own'})
    said = corrections.unmade(own, ())
    assert len(said) == 1 and "'clasp'" in said[0], said
    assert corrections.unmade(own, ('band', 'clasp')) == [] and corrections.unmade(read(CLASP), ()) == []


# ---- what the customer and the judge read ----

def test_the_customer_is_told_in_plain_words_and_asked_when_it_is_a_question():
    told = corrections.for_customer(read(CLASP))
    assert told == ['Changed from your picture: it shows a closed ring where the clasp should be; it has no tongue or '
                    'spring, so it cannot be opened. We make a box clasp of the same width instead.'], told
    (asked,) = corrections.for_customer(read(CLASP | {'asked': True, 'question': 'One clasp or two?'}))
    assert 'Please tell us: One clasp or two?' in asked and 'Unless you say otherwise we make' in asked, asked


def test_every_change_is_recorded_with_its_reason_its_stand_in_and_the_sentence():
    (r,) = corrections.record(read(CLASP))
    assert r == {'text': f"Your picture shows {CLASP['shows']}; {CLASP['why']}.", 'question': 'May we make it that way?',
                 'proposal': CLASP['built'], 'part': 'clasp', 'element': 'clasp', 'seen': CLASP['shows'], 'why': CLASP['why'], 'rule': CLASP['rule'],
                 'stands_in': CLASP['built'], 'asked': False, 'casting': 'one',
                 'sentence': corrections.for_customer(read(CLASP))[0]}, r


# ---- the outline ----

def lobes(*missing: int, mended: tuple = ()) -> tuple[Image.Image, Piece]:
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
    mends = [(-17, -1.5, -10, 1.5), (10, -1.5, 17, 1.5), (-1.5, 10, 1.5, 17), (-1.5, -17, 1.5, -10)]     # 3 x 7, not 8 x 8
    narrow = [mends[i] for i in mended]                 # a mend of another shape in a tab's place
    own = []
    kept = [t for i, t in enumerate(tabs) if i not in missing and i not in mended]
    for r in [(-10, -10, 10, 10), *kept, *narrow]:
        mesh = trimesh.creation.box((r[2] - r[0], r[3] - r[1], 2))
        mesh.apply_translation(((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, 0))
        boxes.append(mesh)
        if r in narrow:
            own.append(mesh)
    cam = camera.facing((900, 900), 1 / PX, (450, 450))
    made = Piece(trimesh.util.concatenate(boxes), [], Order('pendant', design='tabs'), cam, [],
                 element_metal=(('clasp', trimesh.util.concatenate(own)),) if own else ())
    where = [[int(v) + s for v, s in zip(px(*t), (-4, -4, 4, 4))] for t in tabs]
    return im, made, where


def tabbed(where, *which: int) -> tuple:
    return read(*[CLASP | {'box': where[i]} for i in which])


def wrong_at(photo, made, rows) -> str | None:
    with tempfile.TemporaryDirectory() as d:
        photo.save(Path(d) / 'p.png')
        return likeness.against_photo(Path(d) / 'p.png', made, corrections=rows)[0]


def test_a_declared_part_is_not_counted_in_the_outline_and_an_undeclared_one_still_is():
    photo, made, where = lobes(mended=(0, 1, 2, 3))
    assert wrong_at(photo, made, ()), 'four tabs of another shape must be refused'
    assert wrong_at(photo, made, tabbed(where, 0, 1, 2, 3)) is None, 'all four declared'
    elsewhere = read(CLASP | {'box': [250, 250, 330, 330]})
    assert wrong_at(photo, made, elsewhere), 'a box at another place excuses nothing'
    photo, made, where = lobes(1, 2, mended=(0, 3))
    assert wrong_at(photo, made, tabbed(where, 0, 3)), 'the two parts left out and not declared are still refused'


def test_a_plain_fault_hidden_behind_a_claimed_correction_is_refused():
    photo, made, where = lobes(0)                                    # nothing at all where the photo shows a part
    said = wrong_at(photo, made, tabbed(where, 0))
    assert said and 'declared' in said, said
    photo, made, where = lobes(mended=(0,))
    assert wrong_at(photo, made, tabbed(where, 0)) is None
    ImageDraw.Draw(photo).rectangle([5, 5, 60, 60], fill=(0, 0, 0, 0))
    bare = lobes()[1]                                               # a lump where the photo shows nothing
    lump = trimesh.creation.box((8, 8, 2))
    lump.apply_translation((14, 14, 0))
    extra = Piece(trimesh.util.concatenate([bare.metal, lump]), [], bare.order, bare.camera, [])
    box = read(CLASP | {'box': [640, 80, 820, 260]})
    said = wrong_at(lobes()[0], extra, box)
    assert said and 'declared' in said, said


def test_inside_a_box_only_the_declared_element_may_differ():
    photo, made, where = lobes(mended=(0,))
    assert wrong_at(photo, made, tabbed(where, 0)) is None
    said = wrong_at(photo, replace(made, element_metal=()), tabbed(where, 0))
    assert said and 'is not there' in said, said
    said = wrong_at(photo, replace(made, element_metal=(('clasp', made.metal),)), tabbed(where, 0))
    assert said and 'does not sit in' in said, said
    wider = read(CLASP | {'box': [where[0][0] - 50, where[0][1] - 50, where[0][2], where[0][3]]})
    assert wrong_at(photo, made, wider) is None
    stray = trimesh.creation.box((1.5, 1.5, 2))                   # something else, built into the same box, clear of the tab
    stray.apply_translation((-19.4, 5.2, 0))
    said = wrong_at(photo, replace(made, metal=trimesh.util.concatenate([made.metal, stray])), wider)
    assert said and 'something other than' in said, said
    pictured = photo.copy()                                       # a second thing in the box that nobody built
    u, v = where[0][0] + 6, where[0][1] + 6
    ImageDraw.Draw(pictured).rectangle([u - 50, v - 50, u - 20, v - 20], fill=GOLD + (255,))
    said = wrong_at(pictured, made, wider)
    assert said and 'something other than' in said, said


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
    def closing(x, y, **more):
        return CLASP | {'box': around(x, y, 3.4), 'openings': [{'at': [300 + x * PX, 300 - y * PX], 'change': 'closes'}]} | more
    silent = break_through.check(disc(), picture, corrections=at(*around(3, 1, 3.4)))
    assert len(silent['problems']) == 2, 'a box alone excuses no opening'
    one = break_through.check(disc(), picture, corrections=read(closing(3, 1)))
    assert len(one['problems']) == 1 and '(220, 300) px' in one['problems'][0], one
    both = break_through.check(disc(), picture, corrections=read(closing(3, 1), closing(-4, 0)))
    assert both['problems'] == [], both
    wrong_kind = CLASP | {'box': around(3, 1, 3.4), 'openings': [{'at': [360, 280], 'change': 'opens'}]}
    assert len(break_through.check(disc(), picture, corrections=read(wrong_kind))['problems']) == 2


def test_a_hole_through_the_neighbour_inside_the_box_is_refused():
    """The mend says it closes one window. A second hole drilled beside it, inside the same box, is nobody's."""
    picture = shot((-4, 0, 3))
    row = CLASP | {'box': around(-2.5, 0, 7), 'openings': [{'at': [220, 300], 'change': 'closes'}]}
    assert break_through.check(disc(), picture, corrections=read(row))['problems'] == []
    holed = break_through.check(disc(drill(-0.6, 0, 1.6)), picture, corrections=read(row))
    assert len(holed['problems']) == 1 and 'sees through' in holed['problems'][0], holed
    said = read(row | {'openings': [{'at': [220, 300], 'change': 'closes'}, {'at': [288, 300], 'change': 'opens'}]})
    assert break_through.check(disc(drill(-0.6, 0, 1.6)), picture, corrections=said)['problems'] == []


def test_an_opening_is_listed_with_its_place_and_kind():
    refused(CLASP | {'openings': [{'at': [120, 120]}]}, 'openings')
    refused(CLASP | {'openings': [{'at': [500, 500], 'change': 'opens'}]}, 'openings')        # outside the box
    refused(CLASP | {'openings': [{'at': [120, 120], 'change': 'widens'}]}, 'openings')
    refused(CLASP | {'openings': 'all'}, 'openings')
    assert read(CLASP | {'openings': [{'at': [120, 120], 'change': 'opens'}]})[0].openings == ((120, 120, 'opens'),)


# ---- links that run into each other (bench.chain_mend) ----

CHAIN = {'kind': 'cable', 'links': 4, 'wire_mm': 1.5, 'length_mm': 7.4, 'width_mm': 4.5, 'pitch_mm': 6.07}


def chain_metal(length: float, **more) -> trimesh.Trimesh:
    mesh = chain(links=4, length=length, **more)
    mesh.apply_translation(-mesh.bounds.mean(0))
    return mesh


def chain_piece(length: float = 7.9, *drills, **more) -> Piece:
    metal = chain_metal(length, **more)
    return Piece(metal, [], Order('pendant', design='chain'), CAM, [])


def pictured(*gaps) -> Image.Image:
    """The customer's picture: the chain with 7.4 mm links, standing in each other. gaps: (x, y, mm) see-throughs added."""
    seen = look.silhouette(CAM, chain_metal(7.4), width=600)
    im = Image.new('RGB', (600, 600), GROUND)
    im.paste(GOLD, mask=Image.fromarray((seen * 255).astype(np.uint8)))
    d = ImageDraw.Draw(im)
    for x, y, mm in gaps:
        u, v, r = 300 + x * PX, 300 - y * PX, mm / 2 * PX
        d.ellipse([u - r, v - r, u + r, v + r], fill=GROUND)
    return im


def chain_row(agreed: float | None = 7.9, box=(20, 200, 580, 400), **more) -> tuple:
    row = CLASP | {'part': 'link', 'element': 'clasp', 'shows': 'links that run into each other', 'asked': True,
                   'question': 'May we?', 'box': list(box), 'chain': CHAIN} | more
    return tuple(replace(c, agreed_mm=agreed) for c in read(row))


def chain_problems(piece, picture, rows) -> list:
    return break_through.check(piece, picture, corrections=rows)['problems']


def test_a_chain_row_is_only_for_a_chain_that_cannot_be_made():
    (c,) = chain_row(None)
    assert c.asked and not c.excuses and '0.5 mm longer' in c.question and 'looks the same' in c.question, c.question
    refused(CLASP | {'part': 'link', 'asked': True, 'question': 'May we?', 'chain': CHAIN | {'length_mm': 7.9}}, 'already')
    refused(CLASP | {'part': 'link', 'chain': CHAIN}, 'asked')
    refused(CLASP | {'asked': True, 'question': 'May we?', 'chain': CHAIN}, 'link')


def test_an_agreed_chain_is_not_held_to_the_pictures_openings_and_only_an_agreed_one():
    picture = pictured()
    unmended = chain_problems(chain_piece(), picture, ())
    assert unmended, 'the fixture must differ from its picture in what shows through'
    assert chain_problems(chain_piece(), picture, chain_row(None)) == unmended, 'no yes, nothing left out'
    assert chain_problems(chain_piece(), picture, chain_row()) == [], chain_problems(chain_piece(), picture, chain_row())
    wrong = chain_problems(chain_piece(wire=1.2), picture, chain_row())
    assert any('wire' in p for p in wrong), wrong


def framed(x: float, y: float, window: float) -> Image.Image:
    """The picture with a gold eye round a see-through of `window` mm at (x, y), which the build has not got."""
    im = pictured()
    d = ImageDraw.Draw(im)
    for mm, colour in ((window + 2.0, GOLD), (window, GROUND)):
        u, v, r = 300 + x * PX, 300 - y * PX, mm / 2 * PX
        d.ellipse([u - r, v - r, u + r, v + r], fill=colour)
    return im


def test_only_a_link_sized_see_through_between_the_links_is_left_out():
    lost = 'the photo sees through here'
    wider = chain_problems(chain_piece(), framed(3.03, 0, 5.2), chain_row())        # wider than a link's own opening
    assert any('(360, 300) px' in p for p in wider), wider
    beside = chain_problems(chain_piece(), framed(0, -6.5, 3.0), chain_row(box=(20, 200, 580, 500)))
    assert any(lost in p and '(300, 430) px' in p for p in beside), beside        # in the box, no link there
    aside = chain_problems(chain_piece(), pictured(), chain_row(box=(20, 200, 200, 400)))
    assert aside, 'openings outside the box were left out'


def test_a_charm_left_out_and_a_gap_closed_up_beside_an_agreed_chain_are_still_refused():
    """The lead's planted cases 7 and 8: the links are right and agreed, something else in the picture is not. Both pass
    the standing outline floor at these sizes, so an agreed chain's box holds nothing a wire thick that differs."""
    charm = pictured()
    ImageDraw.Draw(charm).ellipse([260, 355, 340, 435], fill=GOLD)                       # 4 mm, hangs under the chain
    said = chain_problems(chain_piece(), charm, chain_row())
    assert any('the photo has metal' in p for p in said), ('a missing charm passed', said)
    parted = pictured()
    ImageDraw.Draw(parted).rectangle([284, 200, 316, 400], fill=GROUND)                  # the chain 1.6 mm apart
    said = chain_problems(chain_piece(), parted, chain_row())
    assert any('the build has metal' in p for p in said), ('a gap closed up passed', said)


def test_the_customer_is_told_the_change_and_that_the_look_stays():
    (asked,) = corrections.for_customer(chain_row(None))
    assert '0.5 mm longer' in asked and 'Unless you say otherwise' not in asked, asked
    (agreed,) = corrections.for_customer(chain_row())
    assert 'You agreed' in agreed and '0.5 mm longer' in agreed and 'looks the same' in agreed, agreed
    assert 'AGREED BY THE CUSTOMER' in corrections.for_judge(chain_row(), (600, 600))


def test_the_yes_comes_from_the_order_and_a_hand_over_without_it_is_sent_back_to_ask():
    rows = read(CLASP | {'part': 'link', 'asked': True, 'question': 'May we?', 'chain': CHAIN})
    assert rows[0].agreed_mm is None
    (yes,) = corrections.agreed(rows, {'agreed': [{'element': 'clasp', 'length_mm': 7.9}]})
    assert yes.agreed_mm == 7.9 and corrections.unagreed((yes,)) == []
    for order in ({}, {'agreed': [{'element': 'other', 'length_mm': 7.9}]}):
        said = corrections.unagreed(corrections.agreed(rows, order))
        assert len(said) == 1 and '`stop`' in said[0] and '0.5 mm longer' in said[0], (order, said)
    assert corrections.links_wrong((yes,), chain_metal(7.9)) == []
    assert any('wire' in w for w in corrections.links_wrong((yes,), chain_metal(7.9, wire=1.2)))
    assert corrections.links_wrong(rows, chain_metal(7.4)) == [], 'not agreed is unagreed()\'s to say'
    import test_jeweller as at
    with tempfile.TemporaryDirectory() as d:
        j, _ = at.job(Path(d), [])
        (j.bench / 'build.py').write_text('raise SystemExit("never run: the question comes first")')
        row = CLASP | {'part': 'link', 'asked': True, 'question': 'May we?', 'chain': CHAIN, 'box': [1, 1, 60, 60]}
        (j.bench / 'reading.yaml').write_text(json.dumps(given(row)))
        rep = j.shop.handover('as is')
        assert not rep['accepted'] and any('0.5 mm longer' in r for r in rep['reasons']), rep['reasons']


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
    assert 'however small' in said, said
    asked = corrections.for_judge(read(CLASP | {'part': 'stone', 'asked': True, 'question': 'So?'}), (600, 600))
    assert 'grade it as the photo shows it' in asked and 'DECLARED CHANGES' not in asked, asked


def test_the_closing_judge_is_told_the_declaration_and_shown_its_box():
    from jeweller import handover
    seen = []

    class Model:
        def say(self, messages, system, **how):
            seen.append(' '.join(b.get('text', '') for b in messages[0]['content']))
            return {'stop_reason': 'end_turn', 'model': 'm',
                    'content': [{'type': 'text', 'text': json.dumps({'answer': 'GONE', 'seen': 'x'})}]}
    remark = {'element': 'clasp', 'grade': 'WRONG', 'photo': 'a', 'build': 'b'}
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        shot().save(d / 'p.png')
        shot().convert('RGBA').save(d / 'built.png')
        judge.close(Model(), d / 'p.png', remark, {'before': '1', 'after': '2'})
        rows = at(*around(3, 1))
        judge.close(Model(), d / 'p.png', remark, {'before': '1', 'after': '2'},
                    corrections.for_judge(rows, (600, 600), framed=True))
        plain = handover._same_place(Image.open(d / 'p.png'), d / 'built.png', [250, 230, 400, 330])
        framed = handover._same_place(Image.open(d / 'p.png'), d / 'built.png', [250, 230, 400, 330], rows)
    assert 'DECLARED' not in seen[0] and 'DECLARED' in seen[1] and 'box clasp' in seen[1], seen
    red = lambda im: (np.asarray(im)[..., 0] > 200) & (np.asarray(im)[..., 1] < 60) & (np.asarray(im)[..., 2] < 60)
    half = framed.width // 2
    assert red(framed)[:, :half - 15].any() and red(framed)[:, half + 15:].any()
    assert not red(plain)[:, :half - 15].any()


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
            'elements:\n  - {name: not in the vocabulary, words: clasp, count: 1, technique: plain, role: minor}\n'
            f'corrections:\n  - {row}\n')
        hand = handover.Handover(SimpleNamespace(folder=d / 'bench'), photo, {}, d / 'out', judge=None)
        got = hand.check(d / 'out', 'notes')
        assert not got['accepted'] and any('a tenth' in r for r in got['reasons']), got


def test_reading_the_brief_leaves_the_questions_for_the_chat_before_payment():
    import test_jeweller as at
    with tempfile.TemporaryDirectory() as d:
        j, _ = at.job(Path(d), [])
        row = CLASP | {'box': [10, 10, 30, 30]}
        (j.bench / 'reading.yaml').write_text(json.dumps(given(row)))
        j.shop._brief()
        asked = json.loads((j.bench.parent / 'ask_before_paying.json').read_text())
        assert [a['proposal'] for a in asked] == [CLASP['built']] and asked[0]['text'] and asked[0]['question'], asked
        assert not list(j.bench.parent.rglob('*.stl')), 'nothing was built'


# the mended place as an element of its own: the metal round the highest point of the picture
EDGE_METAL = ("    seat = setting.stones[0][1]", "    top_at = man.to_mesh().vert_properties[:, :3][np.argmin(cam.project("
              "man.to_mesh().vert_properties[:, :3])[0][:, 1])]\n"
              "    cap = man ^ seats.trimesh_to_manifold(trimesh.creation.box((1.0, 1.0, 1.0), transform="
              "trimesh.transformations.translation_matrix(top_at)))\n"
              "    own = (own[0], (own[1][0], seats.manifold_to_trimesh(man - bare - cap)), "
              "('edge', seats.manifold_to_trimesh(cap)))\n    seat = setting.stones[0][1]")
EDGE_BUILT = ("built=(('shank.plain', 1), ('setting.bezel_tube', 1))",
              "built=(('shank.plain', 1), ('setting.bezel_tube', 1), ('edge', 1))")


def test_a_whole_hand_over_carries_the_change_to_the_record_the_sheet_the_page_and_the_judge():
    """Nothing of the checker stood in for (test_jeweller_handover): the picture shows a small burr on the ring's edge
    that catches, the build is smooth there and says so."""
    import test_jeweller as at
    import test_jeweller_handover as th
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        sent = th.photo_on_a_cloth(d)
        picture = Image.open(sent).convert('RGB')
        rows, columns = np.nonzero(np.abs(np.asarray(picture, int) - (188, 148, 62)).sum(-1) < 30)
        top, left = int(rows.min()), int(columns[rows == rows.min()].mean())
        ImageDraw.Draw(picture).ellipse([left - 8, top - 10, left + 8, top + 6], fill=(188, 148, 62))
        picture.save(sent, quality=95)
        j, _ = at.job(d, [], photo=sent)
        heard = []
        j.shop.handover.judge = lambda photo, pictures, facts: heard.append(facts) or {'same_piece': True}
        row = {'part': 'other', 'element': 'edge', 'shows': 'a sharp burr on the edge of the setting',
               'why': 'it would catch on skin and cloth', 'rule': 'no sharp point on a worn face', 'built': 'a smooth edge',
               'asked': False, 'box': [left - 30, top - 30, left + 30, top + 30]}
        (j.bench / 'build.py').write_text(th.BUILD.replace(*EDGE_METAL).replace(*EDGE_BUILT))
        (j.bench / 'reading.yaml').write_text(th.READING + '  - {name: not in the vocabulary, words: edge, count: 1, '
                                              'technique: plain, role: minor}\n' + f'corrections:\n  - {json.dumps(row)}\n')
        (j.bench / 'sizes.yaml').write_text(th.SIZES)
        rep = j.shop.handover('set after casting')
        assert rep['accepted'], rep['reasons']
        (record,) = rep['corrections']
        line = record['sentence']
        assert line.startswith('Changed from your picture: it shows a sharp burr'), line
        folder = Path(rep['folder'])
        for version in ('standard', 'lightweight'):
            signed = json.loads((folder / version / 'sign_off.json').read_text())
            assert line in signed['remarks'] and signed['castable'], (version, signed['remarks'])
        page = (folder / 'FACTORY.md').read_text()
        assert "## Changed from the customer's picture" in page and line in page, page
        assert [c.part for c in heard[0]['declared']] == ['other'], heard


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
