"""おいわいノートの画像素材を Vertex AI Imagen 4 Fast で生成する。

方針は MEM\\image_generation_policy.md に従う（Imagen 系 / DALL-E 系のみ許可）。
生成パターンは affiliate-engine/scripts/smoke_imagen.py を踏襲。

  python tools/gen_assets.py             # 全部
  python tools/gen_assets.py --only ogp  # 特定グループだけ
  python tools/gen_assets.py --n 2       # 候補数を変える

出力: assets_raw/<group>_<nn>.png （git 追跡外。採用したものだけ icons/ 等へ移す）
コスト: $0.02/枚。既定は 3 グループ × 3 候補 = 9 枚 ≈ $0.18。
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

if sys.platform == "win32":
    os.environ["PYTHONIOENCODING"] = "utf-8"
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

from google import genai
from google.genai import types

GCP_PROJECT = "project-2f7dd741-b8b2-4133-a78"
GCP_LOCATION = "us-central1"
MODEL = "imagen-4.0-fast-generate-001"

OUT_DIR = ROOT / "assets_raw"

# 共通の style 指定。日本語テキストは生成が破綻するので必ず no text を入れる。
STYLE = (
    "flat vector illustration, soft pastel palette with dusty rose pink #D4537E, "
    "cream background, gentle rounded shapes, minimal, cute Japanese stationery aesthetic, "
    "even lighting, no text, no letters, no numbers, no watermark, no signature"
)

GROUPS: dict[str, dict] = {
    # ロゴの試作。日本語の文字は生成が壊れるのが通例なので、実際に確かめる用。
    "logo": {
        "aspect": "16:9",
        "prompt": (
            "A logo wordmark on a plain dark navy background, reading exactly the "
            "Japanese hiragana and katakana characters: はぴはぴカレンダー. "
            "Elegant Japanese serif lettering in pale rose pink with a thin gold accent, "
            "centered, clean, high contrast, correct and legible Japanese characters, "
            "no other text, no watermark, no signature"
        ),
    },
    # 代案の飾り。文字は本物のフォントで組み、この飾りだけを添える。
    "ornament": {
        "aspect": "16:9",
        "prompt": (
            "A slim horizontal decorative flourish on a plain dark navy background. "
            "A delicate thin line that tapers at both ends, with a few small "
            "four pointed sparkle stars and tiny dots scattered along it, "
            "pale rose pink and warm gold, symmetrical, elegant, minimal, "
            "occupying only the middle band of the frame with empty space above and below. "
            "No frame, no border, no box, no people, "
            "no text, no letters, no numbers, no watermark, no signature"
        ),
    },
    # 記念日の種類を増やしたぶんの追加アイコン。
    # 1枚目と絵柄を揃えるため、同じ言い回しで指示する。
    "uiset2": {
        "aspect": "1:1",
        "prompt": (
            "A neat 2 by 2 grid of 4 simple pictogram icons on a plain cream background, "
            "evenly spaced with generous margins between each cell, every icon the same size "
            "and the same visual weight, drawn in one consistent style. "
            "Top left: a studio microphone. Top right: a dress hanging on a coat hanger. "
            "Bottom left: two overlapping speech bubbles. "
            "Bottom right: a graduation cap with a tassel. "
            "Each icon is a heavy solid filled silhouette in one dark rose color on cream, "
            "very bold and chunky like a mobile app tab bar glyph, thick heavy strokes, "
            "high ink coverage, simplified to the fewest possible shapes, "
            "no thin lines, no fine detail, no inner outlines, no hollow strokes, "
            "must stay readable when shrunk to 16 pixels, "
            "no outlines around the grid, no cell borders, no boxes around the icons, "
            "flat vector, no gradient, no shadow, "
            "no text, no letters, no numbers, no watermark, no signature"
        ),
    },
    # 全画面の地になる夜空。
    # 上下を意図的に暗く落として、文字が乗る場所を作らせる。ここを指定しないと
    # 画面の真ん中に明るい星雲が来て、カードの外に置く見出しが読めなくなる。
    "sky": {
        "aspect": "9:16",
        "prompt": (
            "A calm deep night sky, vertical composition, looking straight up. "
            "Very dark navy blue, almost black, at the top edge and at the bottom edge. "
            "Across the middle band only, a faint soft nebula in dusty rose and pale indigo, "
            "with scattered tiny stars. Extremely subtle and low contrast throughout, "
            "nothing bright, nothing sharp, like a photograph that is deliberately underexposed. "
            "Smooth gradients, fine grain. "
            "No moon, no planets, no constellations lines, no horizon, no landscape, "
            "no clouds, no people, no text, no letters, no watermark, no signature"
        ),
    },
    # ヘッダー帯。横に流れる星雲。中央より両端を暗くして、題字が乗るようにする。
    "skyband": {
        "aspect": "16:9",
        "prompt": (
            "A horizontal band of deep night sky. Very dark navy, almost black, "
            "at the left edge and the right edge. A faint drift of pale nebula "
            "in dusty rose and indigo through the centre, with a few tiny stars. "
            "Very low contrast, muted, nothing bright, smooth gradient, fine grain. "
            "No moon, no planets, no horizon, no landscape, no people, "
            "no text, no letters, no watermark, no signature"
        ),
    },
    # 空状態のイラスト。
    #
    # 1回目の失敗: 背景ごと生成して、そのまま四角い画像として貼っていた。
    # ページの地がすでに夜空なので、絵の中の夜空と二重になり、真ん中に
    # 横一直線の継ぎ目と箱の輪郭が出た。
    # → 抜きやすい単色の上に描かせ、UIアイコンと同じように背景を抜いて、
    #   本物の夜空の上に直接浮かべる。
    "night_empty": {
        "aspect": "1:1",
        "prompt": (
            "A single closed notebook floating, seen at a slight angle, "
            "centered on a completely flat plain pure green screen background, "
            "the green filling every corner evenly with no gradient and no shadow on it. "
            "The notebook has a deep indigo cover with a thin warm gold edge and "
            "a slim gold bookmark ribbon, and a small scatter of tiny pale gold stars "
            "drifting up from its top edge. "
            "Flat illustration, soft simple shapes, muted, elegant, "
            "the object occupying about half the frame. "
            "No cast shadow, no ground, no horizon, no sky, no people, "
            "no text, no letters, no watermark, no signature"
        ),
    },
    # UI アイコン一式。
    # 1個ずつ別々に生成すると絵柄が揃わないので、1枚のシートにまとめて描かせてから切る。
    "uiset": {
        "aspect": "1:1",
        "prompt": (
            "A neat 3 by 4 grid of 12 simple pictogram icons on a plain cream background, "
            "evenly spaced with generous margins between each cell, every icon the same size "
            "and the same visual weight, drawn in one consistent style. "
            "Row 1: a house, three people together, a wall calendar, a gear. "
            "Row 2: a birthday cake with one candle, a small flag on a pole, "
            "two hands shaking, a heart. "
            "Row 3: a trophy cup, a four pointed sparkle star, an exclamation mark inside a triangle, "
            "a gift box with a ribbon. "
            "Each icon is a heavy solid filled silhouette in one dark rose color on cream, "
            "very bold and chunky like a mobile app tab bar glyph, thick heavy strokes, "
            "high ink coverage, simplified to the fewest possible shapes, "
            "no thin lines, no fine detail, no inner outlines, no hollow strokes, "
            "must stay readable when shrunk to 16 pixels, "
            "no outlines around the grid, no cell borders, no boxes around the icons, "
            "flat vector, no gradient, no shadow, "
            "no text, no letters, no numbers, no watermark, no signature"
        ),
    },
    # 空状態（まだ誰も登録していない画面）用のイラスト
    "empty": {
        "aspect": "1:1",
        "prompt": (
            "A single empty open notebook lying flat, with a few tiny paper confetti pieces "
            "and one small ribbon resting beside it, lots of empty space, calm and inviting, "
            f"{STYLE}"
        ),
    },
    # SNS / BOOTH 用の紹介画像
    "ogp": {
        "aspect": "16:9",
        "prompt": (
            "A small celebration scene on a cream desk: a tiny birthday cake with one candle, "
            "a party popper, a folded calendar page and scattered pastel confetti, "
            "arranged with generous empty space on the left for a title to be placed later, "
            f"{STYLE}"
        ),
    },
    # アプリアイコン候補（SVG 版と見比べて良い方を採用する）
    #
    # 1 回目の失敗: 「App icon」と書くと、アイコンそのものではなく
    # 「角丸の板が置かれている絵」を描き、外周にクリーム色の額縁が入る。
    # OS 側がさらにマスクをかけるので二重の余白になり使えない。
    # → full bleed を強く指定し、「icon」という語を避ける。
    "icon": {
        "aspect": "1:1",
        "prompt": (
            "Full bleed square graphic. The dusty rose pink #D4537E background color "
            "fills the entire square edge to edge, reaching all four corners and all four edges. "
            "No border, no frame, no margin, no rounded corners, no drop shadow, no canvas, "
            "no mockup, no device, not a photo of a screen. "
            "Centered on it, one cream white round birthday cake with a single lit candle, "
            "drawn as a bold simple flat silhouette that stays readable when shrunk very small, "
            "thick clean shapes, the cake occupying about 70 percent of the square, "
            "flat vector illustration, two colors only, "
            "no text, no letters, no numbers, no watermark, no signature"
        ),
    },
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=sorted(GROUPS), help="このグループだけ生成")
    ap.add_argument("--n", type=int, default=3, help="グループごとの候補数")
    args = ap.parse_args()

    groups = {args.only: GROUPS[args.only]} if args.only else GROUPS
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Vertex AI: project={GCP_PROJECT} location={GCP_LOCATION} model={MODEL}")
    print(f"groups={list(groups)} n={args.n} -> {OUT_DIR}")
    client = genai.Client(vertexai=True, project=GCP_PROJECT, location=GCP_LOCATION)

    total = 0
    failed = 0
    for name, spec in groups.items():
        t0 = time.time()
        try:
            result = client.models.generate_images(
                model=MODEL,
                prompt=spec["prompt"],
                config=types.GenerateImagesConfig(
                    number_of_images=args.n,
                    aspect_ratio=spec["aspect"],
                    person_generation="DONT_ALLOW",
                ),
            )
        except Exception as e:
            print(f"FAIL [{name}]: {type(e).__name__}: {e}")
            failed += 1
            continue

        imgs = result.generated_images or []
        print(f"OK [{name}]: {len(imgs)} image(s) in {time.time() - t0:.1f}s")
        for i, gen in enumerate(imgs, 1):
            p = OUT_DIR / f"{name}_{i:02d}.png"
            gen.image.save(str(p))
            print(f"  saved: {p.name} ({p.stat().st_size // 1024} KB)")
            total += 1

        # 連続リクエストを避ける（affiliate-engine の image_pipeline.py と同じ配慮）
        time.sleep(2)

    print(f"done: {total} image(s), {failed} group(s) failed")
    return 1 if failed and total == 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
