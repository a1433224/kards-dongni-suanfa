# -*- coding: utf-8 -*-
"""engine.py -- 引擎封装：调 engine/italy.py 把一个国家的指令卡拆开重拼

对外：
    available_factions() -> {英文阵营: (中文目录, 指令卡数量)}
    run_same_faction(faction, out_dir, seed=None, rand=False) -> dict
"""
import io, os, sys, json, glob, subprocess

_HERE = os.path.dirname(os.path.abspath(__file__))
# engine/ 的几种可能位置：源码（kardsgen/../engine）、打包（_MEIPASS/engine）
for _cand in (os.path.join(os.path.dirname(_HERE), "engine"),
              os.path.join(_HERE, "engine"),
              os.path.join(getattr(sys, "_MEIPASS", _HERE), "engine")):
    if os.path.isdir(_cand) and _cand not in sys.path:
        sys.path.insert(0, _cand)
import splice as S

GEN = os.path.dirname(os.path.abspath(S.__file__))
ITALY = os.path.join(GEN, "italy.py")


class _LineWriter(io.TextIOBase):
    """把 italy.py 的 stdout 逐行转给回调，顺便认出 @progress 行。"""

    def __init__(self, on_progress=None):
        self.buf = ""
        self.lines = []
        self.on_progress = on_progress

    def write(self, text):
        self.buf += text
        while "\n" in self.buf:
            line, self.buf = self.buf.split("\n", 1)
            self.lines.append(line)
            if self.on_progress and line.startswith("@progress "):
                try:
                    done, total = line.split()[1].split("/")
                    self.on_progress(int(done), int(total))
                except ValueError:
                    pass
        return len(text)

    def flush(self):
        pass

    def reconfigure(self, **kwargs):
        """italy.py 会调 sys.stdout.reconfigure(encoding="utf-8")，这里当无事发生。"""
        return None

    def isatty(self):
        return False


def _run_italy_inproc(args, faction, out_dir, ver, tag_hint):
    """打包成 exe 时没有可用的解释器，直接在当前进程里跑 italy.py。"""
    import runpy
    from contextlib import redirect_stdout
    writer = _LineWriter(_LAST_PROGRESS[0] if _LAST_PROGRESS else None)
    old_argv = sys.argv
    sys.argv = [ITALY] + list(args)
    try:
        with redirect_stdout(writer):
            runpy.run_path(ITALY, run_name="__main__")
    except BaseException as exc:  # noqa: BLE001 - 全部转成失败结果
        return {"faction": faction, "ok": False, "err": f"{exc}"[-400:]}
    finally:
        sys.argv = old_argv
    txt = os.path.join(S.ROOT, "out", "_detail", f"{tag_hint}.txt")
    rows = open(txt, encoding="utf-8").read().strip().splitlines() if os.path.exists(txt) else []
    kept = [r.split(" <- ")[0] for r in rows if "整张保留" in r]
    return {"faction": faction, "ok": True, "count": len(rows), "kept": kept, "out": out_dir}


_LAST_PROGRESS = []


def available_factions():
    counts = {}
    for c in S.CARDS:
        counts[c["faction"]] = counts.get(c["faction"], 0) + 1
    return {f: (S.DIR[f], n) for f, n in sorted(counts.items(), key=lambda kv: -kv[1])}


def versioned_dir(out_dir):
    """版本作为国家目录下的子文件夹：Italy\v1 → Italy\v2 → Italy\v3

    返回 (输出目录, 版本号)。国家目录里直接有散图（老格式）时也会归到 v1。
    """
    n = 1
    while os.path.isdir(os.path.join(out_dir, f"v{n}")):
        n += 1
    return os.path.join(out_dir, f"v{n}"), n


def run_same_faction(faction, out_dir, seed=None, rand=False, on_progress=None):
    """同国籍模式：只用该阵营自己的卡拆头拆尾、配自己的底图，费用跟底图不重画

    目标目录里已经有上一版时，会自动另开 v2 / v3 子目录保留旧版。
    """
    _LAST_PROGRESS.clear()
    _LAST_PROGRESS.append(on_progress)
    out_dir, ver = versioned_dir(out_dir)
    out_rel = os.path.relpath(out_dir, S.ROOT)
    cmd = [sys.executable, os.path.join(GEN, "italy.py"),
           "--faction", faction, "--out", out_rel,
           "--tag", f"{faction}_v{ver}"]
    if seed is not None:
        cmd += ["--seed", str(seed)]
    if rand:
        cmd += ["--rand"]
    if getattr(sys, "frozen", False):
        return _run_italy_inproc(cmd[2:], faction, out_dir, ver, tag_hint=f"{faction}_v{ver}")

    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, encoding="utf-8", errors="replace", bufsize=1)
    out_lines, err_lines = [], []
    for line in proc.stdout:
        out_lines.append(line)
        if on_progress and line.startswith("@progress "):
            try:
                done, total = line.split()[1].split("/")
                on_progress(int(done), int(total))
            except ValueError:
                pass
    proc.wait()
    err_lines = proc.stderr.read() or ""
    if proc.returncode != 0:
        return {"faction": faction, "ok": False,
                "err": (err_lines or "".join(out_lines)).strip()[-400:]}
    tag = f"{faction}_v{ver}"
    txt = os.path.join(S.ROOT, "out", "_detail", f"{tag}.txt")
    rows = open(txt, encoding="utf-8").read().strip().splitlines() if os.path.exists(txt) else []
    kept = [r.split(" <- ")[0] for r in rows if "整张保留" in r]
    return {"faction": faction, "ok": True, "count": len(rows), "kept": kept, "out": out_dir}
