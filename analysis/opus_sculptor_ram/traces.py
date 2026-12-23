"""Stage 2: what the photos show, in pixels of the originals (written as read off crops, see marks._AT).

Outlines come from the gold's colour (`mask`); the museum's pin and wire are taken out by hand. Horns: both edges, root to tip, where seen.
"""
import numpy as np
from PIL import Image
from scipy import ndimage as nd

from marks import _AT, FILES

HORN = {  # horn: view: (outer edge, inner edge), each in pieces where the ear covers it
    '+': {'F': ([[(850, 492), (890, 474), (945, 464), (1000, 470), (1060, 503), (1120, 558), (1170, 620), (1203, 688), (1216, 735)],
                 [(1226, 915), (1207, 1000), (1172, 1080), (1130, 1155), (1097, 1212), (1078, 1243)]],
                [[(945, 668), (985, 678), (1030, 668), (1075, 690), (1110, 715)], [(1042, 920), (1010, 960), (980, 1010), (960, 1080), (957, 1150), (975, 1210), (1010, 1248), (1040, 1254)]]),
          'L': ([[(668, 560), (740, 520), (830, 510), (930, 535), (1000, 585), (1060, 660), (1090, 760), (1096, 860), (1076, 960), (1030, 1050), (960, 1120), (860, 1190), (740, 1240), (600, 1270), (400, 1290), (230, 1295), (160, 1286)]],
                [[(632, 700), (700, 735), (780, 745), (850, 800), (905, 860), (935, 920), (935, 990), (900, 1050)], [(770, 1046), (700, 1034), (560, 1060), (420, 1090), (280, 1140), (180, 1190), (143, 1232)]]),
          'Q': ([[(905, 850), (965, 800), (1060, 770), (1180, 760), (1300, 790), (1400, 860), (1490, 960), (1545, 1070), (1570, 1175)],
                 [(1552, 1370), (1520, 1480), (1470, 1580), (1390, 1680), (1290, 1780), (1180, 1880), (1080, 1980), (1000, 2040), (950, 2065)]],
                [[(1000, 1125), (1060, 1100), (1150, 1085), (1250, 1085)], [(1265, 1372), (1180, 1470), (1090, 1520), (1030, 1600), (970, 1700), (900, 1800), (865, 1860), (858, 1960), (868, 2025)]])},
    '-': {'F': ([[(530, 492), (480, 468), (410, 457), (340, 475), (275, 520), (225, 580), (185, 650), (165, 705)],
                 [(148, 920), (165, 1000), (200, 1080), (250, 1160), (300, 1230), (340, 1300), (362, 1340)]],
                [[(440, 612), (400, 632), (340, 640), (280, 660), (240, 690)], [(355, 920), (370, 970), (410, 1020), (445, 1090), (463, 1170), (456, 1250), (436, 1310), (412, 1348)]]),
          'R': ([[(668, 558), (590, 520), (520, 512), (440, 530), (375, 580), (330, 650), (300, 740), (293, 840), (310, 940), (355, 1030), (430, 1110), (530, 1180), (650, 1230), (780, 1270), (920, 1295), (1050, 1325), (1115, 1332)]],
                [[(692, 640), (650, 680), (600, 690), (540, 720), (490, 780), (455, 840), (455, 920), (480, 1000)], [(620, 985), (700, 1020), (820, 1060), (940, 1100), (1040, 1160), (1110, 1220), (1150, 1280)]]),
          'Q': ([[(585, 770), (520, 705), (430, 695), (350, 735), (290, 800), (265, 880), (262, 1000)], [(272, 1290), (270, 1450), (258, 1600), (240, 1750), (205, 1920), (178, 2020)]],
                [[(395, 1000), (370, 1022)], [(352, 1890), (335, 1970), (290, 2050), (235, 2085)]])}}
