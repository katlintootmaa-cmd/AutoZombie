"""Tkinter desktop workbench for collecting and inspecting game screenshots."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from PIL import Image, ImageDraw, ImageTk

from . import __version__
from .device import Adb, find_adb
from .paths import ROOT
from .perception import load_template, locate, save_template, template_path, validate_template


class App:
    def __init__(self, window: tk.Tk):
        self.window = window
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.busy = False
        self.closed = False
        self.image = None
        self.matches = []
        self.selection = None
        self.selection_info = tk.StringVar(value="No selection. Drag over the icon you want to select.")
        self.drag = None
        self.origin = (0, 0)
        self.display_size = (1, 1)
        self.adb_path = tk.StringVar(value=find_adb())
        self.serial = tk.StringVar()
        self.template = tk.StringVar()
        self.threshold = tk.StringVar(value="0.90")
        self.status = tk.StringVar(value="Select a device and capture a screenshot, or open an existing image.")
        window.title(f"AutoZombie {__version__} · BlueStacks workbench")
        window.geometry("1150x850")
        window.minsize(850, 650)
        window.protocol("WM_DELETE_WINDOW", self.close)
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TButton", padding=7)
        body = ttk.Frame(window, padding=14)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="AutoZombie", font=("Segoe UI", 22, "bold")).pack(anchor="w")
        ttk.Label(body, text="BlueStacks · detection, simulation and map zoom controls").pack(anchor="w", pady=(0, 10))
        connection = ttk.Frame(body)
        connection.pack(fill="x")
        ttk.Label(connection, text="ADB executable").pack(side="left")
        ttk.Entry(connection, textvariable=self.adb_path).pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(connection, text="Browse…", command=self.choose_adb).pack(side="left")
        self.buttons = []
        controls = ttk.Frame(body)
        controls.pack(fill="x", pady=8)
        self.button(controls, "Find devices", self.refresh)
        self.devices_box = ttk.Combobox(controls, textvariable=self.serial, state="readonly", width=24)
        self.devices_box.pack(side="left", padx=8)
        self.button(controls, "Capture screenshot", self.capture)
        self.button(controls, "Open image…", self.open_image)
        self.button(controls, "Rally training…", self.open_rally)
        templates = ttk.Frame(body)
        templates.pack(fill="x")
        self.button(templates, "Save selection as template…", self.crop)
        self.button(templates, "Open template…", self.choose_template)
        ttk.Label(templates, textvariable=self.template, width=25).pack(side="left", padx=8)
        ttk.Label(templates, text="Threshold").pack(side="left")
        ttk.Entry(templates, textvariable=self.threshold, width=6).pack(side="left", padx=5)
        self.button(templates, "Analyze", self.analyze)
        workflow_controls = ttk.Frame(body)
        workflow_controls.pack(fill="x", pady=(6, 0))
        self.button(workflow_controls, "Attack simulation…", self.open_workflow)
        self.button(workflow_controls, "Map zoom + / −…", self.open_zoom)
        ttk.Label(body, text="Drag a rectangle around a distinctive icon to create a template. Keep the scale and zoom consistent.").pack(anchor="w", pady=8)
        image_area = ttk.Frame(body)
        image_area.pack(fill="both", expand=True)
        sidebar = ttk.Frame(image_area, width=190, padding=(10, 0, 0, 0))
        sidebar.pack(side="right", fill="y")
        sidebar.pack_propagate(False)
        ttk.Label(sidebar, text="Template preview", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.preview = ttk.Label(sidebar, text="Select an area in the image", anchor="center")
        self.preview.pack(fill="x", pady=10)
        ttk.Label(sidebar, textvariable=self.selection_info, wraplength=175).pack(anchor="w")
        self.canvas = tk.Canvas(image_area, background="#18222c", highlightthickness=0, cursor="crosshair")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda event: self.render())
        self.canvas.bind("<ButtonPress-1>", self.begin_selection)
        self.canvas.bind("<B1-Motion>", self.move_selection)
        self.canvas.bind("<ButtonRelease-1>", self.end_selection)
        ttk.Label(body, textvariable=self.status, wraplength=1050).pack(anchor="w", pady=(10, 0))
        ttk.Label(body, text="Detection finds visual matches. Check the zombie level, stamina and attack eligibility separately.").pack(anchor="w", pady=(6, 0))

    def open_zoom(self):
        from .zoom_ui import ZoomWindow
        if not hasattr(self, "zoom_window"):
            self.zoom_window = ZoomWindow(self, ROOT)
        self.zoom_window.show()

    def open_workflow(self):
        from .workflow_ui import WorkflowWindow
        if not hasattr(self, "workflow_window"):
            self.workflow_window = WorkflowWindow(self, ROOT)
        self.workflow_window.show()

    def open_rally(self):
        from .rally_ui import RallyWindow
        if not hasattr(self, "rally_window"):
            self.rally_window = RallyWindow(self, ROOT)
        self.rally_window.show()

    def button(self, parent, text, command):
        button = ttk.Button(parent, text=text, command=command)
        button.pack(side="left", padx=(0, 5))
        self.buttons.append(button)
        return button

    def choose_adb(self):
        path = filedialog.askopenfilename(title="Select the BlueStacks HD-Adb.exe file", filetypes=[("ADB", "*.exe")])
        if path:
            self.adb_path.set(path)
            self.serial.set("")
            self.devices_box["values"] = ()

    def task(self, operation, done):
        if self.busy:
            return
        self.busy = True
        for button in self.buttons:
            button.state(["disabled"])
        self.status.set("Working…")
        future = self.executor.submit(operation)

        def poll():
            if self.closed:
                return
            if not future.done():
                self.window.after(80, poll)
                return
            self.busy = False
            for button in self.buttons:
                button.state(["!disabled"])
            try:
                done(future.result())
            except Exception as exc:
                self.error(exc)
        self.window.after(80, poll)

    def error(self, exc):
        self.status.set(str(exc))
        messagebox.showerror("AutoZombie", str(exc))

    def refresh(self):
        executable = self.adb_path.get()

        def done(devices):
            serials = [d.serial for d in devices if d.state == "device"]
            self.devices_box["values"] = serials
            if self.serial.get() not in serials:
                self.serial.set("")
            self.status.set("Select a device ID from the list." if serials else
                            "No devices found. In BlueStacks, open Settings → Advanced → Android Debug Bridge.")
        self.task(lambda: Adb(executable).devices(), done)

    def capture(self):
        executable, serial = self.adb_path.get(), self.serial.get()
        if not serial:
            self.error(ValueError("Click “Find devices” and select a device ID."))
            return

        def operation():
            folder = ROOT / "data" / "captures"
            folder.mkdir(parents=True, exist_ok=True)
            if len(list(folder.glob("*.png"))) >= 100:
                raise ValueError("The 100-image limit has been reached. Move the images you need to another folder to continue.")
            image = Adb(executable).screenshot(serial)
            path = folder / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ") + ".png")
            image.save(path)
            return image, path

        def done(result):
            image, path = result
            self.set_image(image)
            self.status.set(f"Saved: {path} · {image.width} × {image.height}")
        self.task(operation, done)

    def open_image(self):
        path = filedialog.askopenfilename(filetypes=[("Images", "*.png *.jpg *.jpeg")])
        if path:
            try:
                with Image.open(path) as image:
                    self.set_image(image.convert("RGB"))
                self.status.set(f"Opened: {path}")
            except Exception as exc:
                self.error(exc)

    def set_image(self, image):
        self.image = image
        self.matches = []
        self.selection = None
        self.drag = None
        self.update_selection_preview()
        self.render()

    def update_selection_preview(self):
        if self.image is None or self.selection is None:
            self.selection_info.set("No selection. Hold the left mouse button and drag over the icon.")
            self.preview.configure(image="", text="Select an area in the image")
            self.preview_photo = None
            return
        crop = self.image.crop(self.selection)
        try:
            validate_template(crop)
            self.selection_info.set(f"Selected: {crop.width} × {crop.height} px.\nClick “Save selection as template…”.")
        except ValueError as exc:
            self.selection_info.set(str(exc))
        crop.thumbnail((170, 170), Image.Resampling.LANCZOS)
        self.preview_photo = ImageTk.PhotoImage(crop)
        self.preview.configure(image=self.preview_photo, text="")

    def render(self):
        if self.image is None:
            return
        image = self.image.copy()
        draw = ImageDraw.Draw(image)
        for match in self.matches:
            draw.rectangle((match.x, match.y, match.x + match.width - 1, match.y + match.height - 1), outline="#38ef9b", width=3)
            draw.text((match.x, max(0, match.y - 14)), f"{match.score:.3f}", fill="#38ef9b")
        width, height = max(1, self.canvas.winfo_width()), max(1, self.canvas.winfo_height())
        image.thumbnail((width, height), Image.Resampling.LANCZOS)
        self.display_size = image.size
        self.origin = ((width - image.width) // 2, (height - image.height) // 2)
        self.photo = ImageTk.PhotoImage(image)
        self.canvas.delete("all")
        self.canvas.create_image(*self.origin, anchor="nw", image=self.photo)
        if self.selection:
            x1, y1, x2, y2 = self.selection
            sx, sy = image.width / self.image.width, image.height / self.image.height
            ox, oy = self.origin
            self.canvas.create_rectangle(ox + x1 * sx, oy + y1 * sy, ox + x2 * sx, oy + y2 * sy,
                                         outline="#ffc857", width=3, dash=(6, 3))

    def point(self, event):
        if self.image is None:
            return None
        x = (event.x - self.origin[0]) * self.image.width / self.display_size[0]
        y = (event.y - self.origin[1]) * self.image.height / self.display_size[1]
        return (min(self.image.width - 1, max(0, int(x))),
                min(self.image.height - 1, max(0, int(y))))

    def begin_selection(self, event):
        if not self.busy:
            if (self.image is None or not self.origin[0] <= event.x < self.origin[0] + self.display_size[0]
                    or not self.origin[1] <= event.y < self.origin[1] + self.display_size[1]):
                self.drag = None
                return
            self.drag = self.point(event)
            self.selection = None
            self.render()
            self.update_selection_preview()

    def move_selection(self, event):
        point = self.point(event)
        if self.drag and point and not self.busy:
            x, y = self.drag
            self.selection = (min(x, point[0]), min(y, point[1]), max(x, point[0]) + 1, max(y, point[1]) + 1)
            self.render()
            self.update_selection_preview()

    def end_selection(self, event):
        self.move_selection(event)
        self.drag = None

    def crop(self):
        if self.image is None:
            self.error(ValueError("Click “Capture screenshot” or “Open image…” first."))
            return
        if not self.selection:
            self.canvas.focus_set()
            self.status.set("Hold the left mouse button and drag over the icon. A yellow border marks the selection.")
            return
        try:
            crop = self.image.crop(self.selection)
            validate_template(crop)
            name = simpledialog.askstring("Save template", "Template name (for example, golden_zombie):",
                                          initialvalue="template_" + datetime.now().strftime("%Y%m%d_%H%M%S"), parent=self.window)
            if name is None:
                return
            path = template_path(ROOT / "assets" / "templates", name)
            if (path.exists() or path.with_suffix(".json").exists()) and not messagebox.askyesno(
                    "Template already exists", f"Overwrite the template “{path.name}”?", parent=self.window):
                return
            save_template(path, crop, self.image.size)
            self.template_path = path
            self.template.set(path.name)
            self.status.set(f"Template saved: {path}. You can now click “Analyze”.")
        except Exception as exc:
            self.error(exc)

    def choose_template(self):
        path = filedialog.askopenfilename(initialdir=ROOT / "assets" / "templates", filetypes=[("PNG template", "*.png")])
        if path:
            try:
                load_template(Path(path))
                self.template_path = Path(path)
                self.template.set(Path(path).name)
            except Exception as exc:
                self.error(exc)

    def analyze(self):
        if self.image is None or not self.template.get():
            self.error(ValueError("Open an image and choose or create a detection template."))
            return
        image, path = self.image.copy(), self.template_path
        try:
            threshold = float(self.threshold.get().replace(",", "."))
        except ValueError as exc:
            self.error(exc)
            return

        def operation():
            template, source_size = load_template(path)
            matches = locate(image, template, source_size, threshold)
            folder = ROOT / "runs"
            folder.mkdir(exist_ok=True)
            log = folder / "analysis.jsonl"
            if log.exists() and log.stat().st_size > 5_000_000:
                raise ValueError("The analysis log exceeds 5 MB. Archive runs/analysis.jsonl.")
            with log.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps({"time": datetime.now(timezone.utc).isoformat(),
                    "template": path.name, "source_size": image.size, "threshold": threshold,
                    "matches": [m.to_dict() for m in matches], "mode": "dry-run",
                    "attack_allowed": False, "reason": "Target level, stamina and squad are not verified"}) + "\n")
            return matches

        def done(matches):
            self.matches = matches
            self.render()
            self.status.set(f"Found {len(matches)} candidates (limit: 30). The score measures visual similarity. Attack eligibility still needs verification.")
        self.task(operation, done)

    def close(self):
        self.closed = True
        self.executor.shutdown(wait=False, cancel_futures=True)
        self.window.destroy()


def main(open_rally=False, open_workflow=False, open_zoom=False, image_path=None):
    window = tk.Tk()
    app = App(window)
    if image_path:
        try:
            with Image.open(image_path) as image:
                app.set_image(image.convert("RGB"))
            app.status.set(f"Opened saved image: {image_path}")
        except Exception as exc:
            app.error(exc)
    if open_rally:
        app.open_rally()
    if open_workflow:
        app.open_workflow()
        if image_path and app.image is not None:
            app.workflow_window.inspect(False)
    if open_zoom:
        app.open_zoom()
    window.mainloop()
