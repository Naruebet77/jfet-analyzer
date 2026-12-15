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
