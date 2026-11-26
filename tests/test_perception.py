import tempfile
from pathlib import Path
import unittest

import numpy as np
from PIL import Image

from autozombie.perception import load_template, locate, save_template, template_path


class PerceptionTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(42)
        self.template = Image.fromarray(rng.integers(0, 256, (16, 16, 3), dtype=np.uint8))
        self.image = Image.new("RGB", (160, 100), (35, 45, 55))

    def test_locates_two_distinct_candidates_without_duplicate_boxes(self):
        self.image.paste(self.template, (20, 30))
        self.image.paste(self.template, (95, 60))
        matches = locate(self.image, self.template, self.image.size, 0.99)
        self.assertEqual({(m.x, m.y) for m in matches}, {(20, 30), (95, 60)})

    def test_negative_image_has_no_candidates(self):
        self.assertEqual(locate(self.image, self.template, self.image.size), [])

    def test_rejects_changed_resolution(self):
        with self.assertRaises(ValueError):
            locate(self.image.resize((320, 200)), self.template, self.image.size)

    def test_rejects_blank_template(self):
        with self.assertRaises(ValueError):
            locate(self.image, Image.new("RGB", (16, 16)), self.image.size)

    def test_rejects_invalid_thresholds(self):
        for threshold in (float("nan"), float("inf"), 0.1, 1.1):
            with self.subTest(threshold=threshold), self.assertRaises(ValueError):
                locate(self.image, self.template, self.image.size, threshold)

    def test_unicode_path_and_metadata_roundtrip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "zombi_ä.png"
            save_template(path, self.template, self.image.size)
            template, size = load_template(path)
            self.assertEqual(size, self.image.size)
            self.assertEqual(template.tobytes(), self.template.tobytes())
            path.with_suffix(".json").write_text('{"schema_version": 1, "source_size": [true, 100]}')
            with self.assertRaises(ValueError):
                load_template(path)

    def test_template_name_cannot_be_a_path_or_reserved_windows_name(self):
        for name in ("", "../mall", "a/b", "a\\b", "CON", "nul.png", "COM1.data", "mall.", "a:b"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                template_path(Path("templates"), name)
        self.assertEqual(template_path(Path("templates"), " zombi_ä.PNG "), Path("templates/zombi_ä.png"))

    def test_save_creates_template_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "new" / "templates" / "icon.png"
            save_template(path, self.template, self.image.size)
            template, size = load_template(path)
            self.assertEqual(size, self.image.size)
            self.assertEqual(template.tobytes(), self.template.tobytes())


if __name__ == "__main__":
    unittest.main()
