import sys, numpy as np, trimesh
from core import Field; from see import picture; from places import C, BOX; from solid import field
from PIL import Image
def four(F, s=.5, **k):
    im = [picture(F, C[v], BOX[v], s, **k) for v in 'FRLB']; W = max(i.width for i in im); H = max(i.height for i in im); c = Image.new('RGB', (2*W, 2*H), 'white')
    for k, i in enumerate(im): c.paste(i, (W*(k%2), H*(k//2)))
    return c
if __name__ == '__main__':
    D = sys.argv[1]; F = None
    for n in sys.argv[2:]:
        m = trimesh.load(f'{D}/{n}.ply', process=False); G = field(np.array(m.vertices), np.array(m.faces), .15); F = G if F is None else Field(np.minimum(F.f, G.f), F.step, F.lo)
    four(F).save(f'{D}/look.jpg')
