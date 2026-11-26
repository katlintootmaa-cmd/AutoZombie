"""Simple start window: pick a device and a mode, then start or stop the agent."""

from dataclasses import dataclass
import json
import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from . import __version__
from .device import Adb, DeviceError, find_adb
from .limits import parse_attack_limit, parse_join_limit, parse_refill_limit
from .paths import ROOT

MODES = {
    "goldies": ("Golden Zombies", "Hunts Golden Zombies on the world map."),
    "rallies": ("Rallies", "Joins new Zombie Boss rallies. Sessions last 120–360 minutes."),
    "both": ("Both", "Joins rallies first and hunts Golden Zombies between them."),
}
DEFAULT_MINUTES = {"goldies": 30, "rallies": 120, "both": 120}
SETTINGS_FILE = ROOT / "data" / "launcher.json"

BACKGROUND = "#f4f5f7"
ACCENT = "#d9822b"
ACCENT_ACTIVE = "#b86a1d"
STOP = "#c0392b"
STOP_ACTIVE = "#9e2d22"


@dataclass(frozen=True)
class SessionOptions:
    serial: str
    mode: str
    minutes: float
    max_attacks: int | None
    max_joins: int | None
    max_refills: int | None
    background: bool

    def agent_kwargs(self) -> dict:
        return {"serial": self.serial, "mode": self.mode, "minutes": self.minutes,
                "max_attacks": self.max_attacks, "max_joins": self.max_joins,
                "max_refills": self.max_refills, "background": self.background}


def session_options(serial: str, mode: str, minutes: str, attacks: str, joins: str,
                    refills: str, background: bool) -> SessionOptions:
    """Validate the form fields. Raises ValueError with a message for the user."""
    serial = serial.strip()
    if not serial:
        raise ValueError("Select a BlueStacks device first. Click “Refresh” if the list is empty.")
    if mode not in MODES:
        raise ValueError("Choose a mode.")
    try:
        length = float(minutes.replace(",", "."))
    except ValueError:
        raise ValueError("Session length must be a number of minutes.") from None
    if mode == "goldies" and not 0 < length <= 360:
        raise ValueError("Golden Zombie sessions can last up to 360 minutes.")
    if mode != "goldies" and not 120 <= length <= 360:
        raise ValueError("Rally sessions must last 120–360 minutes.")

    def limit(parse, value, label):
        try:
            return parse(value.strip() or "unlimited")
        except ValueError as exc:
            message = str(exc) if "Enter" in str(exc) else "Enter a whole number or unlimited."
            raise ValueError(f"{label}: {message}") from None

    return SessionOptions(
        serial=serial, mode=mode, minutes=length,
        max_attacks=limit(parse_attack_limit, attacks, "Attacks") if mode != "rallies" else None,
        max_joins=limit(parse_join_limit, joins, "Rally joins") if mode != "goldies" else None,
        max_refills=limit(parse_refill_limit, refills, "Stamina refills"),
        background=background)


def load_settings() -> dict:
    try:
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_settings(settings: dict) -> None:
    try:
        SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS_FILE.write_text(json.dumps(settings, indent=2), encoding="utf-8")
    except OSError:
        pass  # Remembering choices is a convenience; never block a session on it.


