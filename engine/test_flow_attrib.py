"""Self-check for complex_seats.hot_spot_owners: which pavé field each hot-spot feeder belongs to (#67, CB21's
33 feeders against 21.85). Offline, no Tripo credits, under a second.

Known answers on a hand-made flow report:
1. A hot spot within 1.5 mm of the unseated form's own hot spot is the form's, even next to a seat.
2. The others go to the field whose nearest seat is within 3 mm, the nearer field when two qualify.
3. A hot spot 3–10 mm from every seat is "off-field"; one farther than 10 mm is the form's (a moved form mass).
4. Hot spots chained within 3 mm are one lobe: field 0's three make lobes [2, 1].
5. No `before` and no fields: every hot spot is off-field.

    uv run python engine/test_flow_attrib.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import complex_seats as CS  # noqa: E402


def flow(points):
    return {"suggested_sprues": [{"point": p, "thickness_mm": 2.0, "reason": "hot spot"} for p in points]
            + [{"point": [99, 99, 99], "thickness_mm": 1.0, "reason": "fill length"}]}


def main():
    t0 = time.time()
    fields = {0: [[0, 0, 0], [2, 0, 0], [10, 0, 0]], 1: [[0, 20, 0], [4, 20, 0]]}
    after = flow([[0, 0, 0.5],     # form's own (1)
                  [2, 0, 1.0], [4, 0, 1.0],   # field 0, one lobe of 2 (4: 2 mm from a seat)
                  [10, 0, 2.0],    # field 0, a lone lobe
                  [2, 19, 0],      # field 1 (2.24 mm from [0,20,0] and [4,20,0])
                  [2, 10, 0],      # 10.0 mm from field 0's [2,0,0], not farther: off-field
                  [5.9, 10, 0],    # 10.2 mm from field 1's [4,20,0]: the form's
                  [6.0, 4.0, 0]])  # 5.66 mm from [2,0,0]: off-field; 7.2 mm from [2,10,0]: its own lobe
    before = flow([[0, 0, 0]])
    r = CS.hot_spot_owners(after, before, fields)
    o = r["owners"]
    assert r["n"] == 8, r
    assert o["form"]["count"] == 2 and o["form"]["lobes"] == 2, o["form"]
    assert o["field 0"]["count"] == 3 and o["field 0"]["lobe_sizes"] == [2, 1], o["field 0"]
    assert o["field 1"]["count"] == 1 and o["field 1"]["seat_mm"] == [2.24], o["field 1"]
    assert o["off-field"]["count"] == 2 and o["off-field"]["lobes"] == 2, o["off-field"]
    assert o["off-field"]["seat_mm"] == [10.0, 5.66], o["off-field"]
    assert sum(v["count"] for v in o.values()) == r["n"]

    # (2) nearer field wins when two are within reach
    r2 = CS.hot_spot_owners(flow([[0, 2.5, 0]]), None, {0: [[0, 0, 0]], 1: [[0, 4, 0]]})
    assert list(r2["owners"]) == ["field 1"], r2

    # (5) nothing to attribute to
    r3 = CS.hot_spot_owners(after, None, None)
    assert list(r3["owners"]) == ["off-field"] and r3["owners"]["off-field"]["count"] == 8, r3
    assert CS.hot_spot_owners({}, None, fields) == {"n": 0, "owners": {}}
    print(f"test_flow_attrib: OK ({time.time() - t0:.1f}s)")


if __name__ == "__main__":
    main()
