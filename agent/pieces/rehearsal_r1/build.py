"""rehearsal_r1: a swivel signet ring (engraved box bezel on two pivot pins, wire-wrapped shoulders, plain swelling foot).

    build(photo)                the standard piece (solid gold)
    build(photo, light=True)    hollow bezel (open underneath) and hollow shank with drain holes

Every number named *_PX was read on the order photo (1280 x 1150), or for the engraving on its two faces pulled flat
(100 px per mm, see there); millimetres follow from one scale, set so that the
largest circle through the finger hole (foot to bezel underside, bezel lying flat) is the ordered size.
Frame: finger axis Y, head +Z, the viewer on -Y.
"""
from __future__ import annotations

from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.interpolate import PchipInterpolator
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

import seats
from bench import camera, heights, rectify, relief
from bench.checklist import Order
from bench.coil import loft
from bench.piece import Piece
from bench.trace import Flat

BORE_MM = 18.14                       # US 8

# ---------------------------------------------------------------- the reading of the photo

PIVOT_Y_PX = 378                      # the pivot axis (middle of the knob ends)
FOOT_INNER_Y_PX = 788                 # lowest point of the finger hole: 0.25 mm below the foot's inner edge, so it is cut
MIDDLE_X_PX = 648
BOX_X_PX = (439, 867)                 # the bezel's two ends
BOX_WIDE_PX, BOX_HIGH_PX = 240, 170   # section of the box lying flat (seen turned: 165 px of top, 125 px of front)

PX_PER_MM = (FOOT_INNER_Y_PX - (PIVOT_Y_PX + BOX_HIGH_PX / 2)) / BORE_MM
ORIGIN_Y_PX = FOOT_INNER_Y_PX - BORE_MM / 2 * PX_PER_MM      # the finger hole's axis
TURN_DEG = float(np.degrees(np.arctan2(165 / BOX_WIDE_PX, 125 / BOX_HIGH_PX)))   # how far the photo's bezel is turned

# the shank's middle line with its outside diameter, from the left knob round the foot to the right knob: (x, y, d) px
SHANK_PX = [(390, 418, 74), (375, 450, 80), (362, 495, 87), (354, 545, 94), (352, 605, 103), (362, 668, 120),
            (394, 740, 150), (432, 795, 148), (500, 839, 162), (575, 860, 170), (645, 866, 172), (715, 860, 168),
            (790, 839, 158), (848, 804, 150), (884, 766, 150), (915, 708, 126), (932, 640, 109), (928, 562, 96),
            (916, 490, 84), (904, 440, 74), (890, 412, 68)]
WRAP_END_PX = ((405, 757), (866, 787))   # where each wire wrapping ends above the foot
WIRE_PITCH_MM, WIRE_DEEP_MM = 0.62, 0.30
CREASE_MM, CREASE_AT_DEG = 0.35, 290  # the foot's lengthwise groove
# knob ends, from the shank to the tip: (x, y, d) px
KNOB_PX = [(390, 436, 70), (395, 405, 86), (399, 376, 88), (403, 346, 76)]
KNOB_RIGHT_PX = [(905, 440, 72), (904, 408, 87), (901, 379, 89), (896, 348, 78)]
KNOB_PLAY_MM = 0.15                   # beside the bezel: two castings, fitted on their pins

PIN_MM, PIN_BORE_MM, PIN_DEPTH_MM = 1.2, 1.3, 2.6

def xz(x_px: float, y_px: float) -> tuple[float, float]:
    return (x_px - MIDDLE_X_PX) / PX_PER_MM, (ORIGIN_Y_PX - y_px) / PX_PER_MM


PIVOT_Z = xz(0, PIVOT_Y_PX)[1]
BOX_X = tuple(xz(x, 0)[0] for x in BOX_X_PX)
BOX_W, BOX_H = BOX_WIDE_PX / PX_PER_MM, BOX_HIGH_PX / PX_PER_MM


# ---------------------------------------------------------------- the engraving, as traced
#
# Pixels of the two faces pulled flat out of the photo with bench.rectify, FLAT_PX_PER_MM to the mm, from the face's top
# left. Outlines run round the mouth of each cut. They are the reading of the photo and are not cleaned up for casting:
# `_cuttable` does that, so a built sign can be measured against its trace (`upper_trace`, `front_trace`).

FLAT_PX_PER_MM = 100

FRAME_PX = [(45, 92), (162, 72), (348, 65), (657, 48), (1192, 36), (1479, 40), (1713, 40), (2004, 62), (2174, 80),
            (2346, 97), (2350, 470), (2348, 770), (2343, 1161), (2338, 1292), (2180, 1280), (1817, 1280), (1175, 1288),
            (574, 1286), (250, 1288), (45, 1292), (45, 1272), (40, 966), (45, 574), (48, 175)]
FRAME_INSIDE_PX = [(98, 118), (163, 111), (700, 88), (1165, 78), (1824, 96), (2303, 127), (2292, 250), (2300, 603),
                   (2300, 928), (2300, 1262), (2124, 1246), (1694, 1242), (1175, 1248), (765, 1250), (472, 1250),
                   (205, 1248), (98, 1258), (95, 950), (92, 626), (102, 188)]
