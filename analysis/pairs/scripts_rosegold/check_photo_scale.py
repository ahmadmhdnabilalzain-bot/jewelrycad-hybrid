"""Photo scale check: px/mm from widest row (= max STL X extent) vs features read off cropped renders."""
cases = {  # pair: (widest_row_px, stl_x_extent_mm, [(feature, px, stl_mm)])
 "rg154": (1701, 19.30, [("leaf span X", 729, 7.40), ("centre stone", 171, 1.75)]),
 "rg168": (1947, 19.72, [("halo plate OD", 400, 4.07), ("centre stone visible", 160, 1.82), ("halo stone", 105, 0.95)]),
 "rg173": (1889, 19.31, [("cluster plate OD", 500, 4.55), ("bezel tube OD", 213, 2.00)]),
 "rg180": (1916, 19.70, [("centre stone", 155, 1.60), ("petal stone", 155, 1.485), ("prong ball", 50, 0.585)]),
}
for k, (w, ext, feats) in cases.items():
    s = w / ext
    for f, px, mm in feats:
        print(f"{k} {f}: photo {px/s:.2f} mm vs STL {mm:.2f} -> ratio {px/s/mm:.2f}")
