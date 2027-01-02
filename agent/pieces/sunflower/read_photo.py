"""The reading of the sunflower photo: traces in photo pixels, the camera they give, and the wires in mm.

    python agent/pieces/sunflower/read_photo.py        # solves camera and wires again and prints how far they miss

One photo, no second view: the ring is mirrored left-right and front-back, so each wire is seen up to three times, and the
flower repeats every 15 degrees. The camera is the one that puts the flower's repeats, the finger hole's rims and the
mirrored pairs on their pixels. A wire's depth is the one whose mirror image lands on the same wire on the other side.
CAMERA, SHIFT, GALLERY and CURVES are the results; build.py uses only those. GALLERY also follows the two rails, traced and
fitted once beside this file; here only its ovals are solved again. No designer file was opened.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
from bench.camera import Camera

RB = 17.35 / 2                    # US 7
# ---------------------------------------------------------------- results
# bench Camera looks at the piece's origin; this photo looks beside it, so pictures are made of the piece moved by SHIFT
CAMERA = Camera(np.array([[0.904495, 0.426464, -0.003197],
                          [-0.259900, 0.557256, 0.788632],
                          [0.338097, -0.712449, 0.614892]]),
                103.2746, 4436.485, 960.0, 540.0, 1920, 1080)
SHIFT = [0.6866, -1.5636, -2.1894]
# control points of the front side wall, x >= 0, one per oval from the middle, the last where it meets the shank
GALLERY = {
    'centre': [(0.000, -7.000, 9.968), (0.892, -6.783, 9.817), (1.779, -6.696, 9.670), (2.600, -6.494, 9.437),
        (3.384, -6.188, 9.221), (3.992, -5.515, 8.885), (4.618, -5.044, 8.503), (5.341, -5.146, 8.002),
        (6.056, -5.416, 7.443), (6.633, -5.498, 6.834), (7.229, -5.158, 5.989), (8.025, -3.253, 5.002)],
    'outer': [(0.000, -7.000, 11.158), (0.986, -6.783, 11.014), (1.981, -6.696, 10.862), (2.992, -6.494, 10.525),
        (3.863, -6.188, 10.285), (4.489, -5.515, 9.891), (5.159, -5.044, 9.408), (6.024, -5.146, 8.698),
        (6.697, -5.416, 7.958), (7.222, -5.498, 7.499), (7.963, -5.158, 6.541), (8.678, -3.253, 5.468)],
    'inner': [(0.000, -7.000, 8.684), (0.791, -6.783, 8.523), (1.567, -6.696, 8.416), (2.192, -6.494, 8.303),
        (2.935, -6.188, 8.223), (3.557, -5.515, 8.005), (4.099, -5.044, 7.636), (4.693, -5.146, 7.340),
        (5.325, -5.416, 6.855), (6.071, -5.498, 6.199), (6.690, -5.158, 5.584), (7.539, -3.253, 4.654)],
}
# right front quarter
CURVES = {
    'leafSide': [(6.945, -3.237, 10.908), (7.255, -3.289, 10.343), (7.408, -3.622, 9.917), (7.350, -3.991, 9.553),
        (7.258, -4.172, 9.204), (6.907, -4.395, 8.982), (6.209, -4.731, 9.227)],
    # read by eye on an 11 x enlargement and laid on the plane through the first reading's points
    'scroll2': [(9.012, -3.466, 6.800), (9.149, -3.248, 6.785), (9.249, -3.196, 7.130), (9.163, -3.475, 7.619),
        (8.999, -3.797, 7.845), (8.843, -3.971, 7.612), (8.735, -3.987, 7.104), (8.769, -3.763, 6.527),
        (8.920, -3.373, 6.004), (9.151, -2.927, 5.712), (9.382, -2.553, 5.663), (9.616, -2.187, 5.656)],
    'scroll3': [(9.490, -2.339, 5.509), (9.609, -2.149, 5.493), (9.661, -2.135, 5.715), (9.557, -2.377, 5.991),
        (9.396, -2.627, 5.988), (9.245, -2.789, 5.741), (9.194, -2.783, 5.454), (9.336, -2.460, 5.113),
        (9.671, -1.886, 4.936), (9.970, -1.394, 4.841)],
    'strip': [(6.081, -2.359, 11.526), (7.062, -2.917, 10.756), (7.762, -3.135, 10.087), (8.475, -3.257, 9.197),
        (9.192, -3.122, 8.012), (9.737, -2.613, 6.587), (9.969, -1.747, 5.260), (10.067, -0.195, 3.519)],
    'leafU': [(3.694, -5.095, 11.036), (4.222, -4.766, 11.416), (4.727, -4.386, 11.575), (5.168, -4.008, 11.589),
        (5.612, -3.630, 11.501), (6.064, -3.311, 11.327), (6.527, -3.113, 11.081), (6.910, -3.149, 10.838)],
    'leafL': [(3.723, -5.056, 10.838), (4.273, -5.021, 11.013), (4.866, -4.981, 10.942), (5.319, -4.977, 10.697),
        (5.661, -5.075, 10.357), (5.977, -5.110, 9.887), (6.276, -4.892, 9.362)],
    'scroll1': [(2.293, -6.394, 11.126), (2.546, -6.149, 11.428), (2.799, -5.904, 11.530), (3.033, -5.435, 11.365),
        (3.357, -5.153, 11.149), (3.620, -5.180, 10.941), (3.736, -5.331, 10.796), (3.663, -5.566, 10.675),
        (3.443, -5.582, 10.616), (3.156, -5.307, 10.545), (2.990, -5.198, 10.496)],
}

# the grains of the right front leaf, read by eye on a 10 x enlargement: middle and radius, photo pixels
LEAF_GRAINS = [
    (1053.5, 433.5, 7.5), (1070, 433, 9.7), (1092.5, 433.5, 9.7), (1084, 421, 5.5), (1094.5, 418, 5.5), (1111, 420, 9.5),
    (1128, 413, 7.5), (1147.5, 420, 9), (1161, 417.5, 5.5), (1174.5, 425, 7.5), (1132.5, 429.5, 10), (1164.5, 431, 9.3),
    (1113.5, 439.5, 10), (1151.5, 441, 10), (1180, 441, 9), (1186.5, 434.5, 6), (1078, 448, 7.5), (1094, 453.5, 10),
    (1134, 450.5, 10), (1114, 460, 10), (1168.5, 453, 9.5), (1192.5, 454, 8), (1196.5, 445, 5), (1151.5, 464, 10),
    (1182, 464, 8.7), (1200, 464, 6.5), (1097.5, 470, 6.5), (1111.5, 480, 9), (1131.5, 474, 10), (1168, 475.5, 9.3),
    (1193.5, 475, 8), (1204.5, 474, 4.5), (1150, 486, 9.7), (1180.5, 486, 8.5), (1199, 485.5, 7), (1113, 495, 6.8),
    (1128.5, 495.5, 10), (1164, 496, 8.8), (1190, 497.5, 7.5), (1201.5, 496, 5), (1145, 507.5, 9.4), (1126.5, 510, 7.5),
    (1174.5, 507, 8), (1193.5, 507, 7), (1157.5, 515.5, 8), (1180.5, 516.5, 7.5), (1138, 520.5, 8), (1165, 524, 7.5),
    (1148, 529, 8), (1157.5, 532, 6), (1168.5, 531, 6.5), (1190, 520, 5)]

# ---------------------------------------------------------------- traces, photo pixels
HOLE_FRONT = [(577, 580), (577, 600), (578, 620), (582, 650), (590, 680), (600, 705), (615, 735), (640, 765), (665, 795),
              (700, 830), (740, 860), (958, 972), (980, 980), (1020, 990), (1060, 995), (1100, 995), (1140, 988),
              (1180, 975), (1200, 962), (1220, 943), (1235, 920), (1250, 890), (1258, 860), (1261, 840), (1261, 800)]
HOLE_BACK = [(697, 600), (712, 640), (725, 665), (745, 700), (800, 765), (860, 825), (920, 872), (1040, 912), (1080, 916),
             (1120, 914), (1160, 905), (1200, 890), (1240, 870)]
RAIL = [(532, 520), (526, 560), (526, 590), (528, 620), (535, 660), (550, 690), (570, 720), (590, 750), (620, 785),
        (650, 820), (690, 855), (730, 885), (780, 915), (850, 947), (1080, 1013), (1120, 1013), (1160, 1007), (1200, 993),
        (1240, 974), (1270, 950), (1292, 920), (1306, 880), (1313, 840), (1313, 800), (1311, 760), (1303, 720)]
# points that repeat round the flower: (first azimuth, step) in degrees from the front towards the right, then pixels
RINGS = {
    'largest grain of each long petal': (-97.5, 15, [
        (716, 142), (684, 179), (666, 220), (667, 261), (692, 302), (734, 341), (790, 370), (864, 391), (942, 399),
        (1021, 392), (1095, 376), (1160, 350), (1209, 315), (1237, 275), (1249, 233), (1237, 191)]),
    'point of each crown leaf': (-75, 15, [
        (745, 157), (739, 190), (749, 220), (774, 250), (811, 274), (861, 292), (916, 301), (975, 302), (1032, 297),
        (1084, 282), (1126, 258), (1156, 230)]),
    'long grain, upper inner petals': (-105, 30, [
        (869, 97), (841, 126), (847, 156), (880, 186), (934, 200), (995, 198), (1046, 176), (1071, 148), (1066, 115),
        (1029, 89)]),
    'long grain, lower inner petals': (-30, 30, [(855, 190), (902, 215), (967, 223), (1027, 208), (1070, 184)])}
OVALS = [(857, 493, 780, 473), (898, 507, 745, 466), (937, 520, 714, 460), (1053, 543, 662, 434), (1081, 573, 632, 447),
         (1109, 612, 601, 463), (1130, 644, 575, 482), (1163, 667, 565, 497)]     # middles, right and its mirror left
# wires: the trace on the right front quarter, then the same wire left (X) or behind (Y); the first cylinder tried, mm
WIRES = {
    'strip': (12.5, 6, [(1172, 376), (1204, 432), (1230, 472), (1258, 518), (1290, 568), (1320, 614), (1342, 642), (1368, 664)],
              {'X': [(647, 241), (625, 251), (600, 270), (575, 292), (557, 312), (542, 332), (527, 356)],
               'Y': [(1260, 261), (1280, 271), (1300, 284), (1320, 296), (1344, 318), (1396, 402), (1402, 420), (1406, 460),
                     (1406, 508), (1398, 560)]}),
    'leafU': (11.5, 4, [(1013, 437), (1043, 420), (1073, 410), (1100, 405), (1127, 404), (1153, 408), (1177, 418), (1193, 433)],
              {'X': [(685, 327), (672, 305), (660, 287), (645, 271), (630, 267)]}),
    'leafL': (11.5, 4, [(1015, 444), (1040, 443), (1067, 452), (1087, 467), (1100, 487), (1113, 510), (1130, 528)],
              {'X': [(599, 377), (610, 360), (625, 345), (640, 338), (660, 336), (680, 344), (695, 354)]}),
    'leafSide': (11.6, 5, [(1193, 433), (1205, 460), (1205, 487), (1195, 510), (1187, 527), (1167, 537), (1130, 528)],
                 {'X': [(605, 272), (595, 287), (586, 305), (576, 322), (575, 345), (581, 367), (592, 379)]}),
    'scroll1': (11.5, 4, [(928, 448), (940, 437), (957, 428), (977, 425), (997, 430), (1008, 442), (1010, 453), (1002, 463),
                          (992, 463), (985, 455), (980, 452)],
                {'X': [(717, 349), (705, 350), (694, 357), (689, 370), (692, 380), (702, 376)]})}
# scroll2 and scroll3 are hidden on the left: laid on the plane through the rosette's rim, the rope and the strip.
# scroll1's first two points were moved onto the rope, where the photo shows it start.
FLIP = {'X': np.array([-1, 1, 1.]), 'Y': np.array([1, -1, 1.])}


class Lens:
    """A plain pinhole with its axis in the middle of the picture. q: turn (3), log distance, px per mm, sideways (2)."""

    def __init__(self, q, base):
        self.rot, self.dist = Rotation.from_rotvec(q[:3]).as_matrix() @ base, float(np.exp(q[3]))
        self.f, self.t = q[4] * self.dist, np.array([q[5], q[6], 0])

    def __call__(self, P):
        q = np.asarray(P, float) @ self.rot.T + self.t
        k = self.f / (self.dist - q[..., 2])
        return np.stack([960 + q[..., 0] * k, 540 - q[..., 1] * k], -1)

    def rays(self, px):
        px = np.asarray(px, float)
        d = np.stack([(px[:, 0] - 960) / self.f, (540 - px[:, 1]) / self.f, -np.ones(len(px))], 1) @ self.rot
        return (np.array([0, 0, self.dist]) - self.t) @ self.rot, d / np.linalg.norm(d, axis=1, keepdims=True)


def miss(px, line) -> np.ndarray:
    """Distance of traced pixels to a drawn line."""
    px, a, ab = np.asarray(px, float), line[:-1], np.diff(line, axis=0)
    t = np.clip(((px[:, None] - a) * ab).sum(-1) / ((ab ** 2).sum(-1) + 1e-12), 0, 1)
    return np.linalg.norm(px[:, None] - a - t[..., None] * ab, axis=-1).min(1)


def camera_misses(q, base):
    """q: lens (7), half width of the band (3), its rail (3), rail's place across, then radius and height of each ring."""
    lens, th = Lens(q, base), np.linspace(0, 2 * np.pi, 361)
    c, c2 = np.cos(th), np.cos(2 * th)
    y, r = q[7] + q[8] * c + q[9] * c2, q[10] + q[11] * c + q[12] * c2
    ring = lambda rr, yy: lens(np.stack([rr * np.sin(th), yy, rr * c], 1))
    out = [miss(HOLE_FRONT, ring(RB, -y)), miss(HOLE_BACK, ring(RB, y)), miss(RAIL, ring(r, -y - q[13]))]
    for k, (a0, step, px) in enumerate(RINGS.values()):
        a = np.radians(a0 + step * np.arange(len(px)))
        R, h = q[14 + 2 * k:16 + 2 * k]
        out.append((lens(np.stack([R * np.sin(a), -R * np.cos(a), h + 0 * a], 1)) - px).ravel())
    return out


