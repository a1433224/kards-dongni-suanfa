# -*- coding: utf-8 -*-
r"""cli.py -- KARDS 指令卡 DIY 生成器

  python kardsgen\cli.py --list
  python kardsgen\cli.py --mode same                      # 所有国家各出各的
  python kardsgen\cli.py --mode same --factions Italy Germany
  python kardsgen\cli.py --mode same --rand               # 每国随机配
  python kardsgen\cli.py --mode cross                     # 预留：跨国籍（未实现）
"""
import os, sys, json, argparse, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
(sys.stdout is not None) and sys.stdout.reconfigure(encoding="utf-8")
import engine

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser(description="KARDS 指令卡 DIY 生成器")
    ap.add_argument("--mode", choices=["same", "cross"], default="same",
                    help="same=同国籍拆拼；cross=跨国籍（未实现）")
    ap.add_argument("--factions", nargs="*", default=None, help="阵营英文名，如 Italy Germany")
    ap.add_argument("--out", default=os.path.join(ROOT, "out", "same"))
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--rand", action="store_true")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    av = engine.available_factions()
    if args.list or not av:
        print("可用国家（指令卡数量）：")
        for f, (cn, n) in av.items():
            print(f"  {f:<8} {cn:<6} {n:>3} 张")
        return

    if args.mode == "cross":
        print("跨国籍模式还没做——先把同国籍跑顺。")
        return

    targets = args.factions or [f for f, (_, n) in av.items() if n >= 2]
    bad = [f for f in targets if f not in av]
    if bad:
        print("未知阵营：", ", ".join(bad))
        return

    print(f"同国籍模式：{len(targets)} 个国家 → {args.out}")
    res = []
    for f in targets:
        r = engine.run_same_faction(f, os.path.join(args.out, f), seed=args.seed, rand=args.rand)
        res.append(r)
        print(f"  {f:<8} {r['count']:>3} 张  整张保留 {len(r['kept']):>2}  → {r['out']}" if r["ok"]
              else f"  {f:<8} 失败：{r['err']}")

    ok = [r for r in res if r["ok"]]
    total = sum(r["count"] for r in ok)
    man = {"时间": datetime.datetime.now().isoformat(timespec="seconds"), "模式": "same",
           "国家": [r["faction"] for r in ok], "总数": total, "明细": ok}
    path = os.path.join(ROOT, "out", "_detail", "same_manifest.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(man, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"共 {total} 张，清单：{path}")


if __name__ == "__main__":
    main()
