# -*- coding: utf-8 -*-
"""心理价读写入口（core.routes_api）与「去买」链接（channel_links.buy_links）。"""
import pytest

from core import routes_api as R
from core.channel_links import buy_links


def _users():
    return [{"name": "hzh", "routes": [
        {"from": "HKG", "to": "NRT", "dates": ["2027-03-01"], "ret_dates": ["2027-03-08"],
         "alert_direct": 0},
        {"from": "HKG", "to": "HND", "dates": ["2027-03-01"], "ret_dates": ["2027-03-08"],
         "alert_direct": 0},
        {"from": "HKG", "to": "NRT", "dates": ["2027-03-01"], "alert_direct": 0},  # 单程
    ]}]


def test_set_budget_matches_exact_combo():
    u = _users()
    assert R.set_budget(u, 1500, "hzh", "HKG", "NRT", "2027-03-01", "2027-03-08") == 1
    assert [r["alert_direct"] for r in u[0]["routes"]] == [1500.0, 0, 0]
    assert R.set_budget(u, 900, "", "hkg", "nrt", "2027-03-01", "") == 1   # 单程那条
    assert u[0]["routes"][2]["alert_direct"] == 900.0
    assert R.set_budget(u, 1500, "hzh", "HKG", "NRT", "2027-03-02", "2027-03-08") == 0


def test_set_budget_all_and_bounds():
    u = _users()
    assert R.set_budget(u, 1500, all_routes=True) == 3
    assert {r["alert_direct"] for r in u[0]["routes"]} == {1500.0}
    with pytest.raises(ValueError):
        R.set_budget(u, -1, all_routes=True)
    with pytest.raises(RuntimeError):
        R.set_budget(u, 1, user="nobody", all_routes=True)


def test_cli_requires_target(capsys):
    assert R.main(["budget", "--budget", "1500"]) == 1
    assert "--all" in capsys.readouterr().out


def test_buy_links_round_trip_uses_crawler_pages():
    links = {b["plat"]: b["url"] for b in buy_links("HKG", "NRT", "2027-03-01", "2027-03-08")}
    assert links["ctrip"].startswith("https://flights.ctrip.com/online/list/round-hkg-tyo"
                                     "?depdate=2027-03-01_2027-03-08")
    assert "containstax=1" in links["ctrip"]
    assert links["tongcheng"].startswith("https://www.ly.com/iflight/book1.html?para=")
    assert "HKG*TYO*2027-03-01*2027-03-08*RT" in links["tongcheng"]


def test_buy_links_one_way_ctrip():
    links = {b["plat"]: b["url"] for b in buy_links("HKG", "NRT", "2027-03-01")}
    assert links["ctrip"].startswith("https://flights.ctrip.com/online/list/oneway-hkg-tyo")