RING_PX = [(262, 430), (274, 402), (314, 312), (401, 219), (519, 162), (610, 148), (860, 140), (1114, 135), (1434, 146),
           (1733, 159), (1869, 166), (2012, 189), (2110, 235), (2160, 280), (2213, 349), (2252, 427), (2275, 560),
           (2280, 670), (2274, 800), (2261, 912), (2235, 996), (2192, 1062), (2115, 1108), (2020, 1131), (1943, 1140),
           (1654, 1150), (1337, 1146), (1217, 1150), (742, 1138), (630, 1132), (520, 1108), (430, 1075), (350, 1025),
           (300, 962), (268, 890), (250, 780), (245, 650), (248, 520)]
RING_INSIDE_PX = [(860, 212), (1164, 215), (1389, 218), (1614, 232), (1832, 236), (1905, 246), (1986, 256), (2069, 296),
                  (2120, 345), (2160, 420), (2185, 510), (2196, 640), (2196, 771), (2183, 873), (2150, 957), (2095, 1025),
                  (1984, 1080), (1910, 1096), (1619, 1093), (1280, 1078), (1049, 1070), (742, 1066), (641, 1055),
                  (502, 1020), (431, 977), (385, 930), (334, 832), (310, 699), (305, 560), (320, 485), (381, 378),
                  (445, 305), (520, 254), (620, 224), (718, 213)]
TIE_PX = [(195, 258), (228, 285), (238, 330), (232, 430), (250, 470), (275, 520), (280, 800), (262, 868), (236, 905),
          (237, 1021), (205, 1086), (174, 1090), (161, 1040), (148, 883), (156, 617), (152, 411), (175, 273)]
TIE_RIDGE_PX = [(250, 520), (256, 680), (262, 830)]        # the low metal between the bar and the ring

# the two sun discs, dished hollows: (x, y, half width, half height) px and depth mm
DISCS_PX = (((914, 422, 170, 140), 0.7), ((1973, 691, 187, 221), 0.85))

PLURAL_PX = (([(1247, 304), (1498, 315)], 36), ([(1245, 392), (1495, 411)], 33), ([(1246, 482), (1498, 504)], 37))
WATER_PX = [(480, 392), (505, 382), (536, 418), (567, 436), (563, 462), (536, 478), (545, 505), (567, 552), (530, 590),
            (541, 627), (573, 680), (536, 712), (540, 745), (557, 786), (518, 824), (535, 855), (563, 878), (520, 934),
            (500, 946), (482, 938), (496, 892), (457, 836), (470, 806), (499, 770), (469, 720), (490, 707), (512, 666),
            (468, 610), (480, 587), (507, 552), (470, 498), (490, 485), (512, 446)]
ARM_PX = [(568, 325), (592, 327), (642, 373), (692, 434), (712, 468), (724, 500), (747, 605), (773, 658), (828, 702),
          (868, 724), (890, 727), (906, 744), (911, 796), (901, 847), (870, 872), (840, 859), (774, 852), (750, 832),
          (755, 814), (813, 812), (848, 816), (861, 798), (862, 773), (842, 758), (748, 713), (700, 658), (672, 571),
          (661, 492), (656, 460), (640, 443), (606, 403), (569, 375), (557, 349)]
GATE_PX = [(656, 966), (593, 964), (587, 950), (592, 860), (596, 772), (606, 738), (633, 719), (682, 722), (714, 748),
           (700, 762), (675, 754), (661, 764), (654, 800), (655, 852), (647, 921), (665, 938), (693, 948), (690, 963)]
TICK_PX = ([(672, 843), (745, 862)], 13)
JAR_PX = [(1757, 340), (1840, 343), (1930, 346), (1920, 369), (1904, 404), (1853, 443), (1818, 479), (1784, 535),
          (1752, 591), (1728, 656), (1721, 768), (1724, 886), (1734, 908), (1757, 923), (1778, 950), (1786, 995),
          (1794, 1028), (1784, 1030), (1769, 1003), (1712, 999), (1660, 993), (1645, 978), (1649, 949), (1632, 888),
          (1622, 758), (1618, 700), (1629, 588), (1642, 555), (1682, 512), (1726, 451), (1758, 410), (1770, 373)]
DASH_PX = [(1814, 993), (1824, 986), (1938, 960), (2010, 960), (2054, 968), (2066, 980), (1992, 1013), (1892, 1012),
           (1851, 999)]

# the beetle: ribbed oval body, drooping head, feeler and bristle at the head, six legs
BEETLE_BODY_PX = [(965, 785), (970, 726), (1010, 690), (1083, 658), (1150, 655), (1215, 665), (1285, 688), (1306, 750),
                  (1302, 830), (1282, 892), (1230, 935), (1170, 952), (1090, 935), (1030, 897), (985, 850)]
BEETLE_HEAD_PX = [(1292, 700), (1312, 662), (1345, 650), (1383, 649), (1412, 680), (1438, 716), (1437, 750), (1450, 790),
                  (1455, 850), (1450, 902), (1413, 944), (1370, 965), (1330, 950), (1298, 915), (1288, 870), (1292, 820),
                  (1306, 770)]
