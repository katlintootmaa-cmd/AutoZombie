import struct
import subprocess
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from autozombie.background_input import AndroidGameInput
from autozombie.device import Adb, DeviceError
from autozombie.pacing import PacingDeadline
from autozombie.rally_runner import RallyRunner


GAME_WINDOW = b"mCurrentFocus=Window{abc u0 com.fun.lastwar.gp/.MainActivity}\n"
OTHER_WINDOW = b"mCurrentFocus=Window{abc u0 com.android.settings/.Settings}\n"


def response(content: bytes, *, returncode: int = 0):
    return subprocess.CompletedProcess([], returncode, content if not returncode else b"", content if returncode else b"")


def frame(width: int, height: int):
    header = struct.pack("<4I", width, height, 1, 0)
    return response(header + bytes((1, 2, 3, 255)) * (width * height))


class CaptureRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.runner = RallyRunner.__new__(RallyRunner)
        self.runner.pacing = Mock()
        self.runner.log = Mock()
        self.runner.adb = Adb(str(Path(__file__).resolve()))
        self.runner.serial = "emulator-5554"
        self.runner.deadline = time.time() + 30
        self.runner.step = 0
        self.runner.background = True
        self.correct_frame = frame(720, 1280)
        self.landscape_frame = frame(1280, 720)
        self.ready = response(b"emulator-5554\tdevice\nother\tdevice\n")
        run = patch("autozombie.device.subprocess.run")
        self.run_adb = run.start()
        self.addCleanup(run.stop)
        sleep = patch("autozombie.rally_runner.time.sleep")
        sleep.start()
        self.addCleanup(sleep.stop)

    def commands(self):
        return [c.args[0][1:] for c in self.run_adb.call_args_list]

    def test_timeout_revalidates_selected_device_and_reads_a_fresh_game_frame(self):
        self.run_adb.side_effect = [subprocess.TimeoutExpired("adb", 15), self.ready,
                                    self.correct_frame, response(GAME_WINDOW)]
        image = self.runner.shot()
        serial = self.runner.serial
        self.assertEqual(image.getpixel((0, 0)), (1, 2, 3))
        self.assertEqual(self.runner.step, 1)
        self.assertEqual(self.commands(), [
            ["-s", serial, "exec-out", "screencap"],
            ["devices"],
            ["-s", serial, "exec-out", "screencap"],
            ["-s", serial, "shell", "dumpsys", "window", "windows"],
        ])
        self.runner.log.assert_called_with("adb_capture_recovered", attempts=1)
        self.assertTrue(all(c.kwargs["timeout"] <= 5 for c in self.run_adb.call_args_list[1:]))

    def test_only_the_selected_loopback_device_can_be_reconnected(self):
        serial = self.runner.serial = "127.0.0.1:5556"
        missing = response(b"other\tdevice\n")
        ready = response(b"127.0.0.1:5556\tdevice\nother\tdevice\n")
        self.run_adb.side_effect = [response(b"error: device offline", returncode=1), missing,
                                    response(b"connected"), ready, self.correct_frame, response(GAME_WINDOW)]
        self.assertEqual(self.runner.shot().size, (720, 1280))
        self.assertEqual(self.commands()[1:4], [["devices"], ["connect", serial], ["devices"]])

    def test_other_online_device_cannot_replace_missing_selected_device(self):
        self.run_adb.side_effect = [response(b"adb: error: device 'emulator-5554' not found", returncode=1),
                                    *[response(b"other\tdevice\n")] * 3]
        with self.assertRaisesRegex(DeviceError, "3 recovery attempts"):
            self.runner.shot()
        self.assertEqual(self.commands()[1:], [["devices"]] * 3)

    def test_landscape_frame_is_discarded_before_hunt_or_rally_can_act(self):
        self.run_adb.side_effect = [self.landscape_frame, self.ready, self.correct_frame, response(GAME_WINDOW)]
        self.assertEqual(self.runner.shot().size, (720, 1280))
        self.assertIn("1280 × 720", self.runner.log.call_args_list[0].kwargs["reason"])
        self.runner.log.assert_called_with("adb_capture_recovered", attempts=1)

    def test_persistent_wrong_orientation_stops_without_producing_an_observation(self):
        self.run_adb.side_effect = [self.landscape_frame, *[self.ready, self.landscape_frame] * 3]
        with self.assertRaisesRegex(DeviceError, "3 recovery attempts.*1280 × 720"):
            self.runner.shot()
        self.assertEqual(self.runner.step, 0)
        self.assertFalse(any("shell" in command for command in self.commands()))

    def test_recovery_does_not_accept_a_different_foreground_app(self):
        self.run_adb.side_effect = [self.landscape_frame, self.ready, self.correct_frame, response(OTHER_WINDOW)]
        with self.assertRaisesRegex(DeviceError, "Last War"):
            self.runner.shot()
        self.assertEqual(self.runner.step, 0)

    def test_deadline_interrupts_recovery_before_another_adb_command(self):
        self.run_adb.side_effect = subprocess.TimeoutExpired("adb", 15)
        self.runner.pacing.before_observation.side_effect = [None, PacingDeadline("Session time limit reached.")]
        with self.assertRaises(PacingDeadline):
            self.runner.shot()
        self.run_adb.assert_called_once()

    def test_timed_out_input_stops_without_reconnecting_or_making_another_click(self):
        runner = self.runner
        runner.max_joins, runner.joins = 1, 0
        runner.config = {"join_only_squads_at_base_or_max_march_seconds": 10}
        runner.alert, runner.cooldown_until = Mock(), 0.0
        self.run_adb.side_effect = [response(GAME_WINDOW), self.correct_frame, response(GAME_WINDOW),
                                    subprocess.TimeoutExpired("adb", 15)]
        runner.game = AndroidGameInput(runner.adb, runner.serial, runner.pacing)
        runner.pacing.click_hold.return_value = 0.07
        with patch("autozombie.rally_runner.read_rally_list") as read_rally, \
             patch("autozombie.rally_runner.dispatch_open", return_value=False), \
             patch("autozombie.rally_runner.find_alert", return_value=(100, 100)), \
             patch("autozombie.rally_runner.has_new_badge", return_value=True):
            read_rally.return_value.is_rally_screen = False
            runner.run()
        commands = self.commands()
        self.assertEqual(len(commands), 4)
        self.assertEqual(commands[-1][:6], ["-s", runner.serial, "shell", "input", "touchscreen", "swipe"])
        self.assertIn("ADB error:", runner.log.call_args.kwargs["reason"])


if __name__ == "__main__":
    unittest.main()
