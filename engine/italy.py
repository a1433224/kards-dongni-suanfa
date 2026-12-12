# -*- coding: utf-8 -*-
"""italy.py — 意大利指令卡拆开重拼（头尾自由配对 + 可随机重摇）

  python engine/italy.py                    # 默认顺序配对 → out/italy
  python italy.py --rand              # 随机配对一次
  python italy.py --out out/italy_r2 --seed 123
"""
import json, os, sys, glob, re, random, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
(sys.stdout is not None) and sys.stdout.reconfigure(encoding="utf-8")
import render3, splice as S, badge, compat

ap = argparse.ArgumentParser(description="指令卡拆开重拼（--faction 换阵营）")
ap.add_argument("--out", default="out/italy")
ap.add_argument("--seed", type=int, default=None)
ap.add_argument("--rand", action="store_true")
ap.add_argument("--faction", default="Italy")
ap.add_argument("--tag", default=None, help="明细文件名（默认用输出目录名）")
args = ap.parse_args()
SEED = args.seed if args.seed is not None else (random.randrange(1 << 30) if args.rand else 0)
rnd = random.Random(SEED)

if os.environ.get("CARDS_JSON"):
    # 外部素材：由 ingest.py 扫描「新素材」目录生成的临时卡表
    _cs = json.load(open(os.environ["CARDS_JSON"], encoding="utf-8"))
    CARDS = sorted(_cs, key=lambda c: (c["kredits"], c["name_zh"]))
else:
    CARDS = sorted([c for c in S.CARDS if c["faction"] == args.faction], key=lambda c: (c["kredits"], c["name_zh"]))
OUT = os.path.join(S.ROOT, args.out)
os.makedirs(OUT, exist_ok=True)
N = len(CARDS)
TAG = args.tag or os.path.basename(OUT)

def clean(t):
    t = re.sub(r"[\r\n\t\u3000]+", " ", (t or "")).strip()
    t = re.sub(r"\s{2,}", " ", t)
    if t.count("“") != t.count("”"):
        t = t.replace("“", "").replace("”", "")
    return t.strip()

def fin(t):
    t = re.sub(r"\s+$", "", (t or "").strip())
    if not t: return t
    if t[-1] in "。！？": return t
    if t[-1] == "”" and len(t) > 1 and t[-2] in "。！？": return t   # …。” 不再补句号
    return t + "。"

AND_RE = re.compile(r'^(?P<before>.+?)，且：?[“"](?P<inner>.+?)[”"]。?$')

def parts(desc):
    """切成「头 / 尾」。带「，且：“……”」的卡按 且 切：
    头 = 「…，且：」，尾 = 引号里的内容（可以换成别的尾，作用对象仍是 且 前面那个目标）。"""
    d = clean(desc)
    m = AND_RE.match(d)
    if m and d.count("，且") == 1:
        before, inner = m.group("before").strip(), m.group("inner").strip()
        if inner and inner[-1] not in "。！？": inner += "。"
        return clean(before + "，且："), clean(inner), True
    i = d.find("。")
    if 0 < i < len(d) - 1: c1, c2 = d[:i + 1], d[i + 1:]
    else:
        j = max(d.rfind("，"), d.rfind(","))
        if j > 0 and j < len(d) - 1: c1, c2 = d[:j + 1], d[j + 1:]
        else: c1, c2 = d, ""
    return clean(c1), clean(c2), False

def needy(t):
    m = compat.mask(t)
    return any(re.search(trig, m) for trig, _, _ in compat.RULES)

def base_for(card):
    """底图沿用同阵营同费用的官方卡；没有该费用的卡就用不高于它的最近一张。
    费用跟着底图走，左上角一律不动。"""
    p = S.base_path(card)
    if p:
        return p, card["kredits"]
    same = [c for c in CARDS if S.base_path(c)]
    if not same:
        return None, card["kredits"]
    lower = [c for c in same if c["kredits"] <= card["kredits"]]
    pick = min(lower or same, key=lambda c: abs(c["kredits"] - card["kredits"]))
    return S.base_path(pick), pick["kredits"]


heads, tails = [], []
for c in CARDS:
    h, t = S.split_at(c)
    if not t: t = c["name_zh"]
    c1, c2, is_and = parts(c["description"])
    heads.append({"card": c, "text": c1, "name": h, "and": is_and})
    tails.append({"card": c, "text": c2 or c1, "name": t, "needy": needy(c2 or c1), "and": is_and})

