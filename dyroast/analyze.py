"""把观看记录算成一份 facts（事实清单），锐评只能用这里面的数字。"""
from __future__ import annotations

import re
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Any

from .categorize import ASPIRATIONAL, OTHER, categorize, is_sensitive
from .sources import CN_TZ, Video

NIGHT_HOURS = range(0, 4)  # 00:00–03:59 算深夜
SHORT = {
    "理财搞钱": "搞钱", "健身": "健身", "早睡自律": "早睡", "学习提升": "学习", "做饭美食": "做饭",
    "猫猫狗狗": "看猫", "搞笑": "看段子", "情感语录": "听语录", "游戏": "看游戏",
    "数码": "看开箱", "旅行": "看风景", "八卦明星": "吃瓜",
}
SENTENCE_SPLIT = re.compile(r"[。！？!?；;\n]")


def _clock_minutes(dt: datetime) -> int:
    """把凌晨 0–5 点算成"前一天的延续"，方便求熬夜的中位时间。"""
    m = dt.hour * 60 + dt.minute
    return m + 24 * 60 if dt.hour < 5 else m


def _fmt_clock(m: float) -> str:
    m = int(round(m)) % (24 * 60)
    return f"{m // 60}:{m % 60:02d}"


def _pct(n: int, total: int) -> float:
    return round(100 * n / total, 1) if total else 0.0


def _engagement(likes: list[Video], favorites: list[Video], total: int,
                start: datetime | None, end: datetime | None) -> dict[str, Any] | None:
    """看了多少、点赞多少：点赞按时间落在观看记录区间内的算。"""
    if not likes and not favorites:
        return None
    in_range = [v for v in likes if v.watched_at and start and end and start <= v.watched_at.astimezone(CN_TZ) <= end.replace(hour=23, minute=59)]
    out: dict[str, Any] = {"likes_in_period": len(in_range) if start else None}
    if start and total:
        out["like_rate_pct"] = round(100 * len(in_range) / total, 2)
    if favorites:
        out["favorites_sampled"] = len(favorites)
    return out


def _pace(dts: list[datetime]) -> dict[str, Any] | None:
    """滑动节奏：相邻两条的间隔、最长一次连刷（间隔不超过 10 分钟算同一次）。"""
    ts = sorted(dts)
    if len(ts) < 3:
        return None
    gaps = [(b - a).total_seconds() for a, b in zip(ts, ts[1:])]
    sessions, start = [], 0
    for i, g in enumerate(gaps):
        if g > 600:
            sessions.append((start, i))
            start = i + 1
    sessions.append((start, len(ts) - 1))
    s0, s1 = max(sessions, key=lambda x: x[1] - x[0])
    fast = sum(1 for g in gaps if g < 10)
    return {
        "median_gap_seconds": round(statistics.median(gaps), 1),
        "under_10s_swipes": fast,
        "under_10s_pct": _pct(fast, len(gaps)),
        "sessions": len(sessions),
        "longest_session": {
            "videos": s1 - s0 + 1,
            "from": ts[s0].astimezone(CN_TZ).strftime("%H:%M"),
            "to": ts[s1].astimezone(CN_TZ).strftime("%H:%M"),
            "minutes": round((ts[s1] - ts[s0]).total_seconds() / 60),
        },
    }


