# -*- coding: utf-8 -*-
r"""gui.py -- KARDS 指令卡 DIY 生成器（图形界面）

双击「启动.bat」打开，也可以 python kardsgen/gui.py
"""
import io, os, sys, queue, threading, subprocess, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import engine

# --noconsole 打包后 sys.stdout/sys.stderr 是 None，jieba 的日志处理器会当场炸掉，
# 这里先兜一个黑洞流。
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

ROOT = engine.S.ROOT
DEFAULT_OUT = os.path.join(ROOT, "out", "same")
DROP = os.path.join(ROOT, "新素材")
GEN = engine.GEN


class App:
    def __init__(self, root):
        self.root = root
        root.title("KARDS —— 东尼算法")
        root.geometry("820x640")
        root.minsize(720, 560)

        self.logq = queue.Queue()
        self.uiq = queue.Queue()
        self.worker = None
        self.stop_flag = False

        top = ttk.Frame(root, padding=(12, 10, 12, 0))
        top.pack(fill="x")
        ttk.Label(top, text="① 选国家　② 点「开始生成」", font=("Microsoft YaHei", 11, "bold")).pack(anchor="w")
        ttk.Label(top, text="把官方指令卡拆成「头 + 尾」重新拼成新卡；底图只用同阵营，费用保持底图原样。",
                  foreground="#666").pack(anchor="w", pady=(2, 0))
        ttk.Label(top, text="重复生成同一个国家会在国家目录下自动新建 v2、v3 子文件夹，上一版不会被覆盖。",
                  foreground="#8a6d3b").pack(anchor="w", pady=(2, 0))

        body = ttk.Frame(root, padding=12)
        body.pack(fill="both", expand=True)

        left = ttk.LabelFrame(body, text="国家（指令卡数量）", padding=8)
        left.pack(side="left", fill="both", expand=True)
        self.faction_vars = {}
        av = engine.available_factions()
        box = ttk.Frame(left)
        box.pack(fill="both", expand=True)
        self.cb_all = tk.BooleanVar(value=True)
        ttk.Checkbutton(box, text="全选", variable=self.cb_all,
                        command=self.toggle_all).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        r = 1
        for f, (cn, n) in av.items():
            v = tk.BooleanVar(value=n >= 2)
            self.faction_vars[f] = (v, cn, n)
            ttk.Checkbutton(box, text=f"{cn}（{f}） {n} 张", variable=v).grid(row=r, column=0, sticky="w")
            r += 1

        right = ttk.LabelFrame(body, text="参数", padding=8)
        right.pack(side="left", fill="y", padx=(12, 0))
        ttk.Label(right, text="随机种子（留空=随机）").pack(anchor="w")
        self.seed_var = tk.StringVar()
        ttk.Entry(right, textvariable=self.seed_var, width=20).pack(anchor="w", pady=(2, 8))
        ttk.Label(right, text="输出目录").pack(anchor="w")
        pathrow = ttk.Frame(right); pathrow.pack(fill="x", pady=(2, 10))
        self.out_var = tk.StringVar(value=DEFAULT_OUT)
        ttk.Entry(pathrow, textvariable=self.out_var, width=22).pack(side="left", fill="x", expand=True)
        ttk.Button(pathrow, text="…", width=3, command=self.pick_dir).pack(side="left", padx=(4, 0))

        self.btn_run = ttk.Button(right, text="开始生成", command=self.start)
        self.btn_run.pack(fill="x", pady=(6, 4))
        ttk.Button(right, text="打开输出目录", command=self.open_out).pack(fill="x")
        self.btn_stop = ttk.Button(right, text="停止", command=self.stop, state="disabled")
        self.btn_stop.pack(fill="x", pady=(4, 12))

        ttk.Separator(right).pack(fill="x", pady=6)
        ttk.Label(right, text="新素材（新素材\\ 目录）", foreground="#444").pack(anchor="w")
        self.btn_ingest = ttk.Button(right, text="用新素材生成", command=self.start_ingest)
        self.btn_ingest.pack(fill="x", pady=(4, 4))
        ttk.Button(right, text="打开新素材目录", command=self.open_drop).pack(fill="x")

        prog = ttk.Frame(root, padding=(12, 0, 12, 0))
        prog.pack(fill="x")
        self.pbar = ttk.Progressbar(prog, mode="determinate", maximum=100)
        self.pbar.pack(side="left", fill="x", expand=True)
        self.status = ttk.Label(prog, text="就绪", width=26, anchor="e")
        self.status.pack(side="left", padx=(8, 0))

        logf = ttk.LabelFrame(root, text="日志", padding=6)
        logf.pack(fill="both", expand=True, padx=12, pady=(8, 12))
        self.log = tk.Text(logf, height=10, wrap="word", font=("Consolas", 10))
        sb = ttk.Scrollbar(logf, command=self.log.yview)
        self.log.configure(yscrollcommand=sb.set)
        self.log.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        self.root.after(100, self.pump)

    # ---------- 小工具 ----------
    def toggle_all(self):
        for v, _, n in self.faction_vars.values():
            v.set(self.cb_all.get() and n >= 2)

    def pick_dir(self):
        d = filedialog.askdirectory(initialdir=self.out_var.get() or ROOT)
        if d:
            self.out_var.set(d)

    def open_out(self):
        d = self.out_var.get()
        if os.path.isdir(d):
            os.startfile(d)
        else:
            messagebox.showinfo("提示", "输出目录还不存在，先生成一次吧。")

    def open_drop(self):
        os.makedirs(DROP, exist_ok=True)
        os.startfile(DROP)

    def write(self, s):
        self.logq.put(s)

    def pump(self):
        try:
            while True:
                self.log.insert("end", self.logq.get_nowait() + "\n")
                self.log.see("end")
        except queue.Empty:
            pass
        try:
            while True:
                self.uiq.get_nowait()()
        except queue.Empty:
            pass
        self.root.after(100, self.pump)

    def busy(self, on):
        self.btn_run.configure(state="disabled" if on else "normal")
        self.btn_ingest.configure(state="disabled" if on else "normal")
        self.btn_stop.configure(state="normal" if on else "disabled")

    # ---------- 同国籍模式 ----------
    def start(self):
        if self.worker and self.worker.is_alive():
            return
        targets = [f for f, (v, _, n) in self.faction_vars.items() if v.get() and n >= 2]
        if not targets:
            messagebox.showwarning("还没选国家", "至少勾一个国家（该国要有 2 张以上指令卡）。")
            return
        seed = self.seed_var.get().strip()
        seed = int(seed) if seed.isdigit() else None
        out = self.out_var.get().strip() or DEFAULT_OUT

        self.stop_flag = False
        self.busy(True)
        self.pbar.configure(value=0)
        self.status.configure(text="准备中…")
        self.write(f"=== {datetime.datetime.now():%H:%M:%S} 开始：{len(targets)} 个国家 → {out}")
        self.worker = threading.Thread(target=self.run_all, args=(targets, out, seed), daemon=True)
        self.worker.start()

    def run_all(self, targets, out, seed):
        total = 0
        n = len(targets)
        for idx, f in enumerate(targets):
            if self.stop_flag:
                self.write("已停止。")
                break
            cn = self.faction_vars[f][1]

            def on_progress(done, tot, _idx=idx, _cn=cn):
                frac = (done / tot) if tot else 0
                pct = ((_idx + frac) / n) * 100
                self.uiq.put(lambda: self.pbar.configure(value=pct))
                self.uiq.put(lambda: self.status.configure(text=f"{_cn} {done}/{tot}（{_idx + 1}/{n} 国）"))

            self.write(f"  {cn} 生成中…")
            r = engine.run_same_faction(f, os.path.join(out, f), seed=seed, on_progress=on_progress)
            if r["ok"]:
                total += r["count"]
                self.write(f"  {cn} 完成：{r['count']} 张（整张保留 {len(r['kept'])}）")
                self.write(f"     → {r['out']}")
            else:
                self.write(f"  {cn} 失败：{r['err']}")
            self.uiq.put(lambda v=(idx + 1) / n * 100: self.pbar.configure(value=v))
        self.uiq.put(lambda: self.pbar.configure(value=100))
        self.uiq.put(lambda: self.status.configure(text=f"完成，共 {total} 张"))
        self.write(f"=== 全部完成，共 {total} 张。点「打开输出目录」看结果。")
        self.uiq.put(lambda: self.busy(False))

    def stop(self):
        self.stop_flag = True
        self.write("（当前这张做完就停）")

    # ---------- 新素材模式 ----------
    def start_ingest(self):
        if self.worker and self.worker.is_alive():
            return
        if not os.path.isdir(DROP):
            messagebox.showwarning("没有目录", f"没找到 {DROP}")
            return
        self.stop_flag = False
        self.busy(True)
        self.pbar.configure(mode="indeterminate")
        self.pbar.start(12)
        self.status.configure(text="扫描新素材…")
        self.write(f"=== {datetime.datetime.now():%H:%M:%S} 扫描新素材目录")
        self.worker = threading.Thread(target=self.run_ingest, daemon=True)
        self.worker.start()

    def run_ingest(self):
        script = os.path.join(GEN, "ingest.py")
        if getattr(sys, "frozen", False):
            # 打包后没有独立解释器，直接在当前进程里跑（输出转进日志框）
            import runpy
            from contextlib import redirect_stdout

            class _W(io.TextIOBase):
                def __init__(self, emit):
                    self.emit = emit
                    self.buf = ""

                def write(self, text):
                    self.buf += text
                    while "\n" in self.buf:
                        line, self.buf = self.buf.split("\n", 1)
                        if line.strip():
                            self.emit("  " + line.rstrip())
                    return len(text)

                def flush(self):
                    pass

            old_cwd = os.getcwd()
            try:
                os.chdir(ROOT)
                with redirect_stdout(_W(self.write)):
                    runpy.run_path(script, run_name="__main__")
                rc = 0
            except BaseException as exc:  # noqa: BLE001
                self.write(f"出错：{exc}")
                rc = 1
            finally:
                os.chdir(old_cwd)
            self.uiq.put(lambda: self.pbar.stop())
            self.uiq.put(lambda: self.pbar.configure(mode="determinate", value=100))
            self.uiq.put(lambda: self.status.configure(text="新素材处理完毕"))
            self.write("=== 新素材处理完毕" + ("" if rc == 0 else f"（退出码 {rc}）"))
            self.uiq.put(lambda: self.busy(False))
            return

        cmd = [sys.executable, os.path.join(GEN, "ingest.py")]
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, encoding="utf-8", errors="replace", bufsize=1,
                             cwd=ROOT)
        for line in p.stdout:
            line = line.rstrip()
            if line:
                self.write("  " + line)
        p.wait()
        self.uiq.put(lambda: self.pbar.stop())
        self.uiq.put(lambda: self.pbar.configure(mode="determinate", value=100))
        self.uiq.put(lambda: self.status.configure(text="新素材处理完毕"))
        self.write("=== 新素材处理完毕" + ("" if p.returncode == 0 else f"（退出码 {p.returncode}）"))
        self.uiq.put(lambda: self.busy(False))


