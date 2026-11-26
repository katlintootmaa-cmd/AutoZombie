"""Manual map zoom controls for one explicitly selected BlueStacks window."""

import json
import tkinter as tk
from tkinter import ttk

from .workflow import DryRunSession
from .zoom import BlueStacksZoom, ZoomError


class ZoomWindow:
    def __init__(self, app, root):
        self.app, self.root = app, root
        self.controller = BlueStacksZoom()
        self.windows = {}
        self.window = tk.Toplevel(app.window)
        self.window.title("AutoZombie · Mängukaardi suum")
        self.window.geometry("660x340")
        self.window.protocol("WM_DELETE_WINDOW", self.window.withdraw)
        body = ttk.Frame(self.window, padding=18)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="BlueStacksi mängukaardi suum", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(body, text="Need nupud muudavad päris mängukaardi suumi. Ava esmalt maailmakaart.", wraplength=620).pack(anchor="w", pady=10)
        row = ttk.Frame(body)
        row.pack(fill="x", pady=8)
        self.selection = tk.StringVar()
        self.choices = ttk.Combobox(row, textvariable=self.selection, state="readonly", width=44)
        self.choices.pack(side="left", padx=(0, 8))
        app.button(row, "Leia aknad", self.refresh)
        controls = ttk.Frame(body)
        controls.pack(fill="x", pady=12)
        app.button(controls, "− Kaugemale", lambda: self.zoom("out"))
        app.button(controls, "+ Lähemale", lambda: self.zoom("in"))
        self.status = tk.StringVar(value="Vali BlueStacksi aken. Üks vajutus saadab ühe suumikäsu.")
        ttk.Label(body, textvariable=self.status, wraplength=620).pack(anchor="w", pady=8)
        ttk.Label(body, text="BlueStacksi suumiklahvid: Ctrl + − / Ctrl + =.\n"
                  "Suumi muutmine võib nõuda uusi zombimalle. Rünnakuid ega oste siin ei tehta.", wraplength=620).pack(anchor="w", pady=8)
        self.refresh()

    def show(self):
        self.window.deiconify()
        self.window.lift()

    def refresh(self):
        config = self.root / "configs/zoom.json"
        preferred = json.loads(config.read_text(encoding="utf-8")).get("preferred_window_title") if config.exists() else None

        def done(windows):
            self.windows = {f"{window.title} · PID {window.pid}": window for window in windows}
            self.choices["values"] = list(self.windows)
            if self.selection.get() not in self.windows:
                matches = [key for key, window in self.windows.items() if window.title == preferred]
                self.selection.set(matches[0] if len(matches) == 1 else "")
            self.status.set("Vali aken ning suuna nupp." if windows else "BlueStacksi nähtavat akent ei leitud.")
        self.app.task(self.controller.backend.windows, done)

    def zoom(self, direction):
        if self.app.busy:
            return
        target = self.windows.get(self.selection.get())
        if target is None:
            self.app.error(ZoomError("Vali enne suumimist konkreetne BlueStacksi aken."))
            return
        self.app.image = None
        self.app.matches = []
        self.app.selection = None
        self.app.drag = None
        self.app.update_selection_preview()
        self.app.canvas.delete("all")
        if hasattr(self.app, "workflow_window"):
            self.app.workflow_window.session = DryRunSession()
            self.app.workflow_window.show_text("Alustati kaardisuumi juhtimist. Loe uus pilt ja alusta uut simulatsiooni.")

        def operation():
            self.controller.zoom(target, direction)
            # ADB device selection and host-window selection are independent.
            # Do not silently assume they refer to the same emulator instance.
            path = self.root / "runs/zoom/last-command.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"window": target.title, "pid": target.pid, "direction": direction,
                                       "keyboard_command_sent": True, "zoom_verified": False}, indent=2), encoding="utf-8")

        def done(_):
            self.status.set("Suumikäsk saadetud valitud BlueStacksi aknasse. Vaata mängukaarti ning võta põhiaknas uus ekraanipilt.")
            self.app.status.set("Mängukaardile saadeti suumikäsk. Eelmine pilt eemaldati; võta uus ekraanipilt.")
        self.app.task(operation, done)
