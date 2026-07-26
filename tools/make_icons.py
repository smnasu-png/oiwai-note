"""生成したアイコン画像から PWA に必要な各サイズを書き出す。

  python tools/make_icons.py

入力: assets_raw/icon_02.png（Imagen 4 Fast 生成。全面ピンク＋中央にケーキ）
出力: icons/icon-192.png / icon-512.png / icon-maskable-512.png / apple-touch-icon-180.png

maskable について:
  Android は端末ごとに違う形（円・角丸・雫）で切り抜くため、大事な絵は
  中央 80% の安全圏に収まっている必要がある。元絵をそのまま使うと角を
  削られてケーキが欠けうるので、80% に縮めて背景色の上に置き直す。

apple-touch-icon について:
  iOS は PNG しか受け付けない（SVG 不可）。透過も苦手なので RGB で書き出す。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "assets_raw" / "icon_02.png"
OUT = ROOT / "icons"

# 通常サイズ（OS 側のマスクが緩いもの）
PLAIN = {"icon-192.png": 192, "icon-512.png": 512, "apple-touch-icon-180.png": 180}
# maskable の安全圏。中央 80% に絵を収める
SAFE_RATIO = 0.8


def background_color(img: Image.Image) -> tuple[int, int, int]:
    """四隅の平均を背景色とみなす。maskable の余白をここで埋める。"""
    w, h = img.size
    corners = [(2, 2), (w - 3, 2), (2, h - 3), (w - 3, h - 3)]
    px = [img.getpixel(c) for c in corners]
    return tuple(sum(ch[i] for ch in px) // len(px) for i in range(3))


def shrink(img: Image.Image) -> Image.Image:
    """パレット化して軽くする。

    元絵は実質2色のフラットな絵だが、生成画像なので背景に微細なノイズが乗っており、
    そのまま PNG にすると数百 KB になる。オフラインキャッシュに入れる資産なので、
    軽さがそのまま起動の速さになる。ディザは縞が出るので使わない。
    """
    return img.quantize(colors=32, method=Image.MEDIANCUT, dither=Image.NONE)


def main() -> int:
    if not SRC.exists():
        print(f"元画像がありません: {SRC}")
        print("先に python tools/gen_assets.py --only icon を実行してください。")
        return 1

    OUT.mkdir(parents=True, exist_ok=True)
    src = Image.open(SRC).convert("RGB")
    bg = background_color(src)
    print(f"src={src.size} background={bg}")

    for name, size in PLAIN.items():
        img = shrink(src.resize((size, size), Image.LANCZOS))
        path = OUT / name
        img.save(path, optimize=True)
        print(f"  {name}: {size}x{size} {path.stat().st_size // 1024} KB")

    # maskable: 背景色で塗った台紙の中央に、80% に縮めた絵を置く
    size = 512
    inner = int(size * SAFE_RATIO)
    canvas = Image.new("RGB", (size, size), bg)
    canvas.paste(src.resize((inner, inner), Image.LANCZOS), ((size - inner) // 2,) * 2)
    path = OUT / "icon-maskable-512.png"
    shrink(canvas).save(path, optimize=True)
    print(f"  icon-maskable-512.png: {size}x{size} {path.stat().st_size // 1024} KB")

    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        os.environ["PYTHONIOENCODING"] = "utf-8"
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    raise SystemExit(main())
