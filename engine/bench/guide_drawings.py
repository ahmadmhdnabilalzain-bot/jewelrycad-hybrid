"""The guide's drawings of the general steps (bench.guide): simple line pictures of our own, drawn once for all pieces.
One step is a row of panels, each a thing and a few words under it."""
from __future__ import annotations

INK, W, H = (0, 0, 0), 400, 440


def _arrow(d, a, b, wide=5):
    import math
    d.line([a, b], fill=INK, width=wide)
    t = math.atan2(b[1] - a[1], b[0] - a[0])
    d.polygon([b, *[(b[0] - 22 * math.cos(t + s), b[1] - 22 * math.sin(t + s)) for s in (0.45, -0.45)]], fill=INK)


def _tree(d, x, y, k=1.0):
    d.line([(x, y), (x, y - 190 * k)], fill=INK, width=7)
    for h in (60, 110, 160):
        for way in (-1, 1):
            d.line([(x, y - h * k + 20 * k), (x + way * 55 * k, y - h * k - 15 * k)], fill=INK, width=4)
            d.ellipse([x + way * 55 * k - 14, y - h * k - 29 * k, x + way * 55 * k + 14, y - h * k - 1], outline=INK, width=4)
    d.chord([x - 70 * k, y - 25, x + 70 * k, y + 25], 180, 360, outline=INK, width=5)


def _ring(d, x, y, r=45):
    d.ellipse([x - r, y - r, x + r, y + r], outline=INK, width=9)


def _tank(d, x0=70, x1=330, top=150, low=330):
    d.line([(x0, top), (x0, low), (x1, low), (x1, top)], fill=INK, width=6)
    for x in range(x0 + 8, x1 - 20, 40):
        d.arc([x, top + 35, x + 20, top + 55], 0, 180, fill=INK, width=3)
        d.arc([x + 20, top + 35, x + 40, top + 55], 180, 360, fill=INK, width=3)


def screen(d):
    d.rectangle([60, 70, 340, 270], outline=INK, width=6)
    d.line([(200, 270), (200, 320)], fill=INK, width=8)
    d.line([(140, 320), (260, 320)], fill=INK, width=8)
    _ring(d, 200, 170, 55)


def measure(d):
    _ring(d, 200, 190, 70)
    d.rectangle([60, 300, 340, 340], outline=INK, width=5)
    for x in range(70, 340, 18):
        d.line([(x, 300), (x, 318)], fill=INK, width=3)
    _arrow(d, (200, 190), (130, 190))
    _arrow(d, (200, 190), (270, 190))


def sheet(d):
    d.rectangle([100, 50, 300, 340], outline=INK, width=6)
    for y in (110, 170, 230, 290):
        d.rectangle([125, y - 16, 157, y + 16], outline=INK, width=4)
        d.line([(128, y), (140, y + 11), (166, y - 24)], fill=INK, width=6)
        d.line([(180, y), (275, y)], fill=INK, width=4)


def printer(d):
    d.rectangle([80, 60, 320, 340], outline=INK, width=6)
    d.line([(80, 130), (320, 130)], fill=INK, width=4)
    d.rectangle([170, 130, 230, 170], outline=INK, width=4)
    d.line([(110, 290), (290, 290)], fill=INK, width=8)
    d.polygon([(170, 286), (230, 286), (215, 240), (185, 240)], outline=INK, width=4)


def scraper(d):
    d.line([(60, 300), (340, 300)], fill=INK, width=9)
    d.polygon([(200, 296), (270, 296), (255, 230), (215, 230)], outline=INK, width=5)
    d.line([(60, 240), (175, 292)], fill=INK, width=14)
    d.polygon([(160, 272), (200, 298), (170, 300)], fill=INK)
    _arrow(d, (80, 200), (160, 240))


def bath(d):
    _tank(d)
    _ring(d, 200, 270, 35)
    _arrow(d, (200, 70), (200, 190))


def cloth(d):
    d.polygon([(70, 300), (130, 210), (300, 220), (340, 310), (210, 340)], outline=INK, width=5)
    _ring(d, 200, 240, 40)
    for x in (130, 200, 270):
        d.arc([x - 20, 90, x + 20, 150], 90, 270, fill=INK, width=4)


def loupe(d):
    d.ellipse([90, 60, 290, 260], outline=INK, width=10)
    d.line([(262, 232), (340, 340)], fill=INK, width=22)
    _ring(d, 190, 160, 45)


def wax_pen(d):
    _ring(d, 160, 270, 55)
    d.line([(190, 225), (320, 80)], fill=INK, width=14)
    d.polygon([(176, 240), (212, 214), (168, 232)], fill=INK)


def tree(d):
    _tree(d, 200, 340, 1.25)


def _scale(d):
    d.rectangle([90, 280, 310, 350], outline=INK, width=6)
    d.rectangle([150, 300, 250, 332], outline=INK, width=3)
    d.line([(80, 265), (320, 265)], fill=INK, width=8)


def scale(d):
    _scale(d)
    _tree(d, 200, 258, 0.9)


