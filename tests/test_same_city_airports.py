# -*- coding: utf-8 -*-
"""机场级航线剔除同城其他机场（NRT/HND 都按 TYO 查，往返/日历通路不按
机场过滤，2026-11 实测 HKG→HND 往返行里成田班次多于羽田）。"""
import json
import logging

from core.intl import other_airport_same_city
from core.models import FlightPrice
from crawlers.base import BaseCrawler


def test_other_airport_same_city():
    assert other_airport_same_city("HND", "成田国际机场") is True
    assert other_airport_same_city("NRT", "羽田机场") is True
    assert other_airport_same_city("NRT", "成田国际机场T2") is False
    assert other_airport_same_city("HND", "羽田机场") is False
    assert other_airport_same_city("NRT", "桃园机场") is False      # 中转地：认不出就保留
    assert other_airport_same_city("TYO", "羽田机场") is False      # 城市级航线不过滤
    assert other_airport_same_city("HKG", "香港国际机场") is False
    assert other_airport_same_city("NRT", "", "HND") is True        # 有三字码按码判
    assert other_airport_same_city("NRT", "随便", "NRT") is False


def _row(elems):
    return FlightPrice(platform="tongcheng", from_city="HKG", to_city="HND",
                       depart_date="2027-03-01", price=min(e["price"] for e in elems),
                       flight_no="GK028", extra=json.dumps(elems, ensure_ascii=False))


def test_scope_airports_drops_other_airport_and_rebases_row():
    c = BaseCrawler.__new__(BaseCrawler)
    c.name, c.logger = "tongcheng", logging.getLogger("t")
    rt = {"tripType": "RT", "depAirport": "香港国际机场"}
    keep = c._scope_airports([
        _row([dict(rt, price=1500, code="GK028", arrAirport="成田国际机场", depTime="00:55"),
              dict(rt, price=1729, code="UO624", arrAirport="羽田机场", depTime="23:55"),
              dict(rt, price=1900, code="CX548", arrAirport="桃园机场", depTime="08:00")]),
        _row([dict(rt, price=1400, code="GK020", arrAirport="成田国际机场")]),
    ], "HKG", "HND")
    assert len(keep) == 1                                  # 全是成田的行整行丢
    row = keep[0]
    assert (row.price, row.flight_no, row.depart_time) == (1729.0, "UO624", "23:55")
    assert [e["code"] for e in json.loads(row.extra)] == ["UO624", "CX548"]
