# -*- coding: utf-8 -*-
"""PDZ 自动截图转 PDF（Windows）

通过用户本机已获授权的超星阅读器显示页面，按指定按键翻页并截图，最后合成为 PDF。
不解析/解密 PDZ 文件，不绕过阅读器权限或 DRM。请仅处理自己有权保存的内容。
"""
from __future__ import annotations
import os
import sys
import time
import threading
import queue
import subprocess
import tempfile
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

APP_TITLE = "PDZ 自动截图转 PDF"

try:
    import pyautogui
    import mss
    from PIL import Image
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    import keyboard
except ImportError as exc:
    _MISSING = str(exc)
else:
    _MISSING = None


class RegionPicker(tk.Toplevel):
    """全屏拖动选择阅读器页面截图区域。"""
    def __init__(self, master, callback):
        super().__init__(master)
        self.callback = callback
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.28)
        self.configure(bg="black", cursor="crosshair")
        self.sw = self.winfo_screenwidth()
        self.sh = self.winfo_screenheight()
        self.geometry(f"{self.sw}x{self.sh}+0+0")
        self.canvas = tk.Canvas(self, bg="black", highlightthickness=0, cursor="crosshair")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.create_text(self.sw//2, 35,
            text="拖动鼠标框选书页区域；松开鼠标确认。按 Esc 取消。",
            fill="white", font=("Microsoft YaHei UI", 16, "bold"))
        self.start = None
        self.rect = None
        self.canvas.bind("<ButtonPress-1>", self.on_down)
        self.canvas.bind("<B1-Motion>", self.on_move)
        self.canvas.bind("<ButtonRelease-1>", self.on_up)
        self.bind("<Escape>", self.on_cancel)
        self.protocol("WM_DELETE_WINDOW", self.on_cancel)
        self.focus_force()

    def on_cancel(self, event=None):
        self.destroy()
        self.callback(None)

    def on_down(self, event):
        self.start = (event.x_root, event.y_root)
        if self.rect:
            self.canvas.delete(self.rect)
        self.rect = self.canvas.create_rectangle(event.x, event.y, event.x, event.y,
                                                  outline="#00ff66", width=3)

    def on_move(self, event):
        if self.start and self.rect:
            x0 = self.start[0]
            y0 = self.start[1]
            self.canvas.coords(self.rect, x0, y0, event.x_root, event.y_root)

    def on_up(self, event):
        if not self.start:
            return
        x0, y0 = self.start
        x1, y1 = event.x_root, event.y_root
        left, top = min(x0, x1), min(y0, y1)
        width, height = abs(x1-x0), abs(y1-y0)
        if width < 80 or height < 80:
            messagebox.showwarning("区域太小", "请重新框选完整书页区域。", parent=self)
            self.start = None
            return
        self.callback((left, top, width, height))
        self.destroy()


