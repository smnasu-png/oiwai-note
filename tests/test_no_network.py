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
    """CDN・Google Fonts・解析タグの混入を止める。フォントはシステムフォントで賄う。"""
    found = {}
    for path, src in _sources():
        urls = {u for u in re.findall(r"https?://[^\s\"'()]+", src) if u not in ALLOWED_URLS}
        if urls:
            found[path.name] = sorted(urls)
    assert not found, f"外部URLが混入している: {found}"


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
