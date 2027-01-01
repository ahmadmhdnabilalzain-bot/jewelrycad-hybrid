"""The feathers on the front of the neck, each read off the photo by hand.

Mostly enamel, as in the photo: long drops lying close, each in a narrow gold rim that is drawn outwards from the cell.
Places are pixels of the neck's crop (it starts at shown 730, 890; one crop pixel is 290 / 1400 shown px).
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.ndimage import gaussian_filter
from scipy.spatial.distance import cdist

import seats
from bench import feathering
from frame import PX_PER_MM, mm

CROP = (730.0, 890.0, 290 / 1400)
G, R, B, Y = (f'enamel_{c}' for c in ('green', 'red', 'blue', 'yellow'))
# every feather as it shows, traced: slim, pointed at both ends, no two alike in width or lean.
# Five more show as slivers at the neck's edges and beside the upper red one, too narrow for a cell between two rims: they stay gold
CELLS = [
    (R, (261, 770), (266, 800), (269, 870), (262, 895), (240, 945), (210, 992), (200, 975), (205, 925), (226, 860), (244, 805)),
    (G, (322, 812), (345, 830), (362, 855), (375, 882), (372, 908), (350, 945), (325, 985), (284, 1022), (275, 1000), (277, 960), (287, 920), (298, 880), (308, 838)),
    (G, (420, 806), (446, 815), (470, 835), (485, 855), (480, 888), (465, 922), (445, 955), (418, 990), (405, 965), (398, 928), (380, 918), (374, 890), (385, 850), (400, 822)),
    (R, (540, 848), (562, 862), (584, 878), (580, 905), (563, 945), (540, 988), (526, 985), (510, 955), (490, 942), (478, 918), (490, 895), (506, 870)),
    (G, (648, 864), (668, 872), (682, 895), (692, 932), (680, 955), (660, 980), (630, 984), (610, 972), (603, 945), (606, 910), (620, 884)),
    (G, (728, 768), (743, 778), (749, 802), (748, 850), (738, 880), (714, 898), (700, 880), (692, 850), (697, 810), (708, 785)),
    (G, (754, 884), (770, 890), (782, 908), (786, 940), (783, 980), (770, 1008), (742, 1024), (730, 1005), (726, 970), (730, 926)),
    (G, (868, 884), (888, 900), (896, 930), (893, 965), (885, 1010), (875, 1048), (862, 1076), (852, 1040), (843, 990), (840, 935), (850, 905)),
    (G, (950, 862), (961, 882), (958, 920), (950, 970), (945, 1010), (934, 1054), (924, 1030), (915, 990), (904, 940), (906, 908), (926, 880)),
    (G, (194, 1004), (190, 1040), (178, 1076), (156, 1116), (132, 1150), (92, 1196), (88, 1180), (102, 1146), (126, 1090), (152, 1044)),
    (G, (268, 962), (282, 1006), (276, 1060), (264, 1096), (236, 1128), (210, 1158), (182, 1184), (178, 1160), (190, 1126), (204, 1088), (214, 1040), (234, 994)),
    (Y, (378, 998), (398, 1018), (400, 1050), (385, 1090), (355, 1130), (325, 1170), (303, 1194), (298, 1152), (305, 1090), (316, 1040), (342, 1014)),
    (G, (484, 994), (506, 1010), (526, 1045), (520, 1080), (495, 1125), (466, 1170), (442, 1198), (424, 1184), (412, 1150), (412, 1090), (420, 1045), (446, 1010)),
    (G, (590, 1050), (612, 1066), (627, 1088), (634, 1112), (620, 1150), (600, 1190), (574, 1246), (560, 1230), (549, 1200), (546, 1160), (550, 1100), (566, 1064)),
    (R, (690, 1032), (715, 1050), (735, 1090), (742, 1120), (730, 1160), (715, 1212), (692, 1244), (678, 1232), (665, 1204), (655, 1150), (645, 1120), (655, 1080), (668, 1050)),
    (Y, (812, 1050), (836, 1070), (850, 1100), (848, 1150), (840, 1198), (824, 1232), (806, 1218), (798, 1180), (798, 1110)),
    (G, (902, 1056), (930, 1084), (950, 1120), (956, 1170), (968, 1220), (962, 1258), (947, 1282), (930, 1240), (910, 1190), (890, 1140), (878, 1096)),
    (G, (152, 1166), (160, 1195), (156, 1240), (135, 1272), (100, 1310), (46, 1342), (50, 1305), (80, 1265), (100, 1226)),
    (B, (246, 1168), (290, 1182), (292, 1225), (284, 1260), (236, 1280), (202, 1272), (176, 1256), (210, 1215)),
    (G, (236, 1296), (226, 1320), (200, 1346), (172, 1374), (156, 1364), (153, 1338), (166, 1302), (190, 1298)),
    (G, (398, 1212), (440, 1234), (446, 1266), (426, 1300), (402, 1322), (366, 1338), (344, 1346), (328, 1332), (318, 1310), (336, 1275), (360, 1236)),
    (G, (528, 1186), (546, 1214), (556, 1260), (536, 1300), (516, 1322), (492, 1340), (470, 1350), (460, 1328), (450, 1310), (460, 1260), (480, 1220)),
    (G, (634, 1232), (664, 1242), (680, 1275), (684, 1300), (648, 1322), (612, 1308), (602, 1272), (610, 1242)),
    (G, (764, 1236), (792, 1246), (812, 1275), (808, 1320), (795, 1355), (772, 1398), (752, 1376), (738, 1330), (728, 1285), (742, 1246)),
    (G, (872, 1220), (906, 1236), (930, 1275), (938, 1320), (926, 1370), (896, 1420), (878, 1410), (862, 1380), (855, 1320), (850, 1265)),
    (G, (952, 1380), (973, 1398), (982, 1432), (944, 1456), (930, 1440), (934, 1410)),
    (R, (974, 1240), (1000, 1254), (1021, 1285), (1046, 1320), (1056, 1360), (1058, 1398), (1032, 1394), (1010, 1370), (985, 1325), (964, 1285)),
]
# the gold between them, traced too: torn teeth of uneven length along the upper edge, tongues between the feathers, and the
# fringe along the lower edge. It lies over the feathers' rims and carries the graver's lines
TEETH = [
    ((236, 640), (262, 640), (264, 720), (256, 770), (240, 830), (224, 862), (230, 760)),
    ((266, 650), (298, 650), (296, 720), (278, 752), (266, 735)),
    ((301, 655), (318, 660), (332, 760), (344, 806), (318, 812), (302, 770)),
    ((320, 655), (396, 665), (398, 740), (391, 800), (376, 880), (348, 812), (328, 755)),
    ((400, 670), (424, 680), (440, 800), (414, 776), (402, 730)),
    ((427, 675), (500, 670), (492, 750), (478, 815), (462, 830), (442, 780)),
    ((502, 665), (540, 655), (556, 730), (566, 800), (560, 852), (524, 830), (506, 760)),
    ((752, 740), (786, 745), (792, 830), (800, 884), (776, 880), (754, 850)),
    ((788, 745), (868, 770), (866, 835), (846, 885), (822, 926), (802, 880)),
    ((870, 768), (894, 775), (894, 860), (884, 892), (868, 866)),
    ((897, 775), (972, 805), (946, 850), (904, 908), (898, 870)),
]
FRINGE = [
    ((92, 1330), (96, 1390), (60, 1420), (-10, 1462), (-10, 1380), (44, 1346)), ((142, 1326), (152, 1350), (166, 1410), (112, 1426), (130, 1372)),
    ((304, 1278), (318, 1332), (340, 1374), (250, 1392), (168, 1416), (200, 1356), (240, 1316)), ((446, 1290), (454, 1350), (460, 1404), (350, 1398), (404, 1340)),
    ((600, 1272), (604, 1320), (584, 1380), (560, 1420), (470, 1420), (510, 1352), (556, 1270)), ((650, 1322), (684, 1330), (664, 1400), (640, 1440), (590, 1430), (574, 1380), (604, 1324)),
    ((700, 1300), (736, 1350), (766, 1404), (730, 1450), (680, 1440), (690, 1370)), ((818, 1284), (850, 1320), (860, 1390), (880, 1450), (776, 1450), (800, 1360)),
    ((936, 1330), (948, 1376), (930, 1444), (970, 1480), (890, 1470), (910, 1400)), ((962, 1296), (1010, 1376), (1054, 1410), (1060, 1500), (1010, 1480), (984, 1400)),
]
# the two flaps folded over the pearl that meet in the V under the beak
FLAPS = [((560, 628), (604, 640), (634, 690), (628, 768), (606, 838), (580, 772), (556, 700)),
         ((700, 640), (652, 640), (626, 690), (624, 768), (614, 838), (656, 782), (690, 710))]
RIM_MM = 0.245                                           # gold round a cell; drawn 0.22 left 0.236 standing, 0.25 is asked between two
PART_MM = 0.20                                           # the cut between two teeth of bare gold
LAP_MM = 0.035                                           # the chased gold stays this far off the enamel
FULL_MM = 0.07                                           # a cell is cut so much wider each side than it is traced: the relief's soft edges take that again
AT = (0.0, 0.18, 0.42, 0.72, 1.0)                        # where along a feather its two sides are read off the trace
ROOM = 0.50                                              # so much wider than its trace a cell may grow where nothing is beside it
ASIDE_MM = 0.12                                          # so far at most a cell moves from where it is traced
TONGUE_MM = 0.55                                         # the gold of a feather runs on past its enamel and laps the row below
FAIR_MM = 0.10                                           # no spur narrower than twice this stays where a tongue is cut by its neighbours
BROAD_PX, BROAD_PITCH_PX = (34, 130), (28, 70)           # the plain gold under all of it: few edges, long lines


def shown(x, y) -> np.ndarray:
    return np.array([CROP[0] + x * CROP[2], CROP[1] + y * CROP[2]])


def _rooted(flow, line: np.ndarray) -> np.ndarray:
    """The outline begun at its root, the end the feathers grow from."""
    way = flow(line.mean(0)[None])[0]
    return np.roll(line, -int((line @ way).argmin()), axis=0)


class _Feather:
    """A trace made fair: a middle line and two sides, each one smooth curve through what the trace says at AT; pointed at both ends."""

    def __init__(self, flow, trace):
        line = np.array([shown(*p) for p in trace])
        way = flow(line.mean(0)[None])[0]
        i, k = np.unravel_index((0.4 * cdist(line, line) + np.abs(np.subtract.outer(line @ way, line @ way))).argmax(), (len(line),) * 2)
        self.root, self.tip = (line[i], line[k]) if (line[k] - line[i]) @ way > 0 else (line[k], line[i])
        self.short = 0.0
        long = np.linalg.norm(self.tip - self.root)
        axis = (self.tip - self.root) / long
        self.aside = np.array([-axis[1], axis[0]])
        shape, sides = feathering._shape(line), []
        for at in AT[1:-1]:                                             # the mean reach of a short stretch: no nick of the trace is followed
            a, b = (self.root + (at + d) * long * axis for d in (-0.07, 0.07))
            far = 400 * self.aside
            strip = shape ^ feathering._shape(np.array([a - far, b - far, b + far, a + far]))
            off = (np.vstack(strip.to_polygons()) - self.root) @ self.aside
            half = strip.area() / (0.14 * long) / 2
            sides.append(((off.min() + off.max()) / 2, half))
        middle, half = np.array([(0, 0), *sides, (0, 0)]).T
        self.middle, self.half = CubicSpline(AT, middle), PchipInterpolator(AT, half)
        self.long, self.wide = long, 1.0

    def line(self, more_px: float = 0.0, on_px: float = 0.0) -> np.ndarray:
        """Its outline from the root round; more_px: wider each side; on_px: the tip drawn out."""
        t = np.linspace(0, 1, 30)
        half = (np.maximum(self.half(t), 0) + more_px * np.sqrt(4 * t * (1 - t))) * self.wide
        root, tip = self.root + self.short * (self.tip - self.root), self.tip - self.short * (self.tip - self.root)
        tip = tip + on_px * (tip - root) / np.linalg.norm(tip - root)
        spine = root + t[:, None] * (tip - root) + self.middle(t)[:, None] * self.aside
        return np.vstack([spine + half[:, None] * self.aside, (spine - half[:, None] * self.aside)[-2:0:-1]])


def _cells(flow) -> list[tuple[str, _Feather]]:
    """(colour, feather). Two cells nearer than the rim move apart a little, grow slimmer and shorter until they are not: no nicks."""
    need, more = (RIM_MM + feathering.STEP_CLEAR_MM) * PX_PER_MM, FULL_MM * PX_PER_MM
    all_ = [(c[0], _Feather(flow, c[1:])) for c in CELLS]
    start = [f.root.copy() for _, f in all_]
    for _ in range(120):
        lines, clear = [f.line(more) for _, f in all_], True
        shapes = [feathering._shape(q) for q in lines]
        for i, (_, a) in enumerate(all_):
            for k, (_, b) in enumerate(all_[:i]):
                gap = 0.0 if not (shapes[i] ^ shapes[k]).is_empty() else cdist(lines[i], lines[k]).min()
                if gap >= need:
                    continue
                clear = False
                apart = lines[i].mean(0) - lines[k].mean(0)
                apart = 0.1 * (need - gap) * apart / np.linalg.norm(apart)
                for f, way, home in ((a, apart, start[i]), (b, -apart, start[k])):
                    if np.linalg.norm(f.root + way - home) < ASIDE_MM * PX_PER_MM:
                        f.root, f.tip = f.root + way, f.tip + way
                    along = abs(apart @ (f.tip - f.root)) / np.linalg.norm(apart) / np.linalg.norm(f.tip - f.root)      # 1: one below the other
                    f.wide *= 1 - 0.01 * (1 - along)
                    f.short += 0.003 * along
        if clear:
            for _ in range(60):                                             # where there is room the feathers fill it, all in step, as in the photo
                for i, (_, f) in enumerate(all_):
                    others = np.vstack([q for k, q in enumerate(lines) if k != i])
                    for what, by, most in (('wide', 0.01, 1.0 + ROOM), ('short', -0.003, -0.10)):
                        was = getattr(f, what)
                        if (was + by - most) * by < 0:
                            setattr(f, what, was + by)
                            now = f.line(more)
                            gap = cdist(now, others)
                            if gap.min() < need:                            # one side touches: it may slide to the open one
                                a, b = np.unravel_index(gap.argmin(), gap.shape)
                                slide = (now[a] - others[b]) / gap.min() * (need - gap.min() + 0.05)
                                f.root, f.tip = f.root + slide, f.tip + slide
                                if np.linalg.norm(f.root - start[i]) > ASIDE_MM * PX_PER_MM * 1.5 or cdist(f.line(more), others).min() < need:
                                    f.root, f.tip = f.root - slide, f.tip - slide
                                    setattr(f, what, was)
                    lines[i] = f.line(more)
            return all_
    raise ValueError(f'collar: feathers {i} and {k} of the neck are traced over each other')


def front(flow) -> list:
    """(material or None, outline in shown px), upper ones first: the chased gold over the feathers' rims, never on the enamel."""
    cells, more = _cells(flow), FULL_MM * PX_PER_MM
    drawn = [feathering._shape(f.line(more)) for _, f in cells]
    off = feathering._grown(sum(drawn, m3d.CrossSection()), LAP_MM * PX_PER_MM)
    out = [(None, np.array([shown(*p) for p in flap])) for flap in FLAPS]
    for line in (*TEETH, *FRINGE):
        bare = feathering._shape(np.array([shown(*p) for p in line])).offset(-(PART_MM / 2 if line in TEETH else 0.0) * PX_PER_MM, m3d.JoinType.Miter, 4.0)
        left = [c for c in (bare - off).decompose() if c.area() > (0.15 * PX_PER_MM) ** 2]
        out += [(None, _rooted(flow, np.array(max(c.to_polygons(), key=len)))) for c in left]
    for (colour, feather), cell in zip(cells, drawn):
        line = np.array(max(feathering._grown(cell, RIM_MM * PX_PER_MM).to_polygons(), key=len))
        out.append((colour, _rooted(flow, line)))
        tongue = feathering._shape(feather.line(more + 0.6 * RIM_MM * PX_PER_MM, TONGUE_MM * PX_PER_MM)) - (off - feathering._grown(cell, LAP_MM * PX_PER_MM))
        fair = FAIR_MM * PX_PER_MM
        tongue = feathering._grown(feathering._grown(tongue, -fair), fair)
        out.append((None, _rooted(flow, np.array(max(max(tongue.decompose(), key=lambda c: c.area()).to_polygons(), key=len)))))
    box = np.array([shown(*p) for p in ((-60, 600), (1180, 600), (1180, 1560), (-60, 1560))])
    out += [(None, q) for q in feathering.rows(box, BROAD_PX, BROAD_PITCH_PX, (), flow)]
    return out


