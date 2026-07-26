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
# 中央値の絵柄が枠のどれだけを占めるようにするか。低いと「全部そろって小さい」になる。
FILL_TARGET = 0.94
# はみ出して端が欠けないための上限。
FILL_LIMIT = 1.0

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

    # 1. 塗り面積をそろえる。
    # 外接矩形の長辺でそろえると、横長で背の低いケーキや旗は上下に余白が残り、
    # 同じ枠でも三角の警告マークより明らかに小さく見えてしまう。
    # 「どれくらい塗られているか」を基準にすると、見た目の重さがそろう。
    #
    # ただし **縮める方向には使わない**。塗りの濃い家や人が縮められてしまい、
    # 「タブのアイコンが小さすぎる」がいつまでも直らなかった。
    # 薄い絵柄を持ち上げるためだけに使い、濃い絵柄は等倍で据え置く。
    target = sorted(cover for _, cover in squares.values())[len(squares) // 2]
    scales = {
        name: max((target / cover) ** 0.5 if cover > 0 else 1.0, 1.0)
        for name, (_, cover) in squares.items()
    }

    # 2. 全体を持ち上げる。
    # 1 だけだと「互いに揃う」が「全部そろって小さい」になりうる。実際、
    # タブの家と人が 0.90 倍に縮み、枠を 30px にしても絵柄は 27px のままで
    # 「小さすぎる」が直らなかった。中央値の絵柄が枠をほぼ埋める倍率まで底上げする。
    def fill_at(name, scale):
        """その倍率で、絵柄が枠の何割を占めるか。"""
        icon = squares[name][0]
        box = icon.getbbox()
        if not box:
            return 1.0
        extent = max(box[2] - box[0], box[3] - box[1])
        return extent / icon.width * scale

    fills = sorted(fill_at(n, scales[n]) for n in squares)
    boost = FILL_TARGET / fills[len(fills) // 2]
    print(f"塗り面積の目標 {target:.3f} / 全体の底上げ {boost:.2f}倍")

    for name, (icon, cover) in squares.items():
        # はみ出して端が欠けないよう、枠に収まる上限で止める
        limit = FILL_LIMIT / max(fill_at(name, 1.0), 1e-6)
        scale = min(scales[name] * boost, limit)

        big = max(round(SIZE * scale), 1)
        resized = icon.resize((big, big), Image.LANCZOS)
        placed = Image.new("RGBA", (SIZE, SIZE), (255, 255, 255, 0))
        offset = (SIZE - big) // 2
        if big <= SIZE:
            placed.paste(resized, (offset, offset))
        else:
            placed = resized.crop((-offset, -offset, -offset + SIZE, -offset + SIZE))

        path = OUT / f"{name}.png"
        placed.save(path, optimize=True)
        print(
            f"  {name}.png 塗り{cover:.3f} 倍率{scale:.2f} "
            f"枠占有{fill_at(name, scale) * 100:.0f}% {path.stat().st_size // 1024}KB"
        )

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
