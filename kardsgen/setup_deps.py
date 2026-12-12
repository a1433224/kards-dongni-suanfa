"""依赖安装器 —— 图形界面

给「想跑源码」的人用：一键建 .venv、装 requirements.txt 里的依赖；
本机没装 Python 时会引导安装（winget 或去官网下载）。

用法：
    python setup_deps.py      # 源码运行
    双击 安装环境.exe          # 发布包里的版本
"""

from __future__ import annotations

import os
import queue
import shutil
import subprocess
import sys
import threading
import tkinter as tk
import webbrowser
from tkinter import messagebox, ttk

REQUIRED = [("PIL", "pillow"), ("numpy", "numpy"), ("jieba", "jieba"), ("curl_cffi", "curl-cffi")]
MIRRORS = {
    "清华 TUNA（国内快）": "https://pypi.tuna.tsinghua.edu.cn/simple",
    "阿里云": "https://mirrors.aliyun.com/pypi/simple/",
    "官方 PyPI（慢）": "https://pypi.org/simple",
}
PY_URL = "https://www.python.org/downloads/"
WINGET_ID = "Python.Python.3.12"

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")


def app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


BASE = app_dir()
VENV = os.path.join(BASE, ".venv")
VENV_PY = os.path.join(VENV, "Scripts", "python.exe") if os.name == "nt" else os.path.join(VENV, "bin", "python")


def find_python():
    """找一个 3.10+ 的系统 Python，返回 (可执行文件, 前缀参数) 或 (None, [])。"""
    candidates = []
    if not getattr(sys, "frozen", False):
        candidates.append((sys.executable, []))
    py = shutil.which("py")
    if py:
        candidates.append((py, ["-3"]))
    for name in ("python", "python3"):
        p = shutil.which(name)
        if p:
            candidates.append((p, []))
    for exe, prefix in candidates:
        try:
            out = subprocess.run([exe, *prefix, "-c", "import sys;print('%d.%d' % sys.version_info[:2])"],
                                 capture_output=True, text=True, timeout=20)
            if out.returncode != 0:
                continue
            major, minor = (int(x) for x in out.stdout.strip().split("."))
            if (major, minor) >= (3, 10):
                return exe, prefix
        except Exception:
            continue
    return None, []


def run(cmd, log_q):
    log_q.put("$ " + " ".join(cmd))
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, encoding="utf-8", errors="replace", bufsize=1,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError as exc:
        log_q.put("启动失败：%s" % exc)
        return 1
    assert proc.stdout is not None
    for line in proc.stdout:
        line = line.rstrip()
        if line:
            log_q.put(line)
    return proc.wait()


class InstallJob(threading.Thread):
    def __init__(self, opts, log_q):
        super().__init__(daemon=True)
        self.opts = opts
        self.log_q = log_q

    def run(self):
        mirror = self.opts.get("mirror", "")
        pip_args = ["-i", mirror] if mirror else []
        try:
            self.log_q.put("__PHASE__ 1 检查 Python")
            py, prefix = find_python()
            if not py:
                self.log_q.put("没找到可用的 Python（需要 3.10 以上）。")
                self.log_q.put("__NOPY__")
                return
            self.log_q.put("用这个 Python：%s %s" % (py, " ".join(prefix)))

            self.log_q.put("__PHASE__ 2 创建虚拟环境 .venv")
            if not os.path.exists(VENV_PY):
                code = run([py, *prefix, "-m", "venv", VENV], self.log_q)
                if code != 0 or not os.path.exists(VENV_PY):
                    self.log_q.put("创建 .venv 失败（退出码 %s）" % code)
                    self.log_q.put("__FAIL__")
                    return
                self.log_q.put("已创建：%s" % VENV)
            else:
                self.log_q.put("已存在，直接复用：%s" % VENV)

            self.log_q.put("__PHASE__ 3 安装依赖（镜像：%s）" % (mirror or "默认"))
            run([VENV_PY, "-m", "pip", "install", "--upgrade", "pip", *pip_args], self.log_q)
            req = os.path.join(BASE, "requirements.txt")
            if os.path.exists(req):
                code = run([VENV_PY, "-m", "pip", "install", "-r", req, *pip_args], self.log_q)
            else:
                code = run([VENV_PY, "-m", "pip", "install", *[p for _, p in REQUIRED], *pip_args], self.log_q)
            if code != 0:
                self.log_q.put("pip 安装失败（退出码 %s）" % code)
                self.log_q.put("__FAIL__")
                return

            self.log_q.put("__PHASE__ 4 验证导入")
            code_line = "import PIL, numpy, jieba, curl_cffi; print('OK', PIL.__version__, numpy.__version__, curl_cffi.__version__)"
            if run([VENV_PY, "-c", code_line], self.log_q) != 0:
                self.log_q.put("依赖装上了但导入失败，看上面报错。")
                self.log_q.put("__FAIL__")
                return
            self.log_q.put("__OK__")
        except Exception as exc:
            import traceback
            self.log_q.put("出错：%s" % exc)
            self.log_q.put(traceback.format_exc(limit=3))
            self.log_q.put("__FAIL__")


