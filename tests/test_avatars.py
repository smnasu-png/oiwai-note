"""登録アイコン（相手の画像）の縮小サイズ計算。

画像は IndexedDB に別保管し、「文字で書き出す」には混ぜない（混ぜると
300人で百万文字を超えてLINEに貼れなくなる）。そのぶん、端末内で持つ
サイズは小さく抑える必要があるので、必ずこの計算を通して縮めてから保存する。
"""
from __future__ import annotations

import pytest


@pytest.mark.parametrize(
    "w, h, box, expected",
    [
        (1000, 500, 96, {"w": 96, "h": 48}),   # 横長。長辺を box に合わせる
        (500, 1000, 96, {"w": 48, "h": 96}),   # 縦長
        (800, 800, 96, {"w": 96, "h": 96}),    # 正方形
        (96, 96, 96, {"w": 96, "h": 96}),      # ちょうど
        (50, 40, 96, {"w": 50, "h": 40}),      # 元が小さいときは拡大しない
        (300, 100, 96, {"w": 96, "h": 32}),
    ],
)
def test_fit_box_keeps_aspect_ratio(js_avatars, w, h, box, expected):
    assert js_avatars("fitBox", w, h, box) == expected


@pytest.mark.parametrize("w, h", [(0, 100), (100, 0), (0, 0)])
def test_fit_box_never_returns_zero(js_avatars, w, h):
    """壊れた画像を渡されても canvas が例外を投げないよう、最低1pxは返す。"""
    got = js_avatars("fitBox", w, h, 96)
    assert got["w"] >= 1 and got["h"] >= 1


def test_fit_box_rounds_to_whole_pixels(js_avatars):
    got = js_avatars("fitBox", 97, 30, 96)
    assert got["w"] == int(got["w"]) and got["h"] == int(got["h"])


def test_avatar_box_is_small_enough_to_hold_hundreds(js_avatars):
    """1人あたりの目安が数KBに収まる大きさであること（数百人を想定）。"""
    assert js_avatars.get("AVATAR_BOX") <= 128


def test_initial_falls_back_to_the_first_character(js_avatars):
    """画像が無い人は、名前の頭文字を丸に入れて見分けられるようにする。"""
    assert js_avatars("initialOf", "みかんちゃん") == "み"
    assert js_avatars("initialOf", "  そらの") == "そ"
    assert js_avatars("initialOf", "") == "？"
    assert js_avatars("initialOf", None) == "？"


def test_initial_handles_emoji_names_without_splitting_them(js_avatars):
    """🍊みかん のような名前で、絵文字が半分に割れて文字化けしないこと。"""
    assert js_avatars("initialOf", "🍊みかん") == "🍊"
