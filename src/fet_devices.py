"""N-channel FET device models for Lab 06 (DC, ideal saturation models).

Families:
  - JFET:      Shockley transfer, IDSS > 0, VP = VGS(off) < 0, VP <= VGS <= 0
  - d-MOSFET:  Shockley transfer, IDSS > 0, VP < 0, VGS >= VP (VGS > 0 allowed)
  - e-MOSFET:  Threshold square-law, VT > 0, K > 0, ID = K(VGS - VT)^2 for VGS > VT
"""

from __future__ import annotations

from dataclasses import dataclass

from jfet_model import InputError, format_value, shockley_id, validate_jfet_params

DEVICE_JFET = "JFET"
DEVICE_D_MOSFET = "d-MOSFET"
DEVICE_E_MOSFET = "e-MOSFET"

DEVICE_LABELS = {
    DEVICE_JFET: "JFET (N-channel)",
    DEVICE_D_MOSFET: "d-MOSFET (N-channel)",
    DEVICE_E_MOSFET: "e-MOSFET (N-channel)",
}

EPS = 1e-9


@dataclass(frozen=True)
class DeviceParams:
    kind: str
    idss_a: float | None = None
    vp_v: float | None = None
    vt_v: float | None = None
    k_a_per_v2: float | None = None


def validate_device_params(p: DeviceParams) -> None:
    if p.kind not in DEVICE_LABELS:
        raise InputError(f"ERROR: unknown FET device '{p.kind}'")
    if p.kind in (DEVICE_JFET, DEVICE_D_MOSFET):
        if p.idss_a is None or p.vp_v is None:
            raise InputError("ERROR: Shockley model requires IDSS and VP")
        validate_jfet_params(p.idss_a, p.vp_v)
    else:
        if p.vt_v is None or p.k_a_per_v2 is None:
            raise InputError("ERROR: Square-law model requires VT and K")
        if p.vt_v <= 0:
            raise InputError("ERROR: VT must be > 0 for an N-channel e-MOSFET")
        if p.k_a_per_v2 <= 0:
            raise InputError("ERROR: K must be > 0 (units: mA/V2 or A/V2)")


def uses_shockley(p: DeviceParams) -> bool:
    return p.kind in (DEVICE_JFET, DEVICE_D_MOSFET)


def in_device_vgs_range(p: DeviceParams, vgs_v: float) -> bool:
    """Check whether VGS is inside the ideal DC transfer model range."""
    validate_device_params(p)
    if uses_shockley(p):
        assert p.vp_v is not None
        if vgs_v < p.vp_v - EPS:
            return False
        # JFET gate-channel PN junction must stay reverse-biased (VGS <= 0).
        # d-MOSFET is insulated and may operate with VGS > 0.
        if p.kind == DEVICE_JFET and vgs_v > EPS:
            return False
        return True
    assert p.vt_v is not None
    return vgs_v > p.vt_v + EPS


def device_id_a(p: DeviceParams, vgs_v: float) -> float:
    """Drain current in amperes from the device transfer equation.

    Caller must check in_device_vgs_range() first for validity.
    """
    validate_device_params(p)
    if uses_shockley(p):
        assert p.idss_a is not None and p.vp_v is not None
        return shockley_id(p.idss_a, p.vp_v, vgs_v)
    assert p.vt_v is not None and p.k_a_per_v2 is not None
    if vgs_v <= p.vt_v:
        return 0.0
    return p.k_a_per_v2 * (vgs_v - p.vt_v) ** 2


def region_margin_v(p: DeviceParams, vgs_v: float) -> float:
    """Saturation boundary for the ideal model: VDS >= VGS - VP or VGS - VT."""
    validate_device_params(p)
    if uses_shockley(p):
        assert p.vp_v is not None
        return vgs_v - p.vp_v
    assert p.vt_v is not None
    return vgs_v - p.vt_v


def passes_saturation(p: DeviceParams, vgs_v: float, vds_v: float) -> bool:
    return vds_v >= region_margin_v(p, vgs_v) - EPS


def device_equation_text(p: DeviceParams) -> str:
    validate_device_params(p)
    if uses_shockley(p):
        assert p.idss_a is not None and p.vp_v is not None
        return (
            f"ID = IDSS (1 − VGS/VP)² = "
            f"{format_value(p.idss_a, 'mA')} · (1 − VGS / {format_value(p.vp_v, 'V')})²"
        )
    assert p.vt_v is not None and p.k_a_per_v2 is not None
    return (
        f"ID = K (VGS − VT)² = "
        f"{format_value(p.k_a_per_v2, 'mA/V2')} · (VGS − {format_value(p.vt_v, 'V')})²"
    )


def transfer_sweep_bounds(p: DeviceParams, v_g0_v: float) -> tuple[float, float]:
    """Default VGS plotting window covering the bias line intercept and Q region."""
    validate_device_params(p)
    if uses_shockley(p):
        assert p.vp_v is not None
        if p.kind == DEVICE_JFET:
            return (p.vp_v, 0.0)
        return (p.vp_v, max(0.0, v_g0_v + 1.0))
    assert p.vt_v is not None
    return (p.vt_v, max(p.vt_v + 3.0, v_g0_v + 1.0))


def transfer_points(
    p: DeviceParams, vgs_min_v: float, vgs_max_v: float, n: int = 160
) -> list[tuple[float, float]]:
    """Sample (VGS_V, ID_A) points of the device transfer characteristic."""
    if n < 2:
        raise InputError("ERROR: transfer sample count must be >= 2")
    points: list[tuple[float, float]] = []
    if not uses_shockley(p):
        assert p.vt_v is not None
        if vgs_min_v <= p.vt_v <= vgs_max_v:
            points.append((p.vt_v, 0.0))
    for i in range(n):
        vgs = vgs_min_v + (vgs_max_v - vgs_min_v) * i / (n - 1)
        if in_device_vgs_range(p, vgs):
            points.append((vgs, device_id_a(p, vgs)))
    return points
