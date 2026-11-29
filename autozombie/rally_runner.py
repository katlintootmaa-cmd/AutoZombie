"""Join Zombie Boss rallies with eligible squads (user rule in configs/rally.json).

Waits on the world map for the red rally alert, opens it, picks an allowed
rally with a free slot and dispatches only a squad that is at base or whose
march is within the configured limit. Every action is preceded by a fresh
screenshot; waits poll for the expected screen instead of fixed delays.
Stops on user input, unknown screens or session limits. Never buys or uses items.
"""

from datetime import datetime, timezone
import json
import time
from pathlib import Path
from threading import Event
from typing import Callable

import cv2
import numpy as np
from PIL import Image

from .background_input import AndroidGameInput, GAME_SIZE, GAME_WINDOW_COMMAND, verify_game_focus
from .device import Adb, DeviceError, TransientDeviceError, find_adb
from .game_input import GameWindow, UserInterrupt
from .hunter import HuntVision
from .pacing import ActivityPacer, PacingConfig, PacingDeadline, PacingInterrupted
from .paths import ROOT
from .rally_join import ASSETS, RallyCard, RallyList, decide_dispatch, dispatch_open, load_config, pick_card, read_rally_list
from .zoom import ZoomError


BACK_BUTTON = (56, 1200)
ALERT_BOX = (540, 600, 720, 1000)
RALLY_SCROLL = (470, 925, 470, 475)
MAX_RALLY_SCROLLS = 12
CAPTURE_RETRY_DELAYS = (0.25, 0.75, 1.5)
CAPTURE_RETRY_BUDGET = 5.0


def find_alert(image: Image.Image, template: np.ndarray) -> tuple[int, int] | None:
    x0, y0, x1, y1 = ALERT_BOX
    gray = np.asarray(image.convert("L"))[y0:y1, x0:x1]
    result = cv2.matchTemplate(gray, template, cv2.TM_CCOEFF_NORMED)
    _, value, _, loc = cv2.minMaxLoc(result)
    if value < 0.75:
        return None
    return x0 + loc[0] + template.shape[1] // 2, y0 + loc[1] + template.shape[0] // 2


def has_new_badge(image: Image.Image, point: tuple[int, int]) -> bool:
    """Red number badge on the alert = a rally the user has not opened yet.

    Without the badge there are no new rallies (existing ones are already joined or seen),
    so the list is not opened. The alert icon itself glows red, so the badge is told apart
    by two things the glow never has: red past the glow's right edge and a white digit.
    """
    hsv = cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2HSV)
    x, y = point
    edge = hsv[max(0, y - 28):max(0, y - 12), x + 33:x + 39]
    digit = hsv[max(0, y - 26):max(0, y - 12), x + 21:x + 30]
    if edge.size == 0 or digit.size == 0:
        return False
    red = float((((edge[..., 0] <= 8) | (edge[..., 0] >= 172)) & (edge[..., 1] > 170) & (edge[..., 2] > 170)).mean())
    white = float(((digit[..., 1] < 60) & (digit[..., 2] > 220)).mean())
    return red >= 0.3 and white >= 0.08


