from __future__ import annotations

import io
import base64

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from flask import Flask, render_template, request

from jfet_model import (
    InputError,
    calc_transfer_curve,
    format_value,
    parse_value_with_unit,
)
from self_bias import solve_self_bias

app = Flask(__name__)


def _get(form, key: str, default: str = "") -> str:
    return form.get(key, default).strip()


def _plot_transfer_png(curve: list[dict[str, float]], idss_a: float, vp_v: float) -> str:
    vgs_vals = [p["vgs_v"] for p in curve]
    id_ma_vals = [p["id_a"] * 1000 for p in curve]

    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.plot(vgs_vals, id_ma_vals, marker="o", linewidth=1.5)
    ax.set_title("N-channel JFET Transfer Characteristic (Shockley)")
    ax.set_xlabel("VGS (V)")
    ax.set_ylabel("ID (mA)")
    ax.grid(True, alpha=0.3)
    ax.set_xlim(min(vgs_vals + [vp_v]), max(vgs_vals + [0.0]))
    ax.set_ylim(bottom=0)
    ax.text(0.02, 0.95, f"IDSS={idss_a * 1000:.6g} mA, VP={vp_v:.6g} V",
            transform=ax.transAxes, va="top")
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=140)
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("ascii")


@app.route("/", methods=["GET", "POST"])
def index():
    context = {
        "transfer": None,
        "transfer_error": None,
        "bias": None,
        "bias_error": None,
        "form": {
            "idss": "8mA",
            "vp": "-4V",
            "vgs_min": "-4V",
            "vgs_max": "0V",
            "step": "0.5V",
            "vdd": "15V",
            "rd": "2kOhm",
            "rs": "1kOhm",
        },
    }

    if request.method == "POST":
        action = request.form.get("action")
        for k in context["form"]:
            context["form"][k] = _get(request.form, k, context["form"][k])

        if action == "transfer":
            try:
                idss_a = parse_value_with_unit(context["form"]["idss"], "IDSS", {"A", "mA"})
                vp_v = parse_value_with_unit(context["form"]["vp"], "VP", {"V"})
                vgs_min_v = parse_value_with_unit(context["form"]["vgs_min"], "VGS_min", {"V"})
                vgs_max_v = parse_value_with_unit(context["form"]["vgs_max"], "VGS_max", {"V"})
                step_v = parse_value_with_unit(context["form"]["step"], "step", {"V"})
                curve = calc_transfer_curve(idss_a, vp_v, vgs_min_v, vgs_max_v, step_v)
                context["transfer"] = {
                    "rows": [
                        {"vgs_v": f"{p['vgs_v']:.6g}", "id_ma": f"{p['id_a'] * 1000:.6g}"}
                        for p in curve
                    ],
                    "plot_png": _plot_transfer_png(curve, idss_a, vp_v),
                    "summary": f"IDSS={format_value(idss_a,'mA')}, VP={format_value(vp_v,'V')}, range={format_value(vgs_min_v,'V')} to {format_value(vgs_max_v,'V')} step {format_value(step_v,'V')}",
                }
            except InputError as e:
                context["transfer_error"] = str(e)
            except Exception as e:
                context["transfer_error"] = f"ERROR: {e}"

        elif action == "self_bias":
            try:
                idss_a = parse_value_with_unit(context["form"]["idss"], "IDSS", {"A", "mA"})
                vp_v = parse_value_with_unit(context["form"]["vp"], "VP", {"V"})
                vdd_v = parse_value_with_unit(context["form"]["vdd"], "VDD", {"V"})
                rd_ohm = parse_value_with_unit(context["form"]["rd"], "RD", {"ohm", "kOhm"})
                rs_ohm = parse_value_with_unit(context["form"]["rs"], "RS", {"ohm", "kOhm"})
                result = solve_self_bias(vdd_v, rd_ohm, rs_ohm, idss_a, vp_v)
                context["bias"] = {
                    "status": result.status,
                    "message": result.message,
                    "idq": format_value(result.idq_a, "mA") if result.idq_a == result.idq_a else "N/A",
                    "vgsq": format_value(result.vgsq_v, "V") if result.vgsq_v == result.vgsq_v else "N/A",
                    "vdsq": format_value(result.vdsq_v, "V") if result.vdsq_v == result.vdsq_v else "N/A",
                    "check": (
                        f"VDS >= VGS-VP ? {format_value(result.vdsq_v,'V')} >= {format_value(result.vgsq_v - vp_v,'V')}"
                        if result.vgsq_v == result.vgsq_v else "-"
                    ),
                }
            except InputError as e:
                context["bias_error"] = str(e)
            except Exception as e:
                context["bias_error"] = f"ERROR: {e}"

    return render_template("index.html", **context)


if __name__ == "__main__":
    # Local dev server
    app.run(host="127.0.0.1", port=5000, debug=False)
