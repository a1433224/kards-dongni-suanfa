# kards——东尼算法

把 **KARDS 官方指令卡**按「卡名拆前后缀 + 描述拆前后半句」的方式打散，再自由重组，
直接输出排版、字体、字重都和官方一致的成品卡图。

灵感来自杀戮尖塔 2 的「东尼算法」（AutoAnthony）——同样是把卡拆成可复用的组件再拼装，
这里换成了**纯工程方法**：不训练模型，靠卡名断词 + 半句模板 + 语义合法性闸门。

> ⚠️ 本项目只包含**代码**和**官方卡面文字数据**（`data/orders.json`，取自公开 API）。
> 卡图美术版权归 **1939 Games**，不在仓库内，需要自己准备。

---

## 效果预览

![示例卡](docs/screenshots/示例卡_4k.jpg)

三张一组看：`docs/screenshots/` 里有 0 费 / 4 费 / 9 费示例卡，以及一次性生成的全卡总览。
发版说明见 [`docs/RELEASE_v1.0.0.md`](docs/RELEASE_v1.0.0.md)（含「第一次用必须先准备素材」的提醒）。

## 它做什么

```
原始指令卡                    拆                         拼
──────────────────────────────────────────────────────────────
「护航攻击」               头 护航 / 尾 攻击          护航 + 突袭 → 护航突袭
「对 1 个目标造成 0-2 点伤害。」  前半 / 后半句               前半A + 后半B
```

- 卡名：词典 + jieba 断成「头 | 尾」，配好之后 `头A + 尾B` 组成新卡名
- 描述：在第一个「。」（或「，」）处切成前后半句，`前半A + 后半B` 组成新描述
- 底图：从同阵营素材里挑同费用档的卡图，**沿用它的美术和费用**，只重画标题与描述文字

## 快速开始

```bash
pip install -r requirements.txt

# 看看有哪些阵营、各多少张指令卡
python kardsgen/cli.py --list

# 所有阵营各生成一版（随机配对）
python kardsgen/cli.py --mode same --rand

# 只跑指定阵营，固定种子（可复现）
python kardsgen/cli.py --mode same --factions Italy Germany --seed 1234
```

Windows 下可以直接双击 **`启动.bat`** 打开图形界面（勾国家 → 点「开始生成」）。

没装 Python、或依赖不齐？双击 **`安装环境.exe`**（或 `python kardsgen/setup_deps.py`）：
它会自动建 `.venv`、按你选的 pip 镜像装好 `requirements.txt` 里的包，最后验证四个依赖能否 import；
本机没有 3.10+ 的 Python 时，会给出「winget 安装」和「官网下载页」两个入口。
装完后 `启动.bat` 会自动改用 `.venv` 里的解释器。

## 采集官方卡图（可选）

仓库不带卡图。想补素材可以双击 **`卡图采集.exe`**（Windows），或源码运行：

```bash
python kardsgen/scrape_gui.py
```

