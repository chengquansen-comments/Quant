"""Test equal-notional BTC tilts with Factor Hub on the official Z2 replay."""

from datetime import date, timedelta
from hashlib import sha256
import json
from math import fsum, isclose, log, log1p
from pathlib import Path
from statistics import median
import subprocess

import numpy as np

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z2_btc_alt_structure_check as earlier, z2_pressure_release_recovery as pressure
from . import z2_risk_budget_study as scoring
from .backtest_catalog import catalog_lock, read_json

b, r, Z1, PH = scoring.baseline, scoring.review, scoring.Z1, scoring.review.PH
ID, VERSION = 'z2-factor-strength', '0.1.0'
RUN = b.RUN.parent / f'{ID}-verified_20261207'
BASE, PARENT = b.BASE, 'z2-pressure-release-01@0.1.0'
SEAM = scoring.w.CLOCK.SEAM
BTC, ALTS = PH.CORE.BTC, tuple(PH.CORE.ALTS)
GO = Z1.REPO / 'tools/z2_factor_strength/main.go'
CAP, FULL = .30, log1p(.08)
CASES = dict(lead15='15 日相对强弱', matched='三腿、四腿平均新增 BTC 目标匹配',
             prior='固定比例逐年仅用过去校准', lead21='21 日期限邻档', late='15 日额外延迟一根日线')
IDS = {n:f'z2-strength-{n}@{VERSION}' for n in CASES}


def factors(prices):
    output = {15:{},21:{}}
    specs = [dict(id=name,version='1.0.0',params={'window':span})
             for span in output for name in ('return.log','relation.strength')]
    for universe in ((BTC,*ALTS[:2]), (BTC,*ALTS)):
        days = sorted(set.intersection(*(set(prices[s]) for s in universe)))
        request = dict(days=days,assets=universe,prices={s:prices[s] for s in universe},factors=specs)
        proc = subprocess.run(['go','run','./tools/z2_factor_strength'],cwd=Z1.REPO,
                              input=canonical(request),stdout=subprocess.PIPE,check=True)
        series = {(int(x['params']['window']),x['id'],x['asset']):x['values'] for x in json.loads(proc.stdout)}
        for span, scores in output.items():
            for i,d in enumerate(days[span:],span):
                own = series[span,'return.log',BTC][i]
                spread = -median(series[span,'relation.strength',s][i] for s in universe[1:])
                actual = {s:log(prices[s][d]/prices[s][days[i-span]]) for s in universe}
                assert isclose(own,actual[BTC],abs_tol=1e-12)
                assert isclose(spread,actual[BTC]-median(actual[s] for s in universe[1:]),abs_tol=1e-12)
                if (d<=SEAM)==(len(universe)==3):
                    scores[d] = (own,spread)
    return output


def allocation(d, feature, delay):
    known = (date.fromisoformat(d)-timedelta(days=delay)).isoformat()
    own, lead = feature.get(known,(0.,0.))
    return CAP*max(0.,min(1.,lead/FULL)) if own>0. else 0.


def eligibility(row):
    return fsum(v for s,v in row.items() if s!=BTC) if row.get(BTC,0.)==0. else 0.


def applied_targets(base, fractions):
    parts=[]
    for phase in base:
        targets={}
        for d,w in phase.items():
            share=fractions.get(d,0.)
            # The four-leg warmup must stay identical through handoff.
            if not share or not eligibility(w) or (len(w)==4 and d<=SEAM):
                targets[d]=w
                continue
            amount=eligibility(w)*share
            changed={s:(amount if s==BTC else v*(1.-share)) for s,v in w.items()}
            assert all(v>=0. for v in changed.values())
            assert isclose(fsum(w.values()),fsum(changed.values()),rel_tol=1e-12,abs_tol=1e-12)
            targets[d]=changed
        parts.append(targets)
    return tuple(parts)


