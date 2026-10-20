"""Crop a region (original px) of a render with a 50 px grid, for manual feature measurement."""
import sys, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt, matplotlib.image as mpimg
n, vw, x0, x1, y0, y1, out = sys.argv[1:8]
im = mpimg.imread(f"C:/Users/Opera/jewelrycad-training-data/originals/1-{n}-@R-viwe{vw}.png")
x0, x1, y0, y1 = map(int, (x0, x1, y0, y1))
fig = plt.figure(figsize=(8, 8 * (y1 - y0) / (x1 - x0)))
plt.imshow(im[y0:y1, x0:x1], extent=(x0, x1, y1, y0)); plt.grid(color="cyan", lw=0.4)
plt.xticks(range(x0 - x0 % 50, x1, 50), rotation=90, fontsize=6); plt.yticks(range(y0 - y0 % 50, y1, 50), fontsize=6)
plt.savefig(out, dpi=110, bbox_inches="tight")
