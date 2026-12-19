"""Check the frozen multi-timeframe candidates on a longer sleeve and full-portfolio tape."""

from datetime import date, timedelta
from math import isclose
from pathlib import Path

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_crypto_wait_partial as part
from . import z2_breadth_filtered_concentration as breadth
from . import z2_preemptive_concentration as concentration
from . import z2_incomplete_recovery_guard as incomplete
from . import z2_concentration_persistence as persistence
from . import z2_second_pulse_neighborhood as neighborhood
from . import z2_pressure_release_recovery as pressure
from .backtest_catalog import catalog_lock, read_json

ID,VERSION='z2-crypto-multiframe-expanded','0.1.0'
m=part.m
w,D,Z1,PH=m.w,m.D,m.Z1,m.w.PH
prior=m.prior
RUN=m.RUN.parent/f'{ID}_20261206'
BASE='z2@1.2.0'
FIRST,OLD_FIRST,OLD_LAST,LAST='2021-01-01','2022-01-03','2026-11-18','2026-11-25'
COMPARE=(part.WEEK,part.EARLY,'z2-crypto-wait-partial-04@0.1.0')


def days_between(first,last):
    a,b=map(date.fromisoformat,(first,last))
    return [(a+timedelta(days=i)).isoformat() for i in range((b-a).days+1)]


def closes(d):
    return PH.CORE.utc_stamp(d)


def outer(days, start, end, crypto, v7, fee):
    x,s=PH.F.evaluate(days,start,end,crypto,v7,fee)
    d=[day for day in days if start<=day<=end]
    rows=[dict(date=day,equity=float(q),crypto_equity=float(a),v7_equity=float(b))
          for day,q,(a,b) in zip(d,x['nav'],x['leg'],strict=True)]
    return rows,s,x['trades']


def nightly(tape, quotes, targets, fee):
    marks=dict(tape)
    marks.update(quotes)
    valued={s:s for s in marks}
    path,fills=D.CLOCK.overlay(marks,targets,valued,fee)
    return path,fills


