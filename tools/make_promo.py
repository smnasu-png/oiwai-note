"""X に貼る宣伝画像を作る。

  python tools/make_promo.py

出力: assets_raw/promo_a.jpg / promo_b.jpg（どちらも 1200x675）

## 作り直しの経緯（2回目の失敗を繰り返さないために）

1回目は「機能の箇条書き＋スマホのスクショ＋立ち絵」を1枚に詰め込んだ。
実際に見て分かった問題:

- タイムラインでは横 500px 前後に縮む。あの中のスクショの文字は潰れて読めず、
  右半分がただのノイズになっていた
- そのスクショに「前世」「年齢」の赤い警告チップが写っていた。
  投稿文からは意図的に外したデリケートな機能が、画像には出ていた
- 立ち絵の素材が 169x150 しかなく、1.5倍に引き伸ばしてぼやけていた
- 箇条書き＋「無料・インストール不要」が広告バナーの文体で、
  アプリの静かな世界観とも本人の口調とも合っていなかった

そこで方針を変えた。**縮んでも読めるものだけ載せる。**
題字・一行のことば・静かな夜空。要素は3つまで。

## 立ち絵について

元の高解像度素材はリポジトリに残っていない（icons/credit-art.png は
クレジット欄用に 169x150 まで縮めたもの）。手に入ったら ART に指定する。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]

W, H = 1200, 675
SERIF = "C:/Windows/Fonts/NotoSerifJP-VF.ttf"   # SIL Open Font License 1.1
SANS = "C:/Windows/Fonts/NotoSansJP-VF.ttf"

# 採用した背景（案09 水玉の星空）。tools/gen_bg.py で作った候補から選んだもの。
DEFAULT_BG = Path(__file__).resolve().parents[1] / "icons" / "promo-bg.png"

INK = (237, 239, 247)
INK2 = (176, 186, 210)
GOLD = (245, 206, 126)
ROSE = (255, 168, 197)
CARD = (23, 28, 49)
LINE = (46, 54, 84)

# 説明の行。
#
# 最初は「誕生日・デビュー日・新衣装お披露目日」と名詞を並べていた。
# その日をどうするアプリなのかが一言も書いておらず、知らない人には
# 表示するのか・思い出させるのか・記録するのか判断できなかった。
# 「何をすると何が起きるか」を書く。
SUB_LINES = [
    "誕生日やデビュー日を入れておくと、",
    "7日前に教えてくれます。",
]
FOOT = "無料 ／ インストール不要"


def font(path, size, weight=400):
    f = ImageFont.truetype(path, size)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


def nebula_crop(sky: Image.Image) -> Image.Image:
    """星雲がいちばん出る位置で切り出す。

    最初は逆に「いちばん暗い場所」を選んでいた。文字は読みやすくなったが、
    夜空の見せ場である星雲が画面の外に出て、背景がただの黒になった
    （sky.jpg は真ん中の帯だけ明るさ 74、その上下は 22〜31）。

    背景は星雲を出したまま残し、文字の読みやすさは scrim（左だけ落とす）で作る。
    """
    scale = max(W / sky.width, H / sky.height)
    sky = sky.resize((round(sky.width * scale), round(sky.height * scale)), Image.LANCZOS)
    left = max((sky.width - W) // 2, 0)

    gray = np.asarray(sky.convert("L"), dtype=float)
    best, best_top = None, 0
    for top in range(0, max(sky.height - H, 0) + 1, 8):
        lum = gray[top:top + H, left:left + W].mean()
        if best is None or lum > best:
            best, best_top = lum, top
    return sky.crop((left, best_top, left + W, best_top + H))


def scrim(canvas: Image.Image, strength: int) -> Image.Image:
    """文字が乗る左の列だけを落とす。

    全面に均一にかけると星雲まで潰れる。左端でいちばん濃く、
    画面の 58% あたりで完全に消えるようにして、右側の星雲は残す。
    """
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    fade = W * 0.58
    for x in range(W):
        t = min(x / fade, 1.0)
        # 端で急に切れないよう、なだらかに落とす
        a = round(strength * (1 - t) ** 1.6)
        if a > 0:
            d.line([(x, 0), (x, H)], fill=(11, 14, 28, a))
    return Image.alpha_composite(canvas, layer)


def text_pool(canvas: Image.Image, box: tuple[int, int, int, int], alpha: int):
    """文字が乗る範囲にだけ、ぼかした暗がりを敷く。

    scrim（左を一様に落とす）だけでは足りなかった。平均は暗くても、
    天の川の芯にかかる部分は明るさ 252 まで上がり、白文字(237)より明るくなる。
    そこだけ文字が背景に負けるので、文字の下に局所的な暗がりを置く。

    強くぼかすので境界は見えず、星雲は上下と右にそのまま残る。
    """
    x0, y0, x1, y1 = box
    pad = 70
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(layer).rounded_rectangle(
        (x0 - pad, y0 - pad, x1 + pad, y1 + pad), 120, fill=(9, 12, 24, alpha)
    )
    return Image.alpha_composite(canvas, layer.filter(ImageFilter.GaussianBlur(58)))


def ink_box(im: Image.Image) -> tuple[int, int, int, int]:
    """透明な余白を除いた、実際に見えている範囲。

    画像の縦横で大きさを指定すると、余白のぶんだけ実物が小さくなる。
    logo.png は 932x123 だが字があるのは 898x90 で、縦の 27% が余白だった。
    「高さ81」と指定して実際の字は 59px しかなく、大見出し(70)より小さかった。
    """
    a = np.asarray(im.convert("RGBA").getchannel("A"))
    ys, xs = np.where(a > 24)
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def logo_aspect() -> float:
    """題字の、字だけで見たときの横÷縦。"""
    x0, y0, x1, y1 = ink_box(Image.open(ROOT / "icons" / "logo.png"))
    return (x1 - x0) / (y1 - y0)


def put_logo(canvas: Image.Image, x: int, y: int, ink_h: int) -> int:
    """題字を置く。ink_h は**字そのものの高さ**。余白は含めない。

    戻り値は字の下端。余白ぶんずれないので、下に続く行との間隔が狂わない。
    """
    logo = Image.open(ROOT / "icons" / "logo.png").convert("RGBA")
    ix0, iy0, ix1, iy1 = ink_box(logo)

    scale = ink_h / (iy1 - iy0)
    logo = logo.resize((round(logo.width * scale), round(logo.height * scale)), Image.LANCZOS)
    # 字の左上が (x, y) に来るように、余白ぶん戻して貼る
    canvas.alpha_composite(logo, (x - round(ix0 * scale), y - round(iy0 * scale)))
    return y + ink_h


def sample_card(canvas: Image.Image, x: int, y: int, w: int):
    """アプリの行を1枚だけ、読める大きさで描く。

    スクショをそのまま縮めると潰れるので、同じ見た目を大きく描き直す。
    実データではなく、当たり障りのない例にする（前世・年齢は出さない）。
    """
    h = 132
    card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 18, fill=CARD + (245,), outline=LINE + (255,))

    # アバター
    d.ellipse((22, 30, 94, 102), fill=(58, 40, 66))
    f = font(SANS, 34, 600)
    d.text((58, 66), "そ", font=f, fill=ROSE, anchor="mm")

    d.text((116, 34), "そらのさん", font=font(SANS, 31, 600), fill=INK)
    d.text((116, 78), "デビュー日 ・ 3周年", font=font(SANS, 24, 400), fill=INK2)

    # カードの高さの真ん中に揃える。上端合わせだと2行の間に浮いて見える
    d.text((w - 28, h // 2), "あと3日", font=font(SERIF, 30, 600), fill=GOLD, anchor="rm")

    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.paste((0, 0, 0, 130), (x + 6, y + 12, x + w + 6, y + h + 12), card.getchannel("A"))
    out = Image.alpha_composite(canvas, shadow.filter(ImageFilter.GaussianBlur(14)))
    out.alpha_composite(card, (x, y))
    return out


def put_art(canvas: Image.Image, height: int, right: int, bottom: int):
    """立ち絵を置く。切らない。

    1回目は 169x150 の素材を 1.5 倍に伸ばして隅で切っていた。
    高解像度の元絵を白抜きした icons/promo-art.png を使い、
    枠の中に丸ごと収める。
    """
    art = Image.open(ROOT / "icons" / "promo-art.png").convert("RGBA")
    w = round(art.width * height / art.height)
    art = art.resize((w, height), Image.LANCZOS)

    x, y = right - w, bottom - height
    # 夜空から浮かせるための、やわらかい影
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    glow.paste((0, 0, 0, 120), (x, y + 10, x + w, y + height + 10), art.getchannel("A"))
    out = Image.alpha_composite(canvas, glow.filter(ImageFilter.GaussianBlur(22)))
    out.alpha_composite(art, (x, y))
    return out


def put_screen(canvas: Image.Image, height: int, right: int, bottom: int):
    """実際のアプリ画面を置く。

    1回目は画面全体をそのまま縮めて貼り、タイムラインでは何も読めなかった。
    上のほうだけを切り出して大きく見せる。全部を見せようとしないこと。

    素材は tools/shoot_promo.py で撮る（触れない話題を含まない仮データ）。
    """
    shot = Image.open(ROOT / "assets_raw" / "shots" / "promo_screen.png").convert("RGB")
    shot = shot.crop((0, 0, shot.width, round(shot.height * 0.66)))

    w = round(shot.width * height / shot.height)
    shot = shot.resize((w, height), Image.LANCZOS)

    mask = Image.new("L", shot.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, height - 1), 26, fill=255)
    shot = shot.convert("RGBA")
    shot.putalpha(mask)

    x, y = right - w, bottom - height
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.paste((0, 0, 0, 150), (x + 8, y + 16, x + w + 8, y + height + 16), mask)
    out = Image.alpha_composite(canvas, shadow.filter(ImageFilter.GaussianBlur(20)))
    out.alpha_composite(shot, (x, y))
    return out


def screen_aspect() -> float:
    """実画面の、切り出したあとの横÷縦。"""
    shot = Image.open(ROOT / "assets_raw" / "shots" / "promo_screen.png")
    return shot.width / round(shot.height * 0.66)


def fill_crop(im: Image.Image) -> Image.Image:
    """枠いっぱいに収まるよう拡大して中央で切る。背景差し替え用。"""
    scale = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
    left = (im.width - W) // 2
    top = (im.height - H) // 2
    return im.crop((left, top, left + W, top + H))


# 見出しを 1.0 とした比率。題字はここに入れない（下の理由）。
RATIO = {
    "hero": 1.00,
    "sub": 0.48,
    "foot": 0.45,
}

HERO = ["「おめでとう」を、", "ちゃんと言える。"]

# 題字を上部に独立させ、画面の幅いっぱいまで使う。
#
# 題字「はぴはぴカレンダー」も大見出し「「おめでとう」を、」もどちらも9文字。
# 同じ列に同じ幅で置く限り、題字は絶対に大見出しより大きくならない。
# 大きくするには、題字にだけ広い幅を与えるしかない。
# 外側の余白。1200px に対して 74px（6.2%）は詰まって見えたので広げた。
MARGIN = 92

# 行と行のあいだ。すべて基準サイズに対する倍率で持つ。
# 数値を直接書くと、文字を大きくしたときに間隔だけ取り残される。
GAP = {
    "logo_hero": 0.66,   # 題字 → 大見出し
    "hero_sub": 0.62,    # 大見出し → 説明（前は 0.34 で詰まっていた）
    "sub_line": 1.52,    # 説明の行送り（sub の大きさに対する倍率）
    "sub_rule": 0.66,    # 説明 → 金の線
    "rule_foot": 0.34,   # 金の線 → 最下行
}


def fit_scale(column: int) -> float:
    """列の幅に収まる範囲で、いちばん大きい基準サイズを返す。

    比率は RATIO で固定してあるので、返す値ひとつで全体の大きさが決まる。
    目分量で数値を足すのではなく、実際のフォントで測って決める。
    """
    base = 40.0
    while base < 140:
        nxt = base + 1
        widths = [
            *(font(SERIF, round(nxt * RATIO["hero"]), 600).getlength(t) for t in HERO),
            *(font(SANS, round(nxt * RATIO["sub"]), 400).getlength(t) for t in SUB_LINES),
            font(SANS, round(nxt * RATIO["foot"]), 600).getlength(FOOT),
        ]
        if max(widths) > column:
            break
        base = nxt
    return base


# 背景の明るさの上限。白文字(237)との差がこれだけ要る、という基準。
BODY_CEILING = 117   # 白い本文。いちばん厳しい
LOGO_CEILING = 155   # 題字。字が大きく太く、それ自体が光っているので少し緩くてよい


def tune_pool(canvas: Image.Image, box, ceiling: int) -> tuple[Image.Image, int]:
    """その範囲の文字が読める範囲で、いちばん薄い暗がりを敷く。

    濃くすれば必ず読めるが、それでは背景の絵が死ぬ。
    案09（水玉の星空）を選んだのに全体が真っ黒では意味がない。

    暗がりは**文字が乗る範囲にだけ**敷く。1枚で画面全体を覆うと、
    立ち絵まわりの星まで一緒にくすむ。
    """
    for alpha in range(0, 240, 12):
        test = text_pool(canvas, box, alpha) if alpha else canvas
        gray = np.asarray(test.convert("L"), dtype=float)
        if gray[box[1]:box[3], box[0]:box[2]].max() <= ceiling:
            return test, alpha
    return text_pool(canvas, box, 240), 240


def build(mode: str = "art", bg: Path | None = None) -> Image.Image:
    """mode: art=立ち絵 / card=立ち絵＋行カード / screen=実画面"""
    with_card = mode == "card"
    if bg is not None:
        canvas = fill_crop(Image.open(bg).convert("RGB")).convert("RGBA")
    else:
        canvas = fill_crop(Image.open(DEFAULT_BG).convert("RGB")).convert("RGBA")
    raw = canvas.copy()

    x0 = MARGIN

    # 題字は上部で幅いっぱい。字そのものの高さで指定する
    logo_ink_h = round((W - MARGIN * 2) / logo_aspect())

    # 題字の位置 → 立ち絵の高さ → 列の幅 → 文字の大きさ → 塊の高さ → 題字の位置
    # と一周するので、数回まわして落ち着かせる。
    obj_aspect = screen_aspect() if mode == "screen" else 1166 / 1424
    art_h = 440
    for _ in range(4):
        art_w = round(obj_aspect * art_h)
        art_x = (W - MARGIN + 44) - art_w
        column = art_x - x0 - 44          # 絵との間にも余白を取る

        base = fit_scale(column)
        sz = {k: round(base * r) for k, r in RATIO.items()}
        line_h = round(sz["hero"] * 1.32)
        sub_h = round(sz["sub"] * GAP["sub_line"])

        block = (
            line_h * len(HERO)
            + round(base * GAP["hero_sub"])
            + sub_h * (len(SUB_LINES) - 1) + sz["sub"]
            + round(base * GAP["sub_rule"])
            + round(base * GAP["rule_foot"])
            + sz["foot"]
        )

        # 題字と本文は「ひとつのまとまり」。間隔は文字の大きさから決める。
        #
        # 以前は題字の下の残り空間の真ん中に本文を置いていた。上下は揃うが、
        # 題字と本文の間に95pxの穴が空き、題字だけが浮いて見えていた。
        # 近いものは近くに置く。余りは下に逃がす。
        gap = round(base * GAP["logo_hero"])
        slack = max(H - (logo_ink_h + gap + block), 0)

        logo_top = round(slack * 0.42)    # 下をやや広くする（目で見た釣り合い）
        logo_bottom = logo_top + logo_ink_h
        top = logo_bottom + gap

        art_h = (H - 22) - (logo_bottom + 28)

    # 暗がりは2か所に分ける。1枚で全面を覆うと立ち絵まわりの星までくすむ。
    canvas = scrim(raw, 55)
    canvas, a_logo = tune_pool(canvas, (x0, logo_top, W - MARGIN, logo_bottom),
                               LOGO_CEILING)
    canvas, a_body = tune_pool(canvas, (x0, top, x0 + column, top + block),
                               BODY_CEILING)
    print(f"  題字の字の高さ={logo_ink_h}  見出し={sz['hero']}  "
          f"小見出し={sz['sub']}  最下行={sz['foot']}  "
          f"暗がり 題字={a_logo} 本文={a_body}")
    print(f"  題字の下端={logo_bottom}  本文の上端={top}  あいだ={top - logo_bottom}px（前は95px）")

    place = put_screen if mode == "screen" else put_art
    canvas = place(canvas, height=art_h, right=W - MARGIN + 44, bottom=H - 22)
    put_logo(canvas, MARGIN, logo_top, logo_ink_h)

    d = ImageDraw.Draw(canvas)

    # 上から順に積む。間隔は GAP に集約してあるので、ここでは足すだけ。
    y = top
    fh = font(SERIF, sz["hero"], 600)
    for i, line in enumerate(HERO):
        d.text((x0, y), line, font=fh, fill=INK)
        if i < len(HERO) - 1:
            y += line_h
    y += sz["hero"] + round(base * GAP["hero_sub"])

    fs = font(SANS, sz["sub"], 400)
    for i, line in enumerate(SUB_LINES):
        d.text((x0, y), line, font=fs, fill=INK2)
        if i < len(SUB_LINES) - 1:
            y += sub_h
    y += sz["sub"] + round(base * GAP["sub_rule"])

    if with_card:
        canvas = sample_card(canvas, x0, y, min(column, 580))
    else:
        d.line([(x0, y), (x0 + round(column * 0.50), y)], fill=GOLD + (110,), width=2)
        d.text((x0, y + round(base * GAP["rule_foot"])),
               FOOT, font=font(SANS, sz["foot"], 600), fill=GOLD)

    return canvas


def main() -> int:
    if not Path(SERIF).exists():
        print(f"フォントがありません: {SERIF}")
        return 1

    global W, H

    # (出力名, 中身, 大きさ)
    #
    # ogp だけ 1200x628。X のカードは横縦比 1.91:1 に切られるので、
    # 16:9 のまま渡すと上下が削られて題字が欠ける。専用に組み直す。
    jobs = [
        ("promo_a", "art", (1200, 675)),
        ("promo_b", "card", (1200, 675)),
        ("promo_c", "screen", (1200, 675)),
        ("ogp", "art", (1200, 628)),
    ]

    for name, mode, size in jobs:
        W, H = size
        out = ROOT / "assets_raw" / f"{name}.jpg"
        img = build(mode).convert("RGB")
        img.save(out, "JPEG", quality=90, optimize=True)
        print(f"{out.relative_to(ROOT).as_posix()}  {W}x{H}  {out.stat().st_size // 1024}KB")

        # タイムラインでの見え方を必ず作る。作って終わりにしない。
        sim = img.resize((500, round(500 * H / W)), Image.LANCZOS)
        simp = ROOT / "assets_raw" / "shots" / f"_{name}_timeline.png"
        simp.parent.mkdir(parents=True, exist_ok=True)
        sim.save(simp)
        print(f"  縮小確認用: {simp.relative_to(ROOT).as_posix()}  {sim.size}")
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        os.environ["PYTHONIOENCODING"] = "utf-8"
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    raise SystemExit(main())