# the stand, not the jewel: polygons taken out of the mask (crop pixels)
STAND = {'F': [[(600, 1345), (640, 1362), (672, 1385), (690, 1415), (600, 1415)], [(405, 655), (430, 660), (418, 720), (425, 850), (460, 920), (515, 978), (480, 978), (420, 900), (400, 760)], [(360, 690), (420, 690), (420, 790), (360, 790)],
               [(945, 712), (985, 725), (965, 850), (920, 930), (880, 960), (905, 920), (940, 830), (955, 760)]],
         'L': [[(585, 1284), (600, 1275), (695, 1262), (700, 1425), (570, 1425)]],
         'R': [[(640, 1222), (655, 1231), (735, 1254), (745, 1372), (640, 1372)]], 'Q': []}

# deep shadow under the +x horn beside the opening: the mask takes it for background, so this stretch of outline is not judged
SHADOW = {'F': [[(1004, 672), (1030, 676), (1055, 690), (1068, 706), (1050, 716), (1006, 714)]], 'L': [], 'R': [], 'Q': []}

OPEN = {'F': [(990, 700), (395, 665)], 'L': [(1092, 580)], 'R': [(280, 580)], 'Q': []}      # a place in every opening one sees through


def full(v, p):
    x, y, k = _AT[v]
    return np.asarray(p, float) * k + [x, y]


def photo(v, folder):
    return Image.open(f'{folder}/{FILES[v]}.jpg').convert('RGB')


def mask(v, folder):
    a = nd.gaussian_filter(np.asarray(photo(v, folder)).astype(float), (1, 1, 0))
    m = (a[..., 0] - a[..., 2]) > 26
    m = nd.binary_opening(m, iterations=2)
    from skimage.draw import polygon
    for q in STAND[v]:
        q = full(v, q)
        r, c = polygon(q[:, 1], q[:, 0], m.shape)
        m[r, c] = False
    lab, n = nd.label(m)
    m = lab == 1 + np.argmax(nd.sum(m, lab, range(1, n + 1)))
    holes, n = nd.label(~m)
    keep = {holes[0, 0]} | {holes[int(y), int(x)] for x, y in (full(v, q) for q in OPEN[v])}
    return m | ~np.isin(holes, list(keep))             # glints, patina and shadow are not openings


if __name__ == '__main__':
    import sys
    from PIL import ImageDraw
    from marks import MARKS
    folder, out = sys.argv[1:3]
    cells = []
    for v in 'FLRQ':
        im = photo(v, folder); m = mask(v, folder)
        edge = nd.binary_dilation(m, iterations=2 if v != 'Q' else 3) ^ m
        a = np.asarray(im).copy(); a[edge] = (0, 255, 60)
        im = Image.fromarray(a); d = ImageDraw.Draw(im); w = 3 if v != 'Q' else 5
        for h in HORN.values():
            for side, col in zip(h.get(v, ()), ((255, 60, 220), (0, 210, 255))):
                for p in side:
                    d.line([tuple(q) for q in full(v, p)], fill=col, width=w)
        for n, q in MARKS.items():
            if v in q:
                x, y = q[v]; r = 7 if v != 'Q' else 12; d.ellipse((x - r, y - r, x + r, y + r), outline=(255, 0, 0), width=w)
        x, y, k = _AT[v]
        b = {'F': (1380, 1420), 'L': (1400, 1420), 'R': (1300, 1370), 'Q': (1680, 2204)}[v]
        c = im.crop((x, y, int(x + b[0] * k), int(y + b[1] * k)))
        cells.append(c.resize((1500, int(c.height * 1500 / c.width)), Image.LANCZOS))
    h = [max(cells[0].height, cells[1].height), max(cells[2].height, cells[3].height)]
    o = Image.new('RGB', (3010, sum(h) + 10), 'white')
    for i, c in enumerate(cells):
        o.paste(c, ((i % 2) * 1510, (i // 2) * (h[0] + 10)))
    o.save(out, quality=88)
