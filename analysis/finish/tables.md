## Calibration: designer STLs vs raw Tripo GLBs

| Metric | House bound | Designer min / median / p90 / max | Raw Tripo min / median / p90 / max |
|---|---|---|---|
| `noise_um` | ≤ 0.6 | 0 / 0.093 / 0.35 / 0.946 (n=49) | 0.168 / 1.53 / 1.82 / 1.9 (n=14) |
| `edge_radius_mm` | ≤ 0.25 | 0.053 / 0.0912 / 0.165 / 0.25 (n=49) | 0.101 / 0.142 / 0.164 / 0.181 (n=15) |
| `cv_size` | ≤ 0.21 | 0.0322 / 0.107 / 0.203 / 0.205 (n=21) | 0.122 / 0.155 / 0.172 / 0.172 (n=4) |
| `cv_spacing` | ≤ 0.26 | 0.118 / 0.197 / 0.236 / 0.251 (n=9) | 0.12 / 0.15 / 0.174 / 0.18 (n=2) |
| `symmetry_rms_mm` (symmetric designs) | ≤ 0.11 | 0.0042 / 0.0455 / 0.0741 / 0.0901 (n=16) | 0.0541 / 0.139 / 0.207 / 0.224 (n=2) |

### Per file

| Kind | File | noise µm | edge radius mm | beads/scales n | cv size | cv spacing | House level |
|---|---|---|---|---|---|---|---|
| designer | 14k-gold-five-stone-bar-ring-ready-for-printable-3d-model-fr | 0.345 | 0.2115 | 12 | 0.0366 | None | yes |
| designer | 3alola-earning1__3alola-earning1-without.stl | 0.011 | 0.0556 | 0 | None | None | yes |
| designer | 3alola-earning1__3alola-earning1.stl | 0.011 | 0.0589 | 0 | None | None | yes |
| designer | R46__01.stl | 0.113 | 0.0576 | 0 | None | None | yes |
| designer | R46__02.stl | 0.077 | 0.0678 | 0 | None | None | yes |
| designer | designer__011.stl | 0.174 | 0.099 | 0 | None | None | yes |
| designer | designer__1_KOCANLi.stl | 0.946 | 0.1279 | 0 | None | None | no (noise_um) |
| designer | designer__20.stl | 0.214 | 0.0942 | 562 | 0.0918 | 0.1176 | yes |
| designer | designer__50.stl | 0.102 | 0.0927 | 880 | 0.1074 | 0.1317 | yes |
| designer | designer__51.stl | 0.094 | 0.0932 | 984 | 0.1035 | 0.1283 | yes |
| designer | designer__5_(7).stl | 0.112 | 0.0926 | 71 | 0.2017 | 0.2512 | yes |
| designer | designer__91.stl | 0.055 | 0.2206 | 15 | 0.1325 | None | yes |
| designer | designer__EE1.stl | 0.266 | 0.0812 | 43 | 0.203 | None | yes |
| designer | designer__EE2.stl | 0.317 | 0.0807 | 6 | None | None | yes |
| designer | designer__TAKIM_6.stl | 0.0 | 0.1047 | 6 | None | None | yes |
| designer | designer__TAKIM_6_R.stl | 0.042 | 0.0843 | 0 | None | None | yes |
| designer | dog-necklet__Ring_StarkHouse_175.stl | 0.097 | 0.0639 | 20 | 0.0863 | 0.1977 | yes |
| designer | dog-necklet__Ring_StarkHouse_185.stl | 0.093 | 0.0655 | 18 | 0.0829 | 0.2318 | yes |
| designer | dog-necklet__Ring_StarkHouse_195.stl | 0.088 | 0.0652 | 13 | 0.0798 | None | yes |
| designer | dog-necklet__Ring_StarkHouse_205.stl | 0.084 | 0.0651 | 13 | 0.1057 | None | yes |
| designer | dog-necklet__Ring_StarkHouse_215.stl | 0.08 | 0.065 | 15 | 0.1011 | 0.1974 | yes |
| designer | emerald-cut-diamond-eternity-band-ring__ADCAD-323.stl | 0.0 | 0.0912 | 0 | None | None | yes |
| designer | jcr-1009-goddess-of-the-sea-sterling-mermaid-ring__STL....st | 0.28 | 0.1098 | 246 | 0.1355 | 0.2245 | yes |
| designer | originals__03.stl | 0.256 | 0.08 | 5 | None | None | yes |
| designer | originals__1.stl | 0.743 | 0.0724 | 35 | 0.1844 | None | no (noise_um) |
| designer | originals__12#10010P.stl | 0.077 | 0.0776 | 4 | None | None | yes |
| designer | originals__1_(154).stl | 0.057 | 0.1471 | 0 | None | None | yes |
| designer | originals__1_(154)_(1).stl | 0.057 | 0.1471 | 0 | None | None | yes |
| designer | originals__1_(158).stl | 0.065 | 0.1059 | 11 | 0.2049 | None | yes |
| designer | originals__1_(168).stl | 0.057 | 0.1081 | 7 | None | None | yes |
| designer | originals__1_(173).stl | 0.096 | 0.2037 | 7 | None | None | yes |
| designer | originals__1_(180).stl | 0.059 | 0.053 | 0 | None | None | yes |
| designer | originals__1_(188).stl | 0.1 | 0.1076 | 4 | None | None | yes |
| designer | originals__1_(190).stl | 0.111 | 0.2435 | 0 | None | None | yes |
| designer | originals__1_(193).stl | 0.089 | 0.1095 | 0 | None | None | yes |
| designer | originals__1_(230).stl | 0.077 | 0.25 | 3 | None | None | yes |
| designer | originals__GLBR-0013.stl | 0.0 | 0.0745 | 3 | None | None | yes |
| designer | originals__GLBR-0020.stl | 0.001 | 0.0956 | 3 | None | None | yes |
| designer | originals__GLBR-0031.stl | 0.0 | 0.095 | 9 | 0.1826 | None | yes |
| designer | originals__GPD-0006.stl | 0.005 | 0.0621 | 0 | None | None | yes |
| designer | originals__Rg112Nf.stl | 0.252 | 0.0734 | 0 | None | None | yes |
| designer | originals__Ring008A1.stl | 0.335 | 0.0774 | 4 | None | None | yes |
| designer | originals__Ring021.stl | 0.258 | 0.0776 | 9 | 0.1414 | None | yes |
| designer | originals__a1.stl | 0.087 | 0.0939 | 343 | 0.0944 | 0.1815 | yes |
| designer | originals__dragon.stl | 0.061 | 0.0587 | 0 | None | None | yes |
| designer | originals__drnGNf.stl | 0.139 | 0.0728 | 12 | 0.0322 | None | yes |
| designer | rings-high-quality-jewelry-jewelry-ring-light-weight-3d-prin | 0.743 | 0.0724 | 35 | 0.1844 | None | no (noise_um) |
| designer | turkish-earring-exclusive-for-the-first-time__122.stl | 0.582 | 0.0987 | 0 | None | None | yes |
| designer | turkish-earring-exclusive-for-the-first-time__122_with_casti | 0.369 | 0.1556 | 8 | 0.2049 | None | yes |
| tripo | CB01 | 1.16 | 0.1436 | 0 | None | None | no (noise_um) |
| tripo | CB02 | 1.3 | 0.1492 | 0 | None | None | no (noise_um) |
| tripo | CB03 | 1.659 | 0.1694 | 51 | 0.1398 | 0.1805 | no (noise_um) |
| tripo | CB05 | 1.467 | 0.1806 | 0 | None | None | no (noise_um) |
| tripo | CB08 | 1.244 | 0.142 | 6 | None | None | no (noise_um) |
| tripo | CB09 | 0.935 | 0.1477 | 64 | 0.1725 | 0.1197 | no (noise_um) |
| tripo | CB11 | 1.673 | 0.1111 | 3 | None | None | no (noise_um) |
| tripo | CB13 | 1.896 | 0.1347 | 0 | None | None | no (noise_um) |
| tripo | CB16 | 0.168 | 0.13 | 5 | None | None | yes |
| tripo | CB17 | 0.192 | 0.1324 | 6 | None | None | yes |
| tripo | CB18 | None | 0.1402 | 0 | None | None | yes |
| tripo | CB21 | 1.652 | 0.1568 | 0 | None | None | no (noise_um) |
| tripo | dragon-single | 1.878 | 0.1007 | 0 | None | None | no (noise_um) |
| tripo | mermaid-single | 1.607 | 0.1281 | 8 | 0.1703 | None | no (noise_um) |
| tripo | panther-single | 1.592 | 0.1537 | 10 | 0.1216 | None | no (noise_um) |