def ok(i, j):
    h, t = heads[i], tails[j]
    # 头尾接缝处不要叠字（「军」+「军团精神」= 军军团精神）
    _h, _t = re.sub(r"\s+", "", h["name"]), re.sub(r"\s+", "", t["name"])
    if _h and _t and _h[-1] == _t[0]:
        return False
    # 头允许一个字（「军」+「司令部」），尾至少两个字（避免「KM」+「程」这种半截名）
    if not re.sub(r"\s+", "", h["name"]) or len(re.sub(r"\s+", "", t["name"])) < 2:
        return False
    if h["card"]["name_zh"] == t["card"]["name_zh"]: return False
    if re.match(r"^(将其|将之)", t["text"]) and not re.search(r"(敌方目标|个敌方单位|个目标|个敌方)", h["text"]):
        return False        # 「将其消灭」前面必须真的指定过一个单位/目标（敌方总部不算）
    if "若是构筑之外的牌" in t["text"] and not re.search(r"抽|加入|置于|开发|发现", h["text"]):
        return False        # 「若是构筑之外的牌」得先有张牌进来
    if "其花费" in t["text"] and not re.search(r"抽|卡牌|加入|置于|开发", h["text"]):
        return False        # 「其花费」说的是牌的花费，前句得有牌
    if re.match(r"^(将其消灭|将其)", t["text"]) and "消灭" in h["text"]:
        return False        # 前面已经消灭过了，「将其消灭」重复
    if "若其被压制" in t["text"]:
        if not re.search(r"压制", h["text"]): return False
        if "压制 1 个单位" in h["text"] or "压制该单位" in h["text"]:
            return False    # 刚压制完又说「若其被压制」——自相矛盾
    ttx = re.sub(r"\s+", "", t["text"])
    if t["and"] and not h["and"]:
        return False        # 引号里那段（亡计：…）只能接在「，且：」后面
    if h["and"] and (t["and"] or "：" in ttx[:4]):
        return False        # 「且：」后面再接个带冒号的从句会串味
    if re.match(r"^(直到|并且|以及|但|而是|，)", ttx):
        return False        # 尾是个碎片（如「直到回合结束。」）

    if re.match(r"^使(其|目标)获得", ttx) and not re.search(r"(对 1 个|选择|指向|个敌方|个单位)", h["text"]):
        return False        # 「使其获得…」前面没有指定对象
    hnm0 = re.sub(r"\s+", "", h["text"])
    if re.search(r"消灭(所有|全部)", hnm0) and re.match(r"^(使其|将其|使该)", ttx):
        return False        # 已经全灭了，后面又说「使其…」
    if re.match(r"^若是", ttx) and not re.search(r"(部署|召集|召唤|打出|加入)", hnm0):
        return False        # 「若是总部，…」前面得有个部署动作
    if re.match(r"^(所有|每个|每有|随机)", ttx) and not re.search(r"(对|造成|获得|召集|消灭|移除|使|将|抽|弃|转换)", hnm0[-6:] + "|" + ttx[:2]):
        if not re.search(r"(对|造成|获得|召集|消灭|移除|使|将|抽|弃|转换)$", hnm0):
            return False        # 尾以「所有…」开头、前半句又不是动作，读起来断
    if re.match(r"^将其余", ttx) and not re.search(r"(选择|卡组顶|手牌|弃|抽|移除)", hnm0):
        return False        # 「将其余 2 张…」前面得先挑过牌
    if not re.search(r"(造成|抽|消灭|获得|使|将|召集|弃|压制|返回|转换|转化|开发|移|增加|减少|复制|定向|战斗)", ttx):
        return False        # 尾句没有动词，是「炮兵和战斗机。」这种碎片
    hnm = re.sub(r"\s+", "", h["text"])
    if ttx in hnm or (hnm and hnm in ttx):
        return False        # 头尾说了同一句话（重复挂）
    if "所有" in hnm and re.match(r"^(消灭|移除|压制) 1 个", ttx):
        return False        # 「消灭所有…」之后又「消灭 1 个」是冗余
    if re.sub(r"\s+", "", h["name"] + t["name"]) in {c["name_zh"] for c in S.CARDS}:
        return False        # 拼出来的名字和某张真卡撞名
    if re.sub(r"\s+", "", h["name"]) == re.sub(r"\s+", "", t["name"]):
        return False        # 「护航」+「护航」这种同名重复
    if "再重复三次" in t["text"] and not re.search(r"抽|弃", h["text"]):
        return False        # 「再重复三次」原本挂在抽牌+弃牌上，别挂到伤害上（4 费 16 伤害）
    if "改为造成" in t["text"] and not re.search(r"(个目标|个单位|个敌方)", h["text"]):
        return False        # 「改为造成」只能改单体伤害
    if "所有单位" in t["text"] and "1 个单位" in h["text"]:
        return False        # 「消灭…所有单位」把前面「消灭 1 个单位」吞了，冗余
    m_dmg = [int(x) for x in re.findall(r"造成\s*(\d+)\s*点", h["text"])]
    m_new = re.search(r"改为造成\s*(\d+)\s*点", t["text"])
    if m_new and m_dmg and int(m_new.group(1)) <= max(m_dmg):
        return False        # 「改为造成 X」不比原来大，等于没改
        return False        # 「若其被压制」前面得有压制动作
    if "改为" in t["text"] and "造成" not in h["text"]:
        return False        # 「改为造成…」得有前一句的伤害可改
    merged = fin(fin(h["text"]) + t["text"])
    return compat.check(merged)[0] and render3.line_count(merged) <= 3

