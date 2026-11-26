"""Locally trained screen-state classifier. Predictions never authorize actions."""

from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time

import cv2
import numpy as np
from PIL import Image


CLASSES = ("unknown", "map", "map_overview", "target", "squad", "stamina", "marching", "returning", "rally")
FEATURE_VERSION = 3
# High-resolution grayscale crops of the march queue panel. Marching and returning
# differ only in the status line, and an idle map shows "0/4" in the counter.
STATUS_BOX, STATUS_SIZE, STATUS_REPEAT = (75, 285, 250, 322), (48, 10), 3
COUNTER_BOX, COUNTER_SIZE, COUNTER_REPEAT = (185, 245, 245, 280), (16, 10), 6
DIMENSIONS = (24 * 40 * 3 + 16 * 24 * 3 + 20 * 32 * 3
              + STATUS_SIZE[0] * STATUS_SIZE[1] * STATUS_REPEAT
              + COUNTER_SIZE[0] * COUNTER_SIZE[1] * COUNTER_REPEAT)


def digest(image: Image.Image) -> str:
    return hashlib.sha256(str(image.size).encode() + image.convert("RGB").tobytes()).hexdigest()


def _gray_crop(image: Image.Image, box, size, repeat: int) -> np.ndarray:
    crop = image.convert("L").crop(box).resize(size, Image.Resampling.BILINEAR)
    return np.repeat(np.asarray(crop, dtype=np.float32).ravel() / 255, repeat)


def features(image: Image.Image) -> np.ndarray:
    image = image.convert("RGB")
    panel = [_gray_crop(image, STATUS_BOX, STATUS_SIZE, STATUS_REPEAT),
             _gray_crop(image, COUNTER_BOX, COUNTER_SIZE, COUNTER_REPEAT)]
    # Terrain colour varies between water and grass. Suppress that variation
    # without changing text, white dialog panels or the orange target icons.
    rgb = np.array(image)
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    terrain = ((hsv[:, :, 0] >= 35) & (hsv[:, :, 0] <= 100)
               & (hsv[:, :, 1] > 40) & (hsv[:, :, 2] > 45))
    rgb[terrain] = (45, 80, 65)
    image = Image.fromarray(rgb)
    regions = [(image, (24, 40)), (image.crop((0, 200, 320, 640)), (16, 24)),
               (image.crop((90, 220, 630, 1080)), (20, 32))]
    overview = np.concatenate([np.asarray(region.resize(size, Image.Resampling.BILINEAR), dtype=np.float32).ravel()
                               for region, size in regions]) / 255
    return np.concatenate([overview, *panel])


@dataclass(frozen=True)
class ScreenPrediction:
    label: str
    raw_label: str
    distance: float | None
    margin: float | None
    abstained: bool
    reason: str
    advisory_only: bool = True
    execution_allowed: bool = False


