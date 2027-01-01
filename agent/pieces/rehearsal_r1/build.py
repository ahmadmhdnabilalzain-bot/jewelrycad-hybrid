"""rehearsal_r1: a swivel signet ring (engraved box bezel on two pivot pins, wire-wrapped arms, plain crescent foot).

    build(photo)                the standard piece (solid shank, a hidden core in the bezel)
    build(photo, light=True)    thinner walls, the shank hollow too. Every way out lies on a pin's axis, closed by the bush that carries the pin

Every number named *_PX was read on the order photo (1280 x 1150), or for the engraving on its two faces pulled flat;
millimetres follow from one scale, set so that the largest circle through the finger hole (foot to bezel underside, bezel
lying flat) is the ordered size. The camera looks down on the ring: the wires of both arms sag alike at every height.
Frame: finger axis Y, head +Z, the viewer on -Y.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

import manifold3d as m3d
import numpy as np
import shapely
import trimesh
from scipy import ndimage
from scipy.interpolate import PchipInterpolator
from scipy.optimize import fsolve, lsq_linear
from skimage import measure

import seats
from bench import camera, rectify, relief, swivel
from bench.checklist import Order
from bench.coil import loft
from bench.piece import Piece, own_photo

BORE_MM = 18.14                       # US 8
PHOTO_MARK = '1280x1150:003d083e003a0c0f0c830c471441044f0404140612820b2b04c1008b010201a14700d50045402230307880380ba0083038026908497050d411202c008e007600'

# ---------------------------------------------------------------- the reading of the photo

LOOKS_DOWN_DEG, ROLL_DEG, LENS_MM = 20.0, 1.7, 380.0      # sag of the wires; knob against knob; the box's nearer edge is wider
MIDDLE_X_PX = 648.0                   # where the finger axis is seen; its height follows from the ordered size
BOX_X_PX = (436, 869)                 # the bezel's two ends, on its near edge
BOX_EDGES_PX = (239.5, 412.0, 543.5)  # its far, near and lower long edge at the middle of the picture
BOX_WIDE_PX = 240                     # chosen: with it the two sun discs average a circle
FOOT_PX = ((645, 779), (632, 946))     # the foot's bar at its thickest: upper and lower outline

# the shank as the photo's outline shows it: (inner x, y, outer x, y) px, from the left knob round the foot to the right one.
# On the arms each pair lies on one turn of wire: the turns are stacked nearly level, not square to the arm
SHANK_PX = [(416, 448, 349, 398), (409, 485, 333, 437), (404, 517, 320, 484), (400, 565, 308, 547), (406, 616, 304, 612), (432, 668, 306, 667),
            (462, 713, 311, 719), (487, 741, 330, 762), (518, 760, 368, 819), (571, 772, 480, 906), (574, 772, 487, 910), (614, 776, 629, 944),
            (644, 778, 740, 927), (703, 777, 868, 854), (756, 761, 930, 783), (757, 761, 930, 782), (807, 716, 947, 738), (853, 664, 961, 681),
            (874, 590, 966, 597), (876, 540, 964, 541), (878, 495, 960, 491), (880, 450, 955, 434)]
WRAPPED_TO, WRAPPED_FROM = 7, 15      # rows of SHANK_PX that hold the last turn, left and right; right it stands twice, so that the foot leaves the wire at its own slope
WIRE_PITCH_MM, WIRE_DEEP_MM = 0.62, 0.42
WIRE_WIDE_MM = 0.485                   # each turn a round wire of its own; the gap beside it is as narrow as printers hold
WIRE_WORN = 0.2                       # the old wire is flattened here and there: a crown stands up to this share lower or higher
DARK_UNDER_MM = 0.18                 # the soot of the years sits this far under the crowns and deeper
VALLEY_BALL_MM = 0.115                 # radius of the ball that reaches every valley's floor: nothing finer than printers hold
LAST_BALL_MM, LAST_BALL_OVER_MM = 0.14, 7.0   # and on the finger side of the last turns, where the bend crowds them closer than they lie unrolled
WRAP_TURNS = 32.5, 31.5               # on each arm; the half lets the winding run into its level last turn under the knob opposite the finger's side
WRAP_DIPS_MM = 0.5                    # the lower turns dip towards the viewer: their sag grows towards the foot
LAST_DIP_MM, LAST_DIP_TURN_DEG, LAST_DIP_OVER_MM = (0.68, 1.10), (24, 36), 9.0    # left, right: the last turns hang this much lower still towards the viewer and a little to the outer side, fading out up the arm
LAST_PROUD_MM, LAST_PROUD_OVER_MM = (0.40, 0.58), 4.0  # and stand this much further out on the outer side, over the last turns
CREASE_MM, CREASE_AT_DEG, CREASE_RUNS_IN_MM = 0.35, 290, 6.0  # the foot's lengthwise groove: it comes up out of nothing below the wire, slowly, or a polished foot shows a wave
# knob ends from the wire up: (y, outer x, middle of the section x, half depth) px; the face towards the bezel cuts them
KNOB_PX = [(441, 374, 386, 10), (438, 365, 388, 26), (431, 359, 391, 37), (420, 356, 396, 43), (408, 356, 403, 45), (397, 358, 411, 46),
           (385, 360, 416, 46), (365, 364, 423, 46), (345, 371, 429, 45), (326, 381, 434, 42), (313, 394, 438, 35), (306, 410, 440, 24),
           (303, 424, 440, 10)]
KNOB_RIGHT_PX = [(452, 924, 909, 10), (449, 933, 907, 26), (442, 939, 903, 37), (431, 942, 898, 43), (420, 942, 893, 45), (410, 941, 886, 46),
                 (398, 940, 882, 46), (378, 938, 875, 46), (358, 933, 869, 45), (339, 924, 864, 42), (326, 911, 860, 35), (319, 896, 858, 24),
                 (316, 882, 858, 10)]
EASE_CLEAR_MM, EASE_CALM, EASE_ROUND_DEG = 0.040, 200.0, 70  # the foot's finger side is the calmest line from wire to wire that stays so far outside the finger's circle (the bore passes over it and cuts no oval);
                                      # how much calm weighs against the traced line; and how far round the foot the change reaches
DIPS_IN_MM = 4.0                      # over this way the bare foot sinks in under the last turn
FOOT_Z_MM = 13.0                      # below this the knob draws in to the arm's end
FACE_ROUND_MM = 0.28                  # the knob's flat face rolls over into its dome, and its foot into the arm
KNOB_PLAY_MM = 0.40                   # beside the bezel at the pin and above it, as wide as the photo's dark gap
FACE_FLAT_MM = 1.5                    # the knob's face is flat this far round the pin (the washer and the light shank's bush sit there); below it the gap opens
FACE_FALLS = 0.55, 0.75                # downward in one round curve, mm per mm squared, and a little more to the sides: no chin. Right, in the photo's shadow: mirrored

PIN_MM, PIN_BORE_MM = 1.2, 1.3
WASHER_MM = (2.4, 0.30)               # wide, thick: one on each pin takes up the gap but 0.10 mm, the play designers leave round a hinge pin
BOX_HOLE_MM, KNOB_HOLE_MM = 3.4, 3.0  # a hollow's ways out, on the pin's own axis: the knob covers a disc of 4.1 mm there however the bezel is turned
BUSH_MM, KNOB_BUSH_MM = 2.5, 2.0      # length of bore in the bush that closes each of them and carries the pin
BUSH_FLOOR_MM, BUSH_VENT_MM = 0.5, 0.5  # the bezel bush's closed inner end, and its vent: a pin whose weld fails stays, the hollow still breathes
PIN_PLAY_MM = 0.1                     # between a pin's tip and that floor
FOOT_HOLE_MM, FOOT_DISC_MM, FOOT_HOLE_AT_DEG = 3.0, 1.2, 21.0  # light shank: the third way out, in the foot's finger side, and the disc that closes it: across, thick; so
                                      # far left of the foot's middle that the line where the finger presses runs beside it, not over its seam
FOOT_DISC = f'foot disc, 18k yellow sheet {FOOT_HOLE_MM:g} x {FOOT_DISC_MM:g} mm'
ARM_WAY_MM = (1.75, 2.2), (1.67, 2.1)  # left, right: from the knob's hole down into the arm: an oval, narrow between the wire and the knob's underside, wide front to back
SHELL_MM = 1.45                       # light shank: under the bar's plain skin
KNEE_IN_MM = -0.18, -0.15               # left, right: the way down bends this far in from the arm's middle, midway between the wire's valleys
THIN_WALL_MM = 0.8, 0.65              # standard, light: the thinnest wall round a hollow, under a cut or a valley of the wire

_E, _R = np.radians(LOOKS_DOWN_DEG), np.radians(ROLL_DEG)
_RIGHT, _UP = np.array([1.0, 0, 0]), np.array([0, np.sin(_E), np.cos(_E)])
# rows: the camera's right, up and towards-viewer directions
_ROT = np.array([np.cos(_R) * _RIGHT + np.sin(_R) * _UP, np.cos(_R) * _UP - np.sin(_R) * _RIGHT, [0, -np.cos(_E), np.sin(_E)]])


def _seen(mm, k: float, y0: float) -> np.ndarray:
    """Points in mm -> photo px, k px per mm at the finger axis, which is seen at height y0."""
    x, y, near = np.moveaxis(np.asarray(mm, float) @ _ROT.T, -1, 0)
    f = k * LENS_MM / (LENS_MM - near)
    return np.stack([MIDDLE_X_PX + f * x, y0 - f * y], -1)


def _in_plane(px, k: float, y0: float) -> np.ndarray:
    """Photo px -> (x, z) mm in the plane of the hoop (y = 0)."""
    p = np.asarray(px, float)
    a, b = (p[..., 0] - MIDDLE_X_PX) / (k * LENS_MM), (y0 - p[..., 1]) / (k * LENS_MM)
    m, near = _ROT[:2][:, [0, 2]], _ROT[2, [0, 2]]
    out = np.empty(p.shape)
    for i in np.ndindex(p.shape[:-1]):
        out[i] = np.linalg.solve(m + np.outer([a[i], b[i]], near), LENS_MM * np.array([a[i], b[i]]))
    return out


def _box_edges(w, h, pivot, turn) -> np.ndarray:
    """The far, near and lower long edge of the turned box, at x = 0."""
    q = np.array([(w / 2, h / 2), (-w / 2, h / 2), (-w / 2, -h / 2)])
    c, s = np.cos(turn), np.sin(turn)
    return np.array([(0, y * c - z * s, pivot + y * s + z * c) for y, z in q])


@lru_cache(1)
def _solved() -> tuple:
    """(px per mm, height px of the finger axis, turn, box height) from the box's three edges and the ordered size."""
    def off(v):
        k, y0, turn, high = v
        y = _seen(_box_edges(BOX_WIDE_PX / k, high, (BORE_MM + high) / 2, turn), k, y0)[:, 1]
        return [*(y - BOX_EDGES_PX), k * (_in_plane(np.mean(FOOT_PX, 0), k, y0)[1] + BORE_MM / 2) + np.ptp(FOOT_PX, 0)[1] / 2]     # a round bar
    v, _, done, why = fsolve(off, (17.7, 628.0, 0.5, 9.9), full_output=True)
    if done != 1:
        raise ValueError(f'the box and the finger hole do not fit the photo: {why}')
    return tuple(v)


