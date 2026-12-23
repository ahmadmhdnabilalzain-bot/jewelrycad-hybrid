"""The judges' mends, one form at a time, each a body of its own on the frozen head. Pixels of the photos ('A' view 1, 'B' view 2), mm."""
import numpy as np
from scipy.ndimage import gaussian_filter1d


def oval(middle, a, b, turn, n=60, part=(0, 360)):
    """Pixels round an ellipse: half axes a, b px, `turn` degrees (clockwise in the photo), from and to in degrees."""
    e = np.radians(np.linspace(*part, n))
    c, q = np.cos(np.radians(turn)), np.sin(np.radians(turn))
    x, y = a * np.cos(e), b * np.sin(e)
    return np.stack([middle[0] + c * x - q * y, middle[1] + q * x + c * y], 1)


def egg(s, view, middle, toward, half, lift):
    p, n = s.at(view, middle, lift)
    q, _ = s.at(view, toward, lift)
    return s.egg(p[0], q[0] - p[0], n[0], half)


def line(s, view, px, wide, high, lift, sharp=2.):
    from masses import smooth
    px = smooth(px, 200) if len(px) < 60 else np.asarray(px)
    p, n = s.at(view, px, np.interp(np.linspace(0, 1, len(px)), np.linspace(0, 1, np.size(lift)), np.atleast_1d(lift)))
    return s.band(p, n, wide, high, sharp)


def crease(s, view, px, wide, deep, soft=.1):
    """A cut along pixels, on the solid as the photo's camera meets it."""
    from masses import smooth
    p, n = s.seen(view, smooth(px, 200))
    s.cut(s.band(p, n, wide, deep), soft)


def drop(s, view, middle, toward, half, top, gap=.13, deep=.5):
    """A drop sunk in a groove of its own: `half` mm (long, across, up), its top and the groove's foot in mm over the plain body."""
    s.cut(egg(s, view, middle, toward, (half[0] + gap, half[1] + gap, deep + .4), top + .4), .12)
    s.add(egg(s, view, middle, toward, half, top - half[2]), .07)


def nose(s):
    # one broad round tip
    s.even(s.at('B', (1690, 1925), 0)[0][0], 1.6, .3)
    s.add(egg(s, 'B', (1664, 1880), (1672, 1950), (2.3, 1.6, 1.5), -1.42), .5)
    s.cut(line(s, 'B', [(1688, 1731), (1706, 1758), (1718, 1790), (1725, 1821), (1731, 1848), (1738, 1875), (1737, 1903), (1728, 1926)],
               [.05, .14, .16, .16, .16, .16, .12, .05], [.1, .3, .34, .34, .34, .3, .2, .06], -.22), .2)            # the lip's groove, all the way round it
    s.even(s.at('B', (1640, 1965), 0)[0][0], 1.3, .4)
    s.add(egg(s, 'B', (1676, 1938), (1680, 1960), (1.0, 1.15, 1.0), -.95), .5)
    # the far cheek's nostril: a full oval, a groove round it, the small curl marked off at its lower front
    m, turn = (1665, 1774), 40
    s.cut(line(s, 'B', oval(m, 57, 42, turn), .2, .42, 0), .12)
    s.add(egg(s, 'B', m, (m[0] + 40, m[1] + 34), (1.85, 1.3, 1.1), -.62), .1)
    s.cut(line(s, 'B', [(1663, 1768), (1666, 1784), (1671, 1800), (1682, 1812), (1696, 1816)], .12, .2, [.75, .5, .45, .5]), .12)
    # the near cheek's nostril, with the hollow over it
    m = (934, 350)
    s.cut(line(s, 'A', oval(m, 31, 29, 0), .22, .4, 0), .15)
    s.add(egg(s, 'A', m, (m[0] + 20, m[1] - 12), (1.1, .92, 1.0), -.58), .12)


