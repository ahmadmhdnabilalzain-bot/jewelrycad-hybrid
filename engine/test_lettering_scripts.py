"""Run: uv run python test_lettering_scripts.py (from engine/). Checks: every Arabic script raised and engraved
on built solids, which scripts are refused as a cut-out, the least nastaliq height, seals cut mirrored."""
import tempfile
from dataclasses import replace
from pathlib import Path

import numpy as np

import lettering as L
import text_shape as TS
from test_lettering import check, refused

# --- 6. scripts and seals ------------------------------------------------------------------------------------

# six names: dots above and below, letters that never join on their left (ز ر و د ا), one of six letters
NAMES = ("محمد", "زينب", "خديجة", "يوسف", "زكرياء", "فاطمة")
NOT_IT = {"محمد": "محمر", "زينب": "زينت", "خديجة": "حديجة", "يوسف": "يوسق", "زكرياء": "زكريا", "فاطمة": "فاطمه"}
SCRIPTS = ("naskh", "kufic", "ruqah", "nastaliq")
PLATE = {"naskh": 4.0, "kufic": 4.0, "ruqah": 4.0, "nastaliq": 4.5}      # raised and engraved letter height
CUT_OUT = ("naskh",)                                                      # the scripts offered as a cut-out plate


def alif(script):
    y0, y1 = np.array(TS.shape("ا", script).outline.bounds())[[1, 3]]
    return y1 - y0


def test_scripts(tmp):
    for script in SCRIPTS:
        assert abs(alif(script) - alif("naskh")) < 0.02, (script, alif(script))       # one height for every script
        if script != "naskh":
            assert TS.shape(NAMES[0], script).outline.bounds() != TS.shape(NAMES[0]).outline.bounds(), script
        for name in NAMES:
            for mode in ("raised", "engraved"):
                check(L.lettered_plate(name, mode, font=script, height=PLATE[script]), (NOT_IT[name],), tmp)
            if script not in CUT_OUT:
                refused(f"{script} {name} cut out", lambda name=name, script=script: L.name_plate(name, font=script),
                        script)
            print(f"{script} {name}: ok")


def test_least_height():
    refused("small nastaliq raised", lambda: L.lettered_plate(NAMES[0], "raised", font="nastaliq"), "4.00", "4.5")


def test_seal(tmp):
    """A seal is cut mirrored: the file reads the word only as a mirror image."""
    for script in ("naskh", "ruqah"):
        p = L.lettered_plate(NAMES[0], "engraved", font=script, height=PLATE[script], mirror=True)
        mesh, _ = check(p, (NOT_IT[NAMES[0]],), tmp)
        assert not L.read_back(mesh, replace(p, style=replace(p.style, mirror=False)))["ok"], "not mirrored"
        flipped = mesh.copy()
        flipped.apply_transform(np.diag([-1, 1, 1, 1]))
        assert L.read_back(flipped, replace(p, style=replace(p.style, mirror=False)))["ok"], "not its mirror image"
        print(f"seal in {script}: mirrored, reads back")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        test_scripts(Path(d))
        test_seal(Path(d))
    test_least_height()
    print("test_lettering_scripts: OK")