PX_PER_MM, MIDDLE_Y_PX, _TURN, BOX_H = _solved()
TURN_DEG = float(np.degrees(_TURN))
BOX_W = BOX_WIDE_PX / PX_PER_MM
PIVOT_Z = (BORE_MM + BOX_H) / 2


def xz(px) -> np.ndarray:
    return _in_plane(px, PX_PER_MM, MIDDLE_Y_PX)


def _box_x() -> tuple[float, float]:
    near = _box_edges(BOX_W, BOX_H, PIVOT_Z, _TURN)[1]
    return tuple(float(np.interp(x, _seen(np.array([(-14, *near[1:]), (14, *near[1:])]), PX_PER_MM, MIDDLE_Y_PX)[:, 0], (-14, 14))) for x in BOX_X_PX)


BOX_X = _box_x()


def _no_crevice(high: np.ndarray, step: tuple, r: float) -> np.ndarray:
    """A height picture (mm, `step` mm between its rows and columns) with every crack filled up to where a ball of radius r rests
    on both its walls."""
    n = [int(r / d) for d in step]
    i, j = np.mgrid[-n[0]:n[0] + 1, -n[1]:n[1] + 1]
    d2 = (i * step[0]) ** 2 + (j * step[1]) ** 2
    wide = np.pad(high, [(2 * k, 2 * k) for k in n], 'edge')
    out = ndimage.grey_closing(wide, footprint=d2 <= r * r, structure=np.sqrt(np.clip(r * r - d2, 0, None)) - r)
    return out[2 * n[0]:2 * n[0] + high.shape[0], 2 * n[1]:2 * n[1] + high.shape[1]]


# ---------------------------------------------------------------- the engraving, as traced
#
# Pixels of the two faces pulled flat out of the photo with bench.rectify, from the face's top left. Outlines run round
# the mouth of each cut, so a built sign can be measured against its trace (`upper_trace`, `front_trace`).

FLAT_PX = (2389, 1340, 949)            # the flat pictures: both this long; upper face, front face this high

FRAME_PX = [(25, 128), (140, 106), (322, 95), (627, 72), (1156, 49), (1442, 47), (1676, 42), (1968, 58), (2140, 72),
            (2314, 86), (2331, 463), (2341, 768), (2350, 1170), (2350, 1306), (2188, 1296), (1817, 1301), (1167, 1317),
            (562, 1323), (238, 1329), (34, 1336), (34, 1315), (27, 1004), (29, 609), (29, 210)]
FRAME_INSIDE_PX = [(77, 153), (141, 144), (670, 111), (1130, 91), (1788, 96), (2271, 117), (2265, 241), (2286, 599),
                   (2298, 931), (2310, 1276), (2129, 1261), (1691, 1263), (1166, 1276), (753, 1283), (460, 1287),
                   (193, 1289), (87, 1300), (81, 987), (76, 660), (82, 222)]
RING_PX = [(242, 460), (253, 432), (292, 342), (376, 247), (492, 188), (582, 172), (829, 159), (1081, 149), (1400, 154),
           (1699, 161), (1836, 165), (1980, 185), (2080, 229), (2132, 274), (2188, 343), (2231, 421), (2259, 555),
           (2268, 667), (2266, 800), (2257, 915), (2234, 1002), (2192, 1070), (2115, 1119), (2019, 1144), (1941, 1154),
           (1648, 1169), (1327, 1169), (1206, 1175), (728, 1169), (616, 1164), (506, 1141), (415, 1109), (335, 1059),
           (285, 996), (252, 924), (233, 813), (227, 682), (229, 551)]
RING_INSIDE_PX = [(830, 231), (1132, 228), (1357, 227), (1582, 236), (1801, 236), (1874, 245), (1956, 253), (2041, 292),
                  (2094, 340), (2137, 415), (2166, 506), (2181, 638), (2186, 772), (2176, 876), (2146, 963), (2092, 1034),
                  (1981, 1092), (1906, 1110), (1611, 1111), (1268, 1100), (1035, 1095), (727, 1095), (626, 1086),
                  (487, 1052), (415, 1009), (369, 962), (317, 864), (292, 730), (285, 590), (299, 515), (358, 406),
                  (421, 332), (494, 280), (593, 248), (689, 235)]
TIE_PX = [(174, 290), (207, 316), (217, 361), (212, 461), (230, 501), (255, 550), (263, 832), (246, 901), (221, 939),
          (223, 1057), (192, 1123), (161, 1128), (147, 1077), (133, 918), (139, 650), (133, 443), (154, 305)]
# the metal between the bar and the ring: cut down with them, they run into each other, and their floor left just not flat, in soft knots (x, y, half size px, mm high)
TIE_JOIN_PX = [(196, 500), (222, 488), (250, 484), (276, 502), (294, 550), (296, 700), (290, 862), (270, 905), (250, 918), (222, 918), (196, 905)]
TIE_KNOTS = (26, (205, 284), (515, 890))                   # how many, and between which px across and down; strewn by the seed

# the two sun discs, dished hollows: (x, y, half width, half height) px and depth mm
DISCS_PX = (((888, 441, 169, 141), 0.6), ((1957, 695, 189, 225), 0.75))

WATER_PX = [(456, 418), (481, 408), (512, 443), (543, 461), (540, 487), (513, 504), (522, 531), (545, 577), (509, 616),
            (520, 653), (553, 706), (516, 739), (521, 773), (538, 814), (500, 853), (517, 884), (545, 907), (503, 964),
            (484, 977), (466, 969), (479, 922), (439, 866), (452, 835), (480, 798), (450, 748), (470, 735), (492, 693),
            (447, 638), (459, 614), (485, 579), (448, 525), (468, 511), (489, 472)]
ARM_PX = [(543, 350), (566, 351), (617, 396), (667, 457), (687, 490), (700, 522), (724, 628), (751, 681), (807, 724),
          (847, 746), (869, 749), (885, 766), (891, 818), (882, 870), (852, 896), (822, 883), (756, 877), (731, 857),
          (736, 839), (794, 836), (829, 839), (841, 821), (842, 796), (822, 781), (727, 737), (679, 682), (649, 595),
          (637, 515), (632, 483), (616, 467), (581, 427), (544, 400), (532, 374)]
GATE_PX = [(640, 995), (577, 994), (570, 980), (574, 888), (577, 799), (586, 764), (613, 745), (662, 747), (694, 773),
           (680, 787), (655, 779), (641, 790), (635, 826), (637, 879), (630, 949), (648, 966), (676, 976), (673, 991)]
JAR_PX = [(1728, 342), (1812, 344), (1903, 345), (1893, 368), (1878, 404), (1828, 444), (1794, 481), (1761, 539),
          (1731, 596), (1708, 663), (1705, 777), (1711, 897), (1722, 919), (1746, 934), (1768, 962), (1777, 1008),
          (1786, 1041), (1776, 1044), (1760, 1016), (1702, 1013), (1650, 1007), (1634, 992), (1637, 963), (1618, 900),
          (1605, 768), (1599, 709), (1607, 595), (1619, 562), (1658, 517), (1701, 455), (1731, 413), (1742, 375)]
DASH_PX = [(1806, 1005), (1816, 998), (1930, 969), (2004, 968), (2049, 976), (2061, 988), (1987, 1023), (1885, 1023),
           (1843, 1011)]

# the beetle: ribbed oval body, drooping head, feeler and bristle at the head, six legs
BEETLE_BODY_PX = [(945, 806), (949, 746), (988, 709), (1061, 676), (1128, 671), (1193, 680), (1264, 702), (1286, 765),
                  (1284, 847), (1265, 910), (1214, 955), (1154, 973), (1074, 957), (1013, 919), (966, 872)]
BEETLE_HEAD_PX = [(1271, 715), (1290, 676), (1323, 663), (1361, 661), (1391, 692), (1418, 728), (1418, 763), (1432, 803),
                  (1439, 864), (1435, 918), (1399, 961), (1356, 983), (1315, 968), (1282, 933), (1271, 887), (1274, 836),
                  (1287, 785)]
LEGS_PX = {
    'leg_back_up': [(862, 661), (868, 644), (922, 625), (954, 622), (996, 623), (1022, 639), (977, 655), (907, 673),
                    (871, 670)],
    'leg_front_up': [(1392, 620), (1419, 611), (1480, 613), (1523, 631), (1559, 656), (1563, 673), (1539, 670),
                     (1479, 658), (1420, 647), (1400, 637)],
    'leg_back_low': [(883, 967), (900, 949), (916, 946), (982, 975), (1052, 979), (1060, 988), (1049, 1001), (980, 1015),
                     (924, 995)],
    'leg_middle_low': [(1124, 1010), (1129, 997), (1196, 999), (1236, 980), (1254, 981), (1237, 1009), (1204, 1021),
                       (1146, 1029), (1128, 1024)],
    'leg_front_low': [(1409, 998), (1437, 984), (1507, 978), (1566, 974), (1576, 981), (1568, 1000), (1510, 1027),
                      (1474, 1028), (1427, 1016)]}
