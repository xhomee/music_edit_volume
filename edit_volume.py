import subprocess
import threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# Перетягування файлів працює, якщо встановлено tkinterdnd2:
#   pip install tkinterdnd2
# Якщо ні — просто користуйся кнопкою «Додати…» (теж можна вибрати багато файлів).
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    DND_AVAILABLE = True
except ImportError:
    DND_AVAILABLE = False

SUPPORTED = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus"}


def vol_suffix(vol: float) -> str:
    # 0.3 -> "0_3", 1.0 -> "1"
    return f"{vol:g}".replace(".", "_")


class VolumeApp:
    def __init__(self, root):
        self.root = root
        self.files = []
        self.processing = False

        root.title("Зменшення гучності (FFmpeg)")
        root.geometry("560x540")
        root.minsize(480, 480)

        pad = {"padx": 12, "pady": 6}

        # ---- Файли ----
        top = ttk.Frame(root)
        top.pack(fill="x", **pad)
        ttk.Label(top, text="Файли", font=("", 11, "bold")).pack(side="left")
        ttk.Button(top, text="Додати…", command=self.add_files).pack(side="right")
        ttk.Button(top, text="Очистити", command=self.clear_files).pack(
            side="right", padx=(0, 6))

        list_frame = ttk.Frame(root)
        list_frame.pack(fill="both", expand=True, padx=12)
        self.listbox = tk.Listbox(list_frame, selectmode="extended",
                                  activestyle="none")
        self.listbox.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(list_frame, orient="vertical",
                           command=self.listbox.yview)
        sb.pack(side="right", fill="y")
        self.listbox.config(yscrollcommand=sb.set)

        hint = ("Перетягни файли сюди або натисни «Додати…»" if DND_AVAILABLE
                else "Натисни «Додати…» — можна вибрати кілька файлів одразу")
        ttk.Label(root, text=hint, foreground="#888").pack(
            anchor="w", padx=12, pady=(4, 0))

        if DND_AVAILABLE:
            self.listbox.drop_target_register(DND_FILES)
            self.listbox.dnd_bind("<<Drop>>", self.on_drop)

        # ---- Гучність ----
        vframe = ttk.LabelFrame(root, text="Гучність")
        vframe.pack(fill="x", **pad)
        self.vol = tk.DoubleVar(value=0.3)
        self.vol_label = ttk.Label(vframe, text="0.30", width=6,
                                   font=("", 11, "bold"))
        self.vol_label.pack(side="right", padx=10)
        scale = ttk.Scale(vframe, from_=0.05, to=1.0, variable=self.vol,
                          command=self.on_vol_change)
        scale.pack(side="left", fill="x", expand=True, padx=10, pady=8)

        preset = ttk.Frame(root)
        preset.pack(fill="x", padx=12)
        ttk.Label(preset, text="Пресети:").pack(side="left", padx=(0, 6))
        for v in (0.1, 0.2, 0.3, 0.5, 0.7, 1.0):
            ttk.Button(preset, text=f"{v:g}", width=4,
                       command=lambda x=v: self.set_vol(x)).pack(side="left", padx=2)

        # ---- Куди зберігати ----
        oframe = ttk.Frame(root)
        oframe.pack(fill="x", **pad)
        self.same_folder = tk.BooleanVar(value=True)
        ttk.Checkbutton(oframe, text="Зберігати поряд з оригіналом (з суфіксом)",
                        variable=self.same_folder,
                        command=self.toggle_out).pack(anchor="w")
        self.out_dir = tk.StringVar(value="")
        self.out_row = ttk.Frame(oframe)
        self.out_entry = ttk.Entry(self.out_row, textvariable=self.out_dir)
        self.out_btn = ttk.Button(self.out_row, text="Папка…",
                                  command=self.pick_out)

        # ---- Запуск ----
        self.progress = ttk.Progressbar(root, mode="determinate")
        self.progress.pack(fill="x", padx=12, pady=(6, 2))
        self.status = ttk.Label(root, text="Готово до роботи")
        self.status.pack(anchor="w", padx=12)
        self.run_btn = ttk.Button(root, text="Зменшити гучність",
                                  command=self.start)
        self.run_btn.pack(fill="x", padx=12, pady=10)

    # ---- гучність ----
    def on_vol_change(self, _=None):
        self.vol_label.config(text=f"{self.vol.get():.2f}")

    def set_vol(self, v):
        self.vol.set(v)
        self.on_vol_change()

    # ---- файли ----
    def add_files(self):
        paths = filedialog.askopenfilenames(
            title="Виберіть аудіофайли",
            filetypes=[("Аудіо", "*.mp3 *.wav *.m4a *.aac *.flac *.ogg *.opus"),
                       ("Усі файли", "*.*")])
        self._add(paths)

    def on_drop(self, event):
        self._add(self.root.tk.splitlist(event.data))

    def _add(self, paths):
        for p in paths:
            path = Path(p)
            if path.suffix.lower() in SUPPORTED and path not in self.files:
                self.files.append(path)
                self.listbox.insert("end", path.name)
        self.update_status()

    def clear_files(self):
        self.files.clear()
        self.listbox.delete(0, "end")
        self.update_status()

    def update_status(self):
        n = len(self.files)
        self.status.config(text=f"Файлів: {n}" if n else "Готово до роботи")

    # ---- папка виводу ----
    def toggle_out(self):
        if self.same_folder.get():
            self.out_row.pack_forget()
        else:
            self.out_row.pack(fill="x", pady=(4, 0))
            self.out_entry.pack(side="left", fill="x", expand=True)
            self.out_btn.pack(side="right", padx=(6, 0))

    def pick_out(self):
        d = filedialog.askdirectory(title="Куди зберігати")
        if d:
            self.out_dir.set(d)

    # ---- обробка ----
    def start(self):
        if self.processing:
            return
        if not self.files:
            messagebox.showwarning("Немає файлів", "Спочатку додай файли.")
            return
        if not self.same_folder.get() and not self.out_dir.get():
            messagebox.showwarning("Немає папки", "Вибери папку для збереження.")
            return
        self.processing = True
        self.run_btn.config(state="disabled")
        threading.Thread(target=self.worker, daemon=True).start()

    def worker(self):
        vol = round(self.vol.get(), 2)
        suffix = vol_suffix(vol)
        total = len(self.files)
        errors = []

        self.ui(lambda: self.progress.config(maximum=total, value=0))

        for i, src in enumerate(self.files, 1):
            self.ui(lambda s=src.name, i=i:
                    self.status.config(text=f"({i}/{total}) {s}"))

            if self.same_folder.get():
                dst = src.with_name(f"{src.stem}_{suffix}{src.suffix}")
            else:
                dst = Path(self.out_dir.get()) / f"{src.stem}_{suffix}{src.suffix}"

            cmd = ["ffmpeg", "-y", "-i", str(src), "-filter:a", f"volume={vol}"]
            if src.suffix.lower() == ".mp3":
                cmd += ["-q:a", "0"]  # максимальна якість MP3
            cmd.append(str(dst))

            try:
                r = subprocess.run(cmd, capture_output=True)
                if r.returncode != 0:
                    errors.append(src.name)
            except FileNotFoundError:
                self.ui(lambda: messagebox.showerror(
                    "FFmpeg не знайдено",
                    "Встанови FFmpeg і додай його в PATH."))
                break

            self.ui(lambda i=i: self.progress.config(value=i))

        self.ui(lambda: self.finish(total, errors))

    def finish(self, total, errors):
        self.processing = False
        self.run_btn.config(state="normal")
        if errors:
            self.status.config(text=f"Готово з помилками: {len(errors)} із {total}")
            messagebox.showwarning(
                "Помилки", "Не вдалося обробити:\n" + "\n".join(errors))
        else:
            self.status.config(text=f"Готово. Оброблено {total}.")
            messagebox.showinfo("Готово", f"Оброблено файлів: {total}")

    def ui(self, fn):
        self.root.after(0, fn)


if __name__ == "__main__":
    root = TkinterDnD.Tk() if DND_AVAILABLE else tk.Tk()
    VolumeApp(root)
    root.mainloop()