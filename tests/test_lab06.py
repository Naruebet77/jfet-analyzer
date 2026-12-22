"""Lab 06 solver validation tests (run: py -m unittest discover -s tests)."""

from __future__ import annotations

import base64
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from bias_circuits import CASES
from jfet_model import InputError, parse_value_with_unit
from plotting import _compute_transfer_axes, render_all_graphs
from qpoint import STATUS_CUTOFF, STATUS_VALID, STATUS_WARNING, solve_qpoint
from schematic import render_schematic_svg
from web_app import app

# (IDQ mA, VGSQ V, VDSQ V) from manual hand calculations
EXPECTED = {
    "EE01": (2.0, -2.0, 11.0),
    "EE02": (2.0, -2.0, 9.0),
    "EE03": (4.12702, -1.12702, 6.74596),
    "EE04": (12.5, 1.0, 8.75),
    "EE05": (4.68871, -0.93774, 11.71790),
    "EE06": (11.26603, 0.74679, 7.11378),
    "EE07": (4.0, 4.0, 7.0),
    "EE08": (2.0, 4.0, 10.0),
    "EE09": (4.0, 4.0, 4.0),
}


class TestLab06Cases(unittest.TestCase):
    def test_all_nine_reference_cases(self):
        for case_id, (id_ma, vgs, vds) in EXPECTED.items():
            with self.subTest(case=case_id):
                r = solve_qpoint(case_id)
                self.assertEqual(r.status, STATUS_VALID, r.message)
                self.assertAlmostEqual(r.idq_a * 1000, id_ma, places=3)
                self.assertAlmostEqual(r.vgsq_v, vgs, places=3)
                self.assertAlmostEqual(r.vdsq_v, vds, places=3)
                # Node consistency
                self.assertAlmostEqual(r.vg_v - r.vs_v, r.vgsq_v, places=6)
                self.assertAlmostEqual(r.vd_v - r.vs_v, r.vdsq_v, places=6)
                # Q must lie on both graph series
                self.assertIsNotNone(r.q_transfer)
                self.assertIsNotNone(r.q_load)

    def test_ee02_low_vdd_fails_saturation(self):
        r = solve_qpoint("EE02", {"vdd": "6V"})
        self.assertEqual(r.status, STATUS_WARNING)
        self.assertFalse(r.confirmed)
        self.assertTrue(math.isnan(r.idq_a))
        self.assertIn("saturation", r.diagnostic)

    def test_ee07_below_threshold_is_cutoff(self):
        r = solve_qpoint("EE07", {"vg": "1V"})
        self.assertEqual(r.status, STATUS_CUTOFF)
        self.assertEqual(r.idq_a, 0.0)
        self.assertEqual(r.vg_v, 1.0)
        self.assertEqual(r.vdsq_v, 15.0)

    def test_ee09_rg_does_not_change_dc(self):
        r1 = solve_qpoint("EE09", {"rg": "10kOhm"})
        r2 = solve_qpoint("EE09", {"rg": "500kOhm"})
        self.assertAlmostEqual(r1.idq_a, r2.idq_a, places=12)
        self.assertAlmostEqual(r1.vgsq_v, r2.vgsq_v, places=12)

    def test_jfet_positive_gate_rejected(self):
        r = solve_qpoint("EE01", {"vg": "1V"})
        self.assertEqual(r.status, STATUS_WARNING)
        self.assertFalse(r.confirmed)
        self.assertIn("Reverse", r.message)

    def test_invalid_inputs(self):
        with self.assertRaises(InputError):
            solve_qpoint("EE02", {"vp": "4V"})
        with self.assertRaises(InputError):
            solve_qpoint("EE09", {"vt": "-2V"})
        with self.assertRaises(InputError):
            solve_qpoint("EE02", {"rs": "0kOhm"})
        with self.assertRaises(InputError):
            solve_qpoint("EE99")

    def test_k_unit_parsing(self):
        self.assertAlmostEqual(parse_value_with_unit("0.5mA/V2", "K", {"mA/V2", "A/V2"}), 5e-4)
        self.assertAlmostEqual(parse_value_with_unit("1mA/V^2", "K", {"mA/V2", "A/V2"}), 1e-3)
        self.assertAlmostEqual(parse_value_with_unit("0.001A/V2", "K", {"mA/V2", "A/V2"}), 1e-3)

    def test_graphs_and_schematic_render_all_cases(self):
        for case_id, case in CASES.items():
            with self.subTest(case=case_id):
                r = solve_qpoint(case_id)
                plots = render_all_graphs(r)
                for png_b64 in plots.values():
                    self.assertTrue(base64.b64decode(png_b64).startswith(b"\x89PNG\r\n\x1a\n"))
                svg = render_schematic_svg(r, case)
                self.assertIn("<svg", svg)
                self.assertIn(case.device, svg)
                self.assertIn("VDD", svg)

    def test_web_app_presets_and_warning(self):
        client = app.test_client()
        for case_id in CASES:
            with self.subTest(case=case_id):
                resp = client.post("/", data={"preset": case_id})
                html = resp.get_data(as_text=True)
                self.assertEqual(resp.status_code, 200)
                self.assertIn("MODEL_VALID", html)
                self.assertIn("data:image/png;base64", html)
                self.assertIn("<svg", html)
        resp = client.post("/", data={"device": "JFET", "bias": "Self-Bias", "vdd": "6V"})
        html = resp.get_data(as_text=True)
        self.assertIn("WARNING / MODEL NOT APPLICABLE", html)
        self.assertNotIn("IDQ</div><div class=\"v\">2 mA", html)
        # Warning view must still show equations, schematic SVG, and both PNG graphs
        self.assertIn("04 / EQUATIONS", html)
        self.assertIn("<svg", html)
        self.assertEqual(html.count("data:image/png;base64"), 2)

    def test_web_ui_preset_buttons_and_error_prefix(self):
        client = app.test_client()
        html = client.get("/").get_data(as_text=True)
        self.assertIn("submitPreset('EE01')", html)
        self.assertIn("submitPreset('EE09')", html)
        self.assertIn('id="preset-input"', html)
        # Invalid input should not show duplicate "ERROR: ERROR:"
        resp = client.post("/", data={"device": "JFET", "bias": "Self-Bias", "vp": "4V"})
        err_html = resp.get_data(as_text=True)
        self.assertEqual(resp.status_code, 200)
        self.assertIn("ERROR: VP must be", err_html)
        self.assertNotIn("ERROR: ERROR:", err_html)

    def test_plot_axes_cutoff_and_ee09_scale(self):
        # EE07 cutoff (VG=1V < VT=2V) must keep Q inside the visible X range
        r_cut = solve_qpoint("EE07", {"vg": "1V"})
        x_min, x_max, y_max = _compute_transfer_axes(r_cut)
        self.assertLess(x_min, r_cut.vgsq_v)
        self.assertGreater(x_max, r_cut.vgsq_v)
        self.assertGreater(y_max, 0)
        # EE01 forward-bias warning (VG=+1V) must keep bias line visible
        r_fwd = solve_qpoint("EE01", {"vg": "1V"})
        _, x_max_fwd, _ = _compute_transfer_axes(r_fwd)
        self.assertGreater(x_max_fwd, 1.0)
        # EE09 Y-axis must stay scaled around Q/supply (~7.5 mA), not squashed by 121 mA tail
        r_ee09 = solve_qpoint("EE09")
        _, _, y_max_09 = _compute_transfer_axes(r_ee09)
        self.assertLess(y_max_09, 15.0)
        self.assertGreater(y_max_09, r_ee09.idq_a * 1000 * 1.2)
        # e-MOSFET transfer curve includes anchor point at (VT, 0)
        self.assertEqual(r_ee09.transfer_series[0], (r_ee09.parameters["vt"], 0.0))

    def test_feedback_schematic_wire_connected(self):
        r = solve_qpoint("EE09")
        svg = render_schematic_svg(r, CASES["EE09"])
        self.assertIn("M280 120H215V130", svg)
        self.assertIn("M215 158V165H200", svg)


if __name__ == "__main__":
    unittest.main()
