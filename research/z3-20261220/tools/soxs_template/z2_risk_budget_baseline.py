"""Freeze and reproduce both costs of the current Z2 research baseline."""

from math import exp, fsum, isclose, log
from pathlib import Path

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z2_v13 as official
from .backtest_catalog import catalog_lock, read_json

review = official.replay
Z1, D, w = review.Z1, review.D, review.w
ID, VERSION = 'z2-risk-budget-baseline', '0.1.0'
RUN = review.RUN.parent / f'{ID}_20261206'
PROGRAM = review.RUN.parent / 'z2-dynamic-risk-budget-program_20261206'
STATE = PROGRAM / 'research_state.json'
BASE = 'z2@1.3.0'


def update_state(**changes):
    PROGRAM.mkdir(parents=True,exist_ok=True)
    with catalog_lock(PROGRAM):
        state=read_json(STATE) if STATE.exists() else dict(baseline=BASE, objective='多周期结构动态风险预算',
                    status='研究中', completed=[], rejected=[], candidates=[], limitations=[],
                    verified=['正式版对照为周收盘确认、日线分档回补', '既有周级事件证据仍属已见历史'],
                    hypotheses=['周级持续破位在现有回撤规则之外仍含增量信息', '加密风险保护可用最低留仓上限协调'])
        state.update(changes)
        atomic_write(STATE,canonical(state))


def matches(actual, expected):
    if len(actual)!=len(expected):
        return False
    return all(a['date']==b['date'] and set(a)==set(b) and all(isclose(a[k],b[k],rel_tol=1e-12,abs_tol=1e-13)
               for k in a if k!='date') for a,b in zip(actual,expected,strict=True))


def run():
    update_state(next_task='复现正式 Z2 v1.3.0 的双成本全组合，封存候选共用输入')
    cache=D.RESEARCH.P.RUN
    audit=D.CLOCK.AUDIT
    prior=review.prior
    folders=(review.RUN,review.m.RUN,D.RUN,cache,audit,prior.RUN,prior.PH.crash.RUN,prior.selected.study.RUN)
    hashes=D.ROUTE.source_files(folders)
    pointer=read_json(official.z2.SERIES_ACTIVE)
    if pointer['version']!=official.VERSION:
        raise ValueError('风险预算实验要求正式 Z2 v1.3.0')
    hashes[official.REGISTRATION]=pointer['sha256']
    for module in (official,review):
        path=Path(module.__file__)
        hashes[path]=Z1.digest(path)
    hashes[Path(__file__)]=Z1.digest(Path(__file__))
    binding=read_json(cache/'anchor_marks_binding.json')
    if hashes[cache/'anchor_marks.json']!=binding['sha256']:
        raise ValueError('旧配对行情绑定不一致')
    board=read_json(cache/'anchor_marks.json')
    clocks={d:tuple(t) for d,t in review.PH.F.schedule(board['days'][0],review.LAST).items()}
    if any(clocks[d]!=tuple(t) for d,t in board['clocks'].items()):
        raise ValueError('共同收盘时钟与已封存账本不一致')
    z2_book=read_json(audit/'v7_input_export.json')
    frozen=read_json(review.RUN/'ledger.json')['candidates'][official.CASE]
    previous=read_json(prior.selected.study.RUN/'ledger.json')[prior.selected.CASE]
    market_days,assets,sector,_=prior.markets(hashes)
    Z1.verify_hashes(hashes)
    btc,basket=w.context.market_history(market_days,assets,sector)
    market_days=[d for d in basket if d<=review.LAST]
    baskets={k:{d:assets[k][d][0] for d in market_days if d in assets[k]} for k in (prior.BTC,*prior.ALTS)}
    baskets['原山寨']={d:basket[d] for d in market_days}
    baskets['固定两币']={d:exp(fsum(log(baskets[s][d]/baskets[s][market_days[0]]) for s in prior.ALTS[:2])/2.)
                       for d in market_days}
    days=review.days_between(review.FIRST,review.LAST)
    checks=review.m.daily.daily_checks(sorted(basket),assets)
    context=w.context.contexts(basket)
    levels=review.m.mark_inputs(sorted(basket),basket,context)
    for d,x in levels.items():
        if not context[d]['周']['full']:
            x['week']=0.
    start=read_json(review.RUN/'results.json')['start_portfolio']
    waves=read_json(prior.RUN/'events.json')['waves']['山寨篮子']['日 8%']
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=[official.CASE],
                  capital=board['record']['seed'],costs=dict(overlay=Z1.FEES, underlying='原封存双成本与资金费'),
                  windows=dict(crypto=[days[0],days[-1]],portfolio=[start,days[-1]],hype_transition=w.CLOCK.SEAM),
                  execution='UTC20 加密日线，周日收盘确认后下一根日线执行。原纽约收盘组合归位照原日线时钟。',
                  scoring='重新演算基线的常规与晚一日加密子仓和外层账本，逐收盘比对。',
                  data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        books={}
        for cost, anchor in board['anchors'].items():
            fee=Z1.FEES[cost]
            pair=review.fixed_pair(cost,anchor,sorted(clocks),clocks,z2_book[cost],assets,anchor['v7_existing'])
            close=clocks[review.OLD_LAST][1]
            for leg in ('crypto','v7'):
                assert [r for r in pair[f'{leg}_orders'] if r['timestamp']<=close]==previous[cost]['normal_orders'][leg]
            schedule=official.weekly_schedule(days,basket,checks,levels,pair['daily'])
            rows={}
            for scenario, target in (('regular',schedule),('late',review.delayed(schedule))):
                crypto,common=review.nested(days,clocks,pair,fee,target)
                portfolio,_,trades=review.outer(sorted(clocks),start,review.LAST,common,pair['semi'],fee)
                for key, actual in (('crypto',crypto),('portfolio',portfolio)):
                    compare=key if scenario=='regular' else f'late_{key}'
                    if not matches(actual,frozen[cost][compare]):
                        raise ValueError(f'{cost} {compare} 正式策略账本不一致')
                rows[scenario]=dict(crypto=crypto,portfolio=portfolio,outer_trades=trades)
            books[cost]=dict(daily=pair['daily'],common=pair['common'],semi=pair['semi'],
                             schedule=[[t,v] for t,v in sorted(schedule.items())],baseline=rows)
            print(cost,'常规与晚一日均逐收盘复现',flush=True)
        data=dict(days=days,clocks=clocks,portfolio_start=start,baskets=baskets,waves=waves,books=books)
        jm8_v11.write_frozen(RUN/'ledger.json',data)
        report=(f'# Z2 动态风险预算共用基线 `{ID}@{VERSION}`\n\n'
                f'冻结正式版 `{BASE}`。两个成本的常规与迟一根日线加密和完整组合均逐收盘复现。\n\n'
                f'加密账本 {days[0]} 至 {days[-1]}，完整组合 {start} 至 {days[-1]}。历史均已见。\n')
        atomic_write(RUN/'report.md',report.encode())
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,verification='PASS',
                  windows=protocol['windows'],protocol_sha256=Z1.digest(RUN/'protocol.json'),
                  artifacts_sha256={n:Z1.digest(RUN/n) for n in ('ledger.json','report.md')}))
    update_state(completed=[RUN.name],next_task='验证结构破位、累计跌幅与不同篮子的完整减仓回补闭环')


if __name__=='__main__':
    run()
