"""The heights: mm over (+) or under (-) the envelope whose outline is the photos' outline. One number, or several along the line."""

DEPTH = {
    'collar 0': -.4, 'collar 1': -.12, 'collar 1|2': -.42, 'collar 2': -.05, 'collar 2|neck': -.6, 'neck': [-.3, -.12, -.12, -.12, -.12, -.12, -.2], 'neck|belly': [-.75, -.6, -.4, -.3],
    'belly': [-.35, -.05, 0, 0], 'lobe|belly': [-.75, -1.0, -1.0, -.95], 'lobe|eye': [-1.0, -1.1, -1.2, -1.2, -1.15], 'lobe|fold 1': [-1.15, -1.1, -1.0, -.9], ('lobe|fold 1', 'B'): [-.85, -.65, -.6, -.65, -.85],
    'eye|fold 1': [-1.1, -1.1, -.95, -.45, -.3, -.45, -.95, -.95, -.85], 'fold 1': [-.2, .0, .05, .0, -.12, -.25, -.25], ('fold 1', 'B'): -.25, 'fold 1|2': [-.04, -.5, -1.0, -.45, -.3, -.4, -.8, -.6, -.15], 'fold 2': [-.2, 0, 0, -.1, -.2],
    'fold 2|3': [-.65, -1.0, -.85, -.35, -.3, -.4, -.8, -.6], 'border': [-.65, -.65, -.6, -.6, -.55], ('fold 3', 'B'): -.35, 'fold 3': [.05, .15, .18, .15, .15],
    'lobe|crown': [-.8, -.8, -.8, -.85], 'lobe|crown +Z': [-.8, -.8, -.8, -.8], 'lobe|neck': [-.9, -.85, -.85, -.8], 'lobe': [.2, .35, .35, .35, .35, .25], ('lobe', 'A'): [.1, .2, .2, .2, .2, .1], 'lobe|bead': -.6, 'tail curl': [-.35, -.6, -.5],
    'leaf cut 1 +Z': [-.05, -.15, -.12], 'leaf cut 2 +Z': [-.12, -.15, -.1], 'nose|bridge +Z': [-.6, -.6, -.65, -.65], 'leaf cut 1': [-.08, -.22, -.28], 'leaf cut 2': [-.08, -.14, -.16], 'curl': [-.85, -.85, -.9, -.9], 'palmette': [-.95, -.95, -.95, -.9, -.95], 'palmette|crown': -.5,
    'crown': [-.15, 0, 0, 0, -.1], 'nose|bridge': [-.6, -.6, -.6, -.6], 
    'nostril curl': [-.05, -.16, -.16, -.1], 'crown|bridge': -.6, 'palmette crest': [-.05, .15, .2, .2, .15, -.05],
}
# lines that are not in the tracing because no single edge shows there
EXTRA = [
    ('nose|bridge +Z', 'A', 'V', [(888, 308), (901, 320), (906, 342), (917, 362), (935, 376), (957, 380)]),
    ('crown|bridge', 'B', 'V', [(1539, 1824), (1512, 1866), (1503, 1900), (1506, 1935), (1524, 1955), (1541, 1970)]),
]
# the -Z cheek under the reach of view 2, and the jaw's underside: the +Z cheek's lines, mirrored and shifted to meet view 2's
HIDDEN = ['neck', 'neck|belly', 'belly', 'eye|fold 1', 'fold 1', 'fold 1|2', 'fold 2', 'fold 2|3', 'fold 3']
ROUND_THE_END = [('border', .85, .9), ('fold 3', .82, .9)]      # one line from cheek to cheek: this share of view 1's, then of view 2's
JOINED = [(('nose|bridge +Z', 'A', 0), ('nose|bridge', 'B', -1)),
          (('crown|bridge', 'B', -2), ('lobe|crown +Z', 'B', -1)), (('lobe|crown +Z', 'B', -1), ('lobe|fold 1', 'A', -1)), (('palmette', 'B', -1), ('lobe|neck', 'A', 0))]
MEASURED_ONLY = [('lobe|crown', 'A')]           # view 1 shows the lobe's rim there, which hides the valley: view 2 shows it
RINGS = ['collar 1', 'collar 1|2', 'collar 2', 'collar 2|neck']      # even all the way round: one smooth ring through what both photos show
HALVES = {}                          # {name: points}: read in view 2 up to this point, the rest is that half mirrored about the boss
# Whole swellings: everything inside the outline is full, up to a shoulder beside the valleys round it. (name, [(view, px)...], height mm, shoulder mm)
FULL = [
    ('nose', [('B', (1638, 1752)), ('B', (1668, 1748)), ('B', (1700, 1785)), ('B', (1714, 1830)), ('B', (1722, 1870)), ('B', (1718, 1905)), ('B', (1700, 1940)),
              ('A', (975, 312)), ('A', (966, 338)), ('A', (948, 362)), ('A', (926, 362)), ('A', (913, 335)), ('A', (906, 308)),
              ('B', (1632, 1905)), ('B', (1630, 1850)), ('B', (1626, 1790))], .04, .95),
    ('lid', [('A', (622, 475)), ('A', (620, 505)), ('A', (640, 530)), ('A', (664, 528)), ('A', (678, 502)), ('A', (690, 470)), ('A', (715, 440)), ('A', (688, 436)), ('A', (648, 448))], .12, .65),
    ('lid', [('B', (1170, 1625)), ('B', (1178, 1655)), ('B', (1215, 1670)), ('B', (1262, 1668)), ('B', (1318, 1664)), ('B', (1290, 1645)), ('B', (1255, 1612)), ('B', (1240, 1580)),
             ('B', (1205, 1572)), ('B', (1180, 1592))], .2, .65)]
