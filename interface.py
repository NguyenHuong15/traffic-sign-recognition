from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from detector import BOX_COLOR, draw_detections, load_image
from signs import sample_image
from yolo import model_ready


BG = "#10171e"
PANEL = "#1a242e"
CANVAS = "#0c1319"
BORDER = "#2a3945"
TEXT = "#f1f5f7"
MUTED = "#a5b6c2"
ACCENT = "#ffd45f"
FONT = "Segoe UI"
ENGINES = {"Mẫu cục bộ": "templates", "YOLOv8n (ONNX)": "yolo", "API FastAPI": "api"}


def label(parent, text, size=10, color=TEXT, bold=False, **kwargs):
    return tk.Label(parent, text=text, bg=parent.cget("bg"), fg=color,
                    font=(FONT, size, "bold" if bold else "normal"), **kwargs)


def button(parent, text, command, primary=False):
    return tk.Button(
        parent, text=text, command=command, bg=ACCENT if primary else BORDER,
        fg=BG if primary else TEXT, activebackground="#ffe29c" if primary else "#435969",
        activeforeground=BG if primary else TEXT, disabledforeground="#81939e",
        relief="flat", borderwidth=0, highlightthickness=1, highlightbackground=BORDER,
        highlightcolor=ACCENT, padx=14, pady=8, font=(FONT, 10, "bold"),
    )