FEELER_PX = ([(1178, 570), (1225, 583), (1262, 605), (1285, 635), (1310, 672)], (28, 36, 34, 22, 22))
BRISTLE_PX = ([(1440, 795), (1466, 812), (1481, 850)], 16)
SIDE_LEG_PX = ([(1549, 726), (1570, 755), (1579, 800)], 20)
LEGS_PX = {
    'leg_back_up': [(884, 640), (891, 624), (945, 606), (977, 603), (1019, 605), (1045, 621), (1000, 636), (929, 653),
                    (893, 649)],
    'leg_front_up': [(1415, 609), (1442, 600), (1503, 603), (1545, 622), (1580, 647), (1583, 664), (1560, 661),
                     (1500, 648), (1442, 636), (1422, 626)],
    'leg_back_low': [(900, 942), (917, 925), (933, 922), (998, 952), (1068, 956), (1076, 965), (1065, 978), (996, 991),
                     (940, 970)],
    'leg_middle_low': [(1139, 988), (1144, 975), (1211, 978), (1251, 960), (1269, 961), (1251, 989), (1218, 1000),
                       (1161, 1007), (1143, 1002)],
    'leg_front_low': [(1422, 980), (1450, 967), (1520, 962), (1578, 959), (1588, 966), (1580, 985), (1522, 1010),
                      (1486, 1011), (1440, 998)]}
# grooves on the modelled beetle: the wing case's edge, the ribs under it, the folds of the head
BEETLE_LINES_PX = [[(985, 748), (1050, 735), (1140, 738), (1220, 752), (1290, 755)],
                   [(985, 795), (1080, 788), (1180, 806), (1285, 803)], [(995, 846), (1080, 838), (1180, 858), (1280, 854)],
                   [(1035, 895), (1110, 887), (1180, 905), (1245, 900)],
                   [(1356, 730), (1334, 820), (1338, 920)], [(1396, 730), (1406, 830), (1388, 925)]]

FRONT_FRAME_PX = [(90, 862), (87, 480), (88, 199), (100, 97), (140, 85), (296, 74), (478, 72), (915, 88), (1200, 90),
                  (1516, 89), (1821, 78), (2015, 85), (2237, 88), (2329, 100), (2343, 300), (2348, 508), (2346, 763),
                  (2334, 867), (2334, 898), (2159, 912), (1669, 905), (1473, 905), (1143, 907), (1040, 910), (719, 905),
                  (432, 900), (200, 876)]
FRONT_FRAME_INSIDE_PX = [(134, 120), (203, 132), (611, 128), (853, 142), (1500, 142), (2292, 142), (2290, 220), (2298, 417),
                         (2290, 593), (2292, 865), (1786, 846), (1475, 846), (1414, 839), (1318, 851), (1105, 847),
                         (1014, 846), (610, 850), (326, 833), (233, 822), (134, 832), (131, 700), (130, 334)]
CROCODILE_PX = [(172, 690), (173, 662), (190, 600), (213, 549), (255, 509), (304, 486), (459, 450), (700, 440), (969, 428),
                (1082, 400), (1150, 372), (1224, 342), (1306, 322), (1450, 325), (1561, 334), (1650, 322), (1726, 306),
                (1780, 288), (1860, 285), (1910, 300), (1954, 318), (2050, 328), (2122, 326), (2185, 335), (2240, 352),
                (2265, 374), (2266, 398), (2244, 414), (2169, 426), (2100, 444), (1981, 466), (1950, 486), (1895, 511), (1820, 568),
                (1746, 625), (1712, 639), (1677, 642), (1646, 626), (1624, 586), (1600, 562), (1574, 566), (1590, 614),
                (1632, 662), (1689, 703), (1748, 714), (1810, 707), (1876, 700), (1922, 725), (1903, 734), (1857, 728), (1772, 753),
                (1700, 742), (1635, 722), (1580, 690), (1525, 657), (1499, 652), (1485, 669), (1456, 689), (1380, 708),
                (1304, 701), (1223, 654), (1194, 613), (1163, 588), (1168, 631), (1186, 672), (1211, 697), (1280, 727),
                (1290, 742), (1196, 737), (1156, 714), (1120, 685), (1092, 656), (1060, 665), (1020, 682), (946, 681),
                (700, 665), (461, 647), (380, 655), (310, 670), (270, 686), (235, 700), (198, 724)]
# legs from hip to toe: middle line, widths px
CROCODILE_LEGS_PX = (([(1150, 430), (1124, 520), (1136, 620), (1185, 695), (1285, 738)], (190, 150, 90, 62, 30)),
                     ([(1545, 430), (1525, 530), (1570, 630), (1680, 715), (1775, 735), (1915, 720)],
                      (210, 175, 110, 66, 48, 30)))
