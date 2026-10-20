import glob, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, matplotlib.image as mpimg
O = "C:/Users/Opera/OneDrive/Desktop/Jewelry cad/analysis/B_rosegold_rings/"
P = "C:/Users/Opera/jewelrycad-training-data/originals/"
for grp in [[158,168,173,180],[188,190,230]]:
    fig, ax = plt.subplots(len(grp), 2, figsize=(22, 4.2*len(grp)), gridspec_kw={'width_ratios':[3.5,1]})
    for i, n in enumerate(grp):
        ax[i,0].imshow(mpimg.imread(O+f"1 ({n})_views.png")); ax[i,0].set_title(str(n))
        ph = glob.glob(P+f"1-{n}-@R-viwe*.png")[0]
        ax[i,1].imshow(mpimg.imread(ph)[::4, ::4])
        for a in ax[i]: a.axis("off")
    plt.tight_layout(); plt.savefig(O+f"montage_{grp[0]}.png", dpi=60)
