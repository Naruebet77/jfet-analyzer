"""Engineering graph rendering for Lab 06 (matplotlib Agg → base64 PNG).

Two separate coordinate systems, per ER-04:
  A) Transfer Characteristic × Bias Line on VGS–ID axes → Q = (VGSQ, IDQ)
  B) DC Drain Load Line on VDS–ID axes → Q = (VDSQ, IDQ)
"""

from __future__ import annotations

import base64
import io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# Thai-capable font on Windows (falls back cleanly elsewhere)
plt.rcParams["font.sans-serif"] = ["Tahoma", "Leelawadee UI", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

from qpoint import QPointResult

_COLOR_TRANSFER = "#077d87"
_COLOR_BIAS = "#bd7332"
_COLOR_LOAD = "#4a6c9f"
_COLOR_Q = "#103658"
_COLOR_GUIDE = "#8095a2"


def _to_base64(fig) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=140, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("ascii")


def _compute_transfer_axes(result: QPointResult) -> tuple[float, float, float]:
    """Choose readable (x_min, x_max, y_max_ma) covering curves, bias line, and Q."""
    xs = [v for v, _ in result.transfer_series]
    if xs:
        x_min, x_max = min(xs), max(xs)
    else:
        x_min, x_max = -4.0, 4.0

    # Ensure cutoff/warning Q-point or vertical bias line V_G0 stays inside the plot.
    if result.r_eq_ohm <= 1e-9:
        x_min = min(x_min, result.v_g0_v - 0.5)
        x_max = max(x_max, result.v_g0_v + 0.5)
    elif result.q_transfer:
        x_min = min(x_min, result.q_transfer[0] - 0.5)
        x_max = max(x_max, result.q_transfer[0] + 0.5)

    # Also keep the x-intercept of sloped bias line visible if near the curve.
    if result.r_eq_ohm > 1e-9 and result.bias == "Drain-to-Gate Feedback":
        x_max = max(x_max, result.v_g0_v + 0.5)

    if x_max <= x_min:
        x_max = x_min + 1.0

    vdd = result.parameters.get("vdd", 0.0)
    r_total = result.parameters.get("rd", 0.0) + result.parameters.get("rs", 0.0)
    id_supply_max_a = vdd / r_total if r_total > 0 else 0.0

    # Prevent huge square-law tails (e.g., EE09 at VGS = 13 V -> 121 mA) from
    # squashing the Q-point and bias line flat against the bottom axis.
    idss_a = result.parameters.get("idss")
    if idss_a is not None:
        base_y_a = max(id_supply_max_a, idss_a)
        if result.q_transfer:
            base_y_a = max(base_y_a, result.q_transfer[1] * 1.25)
        y_max_a = max(base_y_a * 1.15, 1e-4)
    else:
        # e-MOSFET: anchor Y-axis to supply limit and Q-point (or fixed-bias ID)
        candidates = [id_supply_max_a * 1.25]
        if result.q_transfer:
            candidates.append(result.q_transfer[1] * 1.8)
        if result.r_eq_ohm <= 1e-9 and result.bias_series:
            # Fixed bias: vertical line meets curve inside viewport
            vt = result.parameters.get("vt", 0.0)
            k = result.parameters.get("k", 0.0)
            if result.v_g0_v > vt:
                candidates.append(k * (result.v_g0_v - vt) ** 2 * 1.35)
        y_max_a = max(candidates + [1e-3])

    return x_min, x_max, y_max_a * 1000.0


def render_transfer_bias_png(result: QPointResult) -> str:
    fig, ax = plt.subplots(figsize=(7.2, 4.6))

    x_min, x_max, y_max = _compute_transfer_axes(result)

    if result.transfer_series:
        xs = [v for v, _ in result.transfer_series]
        ys = [i * 1000 for _, i in result.transfer_series]
        ax.plot(xs, ys, color=_COLOR_TRANSFER, linewidth=2.4, label="Device Transfer")

    # Draw bias line directly across the visible viewport so it never clips.
    if result.r_eq_ohm <= 1e-9:
        ax.plot([result.v_g0_v, result.v_g0_v], [0, y_max], color=_COLOR_BIAS, linewidth=2.4, label="Circuit Bias Line")
    else:
        line_xs = [x_min, x_max]
        line_ys = [((result.v_g0_v - x) / result.r_eq_ohm) * 1000.0 for x in line_xs]
        ax.plot(line_xs, line_ys, color=_COLOR_BIAS, linewidth=2.4, label="Circuit Bias Line")

    ax.set_ylim(0, y_max)
    ax.set_xlim(x_min, x_max)

    title = f"{result.case_id} · {result.device} · {result.bias}"
    ax.set_title(f"A · Transfer Curve × Bias Line\n{title}", fontsize=11)
    ax.set_xlabel("VGS (V)")
    ax.set_ylabel("ID (mA)")
    ax.grid(True, alpha=0.3)

    if result.q_transfer and result.confirmed:
        vgs, id_a = result.q_transfer
        id_ma = id_a * 1000
        ax.plot([vgs, vgs], [0, id_ma], color=_COLOR_GUIDE, linestyle="--", linewidth=1.2)
        ax.plot([x_min, vgs], [id_ma, id_ma], color=_COLOR_GUIDE, linestyle="--", linewidth=1.2)
        ax.scatter([vgs], [id_ma], s=70, color=_COLOR_Q, edgecolor="white", linewidth=1.6, zorder=5)
        ax.annotate(
            f"Q ({vgs:.3g} V, {id_ma:.3g} mA)",
            (vgs, id_ma),
            xytext=(10, 12),
            textcoords="offset points",
            fontsize=9.5,
            fontweight="bold",
            color=_COLOR_Q,
        )
    elif not result.confirmed:
        ax.text(
            0.02, 0.05, "WARNING: Q-point ไม่ได้รับการยืนยัน (ดู Operating Status)",
            transform=ax.transAxes, fontsize=9, color="#b42318",
            bbox=dict(boxstyle="round,pad=0.35", facecolor="#fdeceb", edgecolor="#f7c9c5"),
        )

    ax.legend(loc="upper left", fontsize=8.5, framealpha=0.9)
    fig.tight_layout()
    return _to_base64(fig)


def render_load_line_png(result: QPointResult) -> str:
    fig, ax = plt.subplots(figsize=(7.2, 4.6))

    vdd = result.parameters["vdd"]
    r_total = result.parameters["rd"] + result.parameters["rs"]
    id_max_ma = (vdd / r_total) * 1000 if r_total > 0 else 0.0

    if result.load_series:
        xs = [v for v, _ in result.load_series]
        ys = [i * 1000 for _, i in result.load_series]
        ax.plot(xs, ys, color=_COLOR_LOAD, linewidth=2.6, label="DC Drain Load Line")

    ax.set_xlim(0, max(vdd * 1.05, 1.0))
    ax.set_ylim(0, max(id_max_ma * 1.12, 1e-3))
    ax.set_title(f"B · DC Drain Load Line + Q\n{result.case_id} · VDS = {vdd:.3g} − ID·({r_total/1000:.3g} kΩ)", fontsize=11)
    ax.set_xlabel("VDS (V)")
    ax.set_ylabel("ID (mA)")
    ax.grid(True, alpha=0.3)

    if result.q_load and result.confirmed:
        vds, id_a = result.q_load
        id_ma = id_a * 1000
        ax.plot([vds, vds], [0, id_ma], color=_COLOR_GUIDE, linestyle="--", linewidth=1.2)
        ax.plot([0, vds], [id_ma, id_ma], color=_COLOR_GUIDE, linestyle="--", linewidth=1.2)
        ax.scatter([vds], [id_ma], s=70, color=_COLOR_Q, edgecolor="white", linewidth=1.6, zorder=5)
        ax.annotate(
            f"Q ({vds:.3g} V, {id_ma:.3g} mA)",
            (vds, id_ma),
            xytext=(10, 12),
            textcoords="offset points",
            fontsize=9.5,
            fontweight="bold",
            color=_COLOR_Q,
        )
    elif not result.confirmed:
        ax.text(
            0.02, 0.05, "WARNING: Q-point ไม่ได้รับการยืนยัน (ดู Operating Status)",
            transform=ax.transAxes, fontsize=9, color="#b42318",
            bbox=dict(boxstyle="round,pad=0.35", facecolor="#fdeceb", edgecolor="#f7c9c5"),
        )

    ax.legend(loc="upper right", fontsize=8.5, framealpha=0.9)
    fig.tight_layout()
    return _to_base64(fig)


def render_all_graphs(result: QPointResult) -> dict[str, str]:
    return {
        "transfer_png": render_transfer_bias_png(result),
        "load_png": render_load_line_png(result),
    }
