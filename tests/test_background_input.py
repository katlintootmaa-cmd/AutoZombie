import unittest
from unittest.mock import Mock, call

from autozombie.background_input import AndroidGameInput
from autozombie.device import DeviceError


GAME_FOCUS = "  mCurrentFocus=Window{123 u0 com.fun.lastwar.gp/.Game}\r\n"
TOUCH_DEVICE = """add device 4: /dev/input/event7
  name:     "BlueStacks Virtual Touch"
    ABS (0003): ABS_MT_POSITION_X : value 0, min 0, max 32767, fuzz 0
                ABS_MT_POSITION_Y : value 0, min 0, max 32767, fuzz 0
"""
TOUCH_STATE = """  Device 3: BlueStacks Virtual Touch
      Viewport: displayId=0, orientation=1, logicalFrame=[0, 0, 720, 1280], physicalFrame=[0, 0, 720, 1280], deviceSize=[720, 1280]
  Device 4: Other
"""


class BackgroundInputTests(unittest.TestCase):
    def setUp(self):
        self.adb = Mock()
        self.adb.shell.return_value = GAME_FOCUS
        self.pacing = Mock()
        self.pacing.click_hold.return_value = 0.065
        self.game = AndroidGameInput(self.adb, "chosen", self.pacing)
        self.adb.reset_mock()

    def test_click_drag_and_back_target_the_selected_android_device(self):
        self.adb.shell.side_effect = [GAME_FOCUS, ""] * 3
        self.game.click(50, 60)
        self.game.drag(100, 200, 300, 400)
        self.game.escape()
        self.assertEqual(self.adb.shell.call_args_list, [
            call("chosen", "dumpsys", "window", "windows"),
            call("chosen", "input", "touchscreen", "swipe", "50", "60", "50", "60", "65", check_stderr=True),
            call("chosen", "dumpsys", "window", "windows"),
            call("chosen", "input", "touchscreen", "swipe", "100", "200", "300", "400", "300", check_stderr=True),
            call("chosen", "dumpsys", "window", "windows"),
            call("chosen", "input", "keyevent", "KEYCODE_BACK", check_stderr=True),
        ])
        self.assertFalse(self.game.user_active())
        self.assertEqual(self.pacing.mark_action.call_count, 3)

    def test_manually_switching_android_apps_prevents_input(self):
        self.adb.shell.return_value = "  mCurrentFocus=Window{123 u0 com.android.settings/.Settings}"
        with self.assertRaises(DeviceError):
            self.game.escape()
        self.adb.shell.assert_called_once_with("chosen", "dumpsys", "window", "windows")
        self.pacing.mark_action.assert_not_called()

    def test_zoom_discovers_touch_device_and_releases_contacts(self):
        self.adb.shell.side_effect = [TOUCH_DEVICE, TOUCH_STATE, GAME_FOCUS, ""]
        self.game.zoom(1)
        serial, script = self.adb.shell.call_args.args
        self.assertEqual(serial, "chosen")
        self.assertIn("trap 'sendevent /dev/input/event7 0 2 0; sendevent /dev/input/event7 0 0 0' EXIT", script)
        self.assertIn("sendevent /dev/input/event7 3 54 14427", script)
        self.assertIn("sendevent /dev/input/event7 3 54 11605", script)
        self.pacing.mark_action.assert_called_once()

    def test_unknown_touch_layout_stops_before_sending_a_gesture(self):
        self.adb.shell.side_effect = [TOUCH_DEVICE, TOUCH_STATE.replace("deviceSize=[720, 1280]", "deviceSize=[1280, 720]")]
        with self.assertRaises(DeviceError):
            self.game.zoom(1)
        self.assertEqual(self.adb.shell.call_count, 2)
        self.pacing.mark_action.assert_not_called()

    def test_mismatched_frame_and_out_of_range_coordinates_are_rejected(self):
        with self.assertRaises(DeviceError):
            self.game.verify_frame((1280, 720))
        with self.assertRaises(ValueError):
            self.game.click(720, 0)
        self.adb.shell.assert_not_called()