# grooves on the modelled animal: round hips and shoulders, the throat, the jaw, the belly's folds
CROCODILE_LINES_PX = [[(1175, 385), (1230, 440), (1248, 510), (1222, 585)], [(1066, 430), (1046, 520), (1062, 625)],
                      [(1470, 375), (1428, 430), (1420, 510), (1450, 600), (1490, 655)],
                      [(1622, 350), (1652, 420), (1656, 500), (1640, 575)],
                      [(2262, 388), (2130, 390), (2010, 402), (1900, 432), (1830, 440)]]
CROCODILE_FOLDS_PX = [[(1375, 420), (1362, 520), (1385, 640)], [(1310, 440), (1300, 530), (1318, 630)]]
CROCODILE_EYE_PX = (1850, 345)
TAIL_MARKS_PX = (290, 1040, 50)       # cross marks on the tail: first x, last x, pitch
TAIL_LINE_PX = [(255, 590), (330, 572), (600, 566), (1035, 572)]


# ---------------------------------------------------------------- the engraving, as cut

CUT_MIN_MM = 0.25                     # no groove and no metal between two cuts is narrower
FIELD_EDGE_MM = 0.37                  # the box's rounded edge (0.35) stays outside the relief's field
BORDER_DEEP_MM = 0.35                 # under FIELD_EDGE_MM: the other face's relief is refilled up to there
BEETLE_DEEP_MM, CROCODILE_DEEP_MM = 0.55, 0.65
SHEET_CELL_MM = 0.025


def _flat_mm(px, high_mm: float) -> np.ndarray:
    """Pixels of a flattened face `high_mm` high -> (s, v) mm on its chart."""
    p = np.asarray(px, float) / FLAT_PX_PER_MM
    return np.stack([BOX_X[0] + p[..., 0], high_mm / 2 - p[..., 1]], -1)


def _curve(px, per_side: int = 8) -> np.ndarray:
    """The closed curve through the traced points (centripetal Catmull-Rom: no loops between uneven points)."""
    p = np.asarray(px, float)
    before, a, b, after = np.roll(p, 1, 0), p, np.roll(p, -1, 0), np.roll(p, -2, 0)
    d0, d1, d2 = (np.sqrt(np.linalg.norm(y - x, axis=1))[:, None] for x, y in ((before, a), (a, b), (b, after)))
    out = ((a - before) / d0 - (b - before) / (d0 + d1) + (b - a) / d1) * d1
    into = ((b - a) / d1 - (after - a) / (d1 + d2) + (after - b) / d2) * d1
    t = np.linspace(0, 1, per_side, endpoint=False)[None, :, None]
    a, b, out, into = a[:, None], b[:, None], out[:, None], into[:, None]
    curve = (2 * t**3 - 3 * t**2 + 1) * a + (t**3 - 2 * t**2 + t) * out + (3 * t**2 - 2 * t**3) * b + (t**3 - t**2) * into
    return curve.reshape(-1, 2)


def _sign(name, high_mm, outlines=(), strokes=(), openings=()) -> rectify.Sign:
    return rectify.Sign(name, tuple(_flat_mm(q, high_mm) for q in outlines),
                        tuple((_flat_mm(line, high_mm), width / FLAT_PX_PER_MM) for line, width in strokes),
                        tuple(_flat_mm(q, high_mm) for q in openings))


def _oval(cx, cy, rx, ry, n=80):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.stack([cx + rx * np.cos(a), cy + ry * np.sin(a)], 1)


def _tapered_px(line, widths) -> list:
    """A stroke of changing width as short strokes of one width each."""
    line = np.asarray(line, float)
    return [(line[i:i + 2], (widths[i] + widths[i + 1]) / 2) for i in range(len(line) - 1)]


def upper_trace() -> list[rectify.Sign]:
    """Every sign of the upper face as the photo shows it, to measure the built face against."""
    beetle = [_curve(q) for q in (BEETLE_BODY_PX, BEETLE_HEAD_PX, *LEGS_PX.values())]
    return [_sign('border', BOX_W, [FRAME_PX], openings=[FRAME_INSIDE_PX]),
            _sign('cartouche', BOX_W, [_curve(RING_PX), _curve(TIE_PX)], openings=[_curve(RING_INSIDE_PX)]),
            _sign('scarab', BOX_W, beetle, [*_tapered_px(*FEELER_PX), BRISTLE_PX, SIDE_LEG_PX]),
            *(_sign(f'disc{k}', BOX_W, [_oval(*place)]) for k, (place, _) in enumerate(DISCS_PX)),
            *(_sign(f'plural{k}', BOX_W, strokes=[stroke]) for k, stroke in enumerate(PLURAL_PX)),
            _sign('water', BOX_W, [WATER_PX]), _sign('arm', BOX_W, [_curve(ARM_PX)]),
            _sign('gate', BOX_W, [_curve(GATE_PX)]), _sign('tick', BOX_W, strokes=[TICK_PX]),
            _sign('jar', BOX_W, [_curve(JAR_PX)]), _sign('dash', BOX_W, [_curve(DASH_PX)])]


def front_trace() -> list[rectify.Sign]:
    """The signs of the front face, likewise."""
    return [_sign('border', BOX_H, [FRONT_FRAME_PX], openings=[FRONT_FRAME_INSIDE_PX]),
            _sign('crocodile', BOX_H, [_curve(CROCODILE_PX)])]


