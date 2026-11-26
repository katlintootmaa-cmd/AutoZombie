"""Supervised visual baseline for rally screen stages; never sends game inputs."""

from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from uuid import uuid4

import numpy as np
from PIL import Image

from .screen_model import DIMENSIONS, features as screen_features


LABELS = {
    "rally_list": "Rally’de loend",
    "golden_details": "Golden Zombie rally info",
    "other_rally": "Muu rally – jäta vahele",
    "squad_select": "Meeskonna valik",
    "joined": "Liitumine kinnitatud",
    "blocked": "Liitumine pole võimalik",
    "stamina_inventory": "Stamina esemete varu",
    "stamina_offer": "Stamina diamondiostu pakkumine",
    "stamina_result": "Stamina lisamise tulemus",
    "unknown": "Muu vaade / laadimine",
}
SPLITS = {"train", "eval"}


def features(image: Image.Image) -> np.ndarray:
    # Same terrain-normalised overview + march panel features as the screen model.
    image = image.convert("RGB")
    if image.size != (720, 1280):
        image = image.resize((720, 1280), Image.Resampling.BILINEAR)
    return screen_features(image)


def image_hash(image: Image.Image) -> str:
    image = image.convert("RGB")
    return hashlib.sha256(str(image.size).encode() + image.tobytes()).hexdigest()


