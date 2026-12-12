# 第三方组件声明

本仓库包含或依赖以下第三方作品。按各自许可证要求，版权声明与许可全文保留如下。

## 1. kards-decks-collection-scraper（卡图采集）

- 来源：https://github.com/Tuning-Luna/kards-decks-collection-scraper
- 取用版本：master（下载于 2026-12-13，见 `tools/cardscraper/`）
- 许可证：MIT
- 本项目使用方式：**原样**拷贝 `src/` 与 `main.py` 到 `tools/cardscraper/`，未修改源码；
  通过 `kardsgen/scrape_gui.py` 在其外部覆盖 `NATION_IDS` / `KOSTS` / `PROXIES` / 输出目录等模块级常量来驱动它。
- 依赖版本：`curl_cffi>=0.15`（上游要求 0.15.0，实测 0.17.x 亦可用）、`Pillow>=12`

---

MIT License

Copyright (c) 2026 Tuning-Luna

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## 2. KARDS 卡牌数据与卡图（非开源）

- 卡面文字数据 `data/orders.json` 取自 KARDS 官方公开卡片 API（`1939.kardsdecker.com`）。
- 卡图美术版权归 **1939 Games** 所有，本仓库**不包含**任何卡图。
- 本项目仅供个人学习与 DIY 使用，不得用于商业用途。

## 3. 本项目直接依赖的第三方库

| 库 | 用途 | 许可证 |
|---|---|---|
| Pillow | 图片读写与卡面重绘 | MIT-CMU |
| numpy | 数值处理 | BSD-3-Clause |
| jieba | 中文断词 | MIT |
| curl_cffi | 卡图采集（浏览器指纹） | MIT |
