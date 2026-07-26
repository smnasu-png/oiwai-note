"""生成したアイコンシート1枚を、12個の個別アイコンに切り出す。

  python tools/slice_icons.py

入力: assets_raw/uiset_01.png（3行4列。クリーム地にピンクの絵柄）
出力: icons/ui/<name>.png（白 + アルファのみ。色は CSS 側で決める）

なぜアルファだけにするか:
  色を焼き込んだ PNG だと、選択中のタブだけ色を変える、といったことができない。
  アルファだけにして CSS の mask-image で塗ると、1枚の画像を何色にでも使える。
  ダークモードや配色変更にもそのまま追随する。

なぜ1枚のシートから切るか:
  1個ずつ生成すると絵柄・線の太さ・余白が揃わない。1枚に描かせれば必ず揃う。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "assets_raw" / "uiset_01.png"
OUT = ROOT / "icons" / "ui"

COLS, ROWS = 4, 3
SIZE = 128          # 書き出しサイズ。タブは 27px 表示なので 4 倍以上の余裕がある
# 切り抜き後に足す余白。ここを厚くすると、表示枠は同じでも絵柄だけ小さく見える。
# 最初 0.10 にしていたら、12px のチップ内で絵柄が実質 10px になって小さすぎた。
MARGIN = 0.02

# シート上の並び順（左上から右へ）
NAMES = [
    "home", "people", "calendar", "settings",
    "birthday", "debut", "collab", "joined",
    "milestone", "custom", "warn", "gift",
]


def to_alpha(cell: Image.Image) -> Image.Image:
    """クリーム地を透明に、絵柄を不透明にした RGBA を返す。

    背景（四隅）より暗いほど不透明として扱う。単純だが、地色が一様で
    絵柄が単色というこのシートの性質にはこれで十分。
    """
    gray = cell.convert("L")
    bg = gray.getpixel((2, 2))
    darkest, _ = gray.getextrema()
    span = max(bg - darkest, 1)

    alpha = gray.point(lambda v: max(0, min(255, round((bg - v) * 255 / span))))
    out = Image.new("RGBA", cell.size, (255, 255, 255, 255))
    out.putalpha(alpha)
    return out


def ink_amount(img: Image.Image) -> float:
    """塗られている量。不透明度の合計を 255 で割った「実質ピクセル数」。"""
    return sum(img.getchannel("A").getdata()) / 255.0


def square_crop(img: Image.Image) -> tuple[Image.Image, float]:
    """絵柄の外接矩形まで詰めてから、余白付きの正方形に整える。

    生成物はセル内で微妙に中心がずれる。ここで揃えておかないと、
    タブに並べたときに1つだけ上にずれて見える。

    正方形にすると、横長で背の低い絵柄（ケーキ・旗）は上下に余白ができて
    小さく見える。あとで塗り面積をそろえるため、面積も一緒に返す。
    """
    box = img.getbbox()
    if box:
        img = img.crop(box)

    side = round(max(img.size) * (1 + MARGIN * 2))
    canvas = Image.new("RGBA", (side, side), (255, 255, 255, 0))
    canvas.paste(img, ((side - img.width) // 2, (side - img.height) // 2))
    return canvas, ink_amount(img) / (side * side)


def main() -> int:
    if not SRC.exists():
        print(f"シートがありません: {SRC}")
        print("先に python tools/gen_assets.py --only uiset を実行してください。")
        return 1

    OUT.mkdir(parents=True, exist_ok=True)
    sheet = Image.open(SRC).convert("RGB")
    cw, ch = sheet.width / COLS, sheet.height / ROWS
    print(f"sheet={sheet.size} cell={cw:.0f}x{ch:.0f}")

    squares = {}
    for index, name in enumerate(NAMES):
        col, row = index % COLS, index // COLS
        cell = sheet.crop(
            (round(col * cw), round(row * ch), round((col + 1) * cw), round((row + 1) * ch))
        )
        squares[name] = square_crop(to_alpha(cell))

    # 塗り面積をそろえる。
    # 外接矩形の長辺でそろえると、横長で背の低いケーキや旗は上下に余白が残り、
    # 同じ 20px 枠でも三角の警告マークより明らかに小さく見えてしまう。
    # 「どれくらい塗られているか」を基準にすると、見た目の重さがそろう。
    target = sorted(cover for _, cover in squares.values())[len(squares) // 2]
    print(f"塗り面積の目標: {target:.3f}（中央値にそろえる）")

    for name, (icon, cover) in squares.items():
        # 面積比の平方根が長さの比。拡大しすぎて枠から出ないよう上限を置く。
        scale = min((target / cover) ** 0.5, 1.45) if cover > 0 else 1.0
        inner = max(round(SIZE * min(scale, 1.0)), 1)
        placed = Image.new("RGBA", (SIZE, SIZE), (255, 255, 255, 0))

        if scale <= 1.0:
            # 元が大きすぎる絵柄は縮めて中央に置く
            placed.paste(icon.resize((inner, inner), Image.LANCZOS), ((SIZE - inner) // 2,) * 2)
        else:
            # 小さく見える絵柄は拡大してから枠ぶんだけ切り出す
            big = round(SIZE * scale)
            offset = (big - SIZE) // 2
            placed = icon.resize((big, big), Image.LANCZOS).crop(
                (offset, offset, offset + SIZE, offset + SIZE)
            )

        path = OUT / f"{name}.png"
        placed.save(path, optimize=True)
        print(f"  {name}.png 塗り{cover:.3f} 倍率{scale:.2f} {path.stat().st_size // 1024}KB")

    print(f"done: {len(squares)} icons -> {OUT}")
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        os.environ["PYTHONIOENCODING"] = "utf-8"
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    raise SystemExit(main())
