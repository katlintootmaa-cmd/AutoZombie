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
        self.window.title("AutoZombie · Map zoom")
        self.window.geometry("660x340")
        self.window.protocol("WM_DELETE_WINDOW", self.window.withdraw)
        body = ttk.Frame(self.window, padding=18)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="BlueStacks map zoom", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(body, text="Open the world map first. These controls change the zoom in the game.", wraplength=620).pack(anchor="w", pady=10)
        row = ttk.Frame(body)
        row.pack(fill="x", pady=8)
        self.selection = tk.StringVar()
        self.choices = ttk.Combobox(row, textvariable=self.selection, state="readonly", width=44)
        self.choices.pack(side="left", padx=(0, 8))
        app.button(row, "Find windows", self.refresh)
        controls = ttk.Frame(body)
        controls.pack(fill="x", pady=12)
        app.button(controls, "− Zoom out", lambda: self.zoom("out"))
        app.button(controls, "+ Zoom in", lambda: self.zoom("in"))
        self.status = tk.StringVar(value="Select a BlueStacks window. Each press sends one zoom command.")
        ttk.Label(body, textvariable=self.status, wraplength=620).pack(anchor="w", pady=8)
        ttk.Label(body, text="BlueStacks zoom shortcuts: Ctrl + − / Ctrl + =.\n"
                  "Changing the zoom may require new zombie templates. These controls only send zoom commands.", wraplength=620).pack(anchor="w", pady=8)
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
            self.status.set("Select a window and choose a zoom direction." if windows else "No visible BlueStacks window found.")
        self.app.task(self.controller.backend.windows, done)

    def zoom(self, direction):
        if self.app.busy:
            return
        target = self.windows.get(self.selection.get())
        if target is None:
            self.app.error(ZoomError("Select a specific BlueStacks window before zooming."))
            return
        self.app.image = None
        self.app.matches = []
        self.app.selection = None
        self.app.drag = None
        self.app.update_selection_preview()
        self.app.canvas.delete("all")
        if hasattr(self.app, "workflow_window"):
            self.app.workflow_window.session = DryRunSession()
            self.app.workflow_window.show_text("Map zoom started. Capture a new screenshot and start a new simulation.")

        def operation():
            self.controller.zoom(target, direction)
            # ADB device selection and host-window selection are independent.
            # Do not silently assume they refer to the same emulator instance.
            path = self.root / "runs/zoom/last-command.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"window": target.title, "pid": target.pid, "direction": direction,
                                       "keyboard_command_sent": True, "zoom_verified": False}, indent=2), encoding="utf-8")

        def done(_):
            self.status.set("Zoom command sent to the selected BlueStacks window. Check the map and capture a new screenshot in the main window.")
            self.app.status.set("Zoom command sent. Capture a new screenshot to replace the cleared image.")
        self.app.task(operation, done)