def _hourly(dts: list[datetime]) -> list[dict[str, int]]:
    """按小时计数，从第一条到最后一条连续排列（凌晨算前一天的延续）。"""
    if not dts:
        return []
    keyed = Counter((_clock_minutes(d.astimezone(CN_TZ)) // 60) for d in dts)
    lo, hi = min(keyed), max(keyed)
    return [{"hour": h % 24, "count": keyed.get(h, 0)} for h in range(lo, hi + 1)]


def _topics(titled: list[Video], topics: dict[str, list[str]]) -> list[dict[str, Any]]:
    """按 Agent 给的关键词数视频。数字由程序从数据里数，不由模型估。"""
    out = []
    for name, kws in topics.items():
        hits = sorted((v for v in titled if any(k in v.text for k in kws) and v.watched_at),
                      key=lambda v: v.watched_at)
        if not hits:
            continue
        ts = [v.watched_at.astimezone(CN_TZ) for v in hits]
        best = (0, 0)  # 20 分钟内最密集的一段
        j = 0
        for i in range(len(ts)):
            while (ts[i] - ts[j]).total_seconds() > 1200:
                j += 1
            if i - j + 1 > best[1] - best[0] + 1 or best == (0, 0):
                best = (j, i)
        out.append({
            "name": name,
            "count": len(hits),
            "densest_20min": {"videos": best[1] - best[0] + 1,
                              "from": ts[best[0]].strftime("%H:%M"), "to": ts[best[1]].strftime("%H:%M")},
        })
    return sorted(out, key=lambda x: -x["count"])


def analyze(videos: list[Video], top_n: int = 5, custom_topics: dict[str, list[str]] | None = None) -> dict[str, Any]:
    likes = [v for v in videos if v.kind == "like"]
    favorites = [v for v in videos if v.kind == "favorite"]
    videos = [v for v in videos if v.kind == "watch"]
    total = len(videos)
    safe = [v for v in videos if not is_sensitive(v.text)]
    hidden = total - len(safe)
    # 官方观看历史只有一部分带标题；分类占比按"有标题的那部分"算
    titled = [v for v in safe if v.title]
    n_titled = len(titled)

    timed = [v for v in safe if v.watched_at]
    dts = [v.watched_at.astimezone(CN_TZ) for v in timed]
    start, end = (min(dts), max(dts)) if dts else (None, None)
    days = max(1, (end.date() - start.date()).days + 1) if dts else None

    cats: dict[str, list[Video]] = defaultdict(list)
    for v in titled:
        cats[categorize(v.text)].append(v)

    def cat_stats(name: str, vs: list[Video]) -> dict[str, Any]:
        t = [v.watched_at.astimezone(CN_TZ) for v in vs if v.watched_at]
        night = sum(1 for d in t if d.hour in NIGHT_HOURS)
        return {
            "name": name,
            "count": len(vs),
            "pct": _pct(len(vs), n_titled),
            "median_clock": _fmt_clock(statistics.median(_clock_minutes(d) for d in t)) if t else None,
            "night_pct": _pct(night, len(t)) if t else None,
        }

    ranked = sorted(((n, vs) for n, vs in cats.items() if n != OTHER), key=lambda x: -len(x[1]))
    categories = [cat_stats(n, vs) for n, vs in ranked[:top_n]]
    aspirations = [cat_stats(n, vs) for n, vs in ranked if n in ASPIRATIONAL]

    night_n = sum(1 for d in dts if d.hour in NIGHT_HOURS)
    hours = Counter(d.hour for d in dts)
    per_day = Counter(d.date() for d in dts)
    latest = max(dts, key=_clock_minutes) if dts else None

    authors = Counter(v.author for v in safe if v.author)

    # 反复看的同一主题（标题冒号前的部分），只看"想变好"类，反差最强
    topics: dict[str, list[Video]] = defaultdict(list)
    for v in safe:
        if categorize(v.text) in ASPIRATIONAL:
            topics[re.split(r"[：:｜|]", v.title)[0].strip()].append(v)
    topic_repeats = []
    for topic, vs in sorted(topics.items(), key=lambda x: -len(x[1])):
        if len(vs) < 5 or len(topic) < 3:
            continue
        t = [v.watched_at.astimezone(CN_TZ) for v in vs if v.watched_at]
        last = max(t, key=_clock_minutes) if t else None
        topic_repeats.append({
            "topic": topic,
            "count": len(vs),
            "latest_clock": _fmt_clock(_clock_minutes(last)) if last else None,
        })
        if len(topic_repeats) == 3:
            break

    # 文稿里不同视频反复出现的同一句话
    phrase_videos: dict[str, set[str]] = defaultdict(set)
    phrase_authors: dict[str, set[str]] = defaultdict(set)
    for v in safe:
        if not v.transcript:
            continue
        for s in SENTENCE_SPLIT.split(v.transcript):
            s = s.strip(" ，,")
            if 5 <= len(s) <= 30:
                phrase_videos[s].add(v.id)
                phrase_authors[s].add(v.author or "")
    phrases = sorted(
        ({"phrase": p, "videos": len(ids)} for p, ids in phrase_videos.items() if len(ids) >= 5),
        key=lambda x: -x["videos"],
    )[:5]

    top_fun = next((c["name"] for c in categories if c["name"] not in ASPIRATIONAL), None)
    top_asp = aspirations[0]["name"] if aspirations else None
    if top_asp and top_fun:
        persona = f"嘴上{SHORT.get(top_asp, top_asp)}·实际{SHORT.get(top_fun, top_fun)}型"
    elif categories:
        persona = f"{categories[0]['name']}重度用户型"
    else:
        persona = "神秘路人型"

    return {
        "meta": {
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "start": start.date().isoformat() if start else None,
            "end": end.date().isoformat() if end else None,
            "days": days,
            "start_clock": start.strftime("%H:%M") if start else None,
            "end_clock": end.strftime("%H:%M") if end else None,
            "span_hours": round((end - start).total_seconds() / 3600, 1) if start else None,
            "crosses_midnight": bool(start and end.date() > start.date()),
            "total": total,
            "per_day": round(total / days, 1) if days else None,
            "available": {
                "timestamps": bool(dts),
                "authors": bool(authors),
                "transcripts": any(v.transcript for v in safe),
                "titled": n_titled,
            },
            "sensitive_hidden": hidden,
        },
        "persona": persona,
        "categories": categories,
        "other_pct": _pct(len(cats.get(OTHER, [])), n_titled),
        "engagement": _engagement(likes, favorites, total, start, end),
        "pace": _pace(dts),
        "hourly": _hourly(dts),
        "topics": _topics(titled, custom_topics or {}),
        "aspirations": aspirations,
        "night": {
            "ratio_pct": _pct(night_n, len(dts)),
            "window": "00:00-03:59",
            "peak_hour": hours.most_common(1)[0][0] if hours else None,
            "latest_clock": _fmt_clock(_clock_minutes(latest)) if latest else None,
        } if dts else None,
        "busiest_day": (lambda d: {"date": d[0].isoformat(), "count": d[1]})(per_day.most_common(1)[0]) if per_day else None,
        "top_authors": [{"name": a, "count": n} for a, n in authors.most_common(3)],
        "topic_repeats": topic_repeats,
        "repeated_phrases": phrases,
    }
