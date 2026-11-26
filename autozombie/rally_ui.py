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
        self.window.title("AutoZombie · Rally’de õpetamine")
        self.window.geometry("780x560")
        self.window.protocol("WM_DELETE_WINDOW", self.window.withdraw)
        body = ttk.Frame(self.window, padding=18)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="Golden Zombie rally’de õpetamine", font=("Segoe UI", 17, "bold")).pack(anchor="w")
        ttk.Label(body, text="Tee liitumine mängus ise. Märgista eri etappide pildid ja õpeta ekraanide eristamist.", wraplength=730).pack(anchor="w", pady=8)
        self.split = tk.StringVar(value="Õpe")
        self.label = tk.StringVar(value=LABELS["rally_list"])
        session_row = ttk.Frame(body)
        session_row.pack(fill="x", pady=8)
        ttk.Combobox(session_row, textvariable=self.split, values=["Õpe", "Hindamine"], state="readonly", width=15).pack(side="left", padx=(0, 8))
        app.button(session_row, "Alusta uut seanssi", self.new_session)
        self.session_text = tk.StringVar(value="Alusta õppeseanssi.")
        ttk.Label(body, textvariable=self.session_text).pack(anchor="w")
        ttk.Label(body, text="Pildil nähtav etapp").pack(anchor="w", pady=(16, 4))
        ttk.Combobox(body, textvariable=self.label, values=list(LABELS.values()), state="readonly", width=42).pack(anchor="w")
        buttons = ttk.Frame(body)
        buttons.pack(fill="x", pady=12)
        app.button(buttons, "Salvesta värske näide seadmest", lambda: self.save(True))
        app.button(buttons, "Salvesta põhiakna pilt", lambda: self.save(False))
        action_row = ttk.Frame(body)
        action_row.pack(fill="x", pady=8)
        app.button(action_row, "Õpeta ja hinda", self.fit)
        app.button(action_row, "Tuvasta põhiakna etapp", self.predict)
        self.status = tk.StringVar(value="Õppeandmed ja mudel jäävad arvutisse. Mängu puudutusi ei saadeta.")
        ttk.Label(body, textvariable=self.status, wraplength=730).pack(anchor="w", pady=12)
        ttk.Label(body, text="Vähemalt 2 eri pilti iga õpetatava etapi kohta, vähemalt 2 etappi.\n"
                  "Hindamiseks tee eraldi käsitsi liitumine uues hindamisseansis.\n"
                  "Lisa ka muu rally, täis/aegunud rally ja laadimisvaate näiteid.\n\n"
                  "Mudeli tulemus kirjeldab ekraanietappi. See ei kinnita sihtmärgi taset,\n"
                  "vaba kohta, meeskonna sobivust ega liitumise lubatavust.", wraplength=730).pack(anchor="w", pady=8)

    def show(self):
        self.window.deiconify()
        self.window.lift()

    def new_session(self):
        try:
            split = "train" if self.split.get() == "Õpe" else "eval"
            self.session = self.dataset.new_session(split)
            self.session_text.set(f"Aktiivne seanss: {self.split.get()} · {self.session[:8]}")
            self.status.set("Seansi jaotus on fikseeritud. Uueks läbimänguks alusta uut seanssi.")
        except Exception as exc:
            self.app.error(exc)

    def save(self, fresh):
        if not self.session:
            self.app.error(ValueError("Alusta kõigepealt uut õppeseanssi."))
            return
        label = next(key for key, value in LABELS.items() if value == self.label.get())
        session = self.session
        if fresh:
            executable, serial = self.app.adb_path.get(), self.app.serial.get()
            if not serial:
                self.app.error(ValueError("Vali põhiaknas BlueStacksi seadme ID."))
                return
            operation_image = lambda: Adb(executable).screenshot(serial)
        else:
            if self.app.image is None:
                self.app.error(ValueError("Ava põhiaknas ekraanipilt."))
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
            self.status.set(f"Salvestatud: {LABELS[label]}. Kokku {count} märgistatud näidet.")
            self.app.status.set("Rally õppimiseks salvestati märgistatud ekraanipilt.")
        self.app.task(operation, done)

    def fit(self):
        def done(report):
            self.status.set(f"Mudel salvestatud. Hindamisel õigeid: {report['correct']}/{report['evaluation_count']}. "
                            f"Õpetatud etappe: {len(report['training_counts'])}/{len(LABELS)}. "
                            "See on esmane visuaalne mudel; automaatne liitumine on välja lülitatud.")
            self.app.status.set("Rally mudel ja hindamisaruanne salvestatud data/models/ kausta.")
        self.app.task(lambda: train(self.dataset, self.model_path), done)

    def predict(self):
        if self.app.image is None:
            self.app.error(ValueError("Ava põhiaknas pilt või võta uus ekraanipilt."))
            return
        image = self.app.image.copy()

        def operation():
            if not self.model_path.exists():
                raise ValueError("Kõigepealt kogu näited ning vajuta „Õpeta ja hinda“.")
            result = RallyModel.load(self.model_path).predict(image)
            path = self.root / "runs" / "rally-last-prediction.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(asdict(result), ensure_ascii=False, indent=2), encoding="utf-8")
            return result

        def done(result):
            self.status.set(f"Etapp: {LABELS[result.label]}. {result.reason} Liitumiskäsku ei saadeta.")
            self.app.status.set("Rally ekraanietapp tuvastatud; liitumise eeltingimused kontrollimata.")
        self.app.task(operation, done)
