"""The ordered size of every bracelet family. One rule each, with its source; the text says what was assumed."""
from __future__ import annotations

import numpy as np

import bracelet as BR  # the oval bangle rules (EE1/EE2) live there

from .model import BraceletError, Design, Order

# Rio Grande round bangle inner diameters (vs_bangle_round): S / M / L, by wrist circumference up to
ROUND_BY_WRIST = ((160.0, "S"), (172.0, "M"), (10_000.0, "L"))
MIN_SLIP_ON_ID = 57.0  # a closed bangle below this does not pass an adult hand (smallest retail size 2.25 in)
DEFAULT_WRIST = 165.0
OVAL_ASPECT = BR.OVAL_M[1] / BR.OVAL_M[0]


def flexible_length(design: Design, spec=None) -> tuple[float, str]:
    """Closed length of a chain / line bracelet, clasp included: the order, else wrist + comfort ease
    (recommend.bracelet_params: wrist 160 + 19)."""
    o = design.order
    if o.length_mm is not None:
        return float(o.length_mm), "ordered length"
    if o.default_mm is not None:
        return float(o.default_mm), f"{o.default_mm:.0f} mm, the usual anklet (no size ordered: assumed)"
    wrist = o.wrist_mm if o.wrist_mm is not None else 160.0
    how = f"wrist {wrist:.0f} + 19 mm comfort" + ("" if o.wrist_mm is not None else " (no size ordered: assumed)")
    return float(wrist + 19.0), how


def round_inner(order: Order) -> tuple[float, str]:
    """Inner diameter of a closed slip-on bangle. An order's length for a bangle is "around the hand (widest part)"
    (web/lib/sizes.ts): the inside goes all the way round it. Raises when a hand could not pass."""
    if order.length_mm is not None:
        return float(order.length_mm / np.pi), f"around the hand {order.length_mm:.0f} mm"
    if order.inner_mm is not None:
        d, how = float(order.inner_mm), "ordered inner diameter"
    else:
        wrist = order.wrist_mm if order.wrist_mm is not None else DEFAULT_WRIST
        size = next(s for limit, s in ROUND_BY_WRIST if wrist <= limit)
        d = BR.ROUND_IDS[size]
        how = f"size {size} for wrist {wrist:.0f}" + ("" if order.wrist_mm is not None else " (assumed)")
    if d < MIN_SLIP_ON_ID:
        raise BraceletError(f"slip-on bangle: inner diameter {d:.1f} mm < {MIN_SLIP_ON_ID:.0f}: the hand cannot pass "
                            "(order a hinged bangle)")
    return d, how


def oval_inner(order: Order) -> tuple[tuple[float, float], str]:
    """Inner (major, minor) axes of a hinged bangle or cuff (it opens, so it follows the wrist). An ordered length is
    the inside perimeter, as for a slip-on."""
    if order.length_mm is not None:
        per = BR.ellipse_perimeter(1.0, OVAL_ASPECT)  # perimeter of the oval with semi-axes 1 and the aspect
        a = 2.0 * order.length_mm / per
        return (round(a, 3), round(a * OVAL_ASPECT, 3)), f"inside perimeter {order.length_mm:.0f} mm"
    if order.inner_mm is not None:
        a = float(order.inner_mm)
        return (a, round(a * OVAL_ASPECT, 2)), "ordered inner major axis"
    wrist = order.wrist_mm if order.wrist_mm is not None else DEFAULT_WRIST
    how = f"oval for wrist {wrist:.0f}" + ("" if order.wrist_mm is not None else " (assumed)")
    return BR.oval_for_wrist(wrist), how


__all__ = ["DEFAULT_WRIST", "MIN_SLIP_ON_ID", "flexible_length", "oval_inner", "round_inner"]
