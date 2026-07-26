"""SNS リンクの正規化。

利用者が入れた文字列がそのまま href になるので、**ここは素通しにできない**。
javascript: を許すと、自分で貼った文字列で自分のアプリを乗っ取れてしまう。
"""
from __future__ import annotations

import pytest


@pytest.mark.parametrize(
    "raw, expected",
    [
        # @から始まる書き方
        ("@mikan", "https://x.com/mikan"),
        ("＠mikan", "https://x.com/mikan"),      # 全角のアットも拾う
        ("mikan", "https://x.com/mikan"),
        ("  @mikan  ", "https://x.com/mikan"),
        # URL をそのまま貼った場合はいじらない
        ("https://x.com/mikan", "https://x.com/mikan"),
        ("https://twitter.com/mikan", "https://twitter.com/mikan"),
        ("http://x.com/mikan", "http://x.com/mikan"),
    ],
)
def test_x_handle_becomes_a_url(js_model, raw, expected):
    assert js_model("handleUrl", "x", raw) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("@mikanch", "https://www.youtube.com/@mikanch"),
        ("mikanch", "https://www.youtube.com/@mikanch"),
        ("https://www.youtube.com/@mikanch", "https://www.youtube.com/@mikanch"),
        ("https://youtu.be/abc123", "https://youtu.be/abc123"),
    ],
)
def test_youtube_handle_becomes_a_url(js_model, raw, expected):
    assert js_model("handleUrl", "youtube", raw) == expected


@pytest.mark.parametrize("raw", ["", "   ", None])
def test_blank_input_makes_no_link(js_model, raw):
    assert js_model("handleUrl", "x", raw) is None


@pytest.mark.parametrize(
    "raw, because",
    [
        ("javascript:alert(1)", "スクリプトを実行させられる"),
        ("JavaScript:alert(1)", "大文字小文字を変えれば通る、では困る"),
        ("  javascript:alert(1)", "前に空白を入れれば通る、では困る"),
        ("java\tscript:alert(1)", "途中に制御文字を挟めば通る、では困る"),
        ("data:text/html,<script>alert(1)</script>", "data URL も同じ危険がある"),
        ("vbscript:msgbox(1)", "同上"),
        ("file:///C:/Windows", "端末のファイルを開かせない"),
    ],
)
def test_dangerous_schemes_are_refused(js_model, raw, because):
    assert js_model("handleUrl", "x", raw) is None, because


def test_other_platform_requires_a_full_url(js_model):
    """X と YouTube 以外は組み立て方が分からないので、URL でなければ作らない。"""
    assert js_model("handleUrl", "other", "https://example.com/mikan") == "https://example.com/mikan"
    assert js_model("handleUrl", "other", "mikan") is None


def test_a_slash_in_a_handle_does_not_escape_the_domain(js_model):
    """@foo/../../bar のような入力で別のパスに飛ばされないこと。"""
    got = js_model("handleUrl", "x", "@foo/../../bar")
    assert got is None or got.startswith("https://x.com/")


def test_platform_labels_exist_for_the_form(js_model):
    platforms = js_model.get("PLATFORMS")
    assert set(platforms) == {
        "x", "youtube", "twitch", "wishlist", "booth",
        "pixiv", "fanbox", "niconico", "other",
    }
    for key, spec in platforms.items():
        assert spec["label"], f"{key} に label がない"
