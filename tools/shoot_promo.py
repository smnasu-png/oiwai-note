"""宣伝画像に載せる用の、実画面のスクリーンショットを撮る。

  python tools/shoot_promo.py

出力: assets_raw/shots/promo_screen.png

## 通常の shoot.py と分けている理由

shoot.py の仮データには「前世」「年齢」が入っている。触れない話題の機能を
確かめるためのデータなので、動作確認にはそれが必要だが、**宣伝画像に写すと
「他人の地雷を記録するアプリ」に見える**。人に見せる用は当たり障りのない
データで撮る。

サーバーは自前で立てる。ポートは空きを自動で選ぶ。
"""
from __future__ import annotations

import contextlib
import functools
import http.server
import json
import os
import socket
import socketserver
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets_raw" / "shots" / "promo_screen.png"

WIDTH, HEIGHT = 390, 844

# 人に見せる用の仮データ。触れない話題は入れない。
SEED = {
    "schemaVersion": 1,
    "settings": {
        "leadDays": 7,
        "defaultLeapPolicy": "feb28",
        "lastBackupAt": "2026-07-27T00:00:00+09:00",
        "sortMode": "soon",
    },
    "people": [
        {
            "id": "p1", "name": "みかんちゃん", "kana": "みかん", "kind": "vtuber",
            "tags": ["同期"], "archived": False,
            "care": {
                "callName": "みかんちゃん", "callNote": "",
                "ngTopics": [], "okTopics": ["猫", "ホラゲ"],
                "activeHours": "latenight", "contactStyle": "", "note": "",
                "likes": ["紅茶"],
            },
            "handles": [{"platform": "x", "value": "@mikan_vt"}],
            "anniversaries": [{
                "id": "a1", "type": "birthday", "month": 7, "day": 27, "year": 2002,
                "leapPolicy": "feb28", "lastCelebratedYear": None, "hidden": False,
                "leadDaysOverride": None, "note": "",
            }],
        },
        {
            "id": "p2", "name": "そらのさん", "kana": "そらの", "kind": "vtuber",
            "tags": ["同期"], "archived": False,
            "care": {"callName": "そらのさん", "ngTopics": [], "activeHours": "night"},
            "anniversaries": [{
                "id": "a2", "type": "debut", "month": 7, "day": 30, "year": 2023,
                "leapPolicy": "feb28", "lastCelebratedYear": None, "hidden": False,
                "leadDaysOverride": None, "note": "",
            }],
        },
        {
            "id": "p3", "name": "ぽんずさん", "kana": "ぽんず", "kind": "listener",
            "tags": [], "archived": False,
            "care": {"callName": "ぽんずさん", "ngTopics": []},
            "anniversaries": [{
                "id": "a3", "type": "birthday", "month": 8, "day": 3, "year": None,
                "leapPolicy": "feb28", "lastCelebratedYear": None, "hidden": False,
                "leadDaysOverride": None, "note": "",
            }],
        },
        {
            "id": "p4", "name": "すぎたさん", "kana": "すぎた", "kind": "vtuber",
            "tags": [], "archived": False,
            "care": {"callName": "すぎたさん", "ngTopics": []},
            "anniversaries": [{
                "id": "a4", "type": "costume", "month": 8, "day": 14, "year": 2024,
                "leapPolicy": "feb28", "lastCelebratedYear": None, "hidden": False,
                "leadDaysOverride": None, "note": "",
            }],
        },
    ],
}


def free_port() -> int:
    with contextlib.closing(socket.socket()) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main() -> int:
    from playwright.sync_api import sync_playwright

    port = free_port()
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    socketserver.TCPServer.allow_reuse_address = True
    server = socketserver.TCPServer(("127.0.0.1", port), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"
    print(f"サーバー: {base}")

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(
                viewport={"width": WIDTH, "height": HEIGHT},
                device_scale_factor=2,
            )
            page = ctx.new_page()
            page.goto(f"{base}/", wait_until="domcontentloaded")
            page.evaluate("d => localStorage.setItem('oiwai:v1:data', d)", json.dumps(SEED))
            page.goto(f"{base}/?promo#/home", wait_until="domcontentloaded")
            page.wait_for_timeout(900)

            # 「はじめに」の案内が画面を占領するので閉じる。
            # ここにも「触れない話題」の説明文が出るため、宣伝画像には出さない。
            close = page.get_by_role("button", name="閉じる")
            if close.count():
                close.first.click()
                page.wait_for_timeout(500)

            OUT.parent.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(OUT))
            browser.close()
    finally:
        server.shutdown()

    print(f"{OUT.relative_to(ROOT).as_posix()}  {OUT.stat().st_size // 1024}KB")
    print("触れない話題（前世・年齢）は入れていません")
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        os.environ["PYTHONIOENCODING"] = "utf-8"
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    raise SystemExit(main())
