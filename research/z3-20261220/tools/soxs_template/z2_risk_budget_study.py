"""Compare staged structure risk budgets with a frozen full Z2 portfolio."""

from datetime import date
from math import fsum, log
from pathlib import Path
from statistics import mean

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_crypto_price_levels as levels, z2_risk_budget_baseline as baseline
from .backtest_catalog import catalog_lock, read_json

review, Z1, w = baseline.review, baseline.Z1, baseline.w
ID, VERSION = 'z2-structure-budget', '0.1.0'
RUN = baseline.RUN.parent / f'{ID}_20261206'
TTL = 8
DOSE = (.025,.075)
CASES = {
    f'z2-structure-budget-{i:02d}@{VERSION}': dict(label=name,basket=basket,band=band,mode=mode,combine=combine)
    for i,(name,basket,band,mode,combine) in enumerate((
        ('周结构邻档偏窄','原山寨',.25,'week','minimum'),
        ('周结构中间档','原山寨',.50,'week','minimum'),
        ('周结构邻档偏宽','原山寨',1.,'week','minimum'),
        ('周结构要求BTC同向','原山寨',.50,'quorum','minimum'),
        ('固定ETH与SOL','固定两币',.50,'week','minimum'),
        ('BTC独立周结构',levels.prior.BTC,.50,'week','minimum'),
        ('十四日跌幅同剂量','原山寨',0.,'drawdown','minimum'),
        ('周结构替换周收盘','原山寨',.50,'week','replace'),
    ),1)
}
FOLDS = (('2023','2023-01-01','2023-12-31'),('2024','2024-01-01','2024-12-31'),
         ('2025','2025-01-01','2025-12-31'),('2026','2026-01-01',review.LAST))
PHASES = (('2022下跌','2022-01-03','2022-12-31'),('2023至2024修复','2023-01-01','2024-12-31'),
          ('三腿','2021-10-06',w.CLOCK.SEAM),('四腿',w.CLOCK.SEAM,review.LAST),
          ('合约重叠','2026-07-29',review.LAST))


def inputs(books):
    days=list(books['baskets']['原山寨'])
    values={k:[log(b[d]) for d in days] for k,b in books['baskets'].items() if all(d in b for d in days)}
    ranges={k:levels.zones(days,p)['周'] for k,p in values.items()}
    return days,values,ranges


def plan(days, values, ranges, gross, spec):
    basket=spec['basket']
    p, band, mode=values[basket],spec['band'],spec['mode']
    btc=levels.prior.BTC
    changes, audit={},[]
    signal=None
    reserve=0.
    recovery=0
    reclaimed=False
    last=1.
    for i,d in enumerate(days):
        if d not in gross:
            continue
        why=None
        if signal is not None:
            first,center,edge=signal
            elapsed=i-first
            if elapsed>=TTL or gross[d]<.05:
                signal=None
                reserve=0.
                why='到期或原仓较轻'
            elif p[i]>=center:
                recovery+=1
                reclaimed=True
                if recovery>=2 or not reserve:
                    signal=None
                    reserve=0.
                why='收复支撑分步回补'
            else:
                if recovery:
                    why='收复后再跌破'
                recovery=0
                other=ranges[btc].get(i)
                vote=mode!='quorum' or (other is not None and p[i]<edge and
                     levels.outside(values[btc][i],other,-1,band))
                if elapsed==1 and p[i]<edge and vote:
                    reserve=DOSE[0]
                    why='第二次带外收盘'
                elif elapsed==3 and reserve and not reclaimed and p[i]<edge and vote:
                    reserve=DOSE[1]
                    why='持续跌破，扩大保护'
        if signal is None and i>=14 and gross[d]>=.50:
            zone=ranges[basket].get(i)
            if mode=='drawdown':
                center=edge=p[i-14]+log(.90)
            elif zone is not None:
                center=zone[0]
                edge=center-band*zone[2]
            else:
                continue
            if p[i]<edge<=p[i-1]:
                signal=(i,center,edge)
                recovery=0
                reclaimed=False
        taper=signal is not None and i-signal[0]==TTL-1
        current=1.-reserve*(.5 if recovery or taper else 1.)
        if current!=last:
            changes[d]=current
            audit.append(dict(date=d,retention=current,reason=why or '期限前分步回补'))
            last=current
    return changes,audit