def solve_camera():
    base = CAMERA.rot
    q0 = np.r_[0.02, -.02, .02, np.log(90), 43, 0, -2.7, 2, 0, 0, 9.8, 0, 0, 0, 6, 12, 4.5, 13, 2.5, 14, 2.5, 14]
    g = least_squares(lambda q: np.concatenate(camera_misses(q, base) + [.3 * q[[8, 9, 11, 12]]]), q0, loss='soft_l1',
                      x_scale=np.r_[.05, .05, .05, .2, 1, .3, .3, np.full(7, .3), np.ones(8)], max_nfev=600)
    return Lens(g.x, base), g.x, camera_misses(g.x, base)


def mirror_point(lens, right, left):
    """The point whose picture and whose mirror's picture are the two pixels, and what is left over in px."""
    g = least_squares(lambda P: (lens(np.array([P, P * FLIP['X']])) - [right, left]).ravel(), [3, -4, 9.])
    return g.x, np.abs(g.fun).max()


def mirror_wire(lens, r0, n, px, seen):
    """Depth along the traced rays, a smooth curve of n values, so that the mirrored wire lands on its other traces."""
    px = np.asarray(px, float)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(px, axis=0), axis=1))]
    o, d = lens.rays(px)
    a, b = d[:, 0] ** 2 + d[:, 2] ** 2, o[0] * d[:, 0] + o[2] * d[:, 2]
    t0 = (-b - np.sqrt(np.maximum(b * b - a * (o[0] ** 2 + o[2] ** 2 - r0 ** 2), 0))) / a
    k = np.linspace(0, 1, n)
    wire = lambda q: o + d * (t0 + CubicSpline(k, q)(s / s[-1]))[:, None]

    def left_over(q):
        P = wire(q)
        u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        line = CubicSpline(u, P)(np.linspace(0, u[-1], 200))
        return [miss(p2, lens(line * FLIP[m])) for m, p2 in seen.items()]
    g = least_squares(lambda q: np.concatenate([.9 * np.diff(q, 2), .05 * q, *left_over(q)]), np.zeros(n), loss='soft_l1')
    return wire(g.x), np.concatenate(left_over(g.x))


if __name__ == '__main__':
    lens, q, e = solve_camera()
    print('camera', lens.rot.round(4).tolist(), 'distance', round(lens.dist, 1), 'px per mm', round(q[4], 2))
    for name, x in zip(['hole, front rim', 'hole, back rim', 'outer rail', *RINGS], e):
        print(f'  {name}: misses by {np.median(np.abs(x)):.1f} px in the middle, {np.abs(x).max():.1f} at worst')
    for u, v, u2, v2 in OVALS:
        P, x = mirror_point(lens, (u, v), (u2, v2))
        print('  oval', P.round(2).tolist(), f'misses by {x:.1f} px')
    for name, w in WIRES.items():
        P, x = mirror_wire(lens, *w)
        print(f'  {name}: misses by {x.max():.1f} px; moved from CURVES by {np.linalg.norm(P - np.array(CURVES[name]), axis=1).max():.2f} mm')
