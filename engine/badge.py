# -*- coding: utf-8 -*-
"""badge.py — 在卡面左上角费用徽章上重写数字（缺 8/9 费底图时用）

做法全靠量：
1. 在左上角找费用方框（深色块）的真实边界
2. 用方框内的原底色整块填掉（连小号副数字一起清）
3. 量出原数字的墨迹框（排除橙色 K），按同高度、同中心重新画数字
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from render3 import font


def _box_bounds(arr, bg=(46, 48, 43), tol=20):
    """从方框中心做一次连通填充（对底色容差），取到费用方框的真实外框"""
    h, w, _ = arr.shape
    sub = arr[:min(160, h), :min(160, w)].astype(int)
    mask = (np.abs(sub - np.array(bg)).max(axis=2) <= tol)
    # 种子：左上角区域里最大的那块背景（避开卡边框）
    from collections import deque
    seen = np.zeros_like(mask, bool)
    best = None
    for sy in range(4, min(150, mask.shape[0]), 6):
        for sx in range(4, min(60, mask.shape[1]), 6):
            if not mask[sy, sx] or seen[sy, sx]:
                continue
            q = deque([(sy, sx)])
            seen[sy, sx] = True
            ys, xs = [], []
            while q:
                y, x = q.popleft()
                ys.append(y); xs.append(x)
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < mask.shape[0] and 0 <= nx < mask.shape[1] and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        q.append((ny, nx))
            area = len(ys)
            bw, bh = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
            if area > 800 and 45 <= bw <= 120 and 45 <= bh <= 130:
                cand = (area, min(xs), min(ys), max(xs), max(ys))
                if best is None or cand[0] > best[0]:
                    best = cand
    if best is None:
        return None
    _, x0, y0, x1, y1 = best
    return int(x0), int(y0), int(x1), int(y1)


def _digit_style(arr, box):
    """量原数字：浅灰墨迹（排除橙色 K）的墨迹框 + 中心 + 墨色"""
    x0, y0, x1, y1 = box
    sub = arr[y0:y1 + 1, x0:x1 + 1].astype(int)
    r, g, b = sub[:, :, 0], sub[:, :, 1], sub[:, :, 2]
    bright = (r + g + b) / 3
    gray_ink = (bright > 130) & (np.abs(r - g) < 14) & (np.abs(g - b) < 18)
    # 数字在方框左侧 62% 以内
    cut = int(0.62 * gray_ink.shape[1])
    gray_ink[:, cut:] = False
    # 只用方框上半部分、左半边来认「大数字」，避免把右下的副数字量进来
    gray_ink[int(0.74 * gray_ink.shape[0]):, :] = False
    gray_ink[:, int(0.52 * gray_ink.shape[1]):] = False
    ys, xs = np.where(gray_ink)
    if len(ys) < 20:
        return None
    bb = (int(xs.min()) + x0, int(ys.min()) + y0, int(xs.max()) + x0, int(ys.max()) + y0)
    ink = np.median(sub[gray_ink.astype(bool)], axis=0).astype(int)
    return bb, ink


def _bg_color(arr, box):
    """方框底色：只取框内的深色像素的中位数（避免被数字的亮色污染）"""
    x0, y0, x1, y1 = box
    sub = arr[y0 + 3:y1 - 2, x0 + 3:x1 - 2].reshape(-1, 3)
    bright = sub.mean(axis=1)
    grayish = np.abs(sub[:, 0] - sub[:, 1]) + np.abs(sub[:, 1] - sub[:, 2]) < 30
    core = sub[(bright < 105) & grayish]
    if len(core) == 0:
        core = sub
    return np.median(core, axis=0).astype(int)


def patch(im, digit):
    arr = np.array(im.convert("RGB")).astype(int)
    box = _box_bounds(arr)
    if box is None:
        return im
    x0, y0, x1, y1 = box
    st = _digit_style(arr, box)
    bg = _bg_color(arr, box)
    cut_x = x0 + int(0.62 * (x1 - x0))       # 只清数字那一列，保住橙色 K 和小号副数字
    img = im.copy()
    region = (x0 + 1, y0 + 1, cut_x - 2, y1 - 2)
    w, h = region[2] - region[0] + 1, region[3] - region[1] + 1
    if w > 2 and h > 2:
        patch_arr = np.tile(bg.astype(np.float32), (h, w, 1))
        patch_arr += np.random.normal(0, 1.6, patch_arr.shape)
        patch_arr = np.clip(patch_arr, 0, 255).astype(np.uint8)
        mask = Image.new("L", (w, h), 255)
        md = ImageDraw.Draw(mask)
        mask = mask.filter(ImageFilter.GaussianBlur(1.4))
        base = img.crop((region[0], region[1], region[2] + 1, region[3] + 1))
        base.paste(Image.fromarray(patch_arr), (0, 0), mask)
        img.paste(base, (region[0], region[1]))
    if st is None:
        return img
    (bx0, by0, bx1, by1), ink = st
    target_h = by1 - by0
    avail_w = (cut_x - 2) - (x0 + 1)
    cx, cy = (x0 + 1 + cut_x - 2) / 2, (by0 + by1) / 2
    best, best_score = None, None
    for size in range(20, 90):
        f = font(700, size)
        l, t, r2, b2 = f.getbbox(digit, anchor="lt")
        ss = Image.new("L", (r2 - l + 4, b2 - t + 4), 0)
        ImageDraw.Draw(ss).text((-l + 2, -t + 2), digit, font=f, fill=255)
        ys, xs = np.where(np.array(ss) > 60)
        if len(ys) == 0:
            continue
        ink_h, ink_w = ys.max() - ys.min() + 1, xs.max() - xs.min() + 1
        if ink_w > avail_w:
            continue
        score = abs(ink_h - target_h)
        if best_score is None or score < best_score:
            best, best_score = (size, ink_h, ink_w), score
    if best is None:
        return img
    size = best[0]
    f = font(700, size)
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).text((cx, cy), digit, font=f, fill=255, anchor="mm")
    layer = Image.new("RGB", img.size, tuple(int(v) for v in ink))
    img.paste(layer, (0, 0), mask)
    return img