def model(book, dates, agenda, cost, *, ideal=None):
    days, clocks, start=dates
    close={review.closes(d):v for d,v in book['daily'].items()}
    common={t[1]:book['common'][d] for d,t in clocks.items()}
    fee=Z1.FEES[cost]
    tape, trades=review.nightly(close,common,agenda,fee)
    if ideal is not None:
        previous=None
        relative=None
        for stamp,(value,gross) in sorted(tape.items()):
            # One coefficient per dated daily session also applies to its common-close marks.
            q=ideal(stamp)
            relative=value if relative is None else relative*(1.+q*(value/previous-1.))
            tape[stamp]=relative,gross*q
            previous=value
    crypto=[dict(date=d,equity=float(tape[review.closes(d)][0]),gross=float(tape[review.closes(d)][1])) for d in days]
    crypto_common={d:tape[t[1]] for d,t in clocks.items()}
    session=sorted(clocks)
    result,_=review.PH.F.evaluate(session,start,days[-1],crypto_common,book['semi'],fee)
    portfolio=[dict(date=d,equity=float(q),crypto_equity=float(a),v7_equity=float(b),gross=float(g))
               for d,q,(a,b),g in zip((d for d in session if d>=start),result['nav'],result['leg'],result['gross'],strict=True)]
    overlay=[dict(x,turnover=x['notional']/tape[x['timestamp']][0]) for x in trades]
    return dict(crypto=crypto,portfolio=portfolio,overlay=overlay,outer=result['trades'])


def metric(rows, baseline_rows, annual, left, right):
    from .z2_two_phase_drawdown import profile
    a=[r for r in rows if left<=r['date']<=right]
    b=[r for r in baseline_rows if left<=r['date']<=right]
    days=[r['date'] for r in a]
    assert days==[r['date'] for r in b] and len(a)>=2
    value=[r['equity'] for r in a]
    comparison=[r['equity'] for r in b]
    m=review.PH.F.engine.nav_stats(value,days,annual=annual)
    risk=profile(a,w.CLOCK.SEAM)
    r=[log(y/x) for x,y in zip(value,value[1:])]
    s=[log(y/x) for x,y in zip(comparison,comparison[1:])]
    upside=fsum(y for y in s if y>0.)
    return dict(m,relative=(value[-1]/value[0])/(comparison[-1]/comparison[0])-1.,
                upside_capture=fsum(x for x,y in zip(r,s,strict=True) if y>0.)/upside if upside else None,
                drawdown_count=risk['counts'],deep_closes=risk['closes_at_10'],longest_drawdown_days=risk['longest_underwater_days'],
                ulcer_index=risk['ulcer_index'],average_gross=mean(x['gross'] for x in a))


def performance(x, benchmark, dates, rebounds, exposures=False):
    days,_,start=dates
    full={k:metric(x[k],benchmark[k],rate,x[k][0]['date'],days[-1])
          for k,rate in (('crypto',365.),('portfolio',252.))}
    folds={label:metric(x['portfolio'],benchmark['portfolio'],252.,left,right) for label,left,right in FOLDS}
    phases={label:metric(x['portfolio'],benchmark['portfolio'],252.,left,right) for label,left,right in PHASES}
    years=(date.fromisoformat(days[-1])-date.fromisoformat(days[0])).days/365.25
    flows=dict(overlay_orders=len(x['overlay']),overlay_fees=fsum(o['fee'] for o in x['overlay']),
               overlay_turnover=fsum(o['turnover'] for o in x['overlay'])/years,
               portfolio_transfers=len(x['outer']),portfolio_transfer_fees=fsum(o[3] for o in x['outer']))
    out=dict(full=full,folds=folds,phases=phases,execution=flows)
    if exposures:
        out['missed']=w.missed(x['crypto'],benchmark['crypto'],rebounds)
    assert start==x['portfolio'][0]['date']
    return out


def schedule_for(days, changes, parent, spec, lag):
    risk=w.schedule(days,changes,lag)
    return w.ablation.combine(parent,risk) if spec['combine']=='minimum' else risk


def ratio(candidate, base, end=None):
    keep=lambda rows: fsum(r['gross'] for r in rows if end is None or r['date']<end)
    return keep(candidate['crypto'])/keep(base['crypto'])


