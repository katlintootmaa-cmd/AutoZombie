"""One-step BlueStacks map zoom. No taps, purchases, or arbitrary key commands."""

import ctypes
from ctypes import wintypes as w
from dataclasses import dataclass
import os
from pathlib import PureWindowsPath
import time


class ZoomError(RuntimeError):
    pass


@dataclass(frozen=True)
class PlayerWindow:
    hwnd: int
    pid: int
    title: str
    executable: str


def is_player(window: PlayerWindow) -> bool:
    return (PureWindowsPath(window.executable).name.lower() == "hd-player.exe"
            and window.title.startswith("BlueStacks App Player"))


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", w.WORD), ("wScan", w.WORD), ("dwFlags", w.DWORD),
                ("time", w.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", w.LONG), ("dy", w.LONG), ("mouseData", w.DWORD),
                ("dwFlags", w.DWORD), ("time", w.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", w.DWORD), ("wParamL", w.WORD), ("wParamH", w.WORD)]


class InputData(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("data",)
    _fields_ = [("type", w.DWORD), ("data", InputData)]


class WindowsBackend:
    def __init__(self):
        if os.name != "nt":
            raise ZoomError("BlueStacks zoom controls are available on Windows only.")
        self.user = ctypes.WinDLL("user32", use_last_error=True)
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.callback_type = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
        self.user.EnumWindows.argtypes = [self.callback_type, w.LPARAM]
        self.user.EnumWindows.restype = w.BOOL
        self.user.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
        self.user.GetWindowTextW.restype = ctypes.c_int
        self.user.IsWindowVisible.argtypes = [w.HWND]
        self.user.IsWindowVisible.restype = w.BOOL
        self.user.IsIconic.argtypes = [w.HWND]
        self.user.IsIconic.restype = w.BOOL
        self.user.ShowWindow.argtypes = [w.HWND, ctypes.c_int]
        self.user.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
        self.user.GetWindowThreadProcessId.restype = w.DWORD
        self.user.SetForegroundWindow.argtypes = [w.HWND]
        self.user.SetForegroundWindow.restype = w.BOOL
        self.user.GetForegroundWindow.restype = w.HWND
        self.user.GetAsyncKeyState.argtypes = [ctypes.c_int]
        self.user.GetAsyncKeyState.restype = w.SHORT
        self.user.SendInput.argtypes = [w.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
        self.user.SendInput.restype = w.UINT
        self.kernel.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
        self.kernel.OpenProcess.restype = w.HANDLE
        self.kernel.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
        self.kernel.QueryFullProcessImageNameW.restype = w.BOOL
        self.kernel.CloseHandle.argtypes = [w.HANDLE]

    def describe(self, hwnd: int) -> PlayerWindow:
        title = ctypes.create_unicode_buffer(512)
        self.user.GetWindowTextW(hwnd, title, len(title))
        pid = w.DWORD()
        self.user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        handle = self.kernel.OpenProcess(0x1000, False, pid.value)
        if not handle:
            raise ZoomError("Could not verify the BlueStacks window process.")
        try:
            executable = ctypes.create_unicode_buffer(32768)
            size = w.DWORD(len(executable))
            if not self.kernel.QueryFullProcessImageNameW(handle, 0, executable, ctypes.byref(size)):
                raise ZoomError("Could not verify the location of the BlueStacks executable.")
            return PlayerWindow(hwnd, pid.value, title.value, executable.value)
        finally:
            self.kernel.CloseHandle(handle)

    def windows(self) -> list[PlayerWindow]:
        found = []

        def visit(hwnd, _):
            if self.user.IsWindowVisible(hwnd):
                title = ctypes.create_unicode_buffer(512)
                self.user.GetWindowTextW(hwnd, title, len(title))
                if title.value.startswith("BlueStacks App Player"):
                    try:
                        window = self.describe(int(hwnd))
                        if is_player(window):
                            found.append(window)
                    except ZoomError:
                        pass
            return True
        self.user.EnumWindows(self.callback_type(visit), 0)
        return found

    def focus(self, hwnd):
        if self.user.IsIconic(hwnd):
            self.user.ShowWindow(hwnd, 9)
        self.user.SetForegroundWindow(hwnd)

    def foreground(self):
        return int(self.user.GetForegroundWindow() or 0)

    def modifiers_pressed(self):
        return any(self.user.GetAsyncKeyState(key) & 0x8000 for key in (0x10, 0x11, 0x12, 0x5B, 0x5C))

    def send_keys(self, events):
        inputs = (INPUT * len(events))(*[
            INPUT(type=1, ki=KEYBDINPUT(wVk=key, dwFlags=2 if released else 0))
            for key, released in events])
        if self.user.SendInput(len(inputs), inputs, ctypes.sizeof(INPUT)) != len(inputs):
            raise ZoomError("Windows did not accept the zoom keystrokes.")


class BlueStacksZoom:
    def __init__(self, backend=None):
        self.backend = backend if backend is not None else WindowsBackend()

    def zoom(self, window: PlayerWindow, direction: str):
        if direction not in {"in", "out"}:
            raise ValueError("Zoom direction must be in or out.")
        if not is_player(window) or self.backend.describe(window.hwnd) != window:
            raise ZoomError("The selected BlueStacks window changed. Refresh the window list.")
        if self.backend.modifiers_pressed():
            raise ZoomError("Release Ctrl, Shift, Alt and the Windows key before zooming.")
        self.backend.focus(window.hwnd)
        for _ in range(10):
            if self.backend.foreground() == window.hwnd:
                break
            time.sleep(0.02)
        if (self.backend.foreground() != window.hwnd
                or self.backend.describe(window.hwnd) != window):
            raise ZoomError("The BlueStacks window could not be focused. No keys were sent.")
        key = 0xBB if direction == "in" else 0xBD
        try:
            self.backend.send_keys([(0x11, False), (key, False)])
            time.sleep(0.15)
        finally:
            self.backend.send_keys([(key, True), (0x11, True)])
        if self.backend.foreground() != window.hwnd:
            raise ZoomError("Focus changed during zoom. Check the game map before continuing.")
