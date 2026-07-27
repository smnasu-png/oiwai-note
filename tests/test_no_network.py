"""「データをどこにも送らない」を機械的に担保する。

お友達やリスナーさんの誕生日は他人の個人情報。それを預からない設計にした
以上、口約束ではなくテストで縛る。あとから解析タグや CDN が紛れ込んでも
ここで止まる。
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

# 出荷するファイルだけを見る（tests/ tools/ assets_raw/ は配らない）
SHIPPED = sorted(
    [ROOT / "index.html", ROOT / "app.css", ROOT / "sw.js", ROOT / "manifest.webmanifest"]
    + list((ROOT / "js").rglob("*.js"))
)

# SVG の名前空間 URL は識別子であって取得先ではない（ブラウザは絶対に取りに行かない）
ALLOWED_URLS = {"http://www.w3.org/2000/svg"}

# 利用者がタップして飛ぶ「行き先」。アプリがデータを取りに行く先ではないので別扱い。
# 押すまで何も起きず、押した時点で相手のプロフィールを開くだけ。
# ただし組み立て場所を1か所に固定して、view や css に URL が散らないようにする。
LINK_ORIGINS = {
    "https://x.com/",
    "https://www.youtube.com/@",
    "https://www.twitch.tv/",
}
LINK_ORIGINS_FILE = "model.js"

# X や Discord のカード（OGP）だけは絶対URLでないとクローラーが読めない。
# これは通信ではなく「代表画像はここ」という表示用の記述で、行き先も自サイト自身。
# それでも穴には違いないので、**自サイトのドメインを index.html でだけ**許す。
# 外部スクリプト・外部スタイルは別テストで引き続き全面禁止のまま。
SITE_ORIGIN = "https://hapikare.tereko-nasu.workers.dev"
SITE_ORIGIN_FILE = "index.html"

SENDERS = ["XMLHttpRequest", "sendBeacon", "WebSocket", "EventSource", "importScripts"]


def _sources(exclude_sw: bool = False):
    for path in SHIPPED:
        if exclude_sw and path.name == "sw.js":
            continue
        yield path, path.read_text(encoding="utf-8")


def test_there_is_something_to_check():
    """出荷ファイルの収集が壊れて 0 件になり、全部素通りするのを防ぐ。"""
    assert len(SHIPPED) >= 8, f"出荷ファイルが少なすぎる: {[p.name for p in SHIPPED]}"


@pytest.mark.parametrize("banned", SENDERS)
def test_no_sending_apis_anywhere(banned):
    hits = [p.name for p, src in _sources() if banned in src]
    assert not hits, f"{banned} が使われている: {hits}"


def test_only_the_service_worker_may_call_fetch():
    """sw.js の fetch はオフライン用。それ以外のファイルは通信しない。"""
    hits = [p.name for p, src in _sources(exclude_sw=True) if re.search(r"\bfetch\s*\(", src)]
    assert not hits, f"sw.js 以外で fetch が使われている: {hits}"


def test_no_external_urls_in_shipped_files():
    """CDN・Google Fonts・解析タグの混入を止める。フォントはシステムフォントで賄う。

    SNS リンクの行き先だけは例外だが、それも model.js の中だけに限る。
    """
    found = {}
    for path, src in _sources():
        urls = set(re.findall(r"https?://[A-Za-z0-9][A-Za-z0-9.-]*[^\s\"'()]*", src)) - ALLOWED_URLS
        if path.name == LINK_ORIGINS_FILE:
            urls -= LINK_ORIGINS
        if path.name == SITE_ORIGIN_FILE:
            urls = {u for u in urls if not u.startswith(SITE_ORIGIN)}
        if urls:
            found[path.name] = sorted(urls)
    assert not found, f"外部URLが混入している: {found}"


def test_site_origin_is_only_used_for_the_card():
    """自サイトのURLを許した穴が、別の用途に広がっていないことを確かめる。

    許可しているのは「カードの表示用の記述」だけ。src や href に回されたら、
    そこから読み込みが起きるので止める。
    """
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    for line in html.splitlines():
        if SITE_ORIGIN not in line:
            continue
        assert re.search(r'<meta\s[^>]*(property="og:|name="twitter:)', line), (
            f"自サイトURLが meta の og:/twitter: 以外で使われている: {line.strip()[:90]}"
        )


def test_the_card_image_exists_and_is_the_right_shape():
    """カード画像が実在し、X が求める横縦比になっていること。

    1.91:1 から外れると上下を切られ、題字が欠けたカードが出回る。
    出したあとで気づいても、X 側にキャッシュが残って直しづらい。
    """
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    m = re.search(r'property="og:image"\s+content="([^"]+)"', html)
    assert m, "og:image が無い"

    url = m.group(1)
    assert url.startswith(f"{SITE_ORIGIN}/"), f"og:image が自サイトを指していない: {url}"

    path = ROOT / url[len(SITE_ORIGIN) + 1:]
    assert path.exists(), f"og:image のファイルが無い: {path}"

    declared = {
        key: int(re.search(rf'property="og:image:{key}"\s+content="(\d+)"', html).group(1))
        for key in ("width", "height")
    }

    from PIL import Image
    with Image.open(path) as im:
        assert im.size == (declared["width"], declared["height"]), (
            f"og:image の実寸 {im.size} と宣言 {tuple(declared.values())} が違う"
        )
        ratio = im.width / im.height
    assert 1.85 <= ratio <= 1.95, f"カードの横縦比が 1.91:1 から外れている: {ratio:.2f}"


def test_link_destinations_live_in_one_place_only():
    """行き先の URL を view や css に直書きさせない。増えたら model.js に足す。"""
    strays = {}
    for path, src in _sources():
        if path.name == LINK_ORIGINS_FILE:
            continue
        hits = [origin for origin in LINK_ORIGINS if origin in src]
        if hits:
            strays[path.name] = hits
    assert not strays, f"リンクの行き先が {LINK_ORIGINS_FILE} の外にある: {strays}"


def test_links_are_built_through_the_checked_helper():
    """href に生の入力を差し込まないこと。

    利用者が入れた文字列がそのまま href になると、javascript: を貼るだけで
    自分のアプリを乗っ取れてしまう。組み立ては handleUrl を必ず通す。
    """
    model = (ROOT / "js" / "model.js").read_text(encoding="utf-8")
    assert "export function handleUrl" in model, "handleUrl が無い"

    # 利用者が入れた文字列は handles にしか入らない。それが href に流れる箇所だけを見る。
    # タブバーのような内部リンク（#/home）は対象外。
    risky = re.compile(r"""href="\$\{[^}]*\b(handle|handles|value|url)\b""", re.I)

    for path, src in _sources(exclude_sw=True):
        if path.suffix != ".js" or path.name == LINK_ORIGINS_FILE:
            continue
        for number, line in enumerate(src.splitlines(), 1):
            if not risky.search(line):
                continue
            assert "handleUrl" in src, (
                f"{path.name}:{number} が入力値を href に入れているのに "
                f"handleUrl を通していない: {line.strip()[:80]}"
            )


def test_no_external_script_or_stylesheet_tags():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"<script[^>]+src=[\"']https?:", html)
    assert not re.search(r"<link[^>]+href=[\"']https?:", html)


def test_no_inline_script_in_html():
    """CSP を default-src 'self' のまま保つため、実行コードは外部ファイルに置く。

    text/template（記念日の行を増やすための雛形）は実行されないので対象外。
    """
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    for tag in re.findall(r"<script\b[^>]*>", html):
        assert "src=" in tag or "text/template" in tag, f"インラインスクリプト: {tag}"