def _cuttable(area) -> list:
    """The outline of an area that a graver can cut and gold can fill: slits and slivers under CUT_MIN_MM are gone."""
    r = 0.48 * CUT_MIN_MM
    clean = area.buffer(r).buffer(-2 * r).buffer(r)
    if clean.geom_type != 'Polygon':
        raise ValueError(f'a traced sign falls into {len(clean.geoms)} parts when cut {CUT_MIN_MM} mm wide')
    return list(clean.simplify(0.002).exterior.coords[:-1])


def _area(high_mm, *outlines_px):
    return unary_union([Polygon(_flat_mm(q, high_mm)) for q in outlines_px])


def _field(high_mm) -> relief.Level:
    x0, x1 = BOX_X[0] + FIELD_EDGE_MM, BOX_X[1] - FIELD_EDGE_MM
    y = high_mm / 2 - FIELD_EDGE_MM
    return relief.Level('field', [(x0, -y), (x1, -y), (x1, y), (x0, y)], 0.0)


def _border(outside_px, inside_px, high_mm) -> tuple:
    """The sunk border line and the panel that stands inside it. It keeps 0.08 mm off the edge of the field."""
    kept = _area(high_mm, outside_px) & Polygon(_field(high_mm).outline).buffer(-0.08, join_style='mitre')
    return (relief.Level('border', list(kept.exterior.coords[:-1]), -BORDER_DEEP_MM, edge=0.05, foot=0.08),
            relief.Level('panel', _flat_mm(inside_px, high_mm), 0.0, edge=0.05, foot=0.08))


def _sunk(name, deep, *outlines_px, edge=0.06, foot=0.08) -> relief.Level:
    """foot: 0.08 for a flat floor, more for a trough."""
    return relief.Level(name, _cuttable(_area(BOX_W, *outlines_px)), -deep, edge=edge, foot=foot)


def _groove(name, line_px, width_px, deep) -> relief.Stroke:
    """A round-bottomed cut in the ground inside the cartouche, at least CUT_MIN_MM wide."""
    width = np.maximum(np.asarray(width_px, float) / FLAT_PX_PER_MM, CUT_MIN_MM)
    return relief.Stroke(name, _flat_mm(line_px, BOX_W), width, -deep, section='round', edge=0.05, on='inside')


def top_motif() -> relief.Motif:
    """The upper face: every sign sunk, as a seal is cut. The discs are dished afterwards."""
    ridge = LineString(_flat_mm(TIE_RIDGE_PX, BOX_W)).buffer(CUT_MIN_MM / 2)
    levels = (
        _field(BOX_W), *_border(FRAME_PX, FRAME_INSIDE_PX, BOX_W),
        _sunk('cartouche', 0.5, _curve(RING_PX), _curve(TIE_PX), foot=0.35),
        relief.Level('inside', _flat_mm(_curve(RING_INSIDE_PX), BOX_W), 0.0, edge=0.06, foot=0.35),
        relief.Level('tie ridge', list(ridge.exterior.coords[:-1]), -0.25, edge=0.05, foot=0.08),
        _sunk('scarab', BEETLE_DEEP_MM, _curve(BEETLE_BODY_PX), _curve(BEETLE_HEAD_PX)),
        *(_sunk(name, 0.35, _curve(leg), foot=0.2) for name, leg in LEGS_PX.items()),
        _sunk('water', 0.4, WATER_PX, edge=0.04, foot=0.2),
        _sunk('arm', 0.45, _curve(ARM_PX), foot=0.3), _sunk('gate', 0.45, _curve(GATE_PX), foot=0.3),
        _sunk('jar', 0.5, _curve(JAR_PX), foot=0.35), _sunk('dash', 0.35, _curve(DASH_PX), foot=0.2),
    )
    strokes = (*(_groove(f'plural{k}', line, width, 0.35) for k, (line, width) in enumerate(PLURAL_PX)),
               _groove('tick', *TICK_PX, 0.2), _groove('feeler', *FEELER_PX, 0.3), _groove('bristle', *BRISTLE_PX, 0.2),
               _groove('leg_side', *SIDE_LEG_PX, 0.25))
    return relief.Motif(levels=levels, strokes=strokes)


PATINA_LEVELS = ('border', 'cartouche', 'scarab', *LEGS_PX, 'jar', 'water', 'arm', 'gate', 'dash')


def _dishes() -> list:
    """The discs on the upper face."""
    return [relief.Dish(f'disc{k}', tuple(_flat_mm((x, y), BOX_W)), (rx / FLAT_PX_PER_MM, ry / FLAT_PX_PER_MM), deep)
            for k, ((x, y, rx, ry), deep) in enumerate(DISCS_PX)]


def front_motif() -> relief.Motif:
    """The front face: a framed crocodile, sunk and blackened."""
    outline = _cuttable(_area(BOX_H, _curve(CROCODILE_PX)))
    animal = relief.Level('crocodile', outline, -CROCODILE_DEEP_MM, edge=0.06, foot=0.08)
    return relief.Motif(levels=(_field(BOX_H), *_border(FRONT_FRAME_PX, FRONT_FRAME_INSIDE_PX, BOX_H), animal))