def fixed_pair(cost, old, days, clocks, export, assets, frozen_core):
    close={d:v[1] for d,v in clocks.items()}
    table={r['date']:r for r in export['book']['ledger']}
    v7={d:(table[d]['nav'],table[d]['gross_close']) for d in days}
    opened={d:(table[d]['before_open'],table[d]['gross_open_before']) for d in days}
    assert all(tuple(x)==v7[d] for d,x in old['v7'].items())
    hour=PH.HOUR; tape=old['crypto_hour']; start=PH.CRYPTO_START
    raw={d:tuple(tape[(t-start)//hour]) if d>OLD_LAST else tuple(old['crypto'][d]) for d,t in close.items()}
    daily={closes(d):tuple(tape[(closes(d)-start)//hour]) for d in days_between(FIRST,LAST)}
    fee=Z1.FEES[cost]
    shadow,_,_=outer(days,OLD_FIRST,LAST,raw,v7,fee)
    share={x['date']:x['v7_equity']/x['equity'] for x in shadow}
    setting=pressure.weighted.CASES[pressure.ANCHOR]
    scaled={d:(nav,gross*share.get(d,0.)/setting['threshold']) for d,(nav,gross) in v7.items()}
    bitcoin={d:a[0] for d,a in assets[prior.BTC].items()}
    # The archived weekly review used BTC history before the earliest Z2 cash rule.
    assert set(days)<=bitcoin.keys()
    core=pressure.weighted.study.rules(days,raw,scaled,bitcoin,setting)[1]
    assert all(core[d]==v for d,v in frozen_core.items())
    standard={**old,'crypto':raw,'v7':v7,'v7_open':opened,'v7_existing':core}
    quotesv={close[d]:v7[d] for d in days}|{clocks[d][0]:opened[d] for d in days}
    _,v7_core=D.schedules(days,clocks,standard,fee,({},{}),dict(v7_scale=1.,v7_clock='neither'))
    core_curve,_=nightly({},quotesv,v7_core,fee)
    shadow,_,_=outer(days,OLD_FIRST,LAST,raw,{d:core_curve[t] for d,t in close.items()},fee)
    reference_v7=D.CLOCK.prior.CASH.overlay(days,v7,core,fee)[0]
    side=(raw,reference_v7)
    near=neighborhood.CASES[incomplete.ANCHOR]
    schedule=neighborhood.parent.schedule(shadow,side,near)
    previous=incomplete.targets(shadow,side,schedule,incomplete.CASES[concentration.ANCHOR])
    profile=concentration.schedule(shadow,side,previous,concentration.CASES[persistence.ANCHOR])
    signals=breadth.CASES[D.RESEARCH.BREADTH]
    extending=persistence.extend(days,shadow,raw,profile,signals)
    recent=breadth.recent({s:{d:x[0] for d,x in assets[s].items()} for s in prior.ALTS})
    cape=breadth.filter_targets(days,profile,extending,recent,signals)
    selected={D.CLOCK.SEAM,OLD_LAST}
    assert all(t in cape[0] for t in selected)
    config=D.CASES[prior.selected.study.PARENT]
    crypto_gate={k:1.-.4*(1.-x) for k,x in cape[0].items()}
    tc,tv=D.schedules(days,clocks,standard,fee,(crypto_gate,cape[1]),config)
    quotesc={t:raw[d] for d,t in close.items()}
    crypto,cf=nightly(daily,quotesc,tc,fee)
    semi,vf=nightly({},quotesv,tv,fee)
    return dict(daily={d:crypto[closes(d)] for d in days_between(FIRST,LAST)},
                common={d:crypto[t] for d,t in close.items()},semi={d:semi[t] for d,t in close.items()},
                crypto_orders=cf,v7_orders=vf)


def hold_layer(days, basket, checks, levels, marks, case):
    gross={d:marks[d][1] for d in days}
    if case!=COMPARE[-1]:
        n=m.CASES[case]
        active,log=m.choices(days,levels,gross,n)
        changes,_=m.daily.restore_daily(days,basket,checks,gross,active,dict(mode=m.RECOVERY,reserve=m.RESERVE))
        return w.schedule(days,changes,1)
    _,log=m.choices(days,levels,gross,m.CASES[part.EARLY])
    early=part.ahead(days,log,'six_days')
    change,_=m.daily.restore_daily(days,basket,checks,gross,early,dict(mode=m.RECOVERY,reserve=tuple(.5*a for a in m.RESERVE)))
    return w.ablation.combine(hold_layer(days,basket,checks,levels,marks,part.WEEK),w.schedule(days,change,1))


def delayed(times):
    return {t+24*PH.HOUR:wanted for t,wanted in times.items()}


def nested(days, clocks, data, fee, desired):
    q={closes(d):data['daily'][d] for d in days}
    extra={t[1]:data['common'][d] for d,t in clocks.items() if d>=FIRST}
    out,_=nightly(q,extra,{k:v for k,v in desired.items() if k<=closes(days[-1])},fee)
    crypto=[dict(date=d,equity=out[closes(d)][0],gross=out[closes(d)][1]) for d in days]
    portfolio={d:out[t[1]] if d>=FIRST else data['common'][d] for d,t in clocks.items()}
    return crypto,portfolio


def window_metrics(data,reference,left,right,annual):
    actual=[z for z in data if left<=z['date']<=right]; old=[z for z in reference if left<=z['date']<=right]
    dates=[r['date'] for r in actual]
    assert dates==[r['date'] for r in old] and len(dates)>=2
    a=[r['equity'] for r in actual]; b=[r['equity'] for r in old]
    p,q=(PH.F.engine.nav_stats(k,dates,annual=annual) for k in (a,b))
    return dict(relative=(a[-1]/a[0])/(b[-1]/b[0])-1.,drawdown=p['drawdown'],original_drawdown=q['drawdown'],
                ending=p['ending'],calmar=p['calmar'],baseline_calmar=q['calmar'],sessions=len(dates))


def render(full,portfolio,tail):
    lines=['# Z2 条件等待周收盘的扩大区间回放','',
           '沿用既定周收盘、全额提前和部分提前参数。加密日线回溯至 2021 年初，向后延伸至两成本 V7 日线均可逐日核对的 2026-11-25。'
           '完整组合从正式倒波动率口径预热足够后开始。全窗采用日线决策。', '',
           '| 候选 | 成本 | 加密全窗期末相对 v1.2.0 | 加密最大回撤 | 加密再晚一日 | 完整组合相对期末 | 组合最大回撤 | 组合再晚一日 |',
           '|---|---|---:|---:|---:|---:|---:|---:|']
    for n,costs in full.items():
        for c,r in costs.items():
            p=portfolio[n][c]
            lines.append(f"| {n} | {c} | {r['全窗']['relative']:+.3%} | {r['全窗']['drawdown']:.2%} | {r['晚一日']['relative']:+.3%} | "
                         f"{p['全窗']['relative']:+.3%} | {p['全窗']['drawdown']:.2%} | {p['晚一日']['relative']:+.3%} |")
    lines+=['','## 加密分段','',
            '| 候选 | 成本 | 2021 | 2022 | 2023–2024 | 2025 接管前 | 四腿段 | 原样本之后 |',
            '|---|---|---:|---:|---:|---:|---:|---:|']
    for n,costs in full.items():
        for c,r in costs.items():
            terms=('2021','2022','2023–2024','2025 接管前','四腿段','原样本之后')
            lines.append(f'| {n} | {c} | '+' | '.join(f"{r[k]['relative']:+.3%}" for k in terms)+' |')
    lines+=['','全部为已见历史。原样本之后只有数个共同收盘，作为连续性检查。'
            '新起点前的参考子仓来自以往原生路径，原临时保护从其评估时钟生效。'
            f'完整组合首次具备原252日预热为 {tail}。','']
    atomic_write(RUN/'report.md','\n'.join(lines).encode())


def run():
    cache=D.RESEARCH.P.RUN
    folders=(m.RUN,part.RUN,m.daily.RUN,w.RUN,D.RUN,breadth.RUN,neighborhood.RUN,cache)
    hashes=D.ROUTE.source_files(folders)
    hashes[Path(__file__)]=Z1.digest(Path(__file__))
    binding=read_json(cache/'anchor_marks_binding.json')
    assert hashes[cache/'anchor_marks.json']==binding['sha256']
    docs='docs/策略数学引擎.md'
    hashes.update({Z1.REPO/p:h for p,h in binding['evidence'].items() if p!=docs})
    doc_note=dict(archived=binding['evidence'][docs],current=Z1.digest(Z1.REPO/docs),
                  role='当前文档供规则查阅，回放读取冻结快照与代码',path=docs)
    Z1.verify_hashes(hashes)
    saved=read_json(cache/'anchor_marks.json')
    source,common,anchors=(saved[k] for k in ('record','days','anchors'))
    old_clock={d:tuple(t) for d,t in saved['clocks'].items()}
    schedule=PH.F.schedule(common[0],LAST); clocks={d:tuple(t) for d,t in schedule.items()}
    assert all(clocks[d]==t for d,t in old_clock.items())
    recent=D.CLOCK.AUDIT/'v7_input_export.json'; hashes[recent]=read_json(D.CLOCK.AUDIT/'results.json')['artifacts_sha256'][recent.name]
    Z1.verify_hashes(hashes); book=read_json(recent)
    md,assets,sector,_=prior.markets(hashes)
    _,basket=w.context.market_history(md,assets,sector); checks=m.daily.daily_checks(sorted(basket),assets)
    levels=m.mark_inputs(sorted(basket),basket,w.context.contexts(basket))
    # The early override needs a full monthly anchor, even in the extended prefix.
    seen=w.context.contexts(basket)
    for d,x in levels.items():
        if not seen[d]['月']['full']: x['month']=0.
        if not seen[d]['周']['full']: x['week']=0.
    days=days_between(FIRST,LAST); common=sorted(clocks)
    old=read_json(w.RUN/'ledger.json')['baseline']; orders=read_json(prior.selected.study.RUN/'ledger.json')[prior.selected.CASE]
    frozen=read_json(m.RUN/'ledger.json')|read_json(part.RUN/'ledger.json')
    split=(('2021',FIRST,'2021-12-31'),('2022',OLD_FIRST,'2022-12-31'),('2023–2024','2023-01-01','2024-12-31'),
           ('2025 接管前','2025-01-01',w.CLOCK.SEAM),('四腿段',w.CLOCK.SEAM,LAST),('原样本之后',OLD_LAST,LAST))
    first_portfolio=common[PH.F.z1.RULE.lookback+1]
    spec=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=COMPARE,
              windows=dict(crypto=(FIRST,LAST),portfolio=(first_portfolio,LAST),chunks=split),capital=source['seed'],costs=Z1.FEES,
              parameters=dict(frozen='保持前轮的周月门槛、减仓额度、日线回补、V7 与原双月风控',warmup=252),
              execution='连续重放无HYPE与有HYPE接管。临时保护的原日程须逐笔复现封存区间，再向后延伸。'
                        '新增保护按原日线规则。完整组合重算原双月动态再平衡。',
              scoring='逐成本复核原窗口、扩展窗口、分阶段、完整组合和更晚一日的敏感性。',
              data_visibility=dict(evidence_class='已见历史',documentation=doc_note,
                                   sources={f.relative_to(Z1.REPO).as_posix():h for f,h in hashes.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',spec)
        print('扩大区间协议已冻结',flush=True)
        full={n:{} for n in COMPARE}; portfolio={n:{} for n in COMPARE}; ledger={n:{} for n in COMPARE}
        portfolio_base={}
        for c,a in anchors.items():
            data=fixed_pair(c,a,common,clocks,book[c],assets,a['v7_existing']); fee=Z1.FEES[c]
            closed=clocks[OLD_LAST][1]
            assert [x for x in data['crypto_orders'] if x['timestamp']<=closed]==orders[c]['normal_orders']['crypto']
            assert [x for x in data['v7_orders'] if x['timestamp']<=closed]==orders[c]['normal_orders']['v7']
            ref,ref_common=nested(days,clocks,data,fee,{})
            exact=old[c]['rows']; seen={q['date']:q for q in ref}
            assert all(isclose(x['equity'],seen[x['date']]['equity'],rel_tol=1e-12) for x in exact)
            control,_,_=outer(common,first_portfolio,LAST,ref_common,data['semi'],fee)
            portfolio_base[c]=control
            for n in COMPARE:
                original_days=[d for d in days if OLD_FIRST<=d<=OLD_LAST]
                original_target=hold_layer(original_days,basket,checks,levels,data['daily'],n)
                original,_=w.replay(original_days,data['daily'],fee,original_target)
                assert original==frozen[n][c]['regular']
                target=hold_layer(days,basket,checks,levels,data['daily'],n)
                early,cpx=nested(days,clocks,data,fee,target)
                late,lpx=nested(days,clocks,data,fee,delayed(target))
                f,l=w.metrics(early,ref),w.metrics(late,ref)
                full[n][c]={'全窗':f,'晚一日':l,**{k:window_metrics(early,ref,left,right,365.) for k,left,right in split}}
                base,_,transfers=outer(common,first_portfolio,LAST,cpx,data['semi'],fee)
                slower,_,late_transfers=outer(common,first_portfolio,LAST,lpx,data['semi'],fee)
                portfolio[n][c]={'全窗':window_metrics(base,control,first_portfolio,LAST,252.),
                                 '晚一日':window_metrics(slower,control,first_portfolio,LAST,252.)}
                ledger[n][c]=dict(crypto=early,late_crypto=late,portfolio=base,late_portfolio=slower,
                                  transfers=transfers,late_transfers=late_transfers)
            print(c,'扩窗原成交、原净值前缀核对通过',flush=True)
        render(full,portfolio,first_portfolio)
        jm8_v11.write_frozen(RUN/'ledger.json',dict(candidates=ledger,portfolio_base=portfolio_base))
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,
              start_portfolio=first_portfolio,crypto=full,portfolio=portfolio,protocol_sha256=Z1.digest(RUN/'protocol.json'),
              artifacts_sha256={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}))
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
