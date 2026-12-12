"""卡图采集器 —— 图形界面

把 tools/cardscraper（kards-decks-collection-scraper，MIT，见 THIRD_PARTY_NOTICES.md）
包一层窗口：选阵营、选费用、填代理、点开始，就把官方卡图拉到本地。

用法：
    python scrape_gui.py            # 源码运行
    双击 卡图采集.exe                # 打包后的版本
"""

from __future__ import annotations

import logging
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


def _app_base() -> str:
    """源码运行时是项目根；PyInstaller 单文件运行时是解包目录。"""
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _exe_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


BASE = _app_base()
SCRAPER_DIR = os.path.join(BASE, "tools", "cardscraper")
if os.path.isdir(SCRAPER_DIR) and SCRAPER_DIR not in sys.path:
    sys.path.insert(0, SCRAPER_DIR)


def _load_scraper():
    """导入被 vendor 进来的爬虫模块；缺依赖时给出人话提示。"""
    try:
        from src import config, image, scraper  # noqa: PLC0415 - 需要先改 sys.path
    except Exception as exc:  # pragma: no cover - 只在缺依赖时走到
        import traceback  # noqa: PLC0415
        detail = traceback.format_exc()
        try:
            with open(os.path.join(_exe_dir(), "启动失败.txt"), "w", encoding="utf-8") as f:
                f.write("导入采集模块失败：%s\n\n%s" % (exc, detail))
        except OSError:
            pass
        r = tk.Tk()
        r.withdraw()
        messagebox.showerror(
            "缺少依赖",
            "导入采集模块失败：%s\n\n请先安装依赖：\n    py -3 -m pip install -r requirements.txt\n\n"
            "详细信息已写入 启动失败.txt" % exc,
            parent=r,
        )
        r.destroy()
        raise SystemExit(1) from exc
    return config, image, scraper


CONFIG, IMAGE, SCRAPER = _load_scraper()

# --noconsole 打包后 sys.stdout/sys.stderr 是 None，jieba 的日志处理器会当场炸掉，
# 这里先兜一个黑洞流。
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")
NATION_NAMES = CONFIG.NATION_NAMES


class _QueueHandler(logging.Handler):
    """把爬虫的 logging 输出搬进界面队列（打包成 exe 后 stderr 是黑洞，看不到）。"""

    def __init__(self, q):
        super().__init__()
        self.q = q

    def emit(self, record):
        try:
            self.q.put(self.format(record))
        except Exception:  # pragma: no cover - 日志自己不能把主流程弄挂
            pass


class ScrapeJob(threading.Thread):
    """后台跑爬虫；日志通过队列回传，stop_event 只在一个组合结束后生效。"""

    def __init__(self, opts, log_q):
        super().__init__(daemon=True)
        self.opts = opts
        self.log_q = log_q
        self.stop_event = threading.Event()

    def run(self):
        o = self.opts
        root_log = logging.getLogger()
        handler = _QueueHandler(self.log_q)
        handler.setFormatter(logging.Formatter("%(message)s"))
        root_log.addHandler(handler)
        root_log.setLevel(logging.INFO)
        try:
            # 覆盖 vendor 模块里的模块级常量（不改它的源码）
            SCRAPER.NATION_IDS = list(o["nations"])
            SCRAPER.KOSTS = list(o["costs"])
            SCRAPER.CHECKPOINT_FILE = os.path.join(o["out"], "progress.json")
            SCRAPER.STAGE_DELAY_RANGE = o["stage_delay"]
            SCRAPER.REQUEST_DELAY_RANGE = o["req_delay"]
            IMAGE.REQUEST_DELAY_RANGE = o["req_delay"]

            proxy = o["proxy"].strip()
            proxies = {"http": proxy, "https": proxy} if proxy else {"http": "", "https": ""}
            SCRAPER.PROXIES = proxies
            IMAGE.PROXIES = proxies

            os.makedirs(o["out"], exist_ok=True)
            os.chdir(o["out"])

            total = len(o["nations"]) * len(o["costs"])
            self.log_q.put("开始：%d 个阵营 x %d 个费用 = %d 个组合" % (len(o["nations"]), len(o["costs"]), total))
            self.log_q.put("输出目录：%s" % o["out"])
            self.log_q.put("代理：%s" % (proxy or "（直连）"))

            if self.stop_event.is_set():
                self.log_q.put("已停止（未开始）")
                return

            SCRAPER.scrape_all_cards()
            self.log_q.put("采集流程结束" if not self.stop_event.is_set() else "已停止")
        except Exception as exc:  # pragma: no cover - 网络异常等
            import traceback  # noqa: PLC0415
            self.log_q.put("出错：%s" % exc)
            self.log_q.put(traceback.format_exc(limit=3))
        finally:
            try:
                root_log.removeHandler(handler)
            except Exception:
                pass
            self.log_q.put("__DONE__")


