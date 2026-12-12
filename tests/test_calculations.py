from decimal import Decimal
import math
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import calculations as calc

# Independent, hand-computable operating points. Values follow each card's declared input order.
CASES = {
    'Required DC voltage': (['3000', '50'], 60),
    'Required DC current': (['3000', '60'], 50),
    'DC electrical power': (['50', '16'], 800),
    'Energy required': (['800', '0.5'], 400),
    'Mass to add or remove': (['250', '265'], -15),
    'Remaining component mass allowance': (['250', '200'], 50),
    'Maximum mass for a given acceleration': (['600', '100', '2'], 250),
    'Wheel torque required': (['12', '0.5'], 6),
    'Road force required': (['100', '10', '0', '0.01', '10', '1', '1', '1', '0'], 60),
    'Motor torque required': (['250', '0.3', '5', '0.9'], 50/3),
    'Wheel speed': (['600', '5'], 120),
    'Motor speed required': (['1', '2', '0.5'], 120/math.pi),
    'Shaft power required': (['10', '1200'], 400*math.pi),
    'Battery power required': (['1250', '0.85', '0.95', '30'], 1250/(0.85*0.95)+30),
    'Pack nominal voltage': (['14', '3.6'], 50.4),
    'Pack charge capacity': (['2', '4'], 8),
    'Nominal pack energy': (['50.4', '8'], 403.2),
    'Wiring voltage drop': (['20', '0.00000002', '5', '10', '0'], 0.2),
}

def entries(name, values): return dict(zip((field[0] for field in calc.CHECKERS[name][2]), values))

class ScalarTests(unittest.TestCase):
    def test_all_scalar_cards_match_reference_answers(self):
        self.assertEqual(set(CASES), set(calc.CHECKERS))
        for name, (values, expected) in CASES.items():
            with self.subTest(card=name):
                self.assertAlmostEqual(float(calc.solve_check(name, entries(name, values))), expected, places=8)

    def test_invalid_inputs_are_rejected_for_each_card_field(self):
        checked = 0
        for name, (values, _) in CASES.items():
            base = entries(name, values)
            for label, _, domain in calc.CHECKERS[name][2]:
                invalid = ['-1', 'nan', 'inf', 'not a number', True]
                if domain in ('positive', 'count', 'efficiency'): invalid.append('0')
                if domain == 'count': invalid.append('1.5')
                if domain == 'efficiency': invalid.append('1.01')
                for bad in invalid:
                    with self.subTest(card=name, field=label, value=bad), self.assertRaises(ValueError):
                        calc.solve_check(name, {**base, label: bad})
                    checked += 1
        print(f'Checked {checked} invalid scalar field cases across {len(CASES)} calculators.')

    def test_conversions_and_linked_results_preserve_units(self):
        self.assertEqual(Decimal(calc.convert_input('1000', 'mA', 'A')), Decimal('1'))
        self.assertAlmostEqual(Decimal(calc.convert_input('30', 'min', 'h')), Decimal('0.5'), places=24)
        self.assertEqual(Decimal(calc.convert_input('90', '%', 'fraction')), Decimal('0.90'))
        watts = calc.solve_check('DC electrical power', entries('DC electrical power', ['50','16']))
        result = calc.solve_check('Energy required', {'Average load': watts, 'Operating time': '0.5'}, ['Average load'])
        self.assertEqual(result, Decimal('400'))

    def test_impossible_mass_solution_is_rejected(self):
        with self.assertRaises(ValueError): calc.solve_check('Maximum mass for a given acceleration', entries('Maximum mass for a given acceleration', ['100','200','1']))

class BatteryTests(unittest.TestCase):
    curve = 'soc_percent,ocv_v,resistance_ohm\n0,50,0\n100,50,0'
    def test_three_load_modes_agree_at_the_same_ideal_operating_point(self):
        for mode, load in [('Constant power', 500), ('Constant current', 10), ('Constant resistance', 5)]:
            trace, stop = calc.battery_timeline(self.curve, 10, 100, load, mode, 40, 100, 60, 1)
            with self.subTest(mode=mode):
                self.assertIn('duration', stop)
                self.assertAlmostEqual(trace[-1]['Delivered energy (Wh)'], 500/60, places=8)
                self.assertAlmostEqual(trace[-1]['SOC (%)'], 100-10*60/(36*10), places=8)

    def test_power_beyond_circuit_limit_is_reported(self):
        curve = self.curve.replace(',50,0', ',50,1')
        trace, reason = calc.battery_timeline(curve, 10, 100, 1000, 'Constant power', 1, 100, 60, 1)
        self.assertEqual(trace, []); self.assertIn('operating range', reason)

    def test_current_limit_stops_the_trace(self):
        trace, reason = calc.battery_timeline(self.curve, 10, 100, 10, 'Constant current', 40, 5, 60, 1)
        self.assertEqual(trace, []); self.assertIn('Limit reached', reason)

    def test_bad_curve_order_and_oversized_step_budget_are_rejected(self):
        with self.assertRaises(ValueError): calc.battery_timeline('soc_percent,ocv_v,resistance_ohm\n100,50,0\n0,50,0', 10, 100, 10, 'Constant current', 40, 100, 60, 1)
        with self.assertRaises(ValueError): calc.battery_timeline(self.curve, 10, 100, 10, 'Constant current', 40, 100, 60000, 1)

class AccelerationTests(unittest.TestCase):
    def base(self):
        return dict(zip((field[0] for field in calc.ACCELERATION_FIELDS), ['100','0','0','1','1','1','1','1','10','0','0','1','0','1','10','0.1']))

    def test_constant_force_matches_analytical_speed_and_distance(self):
        trace, _ = calc.acceleration_timeline(self.base(), 'rpm,torque_nm\n0,10\n10000,10', '1')
        self.assertAlmostEqual(trace[-1]['Speed (km/h)'], 3.6, places=8)
        self.assertAlmostEqual(trace[-1]['Distance (m)'], 5, places=8)

    def test_rotating_mass_changes_inertia_and_grip_limits_force(self):
        values = self.base(); values['Additional equivalent rotating mass'] = '100'
        trace, _ = calc.acceleration_timeline(values, 'rpm,torque_nm\n0,10\n10000,10', '1')
        self.assertAlmostEqual(trace[-1]['Speed (km/h)'], 1.8, places=8)
        values = self.base(); values['Tire friction coefficient'] = '0.001'
        trace, _ = calc.acceleration_timeline(values, 'rpm,torque_nm\n0,10\n10000,10', '1')
        self.assertAlmostEqual(trace[-1]['Wheel force (N)'], 1, places=8)
        self.assertAlmostEqual(trace[-1]['Speed (km/h)'], 0.36, places=8)

    def test_gear_change_respects_supplied_rpm_limit(self):
        values = self.base(); values['Duration'] = '20'
        trace, reason = calc.acceleration_timeline(values, 'rpm,torque_nm\n0,100\n100,100', '2,1')
        self.assertEqual({row['Gear'] for row in trace}, {1,2})
        self.assertLessEqual(max(row['Motor speed (rpm)'] for row in trace), 100 + 1e-8)
        self.assertIn('rpm limit', reason)

if __name__ == '__main__': unittest.main()
