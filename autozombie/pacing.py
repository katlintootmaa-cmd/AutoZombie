"""Configurable activity rhythm. Delays precede observations, never stale-image clicks."""

from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path
import random
import time


class PacingDeadline(RuntimeError):
    pass


class PacingInterrupted(RuntimeError):
    pass


@dataclass(frozen=True)
class PacingConfig:
    enabled: bool = True
    reaction_delay_min_seconds: float = 0.05
    reaction_delay_max_seconds: float = 0.35
    cycle_delay_min_seconds: float = 0.03
    cycle_delay_max_seconds: float = 0.08
    click_hold_min_seconds: float = 0.04
    click_hold_max_seconds: float = 0.08
    break_interval_min_seconds: float = 3600
    break_interval_max_seconds: float = 5400
    break_duration_min_seconds: float = 5
    break_duration_max_seconds: float = 15

    def __post_init__(self):
        if type(self.enabled) is not bool:
            raise ValueError("pacing.enabled must be true or false.")
        limits = {"reaction_delay": (0, 3), "cycle_delay": (0, 2), "click_hold": (0.02, 0.3),
                  "break_interval": (30, 7200), "break_duration": (0, 300)}
        for name, (lower, upper) in limits.items():
            low = getattr(self, name + "_min_seconds")
            high = getattr(self, name + "_max_seconds")
            if (type(low) not in (int, float) or type(high) not in (int, float)
                    or not math.isfinite(low) or not math.isfinite(high) or not lower <= low <= high <= upper):
                raise ValueError(f"pacing.{name} must specify an ascending range between {lower} and {upper} seconds.")

    @classmethod
    def load(cls, path: Path):
        try:
            return cls(**json.loads(path.read_text(encoding="utf-8")))
        except TypeError as exc:
            raise ValueError("pacing.json contains unknown or invalid settings.") from exc


class ActivityPacer:
    def __init__(self, config: PacingConfig, deadline: float, interrupted=lambda: False,
                 on_break=lambda seconds: None, rng=None, monotonic=None, wall_clock=None, sleep=None):
        self.config, self.deadline = config, deadline
        self.interrupted, self.on_break = interrupted, on_break
        self.rng = rng if rng is not None else random.Random()
        self.monotonic = monotonic or time.monotonic
        self.wall_clock = wall_clock or time.time
        self.sleep = sleep or time.sleep
        self.pending_reaction = 0.0
        self.next_break = self.monotonic() + self._sample("break_interval") if config.enabled else math.inf

    def _sample(self, name):
        return self.rng.uniform(getattr(self.config, name + "_min_seconds"),
                                getattr(self.config, name + "_max_seconds"))

    def _check(self):
        if self.interrupted():
            raise PacingInterrupted("User input detected while waiting. Stopping.")
        if self.wall_clock() >= self.deadline:
            raise PacingDeadline("Session time limit reached.")

    def _wait(self, seconds):
        end = self.monotonic() + seconds
        while True:
            self._check()
            remaining = end - self.monotonic()
            if remaining <= 0:
                return
            self.sleep(min(0.05, remaining, max(0, self.deadline - self.wall_clock())))

    def mark_action(self):
        if self.config.enabled:
            self.pending_reaction = self._sample("reaction_delay")

    def click_hold(self):
        return self._sample("click_hold") if self.config.enabled else 0.07

    def before_observation(self):
        delay, self.pending_reaction = self.pending_reaction, 0.0
        self._wait(delay)

    def before_rally_join(self):
        if self.config.enabled:
            self._wait(self.rng.uniform(0, 1.5))

    def before_cycle(self):
        self._check()
        if not self.config.enabled:
            return
        if self.monotonic() >= self.next_break:
            duration = self._sample("break_duration")
            self.on_break(round(duration, 3))
            self._wait(duration)
            self.next_break = self.monotonic() + self._sample("break_interval")
        self._wait(self._sample("cycle_delay"))

    def settings(self):
        return asdict(self.config)
