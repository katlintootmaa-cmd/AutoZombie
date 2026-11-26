"""Template locations are candidates, never authorization to attack."""

from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def template_path(folder: Path, name: str) -> Path:
    name = name.strip()
    if name.lower().endswith(".png"):
        name = name[:-4]
    reserved = {"CON", "PRN", "AUX", "NUL"} | {f"{prefix}{i}" for prefix in ("COM", "LPT") for i in range(1, 10)}
    if (not name or len(name) > 80 or name.endswith((" ", "."))
            or any(ord(c) < 32 or c in '<>:"/\\|?*' for c in name)
            or name.split(".")[0].upper() in reserved):
        raise ValueError("Enter a template name without a path or special characters, for example golden_zombie.")
    return folder / f"{name}.png"


@dataclass(frozen=True)
class Match:
    x: int
    y: int
    width: int
    height: int
    score: float

    def to_dict(self) -> dict:
        return asdict(self)


def gray(image: Image.Image) -> np.ndarray:
    return cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2GRAY)


def validate_template(image: Image.Image) -> None:
    if min(image.size) < 8:
        raise ValueError("Both sides of the template must be at least 8 pixels long.")
    if float(gray(image).std()) < 3:
        raise ValueError("The template is too uniform. Choose a distinctive icon.")


def save_template(path: Path, image: Image.Image, source_size: tuple[int, int]) -> None:
    validate_template(image)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG")
    path.with_suffix(".json").write_text(json.dumps({
        "schema_version": 1, "source_size": list(source_size),
        "purpose": "visual_candidate_only",
    }, indent=2), encoding="utf-8")


def load_template(path: Path) -> tuple[Image.Image, tuple[int, int]]:
    metadata = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
    size = metadata.get("source_size")
    if (metadata.get("schema_version") != 1 or not isinstance(size, list)
            or len(size) != 2 or any(type(v) is not int or v <= 0 for v in size)):
        raise ValueError("The template metadata is invalid. Recreate the template in AutoZombie.")
    with Image.open(path) as source:
        image = source.convert("RGB")
    validate_template(image)
    return image, tuple(size)


def locate(image: Image.Image, template: Image.Image, source_size: tuple[int, int],
           threshold: float = 0.9, max_matches: int = 30) -> list[Match]:
    if not math.isfinite(threshold) or not 0.5 <= threshold <= 1:
        raise ValueError("The detection threshold must be between 0.50 and 1.00.")
    if not 1 <= max_matches <= 100:
        raise ValueError("The result limit must be between 1 and 100.")
    if image.size != source_size:
        raise ValueError("The image resolution differs from the template's source image. Create a new template.")
    validate_template(template)
    w, h = template.size
    if w > image.width or h > image.height:
        raise ValueError("The template is larger than the image being analyzed.")
    scores = cv2.matchTemplate(gray(image), gray(template), cv2.TM_CCOEFF_NORMED)
    matches = []
    for _ in range(max_matches):
        _, score, _, (x, y) = cv2.minMaxLoc(scores)
        if not math.isfinite(score) or score < threshold:
            break
        matches.append(Match(x, y, w, h, float(score)))
        # Suppress overlapping placements of the same template.
        scores[max(0, y - h + 1):y + h, max(0, x - w + 1):x + w] = -1
    return matches
