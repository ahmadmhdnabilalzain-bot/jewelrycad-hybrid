"""The heights: mm over (+) or under (-) the envelope whose outline is the photos' outline. One number, or several along the line."""

DEPTH = {
    'collar 0': -.4, 'collar 1': -.12, 'collar 1|2': -.42, 'collar 2': -.05, 'collar 2|neck': -.6, 'neck': [-.3, -.12, -.12, -.12, -.12, -.12, -.3], 'neck|belly': [-.75, -.6, -.4, -.3],
    'belly': [-.35, -.05, 0, 0], 'lobe|belly': [-.75, -1.0, -1.0, -.95], 'lobe|eye': [-1.0, -1.1, -1.2, -1.2, -1.15], 'lobe|fold 1': [-1.15, -1.1, -1.0, -.9], ('lobe|fold 1', 'B'): [-.85, -.65, -.6, -.65, -.85],
    'eye|fold 1': [-1.1, -1.1, -.95, -.45, -.3, -.45, -.95, -.95, -.85], 'fold 1': [-.2, .0, .05, .0, -.12, -.25, -.25], ('fold 1', 'B'): -.25, 'fold 1|2': [-.25, -.9, -1.0, -.45, -.3, -.4, -.85, -.8, -.6], 'fold 2': [-.15, 0, 0, -.1, -.2],
    'fold 2|3': [-.65, -1.0, -.85, -.35, -.3, -.4, -.8, -.6], 'border': [-.65, -.65, -.6, -.6, -.55], ('fold 3', 'B'): -.35, 'fold 3': [.05, .15, .18, .15, .15],
    'lobe|crown': [-1.0, -1.15, -1.15, -1.0], 'lobe|crown +Z': [-.85, -1.0, -1.0, -.85], 'lobe|neck': [-.9, -.85, -.85, -.8], 'lobe': [.2, .35, .35, .35, .35, .25], ('lobe', 'A'): [.1, .2, .2, .2, .2, .1], 'lobe|bead': -.6, 'tail curl': [-.35, -.6, -.5],
    'leaf cut 1 +Z': [-.05, -.15, -.12], 'leaf cut 2 +Z': [-.12, -.15, -.1], 'nose|bridge +Z': [-.75, -.8, -.8, -.8], 'nose top +Z': [.2, .2, .2, .1], 'leaf cut 1': [-.05, -.15, -.3], 'leaf cut 2': [-.55, -.35, -.2], 'curl': [-.85, -.85, -.9, -.9], 'palmette': [-.95, -.95, -.95, -.9, -.95], 'palmette|crown': -.5,
    'crown': [-.15, 0, 0, 0, -.1], 'nose|bridge': [-.8, -.85, -.8, -.7, -.8, -.8], 'nose ridge': [-.1, .1, .15, .1], 'nostril lobe': [-.15, .05, .1, .1], 'nose dip': [-.5, -.25, .05], 'nose dip +Z': [-.45, -.2, .05],
    'nostril curl': -.0, 'crown|bridge': -.6, 'eye socket': [-.45, -.3, -.3, -.4], 'palmette crest': [-.2, .0, .05, .05, .0, -.2],
}
# lines that are not in the tracing because no single edge shows there
EXTRA = [
    ('leaf cut 1 +Z', 'B', 'G', [(1446, 2024), (1479, 2030), (1506, 2042), (1526, 2048)]),
    ('leaf cut 2 +Z', 'B', 'G', [(1526, 2048), (1497, 2066), (1472, 2080)]),
    ('nose|bridge +Z', 'A', 'V', [(888, 308), (901, 320), (906, 342), (917, 362), (935, 376), (957, 380)]),
    ('nose top +Z', 'A', 'C', [(926, 296), (944, 290), (962, 294)]),
    ('crown|bridge', 'B', 'V', [(1539, 1824), (1512, 1866), (1503, 1900), (1506, 1935), (1524, 1955), (1541, 1970)]),
    ('eye socket', 'A', 'C', [(626, 482), (628, 505), (645, 522), (665, 514)]),
    ('eye socket', 'B', 'C', [(1172, 1618), (1186, 1645), (1215, 1660), (1262, 1657), (1300, 1660)]),
]
# the -Z cheek under the reach of view 2, and the jaw's underside: the +Z cheek's lines, mirrored and shifted to meet view 2's
HIDDEN = ['neck', 'neck|belly', 'belly', 'eye|fold 1', 'fold 1', 'fold 1|2', 'fold 2', 'fold 2|3', 'fold 3']
ROUND_THE_END = [('border', .85, .9), ('fold 3', .82, .9)]      # one line from cheek to cheek: this share of view 1's, then of view 2's
JOINED = [(('nose|bridge +Z', 'A', 0), ('nose|bridge', 'B', -1)),
          (('crown|bridge', 'B', -2), ('lobe|crown +Z', 'B', -1)), (('lobe|crown +Z', 'B', -1), ('lobe|fold 1', 'A', -1)), (('palmette', 'B', -1), ('lobe|neck', 'A', 0))]
MEASURED_ONLY = [('lobe|crown', 'A')]           # view 1 shows the lobe's rim there, which hides the valley: view 2 shows it
RINGS = ['collar 1', 'collar 1|2', 'collar 2', 'collar 2|neck']      # even all the way round: one smooth ring through what both photos show
HALVES = {}                          # {name: points}: read in view 2 up to this point, the rest is that half mirrored about the boss
# (name, view, middle px or an oval's two ends, half width mm, its top's height mm, how far its edge lies under its top mm, depth of the valley round it mm)
BALLS = [('eye', 'A', (660, 484), .85, -.05, .55, .25), ('eye', 'B', (1228, 1610), .9, -.05, .55, .25), ('tail bead', 'A', (580, 492), .8, -.1, .5, .15),
         ('tail bead', 'B', (1120, 1635), .65, -.15, .4, .1), ('side bead', 'A', (849, 356), .65, -.3, .4, .1), ('side bead', 'B', (1532, 1766), .75, -.3, .4, .1),
         ('boss', 'A', (936, 334), 1.0, -.15, .6, .15), ('boss', 'B', ((1645, 1759), (1683, 1789)), .95, -.05, .55, .15), ('front bead', 'B', (1540, 1917), .9, -.3, .35, .15),
         ('curl', 'B', (1213, 1840), .9, .0, .5, .1), ('curl +Z', 'B', (1234, 1987), .85, -.2, .5, .1), ('palmette boss', 'B', ((1160, 1893), (1176, 1917)), .7, .2, .55, .15)]
BESIDE_A_BALL = ['palmette|crown', 'curl', 'tail curl', 'lobe|bead']      # the ball's own ring is nearer: their miss teaches nothing
MOUTH = .75, .5                      # mm deep, mm of soft wall
ROUND = 2.6, 1.0                     # the section between valley (0) and crest (1): 1 - (1 - t)^a, to the power b
