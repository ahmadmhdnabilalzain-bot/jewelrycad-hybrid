"""Gold flower pendant, Metropolitan Museum of Art 447021 (17.191.31), Northern India, 18th to 19th century: a domed flower of
twelve stones round a large cabochon, a bud and two leaves above it, a facetted bead and a ring to hang from.

    python agent/pieces/met447021/build.py front.png out/           # from the repository's root, engine environment

Read on the museum's front view (1989 px); the back view gave the closed domed back, the bead's four sides and the leaves'
backs; an older black-and-white front view gave the collar's folds. Scale: the museum's 2 cm across. Frame: mm, the flower's middle at the origin, +Y up, +Z to the viewer, the rim's top at 0.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, replace
from functools import cached_property, lru_cache
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.interpolate import splev, splprep
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from shapely import contains_xy
from shapely.affinity import rotate, translate
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import rays
import seats
from bench import checklist, forms, held, look, neck
from bench.bail import Bail
from bench.camera import facing
from bench.forms import Ball, Facets, Limb, Stroke
from bench.piece import Piece, own_photo
from bench.sizes import size
from final_check import ReadStones

PHOTO = (1989, 1989)
PHOTO_MARK = '1989x1989:000000000000006000c0008000c002b002b0013003300230007000e00000000000000000000001800300030003000d400d000cc00cc00cc00f00070000000000'
PX_PER_MM = 790 / size('photo flower across')              # 790 px on the front view
MIDDLE = (993.0, 1335.0)


def mm(px) -> np.ndarray:
    p = np.asarray(px, float)
    return np.stack([(p[..., 0] - MIDDLE[0]) / PX_PER_MM, (MIDDLE[1] - p[..., 1]) / PX_PER_MM], -1)


# ---------------------------------------------------------------- outlines, px on the front view
FLOWER = [(1388, 1335), (1366, 1230), (1322, 1140), (1250, 1068), (1168, 1036), (1080, 1016), (985, 1006), (890, 1012), (795, 1030),
          (705, 1084), (642, 1160), (607, 1250), (597, 1340), (610, 1435), (652, 1520), (722, 1588), (810, 1634), (900, 1658), (995, 1667),
          (1100, 1657), (1205, 1631), (1298, 1570), (1354, 1492), (1379, 1415)]
BUD = [(972, 768), (1030, 784), (1068, 828), (1079, 885), (1056, 945), (1036, 1015), (972, 1030), (912, 1015), (893, 945), (865, 885), (876, 828), (915, 784)]
LEAF_L = [(615, 992), (650, 938), (712, 895), (790, 873), (845, 888), (888, 900), (886, 932), (846, 950), (818, 988), (798, 1025), (745, 1058), (690, 1062), (640, 1040)]
LEAF_R = [(1350, 968), (1310, 915), (1255, 880), (1185, 868), (1110, 882), (1058, 893), (1062, 920), (1098, 940), (1142, 992), (1190, 1042), (1245, 1052),
          (1305, 1020)]
# the pillows on the leaves' backs, as the back view shows them: each closes before the stem, a low bar runs on to it
PILLOW_L = [(617, 992), (650, 938), (712, 896), (775, 882), (818, 894), (834, 920), (826, 950), (808, 982), (785, 1018), (742, 1055), (690, 1061), (641, 1040)]
PILLOW_R = [(1348, 968), (1310, 916), (1255, 881), (1188, 870), (1138, 882), (1116, 905), (1118, 935), (1142, 975), (1178, 1018), (1205, 1042), (1245, 1050),
            (1304, 1019)]
BAR = -1.25                            # how far back the bar goes
# the ribs between the petals, from the collet outwards
RIBS = [((1030, 1160), (1050, 1010)), ((1139, 1201), (1221, 1068)), ((1185, 1276), (1380, 1236)), ((1185, 1368), (1375, 1412)),
        ((1148, 1459), (1287, 1603)), ((1066, 1490), (1075, 1660)), ((904, 1490), (902, 1660)), ((830, 1459), (736, 1597)),
        ((800, 1379), (600, 1407)), ((799, 1305), (604, 1241)), ((836, 1204), (715, 1095)), ((938, 1160), (900, 1010))]
CRESTED = RIBS[1:11]                   # these end in one straight round crest; the other two are the arches' own sides

RUBY, FLAT = 'ruby', 'diamond'
OVAL = ((987, 1333), (287, 275))       # the large stone: middle and size, px
# every other stone by its own outline, px round its edge as the photo shows it: no two are alike and none ends in a needle.
# (name, material, which way its length runs in degrees, height mm, corners rounded by mm, outline,
#  its slanting facets: (towards which side of the photo in degrees, how steep, where the ridge runs: mm from the middle))
STONES = [
    ('petal 1', RUBY, 90, .8, .12, [(947, 1054), (960, 1048), (1000, 1047), (1015, 1052), (1018, 1075), (1018, 1110), (1012, 1137), (998, 1145),
        (975, 1144), (958, 1136), (951, 1110), (947, 1080)], ((90, 18, .75), (-90, 14, .5), (0, 22, .5))),
    ('petal 2', FLAT, -80, .7, .1, [(1062, 1066), (1078, 1056), (1100, 1051), (1130, 1056), (1150, 1072), (1160, 1092), (1152, 1116), (1138, 1140),
        (1130, 1162), (1118, 1173), (1106, 1168), (1085, 1152), (1066, 1138), (1057, 1122), (1058, 1095)],
        ((38, 20, .3), (-125, 14, .55), (150, 16, .8))),
    ('petal 3', RUBY, 60, 1.3, 0, [(1239, 1122), (1262, 1123), (1284, 1142), (1296, 1165), (1301, 1190), (1290, 1220), (1266, 1234), (1247, 1247),
        (1225, 1249), (1205, 1243), (1182, 1232), (1170, 1212), (1174, 1190), (1187, 1161), (1205, 1139)], ()),
    ('petal 4', FLAT, 3, .8, .1, [(1200, 1318), (1206, 1300), (1228, 1285), (1262, 1277), (1300, 1273), (1322, 1281), (1334, 1296), (1330, 1322),
        (1326, 1344), (1314, 1356), (1300, 1360), (1270, 1357), (1236, 1351), (1210, 1346), (1201, 1336)],
        ((28, 20, .5), (-30, 15, .45), (172, 12, .9))),
    ('petal 5', RUBY, -52, .95, .2, [(1203, 1402), (1220, 1400), (1238, 1403), (1250, 1414), (1266, 1432), (1282, 1449), (1298, 1466), (1299, 1484),
        (1294, 1506), (1278, 1520), (1256, 1523), (1236, 1520), (1222, 1508), (1208, 1492), (1194, 1472), (1184, 1454), (1182, 1436), (1186, 1418)],
        ((50, 0, 0), (-140, 0, 0))),                             # an oval table; the dark place at its upper right is a gap, no stone
    ('petal 6', FLAT, -55, .8, .1, [(1088, 1508), (1101, 1494), (1118, 1487), (1136, 1490), (1154, 1500), (1170, 1530), (1188, 1554), (1198, 1567),
        (1190, 1580), (1172, 1592), (1150, 1599), (1122, 1598), (1104, 1588), (1096, 1560), (1088, 1532)],
        ((35, 17, .55), (-65, 20, .55), (-160, 14, .75))),
    ('petal 7', RUBY, -10, 1.3, 0, [(960, 1526), (985, 1522), (1008, 1525), (1030, 1533), (1042, 1555), (1046, 1580), (1038, 1603), (1022, 1616),
        (1005, 1623), (980, 1619), (950, 1612), (932, 1599), (924, 1578), (927, 1550), (940, 1533)], ()),
    ('petal 8', FLAT, 65, .8, .1, [(838, 1505), (850, 1501), (862, 1513), (868, 1545), (858, 1570), (842, 1589), (826, 1602), (812, 1598), (800, 1585),
        (797, 1560), (802, 1535), (815, 1518)], ((-25, 24, .1), (158, 14, .5))),
    ('petal 9', RUBY, 5, 1.3, 0, [(728, 1408), (755, 1406), (778, 1415), (789, 1432), (793, 1458), (784, 1485), (770, 1503), (748, 1515), (722, 1515),
        (702, 1500), (687, 1478), (682, 1450), (688, 1427), (706, 1413)], ()),
    ('petal 10', FLAT, -4, .8, .1, [(632, 1318), (637, 1292), (650, 1280), (680, 1282), (720, 1295), (758, 1308), (776, 1320), (774, 1342), (762, 1355),
        (735, 1365), (708, 1375), (680, 1373), (660, 1367), (644, 1355), (632, 1338)], ((70, 17, .5), (-48, 20, .75), (180, 12, .9))),
    ('petal 11', RUBY, -25, 1.3, 0, [(671, 1205), (674, 1230), (690, 1250), (713, 1259), (732, 1265), (750, 1268), (768, 1268), (781, 1259),
        (791, 1245), (796, 1218), (791, 1195), (772, 1174), (747, 1161), (722, 1156), (702, 1161), (685, 1177)], ()),
    ('petal 12', FLAT, 105, .7, .1, [(800, 1082), (802, 1066), (814, 1058), (845, 1054), (872, 1059), (880, 1068), (882, 1090), (890, 1112), (895, 1138),
        (891, 1156), (880, 1167), (862, 1170), (845, 1166), (832, 1150), (820, 1138), (806, 1122), (800, 1100)],
        ((100, 20, .55), (8, 15, .5), (-165, 17, .7))),
    ('bud', FLAT, -88, .8, .1, [(960, 807), (972, 810), (990, 807), (1005, 818), (1017, 835), (1020, 855), (1015, 885), (1008, 920), (1000, 955),
        (992, 980), (984, 989), (966, 987), (957, 965), (938, 932), (922, 905), (915, 875), (917, 845), (928, 825), (945, 812)],
        ((165, 16, .65), (12, 14, .6), (-88, 9, 1.0), (92, 18, 1.75))),
    ('left leaf', RUBY, 34, 1.15, 0, [(706, 932), (724, 918), (746, 909), (772, 907), (793, 911), (804, 925), (806, 943), (800, 958), (785, 975),
        (767, 996), (745, 1013), (722, 1024), (699, 1026), (677, 1018), (664, 1003), (662, 985), (668, 966), (682, 946)], ()),
    ('right leaf', RUBY, -28, 1.2, 0, [(1142, 942), (1150, 918), (1161, 906), (1180, 898), (1200, 895), (1220, 899), (1244, 906), (1264, 915), (1281, 931),
        (1291, 950), (1290, 975), (1281, 996), (1265, 1014), (1248, 1021), (1229, 1019), (1211, 1011), (1191, 996), (1171, 974), (1153, 954)], ())]
# the collar round the large stone, read round it (degrees from the right, against the clock): how far from the stone's middle its
# pressed edge runs, px
CREST = [(0, 185), (12, 187), (22, 178), (30, 180), (40, 178), (50, 173), (60, 171), (72, 165), (82, 168), (100, 168), (110, 168), (120, 170), (130, 173),
         (140, 173), (150, 180), (157, 185), (164, 180), (172, 183), (185, 189), (192, 181), (200, 183), (208, 190), (215, 183), (222, 190), (231, 196),
         (240, 181), (250, 172), (260, 166), (270, 164), (280, 168), (300, 168), (310, 177), (320, 185), (326, 181), (334, 190), (345, 190), (352, 186)]
# the fine ridges between its 16 facets, degrees, counted on both front views unrolled: clear on the black-and-white one from 139 to 320
RIDGES = (4, 24, 46, 70, 93, 115, 139, 161, 183, 207, 229, 251, 272, 296, 320, 342)
SCOOP, SCOOP_STONE = 0.24, 0.17        # every facet is hollowed this deep between its ridges, and this deep where it meets the stone
RIM_EVEN = 0.3                         # of the hollow's depth is left at the crest: the rim itself runs evenly round, without teeth
DRAWN_IN = 0.1                         # the crest bows out between the ridges by this much
# the raised rounded rims over the three upper petals and round the bud, px along their crests
ARCHES = {'petal 12': [(784, 1125), (782, 1085), (800, 1048), (842, 1033), (880, 1036), (905, 1052)],
          'petal 1': [(936, 1150), (924, 1095), (914, 1045), (927, 1020), (957, 1010), (987, 1008), (1020, 1012), (1040, 1034), (1043, 1085), (1044, 1145)],
          'petal 2': [(1058, 1048), (1080, 1034), (1112, 1030), (1150, 1043), (1184, 1075), (1192, 1110)]}
# the waist from the bead down into the bud: px down the photo, height of its middle, half its width, half its depth, mm
WAIST = [(700, -1.35, 1.08, 1.15), (742, -1.35, 1.32, 1.2), (790, -1.35, 1.36, 1.05), (840, -1.3, 1.3, 0.7), (880, -1.3, 1.0, 0.4)]
WAIST_R = 0.17                            # the straight neck meets the bud's round rim at a clear corner
SADDLE = [(690, -1.9, 1.12, 0.6), (742, -1.9, 1.13, 0.65), (790, -1.85, 1.13, 0.55), (840, -1.5, 1.05, 0.5), (880, -1.3, 0.9, 0.4)]     # and behind, inside the neck's width, the drop runs softly up into it
BUD_TRAY = [(926, 1012), (916, 965), (905, 920), (901, 880), (907, 845), (930, 814), (960, 797), (985, 794), (1012, 803), (1036, 828), (1049, 860), (1054, 900),
            (1044, 950), (1032, 1012)]                             # inside the bud's rim, open at its foot

# ---------------------------------------------------------------- heights, mm: the photo is flat, the museum's 3 mm holds them
SEAT, SEAT_ABOVE = -1.10, -0.90         # the flat the petals' stones lie on; that of the three under arches, the bud's and the leaves'
EDGE, RIM_STEEP = 0.3, 48              # a flat stone's upright side, and the sloping rim cut all round above it, degrees
HIDDEN = size('gold over a stone\'s edge')     # every stone is this much larger all round than the photo shows it: the gold covers that
OVER = 0.15                            # the tray's floor ends this far over a flat stone's upright side
OVER_AT = {'petal 6': 0.18, 'petal 12': 0.18, 'bud': 0.2}     # and here, where a dent in the outline takes the upright side higher
HELD_AT = {'petal 7': 0.45, 'petal 3': 0.45, 'petal 9': 0.46, 'petal 11': 0.46}     # as CABOCHON_HELD, where the dome draws in slowly
CABOCHON_HELD = 0.42                   # and this far over a domed stone's back
LIFT, LIFT_WIDE = size('raised lip'), 0.38             # the lip cast round every stone on that floor: the setter pushes it over the edge
PUSHED = -0.01                         # what is left of it when it is pushed over: a shallow burnished hollow
RUN, RUN_ABOVE = 0.3, 0.3              # a tray's floor rises this much a mm away from the stone: the petals', the bud's and the leaves'
RIM, RIB = 0.45, 0.28                  # the flower's edge, and the ribs' tops
RIB_R, RIB_TOP = (0.09, 0.2), (-0.06, 0.04)   # the round crest laid along each rib: thinner and lower where a stone stands close, for the pusher
LEAN_CENTRE, LEAN_SMALL = 0.15, 0.055   # set, the gold leans at least this far in over a stone's widest line
LEAN = 0.5                            # the trays' sides slant: mm out for a mm up
BACK, BELLY = -size('back at its deepest'), -0.7             # the deepest place of the domed back, and where the flower is widest
COLLET_TOP, COLLET_SEAT = 0.66, -0.33
COLLET_LOW = 0.45                      # the collar's height at the stone, where a scoop's middle still touches well above its widest line: one slope from there to its crest
CENTRE_LIFT_WIDE = 0.52                # its lip is wider than the small ones': more gold is pushed over
CENTRE_HIDDEN = 0.172                  # the large stone draws in slowly: the gold goes this far over its widest line
COLLET_SIDE = 0.08                     # its outside is nearly upright, as its shade on the photo shows: mm out for a mm down
COLLET_FOOT = 0.07                     # how much wider than its crest it stands on the trays' floor
ROOM = 0.32                            # a tray's rim stands at least this far off its stone, for the pusher
ARCH_R, ARCH_TOP = 0.31, 0.16
STEM_Z = -1.35
LEAF_NECK, BUD_NECK = 0.3, 0.3         # how round a leaf runs into the flower, and the bud into the leaves and the flower
EYE_R, EYE_WIRE = 1.52, size('cast ring wire')           # the ring cast on the bead: middle line's radius, wire
EYE_AT = mm((980, 541))
HANG_R, HANG_WIRE = 3.03, size('loose ring wire')          # the loose ring: middle line's radius, wire
HANG_LIES, HANG_TURNED = 31, 13        # degrees: which way it lies, and how far its opening is turned to the viewer
# where two parts meet, px and height of a place in the thick of each: the gold between them is measured, never under JOINT
JOINT = 0.6
WAYS = {'left leaf to bud': ((800, 915, -1.3), (955, 960, -1.3)), 'right leaf to bud': ((1145, 915, -1.3), (990, 960, -1.3)),
        'left leaf to flower': ((720, 1030, -1.3), (775, 1100, -1.5)), 'right leaf to flower': ((1240, 1010, -1.4), (1200, 1100, -1.5)),
        'bud to flower': ((972, 960, -1.4), (980, 1060, -1.6)), 'bud to neck': ((975, 810, -1.35), (979, 735, -1.35)),
        'neck to bead': ((979, 760, -1.35), (979, 690, -1.35)), 'bead to cast ring': ((979, 660, -1.35), (980, 602, -1.35))}
GRID = 0.02
STEP = 0.05
WALL = size('light wall')                            # the light one: gold behind its pocket, measured at every build
DOMED = 0.17                                         # the back curves away from the pocket's flat floor by this much
RIM_WALL = size('rim beside a stone')                         # the thinnest gold beside a stone, in both weights
POCKET_TOP, POCKET_WIDER, LEDGE = -0.85, 0.5, 0.8     # its roof under the collar, mm wider than the stone, the seat left


def closed(px, smooth: float = 0.0, n: int = 700) -> Polygon:
    p = mm(px)
    t, _ = splprep(np.vstack([p, p[:1]]).T, s=smooth, per=True)
    return Polygon(np.stack(splev(np.linspace(0, 1, n, endpoint=False), t), 1))


def pointed(px, smooth: float = 0.0, n: int = 700) -> Polygon:
    """The same with a sharp corner at its first point: a leaf's tip."""
    p = mm(px)
    t, _ = splprep(np.vstack([p, p[:1]]).T, s=smooth)
    return Polygon(np.stack(splev(np.linspace(0, 1, n), t), 1)[:-1])


