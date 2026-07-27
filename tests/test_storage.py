"""js/storage.js — 保存・読み込み・退避。

localStorage は Node に無いので、保存先を差し替えられる形（createStorage に
backend を渡す）にしてある。バグが出るのは「壊れた入力で既存データまで失う」
経路なので、そこを重点的に固める。
"""
from __future__ import annotations

import json

import pytest

from conftest import JsError

KEY = "oiwai:v1:data"
BAK = "oiwai:v1:data.bak"


def test_load_on_a_fresh_device_returns_an_empty_document(js_storage, js_model):
    got = js_storage("loadFrom", {})
    assert got["error"] is None
    assert got["doc"]["people"] == []
    assert got["doc"]["schemaVersion"] == js_model.get("SCHEMA_VERSION")


def test_save_then_load_round_trips(js_storage):
    doc = js_storage("saveTo", {}, _doc_with_one_person())
    got = js_storage("loadFrom", doc["backend"])
    assert got["error"] is None
    assert [p["name"] for p in got["doc"]["people"]] == ["みかん"]


def test_load_never_throws_on_corrupted_data(js_storage):
    """アプリが起動できなくなるのが最悪なので、壊れていても空で立ち上げる。"""
    got = js_storage("loadFrom", {KEY: "{ これは JSON ではない"})
    assert got["doc"]["people"] == []
    assert isinstance(got["error"], str) and got["error"]


def test_corrupted_data_is_kept_not_overwritten(js_storage):
    """壊れた本体を黙って捨てない。手で救出できる可能性を残す。"""
    broken = "{ これは JSON ではない"
    got = js_storage("loadFrom", {KEY: broken})
    assert got["rescued"] == broken


def test_save_snapshots_the_previous_value_first(js_storage):
    """保存中に落ちても1世代前に戻れるようにする。"""
    before = json.dumps({"schemaVersion": 1, "settings": {}, "people": []})
    result = js_storage("saveTo", {KEY: before}, _doc_with_one_person())
    assert result["backend"][BAK] == before


def test_load_reports_data_from_a_newer_app_instead_of_starting_empty(js_storage):
    """新しすぎるデータは「壊れている」ではなく「アプリが古い」と伝える。"""
    future = json.dumps({"schemaVersion": 999, "settings": {}, "people": []})
    got = js_storage("loadFrom", {KEY: future})
    assert "アプリを更新" in got["error"]
    assert got["rescued"] == future


# --- 取り込み（文字で貼り付けたデータの検証） ---

def test_parse_doc_accepts_a_valid_export(js_storage):
    text = json.dumps(_doc_with_one_person())
    assert [p["name"] for p in js_storage("parseDoc", text)["people"]] == ["みかん"]


@pytest.mark.parametrize(
    "text, because",
    [
        ("これはただの文章です", "JSON ですらない"),
        ("[]", "配列が来た"),
        ('{"people": []}', "バージョン情報が無い"),
        ('{"schemaVersion": 999, "people": []}', "新しすぎる"),
    ],
)
def test_parse_doc_rejects_bad_input(js_storage, text, because):
    with pytest.raises(JsError) as e:
        js_storage("parseDoc", text)
    assert "はぴはぴカレンダー" in str(e.value), f"{because} を固有のメッセージで弾いていない"


def test_failed_import_leaves_existing_data_untouched(js_storage):
    """検証を全部通ってから保存する。書きかけで失敗して両方失う状態を作らない。"""
    before = json.dumps(_doc_with_one_person())
    result = js_storage("importInto", {KEY: before}, "こわれた入力")
    assert result["ok"] is False
    assert isinstance(result["error"], str) and result["error"]
    # JS 側が実際に持っていた保存先を返させて、書き換わっていないことを見る
    assert result["backend"][KEY] == before


def test_successful_import_snapshots_the_previous_data(js_storage):
    """取り込みは事故が起きやすいので、1世代だけ巻き戻せるようにする。"""
    before = json.dumps({"schemaVersion": 1, "settings": {}, "people": []})
    result = js_storage("importInto", {KEY: before}, json.dumps(_doc_with_one_person()))
    assert result["ok"] is True
    assert result["backend"]["oiwai:v1:data.pre-import"] == before
    assert "みかん" in result["backend"][KEY]


def _doc_with_one_person():
    return {
        "schemaVersion": 1,
        "settings": {"leadDays": 7, "defaultLeapPolicy": "feb28"},
        "people": [
            {
                "id": "p_1",
                "name": "みかん",
                "kind": "vtuber",
                "archived": False,
                "anniversaries": [
                    {"id": "a_1", "type": "birthday", "month": 6, "day": 5, "year": None}
                ],
            }
        ],
    }
