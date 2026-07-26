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

# これ未満のアルファは切り捨てる。生成物のセルに薄い枠線が描かれることがあり、
# 残すと外接矩形が枠まで広がって、絵柄だけ小さくなる。
ALPHA_FLOOR = 45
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

    alpha = gray.point(
        lambda v: (lambda a: a if a >= ALPHA_FLOOR else 0)(
            max(0, min(255, round((bg - v) * 255 / span)))
        )
    )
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
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", help="シート画像（既定は assets_raw/uiset_01.png）")
    ap.add_argument("--names", help="左上から右へのアイコン名をカンマ区切りで")
    ap.add_argument("--cols", type=int)
    ap.add_argument("--rows", type=int)
    args = ap.parse_args()

    global SRC, NAMES, COLS, ROWS
    if args.sheet:
        SRC = ROOT / args.sheet
    if args.names:
        NAMES = [n.strip() for n in args.names.split(",") if n.strip()]
    if args.cols:
        COLS = args.cols
    if args.rows:
        ROWS = args.rows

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

    # かつては「塗り面積をそろえる」補正を入れていたが外した。
    # あれは外接矩形の切り出しが効いておらず、絵柄が枠の中で小さいままだった
    # のを補うための処理だった。薄いアルファを切り捨てて切り出しが正しく
    # 効くようになった今は、残すと二重に効いて逆に歪む。
    for name, (icon, cover) in squares.items():
        icon.resize((SIZE, SIZE), Image.LANCZOS).save(OUT / f"{name}.png", optimize=True)
        kb = (OUT / f"{name}.png").stat().st_size // 1024
        print(f"  {name}.png 塗り{cover:.3f} {kb}KB")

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
