"""The writing on the seal's face, taken from the museum's photo cut by cut; no text was typed and none is claimed.

    seen, told = marks(photo)        # the cuts as a mask on the photo's window, and every place where the photo is not believed
    window(photo)                    # that window, from the museum's file or from the cut-out build.py is given
    AT                               # the window's first pixel on the photo, x and y; places below are px in the window

The face is a working seal, cut mirrored: it stays as the photo shows it. Yellow and white wax or powder fills some cuts,
and there the eye follows the walls of the cut; each such place is a Mend with its reason. DOUBTS change nothing: they are
places where a person who reads the script must look.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as nd

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import edges
from bench.traced import Mend, clean, filled, mended, read

AT, WINDOW = (1080, 1010), (1720, 1700)
PX_PER_MM = 59.8                    # the disc's 1615 px from side to side are the museum's 27 mm
CENTRE = (856.0, 836.0)              # the border line's readings turn round this place
# the border line's outer and inner edge: quarter degrees clockwise from the right, quarter px beyond 650 from CENTRE
OUTER = [(0, 558), (60, 555), (100, 545), (150, 520), (200, 492), (250, 482), (330, 490), (400, 490), (440, 503), (500, 522), (560, 528),
         (600, 530), (660, 540), (720, 545), (780, 528), (850, 518), (920, 500), (960, 480), (1010, 470), (1060, 495), (1110, 525),
         (1160, 550), (1200, 565), (1290, 567), (1440, 558)]
INNER = [(0, 467), (60, 467), (100, 455), (120, 408), (180, 398), (250, 378), (300, 378), (330, 398), (400, 402), (430, 395), (470, 425),
         (500, 432), (560, 430), (590, 440), (640, 438), (690, 422), (730, 430), (800, 428), (850, 425), (900, 405), (930, 392),
         (1000, 388), (1060, 398), (1110, 420), (1160, 448), (1210, 470), (1300, 470), (1350, 466), (1440, 467)]


def loop(rows, grow: float = 0.0) -> np.ndarray:
    turn, r = np.array(rows, float).T
    at = np.arange(0, 1440, 4)
    r = 650 + nd.gaussian_filter1d(np.interp(at, turn, r), 5, mode='wrap') / 4 + grow
    return np.c_[CENTRE[0] + r * np.cos(np.radians(at / 4)), CENTRE[1] + r * np.sin(np.radians(at / 4))]


WAX = 'yellow or white wax fills the cut; its walls are followed'
CUT = [
    ([(1499, 1010), (1506, 1007), (1507, 1030), (1515, 1043), (1504, 1043)], WAX),
    ([(1556, 1025), (1567, 1028), (1569, 1040), (1565, 1055), (1556, 1058)], WAX),
    ([(1498, 1157), (1512, 1157), (1524, 1176), (1512, 1179)], WAX),
    ([(1560, 1118), (1546, 1152), (1562, 1152), (1564, 1130)], WAX),
    ([(1244, 1268), (1257, 1268), (1257, 1284), (1244, 1284)], WAX),
    ([(1275, 1266), (1283, 1268), (1282, 1295), (1275, 1295)], WAX),
    ([(1229, 1304), (1241, 1301), (1242, 1318), (1238, 1325), (1229, 1318)], WAX),
    ([(1207, 1352), (1250, 1352), (1252, 1363), (1238, 1365), (1222, 1372), (1208, 1372)], WAX),
    ([(1145, 1413), (1158, 1413), (1157, 1429), (1145, 1429)], WAX),
    ([(1518, 488), (1531, 500), (1542, 525), (1549, 545), (1550, 585), (1546, 625), (1543, 660), (1533, 660), (1530, 520)], 'the lit wall of the cut, with wax on it'),
    ([(1513, 540), (1526, 540), (1530, 592), (1512, 592)], 'the lit wall of the cut, with wax on it'),
    ([(1430, 607), (1460, 600), (1494, 610), (1480, 618), (1452, 630), (1432, 617)], 'the lit wall of the cut, with wax on it'),
    ([(1425, 568), (1435, 568), (1443, 583), (1454, 593), (1465, 600), (1440, 602)], 'the lit wall of the cut, with wax on it'),
    ([(1193, 342), (1205, 336), (1218, 338), (1224, 350), (1220, 360), (1208, 365), (1197, 360)], 'the lit wall of the cut, with wax on it'),
    ([(1256, 338), (1266, 338), (1261, 354), (1256, 354)], 'the lit wall of the cut, with wax on it'),
    ([(1205, 535), (1222, 535), (1220, 556), (1205, 556)], 'the lit wall of the cut, with wax on it'),
    ([(1214, 570), (1232, 574), (1238, 587), (1217, 582)], 'the lit wall of the cut, with wax on it'),
    ([(1330, 540), (1350, 518), (1375, 498), (1384, 503), (1373, 522), (1358, 537), (1342, 545)], 'the lit wall of the cut, with wax on it'),
    ([(1236, 523), (1252, 528), (1252, 536), (1234, 534)], 'the lit wall of the cut, with wax on it'),
    ([(1303, 468), (1312, 480), (1333, 528), (1328, 532), (1312, 520), (1300, 490)], 'the lit wall of the cut, with wax on it'),
    ([(174, 1076), (207, 1082), (199, 1104), (193, 1117), (163, 1115), (176, 1098)], 'the dot\'s own lower wall, lit'),
    ([(492, 1446), (514, 1452), (555, 1475), (552, 1484), (524, 1470), (508, 1468)], WAX),
    ([(1002, 153), (1025, 150), (1042, 153), (1037, 168), (1018, 159), (1003, 165)], WAX),
    ([(1045, 177), (1053, 183), (1055, 198), (1045, 200)], WAX),
    ([(1023, 203), (1048, 207), (1095, 217), (1075, 237), (1038, 237), (1010, 257), (998, 263), (1008, 243)], WAX),
    ([(1118, 263), (1131, 270), (1141, 293), (1124, 305), (1104, 285)], 'white powder fills half of the dot'),
    ([(1155, 305), (1168, 298), (1180, 307), (1178, 325), (1165, 330), (1155, 323)], 'white powder fills half of the dot'),
    ([(965, 422), (972, 410), (982, 408), (985, 417), (981, 428), (983, 447), (972, 443)], WAX),
    ([(1053, 365), (1063, 365), (1063, 373), (1053, 373)], 'a glint across the stroke'),
    ([(1345, 393), (1358, 388), (1360, 403), (1355, 402), (1347, 408)], WAX),
    ([(1420, 345), (1439, 347), (1446, 372), (1444, 398), (1437, 412), (1430, 432), (1426, 452), (1422, 472), (1420, 500), (1421, 528), (1408, 528), (1412, 400)], 'the lit wall of the cut, with wax on it'),
    ([(1555, 668), (1585, 678), (1587, 705), (1558, 708)], WAX),
    ([(1456, 866), (1463, 887), (1450, 912), (1438, 905), (1440, 885)], WAX),
    ([(1403, 955), (1412, 957), (1412, 968), (1403, 970)], WAX),
    ([(1545, 907), (1552, 912), (1550, 922), (1515, 957), (1512, 967), (1500, 967), (1505, 950), (1533, 912)], WAX),
    ([(1508, 970), (1520, 972), (1529, 992), (1522, 995), (1510, 985)], WAX),
    ([(1466, 994), (1488, 968), (1500, 972), (1496, 982), (1483, 999)], WAX),
    ([(1142, 1283), (1168, 1283), (1163, 1337), (1160, 1390), (1158, 1413), (1132, 1413), (1137, 1350)], WAX),
    ([(1190, 1363), (1198, 1363), (1198, 1382), (1190, 1378)], WAX),
    ([(1502, 1153), (1532, 1162), (1518, 1175), (1510, 1173)], 'wax fills the lower half of the dot'),
    ([(1473, 1207), (1500, 1215), (1498, 1223), (1482, 1223), (1473, 1215)], 'wax fills the lower half of the dot'),
    ([(1025, 778), (1040, 778), (1040, 795), (1027, 792)], 'rust and powder in the line'),
    ([(757, 662), (768, 668), (763, 682), (755, 682)], 'powder in the corner of the frame'),
    ([(892, 768), (898, 768), (904, 800), (901, 798)], 'the thin end of the stroke, lit on one wall'),
    ([(1217, 218), (1230, 222), (1247, 252), (1242, 255), (1218, 232)], WAX),
    ([(1253, 284), (1264, 286), (1279, 302), (1281, 307), (1274, 309), (1252, 295)], WAX),
    ([(1302, 622), (1310, 622), (1286, 698), (1272, 698)], 'white powder crosses the stroke twice'),
    ([(1295, 573), (1315, 573), (1312, 582), (1298, 585)], WAX),
    ([(1217, 573), (1228, 573), (1228, 582), (1217, 583)], WAX),
    ([(1227, 448), (1234, 453), (1225, 542), (1211, 542), (1216, 482)], WAX),
    ([(1275, 460), (1288, 460), (1288, 470), (1275, 470)], WAX),
    ([(1446, 500), (1485, 494), (1493, 506), (1480, 503), (1462, 511), (1446, 529), (1433, 527), (1440, 505)], WAX),
    ([(1460, 533), (1493, 532), (1493, 555), (1502, 572), (1465, 580), (1467, 555)], 'the dot\'s own walls, lit'),
    ([(1433, 575), (1440, 575), (1453, 593), (1448, 596), (1437, 585)], WAX),
    ([(1430, 607), (1440, 607), (1440, 620), (1430, 618)], WAX)]
CUT_UNSURE = [
    ([(534, 743), (546, 742), (546, 747), (534, 747)], 'the thin line across the frame fades out just before the ring'),
    ([(1210, 303), (1215, 297), (1224, 312), (1234, 316), (1238, 326), (1234, 338), (1227, 340), (1215, 328)],
     'the end of the stroke lies under wax'),
    ([(1432, 518), (1448, 515), (1443, 532), (1430, 542), (1428, 532)], 'powder in the end of the stroke; it may touch the next one'),
    ([(775, 616), (805, 602), (855, 612), (852, 618), (822, 619), (775, 631)],
     'three or four graver scratches side by side, drawn as the one stroke they make'),
    ([(405, 350), (418, 352), (418, 364), (403, 372), (375, 392), (366, 388), (385, 370)],
     'a ridge thinner than 0.1 mm between two cuts: drawn as one cut')]
SPECKS = [(1088, 302), (1102, 306), (1174, 427), (1197, 566), (1439, 589), (1294, 633), (1400, 670), (1424, 677), (941, 688),
          (128, 738), (1502, 964), (753, 1005), (1489, 1209), (785, 609), (1102, 497), (1097, 507), (1522, 927), (1307, 1077)]
BARE = [
    ([(1126, 221), (1137, 221), (1137, 232), (1131, 229)], 'rust'),
    ([(1455, 393), (1507, 393), (1507, 443), (1455, 443)], 'rust on the bare metal'),
    ([(982, 422), (993, 416), (1007, 420), (1005, 433), (988, 442), (982, 430)], 'the letter\'s eye, half in shadow'),
    ([(1268, 482), (1298, 516), (1282, 519), (1257, 508), (1260, 492)], 'the letter\'s eye, half in shadow'),
    ([(1183, 347), (1194, 347), (1194, 359), (1183, 359)], 'rust'), ([(1196, 322), (1212, 322), (1212, 335), (1196, 335)], 'rust'),
    ([(868, 766), (888, 766), (894, 778), (896, 787), (875, 792)], 'rust'),
    ([(1017, 497), (1033, 489), (1036, 501), (1018, 504)], 'the stroke ends blunt: a shadow on the gold beside the star\'s line'),
    ([(733, 234), (741, 238), (748, 236.5), (753, 231), (754, 224), (745, 225)], 'the letter\'s eye, its round foot half in shadow'),
    ([(378, 689), (390, 689), (394, 696), (391, 704), (388, 711), (383, 717), (376, 721), (372, 721), (378, 706)], 'the gold\'s own shaded edge at the crossing'),
    ([(1162, 1383), (1169, 1383), (1169, 1402), (1162, 1402)], 'a scratch'), ([(691, 732), (702, 732), (700, 742), (693, 743)], 'a hair'),
    ([(968, 727), (970, 727), (975, 758), (972, 758)], 'the bright edge between the stroke\'s end and the ring')]
# Settled by the museum's second photo (DP304313), lit from the other side and laid over this one: gold between two cuts is bright there
APART = [
    ([(959, 950), (967, 950), (974, 982), (965, 982)], 'gold between the letter\'s end and the frame'),
    ([(209, 1235), (212, 1234), (224, 1254), (221, 1256)], 'gold between the dot and the border line'),
    ([(197, 1109), (202, 1106), (205, 1116), (197, 1121)], 'gold between the dot and the letter'),
    ([(625, 747), (645, 747), (645, 751), (625, 751)], 'gold between the dot and the stroke'),
    ([(454, 1209), (462, 1209), (466.5, 1235), (455.5, 1235)], 'gold between the dot and the letter'),
    ([(168, 1068), (178, 1070), (176, 1077), (168, 1075)], 'gold between the dot and the letter above it'),
    ([(957, 729), (967, 741), (976, 757), (986, 773), (979, 774), (969, 760), (960, 746), (952, 733)], 'gold between the small letter and the ring round it'),
    ([(684, 342), (697, 343), (712, 349), (718, 354), (716, 358), (706, 352), (694, 348), (684, 347)], 'gold between the dot and the stroke above it'),
    ([(1028, 376), (1046, 376), (1046, 389), (1037, 384), (1028, 379)], 'gold between the star\'s line and the letter'),
    ([(1212, 452), (1217, 455), (1210, 484), (1204, 482)], 'gold between the letter\'s corner and the star\'s line'),
    ([(374, 1199), (400, 1191), (424, 1183), (424, 1199), (415, 1209), (408, 1208), (401, 1203), (388, 1206), (376, 1209)], 'gold between the letter\'s end and the star\'s line'),
    ([(1236, 1284), (1243, 1284), (1242, 1306), (1237, 1306)], 'gold between the two dots'),
    ([(934, 548), (941, 556), (945, 568), (948, 580), (944, 602), (934, 606), (930, 598), (936, 578), (939, 568), (933, 558)], 'gold between the small sign and the frame; a chip beside it'),
    ([(943, 509), (960, 512), (960, 522), (943, 518)], 'a scratch across the gold between the ring and the frame'),
    ([(474, 236), (474, 244), (500, 241), (520, 239), (546, 238), (549, 222), (556, 210), (566, 203), (578, 199), (578, 190), (538, 200), (510, 218)], 'bare gold in shadow above the stroke, and a chip'),
    ([(232, 1117), (240, 1115), (257, 1138), (250, 1142), (236, 1128)], 'the letter\'s eye'),
    ([(679, 767), (692, 764), (690, 786), (676, 786)], 'a scratch at the letter\'s corner')]
JOINED = [
    ([(935, 700), (946, 713), (957, 728), (967, 740), (976, 756), (986, 772), (992, 772), (985, 745), (975, 725), (950, 700)], 'the ring\'s own edge, where the letter comes near'),
    ([(884, 427), (897, 427), (897, 440), (884, 436)], 'the dot stands on the star\'s line'),
    ([(678, 732), (687, 734), (694, 743), (694, 760), (684, 760), (679, 745)], 'a glint in the letter\'s corner'),
    ([(1114, 1460), (1128, 1458), (1142, 1458), (1135, 1472), (1122, 1473), (1114, 1470)], 'a glint in the letter\'s blunt end'),
    ([(1000, 1531), (1031, 1526), (1019, 1551)], 'the dot\'s own lower wall, lit')]
EDGES = [(p, True, 'wax or glare hides the edge of the cut') for p in edges.CUT] + [(p, False, 'a stain or shadow looks cut') for p in edges.BARE]
EDGES += [([(x + a * math.cos(math.pi * k / 24), y + b * math.sin(math.pi * k / 24)) for k in range(48)], True, 'the pit\'s lit wall is part of the cut')
          for x, y, a, b in edges.PITS]
SPOT = np.array([(-11, -8), (11, -8), (11, 8), (-11, 8)])
MENDS = tuple(Mend(tuple(map(tuple, SPOT + p)), True, 'a speck of wax or dust shines in the cut') for p in SPECKS) + tuple(Mend(tuple(p), add, why, sure) for rows, add, sure in ((CUT, True, True), (CUT_UNSURE, True, False), (BARE, False, True)) for p, why in rows) + tuple(Mend(tuple(p), add, why) for p, add, why in EDGES) + tuple(
    Mend(tuple(p), add, why) for rows, add in ((JOINED, True), (APART, False)) for p, why in rows)
DOUBTS = (((1518, 1158), 'the dot\'s right point touches the border line'),
          ((1488, 1205), 'the dot\'s right point touches the border line'),
          ((570, 742), 'a thin line joins the frame and the letter: a slip of the graver, or meant?'),
          ((1405, 973), 'a small dark slit beside the letter\'s foot: a scratch?'),
          ((962, 738), 'the small sign and the ring round it: drawn apart by a hair, as the second photo shows; meant to touch?'),
          ((703, 358), 'a dot under the stroke: drawn apart, as the second photo shows; or the stroke\'s own end?'),
          ((852, 742), 'a brown speck in the small letter\'s bowl: drawn as a stain, not cut; or the end of the stroke?'),
          ((862, 714), 'a faint upright line over the small letter: drawn as a scratch, not cut; or a light stroke?'),
          ((967, 970), 'the letter\'s end and the frame: drawn apart by a hair, as the photo shows; meant to touch?'),
          ((412, 1199), 'the letter\'s hook, the star\'s line above and the dot beside it: drawn apart; meant to touch?'),
          ((793, 747), 'the start of the word: the soft shadow over it is drawn as shadow, not cut'))


BORDER = 'the border line runs all round: wax fills it on the right, at the top and at the lower left'


def area() -> np.ndarray:
    """The written face, up to the border line's outer edge."""
    return filled([loop(OUTER, 1)], WINDOW[::-1])


def window(photo) -> np.ndarray:
    im, (x, y), (w, h) = Image.open(photo).convert('RGB'), AT, WINDOW
    return np.asarray(im if im.size == WINDOW else im.crop((x, y, x + w, y + h)))


def marks(photo) -> tuple[np.ndarray, list[str]]:
    whole, told = mended(read(window(photo), area(), PX_PER_MM), MENDS)
    whole = clean(whole | filled([loop(OUTER), loop(INNER)], whole.shape), PX_PER_MM)
    return whole, [BORDER, *told] + [f'look at x {x}, y {y} px: {why}' for (x, y), why in DOUBTS]
