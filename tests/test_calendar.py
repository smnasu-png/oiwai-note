"""月ごとのまとめ。

「今月は3人いるからまとめて絵を描く」のような段取りに使うので、
今月から12か月ぶんを、空の月も含めて順番に返す。
"""
from __future__ import annotations

import pytest


def d(y, m, day):
    return {"y": y, "m": m, "d": day}


def anniv(month, day, **over):
    a = {
        "id": "a1", "type": "birthday", "month": month, "day": day, "year": None,
        "leapPolicy": "feb28", "lastCelebratedYear": None, "leadDaysOverride": None,
        "hidden": False,
    }
    a.update(over)
    return a


def person(name, annivs):
    return {"id": f"p_{name}", "name": name, "archived": False, "anniversaries": annivs}


TODAY = d(2026, 7, 26)
SETTINGS = {"leadDays": 7}


def test_returns_twelve_months_starting_from_this_month(js):
    got = js("groupByMonth", [], TODAY, SETTINGS)
    assert len(got) == 12
    assert (got[0]["year"], got[0]["month"]) == (2026, 7)
    assert (got[1]["year"], got[1]["month"]) == (2026, 8)


def test_wraps_into_the_next_year(js):
    """12月の次は翌年1月。年をまたいでも順番が崩れないこと。"""
    got = js("groupByMonth", [], TODAY, SETTINGS)
    assert (got[5]["year"], got[5]["month"]) == (2026, 12)
    assert (got[6]["year"], got[6]["month"]) == (2027, 1)
    assert (got[11]["year"], got[11]["month"]) == (2027, 6)


def test_empty_months_are_kept_so_the_year_reads_continuously(js):
    got = js("groupByMonth", [person("みかん", [anniv(9, 1)])], TODAY, SETTINGS)
    assert len(got) == 12
    assert [len(m["items"]) for m in got][:4] == [0, 0, 1, 0]


def test_places_each_person_in_the_month_it_actually_falls(js):
    people = [
        person("こんげつ", [anniv(7, 30)]),
        person("らいげつ", [anniv(8, 3)]),
        person("ねんまたぎ", [anniv(1, 5)]),
    ]
    got = js("groupByMonth", people, TODAY, SETTINGS)
    by_key = {f"{m['year']}-{m['month']}": [x["person"]["name"] for x in m["items"]] for m in got}
    assert by_key["2026-7"] == ["こんげつ"]
    assert by_key["2026-8"] == ["らいげつ"]
    assert by_key["2027-1"] == ["ねんまたぎ"]


def test_items_inside_a_month_are_sorted_by_day(js):
    people = [
        person("にじゅう", [anniv(8, 20)]),
        person("みっか", [anniv(8, 3)]),
        person("じゅう", [anniv(8, 10)]),
    ]
    got = js("groupByMonth", people, TODAY, SETTINGS)
    august = next(m for m in got if (m["year"], m["month"]) == (2026, 8))
    assert [x["occ"]["day"] for x in august["items"]] == [3, 10, 20]


def test_this_month_shows_dates_that_have_already_passed(js):
    """カレンダーとしては今月ぶんが丸ごと見えるべき。

    今日が7/26のとき、7/1の人は「次回」で見ると来年になり12か月の窓から
    落ちてしまう。それだと「先週この人の誕生日だった」に気づけない。
    """
    got = js("groupByMonth", [person("すんだ", [anniv(7, 1)])], TODAY, SETTINGS)
    july = got[0]
    assert (july["year"], july["month"]) == (2026, 7)
    assert [x["person"]["name"] for x in july["items"]] == ["すんだ"]
    assert july["items"][0]["passed"] is True


def test_upcoming_dates_are_not_marked_as_passed(js):
    got = js("groupByMonth", [person("これから", [anniv(7, 30)])], TODAY, SETTINGS)
    assert got[0]["items"][0]["passed"] is False


def test_today_itself_is_not_treated_as_passed(js):
    got = js("groupByMonth", [person("きょう", [anniv(7, 26)])], TODAY, SETTINGS)
    assert got[0]["items"][0]["passed"] is False


def test_passed_and_upcoming_are_ordered_together_by_day(js):
    people = [
        person("すんだ", [anniv(7, 1)]),
        person("きょう", [anniv(7, 26)]),
        person("これから", [anniv(7, 30)]),
    ]
    got = js("groupByMonth", people, TODAY, SETTINGS)
    assert [x["person"]["name"] for x in got[0]["items"]] == ["すんだ", "きょう", "これから"]


def test_a_passed_date_is_not_also_shown_in_a_later_month(js):
    """今月に出したものを、翌年ぶんとして二重に出さない。"""
    got = js("groupByMonth", [person("すんだ", [anniv(7, 1)])], TODAY, SETTINGS)
    assert sum(m["count"] for m in got) == 1


def test_month_carries_its_own_count(js):
    people = [person("a", [anniv(8, 3)]), person("b", [anniv(8, 9)])]
    got = js("groupByMonth", people, TODAY, SETTINGS)
    august = next(m for m in got if (m["year"], m["month"]) == (2026, 8))
    assert august["count"] == 2
