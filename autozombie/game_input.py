"""Mouse/keyboard input to the selected BlueStacks window (game coordinates 720 x 1280).

This foreground mode uses the Windows cursor: it jumps to the game, clicks and returns.
The optional Android background mode uses a separate input adapter.
Held mouse buttons and keys stop the next action. Timing is configured by the runner.
"""

import ctypes
from ctypes import wintypes as w
import json
import time

from .paths import ROOT
from .zoom import WindowsBackend, ZoomError


USER_KEYS = tuple(range(1, 256))


class UserInterrupt(RuntimeError):
    pass


def game_area(left: int, top: int, width: int, height: int) -> tuple[int, int, int, int]:
    """The 720 x 1280 game inside BlueStacks' render area.

    In a normal or maximised window the render area already has the game's 9:16 shape.
    In full screen it may fill the whole monitor with the game centred between black bars,
    so the largest centred 9:16 box is used."""
    if width < 100 or height < 100:
        raise ZoomError("The BlueStacks game area has an unexpected size or shape.")
    ratio = 720 / 1280
    if abs(width / height - ratio) <= 0.02:
        return left, top, width, height
    if width / height > ratio:                       # bars left and right
        inner = round(height * ratio)
        return left + (width - inner) // 2, top, inner, height
    inner = round(width / ratio)                     # bars above and below
    return left, top + (height - inner) // 2, width, inner


class GameWindow:
    def __init__(self, title: str | None = None, pacing=None):
        self.pacing = pacing
        title = title or json.loads((ROOT / "configs" / "zoom.json").read_text(encoding="utf-8"))["preferred_window_title"]
        self.backend = WindowsBackend()
        self.user = ctypes.WinDLL("user32", use_last_error=True)
        self.user.GetWindowRect.argtypes = [w.HWND, ctypes.POINTER(w.RECT)]
        self.user.GetWindowRect.restype = w.BOOL
        self.user.GetAncestor.argtypes = [w.HWND, w.UINT]
        self.user.GetAncestor.restype = w.HWND
        self.user.GetCursorPos.argtypes = [ctypes.POINTER(w.POINT)]
        self.user.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
        self.user.GetClassNameW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
        self.user.SetProcessDPIAware()
        windows = [x for x in self.backend.windows() if x.title == title]
        if len(windows) != 1:
            raise ZoomError(f"Expected exactly one window named “{title}”.")
        self.window = windows[0]
        found = []
        callback = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
        self.user.EnumChildWindows.argtypes = [w.HWND, callback, w.LPARAM]

        def visit(hwnd, _):
            name = ctypes.create_unicode_buffer(64)
            self.user.GetClassNameW(hwnd, name, 64)
            if name.value == "BlueStacksApp":
                found.append(hwnd)
            return True
        self.user.EnumChildWindows(self.window.hwnd, callback(visit), 0)
        if len(found) != 1:
            raise ZoomError("Could not find the BlueStacks game area.")
        self.render = found[0]

    def user_active(self) -> bool:
        return any(self.user.GetAsyncKeyState(key) & 0x8000 for key in USER_KEYS)

    def _screen(self, x: int, y: int) -> tuple[int, int]:
        rect = w.RECT()
        if not self.user.GetWindowRect(self.render, ctypes.byref(rect)):
            raise ZoomError("The BlueStacks game area is no longer available.")
        left, top, width, height = game_area(rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top)
        return left + round(x * width / 720), top + round(y * height / 1280)

    def click(self, x: int, y: int):
        if not (0 <= x < 720 and 0 <= y < 1280):
            raise ValueError("The click must be inside the game area.")
        old = self._begin()
        pressed = False
        try:
            self.user.SetCursorPos(*self._screen(x, y))
            time.sleep(0.04)
            self._verify_focus()
            self.user.mouse_event(0x0002, 0, 0, 0, 0)
            pressed = True
            time.sleep(self.pacing.click_hold() if self.pacing is not None else 0.07)
            self.user.mouse_event(0x0004, 0, 0, 0, 0)
            pressed = False
            time.sleep(0.04)
        finally:
            if pressed:
                self.user.mouse_event(0x0004, 0, 0, 0, 0)
            self.user.SetCursorPos(old.x, old.y)
        self._mark_action()

    def _verify_focus(self):
        if (self.backend.foreground() != self.window.hwnd
                or self.backend.describe(self.window.hwnd) != self.window
                or self.user.GetAncestor(self.render, 2) != self.window.hwnd):
            raise ZoomError("The selected BlueStacks window or its focus changed. Input was canceled.")
        if self.user_active():
            raise UserInterrupt("Mouse or keyboard activity detected. Stopping.")

    def _mark_action(self):
        if self.pacing is not None:
            self.pacing.mark_action()

    def _begin(self) -> w.POINT:
        if self.user_active():
            raise UserInterrupt("Mouse or keyboard activity detected. Stopping.")
        old = w.POINT()
        self.user.GetCursorPos(ctypes.byref(old))
        if self.backend.describe(self.window.hwnd) != self.window:
            raise ZoomError("The selected BlueStacks window changed. Input was canceled.")
        self.backend.focus(self.window.hwnd)
        for _ in range(10):
            if self.backend.foreground() == self.window.hwnd:
                break
            time.sleep(0.02)
        self._verify_focus()
        return old

    def drag(self, x1: int, y1: int, x2: int, y2: int, steps: int = 12):
        """Pan the map: press at (x1, y1), move to (x2, y2), release."""
        old = self._begin()
        pressed = False
        try:
            self.user.SetCursorPos(*self._screen(x1, y1))
            self._verify_focus()
            self.user.mouse_event(0x0002, 0, 0, 0, 0)
            pressed = True
            time.sleep(0.04)
            for i in range(1, steps + 1):
                self.user.SetCursorPos(*self._screen(x1 + (x2 - x1) * i // steps, y1 + (y2 - y1) * i // steps))
                time.sleep(0.015)
            time.sleep(0.08)
        finally:
            if pressed:
                self.user.mouse_event(0x0004, 0, 0, 0, 0)
            self.user.SetCursorPos(old.x, old.y)
        self._mark_action()

    def zoom(self, notches: int, delta: int = 120):
        """Ctrl + mouse wheel over the game: negative zooms out, positive zooms in.
        `delta` 40 is a fine step (a third of a wheel notch); zooming out moves faster than in."""
        old = self._begin()
        ctrl_pressed = False
        try:
            self.user.SetCursorPos(*self._screen(360, 640))
            time.sleep(0.04)
            self._verify_focus()
            self.user.keybd_event(0x11, 0, 0, 0)
            ctrl_pressed = True
            time.sleep(0.04)
            for _ in range(abs(notches)):
                self.user.mouse_event(0x0800, 0, 0, (delta if notches > 0 else -delta) & 0xFFFFFFFF, 0)
                time.sleep(0.25)
        finally:
            if ctrl_pressed:
                self.user.keybd_event(0x11, 0, 2, 0)
            self.user.SetCursorPos(old.x, old.y)
        self._mark_action()

    def escape(self):
        self._begin()
        try:
            self.backend.send_keys([(0x1B, False)])
            time.sleep(0.05)
        finally:
            self.backend.send_keys([(0x1B, True)])
        self._mark_action()