class Launcher:
    def __init__(self, window: tk.Tk):
        self.window = window
        self.events: queue.Queue = queue.Queue()
        self.worker: threading.Thread | None = None
        self.stop_event: threading.Event | None = None
        self.closing = False
        self.workbench = None
        saved = load_settings()
        mode = saved.get("mode") if saved.get("mode") in MODES else "both"
        self.serial = tk.StringVar(value=saved.get("serial", ""))
        self.mode = tk.StringVar(value=mode)
        self.minutes = tk.StringVar(value=str(saved.get("minutes", DEFAULT_MINUTES[mode])))
        self.attacks = tk.StringVar(value=saved.get("attacks", "unlimited"))
        self.joins = tk.StringVar(value=saved.get("joins", "unlimited"))
        self.refills = tk.StringVar(value=saved.get("refills", "5"))
        self.background = tk.BooleanVar(value=bool(saved.get("background", False)))
        self.status = tk.StringVar(value="Ready.")
        self.mode_hint = tk.StringVar()

        window.title("AutoZombie")
        window.geometry("560x740")
        window.minsize(500, 700)
        window.configure(background=BACKGROUND)
        window.protocol("WM_DELETE_WINDOW", self.close)
        self._style()

        body = ttk.Frame(window, padding=(22, 14), style="Page.TFrame")
        body.pack(fill="both", expand=True)
        header = ttk.Frame(body, style="Page.TFrame")
        header.pack(fill="x", pady=(0, 10))
        ttk.Button(header, text="Developer tools…", command=self.open_workbench).pack(side="right", anchor="n")
        ttk.Label(header, text="AutoZombie", style="Title.TLabel").pack(anchor="w")
        ttk.Label(header, text=f"Last War helper for BlueStacks · {__version__}", style="Muted.TLabel").pack(anchor="w")
        ttk.Label(body, text="The agent sends real input to the game.", style="Muted.TLabel").pack(side="bottom", anchor="w")

        device = self._section(body, "BlueStacks device")
        row = ttk.Frame(device, style="Card.TFrame")
        row.pack(fill="x")
        self.devices = ttk.Combobox(row, textvariable=self.serial, font=("Segoe UI", 11))
        self.devices.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.refresh_button = ttk.Button(row, text="Refresh", command=self.refresh)
        self.refresh_button.pack(side="left")
        ttk.Label(device, text="Enable Settings → Advanced → Android Debug Bridge in BlueStacks.",
                  style="CardMuted.TLabel").pack(anchor="w", pady=(6, 0))

        modes = self._section(body, "Mode")
        buttons = ttk.Frame(modes, style="Card.TFrame")
        buttons.pack(fill="x")
        self.mode_buttons = []
        for column, (key, (label, _)) in enumerate(MODES.items()):
            button = tk.Radiobutton(buttons, text=label, value=key, variable=self.mode, indicatoron=False,
                                    command=self.mode_changed, font=("Segoe UI", 11, "bold"), height=2,
                                    relief="flat", borderwidth=0, cursor="hand2", background="#e8eaee",
                                    activebackground="#dfe2e7", selectcolor=ACCENT, foreground="#222",
                                    activeforeground="#222", highlightthickness=0)
            button.grid(row=0, column=column, sticky="ew", padx=(0 if column == 0 else 6, 0))
            buttons.columnconfigure(column, weight=1, uniform="mode")
            self.mode_buttons.append(button)
        ttk.Label(modes, textvariable=self.mode_hint, style="CardMuted.TLabel").pack(anchor="w", pady=(8, 0))

        session = self._section(body, "Session")
        grid = ttk.Frame(session, style="Card.TFrame")
        grid.pack(fill="x")
        self.fields = {}
        for index, (key, label, variable) in enumerate((
                ("minutes", "Length (minutes)", self.minutes),
                ("attacks", "Max attacks", self.attacks),
                ("joins", "Max rally joins", self.joins),
                ("refills", "Stamina refills", self.refills))):
            ttk.Label(grid, text=label, style="Card.TLabel").grid(row=index // 2 * 2, column=index % 2, sticky="w",
                                                                  padx=(0 if index % 2 == 0 else 12, 0))
            entry = ttk.Entry(grid, textvariable=variable, font=("Segoe UI", 11))
            entry.grid(row=index // 2 * 2 + 1, column=index % 2, sticky="ew", pady=(2, 8),
                       padx=(0 if index % 2 == 0 else 12, 0))
            self.fields[key] = entry
        grid.columnconfigure(0, weight=1, uniform="field")
        grid.columnconfigure(1, weight=1, uniform="field")
        self.background_box = ttk.Checkbutton(session, text="Run in the background (keeps your mouse and keyboard free)",
                                              variable=self.background, style="Card.TCheckbutton")
        self.background_box.pack(anchor="w")
        ttk.Label(session, text="Type “unlimited” to remove a limit.", style="CardMuted.TLabel").pack(anchor="w", pady=(4, 0))

        self.start_button = tk.Button(body, text="Start", command=self.toggle, font=("Segoe UI", 14, "bold"),
                                      background=ACCENT, activebackground=ACCENT_ACTIVE, foreground="white",
                                      activeforeground="white", relief="flat", borderwidth=0, cursor="hand2",
                                      height=1, pady=8)
        self.start_button.pack(fill="x", pady=(4, 6))
        ttk.Label(body, textvariable=self.status, style="Status.TLabel", wraplength=500).pack(anchor="w")

        self.log = tk.Text(body, height=4, wrap="word", font=("Consolas", 9), relief="flat", background="white",
                           foreground="#333", padx=8, pady=6, state="disabled")
        self.log.pack(fill="both", expand=True, pady=(6, 6))

        self.mode_changed(keep_minutes=True)
        self.window.after(100, self.poll)
        self.refresh()

    # ------------------------------------------------------------ layout
    def _style(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Page.TFrame", background=BACKGROUND)
        style.configure("Card.TFrame", background="white")
        style.configure("Title.TLabel", background=BACKGROUND, font=("Segoe UI", 24, "bold"), foreground="#1d1f23")
        style.configure("Muted.TLabel", background=BACKGROUND, foreground="#6b7280", font=("Segoe UI", 9))
        style.configure("Status.TLabel", background=BACKGROUND, foreground="#1d1f23", font=("Segoe UI", 10))
        style.configure("Section.TLabel", background="white", foreground="#1d1f23", font=("Segoe UI", 11, "bold"))
        style.configure("Card.TLabel", background="white", foreground="#374151", font=("Segoe UI", 9))
        style.configure("CardMuted.TLabel", background="white", foreground="#6b7280", font=("Segoe UI", 9))
        style.configure("Card.TCheckbutton", background="white", font=("Segoe UI", 9))
        style.map("Card.TCheckbutton", background=[("active", "white")])
        style.configure("TButton", padding=6)

    def _section(self, parent, title):
        card = ttk.Frame(parent, padding=(14, 10), style="Card.TFrame")
        card.pack(fill="x", pady=(0, 10))
        ttk.Label(card, text=title, style="Section.TLabel").pack(anchor="w", pady=(0, 6))
        return card

    # ------------------------------------------------------------ form
    def mode_changed(self, keep_minutes=False):
        mode = self.mode.get()
        self.mode_hint.set(MODES[mode][1])
        if not keep_minutes:
            self.minutes.set(str(DEFAULT_MINUTES[mode]))
        if not self.running:
            self.fields["attacks"].state(["disabled" if mode == "rallies" else "!disabled"])
            self.fields["joins"].state(["disabled" if mode == "goldies" else "!disabled"])

    @property
    def running(self) -> bool:
        return self.worker is not None and self.worker.is_alive()

    def set_form_enabled(self, enabled: bool):
        flag = "!disabled" if enabled else "disabled"
        for widget in (self.devices, self.refresh_button, self.background_box, *self.fields.values()):
            widget.state([flag])
        for button in self.mode_buttons:
            button.configure(state="normal" if enabled else "disabled")
        if enabled:
            self.mode_changed(keep_minutes=True)

    def write_log(self, line: str):
        self.log.configure(state="normal")
        self.log.insert("end", line + "\n")
        if int(self.log.index("end-1c").split(".")[0]) > 500:
            self.log.delete("1.0", "100.0")
        self.log.see("end")
        self.log.configure(state="disabled")

    # ------------------------------------------------------------ devices
    def refresh(self):
        self.status.set("Looking for BlueStacks devices…")
        self.refresh_button.state(["disabled"])

        def work():
            try:
                devices = [d.serial for d in Adb(find_adb()).devices() if d.state == "device"]
                self.events.put(("devices", devices))
            except DeviceError as exc:
                self.events.put(("devices_error", str(exc)))
        threading.Thread(target=work, daemon=True).start()

    def devices_found(self, serials):
        self.refresh_button.state(["!disabled"])
        self.devices["values"] = serials
        if not self.serial.get() and len(serials) == 1:
            self.serial.set(serials[0])
        if serials:
            self.status.set("Ready. Choose a mode and press Start.")
        else:
            self.status.set("No BlueStacks device found. Open BlueStacks, enable ADB and click Refresh.")

    # ------------------------------------------------------------ session
    def toggle(self):
        if self.running:
            self.stop()
        else:
            self.start()

    def start(self):
        try:
            options = session_options(self.serial.get(), self.mode.get(), self.minutes.get(), self.attacks.get(),
                                      self.joins.get(), self.refills.get(), self.background.get())
        except ValueError as exc:
            messagebox.showwarning("AutoZombie", str(exc), parent=self.window)
            return
        save_settings({"serial": options.serial, "mode": options.mode, "minutes": self.minutes.get(),
                       "attacks": self.attacks.get(), "joins": self.joins.get(), "refills": self.refills.get(),
                       "background": options.background})
        self.stop_event = threading.Event()
        stop_event = self.stop_event
        self.set_form_enabled(False)
        self.start_button.configure(text="Stop", background=STOP, activebackground=STOP_ACTIVE)
        self.status.set(f"Starting {MODES[options.mode][0]}…")
        self.write_log(f"— {MODES[options.mode][0]} on {options.serial} —")

        def work():
            try:
                from .agent import Agent
                agent = Agent(**options.agent_kwargs(), stop_event=stop_event,
                              on_log=lambda line: self.events.put(("log", line)))
                if stop_event.is_set():
                    self.events.put(("done", "Stopped."))
                    return
                self.events.put(("running", MODES[options.mode][0]))
                agent.run()
                self.events.put(("done", "Session finished."))
            except DeviceError as exc:
                self.events.put(("failed", f"BlueStacks connection error: {exc}"))
            except Exception as exc:  # Shown to the user instead of a hidden console.
                self.events.put(("failed", str(exc) or type(exc).__name__))
        self.worker = threading.Thread(target=work, daemon=True)
        self.worker.start()

    def stop(self):
        if self.stop_event is not None:
            self.stop_event.set()
        self.start_button.configure(text="Stopping…", state="disabled")
        self.status.set("Stopping after the current step…")

    def finished(self, message: str, failed: bool = False):
        self.worker = None
        self.start_button.configure(text="Start", state="normal", background=ACCENT, activebackground=ACCENT_ACTIVE)
        self.set_form_enabled(True)
        self.status.set(message)
        if failed:
            self.write_log(message)
            if not self.closing:
                messagebox.showerror("AutoZombie", message, parent=self.window)

    def poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "log":
                    self.write_log(value)
                elif kind == "running":
                    self.status.set(f"{value} running. Press Stop to end the session.")
                elif kind == "done":
                    self.finished(value)
                elif kind == "failed":
                    self.finished(value, failed=True)
                elif kind == "devices":
                    self.devices_found(value)
                elif kind == "devices_error":
                    self.refresh_button.state(["!disabled"])
                    self.status.set(value)
        except queue.Empty:
            pass
        if self.closing and not self.running:
            self.window.destroy()
            return
        self.window.after(100, self.poll)

    # ------------------------------------------------------------ other windows
    def open_workbench(self):
        from .app import App
        if self.workbench is not None and self.workbench.window.winfo_exists():
            self.workbench.window.deiconify()
            self.workbench.window.lift()
            return
        self.workbench = App(tk.Toplevel(self.window))

    def close(self):
        if not self.running:
            self.window.destroy()
            return
        if not messagebox.askyesno("AutoZombie", "The agent is running. Stop it and close AutoZombie?", parent=self.window):
            return
        self.closing = True
        self.stop()


def main():
    window = tk.Tk()
    Launcher(window)
    window.mainloop()
