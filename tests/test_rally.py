import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image, ImageDraw

from autozombie.rally import RallyDataset, RallyModel, train


def screen(label, variant):
    image = Image.new("RGB", (120, 200), "#183559" if label == "golden_details" else "#74311c")
    draw = ImageDraw.Draw(image)
    draw.rectangle((10 + variant, 20, 55 + variant, 60), fill="gold" if label == "golden_details" else "white")
    return image


class RallyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.dataset = RallyDataset(self.root / "dataset")
        self.model_path = self.root / "models" / "rally.npz"

    def populated(self):
        session = self.dataset.new_session("train")
        for label in ("golden_details", "other_rally"):
            for variant in (0, 1):
                self.dataset.add(screen(label, variant), label, session)
        evaluation = self.dataset.new_session("eval")
        for label in ("golden_details", "other_rally"):
            self.dataset.add(screen(label, 2), label, evaluation)

    def test_learns_stages_and_evaluates_different_session(self):
        self.populated()
        report = train(self.dataset, self.model_path)
        self.assertEqual(report["evaluation_count"], 2)
        self.assertEqual(report["correct"], 2)
        self.assertFalse(report["automatic_joining"])
        self.assertIn("squad_select", report["untrained_labels"])
        model = RallyModel.load(self.model_path)
        result = model.predict(screen("other_rally", 3))
        self.assertEqual(result.label, "other_rally")
        self.assertFalse(result.join_allowed)
        self.assertFalse(model.predict(screen("golden_details", 3)).join_allowed)

    def test_unseen_view_abstains(self):
        self.populated()
        train(self.dataset, self.model_path)
        model = RallyModel.load(self.model_path)
        self.assertEqual(model.predict(Image.new("RGB", (120, 200), "magenta")).label, "unknown")
        self.assertEqual(model.predict(screen("golden_details", 0).resize((60, 100))).label, "unknown")

    def test_duplicate_cannot_leak_into_evaluation(self):
        training = self.dataset.new_session("train")
        evaluation = self.dataset.new_session("eval")
        image = screen("golden_details", 0)
        self.dataset.add(image, "golden_details", training)
        with self.assertRaises(ValueError):
            self.dataset.add(image, "golden_details", evaluation)
        self.assertEqual(len(self.dataset.records()), 1)

    def test_incomplete_dataset_does_not_create_model(self):
        with self.assertRaises(ValueError):
            train(self.dataset, self.model_path)
        self.assertFalse(self.model_path.exists())

    def test_evaluation_is_required(self):
        session = self.dataset.new_session("train")
        for label in ("golden_details", "other_rally"):
            for variant in (0, 1):
                self.dataset.add(screen(label, variant), label, session)
        with self.assertRaises(ValueError):
            train(self.dataset, self.model_path)

    def test_conflicting_labels_abstain(self):
        from autozombie.rally import features
        image = screen("golden_details", 0)
        vector = features(image)
        model = RallyModel([vector, vector], ["golden_details", "other_rally"], image.size)
        self.assertEqual(model.predict(image).label, "unknown")

    def test_tampered_training_image_is_rejected(self):
        self.populated()
        row = self.dataset.records()[0]
        Image.new("RGB", (120, 200), "black").save(self.dataset.sample_path(row))
        with self.assertRaises(ValueError):
            train(self.dataset, self.model_path)

    def test_manifest_paths_must_stay_in_dataset(self):
        self.populated()
        path = self.dataset.root / "samples.jsonl"
        rows = self.dataset.records()
        rows[0]["file"] = "../../outside.png"
        path.write_text("\n".join(json.dumps(row) for row in rows), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.dataset.records()


if __name__ == "__main__":
    unittest.main()
