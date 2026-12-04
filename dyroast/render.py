"""把 facts + roast 渲染成分享卡（毒舌海报版式）。

输出一个不依赖网络的单文件 HTML；装了 Playwright 时再截成 1080×1920 的 PNG。
"""
from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any

FONT_SANS = "'PingFang SC','Hiragino Sans GB','Microsoft YaHei','Noto Sans CJK SC','Noto Sans SC','Source Han Sans SC',sans-serif"
FONT_MONO = "'JetBrains Mono','SF Mono',Menlo,Consolas,monospace"
THEMES = {
    "lime": {"bg": "#111214", "fg": "#F2F0EA", "muted": "#A8A59D", "line": "#34353A", "accent": "#C8F04A"},
    "coral": {"bg": "#111214", "fg": "#F2F0EA", "muted": "#A8A59D", "line": "#34353A", "accent": "#FF6B4A"},
}


def _span(m: dict[str, Any]) -> tuple[str, str]:
    """返回（时间段文字, 日期文字）。一天之内的显示具体钟点，跨午夜标"次日"。"""
    if m.get("start_clock") and (m.get("span_hours") or 99) <= 24:
        end = ("次日 " if m.get("crosses_midnight") else "") + m["end_clock"]
        return f"{m['start_clock']}–{end}", str(m.get("start") or "")
    return f"{m['days']} 天", f"{m.get('start') or ''} — {m.get('end') or ''}"


def _mini_chart(facts: dict[str, Any], t: dict[str, str], height: int = 96) -> str:
    """小号逐小时柱状图，样式全部内联，任何卡片都能直接嵌。"""
    hourly = facts.get("hourly") or []
    if len(hourly) < 2:
        return ""
    peak = max(h["count"] for h in hourly) or 1
    bars = "".join(
        f'<div style="flex:1;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;gap:5px">'
        f'<i style="display:block;width:100%;border-radius:2px 2px 0 0;height:{max(2, round(height * h["count"] / peak))}px;'
        f'background:{t["accent"] if h["count"] == peak else "#4A4C52"}"></i>'
        f'<span style="font-family:{FONT_MONO};font-size:10px;color:{t["muted"]}">{h["hour"]}</span></div>'
        for h in hourly
    )
    return (f'<div style="display:flex;flex-direction:column;gap:10px">'
            f'<span style="font-family:{FONT_MONO};font-size:11px;color:{t["muted"]}">每小时刷了多少 · 最高 {peak} 条</span>'
            f'<div style="display:flex;align-items:flex-end;gap:4px">{bars}</div></div>')


def _hl(text: str, accent: str) -> str:
    """数字高亮。"""
    safe = html.escape(text)
    return re.sub(r"(\d[\d,.:%]*)", rf'<b style="color:{accent}">\1</b>', safe)


