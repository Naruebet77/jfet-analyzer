"""Bias relations, Lab 06 case catalog (EE01-EE09), and parameter parsing."""

from __future__ import annotations

from dataclasses import dataclass, field

from fet_devices import DEVICE_D_MOSFET, DEVICE_E_MOSFET, DEVICE_JFET
from jfet_model import InputError, format_value, parse_value_with_unit

BIAS_FIXED = "Fixed Bias"
BIAS_SELF = "Self-Bias"
BIAS_DIVIDER = "Voltage-Divider Bias"
BIAS_FEEDBACK = "Drain-to-Gate Feedback"

BIAS_LABELS = {
    BIAS_FIXED: "Fixed Bias",
    BIAS_SELF: "Self-Bias",
    BIAS_DIVIDER: "Voltage-Divider Bias",
    BIAS_FEEDBACK: "Drain-to-Gate Feedback (RG)",
}

# field key -> (display label, allowed units)
INPUT_SPECS: dict[str, tuple[str, set[str]]] = {
    "vdd": ("VDD", {"V"}),
    "vg": ("VG / VGG", {"V"}),
    "rd": ("RD", {"ohm", "kOhm"}),
    "rs": ("RS", {"ohm", "kOhm"}),
    "rg": ("RG", {"ohm", "kOhm"}),
    "r1": ("R1", {"ohm", "kOhm"}),
    "r2": ("R2", {"ohm", "kOhm"}),
    "idss": ("IDSS", {"A", "mA"}),
    "vp": ("VP = VGS(off) < 0", {"V"}),
    "vt": ("VT > 0", {"V"}),
    "k": ("K", {"mA/V2", "A/V2"}),
}

DEVICE_INPUT_FIELDS = {
    DEVICE_JFET: ["idss", "vp"],
    DEVICE_D_MOSFET: ["idss", "vp"],
    DEVICE_E_MOSFET: ["vt", "k"],
}

BIAS_INPUT_FIELDS = {
    BIAS_FIXED: ["vdd", "rd", "rs", "vg"],
    BIAS_SELF: ["vdd", "rd", "rs"],
    BIAS_DIVIDER: ["vdd", "rd", "rs", "r1", "r2"],
    BIAS_FEEDBACK: ["vdd", "rd", "rs", "rg"],
}

COMMON_INPUT_FIELDS = ["vdd", "rd", "rs"]


@dataclass(frozen=True)
class CaseSpec:
    case_id: str
    device: str
    bias: str
    defaults: dict[str, str] = field(default_factory=dict)
    student_choice: bool = False
    note: str = ""


