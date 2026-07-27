"""宣伝画像の背景候補を10枚生成する。

  python tools/gen_bg.py

出力: assets_raw/bg/bg_01.png 〜 bg_10.png

方針は MEM\\image_generation_policy.md に従う（Imagen 系 / DALL-E 系のみ許可）。
Imagen 4 Fast、$0.02/枚 × 10 = $0.20。

## 縛り

- **夜のまま**。アプリの世界観を「常に夜」で決めており、
  白文字と金文字が乗る前提なので、明るい昼の空にはしない
- **左3分の1は暗く**。題字と見出しがそこに乗る
- 文字は入れさせない（日本語は生成が壊れる）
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

OUT_DIR = ROOT / "assets_raw" / "bg"

# どの案にも付ける縛り。ここを外すと文字が乗らない絵が出てくる。
RULES = (
    "Horizontal 16:9 composition. The left third of the image must stay very dark "
    "and almost empty, with no bright shapes there, so that white text can sit on it. "
    "Soft, low contrast, nothing harsh. "
    "No moon phases text, no people, no characters, no animals, no buildings, "
    "no text, no letters, no numbers, no watermark, no signature."
)

# 可愛い方向を10通り。色味と質感を散らして、選べる幅を作る。
PROMPTS = [
    ("01 パステルの夜空",
     "A cute pastel night sky. Deep plum and soft lavender, with scattered round stars "
     "of different sizes in cream and pale pink, some with a gentle glow. "
     "Smooth dreamy gradient, storybook illustration, gentle and warm."),

    ("02 ふわふわ雲と星",
     "A cute night sky with soft rounded fluffy clouds drifting across the lower right, "
     "painted in dusty rose and pale violet against a deep indigo sky, "
     "with small twinkling stars above. Soft edges, storybook illustration, cozy."),

    ("03 水彩のにじみ",
     "A night sky painted in soft watercolour, deep navy bleeding into dusty pink "
     "and pale lilac on the right side, with paper texture and tiny white star specks. "
     "Wet edges, gentle bleeding, handmade and warm."),

    ("04 きらめきのボケ",
     "A deep indigo night background with soft out of focus round bokeh lights "
     "in warm gold and pale rose, larger toward the right, smaller toward the centre, "
     "like distant fairy lights. Very soft, dreamy, blurred, gentle."),

    ("05 三日月と星",
     "A calm cute night sky in deep blue violet with a small slim crescent moon "
     "toward the upper right, surrounded by a scatter of tiny four pointed stars "
     "in cream and gold. Flat storybook illustration, simple shapes, gentle."),

    ("06 やわらかいオーロラ",
     "A soft night sky with a gentle ribbon of aurora in pale pink, lilac and mint "
     "flowing across the right half, over a deep navy sky with fine tiny stars. "
     "Smooth, translucent, dreamy, low contrast, nothing harsh."),

    ("07 お祝いの紙吹雪",
     "A deep midnight blue background with tiny pastel confetti pieces and small "
     "sparkles drifting through the right side, in cream, dusty rose, mint and gold. "
     "Celebratory but quiet and soft, plenty of empty dark space, gentle."),

    ("08 星屑の川",
     "A soft river of tiny stardust flowing diagonally across the right side of a "
     "deep violet night sky, made of very fine pale pink and gold particles, "
     "like a gentle illustrated milky way. Dreamy, soft, painterly, low contrast."),

    ("09 水玉の星空",
     "A cute deep navy night sky patterned with soft polka dot stars of varying sizes "
     "in cream, pale peach and dusty pink, arranged loosely and irregularly, "
     "denser toward the right. Flat, graphic, charming, gentle stationery aesthetic."),

    ("10 淡いグラデーション",
     "A very simple calm night background, a smooth gradient from deep midnight blue "
     "at the left to a soft dusty rose and warm plum glow at the right edge, "
     "with a fine dusting of tiny pale stars. Minimal, elegant, soft grain, quiet."),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", type=int, help="この番号だけ作り直す（1〜10）")
    args = ap.parse_args()

    items = list(enumerate(PROMPTS, 1))
    if args.only:
        items = [(i, p) for i, p in items if i == args.only]
        if not items:
            print("番号は 1〜10 です")
            return 1

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Vertex AI: {MODEL}  {len(items)}枚  ${len(items) * 0.02:.2f}")
    client = genai.Client(vertexai=True, project=GCP_PROJECT, location=GCP_LOCATION)

    made, failed = 0, 0
    for i, (label, body) in items:
        t0 = time.time()
        try:
            result = client.models.generate_images(
                model=MODEL,
                prompt=f"{body} {RULES}",
                config=types.GenerateImagesConfig(
                    number_of_images=1,
                    aspect_ratio="16:9",
                    person_generation="DONT_ALLOW",
                ),
            )
        except Exception as e:
            print(f"FAIL [{label}]: {type(e).__name__}: {e}")
            failed += 1
            continue

        imgs = result.generated_images or []
        if not imgs:
            print(f"FAIL [{label}]: 画像が返りませんでした")
            failed += 1
            continue

        p = OUT_DIR / f"bg_{i:02d}.png"
        imgs[0].image.save(str(p))
        print(f"OK [{label}]  {p.name}  {p.stat().st_size // 1024}KB  {time.time() - t0:.1f}s")
        made += 1
        time.sleep(2)   # 連続リクエストを避ける

    print(f"done: {made}枚 / 失敗 {failed}")
    return 1 if made == 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
