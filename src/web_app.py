"""Flask Web UI for Lab 06: FET Bias & Q-Point Analyzer.

Uses the same qpoint.solve_qpoint() engine as the CLI so numbers, equations,
status, graphs and schematic always come from one input set (ER-01/ER-03).
"""

from __future__ import annotations

from flask import Flask, render_template, request

from bias_circuits import (
    BIAS_LABELS,
    CASES,
    INPUT_SPECS,
    parse_parameters,
    required_fields,
)
from fet_devices import DEVICE_LABELS
from jfet_model import InputError, format_value
from plotting import render_all_graphs
from qpoint import STATUS_CUTOFF, STATUS_VALID, QPointResult, solve_qpoint
from schematic import render_schematic_svg

app = Flask(__name__)

BIAS_TO_CASE = {(c.device, c.bias): cid for cid, c in CASES.items()}
DEVICE_BIASES = {
    dev: list(dict.fromkeys(c.bias for c in CASES.values() if c.device == dev))
    for dev in DEVICE_LABELS
}

# Interactive sensitivity control per case: (field, min, max, step, unit)
SENSITIVITY: dict[str, tuple[str, float, float, float, str]] = {
    "EE01": ("vg", -4.0, 0.0, 0.25, "V"),
    "EE02": ("rs", 0.1, 2.0, 0.1, "kOhm"),
    "EE03": ("rs", 0.1, 2.0, 0.1, "kOhm"),
    "EE04": ("vg", -4.0, 3.0, 0.25, "V"),
    "EE05": ("rs", 0.05, 1.0, 0.05, "kOhm"),
    "EE06": ("rs", 0.05, 1.0, 0.05, "kOhm"),
    "EE07": ("vg", 0.0, 6.0, 0.25, "V"),
    "EE08": ("rs", 0.05, 1.5, 0.05, "kOhm"),
    "EE09": ("rd", 0.5, 4.0, 0.25, "kOhm"),
}

UNIT_HINTS = {
    "vdd": "V", "vg": "V", "vp": "V (ลบ)", "vt": "V (บวก)",
    "rd": "ohm / kOhm", "rs": "ohm / kOhm", "rg": "ohm / kOhm",
    "r1": "ohm / kOhm", "r2": "ohm / kOhm",
    "idss": "mA / A", "k": "mA/V2",
}


def _display_param(key: str, value_si: float) -> str:
    if key == "idss":
        return format_value(value_si, "mA")
    if key in ("rd", "rs", "rg", "r1", "r2"):
        return format_value(value_si, "kOhm")
    if key == "k":
        return format_value(value_si, "mA/V2")
    return format_value(value_si, "V")


def _resolve_case(form) -> tuple[str, dict[str, str]]:
    preset = form.get("preset", "").strip()
    if preset in CASES:
        return preset, dict(CASES[preset].defaults)

    dev = form.get("device", "").strip()
    bias = form.get("bias", "").strip()
    case_id = BIAS_TO_CASE.get((dev, bias))
    if case_id is None:
        candidate = form.get("case", "").strip()
        case_id = candidate if candidate in CASES else "EE02"

    raw = dict(CASES[case_id].defaults)
    for key in INPUT_SPECS:
        val = form.get(key, "").strip()
        if val:
            raw[key] = val
    return case_id, raw


def _format_result(result: QPointResult, case_id: str, raw: dict[str, str]) -> dict:
    case = CASES[case_id]
    sens_field, sens_min, sens_max, sens_step, sens_unit = SENSITIVITY[case_id]
    sens_label, _ = INPUT_SPECS[sens_field]
    sens_value = result.parameters.get(sens_field, sens_min)
    if sens_unit == "kOhm":
        sens_value /= 1000.0

    fields = []
    req = required_fields(case)
    for key, (label, _) in INPUT_SPECS.items():
        fields.append({
            "key": key,
            "label": label,
            "value": raw.get(key, case.defaults.get(key, "")),
            "hint": UNIT_HINTS[key],
            "required": key in req,
        })

    values = None
    if result.confirmed:
        values = {
            "idq": format_value(result.idq_a, "mA"),
            "vgsq": format_value(result.vgsq_v, "V"),
            "vdsq": format_value(result.vdsq_v, "V"),
            "vg": format_value(result.vg_v, "V"),
            "vs": format_value(result.vs_v, "V"),
            "vd": format_value(result.vd_v, "V"),
        }

    return {
        "case_id": case_id,
        "case": case,
        "device": case.device,
        "bias": case.bias,
        "device_label": DEVICE_LABELS[case.device],
        "bias_label": BIAS_LABELS[case.bias],
        "status": result.status,
        "status_class": (
            "ok" if result.status == STATUS_VALID
            else ("cutoff" if result.status == STATUS_CUTOFF else "warn")
        ),
        "confirmed": result.confirmed,
        "message": result.message,
        "region_check": result.region_check,
        "diagnostic": result.diagnostic,
        "device_equation": result.device_equation,
        "bias_equation": result.bias_equation,
        "substitution": result.substitution,
        "quadratic_text": result.quadratic_text,
        "roots_text": result.roots_text,
        "values": values,
        "input_summary": ", ".join(
            f"{INPUT_SPECS[k][0]} = {_display_param(k, result.parameters[k])}"
            for k in req
        ),
        "fields": fields,
        "graphs": render_all_graphs(result),
        "schematic_svg": render_schematic_svg(result, case),
        "sensitivity": {
            "field": sens_field,
            "label": sens_label,
            "min": sens_min,
            "max": sens_max,
            "step": sens_step,
            "unit": sens_unit,
            "value_display": sens_value,
        },
    }


@app.route("/", methods=["GET", "POST"])
def index():
    case_id, raw = (None, None)
    if request.method == "POST":
        case_id, raw = _resolve_case(request.form)

    if case_id is None:
        # GET: defaults for EE02 (JFET Self-Bias)
        case_id = "EE02"
        raw = dict(CASES[case_id].defaults)

    try:
        result = solve_qpoint(case_id, raw)
        context = _format_result(result, case_id, raw)
        context["error"] = None
    except InputError as exc:
        context = {
            "case_id": case_id,
            "case": CASES[case_id],
            "device": CASES[case_id].device,
            "bias": CASES[case_id].bias,
            "device_label": DEVICE_LABELS[CASES[case_id].device],
            "bias_label": BIAS_LABELS[CASES[case_id].bias],
            "error": str(exc),
            "fields": [
                {
                    "key": key,
                    "label": label,
                    "value": raw.get(key, CASES[case_id].defaults.get(key, "")),
                    "hint": UNIT_HINTS[key],
                    "required": key in required_fields(CASES[case_id]),
                }
                for key, (label, _) in INPUT_SPECS.items()
            ],
            "sensitivity": None,
            "values": None,
        }

    context["cases"] = [
        {"id": cid, "device": c.device, "bias": c.bias, "note": c.note}
        for cid, c in CASES.items()
    ]
    context["device_options"] = list(DEVICE_LABELS)
    context["device_labels"] = DEVICE_LABELS
    context["bias_options"] = {}
    for dev, biases in DEVICE_BIASES.items():
        context["bias_options"][dev] = [
            {"value": b, "label": BIAS_LABELS[b], "case": BIAS_TO_CASE[(dev, b)]}
            for b in biases
        ]
    return render_template("index.html", **context)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
