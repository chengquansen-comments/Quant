"""Test a leg-only 5-point trigger with a four-sleeve reset."""
import inspect
import math

from . import weather_two_gauge_leg_band_study as prior
from .weather_v2_long_search import local_variant


simplify, v2 = prior.simplify, prior.v2
REFERENCE = v2.three.ROOT/'research/weather_two_gauge_leg_band_20261116T035510_822162Z/results.json'


def leg_reset_portfolio():
    return local_variant(simplify.unified_portfolio,'if leg_breach or sleeve_breach:', 'if leg_breach:')()


def check_trigger(replay):
    day = '2026-01-02'
    # Use deterministic pre-trade weights, with zero fees to expose allocation exactly.
    for before, expected in (
        ((.36,.24,.22,.18),(.36,.24,.22,.18)),
        ((.36,.29,.18,.17),(.36,.29,.18,.17)),
        ((.36,.30,.18,.16),(.30,.30,.20,.20)),
    ):
        sleeves = []
        for weight,target in zip(before,simplify.TARGETS,strict=True):
            mark = weight/target
            sleeves.append({day:dict(nav=mark,before_open=mark,low_nav=mark,pre_notional=0.)})
        book = replay([day],sleeves,{day:[False,False]},{day:[False,False]},[0.]*4)
        after = book['ledger'][0]['sleeve_nav']
        assert all(math.isclose(a,b,abs_tol=1e-12) for a,b in zip(after,expected,strict=True))
        assert bool(book['transfers'])==(before!=expected)


def run():
    check_trigger(leg_reset_portfolio())
    source = inspect.getsource(prior.run)
    changed = simplify.replace(source,'legs5=leg_only_portfolio())',
                               'legs5=leg_only_portfolio(),leg_reset5=new_portfolio())')
    assertion_case = "if case in ('base','whole5'):"
    assert changed.count(assertion_case)==2
    changed = changed.replace(assertion_case,"if case in ('base','whole5','legs5'):")
    changed = simplify.replace(changed,"reference['cases'][scenario][case]['metrics']",
                               "reference['results'][scenario][case]['metrics']")
    changed = simplify.replace(changed,"('whole5',1),('legs5',1))","('whole5',1),('legs5',1),('leg_reset5',1))")
    changed = simplify.replace(changed,'weather_two_gauge_leg_band_%Y','weather_two_gauge_leg_reset_%Y')
    local_variant(prior.run,source,changed,
                    {'REFERENCE':REFERENCE,'new_portfolio':leg_reset_portfolio,'__file__':__file__})()


if __name__ == '__main__':
    run()