def render_html(facts: dict[str, Any], roast: dict[str, Any], theme: str = "lime",
                project_name: str = "抖音锐评", footer_url: str = "") -> str:
    t = THEMES.get(theme, THEMES["lime"])
    m = facts["meta"]
    items = "".join(
        f'<li><span class="n">{i:02d}</span><span>{_hl(line, t["accent"])}</span></li>'
        for i, line in enumerate(roast["lines"], 1)
    )
    headline = html.escape(roast.get("headline", "我被 AI 骂醒了。"))
    span, dates = _span(m)
    persona = roast.get("persona") or facts.get("persona", "")
    verdict = html.escape(roast.get("verdict", ""))
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=540">
<title>{html.escape(project_name)} · {headline}</title>
<style>
*{{box-sizing:border-box}}
html,body{{margin:0;background:{t['bg']}}}
.card{{width:540px;height:960px;background:{t['bg']};color:{t['fg']};padding:44px 40px 36px;display:flex;flex-direction:column;gap:26px;font-family:{FONT_SANS}}}
.top{{display:flex;justify-content:space-between;font-family:{FONT_MONO};font-size:12px;color:{t['muted']}}}
h1{{margin:0;font-size:44px;line-height:1.15;font-weight:900}}
.big{{display:flex;align-items:baseline;gap:12px}}
.big .num{{font-family:{FONT_MONO};font-size:88px;font-weight:700;line-height:1;color:{t['accent']};letter-spacing:-3px}}
.big .unit{{font-size:16px;color:#C9C6BE}}
ol{{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:18px}}
li{{display:flex;gap:14px;font-size:18px;line-height:1.55;font-weight:700}}
li .n{{font-family:{FONT_MONO};font-size:14px;color:{t['accent']};padding-top:3px}}
.stamp{{border:2px solid {t['accent']};padding:14px 18px;display:flex;flex-direction:column;gap:4px;align-self:flex-start;transform:rotate(-2deg)}}
.stamp small{{font-family:{FONT_MONO};font-size:11px;color:{t['muted']}}}
.stamp b{{font-size:24px;font-weight:900;color:{t['accent']}}}
.grow{{flex-grow:1}}
.foot{{border-top:1px solid {t['line']};padding-top:16px;display:flex;flex-direction:column;gap:4px}}
.foot b{{font-size:16px}}
.foot small{{font-family:{FONT_MONO};font-size:11px;color:{t['muted']}}}
</style></head>
<body><div class="card" id="card">
<div class="top"><span>{html.escape(project_name)} / ROAST</span><span>{html.escape(dates)}</span></div>
<h1>{headline}</h1>
<div class="big"><span class="num">{m['total']:,}</span><span class="unit">条视频<br>{html.escape(span)}</span></div>
<ol>{items}</ol>
<div class="stamp"><small>最终鉴定 · {html.escape(persona)}</small><b>{verdict}</b></div>
<div class="grow"></div>
{_mini_chart(facts, t, 110)}
<div class="foot"><b>你敢让 AI 看你的抖音吗？</b><small>本机生成 · 观看记录不上传{(' · ' + html.escape(footer_url)) if footer_url else ''}</small></div>
</div></body></html>"""


def render_png(html_path: Path, png_path: Path) -> bool:
    """用 Playwright 截图；没装就返回 False。"""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 540, "height": 960}, device_scale_factor=2)  # 日报会更高，截的是 #card 元素
        page.goto(html_path.resolve().as_uri())
        page.locator("#card").screenshot(path=str(png_path))
        browser.close()
    return True


def render_daily(facts: dict[str, Any], roast: dict[str, Any], theme: str = "lime",
                 project_name: str = "抖音锐评", footer_url: str = "") -> str:
    """每日日报：逐小时柱状图 + 节奏 + 今日兔子洞 + 锐评。高度随内容变化。"""
    t = THEMES.get(theme, THEMES["lime"])
    m = facts["meta"]
    pace = facts.get("pace") or {}
    eng = facts.get("engagement") or {}
    hourly = facts.get("hourly") or []
    peak = max((h["count"] for h in hourly), default=0) or 1

    bars = "".join(
        f'<div class="bar"><span class="v">{h["count"] or ""}</span>'
        f'<i style="height:{max(2, round(120 * h["count"] / peak))}px;background:{t["accent"] if h["count"] == peak else "#5A5C62"}"></i>'
        f'<span class="h">{h["hour"]}</span></div>'
        for h in hourly
    )

    stats = []
    if pace:
        stats.append((f'{pace["median_gap_seconds"]}<small>秒</small>', "每条视频通常只看"))
        stats.append((f'{pace["under_10s_pct"]:g}<small>%</small>', "不到 10 秒就划走"))
        ls = pace["longest_session"]
        stats.append((f'{ls["videos"]}<small>条</small>', f'最长连刷 {ls["from"]}–{ls["to"]}'))
    if eng.get("likes_in_period") is not None:
        stats.append((f'{eng["likes_in_period"]}<small>个</small>', "今天点的赞"))
    stat_html = "".join(f'<div class="stat"><b>{v}</b><span>{html.escape(k)}</span></div>' for v, k in stats[:4])

    holes = "".join(
        f'<li><span class="tn">{html.escape(tp["name"])}</span>'
        f'<span class="tc">{tp["count"]} 条</span>'
        f'<span class="tw">{tp["densest_20min"]["from"]}–{tp["densest_20min"]["to"]} 连刷 {tp["densest_20min"]["videos"]} 条</span></li>'
        for tp in (facts.get("topics") or [])[:5]
    )
    lines = "".join(
        f'<li><span class="n">{i:02d}</span><span>{_hl(line, t["accent"])}</span></li>'
        for i, line in enumerate(roast["lines"], 1)
    )
    span, dates = _span(m)
    persona = roast.get("persona") or facts.get("persona", "")
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=540">
<title>{html.escape(project_name)} · 每日锐评</title>
<style>
*{{box-sizing:border-box}}
html,body{{margin:0;background:{t['bg']}}}
.card{{width:540px;background:{t['bg']};color:{t['fg']};padding:44px 40px 36px;display:flex;flex-direction:column;gap:30px;font-family:{FONT_SANS}}}
.top{{display:flex;justify-content:space-between;font-family:{FONT_MONO};font-size:12px;color:{t['muted']}}}
.hero{{display:flex;flex-direction:column;gap:10px}}
.hero small{{font-size:14px;color:{t['muted']}}}
.hero h1{{margin:0;font-size:34px;line-height:1.2;font-weight:900}}
.big{{display:flex;align-items:baseline;gap:12px}}
.big .num{{font-family:{FONT_MONO};font-size:80px;font-weight:700;line-height:1;color:{t['accent']};letter-spacing:-3px}}
.big .unit{{font-size:15px;color:#C9C6BE}}
.sec{{display:flex;flex-direction:column;gap:14px}}
.sec h2{{margin:0;font-family:{FONT_MONO};font-size:12px;font-weight:400;color:{t['muted']};letter-spacing:1px}}
.chart{{display:flex;align-items:flex-end;gap:6px;height:170px;border-bottom:1px solid {t['line']};margin-bottom:24px}}
.bar{{flex:1;display:flex;flex-direction:column;align-items:center;gap:6px;justify-content:flex-end}}
.bar i{{display:block;width:100%;border-radius:3px 3px 0 0}}
.bar .v{{font-family:{FONT_MONO};font-size:11px;color:#C9C6BE}}
.bar .h{{font-family:{FONT_MONO};font-size:11px;color:{t['muted']};margin-bottom:-22px}}
.stats{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-top:10px}}
.stat{{border:1px solid {t['line']};padding:14px 16px;display:flex;flex-direction:column;gap:4px}}
.stat b{{font-family:{FONT_MONO};font-size:30px;color:{t['accent']};line-height:1.1}}
.stat b small{{font-size:14px;margin-left:2px;color:#C9C6BE}}
.stat span{{font-size:13px;color:#C9C6BE}}
ul.holes{{list-style:none;margin:0;padding:0;display:flex;flex-direction:column}}
ul.holes li{{display:grid;grid-template-columns:1fr auto;gap:2px 12px;padding:12px 0;border-bottom:1px solid {t['line']}}}
.tn{{font-size:17px;font-weight:700}}
.tc{{font-family:{FONT_MONO};font-size:16px;color:{t['accent']};text-align:right}}
.tw{{grid-column:1/3;font-family:{FONT_MONO};font-size:12px;color:{t['muted']}}}
ol{{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:16px}}
ol li{{display:flex;gap:14px;font-size:17px;line-height:1.6;font-weight:700}}
ol li .n{{font-family:{FONT_MONO};font-size:13px;color:{t['accent']};padding-top:3px}}
.stamp{{border:2px solid {t['accent']};padding:14px 18px;display:flex;flex-direction:column;gap:4px;align-self:flex-start;transform:rotate(-2deg)}}
.stamp small{{font-family:{FONT_MONO};font-size:11px;color:{t['muted']}}}
.stamp b{{font-size:24px;font-weight:900;color:{t['accent']}}}
.foot{{border-top:1px solid {t['line']};padding-top:16px;display:flex;flex-direction:column;gap:4px}}
.foot b{{font-size:15px}}
.foot small{{font-family:{FONT_MONO};font-size:11px;color:{t['muted']}}}
</style></head>
<body><div class="card" id="card">
<div class="top"><span>{html.escape(project_name)} / 每日锐评</span><span>{html.escape(dates)}</span></div>
<div class="hero"><small>今日人格</small><h1>{html.escape(persona)}</h1></div>
<div class="big"><span class="num">{m['total']:,}</span><span class="unit">条视频<br>{html.escape(span)}</span></div>
<div class="sec"><h2>每小时刷了多少</h2><div class="chart">{bars}</div></div>
<div class="sec"><h2>刷视频的节奏</h2><div class="stats">{stat_html}</div></div>
{f'<div class="sec"><h2>今日兔子洞</h2><ul class="holes">{holes}</ul></div>' if holes else ''}
<div class="sec"><h2>AI 锐评</h2><ol>{lines}</ol></div>
<div class="stamp"><small>最终鉴定</small><b>{html.escape(roast.get('verdict', ''))}</b></div>
<div class="foot"><b>你敢让 AI 看你的抖音吗？</b><small>本机生成 · 观看记录不上传{(' · ' + html.escape(footer_url)) if footer_url else ''}</small></div>
</div></body></html>"""


def render_x(facts: dict[str, Any], roast: dict[str, Any], theme: str = "lime",
             project_name: str = "抖音锐评", footer_url: str = "") -> str:
    """X（推特）时间线用的 4:5 卡片：540×675，截图后 1080×1350，不会被裁掉锐评。"""
    t = THEMES.get(theme, THEMES["lime"])
    m = facts["meta"]
    span, dates = _span(m)
    items = "".join(
        f'<li><span class="n">{i:02d}</span><span>{_hl(line, t["accent"])}</span></li>'
        for i, line in enumerate(roast["lines"], 1)
    )
    persona = roast.get("persona") or facts.get("persona", "")
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=540">
<title>{html.escape(project_name)} · X</title>
<style>
*{{box-sizing:border-box}}
html,body{{margin:0;background:{t['bg']}}}
.card{{width:540px;height:675px;background:{t['bg']};color:{t['fg']};padding:34px 36px 28px;display:flex;flex-direction:column;gap:20px;font-family:{FONT_SANS}}}
.top{{display:flex;justify-content:space-between;font-family:{FONT_MONO};font-size:12px;color:{t['muted']}}}
.row{{display:flex;justify-content:space-between;align-items:flex-end;gap:16px}}
.big{{display:flex;align-items:baseline;gap:10px}}
.big .num{{font-family:{FONT_MONO};font-size:68px;font-weight:700;line-height:1;color:{t['accent']};letter-spacing:-2px}}
.big .unit{{font-size:14px;color:#C9C6BE}}
.stamp{{border:2px solid {t['accent']};padding:10px 14px;display:flex;flex-direction:column;gap:2px;transform:rotate(-2deg);max-width:220px}}
.stamp small{{font-family:{FONT_MONO};font-size:10px;color:{t['muted']}}}
.stamp b{{font-size:19px;font-weight:900;color:{t['accent']};line-height:1.25}}
ol{{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:14px}}
li{{display:flex;gap:12px;font-size:19px;line-height:1.55;font-weight:700}}
li .n{{font-family:{FONT_MONO};font-size:13px;color:{t['accent']};padding-top:5px}}
.grow{{flex-grow:1}}
.foot{{border-top:1px solid {t['line']};padding-top:12px;display:flex;justify-content:space-between;align-items:baseline;gap:12px}}
.foot b{{font-size:14px}}
.foot small{{font-family:{FONT_MONO};font-size:11px;color:{t['muted']}}}
</style></head>
<body><div class="card" id="card">
<div class="top"><span>{html.escape(project_name)} · {html.escape(persona)}</span><span>{html.escape(dates)}</span></div>
<div class="row">
<div class="big"><span class="num">{m['total']:,}</span><span class="unit">条视频<br>{html.escape(span)}</span></div>
<div class="stamp"><small>最终鉴定</small><b>{html.escape(roast.get('verdict', ''))}</b></div>
</div>
<ol>{items}</ol>
<div class="grow"></div>
{_mini_chart(facts, t, 92)}
<div class="foot"><b>你敢让 AI 看你的抖音吗？</b><small>本机生成 · 记录不上传{(' · ' + html.escape(footer_url)) if footer_url else ''}</small></div>
</div></body></html>"""
