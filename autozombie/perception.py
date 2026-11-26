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
        raise ValueError("Anna mallile nimi ilma kaustatee ja erimärkideta, näiteks golden_zombie.")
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
        raise ValueError("Malli mõlemad küljed peavad olema vähemalt 8 pikslit.")
    if float(gray(image).std()) < 3:
        raise ValueError("Mall on liiga ühevärviline. Vali eristuva kujuga ikoon.")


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
        raise ValueError("Malli metaandmed on vigased. Loo mall rakenduses uuesti.")
    with Image.open(path) as source:
        image = source.convert("RGB")
    validate_template(image)
    return image, tuple(size)


def locate(image: Image.Image, template: Image.Image, source_size: tuple[int, int],
           threshold: float = 0.9, max_matches: int = 30) -> list[Match]:
    if not math.isfinite(threshold) or not 0.5 <= threshold <= 1:
        raise ValueError("Tuvastuslävend peab jääma vahemikku 0.50–1.00.")
    if not 1 <= max_matches <= 100:
        raise ValueError("Tulemuste ülempiir peab jääma vahemikku 1–100.")
    if image.size != source_size:
        raise ValueError("Pildi eraldusvõime erineb malli lähtepildist. Loo uus mall.")
    validate_template(template)
    w, h = template.size
    if w > image.width or h > image.height:
        raise ValueError("Mall on analüüsitavast pildist suurem.")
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
