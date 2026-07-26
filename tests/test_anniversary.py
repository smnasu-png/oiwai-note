"""js/anniversary.js の日付ロジック。

設計原則（haishin-navi の deadline_engine.py から継承）:
時刻は呼び出し側から today を注入する。JS 側が new Date() を直呼びしないので、
どの日付でも決定論的にテストできる。today は {y, m, d} の整数三つ組。
"""
from __future__ import annotations

import pytest


@pytest.mark.parametrize(
    "year, expected",
    [
        (2024, True),   # 4 で割り切れる
        (2026, False),  # 割り切れない
        (2028, True),
        (1900, False),  # 100 で割り切れるが 400 で割り切れない
        (2000, True),   # 400 で割り切れる
        (2100, False),
    ],
)
def test_is_leap_year(js, year, expected):
    assert js("isLeapYear", year) is expected


def d(y, m, day):
    return {"y": y, "m": m, "d": day}


@pytest.mark.parametrize(
    "a, b, expected",
    [
        (d(2026, 7, 26), d(2026, 7, 26), 0),    # 同日
        (d(2026, 7, 26), d(2026, 7, 27), 1),    # 翌日
        (d(2026, 7, 26), d(2026, 7, 25), -1),   # 前日（負になる）
        (d(2026, 12, 31), d(2027, 1, 1), 1),    # 年跨ぎ
        (d(2026, 2, 28), d(2026, 3, 1), 1),     # 非閏年の 2月末→3月
        (d(2028, 2, 28), d(2028, 3, 1), 2),     # 閏年は 2/29 を挟むので 2 日
        (d(2026, 1, 1), d(2027, 1, 1), 365),    # 平年まるごと
        (d(2028, 1, 1), d(2029, 1, 1), 366),    # 閏年まるごと
    ],
)
def test_day_diff(js, a, b, expected):
    assert js("dayDiff", a, b) == expected


@pytest.mark.parametrize(
    "year, month, day, policy, expected",
    [
        # 2/29 以外は policy に関係なくそのまま
        (2026, 7, 26, "feb28", {"m": 7, "d": 26}),
        (2026, 2, 28, "mar01", {"m": 2, "d": 28}),
        # 閏年の 2/29 は policy を無視して 2/29 のまま
        (2028, 2, 29, "feb28", {"m": 2, "d": 29}),
        (2028, 2, 29, "mar01", {"m": 2, "d": 29}),
        # 非閏年の 2/29 だけが分岐する
        (2026, 2, 29, "feb28", {"m": 2, "d": 28}),
        (2026, 2, 29, "mar01", {"m": 3, "d": 1}),
    ],
)
def test_observed_date(js, year, month, day, policy, expected):
    assert js("observedDate", year, month, day, policy) == expected


def anniv(month, day, policy="feb28"):
    return {"month": month, "day": day, "leapPolicy": policy}


@pytest.mark.parametrize(
    "today, a, expected",
    [
        # --- 年跨ぎ: 今年の該当日が過ぎていれば来年へ ---
        (d(2026, 12, 28), anniv(1, 3), 6),
        # --- 当日・その両隣（境界は必ず両側を書く） ---
        (d(2026, 6, 4), anniv(6, 5), 1),
        (d(2026, 6, 5), anniv(6, 5), 0),
        (d(2026, 6, 6), anniv(6, 5), 364),
        # --- 2/29 × 非閏年 × feb28（既定）: 2/28 に祝う ---
        (d(2026, 2, 27), anniv(2, 29), 1),
        (d(2026, 2, 28), anniv(2, 29), 0),
        (d(2026, 3, 1), anniv(2, 29), 364),
        # --- 2/29 × 非閏年 × mar01: 3/1 に祝う ---
        (d(2026, 2, 28), anniv(2, 29, "mar01"), 1),
        (d(2026, 3, 1), anniv(2, 29, "mar01"), 0),
        # --- 2/29 × 閏年: policy を無視して 2/29 のまま ---
        (d(2028, 2, 27), anniv(2, 29), 2),
        (d(2028, 2, 29), anniv(2, 29), 0),
        # --- leadDays(7) の境界: 7 と 8 の両方 ---
        (d(2026, 6, 1), anniv(6, 8), 7),
        (d(2026, 6, 1), anniv(6, 9), 8),
    ],
)
def test_next_occurrence_days_until(js, today, a, expected):
    assert js("nextOccurrence", a, today)["daysUntil"] == expected