def matching(base, days, old_cash, weekly, indicator):
    targets=base[0]|{d:w for d,w in base[1].items() if d>SEAM}
    caps=[1.,1.]
    changes=iter(sorted((stamp,layer,target) for layer,ledger in enumerate((old_cash,weekly))
                        for stamp,target in ledger.items()))
    pending=next(changes,None)
    weights={}
    for d in days:
        t=r.closes(d)
        while pending is not None and pending[0]<=t:
            _,layer,target=pending
            caps[layer]=target
            pending=next(changes,None)
        weights[d]=eligibility(targets[d])*caps[0]*caps[1]

    def average(ds):
        n=fsum(weights[d] for d in ds)
        return fsum(weights[d]*indicator[d] for d in ds)/n if n else 0.

    phase={k:average([d for d in days if (d<=SEAM)==k]) for k in (True,False)}
    matched={d:phase[d<=SEAM] for d in days}
    assert isclose(fsum(weights[d]*matched[d] for d in days),fsum(weights[d]*indicator[d] for d in days),abs_tol=1e-12)
    prior={}
    for d in days:
        k=(d[:4],d<=SEAM)
        if k not in prior:
            earlier=[q for q in days if q[:4]<d[:4]]
            same=[q for q in earlier if (q<=SEAM)==k[1]]
            prior[k]=average(same if any(weights[q] for q in same) else earlier)
    return weights, phase, matched, {d:prior[d[:4],d<=SEAM] for d in days}


def support(days, score, weights):
    groups={}
    for d in days:
        known=(date.fromisoformat(d)-timedelta(days=1)).isoformat()
        if weights[d]<=0. or known not in score:
            continue
        own, lead=score[known]
        group='BTC未涨或未领先' if own<=0. or lead<=0. else '正领先未满档' if lead<FULL else '满档'
        groups.setdefault(group,[]).append(d)
    return {k:dict(days=len(ds),episodes=len(blocks(ds)),years=sorted({d[:4] for d in ds}),
                   after_hype=sum(d>SEAM for d in ds)) for k,ds in groups.items()}


def replay(context, targets, name):
    cfg,cost,slip,pre,pre_market,market,opts,closes,archive,build,_=context
    return PH.stitch({name:targets},pre,pre_market,cfg,market,opts,build(),closes,archive,cost,slip,Z1.FEES[cost])[name]


def official_pair(cost, raw, prices, book, dates, v7):
    assets={s:{d:(p,0.) for d,p in rows.items()} for s,rows in prices.items()}
    clocks=dates[1]
    pair=r.fixed_pair(cost,raw,sorted(clocks),clocks,v7,assets,raw['v7_existing'])
    for key in ('daily','common','semi'):
        assert set(pair[key])==set(book[key])
        assert all(all(isclose(x,y,rel_tol=1e-12,abs_tol=1e-12) for x,y in zip(q,book[key][d],strict=True))
                   for d,q in pair[key].items())
    return {o['timestamp']:o['target'] for o in pair['crypto_orders']}