FRONT_FRAME_PX = [(87, 885), (82, 516), (82, 241), (94, 140), (134, 128), (294, 115), (479, 110), (923, 120), (1211, 118),
                  (1531, 113), (1838, 98), (2033, 102), (2256, 102), (2348, 112), (2354, 307), (2351, 508), (2339, 753),
                  (2324, 852), (2323, 881), (2149, 898), (1664, 899), (1469, 902), (1141, 910), (1038, 915), (718, 915),
                  (430, 915), (197, 896)]
FRONT_FRAME_INSIDE_PX = [(128, 163), (199, 173), (614, 164), (859, 174), (1513, 165), (2309, 154), (2304, 230), (2305, 421),
                         (2290, 591), (2282, 851), (1782, 841), (1473, 846), (1412, 840), (1316, 854), (1104, 853),
                         (1013, 854), (609, 864), (324, 853), (231, 844), (131, 855), (127, 728), (125, 373)]
CROCODILE_PX = [(169, 718), (170, 691), (187, 631), (210, 581), (252, 541), (302, 518), (459, 481), (702, 468), (973, 452),
                (1087, 423), (1156, 395), (1231, 364), (1314, 344), (1459, 344), (1570, 352), (1660, 339), (1736, 322),
                (1791, 304), (1871, 300), (1921, 313), (1965, 330), (2060, 339), (2132, 336), (2165, 340), (2214, 357),
                (2246, 381), (2258, 394), (2240, 405), (2166, 429), (2106, 450), (1987, 473), (1955, 493), (1900, 518), (1823, 574),
                (1748, 630), (1714, 644), (1679, 648), (1648, 633), (1627, 594), (1604, 572), (1578, 576), (1593, 622),
                (1633, 667), (1689, 706), (1748, 715), (1809, 708), (1875, 700), (1920, 723), (1901, 732), (1856, 727), (1770, 752),
                (1699, 743), (1635, 725), (1581, 695), (1527, 664), (1501, 660), (1487, 677), (1457, 696), (1381, 716),
                (1305, 710), (1225, 666), (1197, 627), (1166, 604), (1170, 645), (1188, 684), (1212, 708), (1281, 736),
                (1290, 750), (1197, 746), (1157, 725), (1121, 698), (1094, 670), (1062, 679), (1021, 696), (947, 697),
                (700, 685), (460, 672), (378, 681), (308, 696), (268, 712), (232, 727), (195, 750)]

# thin cuts of a graver, (middle line, width along it) px: each one starts and ends in a point, or in another cut
STROKES_PX = {
    'plural0': ([(1212, 306), (1232, 316), (1262, 317), (1360, 322), (1448, 325), (1475, 330)], (4, 34, 27, 30, 32, 4)),
    'plural1': ([(1209, 397), (1230, 405), (1262, 407), (1360, 417), (1446, 424), (1470, 428)], (4, 36, 30, 28, 34, 4)),
    'plural2': ([(1212, 488), (1234, 498), (1264, 499), (1365, 507), (1445, 515), (1474, 518)], (4, 37, 32, 36, 38, 4)),
    'feeler': ([(1144, 594), (1172, 583), (1212, 598), (1245, 620), (1264, 645), (1290, 685)], (5, 32, 35, 30, 20, 24)),
    'bristle': ([(1420, 806), (1448, 822), (1462, 845), (1476, 876)], (26, 24, 18, 3)),
    'leg_side': ([(1522, 732), (1540, 752), (1555, 776), (1569, 820)], (3, 22, 25, 3)),
    'leg_middle_end': ([(1240, 978), (1262, 962), (1282, 935)], (22, 18, 22)),
    'neck': ([(1282, 722), (1287, 775), (1280, 850), (1276, 905), (1284, 948)], (6, 34, 38, 34, 6)),
    'tick0': ([(636, 862), (676, 866), (722, 880)], (3, 24, 3)), 'tick1': ([(668, 905), (694, 908), (716, 916)], (3, 23, 3))}
# inside the scooped beetle: the ribs' grooves and the folds' grooves
BEETLE_LINES_PX = [[(965, 735), (1010, 757), (1070, 752), (1110, 768), (1190, 762), (1290, 772)],
                   [(960, 772), (1015, 792), (1110, 800), (1205, 800), (1260, 815)], [(958, 815), (1010, 830), (1060, 850), (1105, 872)],
                   [(965, 855), (1040, 885), (1102, 922)], [(1000, 905), (1040, 925), (1080, 950)], [(1150, 838), (1200, 847), (1255, 856)],
                   [(1140, 885), (1190, 885), (1250, 900)], [(1120, 925), (1165, 922), (1215, 930)]]
HEAD_LINES_PX = [[(1322, 745), (1300, 840), (1290, 900), (1318, 962)], [(1348, 735), (1325, 840), (1318, 900), (1352, 975)],
                 [(1372, 735), (1362, 830), (1352, 900), (1378, 965)], [(1392, 745), (1400, 830), (1388, 900), (1398, 945)]]
# inside the scooped crocodile: the ridges of gold left standing between the cuts, (line, width px, height mm)
CROCODILE_RIDGES_PX = [([(1160, 415), (1195, 440), (1225, 478), (1246, 508)], 44, 0.27), ([(1078, 508), (1110, 512), (1152, 520)], 40, 0.26),
                       ([(1446, 610), (1432, 555), (1436, 495), (1462, 458), (1505, 445), (1560, 428)], 46, 0.27),
                       ([(1622, 405), (1642, 445), (1651, 505), (1648, 560)], 46, 0.27), ([(1262, 380), (1258, 470), (1240, 560)], 30, 0.14),
                       ([(300, 545), (420, 512), (600, 500), (800, 498), (1000, 488), (1090, 480)], 30, 0.13),
                       ([(230, 640), (420, 602), (600, 598), (800, 598), (1040, 600)], 30, 0.09),
                       ([(1700, 430), (1760, 425), (1830, 440)], 30, 0.12), ([(1335, 400), (1330, 520), (1345, 660)], 40, 0.07),
                       ([(1392, 400), (1390, 520), (1402, 660)], 40, 0.07), ([(2235, 385), (2100, 392), (1990, 398), (1900, 382)], 28, 0.12)]
CROCODILE_SCALES_PX = (348, 402, 458, 520, 578, 640, 700, 752, 806, 862, 916, 968, 1016, 1060)      # the tail's row of plates: x of each ridge
CROCODILE_SWELLS_PX = ((1165, 480, 95, 85, 0.13), (1545, 500, 95, 95, 0.13), (1345, 520, 150, 150, 0.09))      # hip, shoulder, belly: x, y, half sizes, mm deeper
CROCODILE_CHEEK_PX = (1850, 385, 110, 32)                 # raised in the head's hollow
CROCODILE_LEGS_PX = {
    'hind leg': [(1112, 446), (1165, 452), (1205, 480), (1236, 530), (1205, 575), (1158, 590), (1172, 640), (1205, 690), (1288, 742), (1215, 738),
                 (1150, 708), (1108, 668), (1092, 590), (1112, 545), (1160, 530), (1120, 500)],
    'fore leg': [(1470, 478), (1520, 458), (1612, 425), (1636, 470), (1632, 540), (1580, 566), (1592, 615), (1640, 668), (1700, 716), (1755, 728),
                 (1870, 712), (1918, 720), (1860, 728), (1770, 750), (1690, 735), (1600, 700), (1520, 655), (1470, 590), (1455, 530)]}


# ---------------------------------------------------------------- the engraving, as cut

CELL_MM = 0.025                       # of the depth maps
LEDGE_MM = (0.36, 0.36), (0.55, 0.72)  # outside the two borders (ends, sides): with the photo's 0.2 to 0.7 the rims are thinner than casters take
GRAVER_MM = 0.12                      # radius of the graver's nose
HAND_MM = 1.1, 0.006                  # how the hand wavers in a cut: over this length, by this much; the walls run smooth along their length
DRAWN_MM = 0.035                       # the graver is drawn along: nothing shorter than this is left in a wall or floor
LIP_MM = 0.012                        # of each cut's edge is rubbed bright
SEED = 747                            # the hand: slight, and the same at every build
# how each sign is cut: depth mm, and how far in from its lip the cut reaches that depth. A graver's hollow: rounded, and shallower
# where the sign is narrower, so a point fades out in the face
CUTS = {'border': (0.32, 0.20), 'cartouche': (0.50, 0.40), 'tie': (0.45, 0.30), 'scarab': (0.55, 0.62), 'head': (0.55, 0.55),
        'leg': (0.36, 0.26), 'water': (0.40, 0.26), 'arm': (0.46, 0.32), 'gate': (0.44, 0.30), 'jar': (0.55, 0.42), 'dash': (0.36, 0.26),
        'stroke': (0.36, 0.24), 'tick': (0.14, 0.08), 'front border': (0.36, 0.22), 'crocodile': (0.56, 0.62), 'croc leg': (0.62, 0.34)}


def _flat_mm(px, high_px: int, high_mm: float) -> np.ndarray:
    """Pixels of a flattened face -> (s, v) mm on its chart."""
    p = np.asarray(px, float)
    return np.stack([BOX_X[0] + p[..., 0] / FLAT_PX[0] * (BOX_X[1] - BOX_X[0]), high_mm / 2 - p[..., 1] / high_px * high_mm], -1)


def _curve(px, per_side: int = 8, closed: bool = True) -> np.ndarray:
    """The curve through the traced points (centripetal Catmull-Rom: no loops between uneven points)."""
    p = np.asarray(px, float)
    if not closed:
        p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
        before, a, b, after = p[:-3], p[1:-2], p[2:-1], p[3:]
    else:
        before, a, b, after = np.roll(p, 1, 0), p, np.roll(p, -1, 0), np.roll(p, -2, 0)
    d0, d1, d2 = (np.sqrt(np.linalg.norm(y - x, axis=1))[:, None] for x, y in ((before, a), (a, b), (b, after)))
    out = ((a - before) / d0 - (b - before) / (d0 + d1) + (b - a) / d1) * d1
    into = ((b - a) / d1 - (after - a) / (d1 + d2) + (after - b) / d2) * d1
    t = np.linspace(0, 1, per_side, endpoint=False)[None, :, None]
    a3, b3, out, into = a[:, None], b[:, None], out[:, None], into[:, None]
    curve = (2 * t**3 - 3 * t**2 + 1) * a3 + (t**3 - 2 * t**2 + t) * out + (3 * t**2 - 2 * t**3) * b3 + (t**3 - t**2) * into
    return curve.reshape(-1, 2) if closed else np.vstack([curve.reshape(-1, 2), b[-1]])


