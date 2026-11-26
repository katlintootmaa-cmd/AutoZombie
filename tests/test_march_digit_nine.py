from pathlib import Path
import unittest

from PIL import Image

from autozombie.rally_join import CLOCK_BOX, SIZE, march_at_most, read_march_digits


FIXTURES = Path(__file__).parent / "fixtures" / "rally"


class MarchDigitNineTests(unittest.TestCase):
    def test_reads_recorded_clock_and_applies_limit_using_nine(self):
        # Original clock crop from runs/rally/20261113T235037/0174_too_far.png.
        frame = Image.new("RGB", SIZE)
        with Image.open(FIXTURES / "clock_1m49.png") as clock:
            frame.paste(clock, CLOCK_BOX[:2])
        digits = read_march_digits(frame)
        self.assertEqual(digits, list("000149"))
        self.assertTrue(march_at_most(digits, 109))
        self.assertFalse(march_at_most(digits, 108))

    def test_digit_nine_does_not_replace_other_similar_digits(self):
        for name, expected in (("squad_idle_1m28.png", "000128"), ("squad_returning_36s.png", "000036")):
            with self.subTest(name=name), Image.open(FIXTURES / name) as frame:
                self.assertEqual(read_march_digits(frame), list(expected))
