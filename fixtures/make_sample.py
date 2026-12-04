"""生成一份虚构的"一天"观看记录，形状和官方 douyin-open-cli 1.0.8 的返回一致。

python fixtures/make_sample.py  →  fixtures/sample_day/history_video/*.json + likes/0000.json
所有标题、博主名都是编的。
"""
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

random.seed(7)
TZ = timezone(timedelta(hours=8))
START = datetime(2026, 12, 3, 12, 30, tzinfo=TZ)

POOL = [
    (22, ["橘猫又在{x}了 #猫咪 #萌宠", "布偶猫的一天：{x}", "这只猫会{x} #猫"], ["喵星人日记", "大橘很忙", "猫咖老板娘"]),
    (12, ["副业月入过万：{x} #搞钱", "普通人如何{x} #副业", "理财小白必看：{x}"], ["搞钱的阿明", "副业研究所"]),
    (8, ["跟练 15 分钟{x} #健身", "减脂期{x} #减脂"], ["练练就会", "腹肌少年"]),
    (8, ["家常菜{x} #做饭", "空气炸锅{x} #美食"], ["厨房小白", "老饭骨"]),
    (10, ["爆笑{x} #搞笑", "沙雕{x}合集", "脱口秀：{x}"], ["整活大队", "脱口秀切片"]),
    (6, ["{x}开箱 #数码", "手机测评：{x}"], ["数码阿杰"]),
    (34, ["{x}"], ["随机博主A", "随机博主B", "随机博主C", "随机博主D", "随机博主E"]),
]
FILL = ["拆家", "第三天", "这样做", "存下第一笔钱", "必看", "上头", "翻车现场", "绝了", "原来如此", "怎么办"]


def item(vid: str, title: str, author: str) -> dict:
    uid = f"open-{abs(hash(author)) % 10**8}"
    return {"ItemInfo": {
        "BaseInfo": {"Id": int(vid), "GroupId": int(vid), "CreateTime": 1796000000, "OpenUserId": uid,
                     "Desc": title, "Caption": "", "ItemTitle": ""},
        "MarkerInfo": {"IsCollected": False}, "StatusInfo": {"IsUserDigged": False}},
        "RelatedUserInfo": {f"{vid}.1": {"BaseInfo": {"OpenId": uid, "Nickname": author}}}}


def main() -> None:
    t = START
    rows = []  # (vid, ms, title, author)
    i = 0

    def add(title: str, author: str) -> None:
        nonlocal i, t
        rows.append((str(7700000000000000000 + i), int(t.timestamp() * 1000), title, author))
        i += 1

    weights = [p[0] for p in POOL]
    end = START.replace(hour=23, minute=59) + timedelta(hours=1, minutes=40)
    binge_sleep = START.replace(hour=0, minute=41) + timedelta(days=1)
    binge_money = START.replace(hour=16, minute=5)
    while t < end:
        if binge_money <= t < binge_money + timedelta(minutes=14):
            add(random.choice(["副业月入过万：{x} #搞钱", "普通人如何{x} #副业"]).format(x=random.choice(FILL)), "副业研究所")
        elif binge_sleep <= t < binge_sleep + timedelta(minutes=18):
            add("如何早睡：三个方法告别熬夜 #早睡 #失眠", "睡眠研究所")
        else:
            _, titles, authors = random.choices(POOL, weights)[0]
            add(random.choice(titles).format(x=random.choice(FILL)), random.choice(authors))
        # 大多数几秒就划走，偶尔停下来，偶尔放下手机
        r = random.random()
        gap = random.uniform(2, 9) if r < 0.62 else random.uniform(10, 60) if r < 0.97 else random.uniform(900, 3600)
        nxt = t + timedelta(seconds=gap)
        for b in (binge_money, binge_sleep):  # 别让长间隔把"连刷"那段直接跳过
            if t < b < nxt:
                nxt = b
        t = nxt

    out = Path(__file__).with_name("sample_day")
    hist = out / "history_video"
    hist.mkdir(parents=True, exist_ok=True)
    for old in hist.glob("*.json"):
        old.unlink()
    rows.sort(key=lambda r: -r[1])
    for page, k in enumerate(range(0, len(rows), 20)):
        chunk = rows[k:k + 20]
        detailed = [r for r in chunk if random.random() < 0.55]  # 官方只给一部分详情
        resp = {"ok": True, "data": {"err_no": 0, "err_msg": "success", "data": {
            "Cursor": chunk[-1][1] - 1, "HasMore": k + 20 < len(rows), "Total": 0,
            "AwemeList": [item(v, ti, au) for v, _, ti, au in detailed],
            "ItemDateMap": {v: ms for v, ms, _, _ in chunk}}}, "meta": {"schema_version": "1"}}
        (hist / f"{page:04d}.json").write_text(json.dumps(resp, ensure_ascii=False), encoding="utf-8")
    likes = out / "likes"
    likes.mkdir(exist_ok=True)
    (likes / "0000.json").write_text(json.dumps({"ok": True, "data": {"data": {
        "Cursor": 0, "HasMore": False, "AwemeList": [],
        "ItemTimeMap": {"7600000000000000001": int((START - timedelta(days=3)).timestamp() * 1000)}}}},
        ensure_ascii=False), encoding="utf-8")
    print(f"wrote {len(rows)} watch records → {out}")


if __name__ == "__main__":
    main()
