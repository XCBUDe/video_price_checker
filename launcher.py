import os
import re
import shutil
import subprocess
import sys
import threading
import uuid
import warnings
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from tkinter import *
from tkinter import filedialog, messagebox, ttk

from app_config import APP_NAME, APP_VERSION, BASE_DIR, CONFIG_PATH, load_config, save_config
from diagnostics import install_global_exception_hook, log_exception, run_startup_checks, setup_logging

warnings.filterwarnings("ignore")

LOGGER = setup_logging()
install_global_exception_hook(LOGGER)

ALL_PATTERNS = {
    "符号金额": r"[\$￥]\s*[\d,\.]+",
    "数字+元": r"[\d,]+\s*元",
    "数字+万": r"[\d\.]+\s*万",
    "数字+块": r"[\d\.]+\s*块",
    "数字+点": r"[\d\.]+\s*点",
    "小数价格(如3.9)": r"\d+\.\d+",
    "中文数字+万": r"[零一二三四五六七八九十百千万亿两]+\s*万",
    "中文数字+千": r"[零一二三四五六七八九十百千万亿两]+\s*千",
    "中文数字+百": r"[零一二三四五六七八九十百千万亿两]+\s*百",
    "中文数字+块": r"[零一二三四五六七八九十百千万亿两]+\s*块",
    "中文数字+元": r"[零一二三四五六七八九十百千万亿两]+\s*元",
    "中文数字+毛": r"[零一二三四五六七八九十百千万亿两]+\s*毛",
    "报价关键词": r"报价|单价|总价|优惠价|折扣|定价|售价|成本价|出价|到手价|包邮|秒杀|特价|促销|限时|抢购|划算",
    "价格费用关键词": r"价格|费用|金额|收费",
}


