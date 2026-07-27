"""背景候補を全部、実際の宣伝画像に適用して並べる。

  python tools/try_bgs.py

出力:
  assets_raw/bg/try_01.jpg 〜 try_10.jpg   適用後の1200x675
  assets_raw/bg/try_01_tl.png 〜          タイムライン縮小(500px)

背景だけ見ても選べない。文字と立ち絵が乗った状態で、
しかも縮んだ状態で見ないと、実際にどう見えるか分からない。

あわせて「文字の背後がどれだけ暗いか」も測る。
白文字(237)に対して背後が明るいと、その案は読めない。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import make_promo as m   # noqa: E402

BG_DIR = ROOT / "assets_raw" / "bg"

# 文字が実際に乗っている矩形（make_promo の配置に合わせる）
TEXT_BOXES = {
    "題字": (118, 192),
    "大見出し": (236, 376),
    "小見出し": (400, 436),
    "無料の行": (490, 530),
}


def background_only(bg: Path) -> Image.Image:
    """文字を描く前の状態。明るさを測るのはこちらで行う。"""
    canvas = m.fill_crop(Image.open(bg).convert("RGB")).convert("RGBA")
    canvas = m.scrim(canvas, 165)
    return m.text_pool(canvas, (74, 118, 640, 540), 205)


def main() -> int:
    bgs = sorted(BG_DIR.glob("bg_*.png"))
    if not bgs:
        print(f"背景がありません: {BG_DIR}")
        return 1

    print(f"{'案':<6}{'最悪の背後':>10}{'白文字との差':>14}  判定")
    for bg in bgs:
        n = bg.stem.split("_")[1]

        # 文字なしの状態で明るさを測る
        gray = np.asarray(background_only(bg).convert("L"), dtype=float)
        worst = max(gray[a:b, 74:620].max() for a, b in TEXT_BOXES.values())
        gap = 237 - worst
        verdict = "読める" if gap >= 120 else ("きわどい" if gap >= 70 else "読めない")
        print(f"{n:<6}{worst:>10.0f}{gap:>14.0f}  {verdict}")

        img = m.build(with_card=False, bg=bg).convert("RGB")
        out = BG_DIR / f"try_{n}.jpg"
        img.save(out, "JPEG", quality=90, optimize=True)

        tl = img.resize((500, round(500 * m.H / m.W)), Image.LANCZOS)
        tl.save(BG_DIR / f"try_{n}_tl.png")

    print(f"\n{len(bgs)}案を {BG_DIR.relative_to(ROOT).as_posix()} に出しました")
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        os.environ["PYTHONIOENCODING"] = "utf-8"
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    raise SystemExit(main())