# ---------------------------------------------------------------- the two animals, modelled inside their sunk outlines

def _sheet(outline) -> heights.Sheet:
    """A height picture over a sunk sign's floor."""
    p = np.asarray(outline)
    return heights.Sheet((*(p.min(0) - 0.1), *(p.max(0) + 0.1)), SHEET_CELL_MM)


def _score(sheet, lines_px, high_mm, deep, width=CUT_MIN_MM) -> None:
    """Fine grooves over a modelled form; none goes under the floor."""
    for line in lines_px:
        heights.ribbon(sheet, _flat_mm(line, high_mm), width, -deep, power=1.0)
    sheet.h = np.maximum(sheet.h, 0.0)


def _beetle(outline) -> heights.Sheet:
    """Two cushions, body and head, with the ribs and folds cut into them."""
    sheet = _sheet(outline)
    heights.plump(sheet, _flat_mm(_curve(BEETLE_BODY_PX), BOX_W), 0.4, 0.8, power=0.8, soften=0.05)
    heights.plump(sheet, _flat_mm(_curve(BEETLE_HEAD_PX), BOX_W), 0.45, 0.6, power=0.8, soften=0.05)
    _score(sheet, BEETLE_LINES_PX, BOX_W, 0.18)
    return sheet


def _tail_marks() -> list:
    first, last, pitch = TAIL_MARKS_PX
    return [[(x, 462 + 30 * max(0, 380 - x) / 90), (x + 9, 505), (x + 4, 550)] for x in range(first, last, pitch)]


def _crocodile(outline) -> heights.Sheet:
    """Trunk, tail and head as one cushion, the legs laid over it, then the lines and the scale marks."""
    sheet = _sheet(outline)
    heights.plump(sheet, outline, 0.4, 0.9, power=0.8, soften=0.06)
    _score(sheet, CROCODILE_LINES_PX, BOX_H, 0.18)
    _score(sheet, CROCODILE_FOLDS_PX, BOX_H, 0.08, 0.4)
    for line, widths in CROCODILE_LEGS_PX:
        high = np.interp(range(len(line)), [0, 1, 2, len(line) - 1], [0.5, 0.5, 0.4, 0.2])      # lower towards the toes
        heights.ribbon(sheet, _flat_mm(line, BOX_H), np.array(widths) / FLAT_PX_PER_MM, high, power=0.8, blend=0.12)
    _score(sheet, [*_tail_marks(), TAIL_LINE_PX], BOX_H, 0.09)
    heights.button(sheet, _flat_mm(CROCODILE_EYE_PX, BOX_H), 0.24, 0.18, 0.12, on_top=True)
    return sheet


def _modelled(mesh, face_z: float, motif, name: str, model) -> trimesh.Trimesh:
    """`mesh` with the form that `model` draws set on the floor of the sunk level `name`."""
    level = next(lv for lv in motif.levels if lv.name == name)
    form = heights.solid(model(level.outline), Flat(face_z + level.height), level.outline, ground=0.01)
    return seats.manifold_to_trimesh(seats.trimesh_to_manifold(mesh) + seats.trimesh_to_manifold(form))


# ---------------------------------------------------------------- the bezel

def _cylinder_x(x0: float, x1: float, z: float, d: float) -> m3d.Manifold:
    return (m3d.Manifold.cylinder(x1 - x0, d / 2, d / 2, 64).rotate((0, 90, 0)).translate((x0, 0, z)))


def _box(x0, x1, y_half, z0, z1) -> m3d.Manifold:
    return m3d.Manifold.cube((x1 - x0, 2 * y_half, z1 - z0)).translate((x0, -y_half, z0))


def _rounded_box(r: float = 0.35) -> m3d.Manifold:
    """The bezel about its pivot axis, lying flat."""
    ball = m3d.Manifold.sphere(r, 48)
    corners = [ball.translate((x, y, z)) for x in (BOX_X[0] + r, BOX_X[1] - r)
               for y in (-BOX_W / 2 + r, BOX_W / 2 - r) for z in (-BOX_H / 2 + r, BOX_H / 2 - r)]
    return m3d.Manifold.batch_hull(corners)


