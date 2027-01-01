"""Closed-market research inputs for the MS275E live inventory transition. No orders."""
import argparse
from pathlib import Path
from types import FunctionType, SimpleNamespace
import os
from tools.quant_research_slots import reserve
from . import z8_ms275e_official as reg, z8_ms275e_review as rv
from . import z8_ms157t_official as gear_source, z8_ms157t_market_review as semi
from . import z8_ms157t_inventory_age as age, z8_ms157t_market_facts as market
from .z8_jlr96_official import check, read_json, digest, write_frozen

ID = "Z8.MS275E-takeover@0.1.0"
REGISTRATION = "415035a8f0b359939dc2e959a9c3dae3b1a8d3ae41812fa285389347cb6d3d65"
FIRST = "2026-12-31"
binding = SimpleNamespace(**dict(vars(reg), gear=gear_source.gear))


def shared(fn, **kw):
    # Share market calculations only. Bind the date, output paths and registration to this version.
    env = dict(fn.__globals__, reg=binding, **kw)
    return FunctionType(fn.__code__, env, fn.__name__, fn.__defaults__, fn.__closure__)


def day_now():
    reg.identity()
    check(digest(reg.REC) == REGISTRATION, "登记摘要不符")
    v = rv.status()
    check(v["asof"] == v["upstream"] and v["asof"] >= FIRST, "缺少最新共同收盘")
    return v["asof"]


def process():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["semi","facts","age"])
    parser.add_argument("path", nargs="?", type=Path)
    p = parser.parse_args()
    check((p.action == "age") == bool(p.path), "仅仓龄复核需要账户快照")
    if p.action == "age":
        rv.selected()
        return shared(age.trace, rv=rv)(p.path)
    with reserve(maximum=1, startup_mib=800, per_process_mib=650):
        day = day_now()
        if p.action == "semi":
            return shared(semi.calculate, review=rv)(day)
        return shared(market.collect, review=rv, third=shared(market.third, review=rv))()


if __name__ == "__main__":
    print(process())
