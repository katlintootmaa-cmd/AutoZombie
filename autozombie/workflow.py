"""Observe and propose a single map-hunt step. This module cannot execute inputs."""

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from .perception import Match, gray, load_template
from .screen_model import ScreenModel


SCREEN_NAMES = {"map": "World map", "map_overview": "Zoomed-out world map", "target": "Target details", "squad": "Squad selection",
                "stamina": "Stamina refill", "marching": "March underway",
                "returning": "Squad returning", "unknown": "Unknown screen"}
SLOT_BOUNDS = {1: (65, 211), 2: (220, 363), 3: (370, 513), 4: (520, 655)}
SQUAD_NAMES = {"idle": "idle", "outgoing": "attacking", "returning": "returning", "unknown": "unknown"}


def orange_pixels(rgb: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    return ((hsv[:, :, 0] >= 10) & (hsv[:, :, 0] <= 40)
            & (hsv[:, :, 1] > 100) & (hsv[:, :, 2] > 100))


def color_matches(candidate: np.ndarray, mask: np.ndarray | None) -> bool:
    return mask is None or float(orange_pixels(candidate)[mask].mean()) >= 0.85


@dataclass
class Observation:
    screen: str
    image_hash: str
    markers: dict[str, list[Match]] = field(default_factory=dict)
    squads: dict[int, str] = field(default_factory=dict)
    reason: str = ""
    learned: dict | None = None


@dataclass(frozen=True)
class Proposal:
    action: str
    explanation: str
    point: tuple[int, int] | None = None
    missing_checks: tuple[str, ...] = ()
    executed: bool = False
    execution_allowed: bool = False


class WorkflowDetector:
    def __init__(self, folder: Path):
        model_path = folder.parent.parent / "data/models/screens.npz"
        self.learned_model = ScreenModel.load(model_path) if model_path.exists() else None
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        if manifest["version"] != 1:
            raise ValueError("Unknown workflow template version.")
        self.size = tuple(manifest["source_size"])
        self.templates = {}
        for name, spec in manifest["markers"].items():
            path = (folder / spec["file"]).resolve()
            if not path.is_relative_to(folder.resolve()):
                raise ValueError("Workflow templates must be inside the template directory.")
            image, size = load_template(path)
            x1, y1, x2, y2 = spec["region"]
            threshold = spec["threshold"]
            if (size != self.size or not 0 <= x1 < x2 <= size[0] or not 0 <= y1 < y2 <= size[1]
                    or image.width > x2 - x1 or image.height > y2 - y1
                    or not 0.8 <= threshold <= 1):
                raise ValueError(f"Invalid workflow template or search area: {name}")
            gate = spec.get("color_gate")
            if gate not in {None, "orange"}:
                raise ValueError(f"Unknown color check: {name}")
            mask = orange_pixels(np.asarray(image)) if gate == "orange" else None
            if mask is not None and int(mask.sum()) < 10:
                raise ValueError(f"The template has too few orange pixels for the color check: {name}")
            self.templates[name] = (gray(image), spec["region"], threshold, mask)

    def observe(self, image: Image.Image) -> Observation:
        digest = hashlib.sha256(str(image.size).encode() + image.convert("RGB").tobytes()).hexdigest()
        if image.size != self.size:
            return Observation("unknown", digest, reason=f"Supported resolution is {self.size[0]} × {self.size[1]}.")
        array = gray(image)
        rgb = np.asarray(image.convert("RGB"))
        found = {}
        for name, (template, region, threshold, color_mask) in self.templates.items():
            x1, y1, x2, y2 = region
            scores = cv2.matchTemplate(array[y1:y2, x1:x2], template, cv2.TM_CCOEFF_NORMED)
            h, w = template.shape
            matches = []
            for _ in range(64 if color_mask is not None else 8):
                _, score, _, (x, y) = cv2.minMaxLoc(scores)
                if not np.isfinite(score) or score < threshold:
                    break
                if color_matches(rgb[y+y1:y+y1+h, x+x1:x+x1+w], color_mask):
                    matches.append(Match(x + x1, y + y1, w, h, float(score)))
                scores[max(0, y - h + 1):y + h, max(0, x - w + 1):x + w] = -1
            if matches:
                found[name] = matches
        if "stamina_title" in found:
            screen = "stamina"
        elif "squad_title" in found:
            screen = "squad"
        elif "target_title" in found:
            screen = "target"
        elif "queue_title" in found and "returning_title" in found:
            screen = "returning"
        elif "queue_title" in found:
            screen = "marching"
        elif "overview_home" in found:
            screen = "map_overview"
        elif any(name in found for name in ("goldie", "goldie_1", "map_search")):
            screen = "map"
        else:
            screen = "unknown"
        squads = {}
        if screen == "squad":
            for number, (left, right) in SLOT_BOUNDS.items():
                states = {state for state in ("idle", "outgoing", "returning")
                          if any(left <= m.x + m.width / 2 < right
                                 for m in found.get(f"squad_{state}", []))}
                squads[number] = next(iter(states)) if len(states) == 1 else "unknown"
        learned = asdict(self.learned_model.predict(image)) if self.learned_model is not None else None
        if learned is not None:
            learned["agrees_with_markers"] = learned["label"] == screen
        return Observation(screen, digest, found, squads,
                           "Candidate found by visual detection. Numeric fields still need to be read.", learned)


def center(observation: Observation, name: str):
    matches = observation.markers.get(name, [])
    if not matches:
        return None
    match = max(matches, key=lambda m: m.score)
    return (match.x + match.width // 2, match.y + match.height // 2)


def propose(observation: Observation, preferred_squad: int = 1) -> Proposal:
    if preferred_squad not in SLOT_BOUNDS:
        raise ValueError("Squad number must be between 1 and 4.")
    screen = observation.screen
    if screen == "stamina":
        return Proposal("inspect_stamina", "Read the stamina, item inventory and selected quantity. Use 10- or 50-stamina items as needed. The only allowed prices are 300 and 500 diamonds.",
                        missing_checks=("current stamina and cost of the next action", "item inventory and selected quantity", "price and diamond balance"))
    if screen == "returning":
        return Proposal("wait_return", "The squad is returning. Wait for it to become idle and verify the battle result separately.")
    if screen == "marching":
        return Proposal("wait_march", "The march is underway. Check the battle result and wait for the squad to become idle.")
    if screen == "squad":
        state = observation.squads.get(preferred_squad, "unknown")
        if state in {"outgoing", "returning"}:
            return Proposal("wait_squad", f"Selected squad {preferred_squad} is {SQUAD_NAMES[state]}. Wait until it becomes idle.")
        if state != "idle":
            return Proposal("pause", "Could not confirm that the selected squad is idle.", missing_checks=("squad readiness",))
        if "get_stamina_button" in observation.markers:
            return Proposal("open_stamina", "Stamina is too low. The next proposed step is to open the stamina window.",
                            center(observation, "get_stamina_button"), ("verify the stamina refill screen",))
        if "march_button" not in observation.markers:
            return Proposal("pause", "An idle squad was found, but the March button could not be identified.")
        return Proposal("review_dispatch", f"Squad {preferred_squad} appears idle. Check the target, selected squad and stamina cost before dispatching.",
                        center(observation, "march_button"),
                        ("Golden Zombie type and allowed level", "selected squad", "available stamina and attack cost"))
    if screen == "target":
        point = center(observation, "attack_button")
        if point:
            return Proposal("open_squad", "Found the target details and Attack button. The next proposed step is to open squad selection.",
                            point, ("Golden Zombie type and allowed level", "stamina cost of the attack"))
        return Proposal("pause", "Found the target details screen. The Attack button location still needs verification.")
    if screen in {"map", "map_overview"}:
        point = (center(observation, "overview_goldie") if screen == "map_overview" else
                 center(observation, "goldie_1") or center(observation, "goldie"))
        if point:
            return Proposal("inspect_target", "Found a candidate that resembles the zombie template. Open the details to check its type and level.",
                            point, ("target type and level",))
        return Proposal("search_target", "The map was detected, but no matching zombie was found. Check another area or add more examples.")
    return Proposal("pause", observation.reason or "Unknown screen. Stop and check the game.")


TRANSITIONS = {
    "map": {"map", "map_overview", "target", "marching", "returning"},
    "map_overview": {"map_overview", "map", "target", "marching", "returning"},
    "target": {"target", "map", "map_overview", "squad"},
    "squad": {"squad", "stamina", "marching", "returning", "map", "map_overview", "target"},
    "stamina": {"stamina", "squad", "map", "map_overview", "marching", "returning"},
    "marching": {"marching", "returning", "map", "map_overview", "target", "squad", "stamina"},
    "returning": {"returning", "map", "map_overview", "target", "squad", "marching", "stamina"},
}


class DryRunSession:
    def __init__(self):
        self.last_screen = None
        self.last_hash = None
        self.step = 0
        self.paused = False

    def inspect(self, observation: Observation, preferred_squad: int = 1) -> dict:
        proposal = propose(observation, preferred_squad)
        repeated = observation.image_hash == self.last_hash
        unexpected = (self.last_screen in TRANSITIONS and observation.screen != "unknown"
                      and observation.screen not in TRANSITIONS[self.last_screen])
        if unexpected:
            self.paused = True
        if self.paused:
            proposal = Proposal("pause", "Unexpected screen sequence. Check for missing steps or start a new simulation.")
        if not repeated:
            self.step += 1
        result = {"mode": "dry-run", "step": self.step, "repeated_frame": repeated,
                  "previous_screen": self.last_screen, "unexpected_transition": unexpected,
                  "observation": asdict(observation), "proposal": asdict(proposal)}
        self.last_screen, self.last_hash = observation.screen, observation.image_hash
        return result


def replay(detector: WorkflowDetector, captures: Path, output: Path, preferred_squad: int = 1) -> dict:
    session = DryRunSession()
    results = []
    for path in sorted(captures.glob("*.png")):
        with Image.open(path) as image:
            result = session.inspect(detector.observe(image), preferred_squad)
        result["file"] = path.name
        results.append(result)
    report = {"created": datetime.now(timezone.utc).isoformat(), "mode": "dry-run",
              "note": "Saved screenshot order can contain missing steps. This is not independent validation.",
              "frame_count": len(results), "results": results}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report