class RallyDataset:
    def __init__(self, root: Path):
        self.root = root

    def records(self) -> list[dict]:
        path = self.root / "samples.jsonl"
        if not path.exists():
            return []
        records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        for row in records:
            if row["label"] not in LABELS or row["split"] not in SPLITS:
                raise ValueError("Õppeandmetes on tundmatu märgend või jaotus.")
            self.sample_path(row)
        return records

    def sample_path(self, row: dict) -> Path:
        path = (self.root / row["file"]).resolve()
        if not path.is_relative_to(self.root.resolve()):
            raise ValueError("Õppepildi asukoht peab jääma andmekausta sisse.")
        return path

    def new_session(self, split: str) -> str:
        if split not in SPLITS:
            raise ValueError("Vali õppe- või hindamisseanss.")
        session = uuid4().hex
        folder = self.root / session
        folder.mkdir(parents=True)
        (folder / "session.json").write_text(json.dumps({
            "split": split, "created": datetime.now(timezone.utc).isoformat(),
            "scope": "golden_zombie_only",
        }), encoding="utf-8")
        return session

    def add(self, image: Image.Image, label: str, session: str) -> dict:
        if label not in LABELS:
            raise ValueError("Vali ekraanile õige märgend.")
        if len(session) != 32 or any(c not in "0123456789abcdef" for c in session):
            raise ValueError("Alusta uut õppeseanssi.")
        folder = self.root / session
        metadata = json.loads((folder / "session.json").read_text(encoding="utf-8"))
        split = metadata["split"]
        if split not in SPLITS:
            raise ValueError("Vigane seansi jaotus.")
        digest = image_hash(image)
        records = self.records()
        if len(records) >= 500:
            raise ValueError("Õppeandmete piir on 500 pilti. Arhiveeri olemasolev andmekogu.")
        if any(row["sha256"] == digest for row in records):
            raise ValueError("Sama pilt on juba salvestatud. Võta uus näide; ära kasuta õppepilti hindamiseks.")
        row = {"session": session, "split": split, "label": label, "sha256": digest,
               "file": f"{session}/{uuid4().hex}.png", "size": list(image.size)}
        image.convert("RGB").save(self.sample_path(row))
        with (self.root / "samples.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row) + "\n")
        return row


@dataclass(frozen=True)
class Prediction:
    label: str
    distance: float | None
    reason: str
    # Stage recognition never establishes target level, stamina, slots or team readiness.
    join_allowed: bool = False


class RallyModel:
    """Multiclass ridge regression fitted from stored examples on CPU.

    Abstains when the image is far from every example of the winning stage or
    when two stages score too closely."""

    def __init__(self, vectors, labels, size, max_distance=0.25, min_margin=0.08):
        if not 0 < max_distance <= 1 or not 0 <= min_margin <= 2:
            raise ValueError("Vigased tuvastuspiirid.")
        self.vectors = np.asarray(vectors, dtype=np.float32)
        self.labels = np.asarray(labels, dtype=str)
        self.size = tuple(int(value) for value in size)
        self.max_distance = max_distance
        self.min_margin = min_margin
        if (self.vectors.ndim != 2 or self.vectors.shape[1] != DIMENSIONS
                or len(self.vectors) != len(self.labels) or len(self.labels) == 0
                or not np.isfinite(self.vectors).all()
                or any(label not in LABELS for label in self.labels)):
            raise ValueError("Vigane rally mudel.")
        self.classes = sorted(set(self.labels.tolist()))
        indices = np.asarray([self.classes.index(label) for label in self.labels])
        self.mean = self.vectors.mean(axis=0)
        self.scale = np.maximum(self.vectors.std(axis=0), 0.05)
        z = (self.vectors - self.mean) / self.scale
        targets = np.eye(len(self.classes), dtype=np.float32)[indices]
        self.priors = targets.mean(axis=0)
        self.weights = z.T @ np.linalg.solve(z @ z.T + np.eye(len(z), dtype=np.float32), targets - self.priors)

    def predict(self, image: Image.Image) -> Prediction:
        if image.size != self.size:
            return Prediction("unknown", None, "Eraldusvõime erineb õppepiltidest.")
        vector = features(image)
        scores = ((vector - self.mean) / self.scale) @ self.weights + self.priors
        ranking = np.argsort(scores)
        label = self.classes[int(ranking[-1])]
        margin = float(scores[ranking[-1]] - scores[ranking[-2]]) if len(ranking) > 1 else 1.0
        distance = float(np.sqrt(np.mean((self.vectors[self.labels == label] - vector) ** 2, axis=1)).min())
        if distance > self.max_distance:
            return Prediction("unknown", distance, "Pilt erineb õpitud näidetest liiga palju.")
        if margin < self.min_margin:
            return Prediction("unknown", distance, "Kaks ekraanietappi on liiga sarnased.")
        return Prediction(label, distance, "Visuaalne ekraanietapp; liitumise eeltingimused kontrollimata.")

    def save(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp.npz")
        np.savez_compressed(temporary, vectors=self.vectors, labels=self.labels, size=self.size,
                            max_distance=self.max_distance, min_margin=self.min_margin, version=2)
        temporary.replace(path)

    @classmethod
    def load(cls, path: Path):
        with np.load(path, allow_pickle=False) as data:
            if int(data["version"]) != 2:
                raise ValueError("Tundmatu mudeliversioon. Õpeta rally mudel uuesti.")
            return cls(data["vectors"], data["labels"], data["size"],
                       float(data["max_distance"]), float(data["min_margin"]))


def train(dataset: RallyDataset, output: Path) -> dict:
    records = dataset.records()
    training = [row for row in records if row["split"] == "train"]
    evaluation = [row for row in records if row["split"] == "eval"]
    counts = Counter(row["label"] for row in training)
    if sum(count >= 2 for count in counts.values()) < 2:
        raise ValueError("Vaja on vähemalt kahe ekraanietapi kohta kaht erinevat õppepilti.")
    if not evaluation:
        raise ValueError("Lisa ka eraldi hindamisseansi pilte; õppepilte ei hinnata iseenda peal.")
    if {r["session"] for r in training} & {r["session"] for r in evaluation}:
        raise ValueError("Õppe- ja hindamisseansid peavad olema erinevad.")
    if {r["sha256"] for r in training} & {r["sha256"] for r in evaluation}:
        raise ValueError("Õppe- ja hindamispildid kattuvad.")
    sizes = {tuple(row["size"]) for row in records}
    if len(sizes) != 1:
        raise ValueError("Kõik rally õppe- ja hindamispildid peavad olema sama eraldusvõimega.")
    vectors = []
    for row in training:
        with Image.open(dataset.sample_path(row)) as image:
            if list(image.size) != row["size"] or image_hash(image) != row["sha256"]:
                raise ValueError("Õppepilt on pärast märgistamist muutunud.")
            vectors.append(features(image))
    model = RallyModel(vectors, [row["label"] for row in training], sizes.pop())
    results = []
    for row in evaluation:
        with Image.open(dataset.sample_path(row)) as image:
            if list(image.size) != row["size"] or image_hash(image) != row["sha256"]:
                raise ValueError("Hindamispilt on pärast märgistamist muutunud.")
            prediction = model.predict(image)
        results.append({"file": row["file"], "expected": row["label"], **asdict(prediction)})
    report = {"method": "multiclass_ridge_regression_cpu", "scope": "golden_zombie_only",
              "created": datetime.now(timezone.utc).isoformat(), "training_counts": dict(counts),
              "evaluation_count": len(results),
              "correct": sum(row["label"] == row["expected"] for row in results),
              "untrained_labels": [label for label in LABELS if label not in counts],
              "weak_labels": [label for label, count in counts.items() if count < 2],
              "results": results, "automatic_joining": False}
    model.save(output)
    output.with_suffix(".json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report
