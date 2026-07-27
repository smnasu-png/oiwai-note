"""js/model.js — スキーマ、記念日タイプ表、入力の検証、バージョン移行。

このアプリでいちばん壊してはいけないのは「利用者が入れたデータ」なので、
検証と移行は最初から作り込む。特に「新しいバージョンのデータを古いアプリで
黙って壊す」だけは初回から塞ぐ。
"""
from __future__ import annotations

import pytest

from conftest import JsError


# --- 記念日タイプ表: 新種を足すときの唯一の拡張点 ---

def test_anniv_types_has_the_documented_kinds(js_model):
    types = js_model.get("ANNIV_TYPES")
    assert set(types) == {
        "birthday", "debut", "firststream", "costume", "collab",
        "met", "joined", "milestone", "graduation", "custom",
    }


def test_anniv_types_entries_have_label_and_count_rule(js_model):
    types = js_model.get("ANNIV_TYPES")
    for key, spec in types.items():
        assert spec["label"], f"{key} に label がない"
        assert spec["count"] in {"age", "anniv"}, f"{key} の count が不正"


def test_birthday_counts_age_and_debut_counts_anniversaries(js_model):
    types = js_model.get("ANNIV_TYPES")
    assert types["birthday"]["count"] == "age"
    assert types["debut"]["count"] == "anniv"


# --- 日付の検証 ---

def anniv(month, day, year=None):
    return {"month": month, "day": day, "year": year}


@pytest.mark.parametrize(
    "a",
    [
        anniv(1, 1),
        anniv(12, 31),
        anniv(6, 30),
        anniv(2, 28),
        anniv(2, 29),              # ★年が未入力なら 2/29 は許可（閏年生まれで年は非公開）
        anniv(2, 29, 2024),        # 閏年の 2/29 は当然許可
        anniv(6, 5, 2002),
    ],
)
def test_validate_anniversary_accepts(js_model, a):
    assert js_model("validateAnniversary", a) is None


@pytest.mark.parametrize(
    "a, because",
    [
        (anniv(0, 5), "月が小さすぎる"),
        (anniv(13, 5), "月が大きすぎる"),
        (anniv(6, 0), "日が小さすぎる"),
        (anniv(4, 31), "4月は30日まで"),
        (anniv(6, 31), "6月は30日まで"),
        (anniv(2, 30), "2月は29日まで"),
        (anniv(2, 29, 2026), "2026年は閏年ではない"),
        (anniv(None, 5), "月が未入力"),
        (anniv(6, None), "日が未入力"),
    ],
)
def test_validate_anniversary_rejects(js_model, a, because):
    result = js_model("validateAnniversary", a)
    assert isinstance(result, str) and result, f"{because} のに通ってしまった"


# --- 空のドキュメント ---

def test_empty_doc_is_valid_and_versioned(js_model):
    doc = js_model("emptyDoc")
    assert doc["schemaVersion"] == js_model.get("SCHEMA_VERSION")
    assert doc["people"] == []
    assert doc["settings"]["leadDays"] == 7
    assert doc["settings"]["defaultLeapPolicy"] == "feb28"


# --- バージョン移行 ---

def test_migrate_passes_through_current_version(js_model):
    doc = js_model("emptyDoc")
    assert js_model("migrate", doc)["schemaVersion"] == js_model.get("SCHEMA_VERSION")


def test_migrate_refuses_data_from_a_newer_app(js_model):
    """古いアプリで新しいデータを開いて黙って壊す、が最悪の事故なので必ず拒否する。"""
    future = {"schemaVersion": 999, "settings": {}, "people": []}
    with pytest.raises(JsError) as e:
        js_model("migrate", future)
    assert "999" in str(e.value) or "新しい" in str(e.value)


@pytest.mark.parametrize(
    "broken, because",
    [
        ({"people": []}, "schemaVersion が無い"),
        ({"schemaVersion": 1}, "people が無い"),
        ({"schemaVersion": 1, "people": "ぜんぜん配列じゃない"}, "people が配列でない"),
        ({"schemaVersion": "1", "people": []}, "schemaVersion が数値でない"),
    ],
)
def test_migrate_rejects_malformed_documents(js_model, broken, because):
    with pytest.raises(JsError) as e:
        js_model("migrate", broken)
    # 「モジュールが無い」でも JsError は飛ぶので、それで素通りしないよう
    # migrate 自身が投げたメッセージであることまで確かめる。
    assert "はぴはぴカレンダー" in str(e.value), f"{because} を検出した固有のエラーになっていない"
