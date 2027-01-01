"""The ground: the calm mass (core.ply, no relief) evened by .5 mm and eased onto the photos' outlines; a true distance near its skin.   ground.py <work> [step]"""
import sys, numpy as np, trimesh
from scipy import ndimage as nd
from core import Field, LO
from solid import field
EVEN = .5
def true(f, h): n = np.sqrt(sum(a*a for a in np.gradient(nd.gaussian_filter(f, 2.), h))); return (f/np.clip(n, .4, 1.4)).astype(np.float32)
if __name__ == '__main__':
    from compose import true_to_outlines
    D = sys.argv[1]; h = float(sys.argv[2]) if len(sys.argv) > 2 else .1; m = trimesh.load(f'{D}/core.ply', process=False); m = trimesh.Trimesh(*trimesh.remesh.subdivide_loop(m.vertices, m.faces, 1), process=False)
    F = field(np.array(m.vertices), np.array(m.faces), h); F = true_to_outlines(Field(nd.gaussian_filter(F.f, EVEN/h), h, LO), D, 4); np.savez(f'{D}/ground.npz', f=true(F.f, h), step=h, lo=LO)