def _stroke(line, widths) -> np.ndarray:
    """The outline of a cut that swells and thins along its line."""
    mid = _curve(line, closed=False)
    at = np.linspace(0, len(widths) - 1, len(mid))
    half = PchipInterpolator(range(len(widths)), widths)(at)[:, None] / 2
    way = np.gradient(mid, axis=0)
    side = np.stack([-way[:, 1], way[:, 0]], 1) / np.linalg.norm(way, axis=1)[:, None]
    return np.vstack([mid + side * half, (mid - side * half)[::-1]])


def _oval(cx, cy, rx, ry, n=80):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.stack([cx + rx * np.cos(a), cy + ry * np.sin(a)], 1)


def _kept_in(high_px: int, high_mm: float, ledge: tuple, outline, *others) -> list[np.ndarray]:
    """A border and its opening, drawn in just so far that `ledge` mm of face stay between the cut and the box's edges (ends, sides)."""
    q = np.asarray(outline, float)
    size = np.array([FLAT_PX[0], high_px])
    room = np.array(ledge) * size / (BOX_X[1] - BOX_X[0], high_mm)
    lo, hi = q.min(0), q.max(0)
    new_lo, new_hi = np.maximum(lo, room), np.minimum(hi, size - room)
    return [new_lo + (np.asarray(p, float) - lo) * (new_hi - new_lo) / (hi - lo) for p in (outline, *others)]


def _upper_cuts() -> list[tuple[str, str, np.ndarray, np.ndarray | None]]:
    """(name, way of cutting, outline px, opening px) of every sign on the upper face but the discs."""
    return [('border', 'border', *_kept_in(FLAT_PX[1], BOX_W, LEDGE_MM[0], FRAME_PX, FRAME_INSIDE_PX)), ('cartouche', 'cartouche', _curve(RING_PX), _curve(RING_INSIDE_PX)),
            ('tie', 'tie', _curve(TIE_PX), None), ('scarab body', 'scarab', _curve(BEETLE_BODY_PX), None),
            ('scarab head', 'head', _curve(BEETLE_HEAD_PX), None), *((name, 'leg', _curve(q), None) for name, q in LEGS_PX.items()),
            ('water', 'water', WATER_PX, None), ('arm', 'arm', _curve(ARM_PX), None), ('gate', 'gate', _curve(GATE_PX), None),
            ('jar', 'jar', _curve(JAR_PX), None), ('dash', 'dash', _curve(DASH_PX), None),
            *((name, 'tick' if name.startswith('tick') else 'stroke', _stroke(*q), None) for name, q in STROKES_PX.items())]


def _front_cuts() -> list:
    return [('border', 'front border', *_kept_in(FLAT_PX[2], BOX_H, LEDGE_MM[1], FRONT_FRAME_PX, FRONT_FRAME_INSIDE_PX)), ('crocodile', 'crocodile', _curve(CROCODILE_PX), None)]


def upper_trace() -> list[rectify.Sign]:
    """Every sign of the upper face as the photo shows it, to measure the built face against."""
    mm = _Face(FLAT_PX[1], BOX_W).mm
    return [rectify.Sign(name, (mm(q),), openings=() if inside is None else (mm(inside),)) for name, _, q, inside in _upper_cuts()] \
        + [rectify.Sign(f'disc{k}', (mm(_oval(*place)),)) for k, (place, _) in enumerate(DISCS_PX)]


def front_trace() -> list[rectify.Sign]:
    """The signs of the front face, likewise."""
    mm = _Face(FLAT_PX[2], BOX_H).mm
    return [rectify.Sign(name, (mm(q),), openings=() if inside is None else (mm(inside),)) for name, _, q, inside in _front_cuts()]


class _Face:
    """The depth map of one face: mm under it, negative where nothing is cut."""
    OUT = -0.12

    def __init__(self, high_px: int, high_mm: float):
        self.high_px, self.high_mm = high_px, high_mm
        self.s = np.arange(BOX_X[0], BOX_X[1] + CELL_MM, CELL_MM)
        self.v = np.arange(-high_mm / 2, high_mm / 2 + CELL_MM, CELL_MM)
        self.deep = np.full((len(self.s), len(self.v)), self.OUT)
        self.hand = np.random.default_rng(SEED)

    def mm(self, px) -> np.ndarray:
        return _flat_mm(px, self.high_px, self.high_mm)

    def window(self, outline, room: float = 0.3) -> tuple:
        lo, hi = outline.min(0) - room, outline.max(0) + room
        i = slice(*np.searchsorted(self.s, (lo[0], hi[0]))), slice(*np.searchsorted(self.v, (lo[1], hi[1])))
        return i, np.meshgrid(self.s[i[0]], self.v[i[1]], indexing='ij')

    def _inside(self, outline_px, grid) -> np.ndarray:
        """mm from the outline, positive inside."""
        return -relief._signed(self.mm(outline_px), *grid)

    def hollow(self, way: str, outline_px, inside_px=None) -> tuple:
        """(window, depth there) of one cut."""
        deep, reach = CUTS[way]
        deep *= self.hand.uniform(0.94, 1.06)                          # no two cuts of a hand are equally deep
        i, grid = self.window(self.mm(outline_px))
        t = self._inside(outline_px, grid)
        if inside_px is not None:
            t = np.minimum(t, -self._inside(inside_px, grid))
        u = np.clip(t / reach, None, 1.0)
        return i, np.maximum(np.where(u > 0, deep * (1 - (1 - np.clip(u, 0, 1)) ** 2.2), 2.2 * deep * u), self.OUT)

    def add(self, i, depth) -> None:
        self.deep[i] = np.maximum(self.deep[i], depth)

    def line(self, i, line_px, width_px: float, power: float = 2.0) -> np.ndarray:
        """1 on the line, 0 from half its width on, in the window i."""
        q = self.mm(_curve(line_px, closed=False))
        grid = np.meshgrid(self.s[i[0]], self.v[i[1]], indexing='ij')
        p = np.stack(grid, -1)
        d = np.full(p.shape[:2], np.inf)
        for a, b in zip(q, q[1:]):
            way = b - a
            u = np.clip((p - a) @ way / max(way @ way, 1e-12), 0, 1)
            d = np.minimum(d, np.linalg.norm(p - a - u[..., None] * way, axis=-1))
        half = width_px / 2 / FLAT_PX[0] * (BOX_X[1] - BOX_X[0])
        return np.clip(1 - (d / half) ** power, 0, 1) ** 1.8

    def graver(self) -> None:
        """The floors as a round-nosed graver leaves them: no crack between two cuts finer than its nose."""
        cut = -_no_crevice(-np.clip(self.deep, 0, None), (CELL_MM, CELL_MM), GRAVER_MM)
        soft = ndimage.gaussian_filter(cut, 1.2)                         # the nose slides, it does not hop from cell to cell
        filled = np.clip((np.clip(self.deep, 0, None) - cut) / 0.01, 0, 1)
        self.deep = np.minimum(self.deep, cut + filled * (soft - cut))
        drawn = ndimage.gaussian_filter(np.clip(self.deep, 0, None), DRAWN_MM / CELL_MM)
        k = np.clip(self.deep / 0.12, 0, 1)                              # the lips, and so the outlines, stay as traced
        self.deep += k * k * (3 - 2 * k) * (drawn - self.deep)

    def unevenness(self, over_mm: float, by_mm: float) -> np.ndarray:
        """What a hand leaves on the floors: soft waves of about `over_mm`."""
        n = ndimage.gaussian_filter(self.hand.standard_normal(self.deep.shape), over_mm / CELL_MM / 2)
        return by_mm * n / n.std()


def _round(t: np.ndarray, reach: float) -> np.ndarray:
    """0 at a cut's lip to 1 at `reach` mm in: the floor is hollow all the way across, and no steeper at the lip."""
    return 1 - (1 - np.clip(t / reach, 0, 1)) ** 2


def _upper_face() -> _Face:
    f = _Face(FLAT_PX[1], BOX_W)
    for name, way, outline, inside in _upper_cuts():
        i, d = f.hollow(way, outline, inside)
        cut = np.clip(d / 0.3, 0, 1)
        if name == 'scarab body':
            for line in BEETLE_LINES_PX:
                d += cut * (0.15 * f.line(i, line, 26))
            d -= cut * 0.07
        elif name == 'scarab head':
            for line in HEAD_LINES_PX:
                d += cut * (0.15 * f.line(i, line, 24))
            d -= cut * 0.06
            d = np.where((d > 0) & (f.deep[i] > 0), 0.05 * np.logaddexp(d / 0.05, f.deep[i] / 0.05), d)     # worn round where it meets the body
        elif name == 'neck':
            d = np.where((d > 0) & (f.deep[i] > 0), 0.05 * np.logaddexp(d / 0.05, f.deep[i] / 0.05), d)
        f.add(i, d)
    i, d = f.hollow('tie', _curve(TIE_JOIN_PX))
    f.deep[i] = np.where((d > 0) & (f.deep[i] > 0), 0.05 * np.logaddexp(d / 0.05, f.deep[i] / 0.05), np.maximum(d, f.deep[i]))
    within, step = np.clip(d / 0.4, 0, 1), f.s[1] - f.s[0]                                       # one floor, no seam left standing in it
    f.deep[i] += within * (ndimage.gaussian_filter(np.maximum(f.deep[i], 0), 0.13 / step) - f.deep[i])
    s, v = np.meshgrid(f.s, f.v, indexing='ij')
    hand = np.random.default_rng(SEED + 5)
    for _ in range(TIE_KNOTS[0]):
        x, y, size, high = hand.uniform(*TIE_KNOTS[1]), hand.uniform(*TIE_KNOTS[2]), hand.uniform(20, 34), hand.uniform(0.006, 0.02)
        (cx, cy), (ex, _) = f.mm([(x, y), (x + size, y)])
        f.deep -= np.clip(f.deep / 0.3, 0, 1) * high * np.exp(-((s - cx) ** 2 + (v - cy) ** 2) / (ex - cx) ** 2)
    f.deep += np.clip(f.deep / 0.25, 0, 1) * np.clip(f.unevenness(*HAND_MM), -0.015, 0.015)
    for (x, y, rx, ry), deep in DISCS_PX:
        outline = _oval(x, y, rx, ry)
        i, (s, v) = f.window(f.mm(outline))
        (cx, cy), (ex, _), (_, ey) = f.mm([(x, y), (x + rx, y), (x, y - ry)])
        r2 = ((s - cx) / (ex - cx)) ** 2 + ((v - cy) / (ey - cy)) ** 2
        f.add(i, np.maximum(deep * (1 - r2 ** 1.25), f.OUT))            # a dish, deepest in its middle
    f.graver()
    return f


