# -*- coding: utf-8 -*-
"""splice.py — 卡牌拆分重组器（卡名按词典断句，数值原样搬运）
  python splice.py --a 护航攻击 --b 我们的海
  python splice.py --a 殖民梦 --b 沙漠推进 --ahead 2
  python splice.py --batch 10
"""
import json, os, sys, glob, re, random, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
(sys.stdout is not None) and sys.stdout.reconfigure(encoding="utf-8")
import render3, names, compat

_HERE = os.path.dirname(os.path.abspath(__file__))


def _assets_root():
    """代码与数据所在目录：源码运行时是项目根，PyInstaller 打包后是解包目录。"""
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", _HERE)
    return os.path.dirname(_HERE)


def _user_root():
    """用户可写根：源码运行时是项目根，打包后是 exe 所在目录。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(_HERE)


ASSETS = _assets_root()
ROOT   = _user_root()
OUTDIR = os.path.join(ROOT, "out", "splice")
DIR = {"Germany":"德国","Britain":"英国","USA":"美国","Soviet":"苏联","Japan":"日本",
       "France":"法国","Italy":"意大利","Poland":"波兰","Finland":"芬兰","Neutral":"中立","Anzac":"澳新军团"}
def material_roots():
    """素材可能散在几个目录：官方原卡（自己整理的）、采集卡图（采集器下的）、新素材（临时丢的）。
    按顺序找，先找到先用；KARDS_MATERIALS 环境变量优先级最高。"""
    roots = []
    env = os.environ.get("KARDS_MATERIALS")
    if env:
        roots.append(env)
    roots += [os.path.join(ROOT, "官方原卡"),
              os.path.join(ROOT, "采集卡图"),
              os.path.join(ROOT, "新素材"),
              ROOT]
    seen, out = set(), []
    for r in roots:
        k = os.path.normcase(os.path.abspath(r))
        if k not in seen and os.path.isdir(r):
            seen.add(k)
            out.append(r)
    return out


SRC    = material_roots()[0] if material_roots() else os.path.join(ROOT, "官方原卡")  # 兼容旧引用
CARDS = json.load(open(os.path.join(ASSETS, "data", "orders.json"), encoding="utf-8"))
BYNAME = {c["name_zh"]: c for c in CARDS}

def base_path(c):
    """卡图路径：外部拖进来的图直接用自己的 png_path；否则按「阵营/费用档/名字」去素材里找
    （素材把 7 费及以上的都放在 7k 目录里，所以先精确档、再 7k 档、最后全目录搜名字）"""
    if c.get("png_path") and os.path.exists(c["png_path"]):
        return c["png_path"]
    tiers = [f"{c['kredits']}k", f"{min(c['kredits'], 7)}k"]
    for root in material_roots():
        fac = os.path.join(root, DIR[c["faction"]])
        if not os.path.isdir(fac):
            continue
        for tier in tiers:
            hit = glob.glob(os.path.join(fac, tier, f"{c['name_zh']}_*.png"))
            if hit:
                return hit[0]
        hit = glob.glob(os.path.join(fac, "**", f"{c['name_zh']}_*.png"), recursive=True)
        if hit:
            return hit[0]
    return None

def split_at(card, headlen=None):
    """headlen 不给就用词典断句；给了就硬切"""
    name = card["name_zh"]
    if headlen: return name[:headlen], name[headlen:]
    return names.split_name(name)

def halves(text):
    text = (text or "").strip()
    i = text.find("。")
    if 0 <= i < len(text) - 1: return text[:i+1], text[i+1:].strip()
    j = max(text.rfind("，"), text.rfind(","))
    if 0 < j < len(text) - 1: return text[:j+1], text[j+1:].strip()
    return text, ""

def splice(a, b, a_head=None, b_head=None, base_from="a", order="ht"):
    ah, at = split_at(a, a_head)
    bh, bt = split_at(b, b_head)
    if not bt: bt = b["name_zh"]            # 对侧是两字名（无可切尾）时，整条名字当尾巴
    a1, a2 = halves(a["description"]); b1, b2 = halves(b["description"])
    text = (a1 + (b2 or b1)) if order == "ht" else (b1 + (a2 or a1))
    base = a if base_from == "a" else b
    return {"name": re.sub(r"\s+", " ", ah + bt).strip(), "text": text,
            "faction": base["faction"], "cost": base["kredits"],
            "base_path": base_path(base), "src": f'{a["name_zh"]}／{b["name_zh"]}'}

def clean(c):
    t = (c.get("text") or "").strip()
    return bool(t) and "”" not in t and "\x00" not in t

def emit(cards, tag):
    os.makedirs(OUTDIR, exist_ok=True)
    made = []
    for i, c in enumerate(cards):
        if not c["base_path"] or not clean(c): continue
        p = os.path.join(OUTDIR, f"{tag}_{c['cost']}k_{c['name']}.png")
        ds, nl = render3.render(c, c["base_path"], p, seed=i + 1)
        c.update(png=p, desc_px=ds, lines=nl)
        made.append(c)
    return made

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a"); ap.add_argument("--b")
    ap.add_argument("--ahead", type=int, default=None, help="A 卡名强制切点")
    ap.add_argument("--bhead", type=int, default=None, help="B 卡名强制切点")
    ap.add_argument("--batch", type=int, default=0)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    if args.a and args.b:
        A, C = BYNAME[args.a], BYNAME[args.b]
        combos = [splice(A, C, args.ahead, args.bhead, "a", "ht"),
                  splice(C, A, args.bhead, args.ahead, "b", "ht"),
                  splice(A, C, args.ahead, args.bhead, "b", "ht"),
                  splice(C, A, args.bhead, args.ahead, "a", "ht")]
        made = emit(combos, "pair")
        for m in made:
            print(f'{m["name"]:<8} {m["faction"]}{m["cost"]}费 {m["desc_px"]}px/{m["lines"]}行 | {m["text"]}')
    else:
        random.seed(args.seed)
        made = []
        skipped = 0
        for k in range(args.batch):
            fac = random.choice(sorted({c["faction"] for c in CARDS}))
            sub = [c for c in CARDS if c["faction"] == fac]
            if len(sub) < 2: continue
            got = None
            for _ in range(12):                     # 组合不合法就重摇
                A, C = random.sample(sub, 2)
                cand = splice(A, C, None, None, random.choice("ab"), random.choice(["ht", "th"]))
                if compat.check(cand["text"])[0]:
                    got = cand; break
                skipped += 1
            if not got: continue
            made += emit([got], f"b{k:02d}")
        print(f"（为避开不合法组合，重摇了 {skipped} 次）")
        for m in made:
            print(f'{m["name"]:<10} {m["faction"]:<7}{m["cost"]}费 | {m["text"][:52]}')
    json.dump(made, open(os.path.join(ROOT, "gen", "data", "splice_last.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"\n共 {len(made)} 张 → {OUTDIR}")

if __name__ == "__main__":
    main()