class App:
    def __init__(self, root):
        self.root = root
        self.job = None
        self.log_q = queue.Queue()
        self._done = 0
        self._total = 1

        root.title("KARDS —— 东尼算法 · 卡图采集")
        root.geometry("880x760")

        tip = ("从 kards.com 官方接口拉卡图，转成 PNG 存到本地。\n"
               "国内需代理：默认 127.0.0.1:7897（Clash Verge 的混合端口）。\n"
               "慢是正常的：每个「阵营x费用」组合之间有 30-90 秒随机间隔，全量约 1-2 小时。\n"
               "采完不用搬目录：生成器会自动去 采集卡图/ 里找底图。")
        tk.Label(root, text=tip, justify="left", anchor="w", fg="#444").pack(fill="x", padx=12, pady=(10, 4))

        body = tk.Frame(root)
        body.pack(fill="both", expand=True, padx=12, pady=4)

        left = tk.LabelFrame(body, text="阵营", padx=6, pady=6)
        left.grid(row=0, column=0, sticky="nsew")
        self.nation_vars = {}
        self.all_var = tk.BooleanVar(value=True)
        tk.Checkbutton(left, text="全选", variable=self.all_var,
                       command=self._toggle_all).pack(anchor="w")
        for nid, name in NATION_NAMES.items():
            v = tk.BooleanVar(value=True)
            self.nation_vars[nid] = v
            tk.Checkbutton(left, text="%s（%d）" % (name, nid), variable=v).pack(anchor="w")

        mid = tk.Frame(body)
        mid.grid(row=0, column=1, sticky="nsew", padx=12)

        cost_box = tk.LabelFrame(mid, text="费用", padx=6, pady=6)
        cost_box.pack(fill="x")
        self.cost_vars = {}
        for k in range(8):
            v = tk.BooleanVar(value=True)
            self.cost_vars[k] = v
            tk.Checkbutton(cost_box, text="%d 费" % k, variable=v).pack(anchor="w")

        opt = tk.LabelFrame(mid, text="参数", padx=6, pady=6)
        opt.pack(fill="x", pady=(10, 0))
        tk.Label(opt, text="代理（留空=直连）").pack(anchor="w")
        self.proxy_var = tk.StringVar(value="http://127.0.0.1:7897")
        tk.Entry(opt, textvariable=self.proxy_var).pack(fill="x")

        tk.Label(opt, text="输出目录").pack(anchor="w", pady=(8, 0))
        row = tk.Frame(opt)
        row.pack(fill="x")
        self.out_var = tk.StringVar(value=os.path.join(_exe_dir(), "采集卡图"))
        tk.Entry(row, textvariable=self.out_var).pack(side="left", fill="x", expand=True)
        tk.Button(row, text="…", width=3, command=self._pick_out).pack(side="left")

        self.fast_var = tk.BooleanVar(value=False)
        tk.Checkbutton(opt, text="快速模式（缩短间隔，可能被限流）",
                       variable=self.fast_var).pack(anchor="w", pady=(8, 0))

        tk.Button(opt, text="开始采集", command=self.start).pack(fill="x", pady=(10, 4))
        self.stop_btn = tk.Button(opt, text="停止（当前组合结束后生效）",
                                  command=self.stop, state="disabled")
        self.stop_btn.pack(fill="x")
        tk.Button(opt, text="打开输出目录", command=self.open_out).pack(fill="x", pady=(4, 0))

        bar = tk.Frame(root)
        bar.pack(fill="x", padx=12, pady=(8, 0))
        self.progress = ttk.Progressbar(bar, mode="determinate", maximum=100)
        self.progress.pack(side="left", fill="x", expand=True)
        self.stat = tk.Label(bar, text="就绪", width=16, anchor="e")
        self.stat.pack(side="left")

        log_box = tk.LabelFrame(root, text="日志", padx=6, pady=6)
        log_box.pack(fill="both", expand=True, padx=12, pady=(8, 12))
        self.log = tk.Text(log_box, height=10, wrap="word")
        sb = tk.Scrollbar(log_box, command=self.log.yview)
        self.log.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True)

        self._poll_log()

    def _toggle_all(self):
        val = self.all_var.get()
        for v in self.nation_vars.values():
            v.set(val)

    def _pick_out(self):
        d = filedialog.askdirectory(initialdir=self.out_var.get() or _exe_dir())
        if d:
            self.out_var.set(d)

    def _append(self, text):
        self.log.insert("end", text + "\n")
        self.log.see("end")

    def _poll_log(self):
        """把线程里的日志搬进 Text 控件（Tk 只能在主线程改控件）。"""
        try:
            while True:
                msg = self.log_q.get_nowait()
                if msg == "__DONE__":
                    self.job = None
                    self.stop_btn.configure(state="disabled")
                    self.stat.configure(text="已结束")
                    continue
                self._append(msg)
                if "完成组合" in msg or "跳过已完成" in msg:
                    self._done += 1
                    total = self._total or 1
                    self.progress.configure(value=min(total, self._done))
                    self.stat.configure(text="%d / %d 组" % (self._done, total))
        except queue.Empty:
            pass
        self.root.after(200, self._poll_log)

    def start(self):
        if self.job is not None:
            return
        nations = [nid for nid, v in self.nation_vars.items() if v.get()]
        costs = [k for k, v in self.cost_vars.items() if v.get()]
        if not nations or not costs:
            messagebox.showwarning("没选东西", "至少勾一个阵营和一个费用。")
            return

        out = self.out_var.get().strip() or os.path.join(_exe_dir(), "采集卡图")
        fast = self.fast_var.get()
        opts = {
            "nations": nations,
            "costs": costs,
            "out": out,
            "proxy": self.proxy_var.get(),
            "req_delay": (0.2, 0.5) if fast else CONFIG.REQUEST_DELAY_RANGE,
            "stage_delay": (2, 4) if fast else CONFIG.STAGE_DELAY_RANGE,
        }

        self._total = len(nations) * len(costs)
        self._done = 0
        self.progress.configure(value=0, maximum=self._total)
        self.stat.configure(text="0 / %d 组" % self._total)
        self.stop_btn.configure(state="normal")
        self.job = ScrapeJob(opts, self.log_q)
        self.job.start()

    def stop(self):
        if self.job is not None:
            self.job.stop_event.set()
            self._append("已请求停止，当前组合结束后会退出")

    def open_out(self):
        p = self.out_var.get().strip()
        if p and os.path.isdir(p):
            if sys.platform.startswith("win"):
                os.startfile(p)  # noqa: S606 - 打开资源管理器
            else:
                subprocess.Popen(["xdg-open", p])  # noqa: S603
        else:
            messagebox.showinfo("还没生成", "这个目录还不存在，先跑一次采集吧。")


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


def _run():
    """noconsole 打包后看不到报错，崩了就把栈写到 exe 同级的文本里。"""
    import traceback  # noqa: PLC0415
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        log = os.path.join(_exe_dir(), "启动失败.txt")
        with open(log, "w", encoding="utf-8") as f:
            f.write(traceback.format_exc())
        raise


if __name__ == "__main__":
    _run()