- 选阵营 / 选费用 / 填代理 → 「开始采集」，图会落到你选的目录（默认 `<exe 同级>/采集卡图`）
- 默认代理 `http://127.0.0.1:7897`（Clash Verge 的混合端口），留空则直连
- 每个「阵营×费用」组合之间有 30–90 秒随机间隔，全量约 1–2 小时；`progress.json` 支持断点续传
- 采到的图是 `<中文卡名>_<cardId>.png`，直接丢进 `官方原卡/<国家>/<费用>k/` 就能被生成器识别
- 采图模块来自 [kards-decks-collection-scraper](https://github.com/Tuning-Luna/kards-decks-collection-scraper)（MIT），详见 `THIRD_PARTY_NOTICES.md`

## 素材准备

仓库不含卡图。把卡图按下面结构放在仓库根目录的 `官方原卡/` 下：

```
官方原卡/
  意大利/
    0k/  护航攻击_convoy_attack.png
    1k/  我们的海_mare_nostrum.png
    7k/  8 费、9 费、10 费的卡都放这里 ← 7k = 「7 费及以上」
  德国/
    2k/  ...
```

- 文件名规则：`卡名_英文名.png`（英文部分随便写，只要以 `卡名_` 开头）
- 费用档就是文件夹名；`7k` 表示 7 费及以上
- 素材目录也可以用环境变量 `KARDS_MATERIALS` 指定到别处

## 输出

```
out/
  same/
    Italy/
      v1/  0k_护航突袭.png  _contact_sheet.png  ...
      v2/  ← 再生成一次自动开新版本目录，旧版不会被覆盖
  _detail/
    Italy_v1.txt           每张卡的配对明细（头 ← 尾）
    Italy_v1.json          完整数据
    same_manifest.json     本次运行汇总
```

配对明细长这样：

```
0K 护航突袭 <- 护航攻击(头) + 单刀突袭(尾) | 对 1 个目标造成 0-2 点伤害。改为造成 4 点伤害。
2K 红海蛮力 <- 红海(头) + 蛮力(尾) | ...   // 没有合法的后半句可配，整张保留
```

## 生成规则

1. **只在同一阵营内换**：意大利的头只能配意大利的尾巴，底图也只取意大利的
2. **头尾自由配对**：不要求两张卡互换，A 的头配 C 的尾也行
3. **一个尾最多复用 2 次**，尽量让组合分散
4. **语义闸门**：拼出来的描述必须过一遍检查，否则退回「整张保留原描述」
   - 尾句必须有动词（抽 / 消灭 / 造成 / 获得 …）
   - 尾句里的「其」「该单位」要求前句真有对应目标
   - 「若其被消灭」「若友军为空」这类依赖前句的尾句，要求前句真有那个动作
   - 接缝不叠字（`军` + `军团精神` → 军军团精神 ✗）
   - `X，且：“……”` 这类卡在「且」处切开，引号内那段作为尾，保证效果落在同一个目标上

## 已知问题

- **费用不重算**：费用直接沿用底图（官方卡的费用），所以会出现「0 费打 6 点伤害」这种失衡卡
- **美术沿用官方**：成品卡的美术、底部费用小方块都来自原始卡，属于二创拼贴
- 中文断词偶有偏差，个别卡名会有点怪（可以在 `engine/names.py` 的 `OVERRIDE` 里手工指定）

## 目录

```
kardsgen/        图形界面 + 命令行入口
  scrape_gui.py    卡图采集窗口（打包成 卡图采集.exe）
engine/          核心引擎
  splice.py        卡库、卡名拆半、描述拼接
  italy.py         主流程（拆 → 配 → 渲染 → 出图）
  render3.py       卡面重绘（标题/描述排版，字距、字重、阴影）
  names.py         卡名断词（jieba + 词典 + 手工覆盖）
  compat.py        拼接合法性检查
  badge.py         费用徽章重画工具（当前流程未使用）
  ingest.py        把「新素材/」里临时丢的卡图并进流程
data/orders.json 官方指令卡数据（卡名 / 描述 / 阵营 / 费用）
tools/cardscraper/ 卡图采集模块（第三方，MIT，原样收录）
```

## 依赖与致谢

| 依赖 | 用途 | 许可证 |
|---|---|---|
| Pillow | 卡面重绘 | MIT-CMU |
| numpy | 数值处理 | BSD-3-Clause |
| jieba | 中文断词 | MIT |
| curl_cffi | 卡图采集 | MIT |

- 卡图采集：原样收录并调用了 [kards-decks-collection-scraper](https://github.com/Tuning-Luna/kards-decks-collection-scraper)
  （MIT License, Copyright (c) 2026 Tuning-Luna），完整声明见 [`THIRD_PARTY_NOTICES.md`](./THIRD_PARTY_NOTICES.md)。
- 组件化拼装的思路致敬杀戮尖塔 2 的 AutoAnthony 模组。
- 卡牌数据与卡图版权归 1939 Games / KARDS 所有，本项目不含卡图，仅个人学习与非商业 DIY 使用。

## 免责声明

非官方项目，与 1939 Games 无关。卡面文字数据来自公开卡片 API，卡图版权归原作所有，
仅供个人学习与 DIY 使用，请勿用于商业用途。
