"""CLI entry point for N-channel JFET Transfer & Self-Bias Analyzer.

Examples:
  py src/main.py transfer --idss 8mA --vp -4V --vgs-min -4V --vgs-max 0V --step 0.5V
  py src/main.py self-bias --idss 8mA --vp -4V --vdd 15V --rd 2kOhm --rs 1kOhm
  py src/main.py demo
"""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from jfet_model import (
    InputError,
    calc_transfer_curve,
    format_value,
    parse_value_with_unit,
    shockley_id,
    validate_jfet_params,
)
from self_bias import solve_self_bias
from bias_circuits import BIAS_LABELS, CASES, INPUT_SPECS, required_fields
from fet_devices import DEVICE_LABELS
from qpoint import STATUS_VALID, solve_qpoint


def _parse_arg_value(text: str, name: str, allowed_units: set[str]) -> float:
    return parse_value_with_unit(text, name, allowed_units)


def print_transfer_table(curve: list[dict[str, float]]) -> None:
    print("\nTransfer Characteristic (N-channel JFET, Shockley model)")
    print(f"{'VGS (V)':>12} {'ID (mA)':>12}")
    print("-" * 26)
    for point in curve:
        print(f"{point['vgs_v']:>12.6g} {point['id_a'] * 1000:>12.6g}")


def plot_transfer_curve(curve: list[dict[str, float]], idss_a: float, vp_v: float) -> None:
    try:
        import matplotlib.pyplot as plt
    except ModuleNotFoundError as exc:
        raise InputError(
            "ERROR: ไม่พบ matplotlib สำหรับพล็อตกราฟ กรุณาติดตั้งด้วยคำสั่ง: py -m pip install matplotlib"
        ) from exc

    vgs_vals = [p["vgs_v"] for p in curve]
    id_ma_vals = [p["id_a"] * 1000 for p in curve]

    plt.figure("JFET Transfer Curve")
    plt.plot(vgs_vals, id_ma_vals, marker="o", linewidth=1.5)
    plt.title("N-channel JFET Transfer Characteristic (Shockley)")
    plt.xlabel("VGS (V)")
    plt.ylabel("ID (mA)")
    plt.grid(True, alpha=0.3)
    plt.xlim(min(vgs_vals + [vp_v]), max(vgs_vals + [0.0]))
    plt.ylim(bottom=0)
    plt.text(
        0.02,
        0.95,
        f"IDSS={idss_a * 1000:.6g} mA, VP={vp_v:.6g} V",
        transform=plt.gca().transAxes,
        va="top",
    )
    plt.tight_layout()
    plt.show()


def run_transfer(args: argparse.Namespace) -> int:
    idss_a = _parse_arg_value(args.idss, "IDSS", {"A", "mA"})
    vp_v = _parse_arg_value(args.vp, "VP", {"V"})
    vgs_min_v = _parse_arg_value(args.vgs_min, "VGS_min", {"V"})
    vgs_max_v = _parse_arg_value(args.vgs_max, "VGS_max", {"V"})
    step_v = _parse_arg_value(args.step, "step", {"V"})

    curve = calc_transfer_curve(idss_a, vp_v, vgs_min_v, vgs_max_v, step_v)

    print("Input (Transfer):")
    print(f"  IDSS = {format_value(idss_a, 'mA')}")
    print(f"  VP   = {format_value(vp_v, 'V')}")
    print(f"  VGS range = {format_value(vgs_min_v, 'V')} to {format_value(vgs_max_v, 'V')} step {format_value(step_v, 'V')}")
    print_transfer_table(curve)

    # Quick sanity info useful for J1-J3 checks
    for check_vgs in (0.0, vp_v, -2.0):
        if vgs_min_v <= check_vgs <= vgs_max_v:
            pass
    if args.no_plot:
        print("\nPlot: skipped (--no-plot)")
    else:
        plot_transfer_curve(curve, idss_a, vp_v)
    return 0


