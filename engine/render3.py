# -*- coding: utf-8 -*-
"""v0.3 卡面重绘：与官方卡相同的排版（Noto Sans SC 可变字重 + 字距 + 数字加粗）"""
import sys, os, json, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont
(sys.stdout is not None) and sys.stdout.reconfigure(encoding="utf-8")

# 字体：优先 Noto Sans SC 可变字重（官方卡用的就是它），没有就退回微软雅黑
FONT_CANDIDATES = [
    os.path.expandvars(r"%WINDIR%\Fonts\NotoSansSC-VF.ttf"),
    os.path.expanduser("~/AppData/Local/Microsoft/Windows/Fonts/NotoSansSC-VF.ttf"),
    "/usr/share/fonts/truetype/noto/NotoSansSC-VF.ttf",
]
FONT_VF = next((f for f in FONT_CANDIDATES if os.path.exists(f)), None)
FONT_BOLD = next((f for f in [os.path.expandvars(r"%WINDIR%\Fonts\msyhbd.ttc"),
                              "/usr/share/fonts/opentype/noto/NotoSansCJKsc-Bold.otf"] if os.path.exists(f)), None)
FONT_REG = next((f for f in [os.path.expandvars(r"%WINDIR%\Fonts\msyh.ttc"),
                             "/usr/share/fonts/opentype/noto/NotoSansCJKsc-Regular.otf"] if os.path.exists(f)), None)
C_TITLE = (70, 67, 68)
C_DESC  = (78, 73, 69)
C_SHADOW = (196, 191, 179)

TITLE_SIZE, TITLE_TRACK = 44, 2
DESC_SIZE, DESC_TRACK, LINE_H = 32, 1, 35
ERASE = (504, 672, 16, 484)

_cache = {}
def font(w, size):
    key = (w, size)
    if key not in _cache:
        if FONT_VF:
            f = ImageFont.truetype(FONT_VF, size)
            try: f.set_variation_by_axes([w])
            except Exception: pass
        else:
            path = FONT_BOLD if w >= 650 else (FONT_REG or FONT_BOLD)
            if not path:
                raise RuntimeError("找不到中文字体：请安装 Noto Sans SC 或微软雅黑")
            f = ImageFont.truetype(path, size)
        _cache[key] = f
    return _cache[key]

def draw_tracked(d, text, f_reg, f_bold, x, y, track, fill):
    """逐字绘制；数字用粗体字重"""
    for ch in text:
        f = f_bold if ch.isdigit() or ch in "+-" else f_reg
        d.text((x, y), ch, font=f, fill=fill)
        x += f.getlength(ch) + track
    return x

def measure(text, f_reg, f_bold, track):
    w = 0
    for ch in text:
        f = f_bold if ch.isdigit() or ch in "+-" else f_reg
        w += f.getlength(ch) + track
    return w - track

def wrap(text, f_reg, f_bold, track, maxw):
    lines, cur = [], ""
    for ch in text:
        if measure(cur + ch, f_reg, f_bold, track) > maxw and cur:
            lines.append(cur); cur = ch
        else:
            cur += ch
    if cur: lines.append(cur)
    # 别让句读单独占一行（收尾的 。」，」往前并）
    for i in range(1, len(lines)):
        while lines[i] and lines[i][0] in "。，、！？；：）”」":
            lines[i - 1] += lines[i][0]
            lines[i] = lines[i][1:]
    return [l for l in lines if l.strip()]

def line_count(text):
    """按官方排版规则估算会排成几行（32px→3行降 28px，最低 24px，宽度 424）"""
    size = DESC_SIZE
    fr = font(500, size); fb = font(700, size)
    lines = wrap(text, fr, fb, DESC_TRACK, 424)
    if len(lines) > 2:
        size = 28
        while True:
            fr = font(500, size); fb = font(700, size)
            lines = wrap(text, fr, fb, DESC_TRACK, 424)
            if len(lines) <= 3 or size <= 24: break
            size -= 2
    return len(lines)

def render(card, base, out, seed=0):
    im = Image.open(base).convert("RGB")
    a = np.array(im).astype(np.float32)
    # 纸底：中位色 + 噪声
    reg = a[600:660, 28:472].reshape(-1, 3)
    br = reg[reg.mean(axis=1) > 150]
    paper = br.mean(axis=0) if len(br) > 100 else reg.mean(axis=0)
    sd = float(np.clip((br - paper).std() if len(br) > 100 else 4.0, 2.0, 9.0))
    rng = np.random.default_rng(seed)
    y0, y1, x0, x1 = ERASE
    patch = paper + rng.normal(0, sd, (y1-y0, x1-x0, 3))
    xs = np.linspace(-1, 1, x1-x0)[None, :, None]
    patch *= (1 - 0.04*np.abs(xs)**2)
    a[y0:y1, x0:x1] = np.clip(patch, 0, 255)
    im = Image.fromarray(a.astype(np.uint8))
    d = ImageDraw.Draw(im)

    # 标题
    size = TITLE_SIZE
    while True:
        fr = font(700, size); fb = font(700, size)
        w = measure(card["name"], fr, fb, TITLE_TRACK)
        if w <= 410 or size <= 26: break
        size -= 2
    x = (500 - w) / 2
    draw_tracked(d, card["name"], fr, fb, x+1.5, 509.5, TITLE_TRACK, C_SHADOW)
    draw_tracked(d, card["name"], fr, fb, x, 508, TITLE_TRACK, C_TITLE)

    # 正文
    # 官方排版：1–2 行用 32px，3 行降到 28px（行高恒为 35），再多继续缩
    dsize = DESC_SIZE
    fr = font(500, dsize); fb = font(700, dsize)
    lines = wrap(card["text"], fr, fb, DESC_TRACK, 424)
    if len(lines) > 2:
        dsize = 28
        while True:
            fr = font(500, dsize); fb = font(700, dsize)
            lines = wrap(card["text"], fr, fb, DESC_TRACK, 424)
            if len(lines) <= 3 or dsize <= 24: break
            dsize -= 2
    for i in range(1, len(lines)):
        while lines[i] and lines[i][0] in "。，、！？；：）”":
            lines[i - 1] += lines[i][0]
            lines[i] = lines[i][1:]
    lines = [l for l in lines if l.strip()]
    if len(lines) > 3:
        lines = lines[:3]
        lines[-1] = lines[-1][:max(1, len(lines[-1]) - 2)] + "…"
    y = 562
    for ln in lines[:3]:
        w = measure(ln, fr, fb, DESC_TRACK)
        draw_tracked(d, ln, fr, fb, (500-w)/2 + 1.5, y+1.5, DESC_TRACK, C_SHADOW)
        draw_tracked(d, ln, fr, fb, (500-w)/2, y, DESC_TRACK, C_DESC)
        y += LINE_H
    im.save(out)
    return dsize, len(lines)