@pytest.mark.parametrize(
    "today, a, expected",
    [
        # 来年に繰り越したときは year も来年になる
        (d(2026, 12, 28), anniv(1, 3), {"year": 2027, "month": 1, "day": 3, "daysUntil": 6}),
        # 非閏年に繰り越した 2/29 は、祝う日として 2/28 を返す（2/29 ではない）
        (d(2026, 3, 1), anniv(2, 29), {"year": 2027, "month": 2, "day": 28, "daysUntil": 364}),
        # mar01 policy なら 3/1 を返す
        (d(2026, 3, 2), anniv(2, 29, "mar01"), {"year": 2027, "month": 3, "day": 1, "daysUntil": 364}),
    ],
)
def test_next_occurrence_full(js, today, a, expected):
    assert js("nextOccurrence", a, today) == expected


@pytest.mark.parametrize(
    "anniv_year, occurrence_year, expected",
    [
        (2023, 2026, 3),    # デビュー 2023 → 2026 で 3 周年
        (2002, 2026, 24),   # 誕生 2002 → 2026 で 24 歳
        (None, 2026, None),  # ★年が非公開なら数を出さない
        (2026, 2026, None),  # 初年度（0 周年）は出さない
        (2027, 2026, None),  # 未来の年（デビュー予定を先に登録）はエラーにせず None
    ],
)
def test_nth_count(js, anniv_year, occurrence_year, expected):
    assert js("nthCount", {"year": anniv_year}, occurrence_year) == expected


@pytest.mark.parametrize(
    "days_until, lead_days, expected",
    [
        (0, 7, "today"),
        (1, 7, "soon"),
        (7, 7, "soon"),    # lead 境界の内側
        (8, 7, "month"),   # lead 境界の外側
        (30, 7, "month"),
        (31, 7, "later"),
        (14, 14, "soon"),   # lead を伸ばした場合の境界も両側
        (15, 14, "month"),
    ],
)
def test_bucket(js, days_until, lead_days, expected):
    assert js("bucket", days_until, lead_days) == expected


def occ(month, day, days_until):
    return {"month": month, "day": day, "daysUntil": days_until}


@pytest.mark.parametrize(
    "o, lead_days, expected",
    [
        (occ(6, 5, 0), 7, "今日"),
        (occ(6, 5, 1), 7, "明日"),
        (occ(6, 5, 2), 7, "あさって"),
        (occ(6, 5, 3), 7, "あと3日"),
        (occ(6, 5, 7), 7, "あと7日"),   # lead 境界の内側は日数表記
        (occ(6, 5, 8), 7, "6/5"),       # 境界の外側は日付表記
        (occ(12, 31, 10), 14, "あと10日"),  # lead を伸ばせば日数表記が伸びる
        (occ(12, 31, 15), 14, "12/31"),
    ],
)
def test_relative_label(js, o, lead_days, expected):
    assert js("relativeLabel", o, lead_days) == expected


# --- buildOccurrences: people[] を「近い順の記念日リスト」に平坦化する ---

def mk_anniv(month, day, **over):
    a = {
        "id": "a1",
        "type": "birthday",
        "month": month,
        "day": day,
        "year": None,
        "leapPolicy": "feb28",
        "lastCelebratedYear": None,
        "leadDaysOverride": None,
        "hidden": False,
    }
    a.update(over)
    return a


def mk_person(name, annivs, **over):
    p = {"id": f"p_{name}", "name": name, "archived": False, "anniversaries": annivs}
    p.update(over)
    return p


SETTINGS = {"leadDays": 7}
TODAY = d(2026, 6, 1)


