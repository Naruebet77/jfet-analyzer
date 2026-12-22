"""Inline SVG bias schematics for Lab 06 (correct JFET/MOSFET symbols and wiring)."""

from __future__ import annotations

from html import escape

from bias_circuits import (
    BIAS_DIVIDER,
    BIAS_FEEDBACK,
    BIAS_FIXED,
    BIAS_LABELS,
    BIAS_SELF,
    CaseSpec,
)
from fet_devices import DEVICE_D_MOSFET, DEVICE_E_MOSFET, DEVICE_JFET, DEVICE_LABELS
from jfet_model import format_value
from qpoint import QPointResult

_INK = "#17344b"
_WIRE = "#103658"
_RES = "#486275"
_ACC = "#07766e"
_NODE = "#a65a2c"


def _ground(x: int, y: int) -> str:
    return (
        f'<path d="M{x} {y}V{y+12} M{x-12} {y+12}H{x+12} '
        f'M{x-8} {y+17}H{x+8} M{x-4} {y+22}H{x+4}" '
        f'fill="none" stroke="{_WIRE}" stroke-width="2"/>'
    )


def _resistor_v(x: int, y: int, w: int = 14, h: int = 40) -> str:
    return (
        f'<rect x="{x - w//2}" y="{y}" width="{w}" height="{h}" rx="2" '
        f'fill="#fff" stroke="{_WIRE}" stroke-width="2"/>'
    )


def _fmt_ohm(value_ohm: float) -> str:
    return format_value(value_ohm, "kOhm")


def _device_symbol(kind: str) -> str:
    if kind == DEVICE_JFET:
        # N-channel JFET: gate PN junction arrow pointing INTO the channel
        return (
            f'<line x1="280" y1="130" x2="280" y2="205" stroke="{_WIRE}" stroke-width="3"/>'
            f'<path d="M200 165H279" stroke="{_WIRE}" stroke-width="2.2" fill="none"/>'
            f'<polygon points="279,165 267,159 267,171" fill="{_ACC}"/>'
            f'<text x="300" y="172" font-size="13" font-weight="700" fill="{_INK}">JFET (N)</text>'
        )
    # MOSFET: insulated gate plate separated from channel; body arrow inward (N-channel)
    channel_style = '' if kind == DEVICE_D_MOSFET else ' stroke-dasharray="6 4"'
    label = "d-MOSFET (N)" if kind == DEVICE_D_MOSFET else "e-MOSFET (N)"
    return (
        f'<line x1="258" y1="138" x2="258" y2="192" stroke="{_WIRE}" stroke-width="3"/>'
        f'<path d="M200 165H258" stroke="{_WIRE}" stroke-width="2.2" fill="none"/>'
        f'<line x1="280" y1="130" x2="280" y2="205" stroke="{_WIRE}" stroke-width="3"{channel_style}/>'
        f'<line x1="266" y1="190" x2="280" y2="190" stroke="{_WIRE}" stroke-width="1.8"/>'
        f'<polygon points="266,190 276,185 276,195" fill="{_ACC}"/>'
        f'<text x="300" y="162" font-size="13" font-weight="700" fill="{_INK}">{label}</text>'
        f'<text x="300" y="178" font-size="10.5" fill="{_RES}">'
        f'{"solid channel" if kind == DEVICE_D_MOSFET else "dashed channel"}</text>'
    )


