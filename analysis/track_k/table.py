"""Track K: the K1-K6 table from the measure / judge / build JSONs (analysis/track_k/run_all.sh's work dir).

    python analysis/track_k/table.py WORK_DIR > analysis/track_k/TABLE.md
"""
import json
import sys
from pathlib import Path

W = Path(sys.argv[1])
J = lambda n: json.loads((W / n).read_text()) if (W / n).exists() else {}  # noqa: E731


def pct(a, b):
    return f"{100 * (a - b) / b:+.1f} %"


def g(d, *keys, default=None):
    for k in keys:
        if not isinstance(d, dict) or k not in d:
            return default
        d = d[k]
    return d


# the gauge: a solid strand's median local thickness; a hollow wall's p25 (its p50 is where two walls overlap,
# 0.48-0.51 on 91: the A2 notes' "double-wall" mode)
PAIRS = [("EE1 (top half)", "m_designer_EE1.json", "m_ee_top.json", "skin (strands)", "p50", "strand"),
         ("EE2 (bottom half)", "m_designer_EE2.json", "m_ee_bottom.json", "skin (strands)", "p50", "strand"),
         ("91 (curb strip)", "m_designer_91.json", "m_strip91.json", "links", "p25", "link wall"),
         ("20 (oval link)", "m_designer_link20.json", "m_link20.json", "all", "p25", "link wall")]


def main():
    judge = J("judge.json")
    rows = ["| piece | metric | designer | engine | Δ | bar | pass |", "|---|---|---|---|---|---|---|"]
    for name, fd, fe, zone, q, what in PAIRS:
        d, e = J(fd), J(fe)
        if not d or not e:
            continue
        add = lambda m, a, b, delta, bar, ok: rows.append(f"| {name} | {m} | {a} | {b} | {delta} | {bar} | {'✅' if ok else '❌'} |")  # noqa: E731
        jk = {"EE1 (top half)": "EE1", "EE2 (bottom half)": "EE2", "91 (curb strip)": "strip91",
              "20 (oval link)": "link20"}[name]
        if jk in judge:
            add("K1 geometry judge", "", f"{judge[jk]['verdict'].upper()} {judge[jk]['score']}", "", "MATCH",
                judge[jk]["verdict"] == "match")
        for label, path in ((f"{what} local thickness {q}", ("castability", "local_thickness", zone, q)),):
            a, b = g(d, *path), g(e, *path)
            if a and b:
                add(f"K2 {label}", a, b, pct(b, a), "±10 %", abs(b - a) / a <= 0.10)
        for label, path in (("plate p50", ("sections", "plate", "p50")), ("wrist rail p50", ("sections", "wrist_rail", "p50")),
                            ("runner Ø p50", ("sections", "runner_d", "p50")), ("rail Ø p50", ("sections", "rail_d", "p50")),
                            ("rung Ø p50", ("sections", "rung_d", "p50"))):
            a, b = g(d, *path), g(e, *path)
            if a and b:
                add(f"K2 {label}", a, b, pct(b, a), "±10 %", abs(b - a) / a <= 0.10)
        a, b = g(d, "metal", "weight_18k_g"), g(e, "metal", "weight_18k_g")
        add("K4 weight 18k (g, as cast)", a, b, pct(b, a), "±15 %", abs(b - a) / a <= 0.15)
        wd, we = g(d, "metal", "watertight"), g(e, "metal", "watertight")
        add("K3 watertight · bodies · non-manifold edges", f"{wd} · {g(d, 'metal', 'bodies')} · {g(d, 'metal', 'non_manifold_edges')}",
            f"{we} · {g(e, 'metal', 'bodies')} · {g(e, 'metal', 'non_manifold_edges')}", "", "true · 1 · 0",
            we and g(e, "metal", "bodies") == 1 and g(e, "metal", "non_manifold_edges") == 0)
        add("K3 quality gate · castability", f"— · {g(d, 'castability', 'verdict')}",
            f"{g(e, 'quality_gate', 'verdict')} · {g(e, 'castability', 'verdict')}", "", "pass · pass/warn",
            g(e, "quality_gate", "verdict") == "pass" and g(e, "castability", "verdict") in ("pass", "warn"))
        a, b = g(d, "smoothness", "noise_um"), g(e, "smoothness", "noise_um")
        add("K3 plain-metal wobble (µm, finish_surface)", a, b, "", "≤ designer", b <= a)
        a, b = g(d, "smoothness", "surface_noise_um"), g(e, "smoothness", "surface_noise_um")
        if a is not None and b is not None:
            add("K3 quadric residual (µm, finish_metrics; edge share)",
                f"{a} ({g(d, 'smoothness', 'edge_share')})", f"{b} ({g(e, 'smoothness', 'edge_share')})", "",
                "≤ designer", b <= a)
        add("K6 slivers · longest edge (mm)", f"{g(d, 'metal', 'slivers')} · {g(d, 'metal', 'edge_max_mm')}",
            f"{g(e, 'metal', 'slivers')} · {g(e, 'metal', 'edge_max_mm')}", "", "0 · short",
            g(e, "metal", "slivers") == 0)
    print("\n".join(rows))


if __name__ == "__main__":
    main()