class App:
    def __init__(self, root):
        self.root = root
        self.log_q = queue.Queue()
        self.job = None

        root.title("KARDS —— 东尼算法 · 依赖安装")
        root.geometry("760x560")
        root.minsize(680, 480)

        tip = ("给「想跑源码 / 启动.bat」的人用：自动建 .venv 并装好 pillow、numpy、jieba、curl_cffi。\n"
               "只用 exe 的人不需要这个 —— 两个 exe 都自带运行环境。")
        tk.Label(root, text=tip, justify="left", anchor="w", fg="#444").pack(fill="x", padx=12, pady=(10, 6))

        box = tk.LabelFrame(root, text="参数", padx=8, pady=8)
        box.pack(fill="x", padx=12)
        row = tk.Frame(box)
        row.pack(fill="x")
        tk.Label(row, text="安装位置").pack(side="left")
        tk.Label(row, text=VENV, fg="#666").pack(side="left", padx=8)
        row2 = tk.Frame(box)
        row2.pack(fill="x", pady=(8, 0))
        tk.Label(row2, text="pip 镜像").pack(side="left")
        self.mirror_var = tk.StringVar(value=list(MIRRORS)[0])
        ttk.Combobox(row2, textvariable=self.mirror_var, values=list(MIRRORS),
                     state="readonly", width=22).pack(side="left", padx=8)

        btns = tk.Frame(root)
        btns.pack(fill="x", padx=12, pady=8)
        self.start_btn = tk.Button(btns, text="开始安装", command=self.start)
        self.start_btn.pack(side="left")
        self.alt_btn = tk.Button(btns, text="装 Python（winget）", command=self.install_python, state="disabled")
        self.alt_btn.pack(side="left", padx=8)
        tk.Button(btns, text="打开 Python 下载页", command=lambda: webbrowser.open(PY_URL)).pack(side="left")
        tk.Button(btns, text="验证环境", command=self.verify).pack(side="right")

        bar = tk.Frame(root)
        bar.pack(fill="x", padx=12)
        self.progress = ttk.Progressbar(bar, mode="determinate", maximum=4)
        self.progress.pack(side="left", fill="x", expand=True)
        self.stat = tk.Label(bar, text="就绪", width=20, anchor="e")
        self.stat.pack(side="left")

        log_box = tk.LabelFrame(root, text="日志", padx=6, pady=6)
        log_box.pack(fill="both", expand=True, padx=12, pady=(8, 12))
        self.log = tk.Text(log_box, height=12, wrap="word")
        sb = tk.Scrollbar(log_box, command=self.log.yview)
        self.log.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True)

        self._poll()

    def _append(self, text):
        self.log.insert("end", text + "\n")
        self.log.see("end")

    def _poll(self):
        try:
            while True:
                msg = self.log_q.get_nowait()
                if msg.startswith("__PHASE__ "):
                    _, n, title = msg.split(" ", 2)
                    self.progress.configure(value=int(n) - 1)
                    self.stat.configure(text="步骤 %s/4 %s" % (n, title))
                    self._append("== %s ==" % title)
                    continue
                if msg == "__NOPY__":
                    self.progress.configure(value=0)
                    self.stat.configure(text="缺少 Python")
                    self.alt_btn.configure(state="normal")
                    messagebox.showwarning("没找到 Python",
                                           "这台机器上没有 3.10 以上的 Python。\n\n"
                                           "点「装 Python（winget）」交给系统装，或点「打开 Python 下载页」手动装。\n"
                                           "装完再点一次「开始安装」。")
                    continue
                if msg == "__OK__":
                    self.progress.configure(value=4)
                    self.stat.configure(text="完成")
                    self.start_btn.configure(state="normal")
                    self.job = None
                    self._append("依赖装好了：可以用 启动.bat，或 python kardsgen/gui.py。")
                    continue
                if msg == "__FAIL__":
                    self.stat.configure(text="失败")
                    self.start_btn.configure(state="normal")
                    self.job = None
                    continue
                self._append(msg)
        except queue.Empty:
            pass
        self.root.after(150, self._poll)

    def start(self):
        if self.job is not None:
            return
        self.start_btn.configure(state="disabled")
        self.alt_btn.configure(state="disabled")
        self.progress.configure(value=0)
        self.stat.configure(text="开始…")
        self.job = InstallJob({"mirror": MIRRORS.get(self.mirror_var.get(), "")}, self.log_q)
        self.job.start()

    def install_python(self):
        winget = shutil.which("winget")
        if not winget:
            messagebox.showinfo("没有 winget", "这台机器没有 winget，请手动去官网下载安装。")
            webbrowser.open(PY_URL)
            return
        self._append("调用 winget 安装 Python 3.12（会弹 UAC；装完再点「开始安装」）…")
        try:
            subprocess.Popen([winget, "install", "-e", "--id", WINGET_ID,
                              "--accept-package-agreements", "--accept-source-agreements"],
                             creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
            self._append("已拉起 winget，新窗口里看进度。")
        except OSError as exc:
            self._append("winget 启动失败：%s" % exc)

    def verify(self):
        if not os.path.exists(VENV_PY):
            messagebox.showinfo("还没装", "还没有 .venv，先点「开始安装」。")
            return

        def work():
            code = "import PIL, numpy, jieba, curl_cffi; print('OK', PIL.__version__, numpy.__version__, curl_cffi.__version__)"
            try:
                out = subprocess.run([VENV_PY, "-c", code], capture_output=True, text=True, timeout=60)
            except Exception as exc:
                self.log_q.put("验证失败：%s" % exc)
                return
            self.log_q.put(out.stdout.strip() or out.stderr.strip())

        threading.Thread(target=work, daemon=True).start()


def main():
    root = tk.Tk()
    app = App(root)
    if "--auto" in sys.argv:          # 启动.bat 发现没装依赖时会带这个参数打开
        root.after(400, app.start)
    root.mainloop()


def _run():
    import traceback
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        if getattr(sys, "frozen", False):
            log = os.path.join(os.path.dirname(sys.executable), "启动失败.txt")
        else:
            log = os.path.join(BASE, "启动失败.txt")
        with open(log, "w", encoding="utf-8") as f:
            f.write(traceback.format_exc())
        raise


if __name__ == "__main__":
    _run()