def run_self_bias(args: argparse.Namespace) -> int:
    idss_a = _parse_arg_value(args.idss, "IDSS", {"A", "mA"})
    vp_v = _parse_arg_value(args.vp, "VP", {"V"})
    vdd_v = _parse_arg_value(args.vdd, "VDD", {"V"})
    rd_ohm = _parse_arg_value(args.rd, "RD", {"ohm", "kOhm"})
    rs_ohm = _parse_arg_value(args.rs, "RS", {"ohm", "kOhm"})

    result = solve_self_bias(vdd_v, rd_ohm, rs_ohm, idss_a, vp_v)

    print("Input (Self-Bias):")
    print(f"  VDD  = {format_value(vdd_v, 'V')}")
    print(f"  RD   = {format_value(rd_ohm, 'kOhm')}")
    print(f"  RS   = {format_value(rs_ohm, 'kOhm')}")
    print(f"  IDSS = {format_value(idss_a, 'mA')}")
    print(f"  VP   = {format_value(vp_v, 'V')}")

    print("\nSelf-Bias Result:")
    print(f"  Status = {result.status}")
    if result.status == "Valid":
        print(f"  IDQ    = {format_value(result.idq_a, 'mA')}")
        print(f"  VGSQ   = {format_value(result.vgsq_v, 'V')}")
        print(f"  VDSQ   = {format_value(result.vdsq_v, 'V')}")
        print(f"  Check  = VDS >= VGS - VP ? {format_value(result.vdsq_v, 'V')} >= {format_value(result.vgsq_v - vp_v, 'V')}")
    else:
        # Show computed values if available for debugging, but clearly marked as warning.
        if result.idq_a == result.idq_a:  # not NaN
            print(f"  IDQ (computed)  = {format_value(result.idq_a, 'mA')}")
            print(f"  VGSQ (computed) = {format_value(result.vgsq_v, 'V')}")
            print(f"  VDSQ (computed) = {format_value(result.vdsq_v, 'V')}")
    print(f"  {result.message}")
    return 0


def run_demo(_: argparse.Namespace) -> int:
    # J1-J3 quick transfer points (no plot by default in demo text output)
    idss_a = 0.008
    vp_v = -4.0
    print("Demo (manual-check friendly cases)")
    print("Case J1: IDSS=8mA, VP=-4V, VGS=0V")
    print(f"  ID = {format_value(shockley_id(idss_a, vp_v, 0.0), 'mA')}")
    print("Case J2: IDSS=8mA, VP=-4V, VGS=-4V")
    print(f"  ID = {format_value(shockley_id(idss_a, vp_v, -4.0), 'mA')}")
    print("Case J3: IDSS=8mA, VP=-4V, VGS=-2V")
    print(f"  ID = {format_value(shockley_id(idss_a, vp_v, -2.0), 'mA')}")
    print("\nCase J4: VDD=15V, RD=2kOhm, RS=1kOhm, IDSS=8mA, VP=-4V")
    r4 = solve_self_bias(15.0, 2000.0, 1000.0, idss_a, vp_v)
    print(f"  {r4.message}")
    if r4.idq_a == r4.idq_a:
        print(f"  IDQ={format_value(r4.idq_a,'mA')}, VGSQ={format_value(r4.vgsq_v,'V')}, VDSQ={format_value(r4.vdsq_v,'V')}")
    print("\nCase J5: VDD=6V, RD=2kOhm, RS=1kOhm, IDSS=8mA, VP=-4V")
    r5 = solve_self_bias(6.0, 2000.0, 1000.0, idss_a, vp_v)
    print(f"  {r5.message}")
    if r5.idq_a == r5.idq_a:
        print(f"  IDQ={format_value(r5.idq_a,'mA')}, VGSQ={format_value(r5.vgsq_v,'V')}, VDSQ={format_value(r5.vdsq_v,'V')}")
    return 0


