"""Manual teaching window. Captures are explicitly labeled by the user."""

from dataclasses import asdict
import json
import tkinter as tk
from tkinter import ttk

from .device import Adb
from .rally import LABELS, RallyDataset, RallyModel, train


class RallyWindow:
    def __init__(self, app, root):
        self.app = app
        self.root = root
        self.dataset = RallyDataset(root / "data" / "rally")
        self.model_path = root / "data" / "models" / "rally.npz"
        self.session = None
        self.window = tk.Toplevel(app.window)
        self.window.title("AutoZombie · Rally training")
        self.window.geometry("780x560")
        self.window.protocol("WM_DELETE_WINDOW", self.window.withdraw)
        body = ttk.Frame(self.window, padding=18)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="Golden Zombie rally training", font=("Segoe UI", 17, "bold")).pack(anchor="w")
        ttk.Label(body, text="Join a rally manually in the game. Label screenshots from each stage to train the screen model.", wraplength=730).pack(anchor="w", pady=8)
        self.split = tk.StringVar(value="Training")
        self.label = tk.StringVar(value=LABELS["rally_list"])
        session_row = ttk.Frame(body)
        session_row.pack(fill="x", pady=8)
        ttk.Combobox(session_row, textvariable=self.split, values=["Training", "Evaluation"], state="readonly", width=15).pack(side="left", padx=(0, 8))
        app.button(session_row, "Start new session", self.new_session)
        self.session_text = tk.StringVar(value="Start a training session.")
        ttk.Label(body, textvariable=self.session_text).pack(anchor="w")
        ttk.Label(body, text="Stage shown in screenshot").pack(anchor="w", pady=(16, 4))
        ttk.Combobox(body, textvariable=self.label, values=list(LABELS.values()), state="readonly", width=42).pack(anchor="w")
        buttons = ttk.Frame(body)
        buttons.pack(fill="x", pady=12)
        app.button(buttons, "Capture and save from device", lambda: self.save(True))
        app.button(buttons, "Save main window image", lambda: self.save(False))
        action_row = ttk.Frame(body)
        action_row.pack(fill="x", pady=8)
        app.button(action_row, "Train and evaluate", self.fit)
        app.button(action_row, "Identify stage in main window", self.predict)
        self.status = tk.StringVar(value="Training data and the model stay on this computer. The training window sends no game input.")
        ttk.Label(body, textvariable=self.status, wraplength=730).pack(anchor="w", pady=12)
        ttk.Label(body, text="Capture at least two distinct images per stage for at least two stages.\n"
                  "For evaluation, join a different rally manually in a new evaluation session.\n"
                  "Include examples of other rallies, full or expired rallies, and loading screens.\n\n"
                  "The model identifies the screen stage. Verify the target level, available slot,\n"
                  "squad eligibility and join conditions separately.", wraplength=730).pack(anchor="w", pady=8)

    def show(self):
        self.window.deiconify()
        self.window.lift()

    def new_session(self):
        try:
            split = "train" if self.split.get() == "Training" else "eval"
            self.session = self.dataset.new_session(split)
            self.session_text.set(f"Active session: {self.split.get()} · {self.session[:8]}")
            self.status.set("This session's dataset split is fixed. Start a new session for another playthrough.")
        except Exception as exc:
            self.app.error(exc)

    def save(self, fresh):
        if not self.session:
            self.app.error(ValueError("Start a new training session first."))
            return
        label = next(key for key, value in LABELS.items() if value == self.label.get())
        session = self.session
        if fresh:
            executable, serial = self.app.adb_path.get(), self.app.serial.get()
            if not serial:
                self.app.error(ValueError("Select a BlueStacks device ID in the main window."))
                return
            operation_image = lambda: Adb(executable).screenshot(serial)
        else:
            if self.app.image is None:
                self.app.error(ValueError("Open a screenshot in the main window."))
                return
            snapshot = self.app.image.copy()
            operation_image = lambda: snapshot

        def operation():
            image = operation_image()
            self.dataset.add(image, label, session)
            return image, len(self.dataset.records())

        def done(result):
            image, count = result
            self.app.set_image(image)
            self.status.set(f"Saved: {LABELS[label]}. Total labeled examples: {count}.")
            self.app.status.set("Saved a labeled screenshot for rally training.")
        self.app.task(operation, done)

    def fit(self):
        def done(report):
            self.status.set(f"Model saved. Correct predictions: {report['correct']}/{report['evaluation_count']}. "
                            f"Stages trained: {len(report['training_counts'])}/{len(LABELS)}. "
                            "This visual model is for screen recognition. Automatic joining is disabled in this window.")
            self.app.status.set("Saved the rally model and evaluation report in data/models/.")
        self.app.task(lambda: train(self.dataset, self.model_path), done)

    def predict(self):
        if self.app.image is None:
            self.app.error(ValueError("Open an image in the main window or capture a new screenshot."))
            return
        image = self.app.image.copy()

        def operation():
            if not self.model_path.exists():
                raise ValueError("Collect examples, then click “Train and evaluate”.")
            result = RallyModel.load(self.model_path).predict(image)
            path = self.root / "runs" / "rally-last-prediction.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(asdict(result), ensure_ascii=False, indent=2), encoding="utf-8")
            return result

        def done(result):
            self.status.set(f"Stage: {LABELS[result.label]}. {result.reason} No join command was sent.")
            self.app.status.set("Rally stage identified. Join requirements still need verification.")
        self.app.task(operation, done)
