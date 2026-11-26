"""Measure how long a returning squad waits for its next confirmed hunt march."""

from collections.abc import Callable, Iterable
from statistics import mean, median
import time


class HuntMetrics:
    def __init__(self, log: Callable[..., None], *, clock: Callable[[], float] = time.monotonic):
        self.log = log
        self.clock = clock
        self.awaiting_return: set[int] = set()
        self.returning_since: dict[int, float] = {}
        self.completed_seconds: list[float] = []
        self.interrupted_by_rally = 0
        self.missed_return_observations = 0

    @property
    def watching(self) -> bool:
        return bool(self.awaiting_return)

    def observe_returning(self, slots: Iterable[int], *, observed_at: float | None = None):
        observed = self.awaiting_return.intersection(slots)
        if not observed:
            return
        now = self.clock() if observed_at is None else observed_at
        for slot in sorted(observed):
            self.awaiting_return.remove(slot)
            self.returning_since[slot] = now
            self.log("hunt_return_started", slot=slot)

    def confirm_march(self, slot: int, *, confirmed_at: float | None = None):
        now = self.clock() if confirmed_at is None else confirmed_at
        started = self.returning_since.pop(slot, None)
        if started is not None:
            elapsed = now - started
            self.completed_seconds.append(elapsed)
            self.log("hunt_return_to_march", slot=slot, seconds=round(elapsed, 3))
        elif slot in self.awaiting_return:
            self.missed_return_observations += 1
            self.log("hunt_return_unobserved", slot=slot)
        self.awaiting_return.add(slot)

    def rally_march(self, slot: int):
        started = self.returning_since.pop(slot, None)
        if started is None and slot not in self.awaiting_return:
            return
        self.awaiting_return.discard(slot)
        self.interrupted_by_rally += 1
        elapsed = round(self.clock() - started, 3) if started is not None else None
        self.log("hunt_return_interrupted", slot=slot, seconds=elapsed, cause="rally")

    def finish(self):
        now = self.clock()
        samples = self.completed_seconds
        self.log(
            "hunt_return_summary",
            completed_count=len(samples),
            median_seconds=round(median(samples), 3) if samples else None,
            mean_seconds=round(mean(samples), 3) if samples else None,
            min_seconds=round(min(samples), 3) if samples else None,
            max_seconds=round(max(samples), 3) if samples else None,
            incomplete_returning=[{"slot": slot, "seconds": round(now - started, 3)}
                                  for slot, started in sorted(self.returning_since.items())],
            awaiting_return_slots=sorted(self.awaiting_return),
            interrupted_by_rally_count=self.interrupted_by_rally,
            missed_return_observations=self.missed_return_observations,
        )
