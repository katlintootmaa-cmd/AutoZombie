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
        self.window.title("AutoZombie · Rünnaku simulatsioon")
        self.window.geometry("820x600")
        self.window.protocol("WM_DELETE_WINDOW", self.window.withdraw)
        body = ttk.Frame(self.window, padding=16)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="Rünnaku simulatsioon", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(body, text="Näitab järgmist kavandatud sammu. Mängu klikke, oste ega esemete kasutamist ei tehta.", wraplength=770).pack(anchor="w", pady=8)
        controls = ttk.Frame(body)
        controls.pack(fill="x", pady=8)
        ttk.Label(controls, text="Meeskond").pack(side="left", padx=(0, 6))
        self.squad = tk.StringVar(value="1")
        ttk.Combobox(controls, textvariable=self.squad, values=["1", "2", "3", "4"], state="readonly", width=3).pack(side="left", padx=(0, 10))
        app.button(controls, "Analüüsi põhiakna pilti", lambda: self.inspect(False))
        app.button(controls, "Loe seadmest ja analüüsi", lambda: self.inspect(True))
        second = ttk.Frame(body)
        second.pack(fill="x", pady=6)
        app.button(second, "Alusta uut simulatsiooni", self.reset)
        app.button(second, "Kontrolli salvestatud pildiseeriat", self.replay)
        app.button(second, "Õpeta märgistatud piltidest", self.train)
        self.text = tk.Text(body, wrap="word", font=("Segoe UI", 11), padx=10, pady=10)
        self.text.pack(fill="both", expand=True, pady=10)
        self.show_text("Ava põhiaknas pilt või vali ühendatud BlueStacksi seade. Seejärel analüüsi vaadet.")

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
        self.show_text("Uus simulatsioon. Mängu olekut ei muudeta.")

    def inspect(self, fresh):
        squad = int(self.squad.get())
        if fresh:
            executable, serial = self.app.adb_path.get(), self.app.serial.get()
            if not serial:
                self.app.error(ValueError("Vali põhiaknas BlueStacksi seadme ID."))
                return
            get_image = lambda: Adb(executable).screenshot(serial)
        else:
            if self.app.image is None:
                self.app.error(ValueError("Ava põhiaknas ekraanipilt."))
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
            lines = [f"Vaade: {SCREEN_NAMES[observation['screen']]}", f"Samm: {result['step']}", "",
                     proposal["explanation"]]
            learned = observation.get("learned")
            if learned:
                names = {**SCREEN_NAMES, "rally": "Rally’de vaade"}
                lines += ["", f"Õpitud mudel: {names.get(learned['label'], learned['label'])}."]
                if learned["abstained"]:
                    lines += ["Õpitud mudel jättis vaate määramata."]
                elif not learned["agrees_with_markers"]:
                    lines += ["Mudeli ja mallide hinnangud erinevad. Vaata pilt üle; mudel ei anna tegevusluba."]
                else:
                    lines += ["Õpitud mudeli ja mallide vaatehinnangud ühtivad."]
            if observation["squads"]:
                lines += ["", "Meeskonnad: " + ", ".join(f"{n}: {SQUAD_NAMES[state]}" for n, state in observation["squads"].items())]
            if proposal["point"]:
                lines += [f"Kavandatud punkti asukoht: {tuple(proposal['point'])}"]
            if proposal["missing_checks"]:
                lines += ["", "Veel kontrollida:"] + [f"• {check}" for check in proposal["missing_checks"]]
            if result["repeated_frame"]:
                lines += ["", "Sama pilt: simulatsiooni samm ei edene."]
            lines += ["", "Tegevusi ei käivitatud. Sihtmärgi taseme ja stamina arvuline lugemine on veel lisamata."]
            self.show_text("\n".join(lines))
            self.app.status.set("Rünnaku simulatsiooni tulemus on eraldi aknas.")
        self.app.task(operation, done)

    def train(self):
        def operation():
            report = train_screen_model(self.root)
            detector = WorkflowDetector(self.root / "assets/workflow")
            return report, detector

        def done(result):
            report, self.detector = result
            self.session = DryRunSession()
            self.show_text(f"Õpetatud pilte: {report['training_count']}\n"
                           f"Eraldi hindamispilte: {report['evaluation_count']}\n"
                           f"Õigeid vaateid: {report['correct']}/{report['evaluation_count']}\n\n"
                           "Mudel on laaditud. See tunneb ekraanivaateid; rünnakuid ega oste ei tee.\n"
                           "Aruanne: data/models/screens.json\n"
                           "Õpetatakse ainult üle vaadatud ja märgistatud pilte; uued failid ei saa automaatselt oletuslikke märgendeid.")
            self.app.status.set("Kohalik ekraanivaadete mudel on uuesti õpetatud ja laaditud.")
        self.app.task(operation, done)

    def replay(self):
        squad = int(self.squad.get())

        def done(report):
            lines = [f"Kontrollitud pilte: {report['frame_count']}", ""]
            for result in report["results"]:
                lines += [f"{result['file']}: {SCREEN_NAMES[result['observation']['screen']]} → {result['proposal']['action']}"]
            lines += ["", "Raport: runs/workflow/replay.json", "Pildiseerias võib samme puudu olla; see ei ole sõltumatu kvaliteedihinnang."]
            self.show_text("\n".join(lines))
            self.app.status.set("Salvestatud piltide simulatsioon on valmis.")
        self.app.task(lambda: replay(self.detector, self.root / "data/captures",
                                    self.root / "runs/workflow/replay.json", squad), done)
