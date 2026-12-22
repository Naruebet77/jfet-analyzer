"""Unified DC Q-point solver for Lab 06 (EE01-EE09).

Solves Device Transfer Equation = Circuit Bias Relation analytically
(quadratic in VGS), selects the physical root, and verifies the ideal
saturation operating region before confirming a result.

All internal values are in SI units (A, V, ohm). Display strings carry units.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from bias_circuits import (
    BIAS_FEEDBACK,
    BIAS_LABELS,
    CASES,
    BiasRelation,
    CaseSpec,
    bias_line_points,
    compute_bias_relation,
    load_line_points,
    parse_parameters,
    required_fields,
)
from fet_devices import (
    DEVICE_LABELS,
    DeviceParams,
    device_equation_text,
    device_id_a,
    in_device_vgs_range,
    passes_saturation,
    region_margin_v,
    transfer_points,
    transfer_sweep_bounds,
    uses_shockley,
)
from jfet_model import InputError, format_value

STATUS_VALID = "MODEL_VALID"
STATUS_CUTOFF = "CUTOFF"
STATUS_WARNING = "WARNING / MODEL NOT APPLICABLE"

EPS = 1e-9


@dataclass
class QPointResult:
    case_id: str
    device: str
    bias: str
    status: str
    message: str
    parameters: dict[str, float]
    device_equation: str
    bias_equation: str
    substitution: str
    quadratic_text: str
    roots_text: str
    region_check: str = ""
    # Confirmed operating point (NaN when status is WARNING)
    idq_a: float = float("nan")
    vgsq_v: float = float("nan")
    vdsq_v: float = float("nan")
    vg_v: float = float("nan")
    vs_v: float = float("nan")
    vd_v: float = float("nan")
    v_g0_v: float = float("nan")
    r_eq_ohm: float = float("nan")
    # Diagnostic only (never presented as a confirmed Q-point)
    diagnostic: str = ""
    # Plot series (SI units)
    transfer_series: list[tuple[float, float]] = field(default_factory=list)
    bias_series: list[tuple[float, float]] = field(default_factory=list)
    load_series: list[tuple[float, float]] = field(default_factory=list)
    q_transfer: tuple[float, float] | None = None  # (VGS_V, ID_A)
    q_load: tuple[float, float] | None = None      # (VDS_V, ID_A)
    id_axis_max_a: float = 0.0

    @property
    def confirmed(self) -> bool:
        return self.status in (STATUS_VALID, STATUS_CUTOFF)

    @property
    def is_valid_conduction(self) -> bool:
        return self.status == STATUS_VALID


def _solve_quadratic(a: float, b: float, c: float) -> tuple[list[float], str]:
    disc = b * b - 4 * a * c
    if disc < -1e-9:
        return [], f"a={a:.6g}, b={b:.6g}, c={c:.6g} → D={disc:.6g} < 0 (ไม่มีรากจริง)"
    disc = max(0.0, disc)
    sqrt_d = math.sqrt(disc)
    roots = sorted({(-b - sqrt_d) / (2 * a), (-b + sqrt_d) / (2 * a)})
    detail = ", ".join(f"{r:.6g}" for r in roots)
    return roots, f"a·VGS² + b·VGS + c = 0 → a={a:.6g}, b={b:.6g}, c={c:.6g} → VGS = {detail}"


def _quadratic_coeffs(
    dev: DeviceParams, relation: BiasRelation
) -> tuple[float, float, float]:
    """Return (a, b, c) of the equation obtained by substituting the bias line."""
    if uses_shockley(dev):
        assert dev.idss_a is not None and dev.vp_v is not None
        vp2 = dev.vp_v ** 2
        a = relation.r_eq_ohm * dev.idss_a
        b = vp2 - 2 * a * dev.vp_v
        c = a * vp2 - vp2 * relation.v_g0_v
        return a, b, c
    assert dev.vt_v is not None and dev.k_a_per_v2 is not None
    vt = dev.vt_v
    a = relation.r_eq_ohm * dev.k_a_per_v2
    b = 1.0 - 2 * a * vt
    c = a * vt * vt - relation.v_g0_v
    return a, b, c


def _nodes(
    case: CaseSpec, p: dict[str, float], relation: BiasRelation, id_a: float
) -> tuple[float, float, float, float, float]:
    """Return (VG, VS, VD, VGS, VDS) for a candidate current."""
    vdd = p["vdd"]
    vs = id_a * p["rs"]
    vd = vdd - id_a * p["rd"]
    if case.bias == BIAS_FEEDBACK:
        vg = vd  # IG ≈ 0 → no drop across RG
    else:
        vg = relation.v_g0_v
    return vg, vs, vd, vg - vs, vd - vs


def _candidate_report(
    dev: DeviceParams, vgs_v: float, id_a: float, vds_v: float, margin_v: float
) -> str:
    return (
        f"VGS={format_value(vgs_v, 'V')}, ID={format_value(id_a, 'mA')}, "
        f"VDS={format_value(vds_v, 'V')}, VGS−{'VP' if uses_shockley(dev) else 'VT'}"
        f"={format_value(margin_v, 'V')}"
    )


def solve_qpoint(
    case_id: str, overrides: dict[str, str] | None = None
) -> QPointResult:
    if case_id not in CASES:
        raise InputError(f"ERROR: unknown case '{case_id}' (available: {', '.join(CASES)})")

    case = CASES[case_id]
    p = parse_parameters(case, overrides)
    relation = compute_bias_relation(case, p)

    dev = DeviceParams(
        kind=case.device,
        idss_a=p.get("idss"),
        vp_v=p.get("vp"),
        vt_v=p.get("vt"),
        k_a_per_v2=p.get("k"),
    )
    vgs_min, vgs_max = transfer_sweep_bounds(dev, relation.v_g0_v)
    r_total = p["rd"] + p["rs"]
    id_supply_max = p["vdd"] / r_total if r_total > 0 else 0.0
    id_axis_max = max(id_supply_max, max((id_a for _, id_a in transfer_points(dev, vgs_min, vgs_max)), default=0.0))
    id_axis_max = max(id_axis_max, 1e-3)

    series = transfer_points(dev, vgs_min, vgs_max)
    bias_series = bias_line_points(relation, vgs_min, vgs_max, id_axis_max * 1.2)
    load_series = load_line_points(p["vdd"], r_total)

    if relation.r_eq_ohm > EPS:
        a, b, c = _quadratic_coeffs(dev, relation)
        roots, roots_text = _solve_quadratic(a, b, c)
        quadratic_text = "แทน ID = (V_G0 − VGS)/R_eq ลงในสมการอุปกรณ์ → สมการกำลังสองใน VGS"
    else:
        roots = [relation.v_g0_v]
        quadratic_text = "R_eq = 0 → Bias Line เป็นเส้นตั้ง"
        roots_text = f"VGS = V_G0 = {format_value(relation.v_g0_v, 'V')}"

    full_valid: list[tuple[float, float, float, float, float, float, float]] = []
    region_fail: list[str] = []
    range_fail: list[str] = []

    for vgs in roots:
        if not in_device_vgs_range(dev, vgs):
            range_fail.append(
                f"VGS={format_value(vgs, 'V')} อยู่นอกช่วงแบบจำลอง"
                + (" (VP <= VGS <= 0 สำหรับ JFET)" if case.device == "JFET" else "")
            )
            continue
        id_a = device_id_a(dev, vgs)
        if id_a < -EPS:
            range_fail.append(f"ID={format_value(id_a, 'mA')} ติดลบ")
            continue
        vg, vs, vd, vgs_calc, vds = _nodes(case, p, relation, id_a)
        if abs(vgs_calc - vgs) > 1e-7:
            range_fail.append("VGS ไม่สอดคล้องกับสมการไบอัส")
            continue
        # VG may legitimately be negative (e.g. JFET fixed bias VGG = -2V),
        # so only Source/Drain/VDS and supply current must stay non-negative.
        if min(vs, vd, vds) < -EPS or id_a > id_supply_max + EPS:
            range_fail.append(
                f"วงจรไม่เป็นไปได้ (VDS={format_value(vds, 'V')} < 0 หรือ ID เกิน VDD/(RD+RS))"
            )
            continue
        margin = region_margin_v(dev, vgs_calc)
        report = _candidate_report(dev, vgs_calc, id_a, vds, margin)
        if passes_saturation(dev, vgs_calc, vds):
            full_valid.append((vgs_calc, id_a, vds, vg, vs, vd, margin))
        else:
            region_fail.append(f"ไม่ผ่าน saturation: {report}")

    base = dict(
        case_id=case_id,
        device=case.device,
        bias=case.bias,
        parameters=p,
        device_equation=device_equation_text(dev),
        bias_equation=relation.equation_text,
        substitution=relation.substitution_text,
        quadratic_text=quadratic_text,
        roots_text=roots_text,
        v_g0_v=relation.v_g0_v,
        r_eq_ohm=relation.r_eq_ohm,
        transfer_series=series,
        bias_series=bias_series,
        load_series=load_series,
        id_axis_max_a=id_axis_max,
    )

    def finish(status: str, message: str, **kwargs) -> QPointResult:
        result = QPointResult(status=status, message=message, **base)
        for key, value in kwargs.items():
            setattr(result, key, value)
        return result

    # ---- Case 1: confirmed conduction Q-point ----
    if full_valid:
        # Deterministic selection if more than one root passes all checks.
        full_valid.sort(key=lambda r: r[1])
        vgs, id_a, vds, vg, vs, vd, margin = full_valid[0]
        check_name = "VP" if uses_shockley(dev) else "VT"
        region_check = (
            f"VDS >= VGS − {check_name} ? {format_value(vds, 'V')} >= {format_value(margin, 'V')} "
            "[PASS]" if passes_saturation(dev, vgs, vds) else "FAIL"
        )
        extra = ""
        if len(full_valid) > 1:
            extra = f" (พบ {len(full_valid)} รากที่ผ่านเงื่อนไข เลือกราก ID ต่ำสุด)"
        if case.device == "JFET" and vgs > EPS:
            extra = " (ข้อควรระวัง: JFET VGS > 0 ใช้ไม่ได้ตามแบบจำลอง PN reverse-bias)"
        return finish(
            STATUS_VALID,
            "MODEL_VALID: Q-point ผ่านสมการอุปกรณ์ สมการไบอัส และ Operating Region"
            + extra,
            idq_a=id_a, vgsq_v=vgs, vdsq_v=vds, vg_v=vg, vs_v=vs, vd_v=vd,
            region_check=region_check,
            q_transfer=(vgs, id_a),
            q_load=(vds, id_a),
        )

    # ---- Case 2: cutoff (V_G0 at ID=0 is below conduction threshold) ----
    cutoff_limit = (dev.vp_v or 0.0) if uses_shockley(dev) else (dev.vt_v or 0.0)
    if relation.v_g0_v <= cutoff_limit + EPS:
        vg = relation.v_g0_v
        vd = p["vdd"]
        vds = p["vdd"]
        check_name = "VP" if uses_shockley(dev) else "VT"
        return finish(
            STATUS_CUTOFF,
            f"CUTOFF: ที่ ID=0 ได้ VGS = {format_value(vg, 'V')} <= {check_name} "
            f"= {format_value(cutoff_limit, 'V')} จึงไม่นำกระแส (IDQ = 0)",
            idq_a=0.0, vgsq_v=vg, vdsq_v=vds, vg_v=vg, vs_v=0.0, vd_v=vd,
            region_check=f"Cutoff (ID = 0, VDS = {format_value(vds, 'V')})",
            q_transfer=(vg, 0.0),
            q_load=(vds, 0.0),
        )

    # ---- Case 3: root exists but fails operating region ----
    if region_fail:
        return finish(
            STATUS_WARNING,
            "WARNING / Model not applicable: หารากได้แต่ไม่ผ่าน Operating Region "
            "จึงไม่ยืนยัน Q-point ด้วยแบบจำลองนี้",
            region_check="[FAIL] " + "; ".join(region_fail),
            diagnostic="; ".join(region_fail),
        )

    # ---- Case 4: JFET gate forward bias or no physical root ----
    if case.device == "JFET" and relation.v_g0_v > EPS:
        reason = (
            f"VG/VGG = {format_value(relation.v_g0_v, 'V')} > 0 ทำให้ JFET Gate–Channel "
            "ไม่เป็น Reverse-biased (VGS <= 0) จึงใช้ Shockley ไม่ได้"
        )
    else:
        reason = "ไม่มี Physical Root ที่สอดคล้องกับแบบจำลองและวงจร"
        if range_fail:
            reason += ": " + "; ".join(range_fail)

    return finish(
        STATUS_WARNING,
        f"WARNING / Model not applicable: {reason}",
        region_check="[NOT VERIFIED] " + reason,
        diagnostic=reason,
    )
