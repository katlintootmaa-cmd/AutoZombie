import unittest
from unittest.mock import Mock, patch

from autozombie.game_input import GameWindow, UserInterrupt
from autozombie.zoom import PlayerWindow, ZoomError


class GameInputTests(unittest.TestCase):
    def setUp(self):
        self.game = GameWindow.__new__(GameWindow)
        self.game.window = PlayerWindow(123, 456, "BlueStacks App Player 3", r"C:\BlueStacks\HD-Player.exe")
        self.game.render = 789
        self.game.backend = Mock()
        self.game.backend.describe.return_value = self.game.window
        self.game.backend.foreground.return_value = 123
        self.game.user = Mock()
        self.game.user.GetAsyncKeyState.return_value = 0
        self.game.user.GetAncestor.return_value = 123
        self.game._screen = lambda x, y: (x, y)
        self.game.pacing = Mock()
        self.game.pacing.click_hold.return_value = 0.09
        sleeping = patch("autozombie.game_input.time.sleep")
        self.sleep = sleeping.start()
        self.addCleanup(sleeping.stop)

    def test_click_uses_configured_hold_and_marks_next_observation(self):
        self.game.click(100, 100)
        self.sleep.assert_any_call(0.09)
        self.game.pacing.mark_action.assert_called_once()
        self.assertEqual([call.args[0] for call in self.game.user.mouse_event.call_args_list], [2, 4])

    def test_focus_failure_sends_no_mouse_event(self):
        self.game.backend.foreground.return_value = 999
        with self.assertRaises(ZoomError):
            self.game.click(100, 100)
        self.game.user.mouse_event.assert_not_called()
        self.game.pacing.mark_action.assert_not_called()

    def test_identity_change_sends_no_mouse_event(self):
        self.game.backend.describe.return_value = PlayerWindow(123, 999, "Other", r"C:\other.exe")
        with self.assertRaises(ZoomError):
            self.game.click(100, 100)
        self.game.user.mouse_event.assert_not_called()

    def test_focus_loss_just_before_mouse_down_sends_no_click(self):
        self.game.backend.foreground.side_effect = [123, 123, 999]
        with self.assertRaises(ZoomError):
            self.game.click(100, 100)
        self.game.user.mouse_event.assert_not_called()

    def test_regular_letter_key_blocks_input(self):
        self.game.user.GetAsyncKeyState.side_effect = lambda key: 0x8000 if key == 0x41 else 0
        with self.assertRaises(UserInterrupt):
            self.game.click(100, 100)
        self.game.user.mouse_event.assert_not_called()

    def test_mouse_is_released_when_hold_fails(self):
        def sleep(duration):
            if duration == 0.09:
                raise RuntimeError("Test failure while pressed")
        self.sleep.side_effect = sleep
        with self.assertRaises(RuntimeError):
            self.game.click(100, 100)
        self.assertEqual([call.args[0] for call in self.game.user.mouse_event.call_args_list], [2, 4])


if __name__ == "__main__":
    unittest.main()
