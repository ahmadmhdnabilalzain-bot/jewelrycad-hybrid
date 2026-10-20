"""Rose-metal mask of each render: bbox, widest row (=OD in front views), and head width
(widest row inside the head band). Prints px values; px/mm = widest_row / OD(19.3)."""
import sys, numpy as np, matplotlib.image as mpimg
P = "C:/Users/Opera/jewelrycad-training-data/originals/1-{}-@R-viwe{}.png"
for n, vw in [(154,4),(158,4),(168,4),(173,4),(180,4),(188,2),(190,2),(193,2),(230,2)]:
    im = mpimg.imread(P.format(n, vw))
    rgb = im[..., :3]; a = im[..., 3] if im.shape[2] == 4 else np.ones(im.shape[:2])
    R, G, B = rgb[...,0], rgb[...,1], rgb[...,2]
    rose = (a > 0.5) & (R > 0.35) & (R - B > 0.12) & (R - G > 0.08)
    ys, xs = np.nonzero(rose)
    rows = [(y, xs[ys == y].min(), xs[ys == y].max()) for y in range(ys.min(), ys.max()+1) if (ys == y).any()]
    w = np.array([r[2]-r[1] for r in rows]); i = w.argmax()
    print(f"{n} v{vw} shape={im.shape} alpha={'yes' if im.shape[2]==4 else 'no'} bbox x[{xs.min()},{xs.max()}] y[{ys.min()},{ys.max()}] "
          f"W={xs.max()-xs.min()} H={ys.max()-ys.min()} widest_row y={rows[i][0]} w={w[i]} -> px/mm={w[i]/19.3:.1f}")