CASES: dict[str, CaseSpec] = {
    "EE01": CaseSpec(
        "EE01", DEVICE_JFET, BIAS_FIXED,
        {"vdd": "15V", "rd": "2kOhm", "rs": "0kOhm", "vg": "-2V",
         "idss": "8mA", "vp": "-4V"},
        student_choice=True,
        note="VGG = -2V ถูกเลือกให้ VGS อยู่ในช่วง VP..0 และผ่าน saturation",
    ),
    "EE02": CaseSpec(
        "EE02", DEVICE_JFET, BIAS_SELF,
        {"vdd": "15V", "rd": "2kOhm", "rs": "1kOhm",
         "idss": "8mA", "vp": "-4V"},
        note="Common reference input (ตาราง Lab 06)",
    ),
    "EE03": CaseSpec(
        "EE03", DEVICE_JFET, BIAS_DIVIDER,
        {"vdd": "15V", "rd": "1kOhm", "rs": "1kOhm", "r1": "400kOhm", "r2": "100kOhm",
         "idss": "8mA", "vp": "-4V"},
        note="Common reference input; VG จาก Divider ไม่เท่ากับ VGSQ",
    ),
    "EE04": CaseSpec(
        "EE04", DEVICE_D_MOSFET, BIAS_FIXED,
        {"vdd": "15V", "rd": "0.5kOhm", "rs": "0kOhm", "vg": "1V",
         "idss": "8mA", "vp": "-4V"},
        note="Common reference input; d-MOSFET ทำงานที่ VGS > 0 ได้",
    ),
    "EE05": CaseSpec(
        "EE05", DEVICE_D_MOSFET, BIAS_SELF,
        {"vdd": "15V", "rd": "0.5kOhm", "rs": "0.2kOhm",
         "idss": "8mA", "vp": "-4V"},
        student_choice=True,
        note="RS=0.2kOhm ถูกเลือกให้ Bias Line ตัด Shockley ในช่วงฟิสิกส์",
    ),
    "EE06": CaseSpec(
        "EE06", DEVICE_D_MOSFET, BIAS_DIVIDER,
        {"vdd": "15V", "rd": "0.5kOhm", "rs": "0.2kOhm", "r1": "400kOhm", "r2": "100kOhm",
         "idss": "8mA", "vp": "-4V"},
        note="Common reference input; VG=3V ร่วมกับ RS กำหนด VGS",
    ),
    "EE07": CaseSpec(
        "EE07", DEVICE_E_MOSFET, BIAS_FIXED,
        {"vdd": "15V", "rd": "2kOhm", "rs": "0kOhm", "vg": "4V",
         "vt": "2V", "k": "1mA/V2"},
        note="Common reference input; ลด VG ต่ำกว่า VT จะเป็น Cutoff",
    ),
    "EE08": CaseSpec(
        "EE08", DEVICE_E_MOSFET, BIAS_DIVIDER,
        {"vdd": "15V", "rd": "2kOhm", "rs": "0.5kOhm", "r1": "200kOhm", "r2": "100kOhm",
         "vt": "2V", "k": "0.5mA/V2"},
        note="Common reference input; VG=5V, RS=0.5kOhm",
    ),
    "EE09": CaseSpec(
        "EE09", DEVICE_E_MOSFET, BIAS_FEEDBACK,
        {"vdd": "12V", "rd": "2kOhm", "rs": "0kOhm", "rg": "100kOhm",
         "vt": "2V", "k": "1mA/V2"},
        note="Common reference input; IG≈0 → RG ไม่ส่งผลต่อ DC Q-point",
    ),
}


@dataclass(frozen=True)
class BiasRelation:
    """VGS = V_G0 - ID * R_eq, with ID in A and resistances in ohm."""

    v_g0_v: float
    r_eq_ohm: float
    equation_text: str
    substitution_text: str


def required_fields(case: CaseSpec) -> list[str]:
    fields = COMMON_INPUT_FIELDS + BIAS_INPUT_FIELDS[case.bias] + DEVICE_INPUT_FIELDS[case.device]
    # Avoid duplicate vdd/rd/rs
    return list(dict.fromkeys(fields))


def parse_parameters(case: CaseSpec, overrides: dict[str, str] | None = None) -> dict[str, float]:
    """Merge case defaults with user overrides and parse every value to SI units."""
    raw = dict(case.defaults)
    if overrides:
        for key, text in overrides.items():
            if text is None or not str(text).strip():
                continue
            raw[key] = str(text).strip()

    parsed: dict[str, float] = {}
    for key in required_fields(case):
        label, allowed = INPUT_SPECS[key]
        if key not in raw:
            raise InputError(f"ERROR: missing required parameter '{label}' for {case.case_id}")
        parsed[key] = parse_value_with_unit(raw[key], label, allowed)

    # Physical ranges
    if parsed["vdd"] <= 0:
        raise InputError("ERROR: VDD must be > 0")
    if parsed["rd"] < 0:
        raise InputError("ERROR: RD must be >= 0")
    if parsed["rs"] < 0:
        raise InputError("ERROR: RS must be >= 0")
    if "rg" in parsed and parsed["rg"] <= 0:
        raise InputError("ERROR: RG must be > 0")
    if "r1" in parsed and parsed["r1"] <= 0:
        raise InputError("ERROR: R1 must be > 0")
    if "r2" in parsed and parsed["r2"] <= 0:
        raise InputError("ERROR: R2 must be > 0")
    if "idss" in parsed and parsed["idss"] <= 0:
        raise InputError("ERROR: IDSS must be > 0")
    if "vp" in parsed and parsed["vp"] >= 0:
        raise InputError("ERROR: VP must be < 0 for N-channel JFET / d-MOSFET")
    if "vt" in parsed and parsed["vt"] <= 0:
        raise InputError("ERROR: VT must be > 0 for N-channel e-MOSFET")
    if "k" in parsed and parsed["k"] <= 0:
        raise InputError("ERROR: K must be > 0")

    if case.bias == BIAS_SELF and parsed["rs"] <= 0:
        raise InputError("ERROR: Self-Bias requires RS > 0")
    if case.bias == BIAS_DIVIDER and (parsed["r1"] <= 0 or parsed["r2"] <= 0):
        raise InputError("ERROR: Voltage-Divider Bias requires R1 > 0 and R2 > 0")
    if case.bias == BIAS_FEEDBACK and parsed["rd"] + parsed["rs"] <= 0:
        raise InputError("ERROR: Drain-to-Gate Feedback requires RD + RS > 0")

    return parsed