def _front_face() -> _Face:
    f = _Face(FLAT_PX[2], BOX_H)
    for name, way, outline, inside in _front_cuts():
        i, d = f.hollow(way, outline, inside)
        if name == 'crocodile':
            d = np.where(d > 0, d * (0.55 + 0.45 * _round(f._inside(outline, np.meshgrid(f.s[i[0]], f.v[i[1]], indexing='ij')), 1.5)), d)
            for x, y, rx, ry, deeper in CROCODILE_SWELLS_PX:           # a sealing shows them standing out of the body
                s, v = np.meshgrid(f.s[i[0]], f.v[i[1]], indexing='ij')
                (cx, cy), (ex, _), (_, ey) = f.mm([(x, y), (x + rx, y), (x, y - ry)])
                d += np.clip(d / 0.3, 0, 1) * deeper * np.clip(1 - ((s - cx) / (ex - cx)) ** 2 - ((v - cy) / (ey - cy)) ** 2, 0, 1)
            cut = np.clip(d / 0.3, 0, 1)
            lifted = np.zeros_like(d)
            for line, width, high in CROCODILE_RIDGES_PX:
                lifted = np.maximum(lifted, high * f.line(i, line, width))
            for x in CROCODILE_SCALES_PX:
                top = np.interp(x, (300, 420, 600, 1090), (548, 515, 503, 484))
                low = np.interp(x, (340, 480, 1060), (590, 594, 592))
                x, lean = x + f.hand.uniform(-13, 13), f.hand.uniform(-26, 16)
                top, low = top + f.hand.uniform(0, 22), low - f.hand.uniform(0, 42)
                strong = np.interp(x, (340, 560, 1060), (0.05, 0.09, 0.16)) * f.hand.uniform(0.45, 1.15)      # worn away towards the tip
                lifted = np.maximum(lifted, strong * f.line(i, [(x, top), (x + 0.3 * lean, (top + low) / 2), (x + lean, low)], f.hand.uniform(26, 46)))
            for name_, leg in CROCODILE_LEGS_PX.items():               # the legs are cut deeper, into the ridges' feet
                j, e = f.hollow('croc leg', _curve(leg))
                own = np.full_like(f.deep, f.OUT)
                own[j] = e
                d = np.where(d > 0, 0.05 * np.logaddexp(d / 0.05, own[i] / 0.05), d)      # they run into the body's hollow
            x, y, rx, ry = CROCODILE_CHEEK_PX
            s, v = np.meshgrid(f.s[i[0]], f.v[i[1]], indexing='ij')
            (cx, cy), (ex, _), (_, ey) = f.mm([(x, y), (x + rx, y), (x, y - ry)])
            lifted = np.maximum(lifted, 0.17 * np.exp(-((s - cx) / (ex - cx)) ** 2 - ((v - cy) / (ey - cy)) ** 2))
            d = d - cut * lifted
        f.add(i, d)
    f.deep += np.clip(f.deep / 0.25, 0, 1) * np.clip(f.unevenness(*HAND_MM), -0.015, 0.015)
    f.graver()
    return f


def _between(low: np.ndarray, high: float, f: _Face) -> m3d.Manifold:
    """The closed block over the face's chart from the height picture `low` up to `high`, both mm over the face."""
    n, m = low.shape
    s, v = np.meshgrid(f.s, f.v, indexing='ij')
    points = np.concatenate([np.stack([s, v, low], -1).reshape(-1, 3), np.stack([s, v, np.full_like(low, high)], -1).reshape(-1, 3)])
    k = np.arange(n * m).reshape(n, m)
    a, b, c, d = k[:-1, :-1].ravel(), k[1:, :-1].ravel(), k[1:, 1:].ravel(), k[:-1, 1:].ravel()
    floor = np.concatenate([np.stack([a, c, b], 1), np.stack([a, d, c], 1)])
    rim = np.concatenate([k[:, 0], k[-1, 1:], k[-2::-1, -1], k[0, -2:0:-1]])
    nxt, up = np.roll(rim, -1), n * m
    walls = np.concatenate([np.stack([rim, nxt, nxt + up], 1), np.stack([rim, nxt + up, rim + up], 1)])
    out = m3d.Manifold(m3d.Mesh64(points, np.concatenate([floor, floor[:, ::-1] + up, walls]).astype(np.uint64)))
    if out.status() != m3d.Error.NoError:
        raise ValueError(f'the depth map is no closed body: {out.status()}')
    return out


def _engraved(solid: m3d.Manifold, f: _Face, face_z: float, patina: str) -> tuple[m3d.Manifold, list]:
    """`solid` with the depth map cut into its upper face, and the skin of the cuts as (patina, body)."""
    tool = _between(-f.deep, 0.4, f).simplify(0.0008).translate((0, 0, face_z))
    under = _between(-f.deep - 0.05, 0.4, f).simplify(0.0008).trim_by_plane((0, 0, -1), LIP_MM).translate((0, 0, face_z))
    return solid - tool, [(patina, under)]


# ---------------------------------------------------------------- the bezel

def _cylinder_x(x0: float, x1: float, z: float, d: float) -> m3d.Manifold:
    return (m3d.Manifold.cylinder(x1 - x0, d / 2, d / 2, 64).rotate((0, 90, 0)).translate((x0, 0, z)))


def _box(x0, x1, y_half, z0, z1) -> m3d.Manifold:
    return m3d.Manifold.cube((x1 - x0, 2 * y_half, z1 - z0)).translate((x0, -y_half, z0))


def _rounded_box(r: float = 0.68) -> m3d.Manifold:
    """The bezel about its pivot axis, lying flat: worn round along its edges and at its eight corners."""
    return _rounded(BOX_X, (-BOX_W / 2, BOX_W / 2), (-BOX_H / 2, BOX_H / 2), r)


def _rounded(x: tuple, y: tuple, z: tuple, r: float) -> m3d.Manifold:
    """A block with every edge and corner rolled over at r (the hollow too: investment breaks away at a sharp corner)."""
    ball = m3d.Manifold.sphere(r, 80)
    return m3d.Manifold.batch_hull([ball.translate((x[i] + (r, -r)[i], y[j] + (r, -r)[j], z[k] + (r, -r)[k]))
                                    for i in (0, 1) for j in (0, 1) for k in (0, 1)])


def bezel(light: bool) -> tuple[trimesh.Trimesh, dict]:
    """The engraved box about the pivot (z = 0), and its patinated skins."""
    solid = _rounded_box()
    solid, skins = _engraved(solid, _upper_face(), BOX_H / 2, 'old_gold')
    solid, front = _engraved(solid.rotate((-90, 0, 0)), _front_face(), BOX_W / 2, 'antiqued')
    solid = solid.rotate((90, 0, 0))
    skins += [(name, m.rotate((90, 0, 0))) for name, m in front]
    # standard: 2.5 mm under every face; light: 1 mm of gold stays behind the deepest cut (a disc, 0.75 mm; the crocodile's legs, 0.65)
    side, front_wall, roof, floor, end = (1.2, 1.65, 1.75, 1.0, 1.7) if light else (2.5, 2.5, 2.5, 2.5, 3.4)
    low = -BOX_H / 2 + floor
    solid -= _rounded((BOX_X[0] + end, BOX_X[1] - end), (-BOX_W / 2 + front_wall, BOX_W / 2 - side), (low, BOX_H / 2 - roof), 0.6)
    for x0 in (BOX_X[0] - 0.1, BOX_X[1] - end - 0.1):
        solid -= _cylinder_x(x0, x0 + end + 0.2, 0, BOX_HOLE_MM)
    return solid, skins


# ---------------------------------------------------------------- the shank

SHANK_STEP_MM, SHANK_AROUND = 0.034, 240        # fine enough that no facet across a wire turn passes the printer bar


def _wire_height(u: np.ndarray) -> np.ndarray:
    """mm a round wire stands over the core, u = -1..1 across one turn."""
    return WIRE_DEEP_MM * np.sqrt(np.clip(1 - (u * WIRE_PITCH_MM / WIRE_WIDE_MM) ** 2, 0, None))


