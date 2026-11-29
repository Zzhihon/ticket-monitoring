# -*- coding: utf-8 -*-
"""航线配置的读写入口（Telegram bot、kg 管控面、命令行共用）。

不另开写配置的通路：读写都走本机控制台 /api/config（同一把保存锁、同一套
校验、保存即热重载），与网页配置页同一个入口。

命令行（kg 经 SSH 调用，输出一行 JSON）：
  python -m core.routes_api budget --from HKG --to NRT --depart 2027-03-01 \\
      --return 2027-03-08 --budget 1500
  python -m core.routes_api budget --all --budget 1500
"""
import argparse
import json
import os
import sys

import httpx


def web_base(config_path: str = "config.yaml") -> str:
    """本机控制台地址：config.yaml 的 web.port（默认 8765），只连回环。"""
    port = 8765
    try:
        import yaml
        with open(config_path, encoding="utf-8") as f:
            port = int(((yaml.safe_load(f) or {}).get("web") or {})
                       .get("port") or 8765)
    except (OSError, ValueError, TypeError):
        pass
    return "http://127.0.0.1:%d" % port


def load_users(web: str) -> list:
    r = httpx.get(web.rstrip("/") + "/api/config", timeout=15, trust_env=False)
    r.raise_for_status()
    return r.json().get("users") or []


def save_users(web: str, users: list) -> None:
    r = httpx.post(web.rstrip("/") + "/api/config", json={"users": users},
                   timeout=30, trust_env=False)
    d = r.json()
    if r.status_code != 200 or not d.get("ok"):
        raise RuntimeError(d.get("err") or "HTTP %s" % r.status_code)


def pick_user(users: list, name: str = "") -> dict:
    for u in users:
        if not name or u.get("name") == name:
            return u
    raise RuntimeError("配置里没有用户 %s" % (name or "（任何）"))


def route_matches(r: dict, fc: str, tc: str, depart: str, ret: str) -> bool:
    """航线 × 日期组合是否对得上：出发日在 dates 里；往返时返程日在
    ret_dates 里，单程时航线本身不带返程。"""
    rets = [x for x in (r.get("ret_dates") or [r.get("ret_date")]) if x]
    return (str(r.get("from", "")).upper() == fc.upper()
            and str(r.get("to", "")).upper() == tc.upper()
            and depart in (r.get("dates") or [])
            and ((ret in rets) if ret else not rets))


def set_budget(users: list, budget: float, user: str = "", fc: str = "",
               tc: str = "", depart: str = "", ret: str = "",
               all_routes: bool = False) -> int:
    """把匹配航线的直飞心理价（alert_direct，每人含税总价；往返=往返总价）
    设成 budget（0=取消）。改 users 原地，返回改了几条。"""
    if not 0 <= budget <= 200000:
        raise ValueError("心理价要在 0–200000 之间")
    n = 0
    for r in pick_user(users, user).get("routes") or []:
        if all_routes or route_matches(r, fc, tc, depart, ret):
            r["alert_direct"] = float(budget)
            n += 1
    return n


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m core.routes_api")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("budget", help="设置心理价")
    b.add_argument("--budget", type=float, required=True)
    b.add_argument("--user", default="")
    b.add_argument("--all", action="store_true", help="所有航线")
    b.add_argument("--from", dest="fc", default="")
    b.add_argument("--to", dest="tc", default="")
    b.add_argument("--depart", default="")
    b.add_argument("--return", dest="ret", default="")
    a = ap.parse_args(argv)
    try:
        if not a.all and not (a.fc and a.tc and a.depart):
            raise ValueError("要么 --all，要么给齐 --from --to --depart")
        web = web_base(os.path.join(os.getcwd(), "config.yaml"))
        users = load_users(web)
        n = set_budget(users, a.budget, a.user, a.fc, a.tc, a.depart, a.ret,
                       all_routes=a.all)
        if n:
            save_users(web, users)
        print(json.dumps({"ok": n > 0, "changed": n,
                          **({} if n else {"err": "没有对得上的航线"})},
                         ensure_ascii=False))
        return 0 if n else 1
    except Exception as e:
        print(json.dumps({"ok": False, "err": str(e)[:300]}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