**Designer files at house level: 46/49. Raw Tripo GLBs failing: 12/15.**

## Verification on the cached Tripo meshes (0 credits)

| Piece | noise µm before → after | edge radius mm | cv size | cv spacing | symmetry rms mm | House level | Castability before → after | Thinnest wall p1 | Volume | Geometry (finished vs input) | Photo silhouette IoU |
|---|---|---|---|---|---|---|---|---|---|---|---|
| CB05 | 1.476 → 0.405 | 0.1819 → 0.139 | None → None | None → None | 1.1473 → 1.1541 | yes | warn → warn | 0.715 → 0.72 | 0.0 | match (0.9833) | 0.791 → 0.7886 |
| dragon | 1.878 → 0.364 | 0.1007 → 0.1016 | None → None | None → None | 0.2351 → 0.2403 (graded) | no | warn → warn | 0.165 → 0.158 | -1e-05 | match (0.9763) | 0.9061 → 0.9058 |
| mermaid | 1.607 → 0.478 | 0.1281 → 0.1082 | 0.1703 → None | None → None | 0.6636 → 0.6369 | yes | warn → warn | 0.358 → 0.37 | -0.0 | match (0.9713) | 0.5371 → 0.5361 |
| panther | 1.578 → 0.329 | 0.1547 → 0.1112 | 0.1277 → 0.0387 | None → None | 0.5661 → 0.5765 | yes | warn → warn | 0.393 → 0.412 | 0.0 | match (0.9821) | 0.5797 → 0.5794 |

| Piece | Vision rubric before | after | Weighted before → after |
|---|---|---|---|
| CB05 | PARTIAL | PARTIAL | 2.70 → 2.70 |
| mermaid | MATCH | MATCH | 3.00 → 3.00 |
| panther | PARTIAL | PARTIAL | 2.90 → 2.90 |
| dragon | PARTIAL | PARTIAL | 2.40 → 2.40 |

| Piece | surface noise µm (bar 20) | normal jitter ° (bar 4.5) | edge crispness (↑) | bead size cv | gate house bar before → after |
|---|---|---|---|---|---|
| CB05 | 5.2 → 1.82 | 2.2 → 1.21 | 0.302 → 0.399 | None → None | pass → pass |
| dragon | 5.79 → 4.4 | 5.46 → 2.39 | 0.306 → 0.387 | None → None | fail (normal_jitter_deg) → pass |
| mermaid | 5.76 → 3.32 | 4.27 → 2.29 | 0.335 → 0.377 | 0.197 → 0.161 | pass → pass |
| panther | 4.42 → 1.38 | 2.99 → 1.15 | 0.482 → 0.373 | 0.244 → 0.041 | pass → pass |
