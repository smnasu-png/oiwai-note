"""js/dom.js — 描画ヘルパ。

数百件を innerHTML に一括代入する方式（haishin-navi の task_dashboard.py の流儀）
を採るので、動的な文字列は必ず esc() を通す。VTuber 名には <3 や & が普通に入る。
"""
from __future__ import annotations

import pytest


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("みかんちゃん", "みかんちゃん"),
        ("<3", "&lt;3"),                      # ハートの顔文字。実在してよく壊す
        ("ぽん&ず", "ぽん&amp;ず"),
        ('"そらの"', "&quot;そらの&quot;"),
        ("<script>alert(1)</script>", "&lt;script&gt;alert(1)&lt;/script&gt;"),
        ("a > b", "a &gt; b"),
        ("it's", "it&#39;s"),
    ],
)
def test_esc_neutralizes_html(js_dom, raw, expected):
    assert js_dom("esc", raw) == expected


def test_esc_escapes_ampersand_first(js_dom):
    """& を後で置換すると &lt; が &amp;lt; に二重化する。順序の回帰テスト。"""
    assert js_dom("esc", "<") == "&lt;"
    assert js_dom("esc", "&lt;") == "&amp;lt;"


def test_esc_renders_missing_values_as_blank(js_dom):
    """未入力の項目をそのまま渡しても "null" "undefined" が画面に出ないこと。"""
    assert js_dom("esc", None) == ""


@pytest.mark.parametrize("value, expected", [(0, "0"), (24, "24"), (False, "false")])
def test_esc_keeps_real_values(js_dom, value, expected):
    """falsy をまとめて空にすると 0 が消える。未入力とゼロは別物として扱う。"""
    assert js_dom("esc", value) == expected
