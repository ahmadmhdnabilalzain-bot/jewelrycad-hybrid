# Unit detection audit (engine/units.py, issue #89)

55 meshes read (0 unreadable). Read as cm: 12. Decisions changed from the old extent-only rule: 0.

Mean walls (file units): cm files 0.0910–0.1393; mm files 0.1798–1.2111. Files under 8 read as mm: 0. Limit WALL_CM_MAX = 0.16.

| file | faces | extent | wall 2V/A | old | new | reason |
|---|---|---|---|---|---|---|
| originals/dog-necklet20230301-31845-fk9jao/enbo/dog-necklet/Ring_StarkHouse_175.obj | 386420 | 2.192 | 0.1135 | ×10 | ×10 | cm→mm (max extent 2.19 < 2.5: too small for mm) |
| originals/dog-necklet20230301-31845-fk9jao/enbo/dog-necklet/Ring_StarkHouse_175.stl | 386420 | 2.192 | 0.1135 | ×10 | ×10 | cm→mm (max extent 2.19 < 2.5: too small for mm) |
| originals/dog-necklet20230301-31845-fk9jao/enbo/dog-necklet/Ring_StarkHouse_185.obj | 386420 | 2.318 | 0.12 | ×10 | ×10 | cm→mm (max extent 2.32 < 2.5: too small for mm) |
| originals/dog-necklet20230301-31845-fk9jao/enbo/dog-necklet/Ring_StarkHouse_185.stl | 386420 | 2.318 | 0.12 | ×10 | ×10 | cm→mm (max extent 2.32 < 2.5: too small for mm) |
| originals/dog-necklet20230301-31845-fk9jao/enbo/dog-necklet/Ring_StarkHouse_195.obj | 386420 | 2.44 | 0.1263 | ×10 | ×10 | cm→mm (max extent 2.44 < 2.5: too small for mm) |
| originals/dog-necklet20230301-31845-fk9jao/enbo/dog-necklet/Ring_StarkHouse_195.stl | 386420 | 2.44 | 0.1263 | ×10 | ×10 | cm→mm (max extent 2.44 < 2.5: too small for mm) |
| originals/dog-necklet20230301-31845-fk9jao/enbo/dog-necklet/Ring_StarkHouse_205.obj | 386420 | 2.565 | 0.1328 | ×10 | ×10 | cm→mm (max extent 2.57 < 8, mean wall 0.133 < 0.16) |
| originals/dog-necklet20230301-31845-fk9jao/enbo/dog-necklet/Ring_StarkHouse_205.stl | 386420 | 2.565 | 0.1328 | ×10 | ×10 | cm→mm (max extent 2.57 < 8, mean wall 0.133 < 0.16) |
| originals/dog-necklet20230301-31845-fk9jao/enbo/dog-necklet/Ring_StarkHouse_215.obj | 386420 | 2.691 | 0.1393 | ×10 | ×10 | cm→mm (max extent 2.69 < 8, mean wall 0.139 < 0.16) |
| originals/dog-necklet20230301-31845-fk9jao/enbo/dog-necklet/Ring_StarkHouse_215.stl | 386420 | 2.691 | 0.1393 | ×10 | ×10 | cm→mm (max extent 2.69 < 8, mean wall 0.139 < 0.16) |
| originals/3alola-earning1/3alola-earning1-without.stl | 990264 | 2.955 | 0.09149 | ×10 | ×10 | cm→mm (max extent 2.96 < 8, mean wall 0.0915 < 0.16) |
| originals/3alola-earning1/3alola-earning1.stl | 995980 | 2.955 | 0.09104 | ×10 | ×10 | cm→mm (max extent 2.96 < 8, mean wall 0.091 < 0.16) |
| originals/GPD-0006.stl | 15972 | 10.96 | 0.4725 | ×1 | ×1 | mm (max extent 11 ≥ 8) |
| originals/1 (230).stl | 40130 | 20.41 | 0.4779 | ×1 | ×1 | mm (max extent 20.4 ≥ 8) |
| originals/1 (158).stl | 39506 | 20.56 | 0.5352 | ×1 | ×1 | mm (max extent 20.6 ≥ 8) |
| originals/1 (168).stl | 67088 | 20.7 | 0.5393 | ×1 | ×1 | mm (max extent 20.7 ≥ 8) |
| originals/R46/02.stl | 205922 | 20.79 | 0.6289 | ×1 | ×1 | mm (max extent 20.8 ≥ 8) |
| originals/Ring008A1.stl | 73404 | 20.98 | 0.4471 | ×1 | ×1 | mm (max extent 21 ≥ 8) |
| originals/14k-gold-five-stone-bar-ring-ready-for-printable-3d20260905-1-2h8fcr/PhamHan/14k-gold-five-stone-bar-ring-ready-for-printable-3d-model-free-3d-print-mo/Five-Stone Bar Ring - Ready for printable - 3D Model.stl | 21780 | 21.19 | 0.9831 | ×1 | ×1 | mm (max extent 21.2 ≥ 8) |
| originals/14k-gold-five-stone-bar-ring-ready-for-printable-3d20260905-1-2h8fcr/PhamHan/14k-gold-five-stone-bar-ring-ready-for-printable-3d-model-free-3d-print-mo/Five-Stone Bar Ring - Ready for printable - 3D Model.obj | 62060 | 21.19 | 0.9538 | ×1 | ×1 | mm (max extent 21.2 ≥ 8) |
| originals/1 (173).stl | 42098 | 21.48 | 0.4629 | ×1 | ×1 | mm (max extent 21.5 ≥ 8) |
| originals/1 (154) (1).stl | 74786 | 21.56 | 0.4531 | ×1 | ×1 | mm (max extent 21.6 ≥ 8) |
| originals/1 (154).stl | 74786 | 21.56 | 0.4531 | ×1 | ×1 | mm (max extent 21.6 ≥ 8) |
| originals/1 (188).stl | 54018 | 21.57 | 0.5575 | ×1 | ×1 | mm (max extent 21.6 ≥ 8) |
| originals/R46/01.stl | 47648 | 21.62 | 1.211 | ×1 | ×1 | mm (max extent 21.6 ≥ 8) |
| originals/1 (180).stl | 59182 | 21.77 | 0.4043 | ×1 | ×1 | mm (max extent 21.8 ≥ 8) |
| originals/drnGNf.stl | 771392 | 22.01 | 0.7402 | ×1 | ×1 | mm (max extent 22 ≥ 8) |
| originals/Rg112Nf.stl | 879998 | 22.89 | 0.9336 | ×1 | ×1 | mm (max extent 22.9 ≥ 8) |
| originals/1 (193).stl | 61372 | 23.06 | 0.4003 | ×1 | ×1 | mm (max extent 23.1 ≥ 8) |
| originals/1 (190).stl | 22144 | 23.44 | 0.5376 | ×1 | ×1 | mm (max extent 23.4 ≥ 8) |
| originals/dragon.stl | 1099629 | 23.59 | 0.9482 | ×1 | ×1 | mm (max extent 23.6 ≥ 8) |
| originals/emerald-cut-diamond-eternity-band-ring20260910-1-e3ttin/CADia/emerald-cut-diamond-eternity-band-ring/ADCAD-323.stl | 27598 | 23.88 | 0.7225 | ×1 | ×1 | mm (max extent 23.9 ≥ 8) |
| originals/a1.stl | 482472 | 25.32 | 0.5187 | ×1 | ×1 | mm (max extent 25.3 ≥ 8) |
| originals/turkish-earring-exclusive-for-the-first-time20240408-147488-8gx3al/alareefi3d/turkish-earring-exclusive-for-the-first-time/122 with casting supports, printing supports.stl | 104906 | 26.67 | 0.3619 | ×1 | ×1 | mm (max extent 26.7 ≥ 8) |
| originals/12#10010P.stl | 67594 | 27.49 | 0.3873 | ×1 | ×1 | mm (max extent 27.5 ≥ 8) |
| designer/5 (7).stl | 1629982 | 27.7 | 0.2561 | ×1 | ×1 | mm (max extent 27.7 ≥ 8) |
| originals/1.stl | 2378586 | 27.77 | 0.1832 | ×1 | ×1 | mm (max extent 27.8 ≥ 8) |
| originals/rings-high-quality-jewelry-jewelry-ring-light-weigh20231010-23993-pws102/3D-jewelmall/rings-high-quality-jewelry-jewelry-ring-light-weight-3d-print-model-3d-jewelmall-42af/1.stl | 2378586 | 27.77 | 0.1832 | ×1 | ×1 | mm (max extent 27.8 ≥ 8) |
| originals/rings-high-quality-jewelry-jewelry-ring-light-weigh20231010-23993-pws102/3D-jewelmall/rings-high-quality-jewelry-jewelry-ring-light-weight-3d-print-model-3d-jewelmall-42af/2.obj | 2378586 | 27.77 | 0.1832 | ×1 | ×1 | mm (max extent 27.8 ≥ 8) |
| originals/03.stl | 106920 | 28.17 | 0.9492 | ×1 | ×1 | mm (max extent 28.2 ≥ 8) |
| originals/Ring021.stl | 200428 | 30.1 | 1.072 | ×1 | ×1 | mm (max extent 30.1 ≥ 8) |
| designer/TAKIM 6 R.stl | 314884 | 30.84 | 0.2111 | ×1 | ×1 | mm (max extent 30.8 ≥ 8) |
| originals/turkish-earring-exclusive-for-the-first-time20240408-147488-8gx3al/alareefi3d/turkish-earring-exclusive-for-the-first-time/122.stl | 67752 | 31.22 | 0.2397 | ×1 | ×1 | mm (max extent 31.2 ≥ 8) |
| designer/011.stl | 2276534 | 41.97 | 0.1798 | ×1 | ×1 | mm (max extent 42 ≥ 8) |
| designer/1 KOCANLi.stl | 192000 | 45.37 | 0.3934 | ×1 | ×1 | mm (max extent 45.4 ≥ 8) |
| designer/20.stl | 966830 | 54.26 | 0.3602 | ×1 | ×1 | mm (max extent 54.3 ≥ 8) |
| originals/GLBR-0020.stl | 43330 | 60.21 | 0.4068 | ×1 | ×1 | mm (max extent 60.2 ≥ 8) |
| designer/TAKIM 6.stl | 1536484 | 62.53 | 0.2134 | ×1 | ×1 | mm (max extent 62.5 ≥ 8) |
| designer/EE2.stl | 1636788 | 74.14 | 0.2456 | ×1 | ×1 | mm (max extent 74.1 ≥ 8) |
| designer/EE1.stl | 1650130 | 74.15 | 0.2543 | ×1 | ×1 | mm (max extent 74.1 ≥ 8) |
| originals/GLBR-0031.stl | 87764 | 76.46 | 0.4697 | ×1 | ×1 | mm (max extent 76.5 ≥ 8) |
| originals/GLBR-0013.stl | 333202 | 104.7 | 0.3539 | ×1 | ×1 | mm (max extent 105 ≥ 8) |
| designer/51.stl | 647176 | 126.2 | 0.3633 | ×1 | ×1 | mm (max extent 126 ≥ 8) |
| designer/50.stl | 647500 | 135.6 | 0.3648 | ×1 | ×1 | mm (max extent 136 ≥ 8) |
| designer/91.stl | 200004 | 197.6 | 0.5385 | ×1 | ×1 | mm (max extent 198 ≥ 8) |
