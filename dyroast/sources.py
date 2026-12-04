"""数据来源：把各种形状的观看记录统一成 Video 列表。

官方 douyin-open-cli 的输出字段还没有公开文档，所以这里不写死字段名，
而是按一组候选键去找（title/desc、author/nickname、watch_time/create_time…）。
拿到真实输出后，只需要在 FIELD_CANDIDATES 里补键名。
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Iterable

CN_TZ = timezone(timedelta(hours=8))

FIELD_CANDIDATES: dict[str, tuple[str, ...]] = {
    "id": ("item_id", "aweme_id", "video_id", "id", "open_item_id"),
    "title": ("title", "desc", "description", "caption", "text"),
    "author": ("author_nickname", "nickname", "author_name", "author", "creator"),
    "watched_at": ("watch_time", "watched_at", "view_time", "browse_time", "timestamp", "time", "create_time"),
    "duration": ("duration", "video_duration", "duration_ms"),
    "transcript": ("transcript", "subtitle", "script", "content_text", "asr_text"),
}

# 包着列表的常见外层键
LIST_KEYS = ("data", "list", "items", "videos", "records", "history", "result")


@dataclass
class Video:
    id: str
    title: str
    author: str | None = None
    watched_at: datetime | None = None
    duration: float | None = None  # 秒
    transcript: str | None = None
    liked: bool | None = None
    collected: bool | None = None
    kind: str = "watch"  # watch / like / favorite

    @property
    def text(self) -> str:
        return f"{self.title}\n{self.transcript or ''}"


def _pick(d: dict[str, Any], keys: Iterable[str]) -> Any:
    for k in keys:
        if k in d and d[k] not in (None, ""):
            return d[k]
    return None


def _as_author(v: Any) -> str | None:
    if v is None:
        return None
    if isinstance(v, dict):
        return _pick(v, ("nickname", "name", "author_nickname"))
    return str(v)


def _as_time(v: Any) -> datetime | None:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        ts = float(v)
        if ts > 1e12:  # 毫秒
            ts /= 1000
        return datetime.fromtimestamp(ts, CN_TZ)
    s = str(v).strip()
    if s.isdigit():
        return _as_time(int(s))
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=CN_TZ)


def _as_duration(v: Any) -> float | None:
    if v is None:
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x / 1000 if x > 3600 * 3 else x  # 大于 3 小时多半是毫秒


def _unwrap(raw: Any) -> list[dict[str, Any]]:
    """从任意 JSON 里找出记录列表。"""
    if isinstance(raw, list):
        return [r for r in raw if isinstance(r, dict)]
    if isinstance(raw, dict):
        for k in LIST_KEYS:
            if k in raw:
                found = _unwrap(raw[k])
                if found:
                    return found
    return []


def _openapi_payload(raw: Any) -> dict[str, Any] | None:
    """官方 douyin-open-cli 的返回：{"ok":true,"data":{"data":{AwemeList|Items, ItemDateMap|ItemTimeMap, Cursor…}}}"""
    if not isinstance(raw, dict):
        return None
    inner = raw.get("data", {})
    inner = inner.get("data", inner) if isinstance(inner, dict) else None
    if isinstance(inner, dict) and ("AwemeList" in inner or "Items" in inner):
        return inner
    return None


def _openapi_item(a: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    info = a.get("ItemInfo", {})
    base = info.get("BaseInfo", {})
    vid = str(base.get("Id") or base.get("GroupId") or "")
    author = None
    for u in (a.get("RelatedUserInfo") or {}).values():
        ub = u.get("BaseInfo", {})
        if ub.get("OpenId") and ub.get("OpenId") == base.get("OpenUserId"):
            author = ub.get("Nickname")
            break
    title = base.get("ItemTitle") or base.get("Desc") or base.get("Caption") or ""
    return vid, {
        "title": str(title),
        "author": author,
        "liked": (info.get("StatusInfo") or {}).get("IsUserDigged"),
        "collected": (info.get("MarkerInfo") or {}).get("IsCollected"),
    }


def parse_openapi(payload: dict[str, Any]) -> list[Video]:
    """观看历史：以 ItemDateMap 为准（每条都有观看时间，但只有一部分带详情）。
    喜欢：ItemTimeMap 是点赞时间。收藏：只有列表顺序，没有时间。"""
    details = dict(_openapi_item(a) for a in payload.get("AwemeList") or payload.get("Items") or [])
    if "ItemDateMap" in payload:
        kind, times = "watch", payload["ItemDateMap"]
    elif "ItemTimeMap" in payload:
        kind, times = "like", payload["ItemTimeMap"]
    else:
        kind, times = "favorite", {vid: None for vid in details}
    out = []
    for vid, ts in times.items():
        d = details.get(str(vid), {})
        out.append(Video(
            id=str(vid),
            title=d.get("title", ""),
            author=d.get("author"),
            watched_at=_as_time(ts),
            liked=d.get("liked"),
            collected=d.get("collected"),
            kind=kind,
        ))
    return out


def normalize(raw: Any) -> list[Video]:
    payload = _openapi_payload(raw)
    if payload is not None:
        return parse_openapi(payload)
    out: list[Video] = []
    for i, r in enumerate(_unwrap(raw)):
        title = _pick(r, FIELD_CANDIDATES["title"])
        if not title:
            continue
        author = _as_author(_pick(r, FIELD_CANDIDATES["author"]))
        if author is None and isinstance(r.get("author"), dict):
            author = _as_author(r["author"])
        out.append(
            Video(
                id=str(_pick(r, FIELD_CANDIDATES["id"]) or i),
                title=str(title),
                author=author,
                watched_at=_as_time(_pick(r, FIELD_CANDIDATES["watched_at"])),
                duration=_as_duration(_pick(r, FIELD_CANDIDATES["duration"])),
                transcript=_pick(r, FIELD_CANDIDATES["transcript"]),
            )
        )
    return out


def load_json(path: str | Path) -> list[Video]:
    """读一个或多个 JSON / JSONL 文件（Agent 用官方 CLI 导出的结果）。"""
    p = Path(path)
    files = sorted(p.rglob("*.json*")) if p.is_dir() else [p]
    videos: list[Video] = []
    for f in files:
        text = f.read_text(encoding="utf-8")
        if f.suffix == ".jsonl":
            raw: Any = [json.loads(line) for line in text.splitlines() if line.strip()]
        else:
            raw = json.loads(text)
        videos.extend(normalize(raw))
    return dedupe(videos)


def load_cli(command: str | None = None) -> list[Video]:
    """直接调用 douyin-open-cli 拉一页（调试用）。完整导出请用 dyroast export。"""
    cmd = command or os.environ.get("DYROAST_HISTORY_CMD", "douyin-open-cli history video --count 20")
    proc = subprocess.run(shlex.split(cmd), capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        raise RuntimeError(f"命令失败（{cmd}）：{proc.stderr.strip()[:500]}")
    return dedupe(normalize(json.loads(proc.stdout)))


def dedupe(videos: list[Video]) -> list[Video]:
    seen: set[tuple[str, str, Any]] = set()
    out = []
    for v in videos:
        key = (v.kind, v.id, v.watched_at)
        if key in seen:
            continue
        seen.add(key)
        out.append(v)
    return out
