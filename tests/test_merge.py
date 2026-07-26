"""取り込みの「合体」ルール。

スマホと PC の両方で使っていて、それぞれに別の人を登録した、という状況を
壊さずに混ぜる。ここを間違えると人が消えるので、名前が同じでも勝手に
統合しない（安全側に倒す）。
"""
from __future__ import annotations

import pytest


def person(pid, name, updated, annivs=None):
    return {
        "id": pid,
        "name": name,
        "updatedAt": updated,
        "archived": False,
        "care": {},
        "anniversaries": annivs if annivs is not None else [],
    }


def doc(people, **settings):
    base = {"leadDays": 7, "defaultLeapPolicy": "feb28"}
    base.update(settings)
    return {"schemaVersion": 1, "settings": base, "people": people}


def test_people_only_on_one_side_are_all_kept(js_merge):
    current = doc([person("p1", "みかん", "2026-07-01T00:00:00Z")])
    incoming = doc([person("p2", "そらの", "2026-07-02T00:00:00Z")])
    got = js_merge("mergeDocs", current, incoming)
    assert sorted(p["name"] for p in got["doc"]["people"]) == ["そらの", "みかん"]


def test_same_id_keeps_the_newer_record(js_merge):
    current = doc([person("p1", "ふるい名前", "2026-07-01T00:00:00Z")])
    incoming = doc([person("p1", "あたらしい名前", "2026-07-20T00:00:00Z")])
    got = js_merge("mergeDocs", current, incoming)
    assert [p["name"] for p in got["doc"]["people"]] == ["あたらしい名前"]


def test_same_id_does_not_downgrade_to_an_older_record(js_merge):
    """古い端末から取り込んでも、新しい編集を巻き戻さない。"""
    current = doc([person("p1", "あたらしい名前", "2026-07-20T00:00:00Z")])
    incoming = doc([person("p1", "ふるい名前", "2026-07-01T00:00:00Z")])
    got = js_merge("mergeDocs", current, incoming)
    assert [p["name"] for p in got["doc"]["people"]] == ["あたらしい名前"]


def test_same_name_with_different_ids_stays_two_people(js_merge):
    """「みかん」が2人いることは現実にある。勝手に統合して失うより残す。"""
    current = doc([person("p1", "みかん", "2026-07-01T00:00:00Z")])
    incoming = doc([person("p2", "みかん", "2026-07-02T00:00:00Z")])
    got = js_merge("mergeDocs", current, incoming)
    assert len(got["doc"]["people"]) == 2
    assert got["report"]["sameName"] == ["みかん"]


def test_settings_of_the_device_being_imported_into_win(js_merge):
    """移行で前倒し日数などが勝手に変わらないようにする。"""
    current = doc([], leadDays=14)
    incoming = doc([], leadDays=3)
    got = js_merge("mergeDocs", current, incoming)
    assert got["doc"]["settings"]["leadDays"] == 14


def test_report_counts_what_happened(js_merge):
    """黙って成功したことにしない。何が起きたか必ず伝える。"""
    current = doc([
        person("p1", "そのまま", "2026-07-01T00:00:00Z"),
        person("p2", "こうしんされる", "2026-07-01T00:00:00Z"),
    ])
    incoming = doc([
        person("p2", "こうしんされる（新）", "2026-07-20T00:00:00Z"),
        person("p3", "ついか", "2026-07-20T00:00:00Z"),
    ])
    got = js_merge("mergeDocs", current, incoming)
    assert got["report"]["added"] == 1
    assert got["report"]["updated"] == 1
    assert got["report"]["unchanged"] == 1


def test_missing_updated_at_is_treated_as_oldest(js_merge):
    """手で編集した JSON を取り込んでも落ちないこと。"""
    current = doc([person("p1", "いまの", "2026-07-10T00:00:00Z")])
    incoming = doc([{"id": "p1", "name": "日付なし", "anniversaries": []}])
    got = js_merge("mergeDocs", current, incoming)
    assert [p["name"] for p in got["doc"]["people"]] == ["いまの"]


def test_merge_does_not_mutate_the_inputs(js_merge):
    """呼び出し側の現在データを壊さない。失敗しても巻き戻せる前提を守る。"""
    current = doc([person("p1", "みかん", "2026-07-01T00:00:00Z")])
    incoming = doc([person("p1", "べつ", "2026-07-20T00:00:00Z")])
    got = js_merge("mergeCheck", current, incoming)
    assert got["currentUntouched"] is True
