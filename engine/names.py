# -*- coding: utf-8 -*-
"""names.py — 卡名断句：先剥掉拉丁/数字前缀，再用 jieba 分词，词典兜底"""
import os
import re, json, sys
try:
    import jieba
    jieba.setLogLevel(60)
except Exception:
    jieba = None

LEX = ["意大利","波尔多","地中海","我们的","皇家","罗马","海军","空军","陆军","东线","西线","南线","北线",
       "沙漠","空中","殖民","钢铁","春季","夏季","秋季","冬季","一日","人控","单刀","护航","红海","进攻",
       "神射手","潜艇","指挥部","舰队","山地","支援","装甲","步兵","炮兵","轰炸","战斗","防空","海岸",
       "要塞","军团","部队","突击","攻势","精神","条约","边界","推进","突袭","直入","鱼雷","跑道","蛮力",
       "先峰","交战","防线","侦察","补给","空降","游击","雪橇","运输","医疗","工程","指挥","司令部","军团司令部"]
LEX = sorted(set(LEX), key=len, reverse=True)

# 人工指定的断法（词典/jieba 会切错的专名）
OVERRIDE = {
    "军司令部": ("军", "司令部"),
}

LATIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9\-\.\s]*?)(?=[\u4e00-\u9fff])")

def _fix_particle(head, s):
    """不要切在「的」前面：我们的海 → 我们的 | 海"""
    tail = s[len(head):]
    while tail and tail[0] in "的与和及" and len(tail) > 1:
        head += tail[0]; tail = tail[1:]
    return head, tail

def _split_cn(s):
    """纯中文名：jieba 首个 ≥2 字的词边界；不行再词典；再不行按 2 字切"""
    if len(s) <= 2: return s, ""
    if jieba:
        segs = [x for x in jieba.lcut(s) if x.strip()]
        acc = ""
        for x in segs:
            if len(acc) + len(x) >= len(s): break
            acc += x
            if 2 <= len(acc) <= 4: return acc, s[len(acc):]
    for w in LEX:
        if s.startswith(w) and len(s) - len(w) >= 1 and len(w) >= 2:
            return w, s[len(w):]
    return s[:2], s[2:]

def split_name(name):
    name = (name or "").strip()
    if name in OVERRIDE: return OVERRIDE[name]
    if len(name) <= 2: return name, ""
    m = LATIN.match(name)
    if m:
        head, rest = m.group(1), name[m.end():]
        if rest: return head, rest
    h, t = _split_cn(name)
    return _fix_particle(h, name)