class Plan:
    """Signed distance to a flat outline, read off a fine grid (negative inside)."""

    def __init__(self, area: Polygon, pad: float = 1.6):
        self.area = area
        x0, y0, x1, y1 = area.bounds
        self.lo = np.array([x0 - pad, y0 - pad])
        axes = [np.arange(a, b, GRID) for a, b in zip(self.lo, (x1 + pad, y1 + pad))]
        x, y = np.meshgrid(*axes, indexing='ij')
        within = contains_xy(area, x, y)
        steps = np.where(within, 0.5, -0.5) + distance_transform_edt(~within) - distance_transform_edt(within)
        self.grid = gaussian_filter(steps, 2.5) * GRID             # the outline's pixel stairs would stand on every side as ripples
        self.reach = float(-self.grid.min())

    def __call__(self, p: np.ndarray) -> np.ndarray:
        return map_coordinates(self.grid, ((p[:, :2] - self.lo) / GRID).T, order=1, mode='nearest')


@dataclass(frozen=True)
class Mound(Plan):
    """A flat outline that also knows a smooth swelling over itself: 1 at its highest place, 0 along the outline, with no ridge
    anywhere (the height a stretched skin takes when it is blown up; on an ellipse it gives the ellipsoid)."""

    def __init__(self, area: Polygon):
        object.__setattr__(self, '__dict__', vars(Plan(area)))
        rim = np.array(area.exterior.segmentize(0.03).coords)[:-1]
        line = area.buffer(0.7).exterior
        poles = np.array([line.interpolate(t, normalized=True).coords[0] for t in np.linspace(0, 1, 240, endpoint=False)])
        middle = np.array(area.centroid.coords[0])

        def skin(p):
            return np.log(np.linalg.norm(p[:, None] - poles[None], axis=-1))
        weights, *_ = np.linalg.lstsq(skin(rim), ((rim - middle) ** 2).sum(1), rcond=1e-10)
        left = np.abs(skin(rim) @ weights - ((rim - middle) ** 2).sum(1)).max()
        x, y = (self.lo[k] + GRID * np.arange(n) for k, n in enumerate(self.grid.shape))
        p = np.stack(np.meshgrid(x, y, indexing='ij'), -1).reshape(-1, 2)
        near = self.grid.ravel() < 0.3
        high = np.full(len(p), -1.0)
        high[near] = np.concatenate([skin(q) @ weights - ((q - middle) ** 2).sum(1) for q in np.array_split(p[near], 1 + near.sum() // 20000)])
        top = float(high[self.grid.ravel() < 0].max())
        if left > 0.02 * top:
            raise ValueError(f'the swelling misses its outline by {left / top:.0%} of its height')
        high = high.reshape(self.grid.shape) / top
        steep = np.hypot(*np.gradient(high, GRID))
        vars(self).update(high=high, steep=np.where(self.grid < 0.25, steep, 0.0))

    def swell(self, p: np.ndarray) -> tuple:
        """(how far out, 0 at the top and 1 on the outline, its steepness) over each point."""
        at, d = ((p[:, :2] - self.lo) / GRID).T, self(p)
        high, steep = (map_coordinates(g, at, order=1, mode='nearest') for g in (self.high, self.steep))
        out = np.sqrt(np.maximum(1 - high, 0))
        return np.where(d < 0.2, out, 1 + d / self.reach), np.where(d < 0.2, steep / (2 * np.maximum(out, 0.02)), 1 / self.reach)


def smooth_max(a, b, k: float):
    return np.maximum(a, b) + np.maximum(k - np.abs(a - b), 0) ** 2 / (4 * k)


@dataclass(frozen=True)
class Pod:
    """A body with this outline at `belly`, domed behind down to `back`, its face flat at `top`."""
    plan: Mound
    top: float
    belly: float
    back: float
    round: float = 0.25                # of the front edge
    power: float = 2.0
    swell: float = 0.0                 # the face rises this much towards its middle
    kept: bool = False                 # nothing stands outside the outline: a sharp tip's dome runs past it else

    @cached_property
    def box(self) -> np.ndarray:
        x0, y0, x1, y1 = self.plan.area.bounds
        return np.array([[x0, y0, self.back], [x1, y1, self.top + self.swell]])

    def distance(self, p: np.ndarray) -> np.ndarray:
        d, deep = self.plan(p), self.belly - self.back
        u, rise = self.plan.swell(p)
        w = np.maximum(self.belly - p[:, 2], 0) / deep
        g = np.maximum((u ** self.power + w ** self.power) ** (1 / self.power), 1e-6)
        slope = np.hypot((u / g) ** (self.power - 1) * rise, (w / g) ** (self.power - 1) / deep)
        dome = np.where(w > 0, (g - 1) / np.maximum(slope, 0.08), d)
        if self.kept:
            dome = np.maximum(dome, d)
        return smooth_max(dome, p[:, 2] - self.top - self.swell * (1 - np.clip(u, 0, 1) ** 2), self.round)


def lip(out: np.ndarray, wide: float = LIFT_WIDE) -> np.ndarray:
    """The raised lip round a stone, 1 high, by the distance from the stone's edge: a flat top, then a round fall."""
    return 0.5 + 0.5 * np.cos(np.pi * np.clip((out - 0.5 * wide) / (0.75 * wide), 0, 1))


@dataclass(frozen=True)
class Tray:
    """What a tray takes away: its outline at `top`, sides leaning in, a flat floor and a round where they meet."""
    plan: Plan
    floor: float
    top: float = 0.0
    lean: float = LEAN
    round: float = 0.3
    stone: Plan | None = None          # its floor is lowest at this outline and rises away from it by `run`
    run: float = 0.0
    lift: float = 0.0                  # the lip that stands on the floor round the stone

    @cached_property
    def box(self) -> np.ndarray:
        x0, y0, x1, y1 = self.plan.area.bounds
        return np.array([[x0 - .4, y0 - .4, self.floor], [x1 + .4, y1 + .4, self.top + 1.5]])

    def distance(self, p: np.ndarray) -> np.ndarray:
        side = (self.plan(p) + self.lean * (self.top - p[:, 2])) / np.hypot(1, self.lean)
        if self.stone is None:
            return smooth_max(side, self.floor - p[:, 2], self.round)
        out = self.stone(p)
        floor = self.floor + self.run * np.maximum(out, 0) + self.lift * lip(out)
        return smooth_max(side, (floor - p[:, 2]) / np.hypot(1, self.run), self.round)


def crest() -> Polygon:
    """The collar's pressed edge, seen from the front."""
    turn = np.linspace(0, 2 * np.pi, 720, endpoint=False)
    a, v = np.array(CREST, float).T                             # the readings' even course: four waves round; what is left is wear, 0.08 mm

    def waves(at):
        return np.column_stack([np.ones_like(at)] + [g(k * at) for k in range(1, 5) for g in (np.cos, np.sin)])
    far = waves(turn) @ np.linalg.lstsq(waves(np.radians(a)), v, rcond=None)[0] / PX_PER_MM + 0.1     # its rounding takes about that much off again
    at = np.radians(RIDGES)
    at = np.r_[at[-1] - 2 * np.pi, at, at[0] + 2 * np.pi]
    k = np.clip(np.searchsorted(at, turn) - 1, 0, len(at) - 2)
    middle = 2 * (turn - at[k]) / (at[k + 1] - at[k]) - 1         # -1 and 1 at the creases: between them the edge bows out
    far = far - DRAWN_IN * middle ** 2
    return Polygon(mm(OVAL[0]) + far[:, None] * np.stack([np.cos(turn), np.sin(turn)], 1))


@dataclass(frozen=True)
class Collet:
    """The collar round the large stone, pressed by hand: one slope from the stone up to its wavy crest, in hollow facets."""
    inner: Plan                        # the stone's own outline
    outer: Plan                        # the crest
    middle: tuple
    foot: float
    lift: float = 0.0                  # the setting lip, at the stone

    @cached_property
    def box(self) -> np.ndarray:
        x0, y0, x1, y1 = self.outer.area.bounds
        return np.array([[x0 - .8, y0 - .8, self.foot], [x1 + .8, y1 + .8, COLLET_TOP + 0.2]])

    @cached_property
    def _corners(self) -> tuple:
        """(angle, how far out the stone's edge is, how far out the crest is) at every ridge, closed."""
        at = np.radians(RIDGES)
        rays = [LineString([self.middle, np.array(self.middle) + 9 * np.array([np.cos(a), np.sin(a)])]) for a in at]
        far = [[r.intersection(p.area).length for r in rays] for p in (self.inner, self.outer)]
        near, out = (np.r_[v[-1], v, v[0]] for v in far)
        return np.r_[at[-1] - 2 * np.pi, at, at[0] + 2 * np.pi], near, out

    def _face(self, turn: np.ndarray, far: np.ndarray) -> np.ndarray:
        """Height of the facets: each a shallow scoop in the flat piece between two ridges."""
        at, near, out = self._corners
        k = np.clip(np.searchsorted(at, turn) - 1, 0, len(at) - 2)
        a, b = turn - at[k], at[k + 1] - turn

        def chord(r):
            return r[k] * r[k + 1] * np.sin(a + b) / (r[k] * np.sin(a) + r[k + 1] * np.sin(b))
        inside = chord(near)
        share = np.clip((far - inside) / (chord(out) - inside), -0.2, 1.3)
        across = 2 * a / (a + b) - 1
        s = np.clip(share, 0, 1)
        deep = (SCOOP_STONE + (SCOOP - SCOOP_STONE) * np.sin(np.pi * s / 2)) * (1 - (1 - RIM_EVEN) * s ** 4)
        return COLLET_LOW + (COLLET_TOP - COLLET_LOW) * share - deep * (1 - np.abs(across) ** 3)

    def distance(self, p: np.ndarray) -> np.ndarray:
        d, out, z = self.inner(p), self.outer(p), p[:, 2]
        x, y = p[:, 0] - self.middle[0], p[:, 1] - self.middle[1]
        turn, far = np.arctan2(y, x) % (2 * np.pi), np.hypot(x, y)
        soft = 0.03 / np.maximum(far, 1.0)                       # no crease is sharper than a tool leaves it
        top = np.mean([self._face((turn + s * soft) % (2 * np.pi), far) for s in (-1, 0, 1)], axis=0) + self.lift * lip(d, CENTRE_LIFT_WIDE)
        wall = (out - COLLET_SIDE * (COLLET_TOP - z)) / np.hypot(1, COLLET_SIDE)
        return smooth_max(smooth_max((z - top) / np.hypot(1, 0.5), wall, 0.18), self.foot - z, 0.05)


@dataclass(frozen=True)
class Hoop:
    """A round wire bent to a ring that lies in the piece's plane."""
    centre: tuple
    radius: float
    wire: float

    @cached_property
    def box(self) -> np.ndarray:
        r, w = self.radius + self.wire / 2, self.wire / 2
        return np.asarray(self.centre) + np.array([[-r, -r, -w], [r, r, w]])

    def distance(self, p: np.ndarray) -> np.ndarray:
        q = p - np.asarray(self.centre)
        return np.hypot(np.hypot(q[:, 0], q[:, 1]) - self.radius, q[:, 2]) - self.wire / 2


@dataclass(frozen=True)
class Placed:
    name: str
    material: str
    outline: tuple | str               # its own points in mm, its length along x, or the name of a cut
    at: np.ndarray
    size: tuple
    deg: float
    dome: float
    facets: tuple
    seat: float

    @property
    def x_axis(self) -> tuple:
        return (float(np.cos(np.radians(self.deg))), float(np.sin(np.radians(self.deg))), 0.0)

    def stone(self) -> export.Stone:
        extra = {'dome_mm': self.dome} | ({'outline': self.outline} if self.outline != 'oval' else {}) | (
            {'facets': self.facets} if self.facets else {})
        return export.Stone('cabochon', self.size, (*self.at, self.seat + 0.01), (0, 0, 1), 'bezel', self.x_axis, self.material, extra)

    def area(self, grow: float = 0.0) -> Polygon:
        p = export.girdle_outline(self.stone(), 160)
        return translate(rotate(Polygon(p).buffer(grow), self.deg, origin=(0, 0)), *self.at)


def rim(outline) -> tuple:
    """The slope cut all round a flat stone over its upright side, as facets: one along each of its straight sides, and where
    it is round one every 20 degrees."""
    p = np.array(outline)
    hull = np.array(orient(Polygon(p).convex_hull).exterior.coords)
    side = np.diff(hull, axis=0)
    long = np.linalg.norm(side, axis=1)
    out = np.degrees(np.arctan2(-side[:, 0], side[:, 1])) % 360
    at = []
    for k in np.argsort(-long):
        if long[k] > 0.25 and all(abs((out[k] - a + 180) % 360 - 180) > 8 for a in at):
            at.append(float(out[k]))
    at.sort()
    for a, b in zip(list(at), at[1:] + [at[0] + 360]):
        n = int(np.ceil((b - a) / 20))
        at += [(a + (b - a) * i / n) % 360 for i in range(1, n)]
    t = float(np.tan(np.radians(RIM_STEEP)))
    return tuple((a, float(RIM_STEEP), round(EDGE + t * float((p @ (np.cos(np.radians(a)), np.sin(np.radians(a)))).max()), 3)) for a in sorted(at))


def own_outline(px, deg: float, soft: float) -> tuple[np.ndarray, tuple, tuple]:
    """(middle, length and width, points with the length along x) of a stone read off the photo: a facetted one with its
    corners rounded by `soft`, a cabochon (soft 0) as one smooth line; each larger by what the gold will cover."""
    area = Polygon(mm(px)).buffer(-soft).buffer(2 * soft).buffer(-soft) if soft else closed(px, 0.01, 90)
    area = rotate(area.buffer(HIDDEN), -deg, origin=(0, 0))
    x0, y0, x1, y1 = area.bounds
    at = np.array(rotate(Point((x0 + x1) / 2, (y0 + y1) / 2), deg, origin=(0, 0)).coords[0])
    line = translate(area, -(x0 + x1) / 2, -(y0 + y1) / 2).simplify(0.01 if soft else 0.0).exterior
    return at, (round(x1 - x0, 2), round(y1 - y0, 2)), tuple((round(x, 3), round(y, 3)) for x, y in list(orient(Polygon(line)).exterior.coords)[:-1])


@lru_cache(maxsize=1)
def placed() -> tuple:
    out = [Placed('centre', 'moonstone', 'oval', mm(OVAL[0]), tuple(round(v / PX_PER_MM + 2 * HIDDEN, 2) for v in OVAL[1]), 0, 1.9, (), COLLET_SEAT)]
    for name, material, deg, dome, soft, px, facets in STONES:
        at, long_wide, outline = own_outline(px, deg, soft)
        facets = tuple((float(to - deg), float(steep), round(dome + ridge * float(np.tan(np.radians(steep))), 3)) for to, steep, ridge in facets if steep)
        if soft:
            facets += rim(outline)
        out.append(Placed(name, material, outline, at, long_wide, deg, dome, facets, SEAT if name.startswith('petal') and name not in ARCHES else SEAT_ABOVE))
    return tuple(out)


@lru_cache(maxsize=1)
def trays() -> tuple:
    """The twelve petals: what the ribs leave of the field between collar and rim."""
    field = closed(FLOWER).buffer(-RIM).difference(crest().buffer(COLLET_FOOT))
    for a, b in RIBS:
        a, b = mm(a), mm(b)
        w = (b - a) / np.linalg.norm(b - a)
        field = field.difference(LineString([a - 1.2 * w, b + 1.5 * w]).buffer(RIB / 2))
    for px in ARCHES.values():
        field = field.difference(LineString(mm(px)).buffer(0.2))
    cells = [c.buffer(-0.6).buffer(0.6) for c in field.geoms if c.area > 1.5]
    for px in ARCHES.values():                                  # nothing is dug outside an arch
        inside = Polygon([*mm(px), mm(MIDDLE)])
        k = int(np.argmax([c.intersection(inside).area for c in cells]))
        cells[k] = cells[k].intersection(inside).buffer(-0.3).buffer(0.3)
    if len(cells) != 12:
        raise ValueError(f'{len(cells)} petals, the photo shows 12')
    return tuple(cells)


def body(lift: float = LIFT) -> tuple:
    """The metal before the seats are cut. lift: how high the lips round the stones stand; 0 once they are pushed over."""
    flower, bud = Mound(closed(FLOWER)), closed(BUD, 0.02)
    leaves = [closed(LEAF_L, 0.02), pointed(LEAF_R, 0.02)]
    stones = {s.name: s for s in placed()}
    work = [Stroke(Pod(flower, 0.0, BELLY, BACK, power=2.2))]
    low = {s.name: s.seat + (0.01 + EDGE + OVER_AT.get(s.name, OVER) if s.facets else HELD_AT.get(s.name, CABOCHON_HELD)) for s in placed()}
    beds = {s.name: Plan(s.area()) for s in placed()[1:]}
    bud_stone = next(s for s in placed() if s.name == 'bud')
    for c in trays():
        s = next(s for s in placed()[1:] if c.contains(Point(s.at)))
        c, name = c.union(s.area(ROOM)), s.name
        work.append(Stroke(Tray(Plan(c), low[name], round=0.42, stone=beds[name], run=RUN, lift=lift), 'cut', 0.24))
    inside = closed(FLOWER).buffer(-0.3)
    for a, b in CRESTED:                                        # one even crest along each rib, from under the collar into the flower's rim
        line = LineString([mm(a), mm(b)]).intersection(inside)
        ends = np.array(line.coords)[[0, -1]]
        r = float(np.clip(min(line.distance(s.area()) for s in placed()) - 0.22, *RIB_R))
        high = float(np.interp(r, RIB_R, RIB_TOP))
        work.append(Stroke(Limb([(*(ends[0] + k * (ends[1] - ends[0])), high - r - 0.05 * k) for k in (0, .33, .67, 1)], r), blend=0.1))
    centre = stones['centre']
    work.append(Stroke(Collet(Plan(centre.area(), 2.6), Plan(crest(), 2.6), tuple(centre.at), -1.2, lift), blend=0.1))
    for px in ARCHES.values():
        work.append(Stroke(Limb([(*at, ARCH_TOP - ARCH_R) for at in mm(px)], ARCH_R), blend=0.25))
    pillows = [closed(PILLOW_L, 0.02), pointed(PILLOW_R, 0.02)]
    for area, pillow, name in zip(leaves, pillows, ('left leaf', 'right leaf')):
        pod = (Stroke(Pod(Mound(area), 0.0, -0.7, BAR, power=4.0, kept=name == 'right leaf')), Stroke(Pod(Mound(pillow), -0.3, -0.7, -2.2, power=2.4, kept=name == 'right leaf'), blend=0.3),
               Stroke(Tray(Plan(area.buffer(-0.3)), low[name], stone=beds[name], run=RUN_ABOVE, lift=lift), 'cut', 0.12))
        work.append(Stroke(pod, blend=LEAF_NECK))
    # the bud and the waist under the bead: one body, the waist as deep as the bud's back and running into it
    x, neck, bead = mm((979, 0))[0], mm((0, 752))[1], mm((0, 680))[1]
    waist = Limb([(x, mm((0, y))[1], z) for y, z, *_ in WAIST], [(wide, deep) for *_, wide, deep in WAIST], (1.0, 0.0, 0.0), 2.4)
    saddle = Limb([(x, mm((0, y))[1], z) for y, z, *_ in SADDLE], [(wide, deep) for *_, wide, deep in SADDLE], (1.0, 0.0, 0.0))
    drop = (Stroke(Pod(Mound(bud), 0.2, -0.7, -2.7, round=0.5, power=2.1)), Stroke(saddle, blend=0.8))
    pod = (Stroke(drop), Stroke(waist, blend=WAIST_R),
           Stroke(Tray(Plan(closed(BUD_TRAY, 0.02)), low['bud'], 0.2, 0.35, stone=beds['bud'], run=RUN_ABOVE, lift=lift), 'cut', 0.3))
    work.append(Stroke(pod, blend=BUD_NECK))
    foot = bud_stone.area(ROOM + 0.03).intersection(Point(0, mm((0, 950))[1] - 20).buffer(20, 1, cap_style=3))     # the flower's rim stands back from the bud's foot, for the pusher
    work.append(Stroke(Tray(Plan(foot), low['bud'], round=0.3, stone=beds['bud'], run=RUN_ABOVE, lift=lift), 'cut', 0.15))
    # the bead: a worn block, a narrow upright diamond on each face
    a, b, c = 1.25, 1.55, 1.5                     # half: across, up, deep
    top = 1.85                                    # its flat top: the cast ring's wire stands 0.3 mm deep in it, with a plain crease
    wide, tall = 1.15, 1.5                         # half the diamond in front
    lean = 0.76                                   # the side flats are wide enough to carry a whole plate each
    square = [((x + s * a, bead, STEM_Z), (s, 0, 0)) for s in (1, -1)] + [((x, bead, STEM_Z + s * c), (0, 0, s)) for s in (1, -1)]
    square += [((x + i * 0.84 * 1.62, bead - 0.84 * b, STEM_Z), (i, -1, 0)) for i in (1, -1)]
    square += [((x + i, bead + top, STEM_Z), (i, 1, 0)) for i in (1, -1)]
    corner = [((x + i * wide, bead, STEM_Z + k * c), (i / wide, j / tall, k * lean)) for i in (1, -1) for j in (1, -1) for k in (1, -1)]
    box = np.array([[x - a, bead - b, STEM_Z - c], [x + a, bead + top, STEM_Z + c]])
    flat = forms.Half((x, bead + top, STEM_Z), (0, 1, 0), box)
    work.append(Stroke((Stroke(Facets(square + corner, 0.4, box)), Stroke(flat, 'keep', 0.1)), blend=0.3))
    for i in (1, -1):                             # a low round plate on each side, as the front view shows it on the right
        work.append(Stroke(Ball((x + i * (a - 0.05), bead, STEM_Z), (0.4, 1.05, 1.05)), blend=0.02))
    work.append(Stroke(Hoop((*EYE_AT, STEM_Z), EYE_R, EYE_WIRE), blend=0.06))
    work.append(Stroke(Ball((*mm((978, 1664)), -1.0), (0.66, 0.55, 0.5), power=3.2), blend=0.08))       # the peg at the flower's foot
    return tuple(work)


def pocket() -> trimesh.Trimesh:
    """What the light one leaves out: a pocket behind the large stone, open through a round hole in that stone's seat. The
    closed back the museum shows stays closed, and the stone covers the only opening."""
    bed = placed()[0].area()
    room = Tray(Plan(bed.buffer(POCKET_WIDER)), BACK + WALL + DOMED, POCKET_TOP, 0.0, 0.5)
    lid = forms.Half((0, 0, POCKET_TOP), (0, 0, 1), np.array([[-9, -9, BACK], [9, 9, POCKET_TOP]]))
    neck = Tray(Plan(bed.buffer(-LEDGE)), BACK + WALL + DOMED, COLLET_SEAT, 0.0, 0.5)
    end = forms.Half((0, 0, 0.6), (0, 0, 1), np.array([[-9, -9, BACK], [9, 9, 0.6]]))
    under = (Stroke(room), Stroke(lid, 'keep', 0.4))
    return forms.solid((Stroke(under), Stroke(neck, blend=0.2), Stroke(end, 'keep', 0.05)), 0.05)


def gold_behind(man: m3d.Manifold, room: m3d.Manifold) -> float:
    """The thinnest gold between the pocket and the closed back, mm."""
    air = m3d.Manifold.cube((30, 30, 4), True).translate((0, 0, BELLY - 2.5)) - man
    return float(room.min_gap(air, 2.0))


def seats_cut(man: m3d.Manifold) -> m3d.Manifold:
    for s in placed():
        pose = seats.frame_at((*s.at, s.seat), (0, 0, 1), s.x_axis)
        man -= seats.place(seats.flat_seat_cutter(s.outline, *s.size, 4), pose)
    return man


def pressed(man: m3d.Manifold) -> m3d.Manifold:
    """The same gold with every stone in and the edge round it pushed onto its slope, for the pictures. man: the
    gold without its raised lips, which are what is pushed over: no more gold is shown than is cast."""
    for s in placed():
        inside = m3d.CrossSection([list(p) for p in [np.array(orient(s.area(-CENTRE_HIDDEN if s.name == 'centre' else -HIDDEN)).exterior.coords)[:-1].tolist()]])
        man -= m3d.Manifold.extrude(inside, 4).translate((0, 0, s.seat + 0.01))
        gem = seats.trimesh_to_manifold(export.gem_mesh(s.stone(), 160))
        grow = 1 + 0.03 / min(s.size)                  # a hair of air, as a real stone has: gold on its very faces draws it black
        base = np.array([*s.at, s.seat + 0.01])
        man -= gem.translate(tuple(-base)).scale((grow, grow, grow)).translate(tuple(base - (0, 0, 0.01)))
    return man


def hanging_ring() -> trimesh.Trimesh:
    """The loose ring, fallen to one side as the photo shows it; soldered shut after it is threaded."""
    ring = trimesh.creation.torus(HANG_R, HANG_WIRE / 2, major_sections=160, minor_sections=48)
    along, out = np.radians(HANG_LIES), np.radians(HANG_TURNED)
    u = np.array([np.cos(along), np.sin(along), 0.0])
    v = np.cos(out) * np.array([0, 0, 1.0]) + np.sin(out) * np.array([-u[1], u[0], 0.0])
    pose = np.eye(4)
    pose[:3, :3] = np.column_stack([u, v, np.cross(u, v)])
    room = EYE_R - EYE_WIRE / 2 - HANG_WIRE / 2 - 0.2
    pose[:3, 3] = np.array([*EYE_AT, STEM_Z]) + (HANG_R - room) * u
    return ring.apply_transform(pose)


def leaf_wall() -> float:
    """The thinnest gold between a leaf's stone and the leaf's own edge, seen from the front, mm."""
    at = {s.name: s.area(seats.FLAT_FIT) for s in placed()}
    return min(edge.exterior.distance(at[name]) for name, edge in (('left leaf', closed(LEAF_L, 0.02)), ('right leaf', pointed(LEAF_R, 0.02))))


def hold(metal: trimesh.Trimesh) -> tuple:
    """What holds each stone, measured on the gold as cast every 4 degrees round it: bench.held's share of the way round, and
    the least height of the gold over the stone's edge, 0.05 mm outside its seat."""
    out = []
    for s, row in zip(placed(), held.lips(metal, [s.stone() for s in placed()])):
        line = s.area(seats.FLAT_FIT + 0.05).exterior
        at = np.array([[*line.interpolate(t, normalized=True).coords[0], 5.0] for t in np.linspace(0, 1, 90, endpoint=False)])
        top = 5.0 - rays.first_hit(metal, at, np.tile((0.0, 0.0, -1.0), (len(at), 1)))[0]
        least = float(top.min()) - (s.seat + 0.01 + (EDGE if s.facets else 0.0))
        if row['held_share'] < 1 or least < 0.15:
            raise ValueError(f"{s.name}: gold over {row['held_share']:.0%} of its edge, {least:.2f} mm at the least")
        out.append(f'{s.name} {least:.2f}')
    return tuple(out)


def leans(shut: trimesh.Trimesh) -> dict:
    """How far the gold, pushed over, leans in over each stone's widest line: the least of 90 places round it, mm. Looked at
    straight from above: where gold stands over the stone, the ray ends on it, else it falls to the seat."""
    out, deep = {}, np.arange(0.0, 0.3, 0.005)
    for s in placed():
        ring = orient(s.area()).exterior
        t = np.linspace(0, ring.length, 90, endpoint=False)
        p, q = (np.array([ring.interpolate((v + d) % ring.length).coords[0] for v in t]) for d in (-0.01, 0.01))
        along = (q - p) / np.linalg.norm(q - p, axis=1)[:, None]
        at = ((p + q) / 2)[:, None] + deep[None, :, None] * np.stack([-along[:, 1], along[:, 0]], 1)[:, None]
        at = np.c_[at.reshape(-1, 2), np.full(at.size // 2, 5.0)]
        top = 5.0 - rays.first_hit(shut, at, np.tile((0.0, 0.0, -1.0), (len(at), 1)))[0].reshape(len(t), -1)
        over = top > s.seat + 0.15
        out[s.name] = float((deep[-1] if over.all() else np.where(over, deep, 0.0).max(1).min()))
    least = {k: LEAN_CENTRE if k == 'centre' else LEAN_SMALL for k in out}
    low = {k: round(v, 3) for k, v in out.items() if v < least[k]}
    if low:
        raise ValueError(f'set, the gold leans too little over the widest line of {low}; least {LEAN_CENTRE} and {LEAN_SMALL}')
    return out


def remarks(light: bool, held_by: tuple, not_drawn: float, lean: dict) -> tuple:
    """What the workshop and the stone dealer are told; the stones are counted, not typed."""
    kinds = {}
    for s in placed():
        name = {RUBY: 'ruby', FLAT: 'natural diamond'}.get(s.material, 'milky moonstone')
        cut = f'flat back, slanting facets (polki), its upright side only {EDGE:g} mm and a rim sloping {RIM_STEEP} degrees all round above it' if s.facets else 'cabochon, flat back'
        kinds[f'{name}, {cut}'] = kinds.get(f'{name}, {cut}', 0) + 1
    stones = '; '.join(f'{n} x {what}' for what, n in kinds.items())
    ring = 2 * HANG_R + HANG_WIRE
    under, wide = COLLET_SEAT - BACK, placed()[0].size[0]
    return (
        f'bought, not cast: 1 round jump ring 18k yellow, wire {HANG_WIRE:g} mm, {ring:.2f} mm outside; thread it through the '
        'cast ring and solder it shut before any stone is set: no flame comes near the stones',
        f'stones, {len(placed())} in all: {stones}',
        f'"own outline": no two alike. Cut each stone to its body in the 3DM; the seats leave {seats.FLAT_FIT:g} mm all round. '
        'If stones are bought first, send their outlines and the seats are cut to them',
        'under every clear stone: a bright polished floor or silver foil, or it looks grey',
        'setting: lay each flat back in its seat, push the edge of the gold all round down onto the stone\'s slope, then burnish it '
        'smooth into the tray; no second line stays beside the stone. '
        f'A lip {LIFT:g} mm high and {LIFT_WIDE:g} mm wide ({CENTRE_LIFT_WIDE:g} round the large stone) is cast round every stone for it',
        'AS CAST NO STONE IS HELD: every lip stands open and the setter closes it. Measured on the piece as set, at 90 places round each stone, the gold '
        f'leans in over the widest line by at least {lean["centre"]:.2f} mm at the large stone and {min(v for k, v in lean.items() if k != "centre"):.2f} mm at the small ones, all the way round',
        f'the pictures with the stones set show {not_drawn:.1f} mm3 less gold than is cast, about {not_drawn / len(placed()):.2f} a stone: the part of each lip that the '
        'burnisher spreads thin into the tray is not drawn. No gold is taken away, the weight is the casting\'s',
        'room is tight beside the stones: a pusher 0.5 mm across the tip has 0.05 to 0.1 mm to spare at the fifteen small ones, so take one of '
        '0.3 mm there. Set the small stones first and the large one last',
        'gold for it, measured on the piece as cast every 4 degrees: it stands higher than the edge of every stone all the way round. '
        'Least height over the edge, mm: ' + ', '.join(held_by),
        (f'light one: before the large stone closes the pocket behind it, wash the pocket out, dry it warm and look inside. Print the wax: '
         f'a rubber mould cannot leave a pocket {wide + 2 * POCKET_WIDER:.1f} mm wide through its {wide - 2 * LEDGE:.1f} mm mouth. The caster feeds '
         'the ring of gold round the pocket on its own, from the back, in two places: between the large stone and the rubies at 8 and at 10 o\'clock. Thin gold all round cuts it off' if light else
         f'solid: up to {under:.1f} mm of gold under the large stone, the thickest place: feed it from behind, a sprue on the middle of the dome, and polish the dome after'),
        f'the gold beside the leaves\' stones is {leaf_wall():.2f} mm at its thinnest: ask the caster before pouring',
        'chain, not on the photo and not in the weights: a bought 18k chain passes the loose ring '
        f'({ring - 2 * HANG_WIRE:.1f} mm inside); ask its length and its widest end part before paying',
        f'depth {COLLET_TOP - BACK:.1f} mm without the stones, the museum says 3: the collar stands {COLLET_TOP:.1f} mm over the face to hold the large stone; '
        'the old gold is worn and no side view exists',
        'the back stays plain and closed as the museum shows it; polish the domes, leave the trays bright. '
        'The collar\'s rim: one pass of fine paper before the polish, no more, so that its facets stay')


def camera():
    return facing(PHOTO, 1 / PX_PER_MM, MIDDLE, dist=600)


def build(photo, light: bool = False) -> Piece:
    own_photo(photo, PHOTO_MARK)
    drawn = seats.trimesh_to_manifold(forms.solid(body(), STEP))
    man, shut = seats_cut(drawn), pressed(seats.trimesh_to_manifold(forms.solid(body(PUSHED), STEP)))
    if light:
        room = seats.trimesh_to_manifold(pocket())
        behind = gold_behind(man, room)
        if behind < WALL - 0.02:
            raise ValueError(f'{behind:.2f} mm of gold behind the pocket, {WALL:g} drawn')
        man, shut = man - room, shut - room
    # the seats' cuts leave edges of under a millionth of a mm, which close up when the file is written: they go first
    man, shut = (seats.as_one(m).simplify(1e-4) for m in (man, shut))
    if shut.volume() > man.volume():
        raise ValueError(f'set, it shows {shut.volume() - man.volume():.2f} mm3 more gold than is cast')
    metal, as_set = seats.manifold_to_trimesh(man), seats.manifold_to_trimesh(shut)
    stones = [s.stone() for s in placed()]
    order = checklist.Order('pendant', '18k', 'yellow', design='met447021', stone='diamond_natural',
                            bail=Bail((*EYE_AT, STEM_Z), 'Z', HANG_WIRE), length_mm=31.0,           # the cast part alone
                            **({'wall_mm': RIM_WALL, 'hollow': f'pocket behind the large stone, {WALL:g} mm of gold behind it; the {RIM_WALL:g} mm are the rims beside the stones, as in the standard one'} if light else {}))
    neck.check(metal, {k: [(*mm(p[:2]), p[2]) for p in ends] for k, ends in WAYS.items()}, JOINT, reach=1.0)
    cam = camera()
    shown = trimesh.util.concatenate([metal, hanging_ring()])
    cam = replace(cam, overlap=look.outline(photo, cam, shown)['overlap'])
    return Piece(metal, stones, order, cam, [ReadStones('centre', 'cabochon', 1, stones[0].dims[0]),
                                                  ReadStones('accent', 'cabochon', 15, 3.0)],
                 findings=(('jump ring', hanging_ring()),), as_set=as_set, remarks=remarks(light, hold(metal), metal.volume - shut.volume(), leans(as_set)),
                 built=(('head.bezel', 16), ('petal tray', 12), ('collar', 1), ('leaf', 2), ('bud', 1), ('bead', 1), ('ring', 2)))


if __name__ == '__main__':
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) > 3:                  # a coarser grid, for a quick look
        STEP = float(sys.argv[3])
    piece = build(sys.argv[1])
    print(piece.metal.is_watertight, piece.metal.body_count, piece.metal.extents, piece.metal.volume, piece.metal.volume * .0155)
    piece.metal.export(out / 'm.stl')
    look.beside_photo(sys.argv[1], piece, out / 'views', views=('photo', 'under') if len(sys.argv) > 3 else look.VIEWS, size=1400)[0].save(out / 'sheet.png')