def run_analyze(args: argparse.Namespace) -> int:
    overrides = {
        key: getattr(args, key)
        for key in INPUT_SPECS
        if getattr(args, key, None) is not None
    }
    result = solve_qpoint(args.case, overrides)
    case = CASES[args.case]

    print(f"Lab 06 · {result.case_id} — {DEVICE_LABELS[result.device]} · {BIAS_LABELS[result.bias]}")
    if case.note:
        print(f"  Note    = {case.note}")
    print("Input (parsed SI → display units):")
    for key in required_fields(case):
        label, _ = INPUT_SPECS[key]
        value = result.parameters[key]
        if key == "idss":
            shown = format_value(value, "mA")
        elif key in ("rd", "rs", "rg", "r1", "r2"):
            shown = format_value(value, "kOhm")
        elif key == "k":
            shown = format_value(value, "mA/V2")
        else:
            shown = format_value(value, "V")
        print(f"  {label:<18} = {shown}")

    print("\nEquations:")
    print(f"  Device  : {result.device_equation}")
    print(f"  Bias    : {result.bias_equation}")
    print(f"  Subst.  : {result.substitution}")
    print(f"  Solve   : {result.quadratic_text}")
    print(f"  Roots   : {result.roots_text}")

    print(f"\nStatus  = {result.status}")
    print(f"  {result.message}")
    print(f"  Region  : {result.region_check}")
    if result.is_valid_conduction or result.status == "CUTOFF":
        print("\nQ-point:")
        print(f"  IDQ  = {format_value(result.idq_a, 'mA')}")
        print(f"  VGSQ = {format_value(result.vgsq_v, 'V')}")
        print(f"  VDSQ = {format_value(result.vdsq_v, 'V')}")
        print(f"  VG   = {format_value(result.vg_v, 'V')}")
        print(f"  VS   = {format_value(result.vs_v, 'V')}")
        print(f"  VD   = {format_value(result.vd_v, 'V')}")
    else:
        print("\nQ-point: NOT CONFIRMED (ไม่แสดงค่าเป็นคำตอบที่ใช้ได้)")
        if result.diagnostic:
            print(f"  Diagnostic: {result.diagnostic}")
    return 0 if result.confirmed else 1


def run_validate_lab6(_: argparse.Namespace) -> int:
    print("Lab 06 Coverage Check · EE01–EE09")
    print(f"{'Case':<6} {'Status':<32} {'IDQ':>12} {'VGSQ':>10} {'VDSQ':>10}  Note")
    print("-" * 100)
    all_ok = True
    for case_id in CASES:
        r = solve_qpoint(case_id)
        if r.confirmed:
            idq, vgsq, vdsq = (
                format_value(r.idq_a, "mA"),
                format_value(r.vgsq_v, "V"),
                format_value(r.vdsq_v, "V"),
            )
        else:
            idq = vgsq = vdsq = "N/A"
            all_ok = False
        print(f"{case_id:<6} {r.status:<32} {idq:>12} {vgsq:>10} {vdsq:>10}  {r.message[:60]}")
    return 0 if all_ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="N-channel JFET Transfer & Self-Bias Analyzer (DC)")
    sub = parser.add_subparsers(dest="command", required=True)

    p_transfer = sub.add_parser("transfer", help="คำนวณและพล็อต Transfer Characteristic")
    p_transfer.add_argument("--idss", required=True, help="เช่น 8mA หรือ 0.008A")
    p_transfer.add_argument("--vp", required=True, help="เช่น -4V (ต้องเป็นค่าลบ)")
    p_transfer.add_argument("--vgs-min", required=True, help="เช่น -4V")
    p_transfer.add_argument("--vgs-max", required=True, help="เช่น 0V")
    p_transfer.add_argument("--step", required=True, help="เช่น 0.5V")
    p_transfer.add_argument("--no-plot", action="store_true", help="คำนวณและแสดงตารางอย่างเดียว")
    p_transfer.set_defaults(func=run_transfer)

    p_bias = sub.add_parser("self-bias", help="คำนวณ Self-Bias Q-point")
    p_bias.add_argument("--idss", required=True, help="เช่น 8mA")
    p_bias.add_argument("--vp", required=True, help="เช่น -4V")
    p_bias.add_argument("--vdd", required=True, help="เช่น 15V")
    p_bias.add_argument("--rd", required=True, help="เช่น 2kOhm")
    p_bias.add_argument("--rs", required=True, help="เช่น 1kOhm")
    p_bias.set_defaults(func=run_self_bias)

    p_demo = sub.add_parser("demo", help="รันเคสตัวอย่าง J1-J5 แบบข้อความ")
    p_demo.set_defaults(func=run_demo)

    p_analyze = sub.add_parser("analyze", help="Lab 06: วิเคราะห์ Q-point ของเคส EE01–EE09")
    p_analyze.add_argument("--case", required=True, choices=sorted(CASES), help="เช่น EE02")
    for key, (label, _) in INPUT_SPECS.items():
        p_analyze.add_argument(f"--{key}", help=f"override {label} แบบค่า+หน่วย")
    p_analyze.set_defaults(func=run_analyze)

    p_validate = sub.add_parser("validate-lab6", help="Lab 06: ตรวจครบ 9 เคส EE01–EE09")
    p_validate.set_defaults(func=run_validate_lab6)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except InputError as e:
        print(str(e))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