class _Shank:
    """The hoop as a row of oval sections, each through an inner and an outer point of the photo's outline."""

    def __init__(self):
        q = np.asarray(SHANK_PX, float)
        inner, outer = q[:, :2], q[:, 2:]
        mid = xz((inner + outer) / 2)
        turn = np.array([[np.cos(_R), -np.sin(_R)], [np.sin(_R), np.cos(_R)]])
        chord = ((inner - outer) * (1, -1) / 2) @ turn.T / PX_PER_MM            # a round bar shows its true thickness
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(mid, axis=0), axis=1))]
        self.arc = np.linspace(0, s[-1], int(s[-1] / SHANK_STEP_MM))
        f = PchipInterpolator(s, np.hstack([mid, chord]))(self.arc)
        even = np.zeros_like(f)
        for _ in range(3):                                                       # the bare foot is one even swell, and no smaller for it
            even += ndimage.gaussian_filter1d(f - even, 2.4 / SHANK_STEP_MM, axis=0, mode='nearest')
        f = ndimage.gaussian_filter1d(f, 0.5 / SHANK_STEP_MM, axis=0, mode='nearest')
        on_foot = np.clip((np.minimum(self.arc - s[WRAPPED_TO], s[WRAPPED_FROM] - self.arc) + 5.0) / 3.5, 0, 1)[:, None]
        f += on_foot * on_foot * (3 - 2 * on_foot) * (even - f)
        self.mid, self.chord = f[:, :2], f[:, 2:]
        self.wire = self.ease = None
        way = np.gradient(self.mid, axis=0)
        way /= np.linalg.norm(way, axis=1)[:, None]
        across = np.abs(self.chord[:, 0] * way[:, 1] - self.chord[:, 1] * way[:, 0])
        self.half = np.linalg.norm(self.chord, axis=1)
        self.deep = across                                                       # as deep as it is thick, square to its line
        self.left, self.right = (int(np.argmin(np.abs(self.arc - s[k]))) for k in (WRAPPED_TO, WRAPPED_FROM))

    def turns(self, a) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Per station and angle: mm along the winding from its lower end, how much of the wire is there, mm of bare foot past the end."""
        hand = np.random.default_rng(SEED)
        out, there = np.full((len(self.arc), len(a)), -np.inf), np.zeros((len(self.arc), len(a)))
        self.lies = []                                                            # per arm: mm up the winding of every point, as a turn lies
        bare = np.full(out.shape, np.inf)
        for up, turns, last in ((self.arc[self.left] - self.arc, WRAP_TURNS[0], 0), (self.arc - self.arc[self.right], WRAP_TURNS[1], 1)):
            up = up * turns * WIRE_PITCH_MM / up.max()
            uneven = ndimage.gaussian_filter1d(hand.standard_normal(len(up)), 0.9 / SHANK_STEP_MM)
            wave = sum(0.05 * np.sin(k * a + p) for k, p in ((1, hand.uniform(0, 6)), (2, hand.uniform(0, 6))))
            near = -np.sin(a + np.radians(LAST_DIP_TURN_DEG[last]))
            near = (near + np.sqrt(near * near + 0.06)) / 2                        # the far side's turns are not squeezed for it
            dips, last_dips = WRAP_DIPS_MM * np.clip(1 - up / 14, 0, 1), LAST_DIP_MM[last] * np.clip(1 - np.clip(up, 0, None) / LAST_DIP_OVER_MM, 0, 1) ** 1.5
            calm = up[:, None] + wave + dips[:, None] * -np.sin(a)[None] + last_dips[:, None] * near[None]
            self.lies.append(calm)
            level = calm + 0.07 * (uneven / uneven.std())[:, None]                 # the hand's unevenness is the wire's alone
            w = level - WIRE_PITCH_MM * a[None] / (2 * np.pi)
            tail = np.clip(a / np.radians(70), 0, 1)
            tail = np.where(w < WIRE_PITCH_MM, tail * tail * (3 - 2 * tail), 1)  # the cut end is burnished down into the foot
            out, there = np.maximum(out, w), np.maximum(there, np.where(w > 0, tail, 0))
            bare = np.minimum(bare, np.clip(-calm, 0, None))
        return out, there, bare

    def rings(self, off: float = 0.0, wound: bool = True) -> np.ndarray:
        """(stations, around, 3) points of the skin, `off` mm under it."""
        a = np.linspace(0, 2 * np.pi, SHANK_AROUND, endpoint=False)               # from the far side of the ring round over the finger's
        return self._skin((self._wire(a) if wound else -off) - self._ease(a), a)

    def _ease(self, a: np.ndarray) -> np.ndarray:
        """mm the foot gives way to the finger, per station and angle; the light shank's hollow goes down with it."""
        if self.ease is None:
            line = self._skin(self._wire(a), a)[:, 0]
            over = np.hypot(line[:, 0], line[:, 2]) - BORE_MM / 2                      # mm the finger line lies outside the bore
            at = np.linspace(self.arc[self.left] + 1.5, self.arc[self.right] - 1.5, 80)
            was, step = np.interp(at, self.arc, ndimage.gaussian_filter1d(over, 0.3 / SHANK_STEP_MM)), at[1] - at[0]
            calm = np.diff(np.eye(len(at)), 3, axis=0) * EASE_CALM / step ** 2.5
            least = np.full(len(at), EASE_CLEAR_MM)
            least[[0, 1, 2, -3, -2, -1]] = was[[0, 1, 2, -3, -2, -1]] - 1e-6        # both ends run on as they lie
            most = np.where(least == EASE_CLEAR_MM, np.inf, least + 2e-6)
            line = lsq_linear(np.vstack([calm, np.eye(len(at)) * step ** 0.5]), np.r_[np.zeros(len(calm)), was * step ** 0.5], (least, most)).x
            self.ease = ndimage.gaussian_filter1d(np.interp(self.arc, at, line - was, 0, 0), 0.25 / SHANK_STEP_MM)
        return self.ease[:, None] * np.cos(np.pi / 2 * np.clip(np.angle(np.exp(1j * a)) / np.radians(EASE_ROUND_DEG), -1, 1))[None] ** 2

    def _wire(self, a: np.ndarray) -> np.ndarray:
        """mm the wound arms stand over the plain bar, per station and angle; the bare foot too."""
        if self.wire is None:
            lift = np.zeros((len(self.arc), len(a)))
            w, there, bare = self.turns(a)
            u = np.where(w > 0, 2 * np.mod(w, WIRE_PITCH_MM) / WIRE_PITCH_MM - 1, -1)
            core = 0.02 - WIRE_DEEP_MM
            lift += np.where(w > 0, core + there * _wire_height(u) * self._worn(w, a), np.maximum(core, -0.22))
            lift += 0.25 * (1 - np.exp(-(bare / DIPS_IN_MM) ** 2))                              # the foot goes in under the last turn without a kink; its crease runs on in under it
            e = np.angle(np.exp(1j * (a - np.radians(CREASE_AT_DEG))))
            lift -= CREASE_MM * (1 - np.exp(-(bare / CREASE_RUNS_IN_MM) ** 2)) * np.exp(-(e / 0.34) ** 2)[None]
            for up, proud in zip((self.arc[self.left] - self.arc, self.arc - self.arc[self.right]), LAST_PROUD_MM):
                lift += np.where(w > 0, proud * there, 0) * (np.clip(1 - np.abs(up) / LAST_PROUD_OVER_MM, 0, 1) ** 2 * (3 - 2 * np.clip(1 - np.abs(up) / LAST_PROUD_OVER_MM, 0, 1)))[:, None] * np.clip(-np.cos(a), 0, 1)[None] ** 1.5
            end = np.minimum(self.arc, self.arc[-1] - self.arc)[:, None]              # under each knob the last turn is round
            v = np.clip(2 * end / WIRE_PITCH_MM - 1, -1, 1)
            last = core + _wire_height(v)
            lift = np.where(end < WIRE_PITCH_MM / 2, last, np.maximum(lift, last))
            around = 2 * np.pi * float(self.half.mean()) / SHANK_AROUND
            pad = SHANK_AROUND // 8
            wide = np.pad(lift, ((0, 0), (pad, pad)), 'wrap')
            lift, more = (_no_crevice(wide, (SHANK_STEP_MM, around), r)[:, pad:-pad] for r in (VALLEY_BALL_MM, LAST_BALL_MM))
            up = np.maximum(self.arc[self.left] - self.arc, self.arc - self.arc[self.right])
            lift += (more - lift) * (np.clip(1.5 - np.clip(up, 0, None) / LAST_BALL_OVER_MM * 1.5, 0, 1)[:, None] * np.clip(np.cos(a) + 0.6, 0, 1)[None])
            self.wire = self._along(lift)
        return self.wire

    def _along(self, lift: np.ndarray) -> np.ndarray:
        """The grid's own steps smoothed out along each turn as it lies, slanting or level: no teeth, and no groove smeared shut."""
        out, half = ndimage.gaussian_filter1d(lift, 6, axis=1, mode='wrap'), len(self.arc) // 2
        for arm, calm in zip((slice(None, half), slice(half, None)), self.lies):
            up, here = calm[arm], lift[arm]
            if up[0, 0] > up[-1, 0]:
                up, here = up[::-1], here[::-1]
            at = np.arange(up.min(), up.max(), SHANK_STEP_MM / 2)
            flat = np.stack([np.interp(at, u, h) for u, h in zip(up.T, here.T)], 1)
            flat = ndimage.gaussian_filter1d(flat, 6, axis=1, mode='wrap')
            back = np.stack([np.interp(u, at, h) for u, h in zip(up.T, flat.T)], 1)
            k = np.clip((up + 2.0) / 1.5, 0, 1)                                   # on the bare foot both ways are the same
            back = k * back + (1 - k) * (out[arm] if calm[arm][0, 0] < calm[arm][-1, 0] else out[arm][::-1])
            out[arm] = back if calm[arm][0, 0] < calm[arm][-1, 0] else back[::-1]
        return out

    def _worn(self, w: np.ndarray, a: np.ndarray) -> np.ndarray:
        """How high the wire stands, 1 on the average: soft hills and flats along the wire, others on the next turn."""
        hills = ndimage.gaussian_filter1d(np.random.default_rng(SEED + 1).standard_normal(4000), 5)          # 32 to a turn
        hills = np.clip(hills / hills.std() * 0.5, -1, 1)
        along = (np.floor(np.where(w > 0, w, 0) / WIRE_PITCH_MM) + a[None] / (2 * np.pi)) * 32
        along = along + np.where(np.arange(len(self.arc)) > len(self.arc) / 2, 2000, 0)[:, None]             # the two arms differ
        return 1 + WIRE_WORN * np.interp(along, np.arange(4000), hills)

    def cushion(self, side: int, over: float = 0.0) -> m3d.Manifold:
        """A low swelling of the arm's end under the knob: it fills the crack that closes to nothing round the knob's foot. `over` mm fuller, its patina."""
        a = np.linspace(0, 2 * np.pi, SHANK_AROUND, endpoint=False)
        k, on = (0, self.mid[0] - self.mid[20]) if side < 0 else (-1, self.mid[-1] - self.mid[-21])
        on = on / np.linalg.norm(on)
        c = WIRE_DEEP_MM - 0.02
        steps = [(-0.5, c - 0.12), (0.0, c - 0.12), (0.10, c - 0.08), (0.18, c), (0.25, c + 0.11), (0.30, c + 0.27), (0.34, c + 0.52)]       # mm past the end, mm in from the skin
        rows = [self._skin(np.full((len(self.arc), len(a)), over - inset), a)[k] + np.array([on[0], 0, on[1]]) * (t + over) for t, inset in steps]
        return loft(np.stack(rows if side > 0 else rows[::-1]))

    def beyond(self, side: int, far: float = 6.0, near: float = -0.3) -> m3d.Manifold:
        """The room straight over the arm's end, 0.45 mm in from its skin."""
        a = np.linspace(0, 2 * np.pi, SHANK_AROUND, endpoint=False)
        k, on = (0, self.mid[0] - self.mid[20]) if side < 0 else (-1, self.mid[-1] - self.mid[-21])
        ring, on = self._skin(np.full((len(self.arc), len(a)), -0.45), a)[k], on / np.linalg.norm(on)
        rows = [ring + np.array([on[0], 0, on[1]]) * t for t in (near, far)]
        return loft(np.stack(rows if side > 0 else rows[::-1]))

    def valleys(self) -> list[np.ndarray]:
        """The core of both wrappings, a little under the crowns wherever they stand: it shows only between two turns, and ends in the last one."""
        a = np.linspace(0, 2 * np.pi, SHANK_AROUND, endpoint=False)
        w, there, _ = self.turns(a)
        turn = int(round(WIRE_PITCH_MM / SHANK_STEP_MM)) + 2
        crown = ndimage.gaussian_filter1d(ndimage.maximum_filter1d(self._wire(a), turn, axis=0, mode='nearest'), 4, axis=0, mode='nearest')
        lift = crown - DARK_UNDER_MM - 0.5 * np.where(w > 0, np.clip((1 - there) * 3, 0, 1), 1)
        skin = self._skin(lift, a)
        return [skin[12:self.left + 60], skin[self.right - 60:-12]]

    def _skin(self, lift: np.ndarray, a: np.ndarray) -> np.ndarray:
        unit = self.chord / self.half[:, None]
        half, deep = self.half[:, None] + lift, self.deep[:, None] + lift
        c, s = half * np.cos(a), deep * np.sin(a)
        return np.stack([self.mid[:, :1] + unit[:, :1] * c, s, self.mid[:, 1:] + unit[:, 1:] * c], -1)


