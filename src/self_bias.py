"""Self-bias Q-point solver for N-channel JFET (DC)."""

from __future__ import annotations

from dataclasses import dataclass

from jfet_model import InputError, format_value, shockley_id, validate_jfet_params


@dataclass
class SelfBiasResult:
    idq_a: float
    vgsq_v: float
    vdsq_v: float
    status: str  # Valid / WARNING
    message: str


def validate_self_bias_inputs(vdd_v: float, rd_ohm: float, rs_ohm: float, idss_a: float, vp_v: float) -> None:
    validate_jfet_params(idss_a, vp_v)
    if vdd_v <= 0:
        raise InputError("ERROR: VDD must be > 0")
    if rd_ohm <= 0:
        raise InputError("ERROR: RD must be > 0")
    if rs_ohm <= 0:
        raise InputError("ERROR: RS must be > 0")


def _f_vgs(vgs_v: float, idss_a: float, vp_v: float, rs_ohm: float) -> float:
    """f(VGS) = I_D(shockley) - I_D(from self-bias line). Root gives Q-point."""
    id_shockley = shockley_id(idss_a, vp_v, vgs_v)
    id_line = -vgs_v / rs_ohm  # from VGS = -ID*RS, VG~0
    return id_shockley - id_line


def solve_self_bias(vdd_v: float, rd_ohm: float, rs_ohm: float, idss_a: float, vp_v: float) -> SelfBiasResult:
    """Solve N-channel JFET self-bias Q-point.

    Uses bisection on VGS in [VP, 0] (physical range for this model).
    """
    validate_self_bias_inputs(vdd_v, rd_ohm, rs_ohm, idss_a, vp_v)

    lo = vp_v
    hi = 0.0
    f_lo = _f_vgs(lo, idss_a, vp_v, rs_ohm)
    f_hi = _f_vgs(hi, idss_a, vp_v, rs_ohm)

    root = None
    # Check endpoints / near-endpoints.
    if abs(f_lo) <= 1e-12:
        root = lo
    elif abs(f_hi) <= 1e-12:
        root = hi
    elif f_lo == 0:
        root = lo
    elif f_hi == 0:
        root = hi
    elif f_lo * f_hi < 0:
        a, b = lo, hi
        fa, fb = f_lo, f_hi
        for _ in range(200):
            mid = (a + b) / 2.0
            fm = _f_vgs(mid, idss_a, vp_v, rs_ohm)
            if abs(fm) < 1e-12 or (b - a) < 1e-12:
                root = mid
                break
            if fa * fm < 0:
                b, fb = mid, fm
            else:
                a, fa = mid, fm
        if root is None:
            root = (a + b) / 2.0
    else:
        # Fallback: scan for sign change (numerical safety)
        steps = 2000
        prev_v = lo
        prev_f = f_lo
        for i in range(1, steps + 1):
            v = lo + (hi - lo) * i / steps
            fv = _f_vgs(v, idss_a, vp_v, rs_ohm)
            if abs(fv) < 1e-12:
                root = v
                break
            if prev_f * fv < 0:
                # Refine with bisection
                a, b = prev_v, v
                fa, fb = prev_f, fv
                for _ in range(200):
                    mid = (a + b) / 2.0
                    fm = _f_vgs(mid, idss_a, vp_v, rs_ohm)
                    if abs(fm) < 1e-12 or (b - a) < 1e-12:
                        root = mid
                        break
                    if fa * fm < 0:
                        b, fb = mid, fm
                    else:
                        a, fa = mid, fm
                if root is None:
                    root = (a + b) / 2.0
                break
            prev_v, prev_f = v, fv

    if root is None:
        return SelfBiasResult(
            idq_a=float("nan"),
            vgsq_v=float("nan"),
            vdsq_v=float("nan"),
            status="WARNING",
            message=(
                "WARNING / Model not applicable: no physical Q-point root found in "
                f"VP <= VGS <= 0 (VP={format_value(vp_v, 'V')}) for the given inputs"
            ),
        )

    vgsq_v = root
    idq_a = shockley_id(idss_a, vp_v, vgsq_v)
    vdsq_v = vdd_v - idq_a * (rd_ohm + rs_ohm)

    # Saturation condition for N-channel JFET: VDS >= VGS - VP
    saturation_limit = vgsq_v - vp_v
    if vdsq_v < saturation_limit - 1e-9:
        return SelfBiasResult(
            idq_a=idq_a,
            vgsq_v=vgsq_v,
            vdsq_v=vdsq_v,
            status="WARNING",
            message=(
                "WARNING / Model not applicable: Q-point computed but fails saturation condition "
                f"(VDS={format_value(vdsq_v, 'V')} < VGS-VP={format_value(saturation_limit, 'V')}); "
                "Shockley pinch-off/saturation model may not apply"
            ),
        )

    return SelfBiasResult(
        idq_a=idq_a,
        vgsq_v=vgsq_v,
        vdsq_v=vdsq_v,
        status="Valid",
        message="Valid: Q-point is physically valid and passes saturation check (VDS >= VGS - VP)",
    )
