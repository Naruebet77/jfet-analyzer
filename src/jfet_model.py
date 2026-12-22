"""JFET transfer characteristic (Shockley model) for N-channel JFET."""

from __future__ import annotations

import math
import re


SUPPORTED_UNITS = {
    "a": 1.0,
    "ma": 0.001,
    "v": 1.0,
    "ohm": 1.0,
    "kohm": 1000.0,
    # e-MOSFET transconductance parameter K (A/V^2 or mA/V^2)
    "a/v2": 1.0,
    "a/v^2": 1.0,
    "ma/v2": 0.001,
    "ma/v^2": 0.001,
}

CANONICAL_UNITS = {
    "a": "A",
    "ma": "mA",
    "v": "V",
    "ohm": "ohm",
    "kohm": "kOhm",
    "a/v2": "A/V2",
    "a/v^2": "A/V2",
    "ma/v2": "mA/V2",
    "ma/v^2": "mA/V2",
}


class InputError(ValueError):
    """Invalid user input / unsupported format."""


def parse_value_with_unit(text: str, quantity_name: str, allowed_units: set[str]) -> float:
    """Parse a value+unit string (e.g. 8mA, -4V, 2kOhm) into SI units."""
    raw = text.strip().replace(" ", "")
    match = re.fullmatch(r"([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)([A-Za-z][A-Za-z0-9^/]*)", raw)
    if not match:
        raise InputError(
            f"ERROR: {quantity_name} must be value+unit (examples: 8mA, -4V, 2kOhm). Got '{text}'"
        )

    value = float(match.group(1))
    unit_raw = match.group(2)
    unit_key = unit_raw.lower()
    # Accept common case styles while keeping message clear.
    if unit_key not in SUPPORTED_UNITS:
        raise InputError(f"ERROR: unsupported unit '{unit_raw}' for {quantity_name}")

    # Normalize accepted display forms.
    canonical = CANONICAL_UNITS[unit_key]
    if canonical.lower() not in {u.lower() for u in allowed_units}:
        allowed = ", ".join(sorted(allowed_units))
        raise InputError(
            f"ERROR: unit for {quantity_name} must be one of [{allowed}] (got '{unit_raw}')"
        )

    return value * SUPPORTED_UNITS[unit_key]


def format_value(value_si: float, unit: str) -> str:
    """Format SI value into common EE units for display."""
    unit_lower = unit.lower()
    if unit_lower == "ma":
        return f"{value_si * 1000:.6g} mA"
    if unit_lower == "a":
        return f"{value_si:.6g} A"
    if unit_lower == "v":
        return f"{value_si:.6g} V"
    if unit_lower == "kohm":
        return f"{value_si / 1000:.6g} kOhm"
    if unit_lower == "ohm":
        return f"{value_si:.6g} ohm"
    if unit_lower in {"ma/v2", "ma/v^2"}:
        return f"{value_si * 1000:.6g} mA/V²"
    if unit_lower in {"a/v2", "a/v^2"}:
        return f"{value_si:.6g} A/V²"
    return f"{value_si:.6g} {unit}"


def validate_jfet_params(idss_a: float, vp_v: float) -> None:
    if idss_a <= 0:
        raise InputError("ERROR: IDSS must be > 0")
    if vp_v >= 0:
        raise InputError("ERROR: VP must be < 0 for an N-channel JFET (example: -4V)")


def validate_vgs_sweep(vgs_min_v: float, vgs_max_v: float, step_v: float, vp_v: float) -> None:
    if step_v <= 0:
        raise InputError("ERROR: step must be > 0")
    if vgs_min_v > vgs_max_v:
        raise InputError("ERROR: VGS_min must be <= VGS_max")
    # Strict policy (Step 2 decision A): any point outside VP..0 is an error.
    eps = 1e-12
    n_steps = math.floor((vgs_max_v - vgs_min_v) / step_v + 1e-12)
    for i in range(n_steps + 1):
        vgs = vgs_min_v + i * step_v
        if vgs > vgs_max_v + eps:
            break
        if vgs < vp_v - eps or vgs > 0 + eps:
            raise InputError(
                "ERROR: VGS sweep contains value outside model range (VP <= VGS <= 0). "
                f"Found VGS={vgs:.6g} V, VP={vp_v:.6g} V"
            )
    # Also ensure the max point itself is within range (handles floating step cases).
    if vgs_max_v < vp_v - eps or vgs_max_v > 0 + eps:
        raise InputError("ERROR: VGS_max is outside model range (VP <= VGS <= 0)")
    if vgs_min_v < vp_v - eps or vgs_min_v > 0 + eps:
        raise InputError("ERROR: VGS_min is outside model range (VP <= VGS <= 0)")


def shockley_id(idss_a: float, vp_v: float, vgs_v: float) -> float:
    """Shockley equation for N-channel JFET. Assumes inputs already validated."""
    # vp_v is negative.
    id_a = idss_a * (1 - (vgs_v / vp_v)) ** 2
    # Clamp tiny negative numerical noise to 0.
    if id_a < 0 and abs(id_a) < 1e-15:
        id_a = 0.0
    return id_a


def generate_vgs_points(vgs_min_v: float, vgs_max_v: float, step_v: float) -> list[float]:
    points: list[float] = []
    eps = 1e-12
    n_steps = math.floor((vgs_max_v - vgs_min_v) / step_v + 1e-12)
    for i in range(n_steps + 1):
        vgs = vgs_min_v + i * step_v
        if vgs > vgs_max_v + eps:
            break
        # Snap -0.0
        if abs(vgs) < 1e-12:
            vgs = 0.0
        points.append(vgs)
    # Include max if step doesn't land exactly on it.
    if not points or points[-1] < vgs_max_v - 1e-9:
        points.append(0.0 if abs(vgs_max_v) < 1e-12 else vgs_max_v)
    return points


def calc_transfer_curve(
    idss_a: float, vp_v: float, vgs_min_v: float, vgs_max_v: float, step_v: float
) -> list[dict[str, float]]:
    validate_jfet_params(idss_a, vp_v)
    validate_vgs_sweep(vgs_min_v, vgs_max_v, step_v, vp_v)

    curve = []
    for vgs_v in generate_vgs_points(vgs_min_v, vgs_max_v, step_v):
        id_a = shockley_id(idss_a, vp_v, vgs_v)
        curve.append({"vgs_v": vgs_v, "id_a": id_a})
    return curve