def horn_ends(s):
    # view 2's horn: its body runs on full to the end, the rim widens into a leaf that wraps the tip, one crease between them
    s.add(egg(s, 'B', (1462, 1770), (1410, 1750), (1.9, 1.05, .9), -.68), .5)
    s.add(line(s, 'B', [(1400, 1838), (1440, 1836), (1476, 1826), (1502, 1808), (1510, 1788), (1503, 1770)], [.3, .5, .65, .62, .5, .2], .32, [-.2, -.16, -.14, -.16, -.2, -.25]), .15)
    s.cut(line(s, 'B', [(1410, 1839), (1435, 1832), (1453, 1819), (1466, 1803), (1480, 1790), (1497, 1780)], .09, .16, [.18, .1, .1, .12, .14, .2]), .2)
    s.cut(line(s, 'B', [(1424, 1732), (1448, 1754), (1474, 1769), (1497, 1780)], .08, .16, [.42, .3, .26, .2]), .2)
    m = 1534, 1772
    drop(s, 'B', m, (m[0] + 4, m[1] + 30), (1.35, .68, .75), -.2)
    # view 1's horn: the same, and its rim, the pale line of view 1
    s.even(s.at('A', (870, 352), -.6)[0][0], .9, .4), s.even(s.at('A', (866, 390), -.6)[0][0], .8, .4)
    s.add(egg(s, 'A', (806, 368), (770, 372), (1.5, 1.15, .9), -.72), .5)
    m = (850, 363)
    drop(s, 'A', m, (m[0], m[1] + 20), (1.0, .62, .75), -.2)
    s.add(line(s, 'A', [(556, 442), (571, 417), (590, 395), (606, 374), (628, 360), (662, 347), (702, 330), (742, 314), (777, 309), (805, 314), (826, 323), (843, 332)],
               [.2, .3, .34, .36, .36, .36, .36, .36, .4, .58, .6, .3], .3, [-.25, -.2, -.18, -.16, -.15, -.15, -.15, -.15, -.15, -.16, -.2, -.3], 2.6), .12)


def far_horn(s):
    s.add(line(s, 'A', [(618, 388), (640, 374), (668, 362), (700, 350)], [.3, .55, .55, .3], .5, -.5), .4)        # no pit between rim and body
    # view 1's horn as view 2 sees it: one full wall from the rim down to the narrow groove beside the crown, a clean leaf tip
    from masses import smooth
    rim, n = s.at('A', smooth([(612, 369), (628, 360), (662, 347), (702, 330), (742, 314), (777, 309), (805, 314), (826, 323), (850, 335)], 200), -.15)
    foot, _ = s.at('B', smooth([(1244, 2028), (1262, 2036), (1300, 2043), (1350, 2041), (1395, 2033), (1430, 2020), (1470, 2006), (1510, 1991), (1546, 1978)], 200), -.75)
    face = np.cross(np.gradient(rim, axis=0), rim - foot)
    face *= np.sign((face * (s.cams['B'].eye - rim)).sum())
    face = gaussian_filter1d(face / np.linalg.norm(face, axis=1, keepdims=True), 12, axis=0, mode='nearest')
    face /= np.linalg.norm(face, axis=1, keepdims=True)
    half = np.minimum(np.linalg.norm(rim - foot, axis=1) / 2, 1.1) * np.clip(np.linspace(0, 1, 200) / .15 + .25, 0, 1)
    s.add(s.band((rim + foot) / 2 + face * .05, face, half[::10] + .1, np.interp(np.linspace(0, 1, 20), [0, .25, .85, 1], [.12, .6, .6, .35]), 2.), .4)
    crease(s, 'B', [(1446, 2022), (1479, 2030), (1506, 2042), (1526, 2048)], [.05, .1, .1, .1], .2)
    crease(s, 'B', [(1526, 2048), (1497, 2066), (1472, 2080)], .1, .2)