# the collar's upper edge as it shows, left to right: uneven, and scooped to a lip under the beak
EDGE = [(150, 648), (236, 652), (300, 670), (392, 682), (482, 682), (532, 656), (590, 664), (648, 660), (692, 664), (742, 676), (800, 724),
        (880, 770), (968, 806), (1100, 850)]
# the torn edge: broad folded tongues, round at the top, three deep cuts between them and the rest shallow: (where, how deep)
CUTS = [(264, 14), (332, 20), (398, 24), (501, 62), (745, 22), (788, 56), (869, 20), (922, 26)]
CUT_PX = 34                                              # half the width over which a cut runs out into the tongues beside it
CALM_DEEP, CALM_TIPS = 0.20, 8                           # behind, where no photo shows it: low even tips, mm deep, so many in the half round
RIM_AT = ((2.63, 0.64), (2.75, 3.02))                    # the collar's oval at its top: middle (x, z) and half width, half depth, mm
CUP_FROM, CUP_UP, CUP_HIGH = 0.90, 0.9, 1.5              # from this share of the oval inwards, how steep, how much at most (mm): the peg never shows
REACH, CELL = 5.0, 0.05                                  # the cut's half size and its grid, mm


def _height(x: np.ndarray, z: np.ndarray) -> np.ndarray:
    """How high the collar may stand at (x, z), mm: the edge goes round the collar and its tips run in to the middle, so none
    of them is a flute that goes straight through."""
    (cx, cz), (a, b) = RIM_AT
    turn = np.arctan2((z - cz) / b, (x - cx) / a)
    at, high = np.array(EDGE, float).T
    round_ = cx + a * np.cos(turn)                                                            # where this tip stands on the rim, seen from the front
    crop = (round_ - mm(*shown(0, 0))[0]) / (mm(*shown(1, 0))[0] - mm(*shown(0, 0))[0])
    edge = np.interp(crop, at, high)
    torn = np.max([deep * np.clip(1 - np.abs(crop - c) / CUT_PX, 0, 1) ** 2 for c, deep in CUTS], axis=0)
    per_px = mm(*shown(0, 0))[1] - mm(*shown(0, 1))[1]
    base = mm(*shown(0, 0))[1] - per_px * edge
    front, behind = per_px * torn, CALM_DEEP * np.sin(CALM_TIPS * turn) ** 2
    side = np.clip(0.5 + np.sin(turn) / 0.5, 0, 1)                                            # the two run into each other at the sides
    off = np.hypot((x - cx) / a, (z - cz) / b)
    cup = CUP_UP * np.maximum(CUP_FROM - off, 0) * (a + b) / 2                                # inside the tips the cup rises to carry the pearl
    return base - (side * front + (1 - side) * behind) + np.minimum(cup, CUP_HIGH)


def above() -> m3d.Manifold:
    """All that would stand over the collar's upper edge: cut off before the pearl's bed."""
    (cx, cz), _ = RIM_AT
    n = int(2 * REACH / CELL) + 1
    x, z = (c + np.linspace(-REACH, REACH, n) for c in (cx, cz))
    X, Z = np.meshgrid(x, z, indexing='ij')
    low = np.stack([X, gaussian_filter(_height(X, Z), 0.8), Z], -1).reshape(-1, 3)
    top = low.copy()
    top[:, 1] = low[:, 1].max() + 6
    i = np.arange(n * n).reshape(n, n)
    a, b, c, d = (q.ravel() for q in (i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]))
    floor = np.vstack([np.c_[a, b, c], np.c_[a, c, d]])
    rim = np.r_[i[:-1, 0], i[-1, :-1], i[:0:-1, -1], i[0, :0:-1]]
    on = np.roll(rim, -1)
    k = n * n
    faces = np.vstack([floor, floor[:, ::-1] + k, np.c_[rim, rim + k, on + k], np.c_[rim, on + k, on]])
    solid = trimesh.Trimesh(np.vstack([low, top]), faces, process=False)
    solid.fix_normals()
    return seats.trimesh_to_manifold(solid)
