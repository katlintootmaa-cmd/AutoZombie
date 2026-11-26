import os
from pathlib import Path
import tempfile
import tkinter as tk
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from autozombie.app import App
from autozombie.perception import load_template


@unittest.skipUnless(os.environ.get("AUTOZOMBIE_GUI_TESTS") == "1", "Set AUTOZOMBIE_GUI_TESTS=1 for Tk UI tests")
class TemplateUiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root_path = Path(self.temp.name)
        self.patch = patch("autozombie.app.ROOT", self.root_path)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = App(self.root)
        self.addCleanup(self.app.close)
        # A withdrawn Tk window has no real canvas layout. Supply the display
        # geometry explicitly while keeping the actual rendering and bindings.
        for name, value in (("winfo_width", 900), ("winfo_height", 500)):
            geometry = patch.object(self.app.canvas, name, return_value=value)
            geometry.start()
            self.addCleanup(geometry.stop)
        self.errors = []
        self.app.error = lambda exc: self.errors.append(str(exc))
        self.root.update_idletasks()
        image = Image.fromarray(np.random.default_rng(31).integers(0, 256, (1280, 720, 3), dtype=np.uint8))
        self.app.set_image(image)
        self.app.render()

    def select(self):
        ox, oy = self.app.origin
        width, height = self.app.display_size
        start = SimpleNamespace(x=ox + width // 3, y=oy + height // 3)
        finish = SimpleNamespace(x=ox + width * 2 // 3, y=oy + height // 2)
        self.app.begin_selection(start)
        self.app.move_selection(finish)
        self.app.end_selection(finish)

    def test_drag_preview_save_and_reload(self):
        self.select()
        self.assertIsNotNone(self.app.selection)
        self.assertIsNotNone(self.app.preview_photo)
        self.assertIn("Valitud", self.app.selection_info.get())
        expected = self.app.image.crop(self.app.selection)
        with patch("autozombie.app.simpledialog.askstring", return_value="zombi_ä"):
            self.app.crop()
        path = self.root_path / "assets/templates/zombi_ä.png"
        template, size = load_template(path)
        self.assertEqual(template.tobytes(), expected.tobytes())
        self.assertEqual(size, self.app.image.size)
        self.assertEqual(self.app.template.get(), path.name)
        self.assertEqual(self.errors, [])

    def test_missing_selection_explains_drag_without_opening_dialog(self):
        with patch("autozombie.app.simpledialog.askstring") as dialog:
            self.app.crop()
        dialog.assert_not_called()
        self.assertIn("hiirenuppu", self.app.status.get())
        self.assertFalse((self.root_path / "assets").exists())

    def test_cancelled_dialog_and_declined_overwrite_preserve_template(self):
        self.select()
        with patch("autozombie.app.simpledialog.askstring", return_value=None):
            self.app.crop()
        self.assertFalse((self.root_path / "assets").exists())
        with patch("autozombie.app.simpledialog.askstring", return_value="icon"):
            self.app.crop()
        path = self.root_path / "assets/templates/icon.png"
        original = path.read_bytes()
        self.app.selection = (0, 0, 20, 20)
        with patch("autozombie.app.simpledialog.askstring", return_value="icon"), patch(
                "autozombie.app.messagebox.askyesno", return_value=False):
            self.app.crop()
        self.assertEqual(path.read_bytes(), original)

    def test_clicking_outside_picture_does_not_create_selection(self):
        self.app.begin_selection(SimpleNamespace(x=-1, y=-1))
        self.assertIsNone(self.app.drag)
        self.assertIsNone(self.app.selection)

    def test_too_small_selection_is_rejected_before_name_prompt(self):
        self.app.selection = (0, 0, 2, 2)
        with patch("autozombie.app.simpledialog.askstring") as dialog:
            self.app.crop()
        dialog.assert_not_called()
        self.assertEqual(len(self.errors), 1)


if __name__ == "__main__":
    unittest.main()