def compute_bias_relation(case: CaseSpec, p: dict[str, float]) -> BiasRelation:
    """Build the linear bias relation VGS = V_G0 - ID * R_eq for the selected circuit."""
    rs = p["rs"]
    vdd = p["vdd"]
    if case.bias == BIAS_FIXED:
        v_g0 = p["vg"]
        return BiasRelation(
            v_g0, rs,
            "VGS = VG − ID·RS",
            f"VG = {format_value(v_g0, 'V')}, RS = {format_value(rs, 'kOhm')}",
        )
    if case.bias == BIAS_SELF:
        return BiasRelation(
            0.0, rs,
            "VGS = −ID·RS  (VG ≈ 0)",
            f"VG ≈ 0 V, RS = {format_value(rs, 'kOhm')}",
        )
    if case.bias == BIAS_DIVIDER:
        v_g0 = vdd * p["r2"] / (p["r1"] + p["r2"])
        return BiasRelation(
            v_g0, rs,
            "VG = VDD·R2/(R1+R2),  VGS = VG − ID·RS",
            f"VG = {format_value(vdd, 'V')}·{format_value(p['r2'], 'kOhm')}/"
            f"({format_value(p['r1'], 'kOhm')}+{format_value(p['r2'], 'kOhm')})"
            f" = {format_value(v_g0, 'V')}, RS = {format_value(rs, 'kOhm')}",
        )
    if case.bias == BIAS_FEEDBACK:
        r_eq = p["rd"] + rs
        return BiasRelation(
            vdd, r_eq,
            "VG ≈ VD = VDD − ID·RD,  VGS = VDD − ID·(RD+RS)  (IG ≈ 0)",
            f"VDD = {format_value(vdd, 'V')}, RD+RS = {format_value(r_eq, 'kOhm')}, "
            f"RG = {format_value(p['rg'], 'kOhm')} (ไม่ส่งผลต่อ DC เมื่อ IG≈0)",
        )
    raise InputError(f"ERROR: unknown bias method '{case.bias}'")


def bias_line_points(
    relation: BiasRelation, vgs_min_v: float, vgs_max_v: float, id_max_a: float, n: int = 120
) -> list[tuple[float, float]]:
    """Sample (VGS_V, ID_A) of the bias line, clipped to [0, id_max_a]."""
    if relation.r_eq_ohm <= 0:
        # Vertical line VGS = V_G0
        return [(relation.v_g0_v, 0.0), (relation.v_g0_v, id_max_a)]
    points: list[tuple[float, float]] = []
    for i in range(n):
        vgs = vgs_min_v + (vgs_max_v - vgs_min_v) * i / (n - 1)
        id_a = (relation.v_g0_v - vgs) / relation.r_eq_ohm
        if -1e-12 <= id_a <= id_max_a:
            points.append((vgs, max(0.0, id_a)))
    return points


def load_line_points(vdd_v: float, r_total_ohm: float, n: int = 100) -> list[tuple[float, float]]:
    """Sample (VDS_V, ID_A) of the DC drain load line."""
    if r_total_ohm <= 0:
        return [(0.0, 0.0), (vdd_v, 0.0)]
    id_max_a = vdd_v / r_total_ohm
    return [(vdd_v * i / (n - 1), id_max_a * (1 - i / (n - 1))) for i in range(n)]
