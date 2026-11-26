"""Bounded map searches with a configurable orientation and turn direction."""

from dataclasses import asdict, dataclass
import json
from pathlib import Path
import random


OVERVIEW_SPIRAL = ((1, 0), (0, 1), (-1, 0), (-1, 0), (0, -1), (0, -1),
                   (1, 0), (1, 0), (1, 0), (0, 1), (0, 1), (0, 1))


@dataclass(frozen=True)
class HuntConfig:
    max_march_seconds: int = 180
    randomize_search_direction: bool = True
    randomize_search_turns: bool = True
    search_max_steps: int = 12

    def __post_init__(self):
        if type(self.max_march_seconds) is not int or not 0 < self.max_march_seconds < 3600:
            raise ValueError("hunt.max_march_seconds peab olema täisarv vahemikus 1–3599.")
        if type(self.randomize_search_direction) is not bool or type(self.randomize_search_turns) is not bool:
            raise ValueError("Otsingu juhuslikustamise lülitid peavad olema true või false.")
        if type(self.search_max_steps) is not int or not 0 <= self.search_max_steps <= len(OVERVIEW_SPIRAL):
            raise ValueError("hunt.search_max_steps peab olema täisarv vahemikus 0–12.")

    @classmethod
    def load(cls, path: Path):
        try:
            return cls(**json.loads(path.read_text(encoding="utf-8")))
        except TypeError as exc:
            raise ValueError("hunt.json sisaldab tundmatuid või vigaseid seadistusvälju.") from exc

    def settings(self):
        return asdict(self)


@dataclass(frozen=True)
class SearchPlan:
    rotation_degrees: int
    mirrored: bool
    steps: tuple[tuple[int, int], ...]


def make_search_plan(config: HuntConfig, rng=None) -> SearchPlan:
    rng = rng if rng is not None else random.Random()
    turns = rng.randrange(4) if config.randomize_search_direction else 0
    mirrored = bool(rng.randrange(2)) if config.randomize_search_turns else False
    steps = []
    for dx, dy in OVERVIEW_SPIRAL[:config.search_max_steps]:
        if mirrored:
            dy = -dy
        for _ in range(turns):
            dx, dy = -dy, dx
        steps.append((dx, dy))
    return SearchPlan(turns * 90, mirrored, tuple(steps))


def make_directional_plan(config: HuntConfig, direction=None, rng=None) -> SearchPlan:
    """One batch of a straight search; caller retains the heading between batches."""
    directions = ((1, 0), (0, 1), (-1, 0), (0, -1))
    if direction is None:
        rng = rng if rng is not None else random.Random()
        direction = directions[rng.randrange(4)] if config.randomize_search_direction else directions[0]
    if direction not in directions:
        raise ValueError("Search direction must be cardinal")
    return SearchPlan(directions.index(direction) * 90, False,
                      (direction,) * config.search_max_steps)
