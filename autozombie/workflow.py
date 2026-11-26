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


SCREEN_NAMES = {"map": "Maailmakaart", "map_overview": "Välja suumitud maailmakaart", "target": "Sihtmärgi info", "squad": "Meeskonna valik",
                "stamina": "Stamina lisamine", "marching": "Marss on väljas",
                "returning": "Meeskond tuleb tagasi", "unknown": "Tundmatu vaade"}
SLOT_BOUNDS = {1: (65, 211), 2: (220, 363), 3: (370, 513), 4: (520, 655)}
SQUAD_NAMES = {"idle": "vaba", "outgoing": "ründab", "returning": "tuleb tagasi", "unknown": "teadmata"}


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
            raise ValueError("Tundmatu töövoo mallide versioon.")
        self.size = tuple(manifest["source_size"])
        self.templates = {}
        for name, spec in manifest["markers"].items():
            path = (folder / spec["file"]).resolve()
            if not path.is_relative_to(folder.resolve()):
                raise ValueError("Töövoo mall peab asuma mallikaustas.")
            image, size = load_template(path)
            x1, y1, x2, y2 = spec["region"]
            threshold = spec["threshold"]
            if (size != self.size or not 0 <= x1 < x2 <= size[0] or not 0 <= y1 < y2 <= size[1]
                    or image.width > x2 - x1 or image.height > y2 - y1
                    or not 0.8 <= threshold <= 1):
                raise ValueError(f"Vigane töövoo mall või otsingupiirkond: {name}")
            gate = spec.get("color_gate")
            if gate not in {None, "orange"}:
                raise ValueError(f"Tundmatu värvikontroll: {name}")
            mask = orange_pixels(np.asarray(image)) if gate == "orange" else None
            if mask is not None and int(mask.sum()) < 10:
                raise ValueError(f"Värvikontrolli mallis pole piisavalt oranže piksleid: {name}")
            self.templates[name] = (gray(image), spec["region"], threshold, mask)

    def observe(self, image: Image.Image) -> Observation:
        digest = hashlib.sha256(str(image.size).encode() + image.convert("RGB").tobytes()).hexdigest()
        if image.size != self.size:
            return Observation("unknown", digest, reason=f"Toetatud eraldusvõime on {self.size[0]} × {self.size[1]}.")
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
                           "Visuaalne töövoo kandidaat; arvulised väljad on veel lugemata.", learned)


def center(observation: Observation, name: str):
    matches = observation.markers.get(name, [])
    if not matches:
        return None
    match = max(matches, key=lambda m: m.score)
    return (match.x + match.width // 2, match.y + match.height // 2)


def propose(observation: Observation, preferred_squad: int = 1) -> Proposal:
    if preferred_squad not in SLOT_BOUNDS:
        raise ValueError("Meeskonna number peab olema 1–4.")
    screen = observation.screen
    if screen == "stamina":
        return Proposal("inspect_stamina", "Loe stamina, esemete varu ja valitud kogus. Vajadusel kasuta 10/50 esemeid; ostuhind võib olla ainult 300 või 500.",
                        missing_checks=("stamina ja järgmise tegevuse vajadus", "esemete varu ja valitud kogus", "ostuhind ning diamondide saldo"))
    if screen == "returning":
        return Proposal("wait_return", "Meeskond on tagasi teel. Oota tegeliku vaba oleku kinnitamist; võitu sellest ei järeldata.")
    if screen == "marching":
        return Proposal("wait_march", "Marss on väljas. Jälgi tulemust ja meeskonna vabanemist; järjekord ei kinnita võitu.")
    if screen == "squad":
        state = observation.squads.get(preferred_squad, "unknown")
        if state in {"outgoing", "returning"}:
            return Proposal("wait_squad", f"Valitud meeskond {preferred_squad} {SQUAD_NAMES[state]}. Oota selle vabanemist.")
        if state != "idle":
            return Proposal("pause", "Valitud meeskonna vaba olek pole üheselt tuvastatud.", missing_checks=("meeskonna valmisolek",))
        if "get_stamina_button" in observation.markers:
            return Proposal("open_stamina", "Staminat ei piisa. Järgmine kavandatud samm on staminaakna avamine.",
                            center(observation, "get_stamina_button"), ("stamina lisamise vaate kontroll",))
        if "march_button" not in observation.markers:
            return Proposal("pause", "Vaba meeskond leiti, kuid teelesaatmise nuppu ei tuvastatud.")
        return Proposal("review_dispatch", f"Meeskond {preferred_squad} näib vaba. Enne saatmist kontrolli sihtmärki, valitud meeskonda ja stamina hinda.",
                        center(observation, "march_button"),
                        ("Golden Zombie tüüp ja lubatud tase", "tegelikult valitud meeskond", "stamina ning rünnaku hind"))
    if screen == "target":
        point = center(observation, "attack_button")
        if point:
            return Proposal("open_squad", "Sihtmärgi infovaade ja rünnakunupp leiti. Järgmine kavandatud samm on meeskonnavaate avamine.",
                            point, ("Golden Zombie tüüp ja lubatud tase", "rünnaku stamina hind"))
        return Proposal("pause", "Infovaade leiti, kuid rünnakunupu asukoht pole kinnitatud.")
    if screen in {"map", "map_overview"}:
        point = (center(observation, "overview_goldie") if screen == "map_overview" else
                 center(observation, "goldie_1") or center(observation, "goldie"))
        if point:
            return Proposal("inspect_target", "Leiti õpetatud zombiga sarnane kandidaat. Ava info, et kontrollida tüüpi ja taset.",
                            point, ("sihtmärgi tüüp ja tase",))
        return Proposal("search_target", "Kaart tuvastati, kuid sobivat zombikandidaati ei leitud. Vaja on teist kaardiala või rohkem näiteid.")
    return Proposal("pause", observation.reason or "Tundmatu vaade. Peatu ja kontrolli ekraani.")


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
            proposal = Proposal("pause", "Vaadete järjekord on ootamatu. Kontrolli puuduvaid samme või alusta uut simulatsiooni.")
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