def evaluate(mark, book, dates, old_cash, weekly, cost, raw):
    days,clocks,_=dates
    first=PH.CRYPTO_START
    arr=mark['hourly']
    def mark_at(t):
        return tuple(arr[(t-first)//PH.HOUR])
    daily={r.closes(d):mark_at(r.closes(d)) for d in days}
    common={t[1]:mark_at(t[1]) if t[1]>=first else raw['crypto'][d] for d,t in clocks.items()}
    values,_=r.nightly(daily,common,old_cash,Z1.FEES[cost])
    pair=dict(daily={d:values[r.closes(d)] for d in days},common={d:values[t[1]] for d,t in clocks.items()},semi=book['semi'])
    out=scoring.model(pair,dates,weekly,cost)
    fills={}
    last=r.closes(days[-1])
    for segment, rows in (('three',mark['pre_fills']),('four',mark['post_fills'])):
        orders=[q for q in rows if q['timestamp']<last]
        fills[segment]=dict(trades=len(orders),btc_trades=sum(q['symbol']==BTC for q in orders),
                            notional=fsum(abs(q['delta'])*q['price'] for q in orders),fees=fsum(q['fee'] for q in orders))
    out['contract_trades']=fills
    return out


def blocks(active):
    result=[]
    for d in active:
        if result and (date.fromisoformat(d)-date.fromisoformat(result[-1][1])).days<=3:
            result[-1]=(result[-1][0],d)
        else:
            result.append((d,d))
    return result


def attribution(days, actual, ref, spans):
    a,z=({q['date']:q['equity'] for q in x['crypto']} for x in (actual,ref))
    ix={d:i for i,d in enumerate(days)}
    def contribution(span):
        start,stop=span
        u=days[max(0,ix[start]-1)]
        v=days[min(ix[stop]+1,len(days)-1)]
        return (a[v]/a[u])/(z[v]/z[u])-1.
    return max(spans,key=contribution)


def render(results):
    lines=[f'# Z2 因子库仓内转配研究 `{ID}@{VERSION}`','',
           '对照为正式 `z2@1.3.0`。基准双成本分腿模拟与净值对账，候选保持逐日目标总名义。'
           '原临时保护、周保护与 V7 使用正式排程，组合调拨重算。固定匹配按目标名义计算。', '',
           '| 版本 | 成本 | 组合终值差 | 加密终值差 | 组合最大回撤 | ≥10%回撤次数 | 组合 Calmar | 上涨捕获 | 倾斜日／独立段 |',
           '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for n,by in results.items():
        for c,x in by.items():
            a=x['metrics']['full']['portfolio']; z=x['metrics']['full']['crypto']
            lines.append(f"| {n} | {c} | {a['relative']:+.3%} | {z['relative']:+.3%} | {a['drawdown']:.2%} | "
                         f"{a['drawdown_count']['0.1']} | {a['calmar']:.4f} | {a['upside_capture']:.3%} | {x['active_days']}／{x['episodes']} |")
    lines+=['','| 成本 | 15 日对同名义固定终值差 | 15 日对逐年固定终值差 | 三腿终值差 | 四腿终值差 | 原生重叠期终值差 | 撤销最大贡献后终值差 |',
            '|---|---:|---:|---:|---:|---:|---:|']
    for c,x in results[IDS['lead15']].items():
        a=x['metrics']['full']['portfolio']['relative']
        p=x['metrics']['phases']
        fixed,prior=(results[IDS[k]][c]['metrics']['full']['portfolio']['relative'] for k in ('matched','prior'))
        lines.append(f"| {c} | {(1.+a)/(1.+fixed)-1.:+.3%} | {(1.+a)/(1.+prior)-1.:+.3%} | {p['三腿']['relative']:+.3%} | "
                     f"{p['四腿']['relative']:+.3%} | {p['合约重叠']['relative']:+.3%} | {x['omission']['relative']:+.3%} |")
    lines+=['','全部为已见历史。长窗包含晴雨历史代理，原生合约重叠单列。'
            '同窗固定匹配属于事后对照。合约成交以原标记、滑点、费用与资金费模拟，因子只使用完成日线。','']
    atomic_write(RUN/'report.md',('\n'.join(lines)).encode())


def run():
    hashes=b.D.ROUTE.source_files((b.RUN,r.RUN,pressure.RUN,earlier.RUN,b.D.RESEARCH.P.RUN,b.D.CLOCK.AUDIT))
    pointer=read_json(b.official.z2.SERIES_ACTIVE)
    assert pointer['version']==b.official.VERSION
    hashes[b.official.REGISTRATION]=pointer['sha256']
    snapshot=read_json(b.RUN/'ledger.json')
    days=snapshot['days']; dates=days,snapshot['clocks'],snapshot['portfolio_start']
    for path in (Path(__file__),GO,*sorted((Z1.REPO/'internal/quant/factorhub').glob('*.go'))):
        hashes[path]=Z1.digest(path)
    registered,_,btc,ctx,plans,_,fresh=pressure.prepare()
    hashes.update(fresh)
    Z1.verify_hashes(hashes)
    inputs={s:snapshot['baskets'][s] for s in (BTC,*ALTS)}
    scores=factors(inputs)
    prices={**inputs,BTC:btc}
    anchor=read_json(b.D.RESEARCH.P.RUN/'anchor_marks.json')['anchors']
    v7=read_json(b.D.CLOCK.AUDIT/'v7_input_export.json')
    rebound=scoring.w.rebound_windows(days,snapshot['baskets']['原山寨'],snapshot['waves'])
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants={IDS[n]:v for n,v in CASES.items()},
        windows=dict(crypto=[days[0],days[-1]],portfolio=[dates[-1],days[-1]],seam=SEAM,phases=scoring.PHASES),
        capital=dict(portfolio=100000,crypto_three=registered['seed'],crypto_four=ctx['main'][6]['seed']),
        costs=dict(outer=Z1.FEES,underlying_fee=registered['fee'],underlying_slippage=registered['slippage'],funding='原路径实际资金费'),
        parameters=dict(windows=[15,21],cap=CAP,relative_full_at_log=FULL,require_btc_positive=True,only_without_native_btc=True,
                        minimum_episode_spacing=3,matching='按执行时刻已生效的两层现金保护目标加权 BTC 新增名义'),
        execution='UTC20 因子线后下一根 UTC20 目标生效，另加一根延迟。原底部敞口上限与现金保护使用正式版本，外层原规则复算。',
        scoring='双成本、同窗固定与逐年事前固定、逐段撤销最大贡献、真实合约重叠、收益与回撤及反弹成本。',
        data_visibility=dict(evidence_class='已见历史重建',factor_panel_sha256=sha256(canonical(inputs)).hexdigest(),
             sources={p.relative_to(Z1.REPO).as_posix():v for p,v in hashes.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print('因子与三个对照的双成本协议已冻结',flush=True)
        results={n:{} for n in (BASE,*IDS.values())}; ledger={n:{} for n in results}
        for c,book in snapshot['books'].items():
            base=plans[c][PARENT]
            base_replay=replay(ctx[c],base,BASE)
            limit=(r.closes(days[-1])-PH.CRYPTO_START)//PH.HOUR+1
            assert np.allclose(base_replay['hourly'][:limit],anchor[c]['crypto_hour'][:limit],rtol=1e-12,atol=1e-13)
            old_cash=official_pair(c,anchor[c],prices,book,dates,v7[c]); weekly=dict(book['schedule'])
            control=evaluate(base_replay,book,dates,old_cash,weekly,c,anchor[c])
            for k in ('crypto','portfolio'):
                path=[q if k=='crypto' else {f:v for f,v in q.items() if f!='gross'} for q in control[k]]
                assert b.matches(path,book['baseline']['regular'][k]),(c,k)
            results[BASE][c]=dict(metrics=scoring.performance(control,control,dates,rebound,True),active_days=0,episodes=0,
                                  contracts=control['contract_trades'])
            ledger[BASE][c]=control
            lead={d:allocation(d,scores[15],1) for d in days}
            w,q,fixed,prior=matching(base,days,old_cash,weekly,lead)
            shares=dict(lead15=lead,matched=fixed,prior=prior,lead21={d:allocation(d,scores[21],1) for d in days},
                        late={d:allocation(d,scores[15],2) for d in days})
            for mode, fraction in shares.items():
                n=IDS[mode]
                active=[d for d in days if w[d]*fraction[d]>0.]
                spans=blocks(active)
                altered=applied_targets(base,fraction)
                joined=replay(ctx[c],altered,n)
                actual=evaluate(joined,book,dates,old_cash,weekly,c,anchor[c])
                output=dict(metrics=scoring.performance(actual,control,dates,rebound,True),active_days=len(active),episodes=len(spans),
                            target_increment_mean=fsum(w[d]*fraction[d] for d in days)/len(days),
                            target_average_by_phase={str(k):fsum(w[d]*fraction[d] for d in days if (d<=SEAM)==k)/
                                sum((d<=SEAM)==k for d in days) for k in (True,False)},contracts=actual['contract_trades'])
                if mode=='matched':
                    output['fixed_fraction_of_eligible_alt_nominal']={'three':q[True],'four':q[False]}
                if mode=='lead15':
                    output['factor_support']=support(days,scores[15],w)
                    start,stop=attribution(days,actual,control,spans)
                    restored={d:v for d,v in fraction.items() if not start<=d<=stop}
                    s=replay(ctx[c],applied_targets(base,restored),f'{n}-omission')
                    x=evaluate(s,book,dates,old_cash,weekly,c,anchor[c])
                    output['omission']=dict(start=start,stop=stop,**scoring.metric(x['portfolio'],control['portfolio'],252.,dates[-1],days[-1]))
                results[n][c]=output
                ledger[n][c]=dict(daily=actual['crypto'],portfolio=actual['portfolio'],spans=spans,
                                  shifts={d:w[d]*fraction[d] for d in active})
                print(c,n,'回放完成',flush=True)
        render(results)
        jm8_v11.write_frozen(RUN/'ledger.json',ledger)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,results=results,
            protocol_sha256=Z1.digest(RUN/'protocol.json'),artifacts_sha256={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}))
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