class App:
    def __init__(self, root, recognize, engine, threshold, defaults):
        self.root = root
        self.recognize = recognize
        self.defaults = defaults
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.future = None
        self.image = None
        self.source_path = None
        self.photo = None
        self.photo_size = None
        self.name = None
        self.detections = []

        root.title("Traffic AI | Nhận diện biển báo giao thông")
        root.configure(bg=BG)
        root.geometry("1190x760")
        root.minsize(900, 640)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Control-o>", lambda event: self.open_image())
        root.bind("<Control-s>", lambda event: self.save_image())

        header = tk.Frame(root, bg=BG)
        header.pack(fill="x", padx=28, pady=(22, 18))
        label(header, "TRAFFIC AI", 10, ACCENT, True).pack(anchor="w")
        label(header, "Nhận diện biển báo giao thông", 24, bold=True).pack(anchor="w", pady=(2, 2))
        label(header, "Phát hiện vị trí và loại biển báo trong ảnh.", 11, MUTED).pack(anchor="w")

        body = tk.Frame(root, bg=BG)
        body.pack(fill="both", expand=True, padx=28, pady=(0, 24))
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        workspace = tk.Frame(body, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        workspace.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        side = tk.Frame(body, bg=PANEL, width=368, highlightbackground=BORDER, highlightthickness=1)
        side.grid(row=0, column=1, sticky="nsew")
        side.pack_propagate(False)

        toolbar = tk.Frame(workspace, bg=PANEL)
        toolbar.pack(fill="x", padx=15, pady=(13, 11))
        self.open_button = button(toolbar, "Mở ảnh…", self.open_image, primary=True)
        self.open_button.pack(side="left")
        self.sample_button = button(toolbar, "Ảnh mẫu", self.open_sample)
        self.sample_button.pack(side="left", padx=(8, 0))
        self.save_button = button(toolbar, "Lưu kết quả…", self.save_image)
        self.save_button.pack(side="right")

        self.preview = tk.Canvas(workspace, bg=CANVAS, highlightthickness=0, takefocus=False)
        self.preview.pack(fill="both", expand=True, padx=15)
        self.preview.bind("<Configure>", lambda event: self.render_preview())
        self.file_info = label(workspace, "", 9, MUTED, anchor="w")
        self.file_info.pack(fill="x", padx=16, pady=(8, 12))

        label(side, "Thiết lập", 15, bold=True).pack(anchor="w", padx=17, pady=(14, 8))
        label(side, "Bộ nhận diện", 10, MUTED).pack(anchor="w", padx=17)

        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TCombobox", fieldbackground=CANVAS, foreground=TEXT,
                        background=BORDER, arrowcolor=TEXT, bordercolor=BORDER, padding=5)
        style.map("TCombobox", fieldbackground=[("readonly", CANVAS)],
                  foreground=[("readonly", TEXT)], selectbackground=[("readonly", CANVAS)],
                  selectforeground=[("readonly", TEXT)])
        style.configure("Treeview", background=CANVAS, fieldbackground=CANVAS,
                        foreground=TEXT, rowheight=30, font=(FONT, 9), borderwidth=0)
        style.map("Treeview", background=[("selected", BORDER)], foreground=[("selected", ACCENT)])
        style.configure("Treeview.Heading", background=BORDER, foreground=TEXT, font=(FONT, 9, "bold"))

        self.engine = ttk.Combobox(side, values=tuple(ENGINES), state="readonly", font=(FONT, 10))
        self.engine.set(next(name for name, key in ENGINES.items() if key == engine))
        self.engine.pack(fill="x", padx=17, pady=(4, 8))
        self.engine.bind("<<ComboboxSelected>>", self.change_engine)
        self.engine_info = label(side, "", 9, MUTED, justify="left", wraplength=328)
        self.engine_info.pack(anchor="w", padx=17)

        self.score_label = label(side, "", 10, MUTED)
        self.score_label.pack(anchor="w", padx=17, pady=(13, 0))
        self.slider = tk.Scale(side, from_=1, to=100, orient="horizontal",
                               showvalue=False, bg=PANEL, fg=TEXT, troughcolor=BORDER,
                               activebackground=ACCENT, borderwidth=0, highlightthickness=0,
                               command=self.change_threshold)
        self.slider.set(round(threshold * 100))
        self.slider.pack(fill="x", padx=16)

        self.run_button = button(side, "Nhận diện", self.run_detection, primary=True)
        self.run_button.pack(fill="x", padx=17, pady=(8, 14))
        tk.Frame(side, bg=BORDER, height=1).pack(fill="x", padx=17)
        self.result_title = label(side, "Kết quả", 15, bold=True)
        self.result_title.pack(anchor="w", padx=17, pady=(11, 2))
        self.status = label(side, "", 9, MUTED, justify="left", wraplength=328)
        self.status.pack(anchor="w", padx=17, pady=(0, 9))

        table = tk.Frame(side, bg=CANVAS, highlightbackground=BORDER, highlightthickness=1)
        table.pack(fill="both", expand=True, padx=17, pady=(0, 16))
        self.results = ttk.Treeview(table, columns=("code", "name", "score"), show="headings",
                                    selectmode="browse", height=4)
        self.results.heading("code", text="Mã biển", anchor="w")
        self.results.heading("name", text="Tên biển báo", anchor="w")
        self.results.heading("score", text="Điểm", anchor="e")
        self.results.column("code", width=67, minwidth=64, stretch=False)
        self.results.column("name", width=193, minwidth=90)
        self.results.column("score", width=48, minwidth=46, stretch=False, anchor="e")
        self.results.bind("<<TreeviewSelect>>", self.select_detection)
        scrollbar = ttk.Scrollbar(table, orient="vertical", command=self.results.yview)
        self.results.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.results.pack(side="left", fill="both", expand=True)

        self.update_engine_info()
        self.change_threshold()
        self.open_sample(auto_detect=engine in ("templates", "api") or model_ready())

    def update_engine_info(self):
        engine = ENGINES[self.engine.get()]
        if engine == "templates":
            text = "12 mẫu biển tròn. Xử lý trực tiếp trên máy."
        elif engine == "api":
            text = "Gửi ảnh tới FastAPI. Chế độ xử lý sẽ hiện khi có phản hồi."
        elif model_ready():
            text = "VTSR · 56 lớp biển báo Việt Nam."
        else:
            text = "Chưa có trọng số. Chạy python download_model.py."
        self.engine_info.configure(text=text)

    def change_engine(self, _event):
        self.update_engine_info()
        self.slider.set(round(self.defaults[ENGINES[self.engine.get()]] * 100))
        self.change_threshold()
        self.set_results([], "Bấm Nhận diện để chạy bộ nhận diện đã chọn.")

    def change_threshold(self, _value=None):
        engine = ENGINES[self.engine.get()]
        metric = "Điểm khớp tối thiểu" if engine == "templates" else "Độ tin cậy tối thiểu"
        self.score_label.configure(text=f"{metric}  {self.slider.get()}%")

    def open_image(self):
        if self.future:
            return
        path = filedialog.askopenfilename(parent=self.root, title="Chọn ảnh biển báo",
                                          filetypes=[("Ảnh", "*.jpg *.jpeg *.png *.webp *.bmp")])
        if path:
            path = Path(path)
            try:
                image = load_image(path)
            except ValueError as error:
                messagebox.showerror("Lỗi mở ảnh", str(error), parent=self.root)
                return
            self.set_image(image, path.name, path)
            self.run_detection()

    def open_sample(self, auto_detect=True):
        self.set_image(sample_image(), "Ảnh minh họa tích hợp")
        if auto_detect:
            self.run_detection()

    def set_image(self, image, name, source_path=None):
        self.image = image
        self.source_path = source_path
        self.name = name
        self.photo_size = None
        self.file_info.configure(text=f"{name}  ·  {image.width} × {image.height} px")
        self.set_results([], "Đã mở ảnh.")

    def set_results(self, detections, status):
        self.detections = detections
        self.result_title.configure(text=f"Kết quả  ({len(detections)})" if detections else "Kết quả")
        self.status.configure(text=status)
        self.results.delete(*self.results.get_children())
        for index, detection in enumerate(detections):
            self.results.insert("", "end", iid=str(index),
                                values=(detection.code, detection.name, f"{detection.score:.0%}"))
        self.save_button.configure(state="normal" if detections else "disabled")
        self.render_preview()

    def run_detection(self):
        if self.future or self.image is None:
            return
        self.update_engine_info()
        self.set_results([], "Đang nhận diện…")
        self.set_processing(True)
        self.future = self.worker.submit(self.recognize, self.image, ENGINES[self.engine.get()],
                                         self.slider.get() / 100, self.source_path)
        self.root.after(35, self.collect_results)

    def set_processing(self, running):
        state = "disabled" if running else "normal"
        for control in (self.open_button, self.sample_button, self.run_button, self.slider):
            control.configure(state=state)
        self.engine.configure(state="disabled" if running else "readonly")

    def collect_results(self):
        if not self.future.done():
            self.root.after(35, self.collect_results)
            return
        try:
            detections, mode = self.future.result()
        except Exception as error:
            self.set_results([], "Lỗi nhận diện.")
            messagebox.showerror("Lỗi nhận diện", str(error), parent=self.root)
        else:
            if mode == "mock":
                self.engine_info.configure(text="FastAPI · Kết quả giả lập.")
            elif mode == "model":
                self.engine_info.configure(text="FastAPI · Kết quả từ mô hình nhận diện.")
            self.set_results(detections, "Chọn một dòng để làm nổi bật vị trí." if detections
                             else "Không tìm thấy biển báo đạt ngưỡng đã chọn.")
        finally:
            self.future = None
            self.set_processing(False)

    def render_preview(self):
        if self.image is None:
            return
        width, height = self.preview.winfo_width(), self.preview.winfo_height()
        factor = min((width - 12) / self.image.width, (height - 12) / self.image.height)
        if factor <= 0:
            return
        size = max(1, round(self.image.width * factor)), max(1, round(self.image.height * factor))
        if size != self.photo_size:
            scaled = self.image.resize(size, Image.Resampling.LANCZOS)
            self.photo = ImageTk.PhotoImage(scaled, master=self.root)
            self.photo_size = size
        x, y = (width - size[0]) // 2, (height - size[1]) // 2
        self.preview.delete("all")
        self.preview.create_image(x, y, anchor="nw", image=self.photo)
        selected = self.results.selection()
        for index, detection in enumerate(self.detections):
            left, top, right, bottom = detection.box
            left, right = x + left * factor, x + right * factor
            top, bottom = y + top * factor, y + bottom * factor
            active = str(index) in selected
            color = "#f9fcff" if active else BOX_COLOR
            self.preview.create_rectangle(left, top, right, bottom, outline=color, width=3 if active else 2)
            tag_top = max(y, top - 21)
            tag_left = max(x, min(left, x + size[0] - 79))
            self.preview.create_rectangle(tag_left, tag_top, tag_left + 79, tag_top + 21, fill=color, width=0)
            self.preview.create_text(tag_left + 5, tag_top + 10, anchor="w", fill=BG,
                                     font=(FONT, 9, "bold"), text=f"{index + 1} · {detection.code}")

    def select_detection(self, _event):
        selection = self.results.selection()
        if selection:
            detected = self.detections[int(selection[0])]
            self.status.configure(text=f"{detected.code} · {detected.name} · {detected.score:.0%}")
        self.render_preview()

    def save_image(self):
        if self.future or not self.detections:
            return
        path = filedialog.asksaveasfilename(parent=self.root, title="Lưu ảnh kết quả",
                                            defaultextension=".png", filetypes=[("Ảnh PNG", "*.png")],
                                            initialfile=f"{Path(self.name).stem}-ket-qua.png")
        if path:
            try:
                draw_detections(self.image, self.detections).save(path)
            except (OSError, ValueError) as error:
                messagebox.showerror("Lỗi lưu ảnh", str(error), parent=self.root)
            else:
                self.status.configure(text=f"Đã lưu {Path(path).name}")

    def close(self):
        self.worker.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()


def launch(recognize, engine, threshold, defaults):
    root = tk.Tk()
    App(root, recognize, engine, threshold, defaults)
    root.mainloop()
