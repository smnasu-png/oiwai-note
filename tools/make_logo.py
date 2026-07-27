"""題字を本物のフォントで組んで、ロゴ画像として書き出す。

  python tools/make_logo.py

出力: icons/logo.png（透過。色は焼き込む）

なぜ生成に任せないか:
  Imagen に「はぴはぴカレンダー」と指定したら「お稬のい、はる失で唒」が出た。
  日本語の文字は生成が壊れる。文字は必ず本物のフォントで組む。

なぜ画像にするか:
  CSS の文字のままでは、字ごとに色を変えるグラデーションや、
  にじむような光を乗せるのが難しい。ロゴは1枚の絵にしてしまう方が確実。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT = Path("C:/Windows/Fonts/NotoSerifJP-VF.ttf")   # SIL Open Font License 1.1
OUT = ROOT / "icons" / "logo.png"

TEXT = "はぴはぴカレンダー"
SIZE = 96          # 描画時の文字サイズ。表示は CSS で縮めるので大きめに描く
TRACKING = 0.06    # 字間（文字サイズに対する割合）

# 左から右へ、金 → 淡い薔薇 へ移す
FROM = (245, 206, 126)
TO = (255, 168, 197)

PAD = 26           # 光がにじむ余白


def load_font():
    font = ImageFont.truetype(str(FONT), SIZE)
    try:
        # 可変フォントなので少し太らせる。効かない環境でも致命的ではない。
        font.set_variation_by_axes([600])
    except Exception:
        pass
    return font


def draw_text(font, size):
    """字間を空けて1文字ずつ置き、文字部分だけのマスクを作る。"""
    gap = round(SIZE * TRACKING)
    widths = [round(font.getlength(ch)) for ch in TEXT]
    total = sum(widths) + gap * (len(TEXT) - 1)

    ascent, descent = font.getmetrics()
    mask = Image.new("L", (total + PAD * 2, ascent + descent + PAD * 2), 0)
    d = ImageDraw.Draw(mask)
    x = PAD
    for ch, w in zip(TEXT, widths):
        d.text((x, PAD), ch, font=font, fill=255)
        x += w + gap
    return mask


def gradient(size):
    """横方向のグラデーション。"""
    w, h = size
    grad = Image.new("RGB", (w, 1))
    px = grad.load()
    for x in range(w):
        t = x / max(w - 1, 1)
        px[x, 0] = tuple(round(FROM[i] + (TO[i] - FROM[i]) * t) for i in range(3))
    return grad.resize((w, h), Image.BILINEAR)


def main() -> int:
    if not FONT.exists():
        print(f"フォントがありません: {FONT}")
        return 1

    font = load_font()
    mask = draw_text(font, SIZE)

    # 文字の形にグラデーションを流し込む
    logo = gradient(mask.size).convert("RGBA")
    logo.putalpha(mask)

    # 背後にやわらかい光を置く（夜空の上で沈まないように）
    glow = Image.new("RGBA", mask.size, (0, 0, 0, 0))
    glow.paste((255, 190, 210, 255), mask=mask.filter(ImageFilter.GaussianBlur(9)))
    glow.putalpha(glow.getchannel("A").point(lambda v: round(v * 0.42)))

    out = Image.alpha_composite(glow, logo)
    out = out.crop(out.getbbox())
    out.save(OUT, optimize=True)

    print(f"{OUT.relative_to(ROOT).as_posix()}  {out.size}  {OUT.stat().st_size // 1024}KB")
    print(f"文字: {TEXT}（本物のフォントで組んでいるので化けない）")
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        os.environ["PYTHONIOENCODING"] = "utf-8"
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    raise SystemExit(main())
