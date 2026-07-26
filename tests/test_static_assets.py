"""PWA の骨組みを静的に検査する（Node 不要）。

ここが壊れても画面上は普通に見えてしまい、iPhone に入れた時に初めて
「アイコンが白い」「オフラインで白画面」と分かる。気づくのが遅いので
機械的に縛る。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "manifest.webmanifest"
INDEX = ROOT / "index.html"
SW = ROOT / "sw.js"


@pytest.fixture(scope="module")
def manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def index_html():
    return INDEX.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def sw_js():
    return SW.read_text(encoding="utf-8")


# --- manifest ---

def test_manifest_is_valid_json_with_the_required_fields(manifest):
    for key in ("name", "short_name", "start_url", "scope", "display", "icons"):
        assert key in manifest, f"manifest に {key} がない"


def test_display_is_standalone(manifest):
    """これが無いとホーム画面から開いてもアドレスバーが出て「アプリ」にならない。"""
    assert manifest["display"] == "standalone"


@pytest.mark.parametrize("key", ["start_url", "scope"])
def test_start_url_and_scope_are_relative(manifest, key):
    """"/" 始まりだとサブパス配信で全崩壊する。ZIP 配布でも壊れる。"""
    value = manifest[key]
    assert not value.startswith("/"), f"{key} が絶対パス: {value}"
    assert value.startswith("."), f"{key} は './' 始まりにする: {value}"


def test_every_manifest_icon_actually_exists(manifest):
    for icon in manifest["icons"]:
        assert not icon["src"].startswith("/"), f"アイコンが絶対パス: {icon['src']}"
        path = ROOT / icon["src"].lstrip("./")
        assert path.exists(), f"manifest が指すアイコンが無い: {icon['src']}"


def test_a_maskable_icon_is_provided(manifest):
    """Android は端末ごとに違う形で切り抜くので maskable が要る。"""
    purposes = " ".join(i.get("purpose", "") for i in manifest["icons"])
    assert "maskable" in purposes


# --- index.html ---

@pytest.mark.parametrize(
    "needle, why",
    [
        ('rel="manifest"', "manifest を読んでいない"),
        ('rel="apple-touch-icon"', "iOS のホーム画面アイコンが白くなる"),
        ('name="apple-mobile-web-app-capable"', "古い iOS で全画面にならない"),
        ("viewport-fit=cover", "下タブがホームバーに被る"),
        ("initial-scale=1", "スマホで表示倍率がずれる"),
    ],
)
def test_index_html_has_the_pwa_essentials(index_html, needle, why):
    assert needle in index_html, why


def test_index_html_declares_a_content_security_policy(index_html):
    assert "Content-Security-Policy" in index_html
    assert "default-src 'self'" in index_html


@pytest.mark.parametrize(
    "scheme, why",
    [
        ("data:", "縮小した登録アイコンを data URL で表示できなくなる"),
        ("blob:", "選んだ画像ファイルの読み込みがブロックされ、登録アイコンが設定できなくなる"),
    ],
)
def test_csp_allows_local_image_sources(index_html, scheme, why):
    """CSP で画像が止まると、エラーが画面に出ないまま機能だけ死ぬことがある。

    実際に blob: の許可漏れで、画像を選んでも何も起きない状態になった。
    """
    csp = re.search(r'Content-Security-Policy" content="([^"]+)"', index_html)
    assert csp, "CSP が読み取れない"
    img_src = re.search(r"img-src([^;]+)", csp.group(1))
    assert img_src, "img-src が指定されていない"
    assert scheme in img_src.group(1), why


# --- sw.js ---

def _precache_entries(sw_source: str) -> list[str]:
    block = re.search(r"const PRECACHE = \[(.*?)\];", sw_source, re.S)
    assert block, "sw.js に PRECACHE の配列が見つからない"
    return re.findall(r'"([^"]+)"', block.group(1))


def test_every_precached_file_exists(sw_js):
    """1つでも実在しないと addAll() ごと失敗し、SW が入らずオフラインで白画面になる。"""
    missing = []
    for entry in _precache_entries(sw_js):
        if entry == "./":
            continue
        if not (ROOT / entry.lstrip("./")).exists():
            missing.append(entry)
    assert not missing, f"PRECACHE に実在しないファイル: {missing}"


def test_precache_covers_every_shipped_script(sw_js):
    """js/ にファイルを足して PRECACHE に入れ忘れると、オフラインで動かなくなる。"""
    listed = set(_precache_entries(sw_js))
    for path in sorted((ROOT / "js").rglob("*.js")):
        rel = "./" + path.relative_to(ROOT).as_posix()
        assert rel in listed, f"PRECACHE に入っていない: {rel}"


def test_precache_paths_are_relative(sw_js):
    for entry in _precache_entries(sw_js):
        assert not entry.startswith("/"), f"PRECACHE が絶対パス: {entry}"


def test_html_is_not_cache_first(sw_js):
    """HTML を cache-first にすると二度と更新できなくなる。最もやらかす箇所。"""
    assert "network-first" in sw_js or "fetch(request)" in sw_js
    assert "wantsHtml" in sw_js, "HTML と静的資産を出し分けていない"


def test_cache_name_is_versioned(sw_js):
    assert re.search(r'const CACHE = "oiwai-v\d+"', sw_js), "キャッシュ名に版が入っていない"


def test_old_caches_are_deleted_on_activate(sw_js):
    assert "caches.delete" in sw_js


@pytest.mark.parametrize(
    "pattern, what",
    [
        (r"""addEventListener\(\s*["']push""", "push イベントの購読"),
        (r"""addEventListener\(\s*["']notificationclick""", "通知クリックの処理"),
        (r"\.showNotification\s*\(", "通知の表示"),
        (r"new\s+Notification\s*\(", "通知の生成"),
        (r"\bpushManager\b", "プッシュ購読の管理"),
    ],
)
def test_service_worker_has_no_notification_code(sw_js, pattern, what):
    """通知はこのアプリの機能ではない。あとから紛れ込んでいないことを縛る。

    単語ではなく呼び出しの形で見る（説明文に push と書いただけで落ちないように）。
    """
    hit = re.search(pattern, sw_js)
    assert not hit, f"sw.js に{what}が入っている: {hit.group(0) if hit else ''}"
