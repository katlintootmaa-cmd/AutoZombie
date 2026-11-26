import os
from pathlib import Path
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import patch

from PIL import Image

from autozombie.app import App


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(os.environ.get("AUTOZOMBIE_GUI_TESTS") == "1", "Set AUTOZOMBIE_GUI_TESTS=1 for Tk UI tests")
class WorkflowUiTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = App(self.root)
        self.addCleanup(self.app.close)
        self.app.open_workflow()
        self.workflow = self.app.workflow_window
        self.workflow.window.withdraw()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workflow.root = Path(self.temp.name)
        self.errors = []
        self.app.error = lambda error: self.errors.append(str(error))

    def wait(self):
        deadline = time.monotonic() + 10
        while self.app.busy and time.monotonic() < deadline:
            self.root.update()
            time.sleep(0.02)
        self.assertFalse(self.app.busy)
        self.assertEqual(self.errors, [])

    def test_unknown_image_pauses_and_writes_dry_run_result_without_adb(self):
        self.app.set_image(Image.new("RGB", (720, 1280)))
        with patch("autozombie.workflow_ui.Adb", side_effect=AssertionError("Offline simulation must not access a device")):
            self.workflow.inspect(False)
            self.wait()
        self.assertIn("Tundmatu vaade", self.workflow.text.get("1.0", "end"))
        self.assertTrue((self.workflow.root / "runs/workflow/last-observation.json").exists())

    def test_recognized_squad_and_repeated_frame(self):
        path = ROOT / "data/captures/20261113T125148_603757Z.png"
        if not path.exists():
            self.skipTest("Local screenshots are not distributed with the source")
        with Image.open(path) as image:
            self.app.set_image(image.convert("RGB"))
        self.workflow.inspect(False)
        self.wait()
        content = self.workflow.text.get("1.0", "end")
        self.assertIn("tuleb tagasi", content)
        self.assertIn("Oota", content)
        self.workflow.inspect(False)
        self.wait()
        self.assertIn("Sama pilt", self.workflow.text.get("1.0", "end"))
        self.workflow.reset()
        self.assertEqual(self.workflow.session.step, 0)


if __name__ == "__main__":
    unittest.main()
