"""Self-check for the track K job path (engine/job.py step_cad_bracelet, offline): a bangle / braided strip reading
is built by engine/cad/bracelets.py with no Tripo sketch; line bracelets keep engine/bracelet.py's links.
Run: cd engine && uv run python test_job_bracelet.py"""

import sys
from pathlib import Path

import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import design_spec as DS  # noqa: E402
import job as J  # noqa: E402


def spec(typ, notes="", findings=()):
    return DS.from_dict({"piece": {"category": "bracelet", "type": typ, "subtypes": []}, "styles": [], "motifs": [],
                         "techniques": [], "stones": [], "symmetry": "mirror", "openwork": False,
                         "metal": {"colour": "yellow"}, "findings": list(findings), "notes": notes,
                         "confidence": 0.9})


def main():
    hinged = spec("bracelet.bangle.hinged", "braided hinged oval bangle")
    assert J.engineered_bracelet(hinged)
    assert J.engineered_bracelet(spec("bracelet.link", "flat woven braid strip"))
    assert not J.engineered_bracelet(spec("bracelet.tennis"))
    assert not J.engineered_bracelet(spec("bracelet.link", "a chain of plain links"))
    (mesh, gems, bought), rep = J.step_cad_bracelet(hinged, "18k")
    m = trimesh.Trimesh(mesh.vertices, mesh.faces, process=True)
    assert m.is_watertight, "the bangle's cast parts are not watertight"
    assert len(m.split(only_watertight=False)) == 2, "two halves, each one body (runners on)"
    assert rep["body"] == "bangle_hinged" and rep["surface"] == "braid" and rep["mechanism"]["pass"], rep
    assert 18 <= rep["net_g"] <= 30 and rep["gross_g"] > rep["net_g"], rep
    assert any("pin" in b["item"] for b in bought) and not gems
    print(f"job bracelet OK: {rep['body']} {rep['surface']} {rep['net_g']} g net / {rep['gross_g']} g cast, "
          f"{len(m.faces)} faces, mechanism {rep['mechanism']['closed_gap']} mm closed")


if __name__ == "__main__":
    main()
