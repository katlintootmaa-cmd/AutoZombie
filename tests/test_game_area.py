import unittest

from autozombie.game_input import game_area
from autozombie.zoom import ZoomError


class GameAreaTests(unittest.TestCase):
    def test_window_mode_area_is_used_as_is(self):
        self.assertEqual(game_area(821, 33, 561, 998), (821, 33, 561, 998))

    def test_full_screen_game_is_centred_between_side_bars(self):
        self.assertEqual(game_area(0, 0, 1920, 1080), (656, 0, 608, 1080))

    def test_bars_above_and_below(self):
        self.assertEqual(game_area(0, 0, 720, 2000), (0, 360, 720, 1280))

    def test_tiny_area_is_rejected(self):
        with self.assertRaises(ZoomError):
            game_area(0, 0, 50, 90)


if __name__ == "__main__":
    unittest.main()