# (name, view, middle px or an oval's two ends, half width mm, its top's height mm, how far its edge lies under its top mm, depth of the valley round it mm)
BALLS = [('eye', 'A', (660, 484), .75, .42, .5, .16), ('eye', 'B', (1228, 1610), .8, .5, .5, .16), ('front bead', 'B', ((1535, 1927), (1549, 1911)), .46, -.42, .14, .1),
         ('palmette boss', 'B', ((1160, 1893), (1176, 1917)), .62, -.16, .26, .08)]
# Rims and rolled ends, each growing out of the form it starts in. (name, view, px, half width mm along it, height mm along it, edge under the top mm, groove beside it mm)
STROKES = [
    ('horn rim', 'B', [(1080, 1692), (1100, 1718), (1130, 1740), (1165, 1764), (1200, 1784), (1250, 1791), (1290, 1797), (1340, 1815), (1390, 1833), (1440, 1845), (1490, 1843), (1526, 1829)],
     [.2, .35, .45, .55, .45, .36, .36, .36, .36, .36, .34, .25], [-.05, -.05, -.05, -.08, -.1, -.12, -.12, -.12, -.12, -.12, -.15, -.3], .1, .09),
    ('horn rim', 'A', [(546, 488), (545, 466), (555, 442), (571, 417), (590, 395), (606, 374), (628, 360), (662, 347), (702, 330), (742, 313), (777, 308), (805, 313), (828, 322), (846, 331)],
     [.2, .3, .34, .36, .4, .45, .42, .36, .36, .36, .36, .36, .36, .22], [-.2, -.08, -.02, .0, .0, .0, .0, .0, .0, .0, -.02, -.04, -.08, -.22], .1, .09),
    ('horn end', 'A', [(585, 452), (566, 468), (557, 488), (563, 508), (580, 517), (595, 509), (596, 494), (583, 488)], [.3, .36, .4, .46, .5, .48, .42, .35], [.0, -.05, -.1, -.1, -.08, -.05, -.02, .0], .35, .16),
    ('horn end', 'B', [(1102, 1690), (1087, 1668), (1088, 1647), (1104, 1634), (1126, 1636)], [.4, .5, .6, .7, .62], [-.05, -.05, -.05, -.05, -.12], .4, .14),
    ('curl', 'B', [(1168, 1776), (1176, 1805), (1181, 1833), (1192, 1854), (1212, 1861), (1230, 1850), (1235, 1832), (1222, 1821), (1208, 1828)],
     [.4, .36, .33, .34, .36, .34, .32, .3, .26], [-.1, -.12, -.14, -.15, -.15, -.15, -.15, -.12, -.1], .28, .16),
    ('curl +Z', 'B', [(1256, 2064), (1236, 2050), (1218, 2026), (1204, 1998), (1204, 1976), (1219, 1970), (1236, 1980), (1240, 1992)], [.3, .38, .38, .34, .34, .36, .42, .42], [-.12, -.1, -.1, -.12, -.12, -.12, -.1, -.1], .28, .14),
    ('tip roll', 'B', [(1500, 1796), (1520, 1802), (1537, 1796), (1541, 1775), (1535, 1752), (1524, 1750), (1526, 1766)], [.25, .3, .36, .4, .4, .36, .36], [-.35, -.36, -.3, -.26, -.26, -.26], .22, .1),
    ('tip roll', 'A', [(818, 372), (836, 380), (854, 376), (860, 358), (852, 342), (840, 344), (844, 356)], [.25, .3, .36, .4, .38, .34, .34], [-.35, -.36, -.3, -.26, -.26, -.26], .22, .1),
    ('hood', 'B', [(1507, 1934), (1509, 1908), (1526, 1886), (1552, 1872), (1576, 1869), (1600, 1870)], [.22, .3, .36, .42, .5, .6], [-.55, -.5, -.44, -.44, -.5, -.72], .14, .03)]
# Soft swellings of a larger form: (view, middle px, half width mm, height mm)
SWELL = [('B', (1645, 1856), 1.0, .16), ('B', (1678, 1866), 1.0, .3), ('B', (1158, 1898), 1.25, -.3), ('B', (1658, 1768), 1.0, .3), ('A', (936, 336), .9, .28),                                                      # the nose's back (two), the palmette's hollow, the nostrils
         ('B', (1122, 1793), .6, .15), ('B', (1074, 1846), .6, .15), ('B', (1083, 1902), .6, .13), ('B', (1122, 1957), .6, .13), ('B', (1170, 1984), .5, .1)]      # the palmette's lobes
# Places evened out at the end, where laid lines or a rolled end meet the form too hard: (view, middle px, reach mm, blur mm)
SOFT = [('A', (645, 369), .75, .3), ('B', (1518, 1765), .7, .09), ('B', (1604, 1872), .7, .22), ('B', (1706, 1885), 1.2, .28), ('B', (1600, 1950), 1.2, .35), ('B', (1705, 1960), 1.1, .5), ('B', (1232, 2050), .7, .18), ('B', (1062, 1755), 1.0, .3), ('B', (1110, 1880), 1.4, .15)]
WIDE = {'nostril curl': .15}      # mm: a groove's half width where it is not .2
BESIDE_A_BALL = ['palmette|crown', 'curl', 'tail curl', 'lobe|bead']      # a rolled end's own groove is nearer: their miss teaches nothing
MOUTH = .42, .85                     # mm deep, mm of soft wall
MOUTH_SIZE, MOUTH_B = .85, (1682, 1652)      # of the tracing (its dark patch is partly shade); the far cheek's middle in view 2, near the top outline
ROUND = 2.6, 1.0                     # the section between valley (0) and crest (1): 1 - (1 - t)^a, to the power b
