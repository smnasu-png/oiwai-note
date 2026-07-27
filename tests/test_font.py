"""同梱した明朝が、実際に表示する字を全部持っているか。

明朝は「固定の文言しか入らない場所」にだけ使っている。だが文言を書き換えたり
画面を足したりすると、絞り込みに無い字が混じり、**1行の中で書体が切り替わる**。
見た目だけの崩れなのでテストが無いと気づけない。

実際に「五十音順 4人」で 五十音順 が抜けていたのを、このテストで見つけた。
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FONT_TOOL = ROOT / "tools" / "make_font.py"
FONT_FILE = ROOT / "fonts" / "oiwai-serif.woff2"
CSS = ROOT / "app.css"

# 明朝が効いている場所に出る文言。
# ここは手で維持する。数字は 0-9 と / だけ使う前提。
SERIF_TEXTS = [
    "おいわいノート",                       # 題字
    "今日", "もうすぐ", "今月あたり", "このあと",   # ホームの節見出し
    "五十音順", "4人",                      # 名簿の節見出し
    "2026年12月", "今月", "なし", "12人",    # カレンダーの月見出し
    "今日", "明日", "あと341日", "過ぎた", "祝った",  # 行の右端
    "12/31",                                # ホームのカード右端
    "あさって",                             # 取りこぼしやすい（さ・て）
]

# 明朝を当てているセレクタ。ここが増えたら SERIF_TEXTS も見直す。
SERIF_SELECTORS = [".topbar .brand", ".sect", ".until", ".calhead", ".rowstate"]


@pytest.fixture(scope="module")
def subset_chars() -> set[str]:
    """**出来上がったフォントが実際に持っている字**を読む。

    make_font.py のソースを解析する形にしたら、正規表現が定義を取りこぼして
    「入っているのに入っていない」と誤検出した。生成物を直接見れば、
    ツールの書き方が変わってもズレない。
    """
    fontTools = pytest.importorskip("fontTools", reason="fontTools が無いのでフォント検査をスキップ")
    from fontTools.ttLib import TTFont

    assert FONT_FILE.exists(), "python tools/make_font.py を実行して生成すること"
    with TTFont(FONT_FILE, fontNumber=0, lazy=True) as font:
        return {chr(code) for table in font["cmap"].tables for code in table.cmap}


@pytest.mark.parametrize("text", SERIF_TEXTS)
def test_every_serif_string_is_covered(subset_chars, text):
    missing = sorted(set(text) - subset_chars)
    assert not missing, (
        f"「{text}」の {missing} が明朝に入っていない。"
        f"1行の中で書体が切り替わって見えるので、tools/make_font.py の "
        f"KANJI に足して python tools/make_font.py を実行すること"
    )


def test_the_font_file_exists_and_is_small(subset_chars):
    assert FONT_FILE.exists(), "python tools/make_font.py を実行して生成すること"
    kb = FONT_FILE.stat().st_size / 1024
    # 全部入りの日本語フォントは数MB。絞り込みが効いていることを確かめる。
    assert kb < 120, f"明朝が大きすぎる: {kb:.0f}KB。字を絞れているか確認する"


def test_serif_is_only_used_where_text_is_fixed():
    """名前など任意の漢字が入る場所に明朝を当てていないこと。

    絞り込んだ書体では出せず、途中でゴシックに切り替わって見える。
    """
    css = CSS.read_text(encoding="utf-8")
    applied = re.findall(r"^([^{@\n][^{\n]*)\{[^}]*OiwaiSerif", css, re.M)
    selectors = {s.strip().rstrip(",") for chunk in applied for s in chunk.split(",")}
    selectors.discard(".serif")

    forbidden = {".title", ".rowname", ".body", ".chip", "input", "textarea", ".meta", ".rowmeta"}
    leaked = selectors & forbidden
    assert not leaked, f"利用者の入力が入る場所に明朝が当たっている: {leaked}"

    unknown = selectors - set(SERIF_SELECTORS) - {".serif"}
    assert not unknown, (
        f"把握していない場所に明朝が当たっている: {unknown}。"
        f"固定文言だけか確認し、SERIF_SELECTORS と SERIF_TEXTS を更新すること"
    )
