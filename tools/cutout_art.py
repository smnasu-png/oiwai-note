"""立ち絵の白背景を抜いて透過PNGにする。

  python tools/cutout_art.py <入力画像>

出力: icons/promo-art.png

## なぜ「白を全部抜く」ではいけないか

この絵は髪のハイライト・スカートのフリル・靴下が白い。
明るさだけで抜くと、キャラクターの内側に穴が開く。

そこで **外周から繋がっている白だけ** を背景と見なす。
画像の縁から白い領域を塗りつぶしていき、届いた場所だけ透明にする。
内側の白は縁と繋がっていないので残る。

## JPEG のふち

元が JPEG なので輪郭のまわりに白いにじみが出る。
アルファを1px削ってから少しぼかし、白ふちが残らないようにする。
"""
from __future__ import annotations

import os
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "icons" / "promo-art.png"

WHITE = 232      # これ以上明るい画素を「白かもしれない」と見なす
PAD = 6          # 余白。塗りつぶしの起点を確実に背景にする


def background_mask(rgb: np.ndarray) -> np.ndarray:
    """外周から繋がっている白だけを True にして返す。"""
    h, w, _ = rgb.shape
    near_white = rgb.min(axis=2) >= WHITE

    seen = np.zeros((h, w), dtype=bool)
    q = deque()

    # 縁の白い画素を全部起点にする
    for x in range(w):
        for y in (0, h - 1):
            if near_white[y, x] and not seen[y, x]:
                seen[y, x] = True
                q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if near_white[y, x] and not seen[y, x]:
                seen[y, x] = True
                q.append((y, x))

    while q:
        y, x = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and near_white[ny, nx] and not seen[ny, nx]:
                seen[ny, nx] = True
                q.append((ny, nx))
    return seen


def main() -> int:
    if len(sys.argv) < 2:
        print("使い方: python tools/cutout_art.py <入力画像>")
        return 1

    src = Path(sys.argv[1])
    if not src.exists():
        print(f"見つかりません: {src}")
        return 1

    im = Image.open(src).convert("RGB")
    # 縁が絵に接していても塗りつぶせるよう、白い余白を足しておく
    padded = Image.new("RGB", (im.width + PAD * 2, im.height + PAD * 2), (255, 255, 255))
    padded.paste(im, (PAD, PAD))

    rgb = np.asarray(padded)
    bg = background_mask(rgb)

    alpha = np.where(bg, 0, 255).astype(np.uint8)
    a = Image.fromarray(alpha, "L")

    # 白ふち対策。1px 削ってから少しだけぼかす
    a = a.filter(ImageFilter.MinFilter(3))
    a = a.filter(ImageFilter.GaussianBlur(0.7))

    out = padded.convert("RGBA")
    out.putalpha(a)
    out = out.crop(out.getbbox())

    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.save(OUT, optimize=True)

    kept = int((np.asarray(out.getchannel("A")) > 8).sum())
    print(f"{OUT.relative_to(ROOT).as_posix()}  {out.size}  {OUT.stat().st_size // 1024}KB")
    print(f"残った画素: {kept:,}（内側の白＝髪のハイライトやフリルは残しています）")
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        os.environ["PYTHONIOENCODING"] = "utf-8"
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    raise SystemExit(main())