def render(rows,bench):
    lines=[f'# 多周期风险预算首次组合回测 `{ID}@{VERSION}`','',
           '正式基准为 `z2@1.3.0`。同一费用、同一资金起点，组合按候选加密曲线重算外层调拨。'
           '敞口匹配用正常基准加密净值的收益与实际总名义做常数缩放，新增费用为零。全窗同敞口对照是研究诊断。'
           '逐年另用当年开始前的曲线校准，所有时序外推仍属于已见历史。','',
           '| 名称与编号 | 成本 | 组合年化 | 组合终值差 | 最大回撤 | ≥10%回撤次数 | Calmar | 匹配后 Calmar 差 | 再晚日线终值差 |',
           '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for n, comparisons in rows.items():
        for cost,x in comparisons.items():
            a=x['normal']['full']['portfolio']; m=x['matched']['full']['portfolio']
            b=x['late']['full']['portfolio']
            fields=f"{a['cagr']:.2%} | {a['relative']:+.3%} | {a['drawdown']:.2%} | {a['drawdown_count']['0.1']}"
            lines.append(f"| {CASES[n]['label']} `{n}` | {cost} | {fields} | {a['calmar']:.4f} | "
                         f"{a['calmar']-m['calmar']:+.4f} | {b['relative']:+.3%} |")
    lines+=['',f"正式 Z2 组合 Calmar 主／压力为 {bench['main']['full']['portfolio']['calmar']:.4f}／"
              f"{bench['stress']['full']['portfolio']['calmar']:.4f}。",'']
    atomic_write(RUN/'report.md',('\n'.join(lines)).encode())


def run():
    source=review.D.ROUTE.source_files((baseline.RUN,levels.RUN))
    source[Path(__file__)]=Z1.digest(Path(__file__))
    snap=read_json(baseline.RUN/'ledger.json')
    books=snap['books']; days=snap['days']; dates=days,snap['clocks'],snap['portfolio_start']
    market_days,values,ranges=inputs(snap)
    rebounds=w.rebound_windows(days,snap['baskets']['原山寨'],snap['waves'])
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=baseline.BASE,variants=CASES,
                  capital=read_json(baseline.RUN/'protocol.json')['capital'],costs=Z1.FEES,
                  windows=dict(crypto=[days[0],days[-1]],portfolio=[dates[-1],days[-1]],folds=FOLDS,phases=PHASES),
                  parameters=dict(first_cut=DOSE[0],later_cut=DOSE[1],ttl=TTL,exposure_gate=.50,low_gross_exit=.05),
                  execution='UTC20 按完成日线确认，下一日线执行，另延迟一日。组合使用原共同收盘算法。',
                  scoring='双成本完整组合和子仓，与原版、无增量费用平均名义匹配、逐年事前名义匹配对照。',
                  data_visibility=dict(evidence_class='已见历史',sources={f.relative_to(Z1.REPO).as_posix():h for f,h in source.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        results={k:{} for k in CASES}; ledger={k:{} for k in CASES}; controls={}
        for c,book in books.items():
            parent=dict(book['schedule'])
            official=model(book,dates,parent,c)
            for k in ('crypto','portfolio'):
                rows=[r if k=='crypto' else {a:v for a,v in r.items() if a!='gross'} for r in official[k]]
                assert baseline.matches(rows,book['baseline']['regular'][k])
            controls[c]=performance(official,official,dates,rebounds,True)
            gross={d:v[1] for d,v in book['daily'].items()}
            for n,spec in CASES.items():
                decisions,audit=plan(market_days,values,ranges,gross,spec)
                prefix=plan(market_days[:-30],values,ranges,gross,spec)[0]
                assert prefix=={d:v for d,v in decisions.items() if d<=market_days[-31]}
                orders=schedule_for(days,decisions,parent,spec,1)
                normal=model(book,dates,orders,c)
                late=model(book,dates,schedule_for(days,decisions,parent,spec,2),c)
                exposure=ratio(normal,official)
                matched=model(book,dates,parent,c,ideal=lambda _: exposure)
                assert abs(mean(x['gross'] for x in normal['crypto'])-mean(x['gross'] for x in matched['crypto']))<1e-10
                learned={int(left[:4]):ratio(normal,official,left) for _,left,_ in FOLDS}
                boundaries=[(review.closes(f'{year}-01-01'),q) for year,q in learned.items()]
                def coefficient(stamp):
                    return next((q for t,q in reversed(boundaries) if stamp>=t),1.)
                walk_match=model(book,dates,parent,c,ideal=coefficient)
                outputs={k:performance(case,official,dates,rebounds,k=='normal')
                         for k,case in (('normal',normal),('late',late),('matched',matched),('walk_match',walk_match))}
                outputs.update(exposure_ratio=exposure,calibrations=learned,
                               non_overlapping_stages=sum(x['reason']=='第二次带外收盘' for x in audit))
                results[n][c]=outputs
                ledger[n][c]=dict(normal=normal,matched=matched['portfolio'],walk_match=walk_match['portfolio'],
                                  decisions=audit,targets=[[t,v] for t,v in sorted(orders.items())])
            ledger['baseline']=ledger.get('baseline',{})|{c:official}
            print(c,'八项候选与同敞口对照完成',flush=True)
        render(results,controls)
        jm8_v11.write_frozen(RUN/'ledger.json',ledger)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,baseline=controls,candidates=results,
            protocol_sha256=Z1.digest(RUN/'protocol.json'),artifacts_sha256={f:Z1.digest(RUN/f) for f in ('ledger.json','report.md')}))
    baseline.update_state(completed=[baseline.RUN.name,RUN.name],next_task='读双成本结果，复查执行敏感、阶段贡献和信号重叠')


if __name__=='__main__':
    run()