@lru_cache(maxsize=1)
def _bar() -> _Shank:
    return _Shank()


def _worn_smooth(solid: m3d.Manifold, soft: float, pitch: float = 0.04) -> m3d.Manifold:
    """`solid` as wear leaves it: every edge and crease within `soft` mm rolled over, flat faces where they were."""
    lo, hi = np.reshape(solid.bounding_box(), (2, 3)) + [[-4 * soft], [4 * soft]]
    x, y, z = (np.arange(a, b, pitch) for a, b in zip(lo, hi))
    full = np.zeros((len(x), len(y), len(z)), np.float32)
    at = np.stack(np.meshgrid(x, y, indexing='ij'), -1).reshape(-1, 2)
    for k, h in enumerate(z):
        section = solid.slice(float(h))
        if not section.is_empty():
            whole = shapely.unary_union([shapely.Polygon(q) for q in section.to_polygons()])
            shapely.prepare(whole)
            full[:, :, k] = shapely.contains_xy(whole, at).reshape(len(x), len(y))
    v, f, _, _ = measure.marching_cubes(ndimage.gaussian_filter(full, soft / pitch), 0.5, spacing=(pitch,) * 3)
    out = m3d.Manifold(m3d.Mesh((v + [x[0], y[0], z[0]]).astype(np.float32), f[:, ::-1].astype(np.uint32)))
    return (out if out.volume() > 0 else m3d.Manifold(m3d.Mesh((v + [x[0], y[0], z[0]]).astype(np.float32), f.astype(np.uint32)))).simplify(0.0006)


def _under_chin(side: int, face: float) -> m3d.Manifold:
    """The room in front of the knob's face: flush with it round the pin and above, falling away from the bezel further down."""
    yz = SimpleNamespace(s=np.arange(-6, 6.01, 0.05), v=np.arange(6, 22.01, 0.05))
    y, z = np.meshgrid(yz.s, yz.v, indexing='ij')
    into = FACE_FALLS[0] * np.clip(PIVOT_Z - FACE_FLAT_MM - z, 0, None) ** 2
    into += FACE_FALLS[1] * np.clip((np.abs(y) - FACE_FLAT_MM) / 1.3, 0, None) ** 1.5 * (np.clip(PIVOT_Z + 0.7 - z, 0, None) / 1.9) ** 1.6
    return _between(-np.clip(into, 0, 5), 3.0, yz).transform([[0, 0, -side, face], [1, 0, 0, 0], [0, 1, 0, 0]])


@lru_cache(maxsize=4)
def _knob(side: int) -> m3d.Manifold:
    """A knob end: the arm bent over towards the bezel, domed on top, faced flat beside it."""
    bar, q = _bar(), np.asarray(KNOB_PX if side < 0 else KNOB_RIGHT_PX, float)
    y, outer, middle, deep = q.T
    z, x0, xm = xz(np.stack([outer, y], 1))[:, 1], xz(np.stack([outer, y], 1))[:, 0], xz(np.stack([middle, y], 1))[:, 0]
    at = np.linspace(0, 1, 90)
    k = np.linspace(0, 1, len(z))
    z, x0, xm, deep = (PchipInterpolator(k, w)(at) for w in (z, x0, xm, deep / PX_PER_MM))
    a = np.linspace(0, 2 * np.pi, 160, endpoint=False)
    rings = np.stack([xm[:, None] + (x0 - xm)[:, None] * np.cos(a), deep[:, None] * np.sin(a), np.repeat(z[:, None], len(a), 1)], -1)
    face = BOX_X[0] - KNOB_PLAY_MM if side < 0 else BOX_X[1] + KNOB_PLAY_MM
    dome = loft(rings)
    # its foot closes on the arm's end in one convex swell; any wider or lower it would come through the wire
    foot = m3d.Manifold.batch_hull([dome.trim_by_plane((0, 0, -1), -FOOT_Z_MM), bar.beyond(side, 0.15, -0.9)])
    return _worn_smooth(((dome + foot) ^ _box(*((-40, face) if side < 0 else (face, 40)), 20, -40, 40)) - _under_chin(side, face), FACE_ROUND_MM)


def _way_out(bar: _Shank, side: int, tube_end: int) -> m3d.Manifold:
    """The hole for the bush in the knob's face, on the pin's axis, and from it the way down into the hollow arm."""
    face = BOX_X[0] - KNOB_PLAY_MM if side < 0 else BOX_X[1] + KNOB_PLAY_MM
    deep = face + side * (KNOB_BUSH_MM + 0.2)
    top, (x, z) = bar.mid[0 if side < 0 else -1], bar.mid[tube_end]
    stops = [(face + side * 1.35, PIVOT_Z - 0.65), (top[0] - side * KNEE_IN_MM[side > 0], top[1] - 0.05), (x, z)]       # low enough to leave the pin its outer seat
    wide, long = ARM_WAY_MM[side > 0]
    ball = m3d.Manifold.sphere(0.5, 64).scale((wide, long, wide))
    balls = [ball.translate((float(a), 0, float(b))) for a, b in stops]
    return m3d.Manifold.batch_hull(balls[:2]) + m3d.Manifold.batch_hull(balls[1:]) + _cylinder_x(min(face - side, deep), max(face - side, deep), PIVOT_Z, KNOB_HOLE_MM)


def _foot_hole(d: float) -> m3d.Manifold:
    """The bore from the finger into the hollow foot, square to its skin."""
    hole = m3d.Manifold.cylinder(4.0, d / 2, d / 2, 96).translate((0, 0, -BORE_MM / 2 - 3.5))
    return hole.rotate((0, FOOT_HOLE_AT_DEG, 0))


def foot_disc() -> m3d.Manifold:
    """The disc that closes it, its upper side filed to the foot's own skin."""
    disc = (loft(_bar().rings()) ^ _foot_hole(FOOT_HOLE_MM - 0.01)).rotate((0, -FOOT_HOLE_AT_DEG, 0))
    return disc.trim_by_plane((0, 0, 1), disc.bounding_box()[5] - FOOT_DISC_MM).rotate((0, FOOT_HOLE_AT_DEG, 0))


def shank(light: bool) -> tuple[m3d.Manifold, m3d.Manifold]:
    """The hoop, and the skin of its wire's valleys (for the patina)."""
    bar = _bar()
    metal = loft(bar.rings())
    for side in (-1, 1):
        metal += _knob(side) + bar.cushion(side)
    # the bezel turns: nothing of the shank stands inside its swing
    swing = float(np.hypot(BOX_W, BOX_H)) / 2 + 0.35
    metal -= _cylinder_x(BOX_X[0] - KNOB_PLAY_MM, BOX_X[1] + KNOB_PLAY_MM, PIVOT_Z, 2 * swing)
    # the finger hole, cut last
    metal -= m3d.Manifold.cylinder(30, BORE_MM / 2, BORE_MM / 2, 256).translate((0, 0, -15)).rotate((90, 0, 0))
    # pivot pins go in from outside: a through hole in each knob
    left_face, right_face = BOX_X[0] - KNOB_PLAY_MM, BOX_X[1] + KNOB_PLAY_MM
    metal -= _cylinder_x(left_face - 7, left_face + 0.1, PIVOT_Z, PIN_BORE_MM)
    metal -= _cylinder_x(right_face - 0.1, right_face + 7, PIVOT_Z, PIN_BORE_MM)
    if light:
        ends = int(2.6 / SHANK_STEP_MM)
        metal -= loft(bar.rings(SHELL_MM, wound=False)[ends:-ends])                # 0.8 mm or more stays under the wire's valleys
        metal -= _way_out(bar, -1, ends + 20) + _way_out(bar, 1, -ends - 20)
        metal -= _foot_hole(FOOT_HOLE_MM)
    wrapped = loft(bar.valleys()[0]) + loft(bar.valleys()[1])
    knobs = _knob(-1) + _knob(1)
    return metal, wrapped + bar.cushion(-1, 0.02) + bar.cushion(1, 0.02) - knobs


# ---------------------------------------------------------------- the piece

