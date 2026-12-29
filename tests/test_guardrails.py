import unittest
from decimal import Decimal
from guardrails import assess_2026_rev01, read_field, additional_checks, compare_controllers

class GuardrailTests(unittest.TestCase):
    def test_unknown_is_not_pass(self):
        findings = assess_2026_rev01()
        self.assertTrue(all(value == "unknown" for value in findings.values()))

    def test_power_requires_declared_basis_and_boundary(self):
        self.assertEqual(assess_2026_rev01(power_w=9000)["G04.instant_power_w"], "unknown")
        args = {"basis": "instantaneous", "boundary": "battery-terminals"}
        self.assertEqual(assess_2026_rev01(power_w=9000, **args)["G04.instant_power_w"], "pass")
        self.assertEqual(assess_2026_rev01(power_w=9001, **args)["G04.instant_power_w"], "fail")

    def test_invalid_numeric_domains(self):
        for value in ("nan", "inf", "-1", True, "1.5"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                read_field(value, "cell count", "count")

    def test_protection_missing_evidence(self):
        self.assertEqual(additional_checks({}, "II")["G05.fuse_dc_voltage"], "unknown")

    def test_controller_missing_source_not_ranked(self):
        csv = "model,min_v,max_v,continuous_dc_a,mass_kg,matched_conditions,source\nSample,20,60,100,2,yes,"
        result = compare_controllers(csv, {"pack_min": Decimal(30), "max_v": Decimal(50), "controller_a": Decimal(80)})
        self.assertEqual(result[0]["Status"], "unknown")
        self.assertIsNone(result[0]["Rank"])