# 头 → 尾 的最大匹配（Kuhn 增广路），避免贪心把某个头逼到最后只剩自己的尾
adj = []
for i in range(N):
    cand = [j for j in range(N) if ok(i, j)]
    cand.sort(key=lambda j: (not tails[j]["needy"], abs((j - i + N) % N)))   # 依赖型尾优先，再按环形距离
    adj.append(cand)

if os.environ.get("DBG"):
    import collections as _c
    print("edges per head:", _c.Counter(len(a) for a in adj))
    for i, a in enumerate(adj):
        if len(a) < 3:
            print(f'  head[{i}] {heads[i]["card"]["name_zh"]} 只有 {len(a)} 个可选尾 | 头={heads[i]["text"]!r}')

# 每个「头」自己挑一个合法的「尾」；同一个尾可以被多张卡复用（不再一一配对），
# 这样只有当某张卡连一个合法尾都没有时才会整张保留。
usage = [0] * N
assign = [None] * N
_order = list(range(N))
rnd.shuffle(_order)
for _i in _order:
    _cand = adj[_i]
    if not _cand:
        continue
    _cand2 = [_j for _j in _cand if usage[_j] < 2] or _cand   # 一个尾最多用 2 次
    _m = min(usage[_j] for _j in _cand2)
    _pick = [_j for _j in _cand2 if usage[_j] == _m]
    _j = rnd.choice(_pick)
    assign[_i] = _j
    usage[_j] += 1

plans = []
for i in range(N):
    h, j = heads[i], assign[i]
    if j is None:
        plans.append({"a": h["card"], "b": None, "name": h["card"]["name_zh"],
                      "text": fin(clean(h["card"]["description"])),
                      "note": "没有合法的后半句可配，整张保留", "src": h["card"]["name_zh"]})
    else:
        t = tails[j]
        plans.append({"a": h["card"], "b": t["card"], "name": re.sub(r"\s+", "", h["name"] + t["name"]),
                      "text": fin(h["text"] + t["text"]), "note": "",
                      "src": f'{h["card"]["name_zh"]}(头) + {t["card"]["name_zh"]}(尾)'})

def make(i, p):
    a = p["a"]
    base, shown_cost = base_for(a)
    c = {"name": p["name"], "text": p["text"], "faction": a["faction"], "cost": shown_cost,
         "base_path": base, "src": p["src"], "orig": a["name_zh"], "note": p["note"]}
    path = os.path.join(OUT, f'{c["cost"]}k_{c["name"]}.png')
    ds, nl = render3.render(c, base, path, seed=(SEED + i * 13 + 3))
    c.update(png=path, desc_px=ds, lines=nl)
    return c

made = []
for _i, _p in enumerate(plans):
    made.append(make(_i, _p))
    print(f"@progress {_i + 1}/{len(plans)}", flush=True)
DETAIL = os.path.join(S.ROOT, "out", "_detail")
os.makedirs(DETAIL, exist_ok=True)
json.dump(made, open(os.path.join(DETAIL, f"{TAG}.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
open(os.path.join(DETAIL, f"{TAG}.txt"), "w", encoding="utf-8").write(
    "\n".join(f'{m["cost"]}K {m["name"]} <- {m["src"]} |{m["text"]}{("  // " + m["note"]) if m["note"] else ""}' for m in made))
print(f'seed={SEED}  共 {len(made)} 张 → {OUT}')
print("整张保留:", [f'{m["cost"]}K {m["name"]}' for m in made if m["note"]] or "无")

from PIL import Image
W, H, COLS = 250, 351, 6
rows_n = (len(made) + COLS - 1) // COLS
sheet = Image.new("RGB", (W * COLS, H * rows_n), (28, 28, 30))
for k, m in enumerate(made):
    sheet.paste(Image.open(m["png"]).resize((W, H), Image.LANCZOS), ((k % COLS) * W, (k // COLS) * H))
sheet.save(os.path.join(OUT, "_contact_sheet.png")); print("sheet ok")