def test_build_occurrences_sorts_by_days_until(js):
    people = [
        mk_person("とおい", [mk_anniv(12, 25)]),   # 207 日後
        mk_person("ちかい", [mk_anniv(6, 2)]),     # 1 日後
        mk_person("まんなか", [mk_anniv(6, 5)]),   # 4 日後
    ]
    got = js("buildOccurrences", people, TODAY, SETTINGS)
    assert [x["person"]["name"] for x in got] == ["ちかい", "まんなか", "とおい"]
    assert [x["occ"]["daysUntil"] for x in got] == [1, 4, 207]


def test_build_occurrences_excludes_archived_person(js):
    people = [
        mk_person("げんえき", [mk_anniv(6, 5)]),
        mk_person("そっと非表示", [mk_anniv(6, 2)], archived=True),
    ]
    got = js("buildOccurrences", people, TODAY, SETTINGS)
    assert [x["person"]["name"] for x in got] == ["げんえき"]


def test_build_occurrences_excludes_hidden_anniversary(js):
    people = [mk_person("みかん", [mk_anniv(6, 5), mk_anniv(6, 2, id="a2", hidden=True)])]
    got = js("buildOccurrences", people, TODAY, SETTINGS)
    assert [x["anniv"]["id"] for x in got] == ["a1"]


def test_build_occurrences_expands_multiple_anniversaries(js):
    people = [
        mk_person("そらの", [
            mk_anniv(6, 5, type="birthday"),
            mk_anniv(6, 2, id="a2", type="debut"),
        ])
    ]
    got = js("buildOccurrences", people, TODAY, SETTINGS)
    assert [x["anniv"]["type"] for x in got] == ["debut", "birthday"]


def test_build_occurrences_marks_celebrated_for_this_year_only(js):
    people = [
        mk_person("ことし祝った", [mk_anniv(6, 5, lastCelebratedYear=2026)]),
        mk_person("きょねん止まり", [mk_anniv(6, 6, lastCelebratedYear=2025)]),
    ]
    got = js("buildOccurrences", people, TODAY, SETTINGS)
    assert {x["person"]["name"]: x["celebrated"] for x in got} == {
        "ことし祝った": True,
        "きょねん止まり": False,
    }


def test_build_occurrences_applies_lead_days_override(js):
    people = [
        mk_person("既定7日", [mk_anniv(6, 20)]),
        mk_person("30日前から", [mk_anniv(6, 20, id="a2", leadDaysOverride=30)]),
    ]
    got = js("buildOccurrences", people, TODAY, SETTINGS)
    by_name = {x["person"]["name"]: x for x in got}
    assert by_name["既定7日"]["bucket"] == "month"
    assert by_name["既定7日"]["label"] == "6/20"
    assert by_name["30日前から"]["bucket"] == "soon"
    assert by_name["30日前から"]["label"] == "あと19日"


@pytest.mark.parametrize(
    "last_backup, expected",
    [
        (None, None),                              # 一度も書き出していない
        ("", None),
        ("2026-07-26T12:00:00+09:00", 0),          # 今日書き出した
        ("2026-07-25T23:30:00+09:00", 1),          # 昨日の深夜
        ("2026-06-26T09:00:00+09:00", 30),         # ちょうど30日
        ("2026-06-25T09:00:00+09:00", 31),
        ("これは日付じゃない", None),               # 手で編集した JSON でも落ちない
    ],
)
def test_days_since_backup(js, last_backup, expected):
    assert js("daysSinceBackup", last_backup, d(2026, 7, 26)) == expected


def test_build_occurrences_nth_is_none_when_year_missing(js):
    people = [
        mk_person("年ひみつ", [mk_anniv(6, 5)]),
        mk_person("年こうかい", [mk_anniv(6, 6, id="a2", year=2002)]),
    ]
    got = js("buildOccurrences", people, TODAY, SETTINGS)
    assert {x["person"]["name"]: x["nth"] for x in got} == {
        "年ひみつ": None,
        "年こうかい": 24,
    }