def scale_gold(d):
    _scale(d)
    for x, y in ((150, 246), (188, 246), (226, 246), (169, 214), (207, 214), (188, 182)):
        d.ellipse([x - 17, y - 15, x + 17, y + 15], outline=INK, width=5)


def scale_piece(d):
    _scale(d)
    _ring(d, 200, 200, 58)


def sum_(d):
    for y, n in ((110, 3), (300, 1)):
        for i in range(n):
            d.ellipse([110 + 65 * i, y - 25, 160 + 65 * i, y + 25], outline=INK, width=6)
    _arrow(d, (200, 150), (200, 250))


def flask(d):
    d.rectangle([110, 70, 290, 300], outline=INK, width=6)
    _tree(d, 200, 300, 0.95)
    d.rectangle([90, 300, 310, 340], outline=INK, width=6)


def kiln(d):
    d.rectangle([60, 70, 340, 340], outline=INK, width=7)
    d.rectangle([95, 105, 305, 300], outline=INK, width=4)
    for x in (130, 215):
        d.rectangle([x, 210, x + 55, 296], outline=INK, width=5)
    for x in (140, 200, 260):
        d.line([(x, 185), (x - 14, 160), (x + 6, 135), (x - 6, 115)], fill=INK, width=4)


def melt(d):
    d.chord([110, 120, 290, 320], 0, 180, outline=INK, width=8)
    d.ellipse([150, 250, 250, 290], outline=INK, width=4)
    d.line([(50, 70), (150, 150)], fill=INK, width=18)
    for dx, dy in ((30, 55), (55, 35), (60, 70)):
        d.line([(155, 155), (155 + dx, 155 + dy)], fill=INK, width=4)


def pour(d):
    d.polygon([(60, 90), (170, 70), (185, 150), (100, 170)], outline=INK, width=6)
    d.line([(178, 120), (230, 150), (240, 220)], fill=INK, width=9)
    d.rectangle([180, 220, 300, 340], outline=INK, width=6)


def quench(d):
    _tank(d, 60, 340, 180, 350)
    d.rectangle([165, 60, 235, 150], outline=INK, width=6)
    d.line([(110, 40), (170, 80)], fill=INK, width=8)
    d.line([(290, 40), (230, 80)], fill=INK, width=8)
    _arrow(d, (200, 155), (200, 205))


def break_out(d):
    _tree(d, 200, 340, 0.95)
    for x, y in ((80, 300), (100, 250), (310, 280), (330, 330), (290, 220)):
        d.polygon([(x, y), (x + 26, y + 6), (x + 10, y + 24)], outline=INK, width=4)
    d.line([(280, 60), (350, 130)], fill=INK, width=10)
    d.polygon([(250, 55), (285, 30), (305, 65), (270, 90)], outline=INK, width=6)


def pickle(d):
    d.arc([70, 90, 330, 150], 180, 360, fill=INK, width=6)
    _tank(d, 70, 330, 120, 340)
    _ring(d, 200, 280, 32)
    d.line([(280, 40), (215, 245)], fill=INK, width=7)


def saw(d):
    d.line([(90, 90), (310, 90), (310, 190)], fill=INK, width=9)
    d.line([(90, 90), (90, 190)], fill=INK, width=9)
    d.line([(90, 190), (310, 190)], fill=INK, width=3)
    for x in range(100, 305, 14):
        d.line([(x, 190), (x + 7, 199)], fill=INK, width=2)
    d.line([(310, 190), (350, 260)], fill=INK, width=20)
    _ring(d, 200, 280, 50)
    d.line([(200, 230), (200, 165)], fill=INK, width=12)


