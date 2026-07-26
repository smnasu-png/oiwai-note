"""画面のスクリーンショットを撮る（見た目の確認用）。

  python tools/shoot.py                    # 既定の4画面
  python tools/shoot.py --width 390        # 端末幅を変える

数値を測るだけでは「小さすぎる」「詰まって見える」が分からないので、
見た目を変えたら必ずこれで現物を見る。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets_raw" / "shots"

BASE = "http://localhost:8791"

SCREENS = [
    ("home", "#/home"),
    ("people", "#/people"),
    ("calendar", "#/calendar"),
    ("edit", "#/person/p1"),
]

# 見た目を確かめるための仮データ（実データは使わない）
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
            "tags": ["同期", "コラボ済"], "archived": False,
            "care": {
                "callName": "みかんちゃん", "callNote": "配信中はフルネームNG",
                "ngTopics": ["前世", "年齢"], "okTopics": ["猫", "ホラゲ"],
                "activeHours": "latenight", "contactStyle": "DMは可", "note": "",
                "likes": ["紅茶", "シルバニア"],
            },
            "handles": [
                {"platform": "x", "value": "@mikan_vt"},
                {"platform": "youtube", "value": "@mikanch"},
            ],
            "anniversaries": [{
                "id": "a1", "type": "birthday", "month": 7, "day": 27, "year": 2002,
                "leapPolicy": "feb28", "lastCelebratedYear": None, "hidden": False,
                "leadDaysOverride": None, "note": "去年は切り抜きを作った",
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
            "id": "p3", "name": "ぽんずさん", "kana": "ぽんず", "kind": "mama",
            "tags": [], "archived": False,
            "care": {"callName": "ぽんずさん", "ngTopics": []},
            "anniversaries": [{
                "id": "a3", "type": "birthday", "month": 8, "day": 20, "year": None,
                "leapPolicy": "feb28", "lastCelebratedYear": None, "hidden": False,
                "leadDaysOverride": None, "note": "",
            }],
        },
        {
            "id": "p4", "name": "すぎたさん", "kana": "すぎた", "kind": "vtuber",
            "tags": ["箱"], "archived": False,
            "care": {"callName": "すぎたさん", "ngTopics": ["身バレ"]},
            "anniversaries": [{
                "id": "a4", "type": "collab", "month": 7, "day": 3, "year": 2024,
                "leapPolicy": "feb28", "lastCelebratedYear": None, "hidden": False,
                "leadDaysOverride": None, "note": "",
            }],
        },
    ],
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--width", type=int, default=390, help="端末幅（既定はiPhone相当）")
    ap.add_argument("--height", type=int, default=844)
    ap.add_argument("--full", action="store_true", help="画面全体を縦に長く撮る")
    args = ap.parse_args()

    from playwright.sync_api import sync_playwright

    OUT.mkdir(parents=True, exist_ok=True)
    made = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(
            viewport={"width": args.width, "height": args.height},
            device_scale_factor=2,
        )
        page = ctx.new_page()

        # 先に localStorage を仕込むため一度開く
        page.goto(f"{BASE}/", wait_until="domcontentloaded")
        page.evaluate("d => localStorage.setItem('oiwai:v1:data', d)", json.dumps(SEED))

        for name, hash_route in SCREENS:
            # 同じ URL からハッシュだけ変えても再読込されず、起動処理が走らない。
            # クエリを毎回変えて必ずページごと読み直させる。
            page.goto(f"{BASE}/?s={name}{hash_route}", wait_until="domcontentloaded")
            page.wait_for_timeout(700)
            path = OUT / f"{args.width}_{name}.png"
            page.screenshot(path=str(path), full_page=args.full)
            made.append(f"{path.name} ({path.stat().st_size // 1024}KB)")

        browser.close()

    print("\n".join(made))
    print(f"-> {OUT}")
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        os.environ["PYTHONIOENCODING"] = "utf-8"
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    raise SystemExit(main())
