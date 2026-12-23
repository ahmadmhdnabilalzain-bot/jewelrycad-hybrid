"""Marks seen in two photos or more, in pixels of the originals. F front, L left profile (+x side), R right profile (-x side), Q three-quarter.
x to the right of the front photo, y up, z out of it towards the viewer; mm."""
FILES = {'F': '1989.281.98_front', 'L': '1989.281.98_lp', 'R': '1989.281.98_rp', 'Q': 'DP139144'}
SIZE = {'F': (2000, 1852), 'L': (2000, 1797), 'R': (2000, 1776), 'Q': (4000, 4000)}
_AT = {'F': (320, 150, 1), 'L': (290, 130, 1), 'R': (320, 130, 1), 'Q': (1040, 620, 1.107)}      # read off crops
NO = float('nan')        # a line that runs across: only its height is a mark
_M = {
    'disc': {'F': (663, 76), 'L': (1207, 92), 'R': (192, 146), 'Q': (856, 122)},
    'cobra eye +': {'F': (737, 140), 'L': (1086, 156), 'Q': (890, 257)},
    'cobra eye -': {'F': (596, 142), 'R': (288, 194)},
    'cobra foot +': {'F': (755, 524), 'L': (666, 523), 'Q': (743, 914)},
    'cobra foot -': {'F': (631, 526), 'R': (680, 538), 'Q': (601, 916)},
    'ear tip +': {'F': (1360, 805), 'L': (843, 959), 'Q': (1650, 1258)},
    'ear tip -': {'F': (22, 775), 'R': (549, 893), 'Q': (30, 1108)},
    'horn tip +': {'F': (1065, 1238), 'L': (147, 1262), 'Q': (915, 2045)},
    'horn tip -': {'F': (385, 1338), 'R': (1150, 1312), 'Q': (200, 2070)},
    'nostril +': {'F': (817, 1156), 'L': (84, 1129), 'Q': (598, 1943)},
    'nostril -': {'F': (588, 1173), 'R': (1182, 1127)},
    'eye +': {'L': (513, 822), 'Q': (929, 1334)},
    'eye -': {'F': (474, 802), 'R': (829, 795)},
    'lid +': {'L': (499, 867), 'Q': (888, 1385)},
    'lid -': {'F': (460, 816), 'R': (822, 843)},
    'tear -': {'F': (530, 883), 'R': (905, 877)},
    'slit +': {'F': (737, 1303), 'L': (21, 1245)},
    'stub': {'F': (718, 1393), 'L': (232, 1388)},
    # sharp on the outline in both side photos (tightest bend within 45 px, checked by eye); the muzzle: its farthest point from 'neck back'
    'neck front': {'L': (1043, 290), 'R': (326, 324)},
    'neck back': {'L': (1153, 326), 'R': (231, 347)},
    'disc on neck': {'L': (1175, 217), 'R': (209, 250)},
    'disc on head': {'L': (1090, 82), 'R': (293, 131)},
    'hood end': {'L': (664, 487), 'R': (682, 510)},
    'hairline': {'F': (NO, 556), 'L': (629, 526), 'R': (707, 543), 'Q': (NO, 966)},
    'muzzle': {'L': (52, 1312), 'R': (1233, 1253)},
    # grooves between the ribs of the hood, counted from the top (the first two are the darkest in L, R and Q; of seven counts in F this one fits best)
    'groove 1': {'F': (664, 318), 'L': (1007, 328), 'R': (361, 357), 'Q': (800, 504)},
    'groove 3': {'F': (673, 342), 'L': (963, 347), 'R': (405, 373), 'Q': (783, 564)},
    'groove 5': {'F': (675, 363), 'L': (909, 366), 'R': (452, 389), 'Q': (759, 611)},
    'groove 7': {'F': (681, 383), 'L': (864, 381), 'R': (493, 402), 'Q': (736, 658)},
    # under the ears: the lower corner of the solder, and the first break in the ridges
    'solder -': {'F': (204, 953), 'R': (574, 1046), 'Q': (281, 1336)},
    'break +': {'F': (1203, 946), 'L': (781, 1084), 'Q': (1453, 1424)},
    'hole': {'L': (1092, 580), 'R': (280, 590)},
}
_CHECK = {
    'groove 2': {'F': (669, 330), 'L': (985, 338), 'R': (382, 365), 'Q': (795, 530)},
    'groove 4': {'F': (674, 353), 'L': (935, 357), 'R': (432, 385), 'Q': (769, 588)},
    'groove 6': {'F': (679, 373), 'L': (887, 372), 'R': (470, 395), 'Q': (748, 634)},
}      # kept out of the fit
MARKS, CHECK = ({n: {v: (x * _AT[v][2] + _AT[v][0], y * _AT[v][2] + _AT[v][1]) for v, (x, y) in d.items()} for n, d in m.items()} for m in (_M, _CHECK))
# where across the piece (x, mm) the marks lie that only the side photos see: read off the front photo, +-0.5
ACROSS = {'neck front': -.7, 'neck back': -.7, 'disc on neck': -.8, 'disc on head': -.7, 'hood end': -.05, 'hairline': .1, 'muzzle': .45, 'hole': -.95}
