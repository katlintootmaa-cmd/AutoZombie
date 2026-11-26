"""Game input sent to Android without focusing the BlueStacks Windows window."""

import re

from .device import Adb, DeviceError


GAME_SIZE = (720, 1280)
GAME_PACKAGE = "com.fun.lastwar.gp"
GAME_FOCUS = re.compile(r"^\s*mCurrentFocus=Window\{[^\n]*\s" + re.escape(GAME_PACKAGE) + r"/", re.MULTILINE)
GAME_WINDOW_COMMAND = ("dumpsys", "window", "windows")


def verify_game_focus(windows: str):
    if not GAME_FOCUS.search(windows):
        raise DeviceError("The selected Android device must have Last War open and active.")


class AndroidGameInput:
    def __init__(self, adb: Adb, serial: str, pacing):
        self.adb = adb
        self.serial = serial
        self.pacing = pacing
        self.verify_game()

    def user_active(self) -> bool:
        return False  # Windows keyboard and mouse activity is independent of Android input.

    def _shell(self, *args: str) -> str:
        return self.adb.shell(self.serial, *args)

    def verify_game(self):
        verify_game_focus(self._shell(*GAME_WINDOW_COMMAND))

    @staticmethod
    def verify_frame(size: tuple[int, int]):
        if size != GAME_SIZE:
            raise DeviceError("Background mode requires a 720 × 1280 game screenshot.")

    def _send(self, *args: str):
        self.verify_game()
        result = self.adb.shell(self.serial, *args, check_stderr=True)
        if result.strip():
            raise DeviceError(result.strip())
        self.pacing.mark_action()

    @staticmethod
    def _check_point(x: int, y: int):
        if not (0 <= x < GAME_SIZE[0] and 0 <= y < GAME_SIZE[1]):
            raise ValueError("The touch point must be inside the game area.")

    def click(self, x: int, y: int):
        self._check_point(x, y)
        # A stationary swipe lets Android hold the touch for the configured click duration.
        hold_ms = max(1, round(self.pacing.click_hold() * 1000))
        self._swipe(x, y, x, y, hold_ms)

    def drag(self, x1: int, y1: int, x2: int, y2: int, steps: int = 12):
        self._check_point(x1, y1)
        self._check_point(x2, y2)
        self._swipe(x1, y1, x2, y2, 120 + 15 * steps)

    def _swipe(self, x1: int, y1: int, x2: int, y2: int, duration_ms: int):
        self._send("input", "touchscreen", "swipe", *map(str, (x1, y1, x2, y2, duration_ms)))

    def escape(self):
        self._send("input", "keyevent", "KEYCODE_BACK")

    def zoom(self, notches: int, delta: int = 120):
        outer = 43 + round(62 * delta / 120)
        if not 43 < outer <= 180:
            raise ValueError("The zoom step is outside the supported range.")
        start, end = (43, outer) if notches > 0 else (outer, 43)
        for _ in range(abs(notches)):
            device, orientation = self._touch_device()
            self._send(self._pinch_command(device, orientation, start, end))

    def _touch_device(self) -> tuple[str, int]:
        # BlueStacks exposes a virtual type A touchscreen. Discover its event number
        # because Linux may assign it a different number each time Android boots.
        listing = self._shell("getevent", "-lp")
        for device in re.split(r"(?=^add device )", listing, flags=re.MULTILINE):
            touch_device = re.match(r'add device \d+: (/dev/input/event\d+)\s+name:\s+"BlueStacks Virtual Touch"', device)
            if (touch_device and "ABS_MT_SLOT" not in device and "ABS_MT_TRACKING_ID" not in device
                    and all(re.search(rf"ABS_MT_POSITION_{axis}\s*:.*min 0, max 32767\b", device) for axis in "XY")):
                break
        else:
            raise DeviceError("No supported BlueStacks two-finger touch device was found.")

        state = self._shell("dumpsys", "input")
        touch = re.search(r"^  Device \d+: BlueStacks Virtual Touch\r?\n(.*?)(?=^  Device |\Z)",
                          state, re.MULTILINE | re.DOTALL)
        viewport = re.search(
            r"Viewport: displayId=0, orientation=([0-3]), logicalFrame=\[0, 0, 720, 1280\], "
            r"physicalFrame=\[0, 0, 720, 1280\], deviceSize=\[720, 1280\]",
            touch[1] if touch else "",
        )
        if not viewport:
            raise DeviceError("The BlueStacks touch layout does not support background zoom.")
        return touch_device[1], int(viewport[1])

    @staticmethod
    def _pinch_command(device: str, orientation: int, start: int, end: int) -> str:
        # Linux type A sends every contact each frame, then an empty frame to release.
        release = f"sendevent {device} 0 2 0; sendevent {device} 0 0 0"
        commands = ["set -e", f"trap '{release}' EXIT", "trap 'exit 1' HUP INT TERM"]
        for step in range(9):
            radius = round(start + (end - start) * step / 8)
            for x in (360 - radius, 360 + radius):
                horizontal, vertical = x / 720, 640 / 1280
                raw_x, raw_y = (
                    (horizontal, vertical), (1 - vertical, horizontal),
                    (1 - horizontal, 1 - vertical), (vertical, 1 - horizontal),
                )[orientation]
                commands.extend([f"sendevent {device} 3 53 {round(raw_x * 32767)}",
                                 f"sendevent {device} 3 54 {round(raw_y * 32767)}",
                                 f"sendevent {device} 0 2 0"])
            commands.extend([f"sendevent {device} 0 0 0", "sleep 0.02"])
        return "; ".join(commands)
