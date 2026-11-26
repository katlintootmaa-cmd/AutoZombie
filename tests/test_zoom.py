import ctypes
import os
import unittest
from unittest.mock import patch

from autozombie.zoom import BlueStacksZoom, INPUT, PlayerWindow, ZoomError, is_player


class FakeBackend:
    def __init__(self):
        self.window = PlayerWindow(123, 456, "BlueStacks App Player 3", r"C:\Program Files\BlueStacks_nxt\HD-Player.exe")
        self.active = 123
        self.events = []
        self.held = False
        self.changed = False
        self.fail_press = False

    def describe(self, hwnd):
        return self.window if not self.changed else PlayerWindow(hwnd, 999, "Other app", r"C:\other.exe")

    def focus(self, hwnd):
        pass

    def foreground(self):
        return self.active

    def modifiers_pressed(self):
        return self.held

    def send_keys(self, events):
        self.events.extend(events)
        if self.fail_press and not events[0][1]:
            raise ZoomError("Input blocked")


class ZoomTests(unittest.TestCase):
    def setUp(self):
        self.backend = FakeBackend()
        self.controller = BlueStacksZoom(self.backend)
        sleep = patch("autozombie.zoom.time.sleep")
        sleep.start()
        self.addCleanup(sleep.stop)

    def test_only_expected_player_process_is_accepted(self):
        self.assertTrue(is_player(self.backend.window))
        self.assertFalse(is_player(PlayerWindow(1, 2, "BlueStacks App Player 3", r"C:\pythonw.exe")))
        self.assertFalse(is_player(PlayerWindow(1, 2, "BlueStacks Keymap Overlay", r"C:\HD-Player.exe")))

    def test_direction_sends_one_specific_chord_and_releases_both_keys(self):
        for direction, key in (("in", 0xBB), ("out", 0xBD)):
            with self.subTest(direction=direction):
                self.backend.events = []
                self.controller.zoom(self.backend.window, direction)
                self.assertEqual(self.backend.events, [(0x11, False), (key, False), (key, True), (0x11, True)])

    def test_focus_failure_sends_no_input(self):
        self.backend.active = 999
        with self.assertRaises(ZoomError):
            self.controller.zoom(self.backend.window, "in")
        self.assertEqual(self.backend.events, [])

    def test_reused_window_handle_is_rejected(self):
        self.backend.changed = True
        with self.assertRaises(ZoomError):
            self.controller.zoom(self.backend.window, "out")
        self.assertEqual(self.backend.events, [])

    def test_held_modifier_is_not_overwritten(self):
        self.backend.held = True
        with self.assertRaises(ZoomError):
            self.controller.zoom(self.backend.window, "out")
        self.assertEqual(self.backend.events, [])

    def test_keys_are_released_even_if_press_failed(self):
        self.backend.fail_press = True
        with self.assertRaises(ZoomError):
            self.controller.zoom(self.backend.window, "out")
        self.assertEqual(self.backend.events[-2:], [(0xBD, True), (0x11, True)])

    def test_arbitrary_keys_or_invalid_directions_cannot_be_sent(self):
        with self.assertRaises(ValueError):
            self.controller.zoom(self.backend.window, "attack")
        self.assertEqual(self.backend.events, [])

    @unittest.skipUnless(os.name == "nt", "Windows native structure layout")
    def test_native_input_structure_matches_windows_abi(self):
        self.assertEqual(ctypes.sizeof(INPUT), 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28)


if __name__ == "__main__":
    unittest.main()