def bushes() -> tuple:
    """(name, how it is fixed) of the two in the bezel."""
    return tuple((f'bezel bush {side}, 18k yellow tube {BOX_HOLE_MM:g} x {PIN_BORE_MM:g} x {BUSH_MM + BUSH_FLOOR_MM:g} mm, inner end closed by a {BUSH_FLOOR_MM:g} mm floor with a {BUSH_VENT_MM:g} mm vent', 'lasered') for side in ('left', 'right'))


def pins(light: bool) -> tuple:
    """Bought parts: two pins of hard gold wire, each through its knob into the bush that closes the bezel's hole; the washers
    between knob and bezel; for the hollow shank a bush in each knob."""
    out = []
    left, right = (float(xz((p[5][1], p[5][0]))[0]) for p in (KNOB_PX, KNOB_RIGHT_PX))
    wide, thick = WASHER_MM

    def tube(x0, x1, d):
        return _cylinder_x(min(x0, x1), max(x0, x1), PIVOT_Z, d) - _cylinder_x(min(x0, x1) - 1, max(x0, x1) + 1, PIVOT_Z, PIN_BORE_MM)
    for name, side, outer, end in (('left', -1, left + 0.30, BOX_X[0]), ('right', 1, right - 0.30, BOX_X[1])):
        tip, face, gap = end - side * (BUSH_MM - PIN_PLAY_MM), end + side * KNOB_PLAY_MM, end + side * KNOB_PLAY_MM / 2
        pin = _cylinder_x(min(outer, tip), max(outer, tip), PIVOT_Z, PIN_MM)
        bush = tube(end, end - side * BUSH_MM, BOX_HOLE_MM - 0.06)
        floor = sorted((end - side * BUSH_MM, end - side * (BUSH_MM + BUSH_FLOOR_MM)))
        bush += _cylinder_x(*floor, PIVOT_Z, BOX_HOLE_MM - 0.06) - _cylinder_x(floor[0] - 1, floor[1] + 1, PIVOT_Z, BUSH_VENT_MM)
        said = [(f'pivot pin {name}, 18k yellow wire {PIN_MM:g} x {abs(outer - tip):.1f} mm', pin),
                (bushes()[side > 0][0], bush),
                (f'washer {name}, 18k yellow sheet {wide:g} x {PIN_BORE_MM:g} x {thick:g} mm', tube(gap - thick / 2, gap + thick / 2, wide))]
        if light:
            said.append((f'knob bush {name}, 18k yellow tube {KNOB_HOLE_MM:g} x {PIN_BORE_MM:g} x {KNOB_BUSH_MM:g} mm',
                         tube(face, face + side * KNOB_BUSH_MM, KNOB_HOLE_MM - 0.02) - _under_chin(side, face)))
        out += [(what, seats.manifold_to_trimesh(m)) for what, m in said]
    if light:
        out.append((FOOT_DISC, seats.manifold_to_trimesh(foot_disc())))
    return tuple(out)


def _camera() -> camera.Camera:
    return camera.Camera(_ROT, LENS_MM, LENS_MM * PX_PER_MM, MIDDLE_X_PX, float(MIDDLE_Y_PX), 1280, 1150)


def _about_pivot(deg: float) -> np.ndarray:
    return trimesh.transformations.rotation_matrix(np.radians(deg), (1, 0, 0), (0, 0, PIVOT_Z))


def _bench(light: bool) -> tuple:
    """What the bench is told: bought parts, investment and bushes, joining, the feeders."""
    wide, thick = WASHER_MM
    said = ('Two castings, shank and bezel. Bought parts, all hard 18k yellow, pins cut 0.5 mm long and filed back: ' + '; '.join(name for name, _ in pins(light)) + '.',
            f'The bezel is hollow, {"walls 1.0 to 1.75 mm" if light else "walls 2.5 mm, ends 3.4 mm"} before engraving. Its way out is one {BOX_HOLE_MM:g} mm hole in each end, on the '
            f"pin's own axis, facing each other (the rule: two of 2 mm or more). Wash and blow the investment out straight through; go on only when light "
            'passes and the weight is right.',
            f'Closing: the castings shrink, so ream each hole to its tube ({BOX_HOLE_MM:g} mm in the bezel{f", {KNOB_HOLE_MM:g} mm in the knobs" if light else ""}), then press the bush in, flush, and laser it '
            'all round from outside. In the bezel the closed end goes inward: if a weld ever fails the pin cannot slide into the box. '
            'The knob covers the bush however the bezel is turned.'
            + ('' if not light else f' The foot: press the {FOOT_HOLE_MM:g} mm gold disc in from the finger side, its top a hair proud, laser it all round, file it flush to the foot\'s own curve and polish: no seam may show or be felt. ' 'It lies left of the middle, beside the line where the finger presses. Weld it through its whole depth: the foot\'s strength there (section modulus 48.2 mm3, '
               '38.0 with the hole open) assumes a full weld.'),
            f'The gap between knob and box stays {KNOB_PLAY_MM:g} mm at the pin, for washer and bush sit there, and opens only below it; on the photo it opens from top to bottom.',
            'Join: 1. Bushes in, lasered, filed flush and cleaned; clear the bores with a 1.3 mm drill, in the bezel only down to the floor. '
            '2. Washers on the bezel, bezel between the knobs, pins in from outside to 0.3 mm under the skin. 3. Fix each pin at its OUTER end only: laser, '
            'filling the hole flush with 18k; no torch. If it must be soldered, stop-off on pin, washers and bezel: solder that runs inward freezes the bezel. '
            '4. File and polish the filled ends. 5. Turn the bezel a full round.',
            f'End play: the gap beside the bezel is {KNOB_PLAY_MM:g} mm as in the original; the {thick:g} mm washer leaves {KNOB_PLAY_MM - thick:.2f} mm a side, '
            'the play our hinge pins have (2.0 in 2.21). After polishing choose washers of 0.25 to 0.35 mm that bring it back to that.',
            'For the wearer: the bezel turns freely, it does not click or lock: only the finger keeps a face up. Take the ring off to turn it: its edges pass 15.0 mm above the foot. '
            'With the name on top the opening is 18.1 mm high, with the crocodile on top 16.5 mm, so it sits tighter.',
            f'Vent: the {BUSH_VENT_MM:g} mm hole in each bezel bush\'s floor stays open. Do not fill it: a sealed hollow can burst when heated.',
            'For a repairer: do not fill the vents in the bezel bushes; take the bezel off before any torch. Once the pins are welded the bezel comes out only by drilling the pins, from the outer side of each knob.',
            'Thin on purpose: turns of the wire about 0.5 mm across at their crowns, '
            + ('with 0.70 to 0.8 mm of metal round the hollow in both knobs, thinnest at (14.1, -1.5, 14.3) and (-14.1, 0.2, 11.5)' if light else 'on a solid core')
            + '; a 0.4 mm bar between two cuts by the right end of the name. Polish both lightly.',
            'The cuts of both engraved faces and the valleys of the wire keep a brown patina; the rest is bright. The photo does not show the other two '
            'long sides: they are plain here; ask the customer.')
    if light:
        return said + (
            f'The shank is hollow under the wire and in the foot. Three ways out: one {KNOB_HOLE_MM:g} mm hole in each knob face, on the pin axis, closed by the knob bushes in the '
            f'same way, and one of {FOOT_HOLE_MM:g} mm in the foot, finger side, closed by the foot disc; the way from each knob into its arm is an oval, left {ARM_WAY_MM[0][0]:g} x {ARM_WAY_MM[0][1]:g} mm, right {ARM_WAY_MM[1][0]:g} x {ARM_WAY_MM[1][1]:g} mm. Wash and drain it through the foot. The shank\'s core is held at three points, the bezel\'s hangs on its two ways out: ask the caster first.',
            'Feeders: bezel, two 3 mm gates on the plain underside, 10 mm either side of the middle; shank, 3 mm on each knob face above the hole and one on the foot, not on the finger side.')
    return said + (
        'WEIGHT: the hidden core takes about 12 g out of the bezel (48 g solid, 36 g now); castings about 80 g instead of 92. Nothing outside changes. A solid box is possible '
        'on request, with feeders the caster works out.',
        'Feeders: bezel, two 4 mm gates on the plain underside, 7 mm either side of the middle, never on an engraved face; shank, one 8 mm gate on the foot, finger side. '
        'The core hangs on its two ways out alone: ask the caster first.')


def build(photo: Path, light: bool = False) -> Piece:
    own_photo(photo, PHOTO_MARK)
    head, skins = bezel(light)
    body, wire = shank(light)
    plated = [(name, seats.manifold_to_trimesh(m.translate((0, 0, PIVOT_Z)))) for name, m in skins] + [('antiqued', seats.manifold_to_trimesh(wire))]
    head, body = seats.manifold_to_trimesh(head.translate((0, 0, PIVOT_Z))), seats.manifold_to_trimesh(body)
    if len(body.split(only_watertight=False)) != 1:
        raise ValueError('a knob has come away from its arm')
    bought = pins(light)
    for name, pin in bought:
        if name.startswith('pivot pin') and (far := swivel.slides_in(pin, [head, *(m for n, m in bought if n.startswith('bezel bush'))])) > PIN_PLAY_MM + 0.001:
            raise ValueError(f'{name}: {far:.2f} mm inward before it is stopped, {PIN_PLAY_MM:g} mm is its play')
    castings = sorted([head, body], key=lambda m: tuple(m.bounds.mean(0).round(3)))
    poses = tuple(_about_pivot(TURN_DEG) if m is head else np.eye(4) for m in castings)
    order = Order('ring', karat='18k', colour='yellow', inner_diameter_mm=BORE_MM, bodies=2, swivel=True, bushes=bushes(), design='rehearsal_r1',
                  closed_by=((FOOT_DISC, 'lasered'),) if light else (),
                  wall_mm=THIN_WALL_MM[light], hollow='hollow shank, three ways out; hollow bezel, two' if light else 'hollow bezel, two ways out')
    return Piece(metal=trimesh.util.concatenate(castings), stones=[], order=order, camera=_camera(), photo_stones=[], findings=bought,
                 plated=tuple(plated), poses=poses, castings=(('shank', body), ('bezel', head)),
                 remarks=_bench(light))
