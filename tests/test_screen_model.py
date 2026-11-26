from dataclasses import asdict
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image, ImageDraw

from autozombie.screen_model import ScreenModel, digest, read_examples, train_screen_model


class ScreenModelTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "data/screen-training").mkdir(parents=True)
        self.manifest = self.root / "data/screen-training/labels.json"
        self.rows = []
        for label, color in (("map", "#237934"), ("stamina", "#dba958")):
            for index, split in enumerate(("train", "train", "eval")):
                image = Image.new("RGB", (720, 1280), color)
                ImageDraw.Draw(image).rectangle((50 + index * 10, 300, 100 + index * 10, 360), fill="white")
                file = f"data/{label}-{index}.png"
                image.save(self.root / file)
                self.rows.append({"file": file, "label": label, "group": split + "_passage",
                                  "split": split, "sha256": digest(image)})
        self.write_manifest()

    def write_manifest(self):
        self.manifest.write_text(json.dumps({"schema_version": 1, "rows": self.rows}), encoding="utf-8")

    def test_trained_weights_roundtrip_and_held_out_evaluation(self):
        report = train_screen_model(self.root)
        self.assertEqual(report["training_count"], 4)
        self.assertEqual(report["evaluation_count"], 2)
        self.assertEqual(report["correct"], 2)
        model = ScreenModel.load(self.root / "data/models/screens.npz")
        for label in ("map", "stamina"):
            with Image.open(self.root / f"data/{label}-2.png") as image:
                prediction = model.predict(image)
            self.assertEqual(prediction.label, label)
            self.assertTrue(prediction.advisory_only)
            self.assertFalse(prediction.execution_allowed)

    def test_training_and_evaluation_cannot_share_a_passage(self):
        self.rows[2]["group"] = "train_passage"
        self.write_manifest()
        with self.assertRaises(ValueError):
            read_examples(self.root, self.manifest)

    def test_duplicate_image_cannot_be_used_as_a_test(self):
        self.rows[2]["file"] = self.rows[0]["file"]
        self.rows[2]["sha256"] = self.rows[0]["sha256"]
        self.write_manifest()
        with self.assertRaises(ValueError):
            read_examples(self.root, self.manifest)

    def test_changed_image_is_rejected(self):
        Image.new("RGB", (720, 1280), "black").save(self.root / self.rows[0]["file"])
        with self.assertRaises(ValueError):
            read_examples(self.root, self.manifest)

    def test_no_evaluation_means_no_model_is_written(self):
        for row in self.rows:
            row["split"] = "train"
        self.write_manifest()
        with self.assertRaises(ValueError):
            train_screen_model(self.root)
        self.assertFalse((self.root / "data/models/screens.npz").exists())

    def test_wrong_resolution_abstains(self):
        train_screen_model(self.root)
        model = ScreenModel.load(self.root / "data/models/screens.npz")
        prediction = model.predict(Image.new("RGB", (1280, 720)))
        self.assertTrue(prediction.abstained)
        self.assertEqual(prediction.label, "unknown")
        self.assertFalse(asdict(prediction)["execution_allowed"])


if __name__ == "__main__":
    unittest.main()
