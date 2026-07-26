"""見出し用の明朝を、使う字だけに絞って CSS に埋め込む。

  python tools/make_font.py

元: C:/Windows/Fonts/NotoSerifJP-VF.ttf（SIL Open Font License 1.1・再配布可）
出力: font.css（@font-face を data URI で持つ。外部から取りに行かない）

なぜ絞るか:
  日本語フォントは 17,900 字あり、そのままだと数MB。オフライン用に全部
  取り込むアプリなので、重さがそのまま初回インストールの遅さになる。

なぜ見出しだけか:
  利用者が入れた名前は任意の漢字なので、字を絞ると出せない。名前が混ざる
  場所に使うと、途中でフォントが切り替わって見える。だから **固定の文言しか
  入らない場所** に限って使う（題字・節見出し・日数・カレンダーの日付）。
"""
from __future__ import annotations

import base64
import io
import os
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parents[1]
SRC = Path("C:/Windows/Fonts/NotoSerifJP-VF.ttf")
OUT_CSS = ROOT / "font.css"
OUT_FONT = ROOT / "fonts" / "oiwai-serif.woff2"

# 太さ。見出しに使うので少し太めで固定し、可変軸は落として軽くする。
WEIGHT = 600

# この字だけ入れる。ここに無い字が来たらゴシックにフォールバックする。
#
# かなは全部入れる。個別に拾うと「あさって」の さ と て のように取りこぼし、
# 単語の途中でフォントが切り替わって見える。かな全部でも数KBしか増えない。
KANA = (
    "ぁあぃいぅうぇえぉおかがきぎくぐけげこごさざしじすずせぜそぞ"
    "ただちぢっつづてでとどなにぬねのはばぱひびぴふぶぷへべぺほぼぽ"
    "まみむめもゃやゅゆょよらりるれろゎわゐゑをんゔ"
    "ァアィイゥウェエォオカガキギクグケゲコゴサザシジスズセゼソゾ"
    "タダチヂッツヅテデトドナニヌネノハバパヒビピフブプヘベペホボポ"
    "マミムメモャヤュユョヨラリルレロヮワヰヱヲンヴー"
)

# 固定文言に出てくる漢字。名前は任意の漢字なので、そもそも明朝は使わない。
# ここに足したら tests/test_font.py の SERIF_TEXTS も更新すること。
KANJI = "今日明後年月人件過祝火水木金土曜五十音順"

CHARS = "0123456789/:.,%-–—（）「」・" + KANA + KANJI


def main() -> int:
    if not SRC.exists():
        print(f"元フォントが見つかりません: {SRC}")
        return 1

    font = TTFont(SRC, fontNumber=0)
    name = font["name"].getDebugName(4)
    license_text = (font["name"].getDebugName(13) or "")
    if "Open Font License" not in license_text:
        print(f"想定と違うライセンスです。中止します: {license_text[:80]}")
        return 1
    print(f"元: {name} / {font['maxp'].numGlyphs}字 / OFL 確認済み")

    # 可変軸を固定してから絞る（軸を残すとデータが大きいままになる）
    font = instancer.instantiateVariableFont(font, {"wght": WEIGHT}, inplace=True)

    options = subset.Options()
    options.flavor = "woff2"
    options.desubroutinize = True
    options.layout_features = ["kern", "palt", "vert"]
    options.name_IDs = ["*"]          # ライセンス表記を残すため名前テーブルは保持
    options.notdef_outline = True

    subsetter = subset.Subsetter(options=options)
    subsetter.populate(text="".join(sorted(set(CHARS))))
    subsetter.subset(font)

    buf = io.BytesIO()
    font.flavor = "woff2"
    font.save(buf)
    data = buf.getvalue()
    print(f"絞り込み後: {len(set(CHARS))}字 / {len(data) // 1024}KB")

    # data URI で埋めると base64 のぶん 33% 膨らむ。同一オリジンのファイルとして
    # 置けば外部へ取りに行かないという原則は守れるので、素直にファイルにする。
    OUT_FONT.parent.mkdir(parents=True, exist_ok=True)
    OUT_FONT.write_bytes(data)

    OUT_CSS.write_text(
        "/* 見出し用の明朝。tools/make_font.py が生成する。手で編集しない。\n"
        " *\n"
        " * Noto Serif JP — SIL Open Font License 1.1\n"
        " * https://scripts.sil.org/OFL\n"
        " *\n"
        " * 字を絞って同梱している（外部から取りに行かない）。\n"
        " * 入っている字は tools/make_font.py の CHARS を参照。\n"
        " * 名前など任意の漢字が入る場所にはこの書体を使わないこと。\n"
        " */\n"
        "@font-face {\n"
        '  font-family: "OiwaiSerif";\n'
        f"  font-weight: {WEIGHT};\n"
        "  font-style: normal;\n"
        "  font-display: swap;\n"
        f'  src: url("{OUT_FONT.relative_to(ROOT).as_posix()}") format("woff2");\n'
        "}\n",
        encoding="utf-8",
    )
    print(f"-> {OUT_FONT.relative_to(ROOT).as_posix()} ({len(data) // 1024}KB)")
    print(f"-> {OUT_CSS.name}")
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        os.environ["PYTHONIOENCODING"] = "utf-8"
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    raise SystemExit(main())