def _selftest(target):
    """无界面自检：生成一次意大利，把过程和结果写进 <target>/selftest.log。"""
    os.makedirs(target, exist_ok=True)
    log = open(os.path.join(target, "selftest.log"), "w", encoding="utf-8")

    def emit(msg):
        log.write(str(msg) + "\n")
        log.flush()

    emit(f"ROOT={engine.S.ROOT}")
    emit(f"GEN={engine.GEN}")
    emit(f"命令：Italy -> {target}")
    try:
        res = engine.run_same_faction(
            "Italy", os.path.join(target, "Italy"), rand=True,
            on_progress=lambda d, t: emit(f"progress {d}/{t}"))
        emit(f"RESULT {res}")
        ok = res.get("ok") and res.get("count", 0) > 0
        emit("SELFTEST " + ("OK" if ok else "FAIL"))
    except BaseException as exc:  # noqa: BLE001
        import traceback
        emit("SELFTEST FAIL " + str(exc))
        emit(traceback.format_exc())
    finally:
        log.close()


def _exe_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _die(msg):
    """noconsole 打包后看不到栈，崩了写到 exe 同级。"""
    import traceback
    try:
        with open(os.path.join(_exe_dir(), "启动失败.txt"), "w", encoding="utf-8") as f:
            f.write(traceback.format_exc() if traceback else msg)
    except OSError:
        pass


if __name__ == "__main__":
    try:
        _brand = None
    except Exception:  # noqa: BLE001 - 占位，保持结构
        pass
    if "--selftest" in sys.argv:
        idx = sys.argv.index("--selftest")
        tgt = sys.argv[idx + 1] if len(sys.argv) > idx + 1 else os.path.join(os.getcwd(), "selftest_out")
        _selftest(tgt)
        sys.exit(0)

    root = tk.Tk()
    App(root)
    root.mainloop()
