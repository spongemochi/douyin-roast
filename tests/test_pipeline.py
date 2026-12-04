from pathlib import Path

from dyroast import analyze, roast, sources
from dyroast.render import render_daily, render_html, render_x

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "sample_day"
TOPICS = {"早睡": ["早睡", "失眠"], "搞钱": ["副业", "搞钱"]}


def test_normalize_handles_varied_shapes():
    raw = {"result": {"items": [
        {"aweme_id": "1", "desc": "橘猫拆家", "author": {"nickname": "A"}, "watch_time": 1764781200000},
        {"id": 2, "title": "跟练 15 分钟", "nickname": "B", "timestamp": "2026-12-01T01:30:00+08:00", "duration": 30},
        {"id": 3},  # 没标题：丢弃
    ]}}
    vs = sources.normalize(raw)
    assert [v.id for v in vs] == ["1", "2"]
    assert vs[0].author == "A" and vs[0].watched_at is not None
    assert vs[1].watched_at.hour == 1 and vs[1].duration == 30


def test_sensitive_videos_never_surface():
    vs = sources.normalize([{"id": i, "title": "确诊之后的日子", "nickname": "隐私博主"} for i in range(50)])
    facts = analyze.analyze(vs)
    assert facts["meta"]["sensitive_hidden"] == 50
    assert facts["top_authors"] == [] and facts["categories"] == []


def test_end_to_end_on_fixture():
    facts = analyze.analyze(sources.load_json(FIXTURE), custom_topics=TOPICS)
    assert facts["meta"]["total"] > 400 and facts["meta"]["crosses_midnight"]
    assert facts["pace"]["median_gap_seconds"] < 15
    sleep = next(t for t in facts["topics"] if t["name"] == "早睡")
    assert sleep["densest_20min"]["videos"] >= 10  # 示例数据里埋了一段凌晨连刷"如何早睡"
    r = roast.template_roast(facts)
    assert roast.validate(r, facts) == []
    for fn in (render_html, render_daily, render_x):
        page = fn(facts, r)
        assert "<script" not in page and r["verdict"] in page and "次日" in page


def test_validate_catches_invented_numbers_and_sensitive_words():
    facts = analyze.analyze(sources.load_json(FIXTURE))
    bad = {"headline": "我被骂了", "verdict": "称号",
           "lines": ["你看了 99999 个视频", "你一定很焦虑症", "没有数字的一句"]}
    problems = " ".join(roast.validate(bad, facts))
    assert "99999" in problems and "焦虑症" in problems and "没有具体数字" in problems


def test_html_escapes_model_output():
    facts = analyze.analyze(sources.load_json(FIXTURE))
    r = {"headline": "<img src=x>", "lines": ["<script>alert(1)</script> 1"], "verdict": "x"}
    html = render_html(facts, r)
    assert "<script>alert" not in html and "&lt;img" in html


def test_official_cli_shape():
    """官方 douyin-open-cli 1.0.8 的真实返回结构（内容是假的）。"""
    page = {"ok": True, "data": {"err_no": 0, "data": {
        "Cursor": 1796386627134, "HasMore": True,
        "AwemeList": [{"ItemInfo": {
            "BaseInfo": {"Id": 111, "CreateTime": 1796139587, "OpenUserId": "u1", "Desc": "橘猫拆家", "ItemTitle": ""},
            "StatusInfo": {"IsUserDigged": True}, "MarkerInfo": {"IsCollected": False}},
            "RelatedUserInfo": {
                "999.1": {"BaseInfo": {"OpenId": "other", "Nickname": "不是作者"}},
                "111.2": {"BaseInfo": {"OpenId": "u1", "Nickname": "作者"}}}}],
        "ItemDateMap": {"111": 1796386823318, "222": 1796386776501}}}}
    vs = sources.normalize(page)
    assert len(vs) == 2 and {v.kind for v in vs} == {"watch"}
    v = next(x for x in vs if x.id == "111")
    assert v.title == "橘猫拆家" and v.author == "作者" and v.liked is True
    assert v.watched_at.year == 2026  # 观看时间来自 ItemDateMap，不是 CreateTime
    assert next(x for x in vs if x.id == "222").title == ""
