"""Squad preference for the user's simplified current-map hunting loop."""

from dataclasses import asdict, dataclass
import json
from pathlib import Path


@dataclass(frozen=True)
class PlayerStyle:
    fill_unused_squads: bool = True

    def __post_init__(self):
        if type(self.fill_unused_squads) is not bool:
            raise ValueError("player_style.fill_unused_squads must be true or false")

    @classmethod
    def load(cls, path: Path):
        return cls(**json.loads(path.read_text(encoding="utf-8")))

    def settings(self):
        return asdict(self)