def file_(d):
    _ring(d, 200, 270, 60)
    d.polygon([(60, 130), (280, 170), (276, 195), (55, 165)], outline=INK, width=5)
    for x in range(80, 270, 16):
        d.line([(x, 138 + x // 9 - 8), (x - 8, 160 + x // 9 - 8)], fill=INK, width=2)
    d.line([(280, 180), (350, 195)], fill=INK, width=20)


def wheel(d):
    d.ellipse([60, 110, 240, 290], outline=INK, width=8)
    d.ellipse([135, 185, 165, 215], fill=INK)
    d.line([(150, 200), (40, 200)], fill=INK, width=8)
    _ring(d, 300, 200, 45)
    d.arc([40, 80, 260, 320], 300, 30, fill=INK, width=5)


def ultrasonic(d):
    _tank(d, 50, 350, 130, 300)
    _ring(d, 200, 240, 32)
    d.line([(60, 110), (340, 110)], fill=INK, width=4)
    d.line([(200, 110), (200, 205)], fill=INK, width=4)
    for r in (55, 80):
        d.arc([200 - r, 240 - r, 200 + r, 240 + r], 20, 70, fill=INK, width=3)
        d.arc([200 - r, 240 - r, 200 + r, 240 + r], 110, 160, fill=INK, width=3)


def steam(d):
    d.rectangle([40, 180, 140, 340], outline=INK, width=6)
    d.line([(140, 210), (195, 210)], fill=INK, width=12)
    for y in (180, 210, 240):
        d.line([(200, 210), (265, y)], fill=INK, width=3)
    _ring(d, 300, 210, 35)
    d.line([(330, 240), (370, 340)], fill=INK, width=8)


def stamp(d):
    d.rectangle([180, 40, 220, 200], outline=INK, width=6)
    d.polygon([(180, 200), (220, 200), (200, 235)], fill=INK)
    d.rectangle([90, 240, 310, 290], outline=INK, width=6)
    d.line([(130, 40), (270, 40)], fill=INK, width=20)
    d.rectangle([60, 300, 340, 345], outline=INK, width=8)


def flame(d):
    d.polygon([(200, 60), (260, 170), (245, 230), (200, 255), (155, 230), (140, 170)], outline=INK, width=6)
    d.polygon([(200, 150), (228, 205), (200, 232), (172, 205)], outline=INK, width=4)
    d.rectangle([70, 290, 330, 340], outline=INK, width=7)


def pliers(d):
    for way in (-1, 1):
        d.line([(200 + way * 70, 350), (200, 200), (200 - way * 25, 70)], fill=INK, width=14)
    d.ellipse([186, 186, 214, 214], fill=INK)


def gem(d):
    d.polygon([(130, 130), (270, 130), (320, 190), (200, 320), (80, 190)], outline=INK, width=7)
    d.line([(80, 190), (320, 190)], fill=INK, width=4)
    for x in (130, 200, 270):
        d.line([(x, 130), (200, 320)], fill=INK, width=3)


# step id -> its panels, (drawing, words); the words are the guide's own, here in one place
PANELS = {
    's01_check_file': ((screen, 'open the file'), (measure, 'read the size'), (sheet, 'write pass or fail')),
    's03_print': ((printer, 'print'), (loupe, 'look at every part'), (sheet, 'write the job')),
    's04_take_off_plate': ((scraper, 'lift flat and low'), (cloth, 'lay on a soft cloth')),
    's05_remove_support_wax': ((bath, 'wash off the support'), (cloth, 'let it dry')),
    's06_inspect_repair_wax': ((loupe, 'look for faults'), (wax_pen, 'repair with wax')),
    's08_sprues_and_tree': ((wax_pen, 'fix the feeder'), (tree, 'build the tree'), (loupe, 'no sharp corner')),
    's09_weigh_wax_and_gold': ((scale, 'weigh the tree'), (sum_, 'work out the gold'), (scale_gold, 'weigh the metal')),
    's10_base_and_flask': ((tree, 'tree on its base'), (flask, 'flask over it, with room')),
    's12_burnout': ((flask, 'flask set and marked'), (kiln, 'follow the chart')),
    's13_melt_and_cast': ((melt, 'melt'), (pour, 'pour in one go')),
    's14_cool_and_quench': ((sheet, 'wait the time'), (quench, 'quench with tongs')),
    's15_break_out': ((break_out, 'break the mould off'), (loupe, 'count the parts')),
    's16_pickle': ((pickle, 'pickle, no steel'), (bath, 'rinse')),
    's17_cut_gates': ((saw, 'cut the gates'), (file_, 'grind flush'), (scale_gold, 'weigh, keep the gold')),
    's18_inspect_casting': ((loupe, 'look for pores'), (measure, 'measure'), (sheet, 'write what you find')),
    's20_prepolish_hidden': ((wheel, 'polish what will be covered'), (loupe, 'check')),
    's22_rivets_pins_hinges': ((pliers, 'fit cold'), (loupe, 'check it moves')),
    's23_harden_18k': ((kiln, 'heat as the sheet says'), (quench, 'cool as the sheet says')),
    's24_file_emery_tumble': ((file_, 'file and emery'), (ultrasonic, 'tumble and clean')),
    's25_set_stones': ((gem, 'match stone to seat'), (pliers, 'set'), (loupe, 'none may move')),
    's26_polish': ((wheel, 'polish by stage'), (cloth, 'wipe between stages'), (loupe, 'check')),
    's27_clean_ultrasonic_steam': ((ultrasonic, 'ultrasonic'), (steam, 'steam, held in tongs'), (cloth, 'dry')),
    's28_blacken_enamel_plate': ((bath, 'treat'), (cloth, 'rinse and dry'), (loupe, 'check')),
    's29_hallmark_and_weigh': ((stamp, 'stamp'), (scale_piece, 'weigh'), (sheet, 'write the weight')),
    's30_last_checks': ((loupe, 'look all over'), (measure, 'measure'), (sheet, 'sign')),
}


def picture(step_id: str):
    """The step's row of panels, or None where none is drawn."""
    from PIL import Image, ImageDraw, ImageFont

    panels = PANELS.get(step_id)
    if not panels:
        return None
    img = Image.new('RGB', (W * len(panels), H), (255, 255, 255))
    font = ImageFont.load_default(size=30)
    for i, (draw, words) in enumerate(panels):
        cell = Image.new('RGB', (W, H), (255, 255, 255))
        pen = ImageDraw.Draw(cell)
        draw(pen)
        pen.text((W / 2, 400), f'{i + 1} {words}', fill=INK, font=font, anchor='mm')
        img.paste(cell, (W * i, 0))
    return img