def _bias_network(case: CaseSpec, p: dict[str, float]) -> str:
    if case.bias == BIAS_FIXED:
        vg = p.get("vg", 0.0)
        return (
            f'<circle cx="145" cy="165" r="18" fill="#fff" stroke="{_WIRE}" stroke-width="2"/>'
            f'<text x="145" y="170" text-anchor="middle" font-size="14" font-weight="700" fill="{_WIRE}">VG</text>'
            f'<path d="M163 165H200" stroke="{_WIRE}" stroke-width="2"/>'
            f'<text x="145" y="202" text-anchor="middle" font-size="12" fill="{_RES}">'
            f'{format_value(vg, "V")}</text>'
        )
    if case.bias == BIAS_SELF:
        return (
            f'<path d="M200 165H120V275" stroke="{_WIRE}" stroke-width="2" fill="none"/>'
            + _ground(120, 275)
            + f'<text x="116" y="245" text-anchor="end" font-size="12" fill="{_RES}">VG ≈ 0</text>'
        )
    if case.bias == BIAS_DIVIDER:
        return (
            f'<path d="M130 35V62" stroke="{_WIRE}" stroke-width="2"/>'
            + _resistor_v(130, 62, 14, 46)
            + f'<text x="105" y="90" text-anchor="end" font-size="12" fill="{_RES}">R1</text>'
            + f'<text x="100" y="106" text-anchor="end" font-size="10.5" fill="{_RES}">'
            + escape(_fmt_ohm(p["r1"])) + '</text>'
            + f'<path d="M130 108V165H200" stroke="{_WIRE}" stroke-width="2" fill="none"/>'
            + f'<circle cx="130" cy="165" r="3.5" fill="{_NODE}"/>'
            + f'<path d="M130 165V186" stroke="{_WIRE}" stroke-width="2"/>'
            + _resistor_v(130, 186, 14, 46)
            + f'<path d="M130 232V275" stroke="{_WIRE}" stroke-width="2"/>'
            + _ground(130, 275)
            + f'<text x="105" y="214" text-anchor="end" font-size="12" fill="{_RES}">R2</text>'
            + f'<text x="100" y="230" text-anchor="end" font-size="10.5" fill="{_RES}">'
            + escape(_fmt_ohm(p["r2"])) + '</text>'
        )
    if case.bias == BIAS_FEEDBACK:
        return (
            f'<path d="M280 120H215V130" stroke="{_WIRE}" stroke-width="2" fill="none"/>'
            + _resistor_v(215, 130, 12, 28)
            + f'<path d="M215 158V165H200" stroke="{_WIRE}" stroke-width="2" fill="none"/>'
            + f'<text x="203" y="141" text-anchor="end" font-size="12" fill="{_RES}">RG</text>'
            + f'<text x="203" y="155" text-anchor="end" font-size="10.5" fill="{_RES}">'
            + escape(_fmt_ohm(p["rg"])) + '</text>'
        )
    return ""


def render_schematic_svg(result: QPointResult, case: CaseSpec) -> str:
    p = result.parameters
    vdd = p["vdd"]
    rd = p["rd"]
    rs = p["rs"]
    title = f"{case.case_id} · {DEVICE_LABELS[case.device]} · {BIAS_LABELS[case.bias]}"

    rd_svg = (
        f'<path d="M280 35V62" stroke="{_WIRE}" stroke-width="2"/>'
        + _resistor_v(280, 62)
        + f'<path d="M280 102V130" stroke="{_WIRE}" stroke-width="2"/>'
        + f'<text x="302" y="82" font-size="12" fill="{_RES}">RD</text>'
        + f'<text x="302" y="97" font-size="10.5" fill="{_RES}">{escape(_fmt_ohm(rd))}</text>'
    )
    rs_svg = ""
    if rs > 0:
        rs_svg = (
            f'<path d="M280 205V226" stroke="{_WIRE}" stroke-width="2"/>'
            + _resistor_v(280, 226)
            + f'<path d="M280 266V278" stroke="{_WIRE}" stroke-width="2"/>'
            + _ground(280, 278)
            + f'<text x="302" y="246" font-size="12" fill="{_RES}">RS</text>'
            + f'<text x="302" y="261" font-size="10.5" fill="{_RES}">{escape(_fmt_ohm(rs))}</text>'
        )
    else:
        rs_svg = (
            f'<path d="M280 205V278" stroke="{_WIRE}" stroke-width="2"/>'
            + _ground(280, 278)
            + f'<text x="302" y="246" font-size="12" fill="{_RES}">RS = 0 (Source กราวด์)</text>'
        )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 315" role="img" aria-label="{escape(title)}">
  <rect width="440" height="315" rx="8" fill="#f7fafc"/>
  <text x="16" y="24" font-size="13" font-weight="700" fill="{_INK}">{escape(title)}</text>
  <path d="M70 35H340" stroke="{_WIRE}" stroke-width="2"/>
  <text x="348" y="39" font-size="12" font-weight="700" fill="{_WIRE}">VDD {format_value(vdd, 'V')}</text>
  {rd_svg}
  {rs_svg}
  {_bias_network(case, p)}
  {_device_symbol(case.device)}
  <circle cx="280" cy="120" r="3.5" fill="{_NODE}"/>
  <circle cx="280" cy="205" r="3.5" fill="{_NODE}"/>
  <circle cx="200" cy="165" r="3.5" fill="{_NODE}"/>
  <text x="314" y="122" font-size="11" fill="{_ACC}">D · VD</text>
  <text x="314" y="212" font-size="11" fill="{_ACC}">S · VS</text>
  <text x="155" y="187" font-size="11" fill="{_ACC}">G · VG</text>
  <text x="16" y="302" font-size="10.5" fill="{_RES}">N-channel DC · IG ≈ 0 · แรงดันอ้างกราวด์</text>
</svg>'''
    return svg
