"""pytest から Node 経由で js/*.js の純関数を呼ぶための土台。

ロジックの正本は JS 側に1つだけ置き、期待値の正本は Python の parametrize 側に置く。
Node は「ビルドチェーン」ではなく「テスト時のインタプリタ」としてのみ使う
（package.json / node_modules は作らない）。
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
HARNESS = ROOT / "tests" / "harness.mjs"

# 保存された日時文字列を「その端末のローカル日付」に直す処理があるため、
# タイムゾーンを固定しないとテスト結果が実行環境で揺れる。想定利用者に合わせて
# 日本時間に固定する（アプリ自体は端末のローカル日付を正としてどこでも動く）。
NODE_ENV = {**os.environ, "TZ": "Asia/Tokyo"}


class JsError(RuntimeError):
    """JS 側が例外を投げたときに Python 側へ伝える。"""


def _run(module: Path, calls: list[dict]) -> list[dict]:
    if shutil.which("node") is None:
        pytest.skip("node が見つからないため JS ロジックのテストをスキップ")
    payload = json.dumps({"module": str(module), "calls": calls})
    proc = subprocess.run(
        ["node", str(HARNESS)],
        input=payload,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=NODE_ENV,
    )
    if proc.returncode != 0:
        raise JsError(f"harness failed (exit {proc.returncode}): {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def _unwrap(result: dict):
    if not result["ok"]:
        raise JsError(result["error"])
    return result["value"]


def _caller(module: Path):
    def call(fn: str, *args):
        (result,) = _run(module, [{"fn": fn, "args": list(args)}])
        return _unwrap(result)

    def get(name: str):
        """定数 export（ANNIV_TYPES 等）をそのまま読む。"""
        (result,) = _run(module, [{"get": name}])
        return _unwrap(result)

    call.get = get
    return call


@pytest.fixture(scope="session")
def js():
    """js/anniversary.js の関数を呼ぶ。 js("bucket", 3, 7) のように使う。"""
    return _caller(ROOT / "js" / "anniversary.js")


@pytest.fixture(scope="session")
def js_model():
    """js/model.js の関数を呼ぶ。"""
    return _caller(ROOT / "js" / "model.js")


@pytest.fixture(scope="session")
def js_avatars():
    """js/avatars.js の関数を呼ぶ。"""
    return _caller(ROOT / "js" / "avatars.js")


@pytest.fixture(scope="session")
def js_merge():
    """js/merge.js の関数を呼ぶ。"""
    return _caller(ROOT / "js" / "merge.js")


@pytest.fixture(scope="session")
def js_dom():
    """js/dom.js の関数を呼ぶ。"""
    return _caller(ROOT / "js" / "dom.js")


@pytest.fixture(scope="session")
def js_storage():
    """js/storage.js の関数を呼ぶ。保存先は plain object を backend として渡す。"""
    return _caller(ROOT / "js" / "storage.js")