def palmette(s):
    # one convex leaf from the oval bead out to its raised edge, which settles on the collar; its upper lobe marked off by one notch
    s.add(line(s, 'B', [(1118, 1984), (1150, 2004), (1185, 2020), (1225, 2034), (1265, 2045), (1300, 2052)], [.5, .8, .95, .95, .8, .4], [.5, .7, .75, .75, .65, .4], -.62), .45)      # the far horn's root
    s.even(s.at('B', (1240, 2030), -.2)[0][0], 1.2, .3)
    s.add(egg(s, 'B', (1118, 1886), (1136, 1926), (2.7, 1.75, .8), -.62), .5)
    s.add(egg(s, 'B', (1122, 1802), (1108, 1816), (1.15, .9, .6), -.45), .4)
    s.add(line(s, 'B', [(1140, 1782), (1116, 1786), (1103, 1799), (1096, 1816)], [.2, .32, .32, .2], .3, [-.35, -.16, -.16, -.3]), .3)
    s.add(line(s, 'B', [(1080, 1832), (1062, 1834), (1057, 1850), (1062, 1876), (1076, 1900), (1096, 1930), (1118, 1957), (1142, 1974), (1168, 1985)],
               [.2, .34, .38, .4, .4, .4, .4, .36, .2], .3, [-.35, -.16, -.12, -.12, -.12, -.12, -.12, -.14, -.35]), .3)
    crease(s, 'B', [(1150, 1766), (1124, 1770), (1105, 1777), (1094, 1790), (1087, 1806), (1084, 1821), (1066, 1820), (1053, 1826), (1046, 1842), (1047, 1862), (1053, 1882), (1064, 1903), (1080, 1924)],
           [.03, .06, .08, .08, .09, .13, .12, .12, .12, .12, .12, .12, .04], [.1, .14, .16, .16, .18, .22, .22, .22, .22, .22, .22, .22, .1], .2)
    crease(s, 'B', [(1084, 1821), (1092, 1829), (1106, 1836)], [.13, .1, .04], [.24, .16, .04], .2)
    drop(s, 'B', (1168, 1903), (1180, 1930), (1.12, .74, .8), .3)


def eye(s):
    # each cheek: a full mound to the valleys round it, drawn out to a point in front; the round ball sunk in it, the lid left standing over it
    s.add(egg(s, 'B', (1226, 1612), (1262, 1636), (2.0, 1.45, 1.1), -.32), .4)
    s.add(line(s, 'B', [(1172, 1640), (1188, 1655), (1218, 1662), (1255, 1664), (1295, 1665), (1334, 1669)], [.2, .4, .5, .5, .34, .1], .4, [-.6, -.45, -.36, -.36, -.46, -.68]), .4)
    s.add(egg(s, 'B', (1219, 1578), (1244, 1582), (1.55, 1.2, 1.0), -.2), .9)                 # it stands over the outline there
    s.add(egg(s, 'A', (654, 487), (672, 462), (1.95, 1.4, 1.0), -.42), .4)
    s.add(line(s, 'A', [(668, 452), (690, 445), (712, 438), (737, 434)], [.5, .5, .32, .06], .4, [-.35, -.35, -.44, -.7]), .3)
    crease(s, 'B', [(1158, 1640), (1163, 1656), (1174, 1669), (1194, 1679), (1220, 1683), (1254, 1684), (1290, 1680), (1326, 1675)], [.05, .12, .14, .14, .14, .14, .12, .04], .22, .2)
    ball(s, 'B', (1233, 1613), (1258, 1616), (.92, .8, .8))
    ball(s, 'A', (663, 487), (672, 480), (.72, .62, .7))


def ball(s, view, middle, toward, half):
    """An eyeball in a socket of its own, on the solid as it is now."""
    p, n = s.seen(view, [middle, toward])
    s.cut(s.egg(p[0], p[1] - p[0], n[0], np.array(half) + [.16, .16, -.1]), .15)
    s.add(s.egg(p[0] - n[0] * (half[2] - .12), p[1] - p[0], n[0], half), .06)