class App:
    def __init__(self, root):
        self.root = root
        root.title(APP_TITLE)
        root.geometry("760x640")
        root.minsize(700, 580)
        self.pdz = tk.StringVar()
        self.pdf = tk.StringVar()
        self.reader = tk.StringVar()
        self.pages = tk.StringVar(value="")
        self.interval = tk.StringVar(value="1.5")
        self.first_wait = tk.StringVar(value="5")
        self.turn_key = tk.StringVar(value="right")
        self.dpi = tk.StringVar(value="150")
        self.region = None
        self.busy = False
        self.stop_event = threading.Event()
        self.messages = queue.Queue()
        self._build()
        self.root.after(150, self._poll)

    def _build(self):
        pad = 12
        ttk.Label(self.root, text=APP_TITLE, font=("Microsoft YaHei UI", 19, "bold")).pack(pady=(18, 4))
        ttk.Label(self.root, text="自动翻页 → 页面截图 → 合并 PDF（需安装超星阅读器）",
                  font=("Microsoft YaHei UI", 10)).pack(pady=(0, 14))
        box = ttk.LabelFrame(self.root, text="文件", padding=pad)
        box.pack(fill="x", padx=18, pady=6)
        self._file_row(box, "PDZ 文件", self.pdz, self.pick_pdz, 0)
        self._file_row(box, "输出 PDF", self.pdf, self.pick_pdf, 1)
        self._file_row(box, "阅读器 EXE（可选）", self.reader, self.pick_reader, 2)

        settings = ttk.LabelFrame(self.root, text="采集设置", padding=pad)
        settings.pack(fill="x", padx=18, pady=8)
        ttk.Label(settings, text="总页数（必填）").grid(row=0, column=0, sticky="w", padx=5, pady=7)
        ttk.Entry(settings, textvariable=self.pages, width=12).grid(row=0, column=1, sticky="w", padx=5)
        ttk.Label(settings, text="翻页间隔（秒）").grid(row=0, column=2, sticky="w", padx=(22,5))
        ttk.Entry(settings, textvariable=self.interval, width=9).grid(row=0, column=3, sticky="w", padx=5)
        ttk.Label(settings, text="开始前等待（秒）").grid(row=1, column=0, sticky="w", padx=5, pady=7)
        ttk.Entry(settings, textvariable=self.first_wait, width=12).grid(row=1, column=1, sticky="w", padx=5)
        ttk.Label(settings, text="翻页按键").grid(row=1, column=2, sticky="w", padx=(22,5))
        ttk.Combobox(settings, textvariable=self.turn_key, values=["right", "pagedown", "down"],
                     state="readonly", width=10).grid(row=1, column=3, sticky="w", padx=5)
        ttk.Label(settings, text="PDF 分辨率 DPI").grid(row=2, column=0, sticky="w", padx=5, pady=7)
        ttk.Combobox(settings, textvariable=self.dpi, values=["100", "150", "200", "300"],
                     state="readonly", width=9).grid(row=2, column=1, sticky="w", padx=5)
        ttk.Label(settings, text="提示：页数按阅读器实际显示页数填写；建议先用 2–3 页测试。",
                  foreground="#555").grid(row=3, column=0, columnspan=4, sticky="w", padx=5, pady=(5,0))

        regionbox = ttk.LabelFrame(self.root, text="截图区域", padding=pad)
        regionbox.pack(fill="x", padx=18, pady=6)
        self.region_label = ttk.Label(regionbox, text="尚未选择（请先打开书籍并显示第一页）")
        self.region_label.pack(side="left", fill="x", expand=True)
        ttk.Button(regionbox, text="框选书页区域", command=self.pick_region).pack(side="right")

        actions = ttk.Frame(self.root)
        actions.pack(fill="x", padx=18, pady=12)
        self.open_btn = ttk.Button(actions, text="打开 PDZ 阅读器", command=self.open_pdz)
        self.open_btn.pack(side="left", padx=4)
        self.start_btn = ttk.Button(actions, text="开始自动采集并生成 PDF", command=self.start_capture)
        self.start_btn.pack(side="left", padx=4)
        self.stop_btn = ttk.Button(actions, text="停止", command=self.stop_capture, state="disabled")
        self.stop_btn.pack(side="left", padx=4)

        logbox = ttk.LabelFrame(self.root, text="运行日志", padding=8)
        logbox.pack(fill="both", expand=True, padx=18, pady=(0,15))
        self.log = tk.Text(logbox, height=9, wrap="word", state="disabled", font=("Consolas", 9))
        self.log.pack(fill="both", expand=True)
        self._log("准备就绪。请先打开 PDZ，在阅读器中显示要采集的起始页。")

    def _file_row(self, parent, label, var, command, row):
        ttk.Label(parent, text=label, width=17).grid(row=row, column=0, sticky="w", pady=5)
        ttk.Entry(parent, textvariable=var).grid(row=row, column=1, sticky="ew", padx=5, pady=5)
        ttk.Button(parent, text="浏览…", command=command).grid(row=row, column=2, padx=4)
        parent.columnconfigure(1, weight=1)

    def _log(self, msg):
        self.log.configure(state="normal")
        self.log.insert("end", time.strftime("[%H:%M:%S] ") + msg + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def pick_pdz(self):
        p = filedialog.askopenfilename(filetypes=[("超星 PDZ", "*.pdz"), ("所有文件", "*.*")])
        if p:
            self.pdz.set(p)
            self.pdf.set(os.path.splitext(p)[0] + ".pdf")

    def pick_pdf(self):
        p = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF 文件", "*.pdf")])
        if p: self.pdf.set(p)

    def pick_reader(self):
        p = filedialog.askopenfilename(filetypes=[("Windows 程序", "*.exe")])
        if p: self.reader.set(p)

    def open_pdz(self):
        p = self.pdz.get().strip().strip('"')
        if not p or not os.path.isfile(p):
            messagebox.showwarning("请选择文件", "请先选择有效的 PDZ 文件。")
            return
        try:
            exe = self.reader.get().strip().strip('"')
            if exe:
                if not os.path.isfile(exe): raise FileNotFoundError("找不到指定的阅读器 EXE")
                subprocess.Popen([exe, p])
            else:
                os.startfile(p)
            self._log("已请求打开 PDZ。请在阅读器中调整到起始页，并尽量最大化窗口。")
            messagebox.showinfo("下一步", "请在超星阅读器中打开书籍并显示起始页。\n\n然后回到本程序，点击“框选书页区域”，只框住书页内容。")
        except Exception as e:
            messagebox.showerror("打开失败", str(e))

    def pick_region(self):
        self.root.withdraw()
        self.root.after(350, lambda: RegionPicker(self.root, self._set_region))

    def _set_region(self, rect):
        self.root.deiconify()
        self.root.lift()
        if rect is None:
            self._log("已取消区域选择。")
            return
        self.region = rect
        x,y,w,h = rect
        self.region_label.configure(text=f"已选择：左 {x} / 上 {y} / 宽 {w} / 高 {h} 像素")
        self._log("截图区域已设置。请确认区域只包含书页，不包含工具栏、页码弹窗或其他窗口。")

    def start_capture(self):
        if self.busy: return
        pdz, out = self.pdz.get().strip(), self.pdf.get().strip()
        if not pdz or not os.path.isfile(pdz):
            messagebox.showwarning("缺少 PDZ", "请选择有效的 PDZ 文件。")
            return
        if not out.lower().endswith(".pdf"):
            messagebox.showwarning("输出路径", "输出文件名应以 .pdf 结尾。")
            return
        if not self.region:
            messagebox.showwarning("未选择区域", "请先框选阅读器中的书页区域。")
            return
        try:
            n = int(self.pages.get())
            delay = float(self.interval.get())
            wait = float(self.first_wait.get())
            dpi = int(self.dpi.get())
            if n < 1 or n > 5000 or delay < 0.3 or wait < 0 or dpi < 50:
                raise ValueError
        except ValueError:
            messagebox.showwarning("参数错误", "页数需为 1–5000；翻页间隔至少 0.3 秒；请检查其他数值。")
            return
        if os.path.exists(out) and not messagebox.askyesno("覆盖文件", f"文件已存在，是否覆盖？\n{out}"):
            return
        if not messagebox.askokcancel("开始前确认",
            f"即将采集 {n} 页。\n\n请确认：\n1. 阅读器已打开正确的书籍和起始页；\n2. 阅读器窗口不会被其他窗口遮挡；\n3. 已选中的截图区域准确。\n\n点击确定后程序会等待 {wait:g} 秒，然后自动翻页。\n采集期间按 Esc 可停止。"):
            return
        self.busy = True
        self.stop_event.clear()
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.open_btn.configure(state="disabled")
        self._log("采集启动。请立即切换到超星阅读器；采集期间不要操作鼠标或键盘。按 Esc 停止。")
        args = (self.region, n, delay, wait, dpi, self.turn_key.get(), out)
        self.root.iconify()
        threading.Thread(target=self._worker, args=args, daemon=True).start()

    def stop_capture(self):
        self.stop_event.set()
        self._log("已请求停止；程序将在当前安全节点结束。")

    def _worker(self, region, count, interval, first_wait, dpi, key, output):
        captured = []
        temp_dir = None
        try:
            left, top, width, height = region
            for sec in range(int(first_wait * 10)):
                if self.stop_event.is_set() or keyboard.is_pressed("esc"):
                    raise InterruptedError("用户取消")
                time.sleep(0.1)
            temp_dir = tempfile.mkdtemp(prefix="pdz_pages_")
            with mss.mss() as sct:
                monitor = {"left": left, "top": top, "width": width, "height": height}
                for i in range(count):
                    if self.stop_event.is_set() or keyboard.is_pressed("esc"):
                        raise InterruptedError("用户取消")
                    shot = sct.grab(monitor)
                    img = Image.frombytes("RGB", shot.size, shot.rgb)
                    # 保存为高质量 JPEG，控制中间文件体积
                    image_path = os.path.join(temp_dir, f"page_{i+1:05d}.jpg")
                    img.save(image_path, "JPEG", quality=94, optimize=True)
                    captured.append(image_path)
                    self.messages.put(("log", f"已采集第 {i+1}/{count} 页"))
                    if i < count - 1:
                        pyautogui.press(key)
                        end = time.monotonic() + interval
                        while time.monotonic() < end:
                            if self.stop_event.is_set() or keyboard.is_pressed("esc"):
                                raise InterruptedError("用户取消")
                            time.sleep(0.1)
            if not captured:
                raise RuntimeError("没有采集到页面。")
            self.messages.put(("log", "正在合并 PDF…"))
            os.makedirs(os.path.dirname(os.path.abspath(output)), exist_ok=True)
            c = canvas.Canvas(output, pageCompression=1)
            for idx, path in enumerate(captured, 1):
                with Image.open(path) as im:
                    wpx, hpx = im.size
                scale = 72.0 / dpi
                page_w, page_h = wpx * scale, hpx * scale
                c.setPageSize((page_w, page_h))
                c.drawImage(ImageReader(path), 0, 0, width=page_w, height=page_h,
                            preserveAspectRatio=False, mask="auto")
                c.showPage()
                if idx % 20 == 0:
                    self.messages.put(("log", f"PDF 合并进度：{idx}/{len(captured)}"))
            c.save()
            self.messages.put(("done", f"转换完成：{output}\n共 {len(captured)} 页。"))
        except InterruptedError:
            self.messages.put(("stopped", f"已停止，成功采集 {len(captured)} 页。未生成最终 PDF。"))
        except Exception as e:
            self.messages.put(("error", f"转换失败：{type(e).__name__}: {e}"))
        finally:
            if temp_dir:
                import shutil
                shutil.rmtree(temp_dir, ignore_errors=True)

    def _poll(self):
        try:
            while True:
                kind, msg = self.messages.get_nowait()
                if kind == "log":
                    self._log(msg)
                else:
                    self.busy = False
                    self.start_btn.configure(state="normal")
                    self.stop_btn.configure(state="disabled")
                    self.open_btn.configure(state="normal")
                    self.root.deiconify()
                    self.root.lift()
                    if kind == "done":
                        self._log(msg)
                        messagebox.showinfo("完成", msg)
                    elif kind == "stopped":
                        self._log(msg)
                        messagebox.showwarning("已停止", msg)
                    else:
                        self._log(msg)
                        messagebox.showerror("错误", msg)
        except queue.Empty:
            pass
        self.root.after(150, self._poll)


def main():
    if _MISSING:
        root = tk.Tk(); root.withdraw()
        messagebox.showerror("缺少依赖", "请先安装依赖：\n\npy -m pip install -r requirements.txt\n\n缺少模块：" + _MISSING)
        return
    if sys.platform != "win32":
        root = tk.Tk(); root.withdraw()
        messagebox.showerror("系统不支持", "本程序面向 Windows 10/11。")
        return
    root = tk.Tk()
    App(root)
    root.mainloop()

if __name__ == "__main__":
    main()
