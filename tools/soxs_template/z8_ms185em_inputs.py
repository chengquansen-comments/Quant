"""MS185EM-only inputs. Re-run common market formulas, never import a portfolio state."""
import argparse
from pathlib import Path
from types import FunctionType

from . import z8_ms185em_official as reg, z8_ms185em_review as rv
from . import z8_ms157t_market_review as semi, z8_ms157t_market_facts as facts
from . import z8_ms157t_inventory_age as ages
from .z8_official_review import resolve


def bound(fn, **bindings):
    # A private function namespace, without rewriting the shared modules or their HOME.
    env = dict(fn.__globals__, reg=reg, **bindings)
    return FunctionType(fn.__code__, env, fn.__name__, fn.__defaults__, fn.__closure__)


def selected():
    role = resolve()
    reg.check(role["strategy"] == reg.ID and role["registration"] == reg.digest(reg.REC),
              "正式版本已切换")
    reg.identity()
    status = rv.status()
    reg.check(status["asof"] == status["upstream"], "上游尚未到最新共同收盘")
    return status["asof"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["semi", "facts", "age"])
    parser.add_argument("path", nargs="?", type=Path)
    args = parser.parse_args()
    reg.check((args.action == "age") == bool(args.path), "仅仓龄核验需要本版快照")
    day = selected()
    if args.action == "semi":
        print(bound(semi.calculate, review=rv)(day))
    elif args.action == "facts":
        third = bound(facts.third, review=rv)
        print(bound(facts.collect, review=rv, third=third)())
    else:
        print(bound(ages.trace, rv=rv)(args.path))


if __name__ == "__main__":
    main()
