"""用官方 douyin-open-cli 把观看历史、喜欢、收藏翻页导出成原始 JSON。

每次导出放进一个带时间的新文件夹，旧的不删：反复导出就会攒出超过 30 天的本地存档。
只调用只读命令。
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any

KINDS = {
    # 名称: (子命令, 是否按时间截止)
    "history_video": (["history", "video"], True),
    "likes": (["user", "likes"], True),
    "favorites": (["user", "favorites"], False),
}


def find_cli() -> str:
    for c in (os.environ.get("DOUYIN_OPEN_CLI"), shutil.which("douyin-open-cli"),
              str(Path.home() / ".local/bin/douyin-open-cli")):
        if c and Path(c).exists():
            return c
    raise SystemExit("找不到 douyin-open-cli。请先按官方指南安装。")


def run(cli: str, args: list[str]) -> dict[str, Any]:
    p = subprocess.run([cli, *args], capture_output=True, text=True, timeout=120)
    try:
        return json.loads(p.stdout)
    except json.JSONDecodeError:
        return {"ok": False, "error": {"message": (p.stderr or p.stdout).strip()[:300]}}


def _inner(resp: dict[str, Any]) -> dict[str, Any]:
    d = resp.get("data") or {}
    return d.get("data", d) if isinstance(d, dict) else {}


def _n_items(inner: dict[str, Any]) -> int:
    for k in ("ItemDateMap", "ItemTimeMap", "ItemIds", "Items", "AwemeList"):
        if inner.get(k):
            return len(inner[k])
    return 0


def _oldest_ms(inner: dict[str, Any]) -> int | None:
    m = inner.get("ItemDateMap") or inner.get("ItemTimeMap")
    return min(int(t) for t in m.values()) if m else None


def export(out: Path, days: int = 30, count: int = 50, max_pages: int = 300,
           favorites_limit: int = 300, kinds: list[str] | None = None) -> Path:
    cli = find_cli()
    status = run(cli, ["auth", "status"])
    if not (status.get("data") or {}).get("logged_in"):
        raise SystemExit("还没登录或授权已过期：先运行 douyin-open-cli auth login，用抖音扫码。")

    batch = out / datetime.now().strftime("%Y%m%d-%H%M%S")
    now_ms = int(time.time() * 1000)
    min_ms = now_ms - days * 86_400_000

    for kind in kinds or list(KINDS):
        sub, timed = KINDS[kind]
        folder = batch / kind
        folder.mkdir(parents=True, exist_ok=True)
        cursor, total, n = None, 0, count
        for page in range(max_pages):
            args = [*sub, "--count", str(n)]
            if cursor is not None:
                args += ["--max-time", str(cursor)]
            if timed:
                args += ["--min-time", str(min_ms)]
            resp = run(cli, args)
            if not resp.get("ok"):
                msg = (resp.get("error") or {}).get("message", "")
                if page == 0 and n > 20:  # 每页条数可能有上限，退回默认 20 再试
                    n = 20
                    resp = run(cli, [a if a != str(count) else "20" for a in args])
                if not resp.get("ok"):
                    print(f"  {kind}: 第 {page + 1} 页失败：{msg or (resp.get('error') or {}).get('message', '')}")
                    break
            inner = _inner(resp)
            items = _n_items(inner)
            (folder / f"{page:04d}.json").write_text(json.dumps(resp, ensure_ascii=False), encoding="utf-8")
            total += items
            new_cursor = inner.get("Cursor")
            oldest = _oldest_ms(inner)
            print(f"  {kind}: 第 {page + 1} 页 {items} 条，累计 {total}", flush=True)
            if not inner.get("HasMore") or not items or new_cursor in (None, cursor):
                break
            if timed and oldest is not None and oldest < min_ms:
                break
            if not timed and total >= favorites_limit:
                break
            cursor = new_cursor
            time.sleep(0.3)
    print(f"导出完成 → {batch}")
    return batch
