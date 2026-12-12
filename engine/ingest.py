# -*- coding: utf-8 -*-
r"""ingest.py — 扫描「新素材」目录里拖进来的卡图，自动生成组合卡

  python ingest.py                # 扫描 + 生成
  python ingest.py --dry          # 只列表，不生成

卡图摆放（文件夹名就是国家，文件名前缀就是费用）：
    新素材\德国\3k_装甲突击_xxx.png
    新素材\德国\7k\装甲突击.png        （子文件夹也能识别费用）
卡名取文件名里的中文部分；描述优先按卡名去 orders.json 里查，
查不到的会在结尾列出来（需要 OCR 或旁边放一个同名 .txt 写描述）。
"""
import os, re, sys, json, glob, argparse, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
(sys.stdout is not None) and sys.stdout.reconfigure(encoding="utf-8")
import splice as S

ROOT = S.ROOT
DROP = os.path.join(ROOT, "新素材")
OUTDIR = os.path.join(ROOT, "out", "新素材")
DATA = os.path.join(ROOT, "out", "_detail")
EN = {v: k for k, v in S.DIR.items()}

ap = argparse.ArgumentParser()
ap.add_argument("--dry", action="store_true")
ap.add_argument("--seed", type=int, default=None)
args = ap.parse_args()

def parse_one(p):
    fac_cn = os.path.relpath(p, DROP).split(os.sep)[0]
    faction = EN.get(fac_cn)
    if not faction:
        return None
    stem = os.path.splitext(os.path.basename(p))[0]
    cost = None
    parent = os.path.basename(os.path.dirname(p))
    m = re.match(r"^(\d+)k$", parent)
    if m:
        cost = int(m.group(1))
    m = re.match(r"^(\d+)\s*[kK][_ ]", stem)
    if m:
        cost = int(m.group(1))
        stem = stem[m.end():]
    name = stem.split("_")[0].strip()
    if not name:
        name = stem.strip()
    desc = ""
    hit = S.BYNAME.get(name)
    if hit:
        desc = hit["description"]
        if cost is None:
            cost = hit["kredits"]
    if not desc:
        side = os.path.splitext(p)[0] + ".txt"
        if os.path.exists(side):
            desc = open(side, encoding="utf-8").read().strip()
    return {"name_zh": name, "description": desc, "faction": faction,
            "kredits": cost if cost is not None else 1, "png_path": p}

found, missing = {}, []
for p in sorted(glob.glob(os.path.join(DROP, "**", "*.png"), recursive=True)):
    if "_待识别" in p:
        continue
    c = parse_one(p)
    if not c:
        continue
    if not c["description"]:
        missing.append((c["faction"], c["kredits"], c["name_zh"], p))
        continue
    found.setdefault(c["faction"], []).append(c)

print("=== 扫到卡图 ===")
for f, cs in found.items():
    print(f"  {f:<8} {len(cs)} 张： " + "、".join(f'{c["kredits"]}K {c["name_zh"]}' for c in cs[:8])
          + (" …" if len(cs) > 8 else ""))
if missing:
    print(f"=== 缺描述（{len(missing)} 张，没生成）===")
    for f, k, n, p in missing:
        print(f"  {f} {k}K {n}  {os.path.relpath(p, ROOT)}")
if args.dry or not found:
    sys.exit(0)

os.makedirs(OUTDIR, exist_ok=True)
os.makedirs(DATA, exist_ok=True)
for f, cs in found.items():
    if len(cs) < 2:
        print(f"  {f}: 只有 1 张，跳过多开（拆开重拼至少要 2 张）")
        continue
    tmp = os.path.join(DATA, f"_ingest_{f}.json")
    json.dump(cs, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    env = dict(os.environ, CARDS_JSON=tmp)
    cmd = [sys.executable, os.path.join(ROOT, "gen", "italy.py"),
           "--out", os.path.join("out", "新素材", f), "--faction", f]
    if args.seed is not None:
        cmd += ["--seed", str(args.seed)]
    print(f"--- 生成 {f} ---")
    subprocess.run(cmd, env=env, check=False)