def bezel(light: bool) -> tuple[trimesh.Trimesh, dict]:
    """The engraved box about the pivot (z = 0), and the blackened recesses of its front face."""
    mesh = seats.manifold_to_trimesh(_rounded_box())
    motif = top_motif()
    mesh = relief.laid(mesh, Flat(BOX_H / 2), motif)
    mesh = _modelled(mesh, BOX_H / 2, motif, 'scarab', _beetle)
    patina = [relief.recess(Flat(BOX_H / 2), motif, name, share=0.85) for name in PATINA_LEVELS]
    mesh = relief.dished(mesh, Flat(BOX_H / 2), _dishes())
    quarter = trimesh.transformations.rotation_matrix(-np.pi / 2, (1, 0, 0))     # front face (-Y) turned up
    mesh.apply_transform(quarter)
    motif = front_motif()
    mesh = relief.laid(mesh, Flat(BOX_W / 2), motif)
    mesh = _modelled(mesh, BOX_W / 2, motif, 'crocodile', _crocodile)
    dark = [relief.recess(Flat(BOX_W / 2), motif, name, share=0.85) for name in ('border', 'crocodile')]
    mesh.apply_transform(np.linalg.inv(quarter))
    for m in dark:
        m.apply_transform(np.linalg.inv(quarter))

    solid = seats.trimesh_to_manifold(mesh)
    if light:
        wall = 1.3                       # 0.45 mm of gold stays behind the deepest cut (a disc, 0.85 mm)
        hollow = _box(BOX_X[0] + wall, BOX_X[1] - wall, BOX_W / 2 - wall, -BOX_H, BOX_H / 2 - wall)
        for x0, x1 in ((BOX_X[0], BOX_X[0] + PIN_DEPTH_MM + 0.9), (BOX_X[1] - PIN_DEPTH_MM - 0.9, BOX_X[1])):
            hollow -= _cylinder_x(x0, x1, 0, PIN_BORE_MM + 2.0) + _box(x0, x1, 0.9, -BOX_H / 2, 0)
        solid -= hollow
    for x0 in (BOX_X[0] - 0.1, BOX_X[1] - PIN_DEPTH_MM):
        solid -= _cylinder_x(x0, x0 + PIN_DEPTH_MM + 0.1, 0, PIN_BORE_MM)
    return seats.manifold_to_trimesh(solid), {'oxidised': dark, 'antiqued': patina}


# ---------------------------------------------------------------- the shank

# the shank's mesh: fine enough that no facet edge across a wire turn passes the printer bar
SHANK_STEP_MM, SHANK_AROUND = 0.04, 260


def _shank_path(step: float = SHANK_STEP_MM):
    """Points (n, 3), outside diameter (n,) and arc length (n,) of the shank's middle line, sampled every `step` mm."""
    pts = np.array([[*xz(x, y), d / PX_PER_MM] for x, y, d in SHANK_PX])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts[:, :2], axis=0), axis=1))]
    at = np.linspace(0, s[-1], int(s[-1] / step))
    f = PchipInterpolator(s, pts)(at)
    return np.stack([f[:, 0], np.zeros(len(at)), f[:, 1]], 1), f[:, 2], at


def _wrap_ends(path) -> tuple[int, int]:
    """Index of the last wire turn above the foot, left and right."""
    return tuple(int(np.argmin(np.linalg.norm(path[:, [0, 2]] - xz(*p), axis=1))) for p in WRAP_END_PX)


def _radius(path, outer_d, arc) -> np.ndarray:
    """The skin's radius along the middle line: wire turns as half-round ridges, the foot plain between them."""
    left, right = _wrap_ends(path)
    r = outer_d / 2
    turns = np.where(np.arange(len(arc)) <= left, arc[left] - arc, arc - arc[right])
    phase = np.mod(turns, WIRE_PITCH_MM) / WIRE_PITCH_MM
    ridge = WIRE_DEEP_MM * (np.sqrt(np.clip(1 - (2 * phase - 1) ** 2, 0, 1)) - 1)
    wrapped = (np.arange(len(arc)) <= left) | (np.arange(len(arc)) >= right)
    heavy = np.where(wrapped & (turns < 2 * WIRE_PITCH_MM), 0.15, 0.0)
    return np.where(wrapped, r + ridge + heavy, r - 0.22)     # the foot lies a little under the last turn


def _crease(path, arc) -> np.ndarray:
    """Depth (n,) of the foot's lengthwise groove, fading out under the wrappings."""
    left, right = _wrap_ends(path)
    return CREASE_MM * np.clip(np.minimum(arc - arc[left], arc[right] - arc) / 2.0, 0, 1)


