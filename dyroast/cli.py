"""命令行入口。

  dyroast demo                         用虚构示例数据跑一遍全流程
  dyroast today                        导出今天的观看记录（每日锐评）
  dyroast titles <数据文件夹>           列出标题，给 Agent 挑话题关键词
  dyroast export --days 30             用官方 CLI 导出观看历史、喜欢、收藏
  dyroast facts --from-json 导出.json    观看记录 → facts.json
  dyroast facts --from-cli              直接调用 douyin-open-cli
  dyroast prompt facts.json            打印给 Agent 的锐评提示词
  dyroast roast facts.json --api        用 OpenAI 兼容接口生成 roast.json
  dyroast check facts.json roast.json  校验锐评有没有编数字、碰敏感话题
  dyroast card facts.json roast.json   渲染分享卡（HTML，装了 Playwright 再出 PNG）
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import analyze as an
from . import export as ex
from . import render, roast, sources
from .categorize import is_sensitive

DEMO_TOPICS = {"早睡": ["早睡", "失眠"], "搞钱": ["副业", "搞钱", "理财"], "猫": ["猫"]}
ROOT = Path(__file__).resolve().parent.parent


def _read(p: str) -> dict:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def _write(p: Path, obj: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def _card(facts: dict, r: dict, out: Path, theme: str, style: str = "share") -> None:
    out.mkdir(parents=True, exist_ok=True)
    name, fn = {"daily": ("daily", render.render_daily), "x": ("x", render.render_x)}.get(
        style, ("card", render.render_html))
    h = out / f"{name}.html"
    h.write_text(fn(facts, r, theme=theme), encoding="utf-8")
    print(f"卡片 HTML：{h}")
    png = out / f"{name}.png"
    if render.render_png(h, png):
        print(f"卡片 PNG：{png}")
    else:
        print("（没装 Playwright，跳过 PNG。pip install playwright && playwright install chromium）")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="dyroast", description="抖音锐评：本机分析观看记录，生成分享卡")
    sub = ap.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("demo", help="用示例数据跑一遍")
    d.add_argument("-o", "--out", default="out")
    d.add_argument("--theme", default="lime", choices=list(render.THEMES))

    tl = sub.add_parser("titles", help="列出带标题的观看记录（给 Agent 挑话题关键词用）")
    tl.add_argument("data", help="导出的数据文件夹")

    td = sub.add_parser("today", help="导出今天的数据（每日锐评第一步）")
    td.add_argument("-o", "--out", default=str(Path.home() / ".dyroast" / "raw"))
    td.add_argument("--count", type=int, default=50)

    e = sub.add_parser("export", help="用官方 CLI 翻页导出原始数据")
    e.add_argument("--days", type=int, default=30)
    e.add_argument("-o", "--out", default=str(Path.home() / ".dyroast" / "raw"))
    e.add_argument("--count", type=int, default=50, help="每页条数")

    f = sub.add_parser("facts", help="观看记录 → facts.json")
    src = f.add_mutually_exclusive_group(required=True)
    src.add_argument("--from-json", help="官方 CLI 导出的 JSON/JSONL 文件或文件夹")
    src.add_argument("--from-cli", action="store_true", help="直接调用 douyin-open-cli")
    f.add_argument("-o", "--out", default="out/facts.json")
    f.add_argument("--topic", action="append", default=[], metavar="名称=词1,词2",
                   help="自定义话题计数，可重复。例：--topic 早睡=早睡,失眠")

    pr = sub.add_parser("prompt", help="打印锐评提示词")
    pr.add_argument("facts")
    pr.add_argument("--tone", default="毒舌损友", choices=list(roast.TONES))

    r = sub.add_parser("roast", help="生成 roast.json")
    r.add_argument("facts")
    r.add_argument("--tone", default="毒舌损友", choices=list(roast.TONES))
    r.add_argument("--api", action="store_true", help="调用 OpenAI 兼容接口；不加则用规则模板")
    r.add_argument("-o", "--out", default="out/roast.json")

    c = sub.add_parser("check", help="校验 roast.json")
    c.add_argument("facts")
    c.add_argument("roast")

    k = sub.add_parser("card", help="渲染分享卡")
    k.add_argument("facts")
    k.add_argument("roast")
    k.add_argument("-o", "--out", default="out")
    k.add_argument("--theme", default="lime", choices=list(render.THEMES))
    k.add_argument("--style", default="share", choices=["share", "daily", "x", "all"],
                   help="share 竖版分享卡 / daily 每日日报 / x 推特 4:5 / all 全部")

    a = ap.parse_args(argv)

    if a.cmd == "demo":
        out = Path(a.out)
        videos = sources.load_json(ROOT / "fixtures" / "sample_day")
        facts = an.analyze(videos, custom_topics=DEMO_TOPICS)
        _write(out / "facts.json", facts)
        r_ = roast.template_roast(facts)
        _write(out / "roast.json", r_)
        print(f"示例数据（虚构）{facts['meta']['total']} 条观看记录")
        for line in r_["lines"]:
            print("  ·", line)
        for st in ("share", "daily", "x"):
            _card(facts, r_, out, a.theme, st)
        return 0

    if a.cmd == "titles":
        videos = [v for v in sources.load_json(a.data) if v.kind == "watch" and v.title]
        for v in sorted(videos, key=lambda v: v.watched_at or 0):
            if is_sensitive(v.text):
                continue
            clock = v.watched_at.astimezone(sources.CN_TZ).strftime("%H:%M") if v.watched_at else "--:--"
            print(f"{clock} | {v.title[:40].replace(chr(10), ' ')}")
        return 0

    if a.cmd == "today":
        batch = ex.export(Path(a.out).expanduser(), days=1, count=a.count)
        print(f"\n下一步：dyroast titles {batch}  → 挑话题关键词")
        print(f"再运行：dyroast facts --from-json {batch} -o {batch}/facts.json --topic 名称=词1,词2")
        return 0

    if a.cmd == "export":
        ex.export(Path(a.out).expanduser(), days=a.days, count=a.count)
        return 0

    if a.cmd == "facts":
        videos = sources.load_cli() if a.from_cli else sources.load_json(a.from_json)
        if not videos:
            print("没有读到任何观看记录。检查导出文件的格式，或在 sources.FIELD_CANDIDATES 里补字段名。", file=sys.stderr)
            return 1
        topics = {}
        for spec in a.topic:
            name, _, kws = spec.partition("=")
            if name and kws:
                topics[name.strip()] = [k.strip() for k in kws.split(",") if k.strip()]
        facts = an.analyze(videos, custom_topics=topics)
        _write(Path(a.out), facts)
        av = facts["meta"]["available"]
        print(f"观看记录 {facts['meta']['total']} 条（其中带标题 {facts['meta']['available']['titled']} 条） → {a.out}")
        print(f"可用数据：时间戳 {'有' if av['timestamps'] else '无'} · 作者 {'有' if av['authors'] else '无'} · 文稿 {'有' if av['transcripts'] else '无'}")
        return 0

    if a.cmd == "prompt":
        print(roast.build_prompt(_read(a.facts), a.tone))
        return 0

    if a.cmd == "roast":
        facts = _read(a.facts)
        if a.api:
            r_ = roast.parse(roast.call_api(roast.build_prompt(facts, a.tone)))
            problems = roast.validate(r_, facts)
            if problems:
                print("模型输出没通过校验，改用规则模板：\n  " + "\n  ".join(problems), file=sys.stderr)
                r_ = roast.template_roast(facts)
        else:
            r_ = roast.template_roast(facts)
        _write(Path(a.out), r_)
        print(f"→ {a.out}")
        return 0

    if a.cmd == "check":
        problems = roast.validate(_read(a.roast), _read(a.facts))
        if problems:
            print("没通过：\n  " + "\n  ".join(problems))
            return 1
        print("通过")
        return 0

    if a.cmd == "card":
        for st in (["share", "daily", "x"] if a.style == "all" else [a.style]):
            _card(_read(a.facts), _read(a.roast), Path(a.out), a.theme, st)
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
