# -*- coding: utf-8 -*-
"""compat.py — 组合合法性检查：后半句依赖某个行为时，前面必须真有那个行为。

  消灭 1 个攻击力不小于 4 的单位。每抽到 1 张攻击力不小于 4 的单位，获得 2 个指挥点。
  —— 后半句由「抽到」触发，但整张卡没有任何抽牌 → 不合法。

规则来源：官方 674 张指令卡里，这类「每…」从句几乎总能找到对应动作；
引号里的（“每回合累计受到的伤害…”）是授予的静态能力，自成一体，不检查。
"""
import os
import re

RULES = [
    (r"每(?:次|当)?[^。]{0,6}抽到",               r"抽\s*[\d一二两三四五六七八九十]+\s*张|抽取", "抽牌"),
    (r"每(?:次|当)?[^。]{0,6}造成[^。]{0,4}伤害", r"造成\s*[\d一二两三四五六七八九十]+\s*点伤害", "造成伤害"),
    (r"每(?:次|当)?[^。]{0,6}受到[^。]{0,4}伤害", r"受到\s*[\d一二两三四五六七八九十]+\s*点伤害", "受到伤害"),
    (r"每(?:次|当)?[^。]{0,6}消灭",               r"消灭|造成\s*[\d一二两三四五六七八九十]+\s*点伤害", "消灭或造成伤害"),
    (r"每(?:次|当)?[^。]{0,6}弃(?:掉|置)",        r"弃", "弃牌"),
    (r"每(?:次|当)?[^。]{0,6}消耗",               r"消耗", "消耗"),
    (r"每(?:次|当)?[^。]{0,6}损失",               r"损失", "损失"),
    (r"每(?:次|当)?[^。]{0,6}被压制",             r"压制", "被压制"),
]

def mask(text):
    """把 “…” 里的内容抹掉——授予的静态能力自成一体，不参与因果检查"""
    return re.sub(r"“[^”]*”", "“…”", text or "")

def clauses(text):
    out = []
    for s in re.split(r"(?<=[。！？])", (text or "").strip()):
        s = s.strip()
        if s: out.append(s)
    return out

def check(text):
    """返回 (是否合法, 说明)"""
    cl = clauses(text)
    if len(cl) < 2:
        return True, ""
    mcl = clauses(mask(text))          # 先整段抹掉引号内容，再切句（避免引号被。切断）
    for i, c in enumerate(mcl):
        for trig, need, what in RULES:
            if not re.search(trig, c):
                continue
            rest = "".join(mcl[:i] + mcl[i + 1:])
            if re.search(need, rest):
                continue
            return False, f"「{cl[i][:16]}…」需要{what}，但整张卡没有这个动作"
    return True, ""