class App:
    def __init__(self, root):
        self.root = root
        self.root.title(f"{APP_NAME} v{APP_VERSION}")
        self.root.geometry("820x740")
        self.root.resizable(False, False)
        self.cfg = load_config()
        self.running = False
        self._build_ui()
        self._show_startup_checks()

    def _build_ui(self):
        nb = ttk.Notebook(self.root)
        nb.pack(fill=BOTH, expand=True, padx=10, pady=10)

        f1 = ttk.Frame(nb)
        nb.add(f1, text="  路径设置  ")
        fields = [
            ("视频源文件夹", "video_folder", False),
            ("结果输出文件夹", "output_folder", False),
            ("ffmpeg 路径", "ffmpeg_path", True),
            ("依赖库目录", "libs_dir", False),
            ("模型缓存目录", "cache_dir", False),
            ("临时文件目录", "temp_dir", False),
        ]
        self.path_vars = {}
        for i, (label, key, is_file) in enumerate(fields):
            ttk.Label(f1, text=label, width=16, anchor="e").grid(row=i, column=0, padx=10, pady=7, sticky="e")
            var = StringVar(value=self.cfg.get(key, ""))
            self.path_vars[key] = var
            ttk.Entry(f1, textvariable=var, width=52).grid(row=i, column=1, padx=5)
            ttk.Button(f1, text="浏览", width=6, command=lambda k=key, f=is_file: self._browse(k, f)).grid(row=i, column=2, padx=5)

        row = len(fields)
        ttk.Label(f1, text="Whisper 模型", width=16, anchor="e").grid(row=row, column=0, padx=10, pady=7, sticky="e")
        self.model_var = StringVar(value=self.cfg.get("whisper_model", "small"))
        ttk.Combobox(f1, textvariable=self.model_var, width=20, values=["tiny", "base", "small", "medium", "large"], state="readonly").grid(row=row, column=1, sticky="w", padx=5)

        row += 1
        ttk.Label(f1, text="截帧间隔(秒)", width=16, anchor="e").grid(row=row, column=0, padx=10, pady=7, sticky="e")
        self.interval_var = StringVar(value=str(self.cfg.get("frame_interval", 3)))
        ttk.Entry(f1, textvariable=self.interval_var, width=8).grid(row=row, column=1, sticky="w", padx=5)

        row += 1
        ttk.Label(f1, text="并行处理数量", width=16, anchor="e").grid(row=row, column=0, padx=10, pady=7, sticky="e")
        self.workers_var = StringVar(value=str(self.cfg.get("max_workers", 2)))
        worker_frame = ttk.Frame(f1)
        worker_frame.grid(row=row, column=1, sticky="w", padx=5)
        ttk.Entry(worker_frame, textvariable=self.workers_var, width=5).pack(side=LEFT)
        ttk.Label(worker_frame, text="  同时处理几个视频（建议 2~3，内存不足请填 1）", foreground="gray").pack(side=LEFT)

        row += 1
        ttk.Button(f1, text="保存路径设置", command=self._save_paths).grid(row=row, column=1, pady=15, sticky="w", padx=5)

        f2 = ttk.Frame(nb)
        nb.add(f2, text="  识别规则  ")
        ttk.Label(f2, text="勾选需要启用的报价识别规则：", font=("", 10)).pack(anchor="w", padx=15, pady=(12, 4))
        enabled = self.cfg.get("price_patterns", list(ALL_PATTERNS.keys())) or list(ALL_PATTERNS.keys())
        self.pattern_vars = {}
        frame_cb = ttk.Frame(f2)
        frame_cb.pack(fill=X, padx=20)
        for i, (name, _) in enumerate(ALL_PATTERNS.items()):
            var = BooleanVar(value=(name in enabled))
            self.pattern_vars[name] = var
            ttk.Checkbutton(frame_cb, text=name, variable=var).grid(row=i // 2, column=i % 2, sticky="w", padx=10, pady=4)
        ttk.Separator(f2, orient=HORIZONTAL).pack(fill=X, padx=15, pady=8)
        ttk.Label(f2, text="自定义规则（每行一条正则，留空忽略）：", font=("", 10)).pack(anchor="w", padx=15)
        self.custom_text = Text(f2, height=5, width=72, font=("Consolas", 10))
        self.custom_text.pack(padx=15, pady=5)
        self.custom_text.insert("1.0", self.cfg.get("custom_patterns", ""))
        ttk.Button(f2, text="保存规则设置", command=self._save_patterns).pack(pady=10)

        f3 = ttk.Frame(nb)
        nb.add(f3, text="  开始运行  ")
        status_frame = ttk.Frame(f3)
        status_frame.pack(fill=X, padx=15, pady=(12, 4))
        self.progress_var = StringVar(value="就绪，点击开始运行。")
        ttk.Label(status_frame, textvariable=self.progress_var, font=("", 10), foreground="navy").pack(side=LEFT)
        self.counter_var = StringVar(value="")
        ttk.Label(status_frame, textvariable=self.counter_var, font=("", 10), foreground="green").pack(side=RIGHT)

        self.progress_bar = ttk.Progressbar(f3, length=780, mode="determinate")
        self.progress_bar.pack(padx=15, pady=4)

        parallel_frame = ttk.LabelFrame(f3, text="并行处理槽位")
        parallel_frame.pack(fill=X, padx=15, pady=6)
        self.slot_vars = []
        self.slot_labels = []
        for i in range(5):
            var = StringVar(value=f"槽位 {i + 1}：空闲")
            lbl = ttk.Label(parallel_frame, textvariable=var, font=("Consolas", 9), foreground="gray", width=60)
            lbl.grid(row=i // 2, column=i % 2, sticky="w", padx=10, pady=2)
            self.slot_vars.append(var)
            self.slot_labels.append(lbl)

        self.log_box = Text(f3, height=14, width=95, font=("Consolas", 9), state=DISABLED, bg="#1e1e1e", fg="#d4d4d4")
        self.log_box.pack(padx=10, pady=5)

        btn_frame = ttk.Frame(f3)
        btn_frame.pack(pady=8)
        self.btn_run = ttk.Button(btn_frame, text="  开始运行", width=18, command=self._start)
        self.btn_run.pack(side=LEFT, padx=10)
        ttk.Button(btn_frame, text="打开结果文件夹", width=18, command=self._open_output).pack(side=LEFT, padx=10)

        f4 = ttk.Frame(nb)
        nb.add(f4, text="  卸载工具  ")
        ttk.Label(f4, text="卸载说明", font=("", 11, "bold")).pack(pady=(20, 5))
        desc = (
            "卸载将删除以下内容：\n\n"
            "   依赖库目录（libs）\n"
            "   模型缓存目录（cache）\n"
            "   临时文件目录（temp）\n"
            "   日志目录（logs）\n"
            "   配置文件（config.json）\n\n"
            "以下内容不会被删除：\n\n"
            "   你的视频源文件\n"
            "   已生成的报价视频清单 Excel\n"
            "   launcher.py 和 installer.py 本身\n\n"
            "卸载后如需重新使用，重新运行 install.bat 即可。"
        )
        ttk.Label(f4, text=desc, justify=LEFT, font=("", 10)).pack(padx=30, anchor="w")
        ttk.Separator(f4, orient=HORIZONTAL).pack(fill=X, padx=20, pady=15)
        ttk.Button(f4, text="确认卸载并清理所有工具文件", width=30, command=self._uninstall).pack(pady=5)
        ttk.Label(f4, text="此操作不可撤销，请确认后再点击。", foreground="red", font=("", 9)).pack()

    def _browse(self, key, is_file):
        path = filedialog.askopenfilename(filetypes=[("exe", "*.exe"), ("所有", "*.*")]) if is_file else filedialog.askdirectory()
        if path:
            self.path_vars[key].set(path)

    def _save_paths(self):
        try:
            for key, var in self.path_vars.items():
                self.cfg[key] = var.get()
            self.cfg["whisper_model"] = self.model_var.get()
            self.cfg["frame_interval"] = int(self.interval_var.get() or 1)
            self.cfg["max_workers"] = int(self.workers_var.get() or 2)
            self.cfg = save_config(self.cfg)
            messagebox.showinfo("保存成功", "路径设置已保存。")
        except ValueError:
            messagebox.showerror("输入错误", "截帧间隔和并行处理数量必须为整数。")

    def _save_patterns(self):
        self.cfg["price_patterns"] = [name for name, var in self.pattern_vars.items() if var.get()]
        self.cfg["custom_patterns"] = self.custom_text.get("1.0", END).strip()
        self.cfg = save_config(self.cfg)
        messagebox.showinfo("保存成功", "规则设置已保存。")

    def _log(self, msg):
        def _do():
            self.log_box.config(state=NORMAL)
            self.log_box.insert(END, msg + "\n")
            self.log_box.see(END)
            self.log_box.config(state=DISABLED)

        self.root.after(0, _do)

    def _set_slot(self, slot_idx, text, color="gray"):
        def _do():
            if slot_idx < len(self.slot_vars):
                self.slot_vars[slot_idx].set(text)
                self.slot_labels[slot_idx].config(foreground=color)

        self.root.after(0, _do)

    def _show_startup_checks(self):
        checks = run_startup_checks(self.cfg)
        warnings_only = [item["message"] for item in checks if item["level"] == "warning"]
        for item in checks:
            LOGGER.info("startup_check %s", item["message"])
        if warnings_only:
            messagebox.showwarning("启动自检提示", "\n".join(warnings_only))

    def _open_output(self):
        folder = self.cfg.get("output_folder", "")
        if folder and os.path.exists(folder):
            os.startfile(folder)

    def _uninstall(self):
        if not messagebox.askyesno("确认卸载", "即将删除所有工具文件。\n视频文件和 Excel 结果不会被删除。\n确定继续吗？"):
            return
        cfg = load_config()
        deleted, failed = [], []
        for path in [cfg.get("libs_dir"), cfg.get("cache_dir"), cfg.get("temp_dir"), cfg.get("log_dir"), CONFIG_PATH]:
            if not path or not os.path.exists(path):
                continue
            try:
                shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)
                deleted.append(path)
            except Exception as exc:
                failed.append(f"{path}：{exc}")
        summary = "卸载完成，已删除：\n" + "\n".join(f"   {path}" for path in deleted)
        if failed:
            summary += "\n\n删除失败：\n" + "\n".join(f"   {item}" for item in failed)
        messagebox.showinfo("卸载完成", summary)
        self.root.destroy()

    def _start(self):
        if self.running:
            return
        self.running = True
        self.btn_run.config(state=DISABLED)
        self.log_box.config(state=NORMAL)
        self.log_box.delete("1.0", END)
        self.log_box.config(state=DISABLED)
        for i, var in enumerate(self.slot_vars):
            var.set(f"槽位 {i + 1}：空闲")
            self.slot_labels[i].config(foreground="gray")
        threading.Thread(target=self._run_pipeline, daemon=True).start()

    def _run_pipeline(self):
        try:
            cfg = load_config()
            libs_dir = cfg.get("libs_dir", "")
            if libs_dir and libs_dir not in sys.path:
                sys.path.insert(0, libs_dir)

            import cv2
            import easyocr
            import numpy as np
            import openpyxl
            import whisper

            ffmpeg = cfg.get("ffmpeg_path", "")
            vid_dir = cfg.get("video_folder", "")
            out_dir = cfg.get("output_folder", BASE_DIR)
            temp_dir = cfg.get("temp_dir", os.path.join(BASE_DIR, "temp"))
            cache_dir = cfg.get("cache_dir", os.path.join(BASE_DIR, "cache"))
            interval = int(cfg.get("frame_interval", 3))
            model_name = cfg.get("whisper_model", "small")
            max_workers = int(cfg.get("max_workers", 2))

            if not ffmpeg or not os.path.exists(ffmpeg):
                messagebox.showerror("错误", "未找到 ffmpeg，请先在路径设置中配置有效的 ffmpeg.exe 路径。")
                return
            if not vid_dir or not os.path.exists(vid_dir):
                messagebox.showerror("错误", "请先在路径设置中配置视频源文件夹！")
                return

            os.environ["PATH"] = os.path.dirname(ffmpeg) + os.pathsep + os.environ.get("PATH", "")
            os.makedirs(temp_dir, exist_ok=True)
            os.makedirs(out_dir, exist_ok=True)
            os.makedirs(cfg.get("log_dir", os.path.join(BASE_DIR, "logs")), exist_ok=True)

            enabled = cfg.get("price_patterns", list(ALL_PATTERNS.keys())) or list(ALL_PATTERNS.keys())
            patterns = [ALL_PATTERNS[name] for name in enabled if name in ALL_PATTERNS]
            for line in cfg.get("custom_patterns", "").splitlines():
                line = line.strip()
                if line:
                    patterns.append(line)

            def contains_price(text):
                return any(re.search(pattern, text) for pattern in patterns)

            def get_hits(text):
                hits = []
                for pattern in patterns:
                    hits.extend(re.findall(pattern, text))
                return list(set(hits))

            self._log("正在加载 Whisper 模型...")
            self.root.after(0, lambda: self.progress_var.set("加载 Whisper 模型..."))
            wmodel = whisper.load_model(model_name, download_root=os.path.join(cache_dir, "whisper"))

            self._log("正在加载 EasyOCR 模型...")
            self.root.after(0, lambda: self.progress_var.set("加载 EasyOCR 模型..."))
            reader = easyocr.Reader(["ch_sim", "en"], gpu=False, verbose=False, model_storage_directory=os.path.join(cache_dir, "easyocr"))

            exts = {".mp4", ".mov", ".avi", ".mkv", ".flv", ".wmv"}
            vfiles = [filename for filename in os.listdir(vid_dir) if os.path.splitext(filename)[1].lower() in exts]
            total = len(vfiles)
            self._log(f"共发现 {total} 个视频，并行数量：{max_workers}，开始处理...")
            self.root.after(0, lambda: self.progress_bar.config(maximum=max(total, 1), value=0))

            lock = threading.Lock()
            whisper_lock = threading.Lock()
            ocr_lock = threading.Lock()
            completed = [0]

            def process_one(args):
                idx, vf, slot_idx = args
                vpath = os.path.join(vid_dir, vf)
                short = vf[:28] + "..." if len(vf) > 30 else vf
                self._set_slot(slot_idx, f"槽位 {slot_idx + 1}：{short}", "orange")
                self._log(f"\n[{idx}/{total}] 开始处理: {vf}")
                LOGGER.info("Start processing %s", vf)

                found_a, found_s = False, False
                hits_a, hits_s = [], []

                af = os.path.join(temp_dir, uuid.uuid4().hex)
                os.makedirs(af, exist_ok=True)
                ap = os.path.join(af, "a.wav")
                try:
                    subprocess.run([ffmpeg, "-y", "-i", vpath, "-ar", "16000", "-ac", "1", "-q:a", "0", ap], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
                    if os.path.exists(ap) and os.path.getsize(ap) > 0:
                        with whisper_lock:
                            txt = wmodel.transcribe(ap, language="zh")["text"]
                        self._log(f"  口播: {txt[:100]}")
                        if contains_price(txt):
                            found_a = True
                            hits_a = get_hits(txt)
                except Exception as exc:
                    self._log(f"  [语音异常] {exc}")
                    LOGGER.warning("Audio stage failed for %s: %s", vf, exc)
                finally:
                    shutil.rmtree(af, ignore_errors=True)

                ff = os.path.join(temp_dir, uuid.uuid4().hex)
                os.makedirs(ff, exist_ok=True)
                try:
                    subprocess.run([ffmpeg, "-y", "-i", vpath, "-vf", f"fps=1/{interval}", os.path.join(ff, "f_%04d.jpg")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
                    ocr_parts = []
                    for fn in sorted(os.listdir(ff)):
                        if not fn.endswith(".jpg"):
                            continue
                        try:
                            arr = np.fromfile(os.path.join(ff, fn), dtype=np.uint8)
                            img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
                            if img is None:
                                continue
                            with ocr_lock:
                                results_ocr = reader.readtext(img)
                            for _, text, confidence in results_ocr:
                                if confidence > 0.1:
                                    ocr_parts.append(text)
                        except Exception:
                            continue
                    ocr_txt = " ".join(ocr_parts)
                    self._log(f"  画面: {ocr_txt[:100]}")
                    if contains_price(ocr_txt):
                        found_s = True
                        hits_s = get_hits(ocr_txt)
                except Exception as exc:
                    self._log(f"  [OCR异常] {exc}")
                    LOGGER.warning("OCR stage failed for %s: %s", vf, exc)
                finally:
                    shutil.rmtree(ff, ignore_errors=True)

                has = found_a or found_s
                self._log(f"  -> {'含报价' if has else '无报价'} | 口播:{found_a} | 画面:{found_s}")
                self._set_slot(slot_idx, f"槽位 {slot_idx + 1}： {short}", "green")
                LOGGER.info("Finished processing %s | flagged=%s", vf, has)

                with lock:
                    completed[0] += 1
                    done = completed[0]
                self.root.after(0, lambda d=done: (self.progress_bar.config(value=d), self.counter_var.set(f"已完成 {d} / {total}"), self.progress_var.set(f"处理中... {d}/{total}")))

                return idx, {
                    "文件名": vf,
                    "是否含报价": "是" if has else "否",
                    "口播发现": "是" if found_a else "否",
                    "画面发现": "是" if found_s else "否",
                    "口播命中词": " / ".join(hits_a)[:200],
                    "画面命中词": " / ".join(hits_s)[:200],
                }

            results_raw = []
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                futures = {}
                for i, vf in enumerate(vfiles):
                    slot_idx = i % min(max_workers, 5)
                    future = executor.submit(process_one, (i + 1, vf, slot_idx))
                    futures[future] = (vf, slot_idx)
                for future in as_completed(futures):
                    try:
                        results_raw.append(future.result())
                    except Exception as exc:
                        self._log(f"  [任务异常] {exc}")
                        LOGGER.warning("Task execution failed: %s", exc)

            results = [result for _, result in sorted(results_raw, key=lambda item: item[0])]

            for i in range(min(max_workers, 5)):
                self._set_slot(i, f"槽位 {i + 1}：空闲", "gray")

            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            xlsx = os.path.join(out_dir, f"报价视频清单_{ts}.xlsx")
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "筛查结果"
            headers = ["文件名", "是否含报价", "口播发现", "画面发现", "口播命中词", "画面命中词"]
            ws.append(headers)
            for row in results:
                ws.append([row[header] for header in headers])
            wb.save(xlsx)

            flagged = sum(1 for row in results if row["是否含报价"] == "是")
            self._log(f"\n全部完成！共 {total} 个，{flagged} 个含报价。")
            self._log(f"结果已保存: {xlsx}")
            LOGGER.info("Pipeline finished total=%s flagged=%s output=%s", total, flagged, xlsx)
            self.root.after(0, lambda: (self.progress_var.set(f"完成！{flagged}/{total} 个含报价"), self.counter_var.set(""), messagebox.showinfo("完成", f"处理完成！\n{flagged}/{total} 个视频含报价\n\n结果保存至:\n{xlsx}")))

        except Exception as exc:
            self._log(f"\n[严重错误] {exc}")
            log_exception(LOGGER, "Pipeline failed", exc)
            self.root.after(0, lambda err=str(exc): (self.progress_var.set("运行出错，请查看日志。"), messagebox.showerror("错误", err)))
        finally:
            self.running = False
            self.root.after(0, lambda: self.btn_run.config(state=NORMAL))


if __name__ == "__main__":
    root = Tk()
    App(root)
    root.mainloop()
