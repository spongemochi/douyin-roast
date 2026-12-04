"""锐评：提示词、校验，以及可选的模型 API 调用。

默认路径：本项目作为 Skill 跑在用户的 Agent 里，Agent 自己就是模型，
它读 `dyroast prompt` 打出的提示词，写出 roast.json。不需要任何 API key。
没有 Agent 时，可以用 `dyroast roast --api` 调任何 OpenAI 兼容接口。
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
from typing import Any

from .categorize import SENSITIVE_KEYWORDS

TONES = {
    "毒舌损友": "像最懂你的损友：话很狠，但立场站在用户这边。好笑优先，不羞辱。",
    "阴阳怪气": "夸张的假夸奖，反话正说，但不刻薄、不人身攻击。",
    "发疯文学": "情绪拉满，短句、叠字、感叹号，但每句仍然要有真实数字。",
    "温柔吐槽": "温柔地点破，最后一句给一个轻松、可执行的小建议。",
}

RULES = """\
写作规则（必须全部遵守）：
1. 只能使用下面 facts 里出现的数字和事实，不许编造、不许估算、不许推测用户的身份或经历。
2. lines 写 3 句，每句必须包含一个 facts 里的具体数字或时间，并且有一个反转或反差。
   好例子："你看了 194 个健身视频，一半是凌晨 1:14 之后看的。肌肉没长，黑眼圈长了。"
3. 每句不超过 40 个汉字。不加表情符号，不加话题标签。
4. 不碰外貌、身材、体重、疾病、心理健康、感情经历、家庭、收入、性取向、地域、宗教、政治。
5. 不点名任何博主，不引用任何具体视频标题。可以说"同一个博主""同一句话"。
6. verdict 是 4 到 10 个字的最终鉴定，像一个称号，例如"算法最乖的孩子"。
7. headline 是 4 到 10 个字的大标题，例如"我被 AI 骂醒了。"
8. persona 是 4 到 12 个字的今日人格，例如"算命·军迷·干饭三修"。
最好笑的素材通常在 pace（划走速度、最长连刷）和 topics（20 分钟内连刷同一话题）里，优先用它们。
只输出一个 JSON 对象，不要输出其他文字：
{"headline": "...", "lines": ["...", "...", "..."], "verdict": "...", "persona": "...", "tone": "<语气名>"}
"""


def build_prompt(facts: dict[str, Any], tone: str = "毒舌损友") -> str:
    style = TONES.get(tone, TONES["毒舌损友"])
    slim = {k: v for k, v in facts.items() if k != "meta"}
    slim["总数"] = facts["meta"]["total"]
    slim["天数"] = facts["meta"]["days"]
    slim["可用数据"] = facts["meta"]["available"]
    return (
        f"你要根据一个人最近 {facts['meta']['days']} 天的抖音观看统计，写一段让人想转发的锐评。\n"
        f"语气：{tone}——{style}\n\n{RULES}\nfacts：\n"
        + json.dumps(slim, ensure_ascii=False, indent=1)
    )


def parse(text: str) -> dict[str, Any]:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("模型输出里没有 JSON")
    return json.loads(m.group(0))


def validate(roast: dict[str, Any], facts: dict[str, Any]) -> list[str]:
    """返回问题列表；空列表表示通过。数字核对是粗检：句子里的数字必须在 facts 里出现过。"""
    problems: list[str] = []
    lines = roast.get("lines") or []
    if not 2 <= len(lines) <= 4:
        problems.append(f"lines 应为 3 句，现在是 {len(lines)} 句")
    known = set(re.findall(r"\d+(?:[.:]\d+)?", json.dumps(facts, ensure_ascii=False)))
    for i, line in enumerate(lines, 1):
        if len(line) > 48:
            problems.append(f"第 {i} 句太长（{len(line)} 字）")
        nums = re.findall(r"\d+(?:[.:]\d+)?", line.replace(",", ""))
        if not nums:
            problems.append(f"第 {i} 句没有具体数字")
        for n in nums:
            if n not in known:
                problems.append(f"第 {i} 句的数字 {n} 不在统计结果里，可能是编的")
    blob = json.dumps(roast, ensure_ascii=False)
    for kw in SENSITIVE_KEYWORDS:
        if kw in blob:
            problems.append(f"出现敏感词：{kw}")
    for key, lo, hi in (("verdict", 2, 12), ("headline", 2, 14), ("persona", 0, 14)):
        v = roast.get(key) or ""
        if not lo <= len(v) <= hi:
            problems.append(f"{key} 长度应在 {lo}–{hi} 字")
    return problems


def call_api(prompt: str) -> str:
    """调用 OpenAI 兼容的 chat/completions 接口。"""
    base = os.environ.get("DYROAST_API_BASE", "https://api.openai.com/v1").rstrip("/")
    key = os.environ.get("DYROAST_API_KEY")
    model = os.environ.get("DYROAST_MODEL")
    if not key or not model:
        raise RuntimeError("请设置 DYROAST_API_KEY 和 DYROAST_MODEL（可选 DYROAST_API_BASE）")
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.9,
    }).encode()
    req = urllib.request.Request(
        f"{base}/chat/completions", data=body,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)["choices"][0]["message"]["content"]


def template_roast(facts: dict[str, Any]) -> dict[str, Any]:
    """不用模型的保底锐评：按规则拼句子。用于离线演示，也用于模型失败时兜底。"""
    lines: list[str] = []
    pace = facts.get("pace") or {}
    if pace:
        lines.append(f"一条视频你通常只给 {pace['median_gap_seconds']} 秒，比等红灯还没耐心。")
    topics = [tp for tp in facts.get("topics", []) if tp["densest_20min"]["videos"] >= 5]
    if topics:
        tp = max(topics, key=lambda x: x["densest_20min"]["videos"])
        d = tp["densest_20min"]
        lines.append(f"{d['from']} 到 {d['to']}，连刷 {d['videos']} 条「{tp['name']}」视频。刷完了，问题还在。")
    eng = facts.get("engagement") or {}
    if eng.get("likes_in_period") == 0:
        lines.append(f"{facts['meta']['total']} 条看完，一个赞都没点。博主们辛苦了。")
    if len(lines) < 3 and pace:
        ls = pace["longest_session"]
        lines.append(f"{ls['from']} 到 {ls['to']} 一口气刷了 {ls['videos']} 条，中间没抬过头。")
    if len(lines) < 3 and facts.get("top_authors"):
        lines.append(f"同一个博主你刷了 {facts['top_authors'][0]['count']} 条，你们比亲戚还熟。")
    return {"headline": "我被 AI 骂醒了。", "lines": lines[:3], "verdict": "算法最乖的孩子", "tone": "毒舌损友"}