def beads(s):
    # closed drops, each hanging on a tail that leaves the horn's rim (read in the enlarged photo: there is no hole in any of them)
    s.cut(line(s, 'B', [(1192, 1815), (1206, 1812), (1222, 1820), (1232, 1836)], [.15, .3, .3, .15], .3, [-.15, -.1, -.1, -.1]), .3)
    s.add(line(s, 'B', [(1160, 1762), (1168, 1782), (1176, 1804), (1183, 1826), (1192, 1842), (1204, 1853)], [.7, .6, .45, .38, .36, .36], .35, [-.12, -.14, -.15, -.15, -.14, -.12]), .3)
    drop(s, 'B', (1210, 1853), (1228, 1861), (.8, .52, .6), .14)
    s.add(line(s, 'B', [(1250, 2050), (1232, 2030), (1217, 2009), (1211, 1994), (1217, 1984), (1230, 1987)], [.4, .38, .38, .38, .38, .4], .3, [-.15, -.1, -.1, -.1, -.1, -.1]), .3)
    drop(s, 'B', (1233, 1989), (1252, 1994), (.8, .46, .6), .25)
    s.even(s.at('B', (1100, 1620), -.2)[0][0], 1.0, .35)
    drop(s, 'B', (1118, 1638), (1142, 1633), (1.05, .62, .7), .05)          # the knob behind the eye on that cheek
    # view 1: the knob behind the eye, the rim's end curving round under it
    s.add(line(s, 'A', [(571, 417), (556, 440), (546, 464), (543, 486), (548, 505), (560, 514)], [.3, .34, .34, .34, .3, .2], .3, [-.2, -.2, -.22, -.25, -.3, -.4]), .2)
    drop(s, 'A', (582, 492), (586, 512), (.82, .74, .8), -.1)


def mouth(s):
    # a deep oval, its front end drawn up to a corner; on the far cheek the photo shows it further back, nearly edge on
    s.cut(egg(s, 'A', (919, 543), (946, 531), (1.4, .92, .85), .1), .15)
    s.cut(line(s, 'A', [(935, 533), (952, 522), (967, 509)], [.5, .34, .1], [.5, .3, .1], 0), .15)
    s.cut(egg(s, 'B', (1596, 1609), (1622, 1618), (1.4, .8, .8), .1), .15)
    # the jaw's lower front corner eased in
    s.cut(egg(s, 'A', (1006, 572), (1018, 548), (3.2, 7., 2.), 1.6), .6)


def small(s):
    s.even(s.at('B', (1054, 1689), 0)[0][0], 1.15, .45)                       # the nape, quiet
    s.add(line(s, 'A', [(806, 484), (828, 475), (850, 469), (870, 461), (888, 450)], [.3, .34, .32, .24, .08], .3, [-.45, -.3, -.32, -.42, -.62]), .3)     # the second fold runs out long


ORDER = [nose, horn_ends, far_horn, palmette, eye, beads, mouth, small]
LOOK = {'nose': [('A', (870, 240, 1030, 400)), ('B', (1540, 1670, 1800, 2010))],
        'horn_ends': [('A', (740, 280, 900, 430)), ('B', (1390, 1690, 1590, 1870))],
        'far_horn': [('A', (530, 235, 900, 420)), ('B', (1130, 1930, 1620, 2110))],
        'palmette': [('A', (430, 340, 680, 560)), ('B', (980, 1730, 1330, 2090))],
        'eye': [('A', (590, 410, 790, 550)), ('B', (1130, 1530, 1360, 1710))],
        'small': [('A', (720, 400, 940, 560)), ('B', (990, 1590, 1190, 1790))],
        'mouth': [('A', (800, 430, 1060, 640)), ('B', (1500, 1530, 1780, 1720))],
        'beads': [('A', (520, 400, 640, 540)), ('B', (1080, 1590, 1290, 1720)), ('B', (1150, 1770, 1290, 2060))]}