class ScreenModel:
    def __init__(self, weights, mean, scale, priors, labels, examples, example_labels,
                 max_distance=0.25, min_margin=0.08):
        self.weights = np.asarray(weights, dtype=np.float32)
        self.mean = np.asarray(mean, dtype=np.float32)
        self.scale = np.asarray(scale, dtype=np.float32)
        self.priors = np.asarray(priors, dtype=np.float32)
        self.labels = np.asarray(labels, dtype=str)
        self.examples = np.asarray(examples, dtype=np.float32)
        self.example_labels = np.asarray(example_labels, dtype=np.int32)
        self.max_distance, self.min_margin = max_distance, min_margin
        dimensions = DIMENSIONS
        arrays = (self.weights, self.mean, self.scale, self.priors, self.examples)
        if (self.weights.shape != (dimensions, len(self.labels))
                or self.mean.shape != (dimensions,) or self.scale.shape != (dimensions,)
                or self.priors.shape != (len(self.labels),) or len(self.labels) < 2
                or self.examples.ndim != 2 or self.examples.shape[1] != dimensions
                or self.example_labels.shape != (len(self.examples),)
                or len(self.examples) < 2 or (self.scale <= 0).any()
                or any(not np.isfinite(array).all() for array in arrays)
                or any(label not in CLASSES for label in self.labels)
                or len(set(self.labels)) != len(self.labels)
                or set(self.example_labels) != set(range(len(self.labels)))
                or not 0 < max_distance <= 1 or not 0 <= min_margin <= 2):
            raise ValueError("Invalid screen model.")

    def predict(self, image: Image.Image) -> ScreenPrediction:
        if image.size != (720, 1280):
            return ScreenPrediction("unknown", "unknown", None, None, True, "The model currently supports 720 × 1280 screenshots.")
        vector = features(image)
        scores = ((vector - self.mean) / self.scale) @ self.weights + self.priors
        ranking = np.argsort(scores)
        index = int(ranking[-1])
        label = str(self.labels[index])
        margin = float(scores[index] - scores[ranking[-2]])
        distances = np.sqrt(np.mean((self.examples[self.example_labels == index] - vector) ** 2, axis=1))
        distance = float(distances.min())
        if distance > self.max_distance or margin < self.min_margin:
            return ScreenPrediction("unknown", label, distance, margin, True,
                                    "The image differs too much from the training examples or the class scores are too close.")
        return ScreenPrediction(label, label, distance, margin, False,
                                "The model predicts a screen type. Attack and purchase requirements still need verification.")

    def save(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp.npz")
        np.savez_compressed(temporary, version=1, feature_version=FEATURE_VERSION, weights=self.weights,
            mean=self.mean, scale=self.scale, priors=self.priors, labels=self.labels, examples=self.examples,
            example_labels=self.example_labels, max_distance=self.max_distance, min_margin=self.min_margin)
        temporary.replace(path)

    @classmethod
    def load(cls, path: Path):
        with np.load(path, allow_pickle=False) as data:
            if int(data["version"]) != 1 or int(data["feature_version"]) != FEATURE_VERSION:
                raise ValueError("Unknown screen model or feature version.")
            return cls(data["weights"], data["mean"], data["scale"], data["priors"], data["labels"],
                       data["examples"], data["example_labels"], float(data["max_distance"]), float(data["min_margin"]))


def read_examples(root: Path, manifest: Path):
    metadata = json.loads(manifest.read_text(encoding="utf-8"))
    if metadata.get("schema_version") != 1:
        raise ValueError("Unknown training label version.")
    rows = metadata["rows"]
    groups, hashes, examples = {}, set(), []
    for row in rows:
        if row["label"] not in CLASSES or row["split"] not in {"train", "eval"}:
            raise ValueError("Unknown training class or dataset split.")
        if groups.setdefault(row["group"], row["split"]) != row["split"]:
            raise ValueError("Each playthrough must belong to either training or evaluation.")
        path = (root / row["file"]).resolve()
        if not path.is_relative_to((root / "data").resolve()):
            raise ValueError("The training image must be in the project's data directory.")
        with Image.open(path) as image:
            image = image.convert("RGB")
            checksum = digest(image)
            if image.size != (720, 1280) or checksum != row["sha256"]:
                raise ValueError("The training image's contents or size changed after labeling.")
            if checksum in hashes:
                raise ValueError("Training and evaluation datasets must use different images.")
            hashes.add(checksum)
            examples.append(features(image))
    if not rows:
        raise ValueError("No labeled training images found.")
    return rows, np.asarray(examples, dtype=np.float32)


def train_screen_model(root: Path, manifest: Path | None = None, output: Path | None = None) -> dict:
    started = time.perf_counter()
    manifest = manifest or root / "data/screen-training/labels.json"
    output = output or root / "data/models/screens.npz"
    rows, all_vectors = read_examples(root, manifest)
    training = np.asarray([row["split"] == "train" for row in rows])
    evaluation = ~training
    if int(training.sum()) < 2 or not evaluation.any():
        raise ValueError("Provide training images and a separate evaluation playthrough.")
    labels = sorted({row["label"] for row in rows if row["split"] == "train"})
    if len(labels) < 2:
        raise ValueError("Training requires at least two screen classes.")
    x = all_vectors[training]
    indices = np.asarray([labels.index(row["label"]) for row in rows if row["split"] == "train"], dtype=np.int32)
    mean = x.mean(axis=0)
    scale = np.maximum(x.std(axis=0), 0.05)
    z = (x - mean) / scale
    targets = np.eye(len(labels), dtype=np.float32)[indices]
    priors = targets.mean(axis=0)
    # Multiclass ridge regression, solved in the small sample space on CPU.
    weights = z.T @ np.linalg.solve(z @ z.T + np.eye(len(z), dtype=np.float32), targets - priors)
    model = ScreenModel(weights, mean, scale, priors, labels, x, indices)
    results = []
    for row in (row for row in rows if row["split"] == "eval"):
        with Image.open(root / row["file"]) as image:
            prediction = model.predict(image)
        results.append({"file": row["file"], "expected": row["label"], **asdict(prediction)})
    counts = Counter(row["label"] for row in rows if row["split"] == "train")
    per_class = {}
    for label in CLASSES:
        subset = [row for row in results if row["expected"] == label]
        per_class[label] = {"training_count": counts[label], "evaluation_count": len(subset),
                            "correct": sum(row["label"] == label for row in subset)}
    report = {"created": datetime.now(timezone.utc).isoformat(), "method": "multiclass_ridge_regression_cpu",
              "feature_version": FEATURE_VERSION, "training_count": int(training.sum()),
              "evaluation_count": len(results), "correct": sum(row["label"] == row["expected"] for row in results),
              "raw_correct": sum(row["raw_label"] == row["expected"] for row in results),
              "abstained": sum(row["abstained"] for row in results), "per_class": per_class,
              "unvalidated_classes": [label for label in labels if per_class[label]["evaluation_count"] == 0],
              "untrained_classes": [label for label in CLASSES if label not in labels],
              "elapsed_seconds": round(time.perf_counter() - started, 3), "results": results,
              "manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
              "advisory_only": True, "automatic_attacks": False, "automatic_purchases": False,
              "limitations": "Small visually reviewed dataset from one account. Passages are separated, but not independent deployments. No confidence calibration or numerical field recognition."}
    model.save(output)
    output.with_suffix(".json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report
