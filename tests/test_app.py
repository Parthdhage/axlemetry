from pathlib import Path
import unittest
from streamlit.testing.v1 import AppTest


class AppSmokeTest(unittest.TestCase):
    def test_dc_card_calculates_and_theme_switch_keeps_result(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app.py')).run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        app.text_input(key='1_Terminal voltage').set_value('50')
        app.text_input(key='1_Discharge current').set_value('16')
        app.button(key='calculate_1').click().run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any(metric.value == '800 W' for metric in app.metric))
        app.toggle(key='dark_mode').set_value(True).run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any(metric.value == '800 W' for metric in app.metric))


if __name__ == '__main__':
    unittest.main()