def _tube(path, radius, around: int = SHANK_AROUND, crease=None) -> m3d.Manifold:
    tangent = np.gradient(path, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
    across = np.array([0.0, 1.0, 0.0])                 # the middle line lies in the XZ plane
    other = np.cross(tangent, across)
    a = np.linspace(0, 2 * np.pi, around, endpoint=False)
    skin = np.repeat(radius[:, None], around, axis=1)
    if crease is not None:                             # on the viewer's side, towards the finger hole
        off = np.angle(np.exp(1j * (a - np.radians(CREASE_AT_DEG))))
        skin = skin - crease[:, None] * np.exp(-(off / 0.22) ** 2)[None, :]
    rings = path[:, None] + skin[:, :, None] * (np.cos(a)[None, :, None] * other[:, None]
                                                + np.sin(a)[None, :, None] * across)
    return loft(rings)


def _knob(points_px, pin_side: float) -> m3d.Manifold:
    """A knob end: a domed capsule, faced flat towards the bezel."""
    balls = [m3d.Manifold.sphere(d / 2 / PX_PER_MM, 128).translate((xz(x, y)[0], 0, xz(x, y)[1])) for x, y, d in points_px]
    knob = m3d.Manifold.batch_boolean([m3d.Manifold.batch_hull([a, b]) for a, b in zip(balls, balls[1:])],
                                      m3d.OpType.Add)
    face = BOX_X[0] - KNOB_PLAY_MM if pin_side < 0 else BOX_X[1] + KNOB_PLAY_MM      # flat towards the bezel
    keep = (-40, face) if pin_side < 0 else (face, 40)
    return knob ^ _box(*keep, 20, -40, 40)


def shank(light: bool) -> trimesh.Trimesh:
    path, outer_d, arc = _shank_path()
    radius = _radius(path, outer_d, arc)
    metal = _tube(path, radius, crease=_crease(path, arc)) + _knob(KNOB_PX, -1) + _knob(KNOB_RIGHT_PX, 1)
    if light:
        wall = 1.1
        ends = int(3.0 / SHANK_STEP_MM)
        inner = _tube(path[ends:-ends], (radius - wall - 0.15)[ends:-ends])
        metal -= inner
        left, right = _wrap_ends(path)
        for i in (int(left + (right - left) * f) for f in (0.12, 0.88)):    # drain holes in the foot, from the finger side
            inward = -path[i]
            inward /= np.linalg.norm(inward)
            hole = m3d.Manifold.cylinder(radius[i] + 0.3, 0.8, 0.8, 96)
            turn = trimesh.geometry.align_vectors((0, 0, 1), inward)
            metal -= seats.trimesh_to_manifold(seats.manifold_to_trimesh(hole).apply_transform(turn)
                                               .apply_translation(path[i]))
    # the bezel turns: nothing of the shank stands inside its swing
    swing = float(np.hypot(BOX_W, BOX_H)) / 2 + 0.35
    metal -= _cylinder_x(BOX_X[0] - KNOB_PLAY_MM, BOX_X[1] + KNOB_PLAY_MM, PIVOT_Z, 2 * swing)
    # the finger hole, cut last
    bore = m3d.Manifold.cylinder(30, BORE_MM / 2, BORE_MM / 2, 256).translate((0, 0, -15)).rotate((90, 0, 0))
    metal -= bore
    # pivot pins go in from outside (left) and from inside the knob (right): a through hole left, a blind one right
    left_face, right_face = BOX_X[0] - KNOB_PLAY_MM, BOX_X[1] + KNOB_PLAY_MM
    metal -= _cylinder_x(left_face - 7, left_face + 0.1, PIVOT_Z, PIN_BORE_MM)
    metal -= _cylinder_x(right_face - 0.1, right_face + 7, PIVOT_Z, PIN_BORE_MM)
    return seats.manifold_to_trimesh(metal)


# ---------------------------------------------------------------- the piece

def pins() -> tuple:
    """Two gold pins, bought wire: through each knob into the bezel, soldered in the knob and filed flush."""
    out = []
    for name, x0, x1 in (('pivot pin left', BOX_X[0] - 3.4, BOX_X[0] + PIN_DEPTH_MM - 0.1),
                         ('pivot pin right', BOX_X[1] - PIN_DEPTH_MM + 0.1, BOX_X[1] + 3.4)):
        out.append((name, seats.manifold_to_trimesh(_cylinder_x(x0, x1, PIVOT_Z, PIN_MM))))
    return tuple(out)


def _camera() -> camera.Camera:
    """Square on: the lens looks along the finger axis, far enough that sizes do not change with depth."""
    rot = np.array([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]])
    dist = 1000.0
    return camera.Camera(rot, dist, dist * PX_PER_MM, MIDDLE_X_PX, ORIGIN_Y_PX, 1280, 1150)


def _about_pivot(deg: float) -> np.ndarray:
    return trimesh.transformations.rotation_matrix(np.radians(deg), (1, 0, 0), (0, 0, PIVOT_Z))


def build(photo: Path, light: bool = False) -> Piece:
    head, finishes = bezel(light)
    head.apply_translation((0, 0, PIVOT_Z))
    for m in (m for parts in finishes.values() for m in parts):
        m.apply_translation((0, 0, PIVOT_Z))
    body = shank(light)
    castings = sorted([head, body], key=lambda m: tuple(m.bounds.mean(0).round(3)))
    metal = trimesh.util.concatenate(castings)
    poses = tuple(_about_pivot(TURN_DEG) if m is head else np.eye(4) for m in castings)
    order = Order('ring', karat='18k', colour='yellow', inner_diameter_mm=BORE_MM, bodies=2, swivel=True,
                  design='rehearsal_r1')
    return Piece(metal=metal, stones=[], order=order, camera=_camera(), photo_stones=[], findings=pins(),
                 plated=tuple((name, trimesh.util.concatenate(parts)) for name, parts in finishes.items()), poses=poses,
                 remarks=('Two castings: shank and bezel. Join with two 1.2 mm 18k pins: through each knob into the bezel, '
                          'soldered in the knob only, filed flush. The bezel must turn freely.',
                          'The crocodile and its frame are blackened after casting; the signs of the seal keep a brown patina; '
                          'the rest is bright.'))
