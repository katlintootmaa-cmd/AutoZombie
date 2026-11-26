"""ADB transport and screenshot capture for explicitly selected devices."""

from dataclasses import dataclass
from io import BytesIO
import os
from pathlib import Path
import re
import shutil
import subprocess

from PIL import Image


class DeviceError(RuntimeError):
    pass


class TransientDeviceError(DeviceError):
    """A transport or incomplete-frame error a caller may retry when reading."""


ADB_TIMEOUT = 15.0
TRANSIENT_TRANSPORT = re.compile(
    r"\bdevice(?: '[^'\n]*')? (?:offline|not found)\b|\bno (?:devices/emulators|devices|emulators) found\b"
    r"|\b(?:connection reset|connection refused|broken pipe|protocol fault|cannot connect|unable to connect)\b"
    r"|^(?:adb: )?(?:error: )?closed\s*$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Device:
    serial: str
    state: str


def find_adb() -> str:
    candidates = [
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "BlueStacks_nxt/HD-Adb.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "BlueStacks/HD-Adb.exe",
    ]
    for path in candidates:
        if path.is_file():
            return str(path)
    return shutil.which("adb") or ""


class Adb:
    def __init__(self, executable: str):
        if not executable or not Path(executable).is_file():
            raise DeviceError("Vali olemasolev HD-Adb.exe või adb.exe fail.")
        self.executable = executable

    def _run(self, *args: str, check_stderr: bool = False, timeout: float = ADB_TIMEOUT) -> bytes:
        try:
            result = subprocess.run(
                [self.executable, *args], capture_output=True, timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise TransientDeviceError(f"ADB ei vastanud {timeout:g} sekundi jooksul. Kontrolli BlueStacksi.") from exc
        except OSError as exc:
            raise DeviceError(f"ADB käivitamine ebaõnnestus: {exc}") from exc
        if result.returncode or (check_stderr and result.stderr.strip()):
            message = (result.stderr or result.stdout).decode("utf-8", errors="replace").strip()
            error = TransientDeviceError if TRANSIENT_TRANSPORT.search(message) else DeviceError
            raise error(message or "ADB käsk ebaõnnestus.")
        return result.stdout

    def devices(self, *, timeout: float = ADB_TIMEOUT) -> list[Device]:
        devices = []
        for line in self._run("devices", timeout=timeout).decode("utf-8", errors="replace").splitlines():
            fields = line.strip().split()
            if len(fields) >= 2 and fields[1] in {"device", "offline", "unauthorized"}:
                devices.append(Device(fields[0], fields[1]))
        return devices

    def connect_loopback(self, serial: str, *, timeout: float = ADB_TIMEOUT) -> bool:
        match = re.fullmatch(r"127\.0\.0\.1:([0-9]{1,5})", serial)
        if match and 0 < int(match[1]) <= 65535:
            self._run("connect", serial, timeout=timeout)
            return True
        return False

    def shell(self, serial: str, *args: str, check_stderr: bool = False, timeout: float = ADB_TIMEOUT) -> str:
        if not serial or serial.startswith("-"):
            raise DeviceError("Vali konkreetne seadme ID.")
        return self._run("-s", serial, "shell", *args, check_stderr=check_stderr, timeout=timeout).decode("utf-8", errors="replace")

    def verify_device(self, serial: str, *, timeout: float = ADB_TIMEOUT):
        if not serial or serial.startswith("-"):
            raise DeviceError("Vali konkreetne seadme ID.")
        matches = [d for d in self.devices(timeout=timeout) if d.serial == serial]
        if len(matches) > 1:
            raise DeviceError("Valitud ADB seadme ID ei ole üheselt tuvastatav.")
        if matches and matches[0].state == "unauthorized":
            raise DeviceError("Valitud seade ei andnud ADB-le luba.")
        if not matches or matches[0].state != "device":
            raise TransientDeviceError("Valitud seade ei ole ühendatud või pole ADB kasutamiseks valmis.")

    def screenshot(self, serial: str) -> Image.Image:
        self.verify_device(serial)
        content = self._run("-s", serial, "exec-out", "screencap", "-p")
        if not content.startswith(b"\x89PNG\r\n\x1a\n"):
            raise DeviceError("ADB ei tagastanud korrektset PNG ekraanipilti.")
        try:
            with Image.open(BytesIO(content)) as screenshot:
                screenshot.load()
                return screenshot.convert("RGB")
        except (OSError, ValueError) as exc:
            raise DeviceError("Ekraanipilti ei õnnestunud lugeda.") from exc

    def screenshot_raw(self, serial: str, *, timeout: float = ADB_TIMEOUT) -> Image.Image:
        """Faster capture (no PNG encoding, no device listing) for an already verified device."""
        if not serial or serial.startswith("-"):
            raise DeviceError("Vali konkreetne seadme ID.")
        content = self._run("-s", serial, "exec-out", "screencap", timeout=timeout)
        if len(content) < 16:
            raise TransientDeviceError("ADB ei tagastanud ekraanipilti.")
        width = int.from_bytes(content[0:4], "little")
        height = int.from_bytes(content[4:8], "little")
        pixel_format = int.from_bytes(content[8:12], "little")
        size = width * height * 4
        if pixel_format != 1 or not 0 < width <= 4096 or not 0 < height <= 4096:
            raise DeviceError("Tundmatu toore ekraanipildi vorming.")
        for header in (16, 12):
            if len(content) == header + size:
                return Image.frombuffer("RGBA", (width, height), content[header:], "raw", "RGBA", 0, 1).convert("RGB")
        raise TransientDeviceError("Toore ekraanipildi suurus ei klapi.")