class RallyRunner:
    background = False
    vision: HuntVision | None = None
    next_help, helps = 0.0, 0
    stop_event: Event | None = None
    on_log: Callable[[str], None] | None = None

    def __init__(self, serial: str, minutes: float | None = None, max_joins: int | None = None,
                 log_dir: Path | None = None, pacing_config: Path | None = None, *,
                 background: bool = False, rallies: bool = True,
                 stop_event: Event | None = None, on_log: Callable[[str], None] | None = None):
        if minutes is None:
            minutes = 120 if rallies else 30
        if rallies and not 120 <= minutes <= 360:
            raise ValueError("Rally sessions must last 120–360 minutes.")
        if not rallies and not 0 < minutes <= 360:
            raise ValueError("Session length must be greater than zero and at most 360 minutes.")
        if max_joins is not None and (type(max_joins) is not int or max_joins <= 0):
            raise ValueError("The rally join limit must be a positive integer or None (unlimited).")
        self.stop_event, self.on_log = stop_event, on_log
        self.config = load_config()
        rhythm = PacingConfig.load(pacing_config or ROOT / "configs/pacing.json")
        self.deadline = time.time() + minutes * 60
        self.pacing = ActivityPacer(rhythm, self.deadline,
            interrupted=self.interrupted,
            on_break=lambda seconds: self.log("pacing_break", seconds=seconds))
        self.adb, self.serial = Adb(find_adb()), serial
        self.background = background
        if background:
            self.adb.connect_loopback(serial)
        initial = self.adb.screenshot(serial)
        if background:
            AndroidGameInput.verify_frame(initial.size)
            self.game = AndroidGameInput(self.adb, serial, self.pacing)
        else:
            self.game = GameWindow(pacing=self.pacing)
        self.alert = np.asarray(Image.open(ASSETS / "rally_alert.png").convert("L"))
        self.vision = HuntVision()
        self.max_joins, self.joins = max_joins, 0
        self.log_dir = log_dir or ROOT / "runs" / "rally" / datetime.now().strftime("%Y%m%dT%H%M%S")
        self.log_dir.mkdir(parents=True, exist_ok=True)
        (self.log_dir / "pacing.json").write_text(json.dumps(self.pacing.settings(), indent=2), encoding="utf-8")
        self.step = 0
        self.cooldown_until = 0.0

    def interrupted(self) -> bool:
        """Pacing checks this before every observation and while waiting."""
        if self.stop_event is not None and self.stop_event.is_set():
            raise UserInterrupt("Stopped from the AutoZombie window.")
        return self.game.user_active()

    def can_join(self) -> bool:
        return self.max_joins is None or self.joins < self.max_joins

    def describe_join_limit(self) -> str:
        return "no rally join limit" if self.max_joins is None else f"up to {self.max_joins} rally joins"

    # ------------------------------------------------------------ helpers
    def shot(self, tag: str = "", keep: bool = False) -> Image.Image:
        self.pacing.before_observation()
        image = self._capture_frame()
        self.step += 1
        if keep:
            image.save(self.log_dir / f"{self.step:04d}_{tag}.png")
        return image

    def _capture_frame(self) -> Image.Image:
        try:
            image = self.adb.screenshot_raw(self.serial)
            self._check_capture_geometry(image)
        except TransientDeviceError as exc:
            return self._recover_capture(exc)
        return image

    @staticmethod
    def _check_capture_geometry(image: Image.Image):
        if image.size != GAME_SIZE:
            width, height = image.size
            raise TransientDeviceError(f"ADB screenshots must be 720 × 1280. Received {width} × {height}.")

    def _remaining_capture_time(self, attempt_deadline: float) -> float:
        self.pacing.before_observation()
        remaining = min(self.deadline - time.time(), attempt_deadline - time.monotonic())
        if remaining <= 0:
            raise TransientDeviceError("ADB recovery timed out.")
        return remaining

    def _recover_capture(self, error: TransientDeviceError) -> Image.Image:
        """Retry only read-only observations with the originally selected ADB serial."""
        self.log("adb_capture_interrupted", reason=str(error))
        for attempt, delay in enumerate(CAPTURE_RETRY_DELAYS, 1):
            self.pacing.before_observation()
            time.sleep(min(delay, max(0.0, self.deadline - time.time())))
            attempt_deadline = time.monotonic() + CAPTURE_RETRY_BUDGET
            try:
                try:
                    self.adb.verify_device(self.serial, timeout=self._remaining_capture_time(attempt_deadline))
                except TransientDeviceError:
                    connected = self.adb.connect_loopback(self.serial, timeout=self._remaining_capture_time(attempt_deadline))
                    if not connected:
                        raise
                    self.adb.verify_device(self.serial, timeout=self._remaining_capture_time(attempt_deadline))
                image = self.adb.screenshot_raw(self.serial, timeout=self._remaining_capture_time(attempt_deadline))
                self._check_capture_geometry(image)
                windows = self.adb.shell(self.serial, *GAME_WINDOW_COMMAND,
                                         timeout=self._remaining_capture_time(attempt_deadline))
                verify_game_focus(windows)
                self.pacing.before_observation()
            except TransientDeviceError as exc:
                error = exc
                continue
            self.log("adb_capture_recovered", attempts=attempt)
            return image
        raise DeviceError(f"ADB screenshot capture failed after {len(CAPTURE_RETRY_DELAYS)} recovery attempts. {error}") from error

    def wait_for(self, predicate, timeout: float):
        end = time.time() + timeout
        while True:
            image = self.shot()
            result = predicate(image)
            if result or time.time() >= end:
                return image, result

    def log(self, event: str, **data):
        row = {"time": datetime.now(timezone.utc).isoformat(), "event": event, **data}
        with (self.log_dir / "log.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
        line = f"[{datetime.now():%H:%M:%S}] {event} {data.get('reason', '')}".rstrip()
        print(line, flush=True)
        if self.on_log is not None:
            self.on_log(line)

    def back_to_map(self):
        image = self.shot()
        for _ in range(3):
            if not read_rally_list(image).is_rally_screen and not dispatch_open(image):
                return
            if read_rally_list(image).is_rally_screen:
                self.game.click(*BACK_BUTTON)
            else:
                self.game.escape()
            image, _ = self.wait_for(lambda im: not read_rally_list(im).is_rally_screen and not dispatch_open(im), 1.5)

    def help_allies(self, image: Image.Image) -> bool:
        """Press the alliance help (handshake) button on the map; one press helps everyone listed."""
        if self.vision is None or time.time() < self.next_help or not self.vision.is_map(image):
            return False
        point = self.vision.help_point(image)
        if point is None:
            return False
        self.game.click(*point)
        self.helps += 1
        self.next_help = time.time() + 1.0   # 1 s avoids double-pressing the same button
        self.log("helped", reason=f"Alliance help sent ({self.helps}).")
        return True

    # ------------------------------------------------------------ one join attempt
    def find_joinable_rally(self, image: Image.Image, rally_list: RallyList) -> tuple[RallyCard | None, Image.Image, RallyList]:
        card = pick_card(rally_list, self.config)
        if card is not None or len(rally_list.row_positions) < 3:
            return card, image, rally_list

        for _ in range(MAX_RALLY_SCROLLS):
            # A full viewport can hide more cards. Keep the next view overlapping
            # this one so every slot has a chance to be fully visible.
            self.game.drag(*RALLY_SCROLL, steps=30)
            last_rows = None

            def settled_view(image):
                nonlocal last_rows
                view = read_rally_list(image)
                stable = view.row_positions == last_rows
                last_rows = view.row_positions
                return view if stable and view.is_rally_screen else None

            next_image, view = self.wait_for(settled_view, 1.5)
            if view is None:
                break
            card = pick_card(view, self.config)
            stopped = not view.row_positions or view.row_positions == rally_list.row_positions
            image, rally_list = next_image, view
            if card is not None or stopped:
                break
        return card, image, rally_list

    def try_join(self) -> bool:
        self.last_rally_slot = None
        image, rally_list = self.wait_for(lambda im: (r := read_rally_list(im)).is_rally_screen and r, 2.0)
        if not rally_list:
            self.log("skip", reason="The rally list did not open.")
            self.shot("no_list", keep=True)
            return False
        if rally_list.refresh:
            self.game.click(*rally_list.refresh)
            image, rally_list = self.wait_for(lambda im: (r := read_rally_list(im)).is_rally_screen
                                              and r.refresh is None and r, 1.5)
            if not rally_list:
                return False
        card, image, rally_list = self.find_joinable_rally(image, rally_list)
        if card is not None:
            self.pacing.before_rally_join()
            image = self.shot()
            rally_list = read_rally_list(image)
            card = pick_card(rally_list, self.config)
        if card is None:
            screenshot = f"{self.step:04d}_no_eligible_rally.png"
            image.save(self.log_dir / screenshot)
            self.log("skip", reason="No eligible rally was detected with a free fourth slot.",
                     screenshot=screenshot, rows=rally_list.row_positions,
                     detected_cards=[{"boss": c.boss, "y": c.boss_y, "free_slot": c.free_slot}
                                     for c in rally_list.cards])
            return False
        self.game.click(*card.free_slot)
        image, opened = self.wait_for(dispatch_open, 2.5)
        if not opened:
            self.log("skip", reason="Squad selection did not open. The slot may have filled.")
            self.shot("no_dispatch", keep=True)
            return False
        for attempt in range(2):  # at most one squad switch
            decision = decide_dispatch(image, self.config)
            self.log("dispatch_decision", action=decision.action, reason=decision.reason,
                     digits=decision.march_digits,
                     squads=[(s["slot"], s["state"], s["selected"]) for s in decision.squads])
            if decision.action == "select_squad" and attempt == 0:
                self.game.click(*decision.point)
                time.sleep(0.25)  # let the march clock update for the new squad
                image = self.shot()
                continue
            if decision.action == "march":
                self.last_rally_slot = next(s["slot"] for s in decision.squads if s["selected"])
                self.game.click(*decision.point)
                after, closed = self.wait_for(lambda im: not dispatch_open(im), 2.0)
                after.save(self.log_dir / f"{self.step:04d}_after_march.png")
                if not closed:
                    self.log("march_not_confirmed", reason="Squad selection is still open. Canceling the attempt.")
                    return False
                self.joins += 1
                count = str(self.joins) if self.max_joins is None else f"{self.joins}/{self.max_joins}"
                self.log("joined", reason=f"Rally join command sent ({count}).", boss=card.boss)
                return True
            break
        image.save(self.log_dir / f"{self.step:04d}_not_joined.png")
        return False

    def run(self):
        self.log("start", reason=f"{self.describe_join_limit().capitalize()}. Eligible squads must be at base or have a march time of at most "
                 f"{self.config['join_only_squads_at_base_or_max_march_seconds']} s.")
        try:
            while time.time() < self.deadline and self.can_join():
                self.pacing.before_cycle()
                image = self.shot()
                if read_rally_list(image).is_rally_screen or dispatch_open(image):
                    self.back_to_map()
                    continue
                point = find_alert(image, self.alert)
                if point is None or not has_new_badge(image, point) or time.time() < self.cooldown_until:
                    if not self.help_allies(image):
                        time.sleep(0.15)
                    continue
                self.game.click(*point)
                joined = self.try_join()
                self.cooldown_until = time.time() + (1.5 if joined else 4.0)
                self.back_to_map()
            self.log("stop", reason=f"Session limit reached with {self.joins} rally joins and {self.helps} alliance help presses.")
        except (UserInterrupt, PacingInterrupted, PacingDeadline, ZoomError) as exc:
            self.log("stop", reason=str(exc))
        except DeviceError as exc:
            self.log("stop", reason=f"ADB error: {exc}")
        except KeyboardInterrupt:
            self.log("stop", reason="Session stopped with Ctrl+C.")
