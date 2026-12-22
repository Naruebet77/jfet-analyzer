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


def _max_y(result: QPointResult) -> float:
    candidates = [v for _, v in result.transfer_series]
    candidates += [v for _, v in result.bias_series]
    if result.q_transfer:
        candidates.append(result.q_transfer[1])
    return max(candidates + [result.id_axis_max_a, 1e-4]) * 1.12


def render_transfer_bias_png(result: QPointResult) -> str:
    fig, ax = plt.subplots(figsize=(7.2, 4.6))

    if result.transfer_series:
        xs = [v * 1.0 for v, _ in result.transfer_series]
        ys = [i * 1000 for _, i in result.transfer_series]
        ax.plot(xs, ys, color=_COLOR_TRANSFER, linewidth=2.4, label="Device Transfer")
    if result.bias_series:
        xs = [v for v, _ in result.bias_series]
        ys = [i * 1000 for _, i in result.bias_series]
        ax.plot(xs, ys, color=_COLOR_BIAS, linewidth=2.4, label="Circuit Bias Line")

    y_max = _max_y(result) * 1000
    ax.set_ylim(0, y_max)
    if result.transfer_series:
        x_min = min(v for v, _ in result.transfer_series)
        x_max = max(v for v, _ in result.transfer_series)
    else:
        x_min, x_max = -4.0, 4.0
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
