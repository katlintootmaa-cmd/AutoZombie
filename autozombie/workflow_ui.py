"""Read-only desktop preview of proposed map-hunt actions."""

import json
import tkinter as tk
from tkinter import ttk

from .device import Adb
from .screen_model import train_screen_model
from .workflow import DryRunSession, SCREEN_NAMES, SQUAD_NAMES, WorkflowDetector, replay


class WorkflowWindow:
    def __init__(self, app, root):
        self.app, self.root = app, root
        self.detector = WorkflowDetector(root / "assets/workflow")
        self.session = DryRunSession()
        self.window = tk.Toplevel(app.window)
        self.window.title("AutoZombie · Attack simulation")
        self.window.geometry("820x600")
        self.window.protocol("WM_DELETE_WINDOW", self.window.withdraw)
        body = ttk.Frame(self.window, padding=16)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="Attack simulation", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(body, text="Preview the next proposed step. The simulation never clicks in the game, makes purchases or uses items.", wraplength=770).pack(anchor="w", pady=8)
        controls = ttk.Frame(body)
        controls.pack(fill="x", pady=8)
        ttk.Label(controls, text="Squad").pack(side="left", padx=(0, 6))
        self.squad = tk.StringVar(value="1")
        ttk.Combobox(controls, textvariable=self.squad, values=["1", "2", "3", "4"], state="readonly", width=3).pack(side="left", padx=(0, 10))
        app.button(controls, "Analyze main window image", lambda: self.inspect(False))
        app.button(controls, "Capture from device and analyze", lambda: self.inspect(True))
        second = ttk.Frame(body)
        second.pack(fill="x", pady=6)
        app.button(second, "Start new simulation", self.reset)
        app.button(second, "Review saved screenshots", self.replay)
        app.button(second, "Train on labeled images", self.train)
        self.text = tk.Text(body, wrap="word", font=("Segoe UI", 11), padx=10, pady=10)
        self.text.pack(fill="both", expand=True, pady=10)
        self.show_text("Open an image in the main window or select a connected BlueStacks device, then analyze the screen.")

    def show(self):
        self.window.deiconify()
        self.window.lift()

    def show_text(self, content):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", content)
        self.text.configure(state="disabled")

    def reset(self):
        self.session = DryRunSession()
        self.show_text("New simulation started. Game state is unaffected.")

    def inspect(self, fresh):
        squad = int(self.squad.get())
        if fresh:
            executable, serial = self.app.adb_path.get(), self.app.serial.get()
            if not serial:
                self.app.error(ValueError("Select a BlueStacks device ID in the main window."))
                return
            get_image = lambda: Adb(executable).screenshot(serial)
        else:
            if self.app.image is None:
                self.app.error(ValueError("Open a screenshot in the main window."))
                return
            snapshot = self.app.image.copy()
            get_image = lambda: snapshot

        def operation():
            image = get_image()
            result = self.session.inspect(self.detector.observe(image), squad)
            path = self.root / "runs/workflow/last-observation.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
            return image, result

        def done(value):
            image, result = value
            self.app.set_image(image)
            observation, proposal = result["observation"], result["proposal"]
            lines = [f"Screen: {SCREEN_NAMES[observation['screen']]}", f"Step: {result['step']}", "",
                     proposal["explanation"]]
            learned = observation.get("learned")
            if learned:
                names = {**SCREEN_NAMES, "rally": "Rally screen"}
                lines += ["", f"Trained model: {names.get(learned['label'], learned['label'])}."]
                if learned["abstained"]:
                    lines += ["The trained model could not identify the screen."]
                elif not learned["agrees_with_markers"]:
                    lines += ["The model and templates disagree. Review the screenshot manually. Model predictions alone cannot authorize actions."]
                else:
                    lines += ["The trained model and templates agree on the screen."]
            if observation["squads"]:
                lines += ["", "Squads: " + ", ".join(f"{n}: {SQUAD_NAMES[state]}" for n, state in observation["squads"].items())]
            if proposal["point"]:
                lines += [f"Proposed coordinates: {tuple(proposal['point'])}"]
            if proposal["missing_checks"]:
                lines += ["", "Still to verify:"] + [f"• {check}" for check in proposal["missing_checks"]]
            if result["repeated_frame"]:
                lines += ["", "The screenshot is unchanged. The simulation stays on this step."]
            lines += ["", "No actions were sent. The simulation cannot read numeric target levels or stamina yet."]
            self.show_text("\n".join(lines))
            self.app.status.set("Attack simulation results are in a separate window.")
        self.app.task(operation, done)

    def train(self):
        def operation():
            report = train_screen_model(self.root)
            detector = WorkflowDetector(self.root / "assets/workflow")
            return report, detector

        def done(result):
            report, self.detector = result
            self.session = DryRunSession()
            self.show_text(f"Training images: {report['training_count']}\n"
                           f"Separate evaluation images: {report['evaluation_count']}\n"
                           f"Correct predictions: {report['correct']}/{report['evaluation_count']}\n\n"
                           "Model loaded. It identifies game screens and never attacks or makes purchases.\n"
                           "Report: data/models/screens.json\n"
                           "Training uses only reviewed, labeled images. New files need manual labels.")
            self.app.status.set("The local screen model has been retrained and loaded.")
        self.app.task(operation, done)

    def replay(self):
        squad = int(self.squad.get())

        def done(report):
            lines = [f"Screenshots checked: {report['frame_count']}", ""]
            for result in report["results"]:
                lines += [f"{result['file']}: {SCREEN_NAMES[result['observation']['screen']]} → {result['proposal']['action']}"]
            lines += ["", "Report: runs/workflow/replay.json", "The screenshot sequence may omit steps. Independent evaluation requires a separate dataset."]
            self.show_text("\n".join(lines))
            self.app.status.set("Saved screenshot simulation complete.")
        self.app.task(lambda: replay(self.detector, self.root / "data/captures",
                                    self.root / "runs/workflow/replay.json", squad), done)
