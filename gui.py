"""Desktop recorder. All Tk updates run on the main thread."""

import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    from tkinter.scrolledtext import ScrolledText
except ImportError:
    raise SystemExit(
        "当前 Python 缺少 Tk 支持。可用 python realtime_translate.py 录音，或按 README 安装 Tk。"
    )

from trans.config import Config
from trans.pipeline import process
from trans.recording import input_devices, record, recording_path


class Application(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Trans · 英文录音与翻译")
        self.geometry("760x540")
        self.minsize(600, 420)
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.stop = threading.Event()
        self.task = None
        self.protocol("WM_DELETE_WINDOW", self.close)
        config = Config.load()
        self.key = tk.StringVar(value=config.api_key)
        self.model = tk.StringVar(value=config.model)
        self.whisper = tk.StringVar(value=config.whisper_model)
        self.base_url = config.base_url
        self.local = tk.BooleanVar(value=not config.api_key)
        self.directory = tk.StringVar(value=str(Path.cwd() / "output"))
        self.status = tk.StringVar(value="选择输入设备，停止录音后开始处理。")

        controls = ttk.Frame(self, padding=12)
        controls.pack(fill="x")
        controls.columnconfigure(1, weight=1)
        ttk.Label(controls, text="音频输入").grid(row=0, column=0, sticky="w")
        self.device = ttk.Combobox(controls, state="readonly")
        self.device.grid(row=0, column=1, sticky="ew", padx=8)
        ttk.Button(controls, text="刷新", command=self.refresh).grid(row=0, column=2)
        ttk.Label(controls, text="输出目录").grid(row=1, column=0, sticky="w")
        ttk.Entry(controls, textvariable=self.directory).grid(row=1, column=1, sticky="ew", padx=8)
        ttk.Button(controls, text="选择", command=self.select_folder).grid(row=1, column=2)

        actions = ttk.Frame(self, padding=(12, 0))
        actions.pack(fill="x")
        ttk.Checkbutton(actions, text="仅本地转录", variable=self.local).pack(side="left")
        ttk.Button(actions, text="模型与密钥", command=self.settings).pack(side="left", padx=12)
        self.button = ttk.Button(actions, text="开始录音", command=self.toggle)
        self.button.pack(side="right")
        ttk.Label(self, textvariable=self.status, padding=12, wraplength=700).pack(
            side="bottom", anchor="w"
        )
        self.text = ScrolledText(self, wrap="word", state="disabled", padx=10, pady=10)
        self.text.pack(fill="both", expand=True, padx=12, pady=(10, 0))
        self.refresh()

    def refresh(self):
        try:
            self.ids = input_devices()
            names = [f"{i}  {name}" for i, name in self.ids.items()]
            self.device["values"] = names
            if names:
                self.device.current(0)
            else:
                self.device.set("")
                self.status.set("没有输入设备，请连接后刷新。")
        except Exception as exc:
            self.status.set(str(exc))

    def select_folder(self):
        directory = filedialog.askdirectory(parent=self)
        if directory:
            self.directory.set(directory)

    def settings(self):
        dialog = tk.Toplevel(self)
        dialog.title("模型与密钥")
        dialog.transient(self)
        dialog.grab_set()
        for i, (label, var) in enumerate(
            [("Whisper", self.whisper), ("翻译模型", self.model), ("API Key", self.key)]
        ):
            ttk.Label(dialog, text=label).grid(row=i, column=0, padx=8, pady=6)
            ttk.Entry(dialog, textvariable=var, width=36, show="*" if var is self.key else "").grid(
                row=i, column=1, padx=8
            )
        ttk.Label(dialog, text="修改仅在本次运行生效。").grid(row=3, column=0, columnspan=2, pady=5)
        ttk.Button(dialog, text="完成", command=dialog.destroy).grid(
            row=4, column=0, columnspan=2, pady=8
        )

    def toggle(self):
        if self.task is not None:
            self.stop.set()
            self.button.configure(state="disabled", text="处理中")
            self.status.set("正在处理录音，首次使用可能需要下载模型。")
            return
        if self.device.current() < 0:
            messagebox.showerror("无法录音", "请先选择输入设备。")
            return
        config = Config(
            self.key.get().strip(),
            self.model.get().strip(),
            self.whisper.get().strip(),
            self.base_url,
        )
        try:
            config.validate(self.local.get())
        except ValueError:
            messagebox.showerror("缺少密钥", "请填写 API Key，或勾选仅本地转录。")
            return
        device = list(self.ids)[self.device.current()]
        self.stop.clear()
        self.task = self.worker.submit(
            self.run_capture,
            device,
            Path(self.directory.get()).expanduser(),
            config,
            self.local.get(),
        )
        self.button.configure(text="停止录音")
        self.status.set(f"正在录音 · {self.ids[device]}")
        self.after(150, self.poll)

    def run_capture(self, device, folder, config, local_only):
        with tempfile.TemporaryDirectory() as tmp:
            path = recording_path(Path(tmp))
            record(path, device, self.stop)
            return process(path, folder, config, local_only)

    def poll(self):
        if not self.task.done():
            self.after(150, self.poll)
            return
        try:
            result = self.task.result()
            sections = ["原始转录", result.transcript]
            if result.chinese:
                sections.extend(
                    [
                        "英文稿",
                        result.english.read_text(encoding="utf-8").strip(),
                        "中文稿",
                        result.chinese.read_text(encoding="utf-8").strip(),
                    ]
                )
            self.text.configure(state="normal")
            self.text.delete("1.0", "end")
            self.text.insert("end", "\n\n".join(sections))
            self.text.configure(state="disabled")
            self.status.set(f"已保存到 {result.english.parent}")
        except Exception as exc:
            self.status.set(str(exc))
            messagebox.showerror("处理失败", str(exc))
        finally:
            self.task = None
            self.button.configure(state="normal", text="开始录音")

    def close(self):
        if self.task is not None:
            self.status.set("请先停止录音并等待处理完成。")
            return
        self.worker.shutdown()
        self.destroy()


if __name__ == "__main__":
    Application().mainloop()
