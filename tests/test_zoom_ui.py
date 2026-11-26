import json
import os
from pathlib import Path
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from autozombie.app import App
from autozombie.zoom import PlayerWindow, ZoomError


@unittest.skipUnless(os.environ.get("AUTOZOMBIE_GUI_TESTS") == "1", "Set AUTOZOMBIE_GUI_TESTS=1 for Tk UI tests")
class ZoomUiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        (self.path / "configs").mkdir()
        (self.path / "configs/zoom.json").write_text(json.dumps({"preferred_window_title": "BlueStacks App Player 3"}))
        root_patch = patch("autozombie.app.ROOT", self.path)
        root_patch.start()
        self.addCleanup(root_patch.stop)
        self.controller = Mock()
        self.target = PlayerWindow(10, 20, "BlueStacks App Player 3", r"C:\BlueStacks\HD-Player.exe")
        self.controller.backend.windows.return_value = [self.target]
        controller_patch = patch("autozombie.zoom_ui.BlueStacksZoom", return_value=self.controller)
        controller_patch.start()
        self.addCleanup(controller_patch.stop)
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = App(self.root)
        self.addCleanup(self.app.close)
        self.errors = []
        self.app.error = lambda error: self.errors.append(str(error))
        self.app.open_zoom()
        self.zoom = self.app.zoom_window
        self.zoom.window.withdraw()
        self.wait()

    def wait(self):
        deadline = time.monotonic() + 10
        while self.app.busy and time.monotonic() < deadline:
            self.root.update()
            time.sleep(0.02)
        self.assertFalse(self.app.busy)

    def test_approved_window_is_selected_and_zoom_invalidates_old_image(self):
        self.assertIn("Player 3", self.zoom.selection.get())
        self.app.set_image(Image.new("RGB", (720, 1280)))
        self.zoom.zoom("out")
        self.wait()
        self.controller.zoom.assert_called_once_with(self.target, "out")
        self.assertIsNone(self.app.image)
        self.assertIsNone(self.app.selection)
        log = json.loads((self.path / "runs/zoom/last-command.json").read_text())
        self.assertEqual(log["direction"], "out")
        self.assertFalse(log["zoom_verified"])
        self.assertEqual(self.errors, [])

    def test_missing_window_never_sends_zoom(self):
        self.zoom.selection.set("")
        self.zoom.zoom("in")
        self.controller.zoom.assert_not_called()
        self.assertEqual(len(self.errors), 1)

    def test_focus_failure_is_reported_and_does_not_write_success_log(self):
        self.controller.zoom.side_effect = ZoomError("Focus failed")
        self.zoom.zoom("in")
        self.wait()
        self.assertEqual(self.errors, ["Focus failed"])
        self.assertFalse((self.path / "runs/zoom/last-command.json").exists())

    def test_another_player_is_not_selected_automatically(self):
        self.controller.backend.windows.return_value = [PlayerWindow(11, 21, "BlueStacks App Player 2", r"C:\BlueStacks\HD-Player.exe")]
        self.zoom.refresh()
        self.wait()
        self.assertEqual(self.zoom.selection.get(), "")


if __name__ == "__main__":
    unittest.main()
