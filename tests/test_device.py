from io import BytesIO
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

from PIL import Image

from autozombie.device import Adb, DeviceError


class DeviceTests(unittest.TestCase):
    def setUp(self):
        # Existing file lets adapter validation run without assuming an ADB installation.
        self.adb = Adb(str(Path(__file__).resolve()))

    @patch("autozombie.device.subprocess.run")
    def test_parse_ready_and_offline_devices(self, run):
        run.return_value = subprocess.CompletedProcess([], 0,
            b"List of devices attached\r\nemulator-5554\tdevice\r\nother\toffline\r\nlocked\tunauthorized\r\n", b"")
        devices = self.adb.devices()
        self.assertEqual([(d.serial, d.state) for d in devices],
                         [("emulator-5554", "device"), ("other", "offline"), ("locked", "unauthorized")])

    @patch("autozombie.device.subprocess.run")
    def test_screenshot_explicitly_targets_selected_device(self, run):
        output = BytesIO()
        Image.new("RGB", (30, 40), "blue").save(output, format="PNG")
        run.side_effect = [
            subprocess.CompletedProcess([], 0, b"chosen\tdevice\nother\tdevice\n", b""),
            subprocess.CompletedProcess([], 0, output.getvalue(), b""),
        ]
        image = self.adb.screenshot("chosen")
        self.assertEqual(image.size, (30, 40))
        self.assertEqual(run.call_args.args[0][1:], ["-s", "chosen", "exec-out", "screencap", "-p"])

    @patch("autozombie.device.subprocess.run")
    def test_offline_device_never_receives_capture_command(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, b"chosen\toffline\n", b"")
        with self.assertRaises(DeviceError):
            self.adb.screenshot("chosen")
        self.assertEqual(run.call_count, 1)

    @patch("autozombie.device.subprocess.run")
    def test_timeout_is_reported(self, run):
        run.side_effect = subprocess.TimeoutExpired("adb", 15)
        with self.assertRaises(DeviceError):
            self.adb.devices()

    @patch("autozombie.device.subprocess.run")
    def test_non_image_response_is_rejected(self, run):
        run.side_effect = [
            subprocess.CompletedProcess([], 0, b"chosen\tdevice\n", b""),
            subprocess.CompletedProcess([], 0, b"not an image", b""),
        ]
        with self.assertRaises(DeviceError):
            self.adb.screenshot("chosen")

    def test_empty_device_id_is_rejected(self):
        with self.assertRaises(DeviceError):
            self.adb.screenshot("")


if __name__ == "__main__":
    unittest.main()
