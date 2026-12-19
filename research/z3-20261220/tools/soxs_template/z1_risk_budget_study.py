"""One prespecified separated-account challenger to frozen Z1, with identical shock paths."""

from datetime import datetime
from math import isclose
from pathlib import Path

import numpy as np

from tools.data_center.storage import UTC, atomic_write
from tools.market import jm8
from . import z1_audit_engine as book
from .backtest_catalog import read_json
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .z1_audit_statistics import csv_write, indices, stationary_indices


ROOT = Path(__file__).resolve().parents[2] / 'data/local/soxs_template'
AUDIT = ROOT / 'research/z1-independent-falsification_20261129T131809_284244Z'
STUDY = 'z1-separated-risk-budget'
ACTIVE, EXPO, REVIEW = .8, 1., .35
SHARES = (.55, .45)
FEES = {'main': .001, 'stress': .003}
RANDOM = 2026112920
REFERENCE = 'z1'
POLICY = 'segregated_cap'
RULES = (REFERENCE, 'fixed45', 'segregated_hold', 'segregated_cash', POLICY)
SAMPLE = '2022-01-03'
NATIVE = '2026-07-29'


def fund(owned, reserve, target, gross, fee):
    equity = owned + reserve
    direction = 1 if target * equity > owned else -1
    drag = gross * fee
    invested = target * (equity + direction * drag * owned) / (1 + direction * drag * target)
    notional = abs(invested - owned) * gross
    charge = notional * fee
    idle = equity - invested - charge
    if idle < -equity * 1e-12 or not isclose(invested + idle + charge, equity, rel_tol=1e-12):
        raise ValueError('venue funding did not reconcile')
    return invested, max(idle, 0.), notional, charge


def separated(days, prices, tradable_gross, risk, regime, *, delay, fee, partial=1., detail=False):
    """Hold reserve separately at each venue; queue changes using only closed marks."""
    review = book.clocks(days)
    qty = [100_000. * SHARES[i] * (1. if regime == 'segregated_hold' else ACTIVE) / prices[0,i] for i in range(2)]
    idle = [0. if regime == 'segregated_hold' else 100_000. * x * (1. - ACTIVE) for x in SHARES]
    nav, gross, economic, unused = [np.empty(len(days)) for _ in range(4)]
    queued = [None,None]
    transfers, signals = [], []
    ledger = []
    for i,d in enumerate(days):
        a, b = [qty[j] * prices[i,j] for j in range(2)]
        capital = [a,b]
        before = sum(capital) + sum(idle)
        for j in range(2):
            item = queued[j]
            if item and item[0] == i:
                _, signal, target = item
                queued[j] = None
                observed = capital[j] / (capital[j] + idle[j])
                effective = observed + (target - observed) * partial
                capital[j],idle[j],vol,charge = fund(capital[j],idle[j],effective,tradable_gross[i,j],fee)
                qty[j] = capital[j] / prices[i,j]
                transfers.append((d,signal,vol/before,charge,j))
        after = sum(capital) + sum(idle)
        if after <= 0:
            raise ValueError(f'nonpositive equity on {d}')
        nav[i] = after
        gross[i] = sum(capital[j] * tradable_gross[i,j] for j in range(2))/after
        economic[i] = sum(capital[j] * risk[i,j] for j in range(2))/after
        unused[i] = sum(idle) / after
        if detail:
            ledger.append((d,*capital,*idle,after,gross[i],economic[i]))
        if i == 0 or regime == 'segregated_hold':
            continue
        monthly = 'month' in review[i]
        for j in range(2):
            if queued[j] is not None:
                continue
            observed = capital[j]/(capital[j]+idle[j])
            target = ACTIVE
            if regime == POLICY:
                target = min(ACTIVE, EXPO/max(risk[i,j],1e-12))
            if abs(target-observed)>1e-10 and (monthly or (regime == POLICY and observed > target)):
                queued[j] = i+delay,d,target
                signals.append((d,j,target))
    return dict(nav=nav,gross=gross,economic=economic,reserve=unused,trades=transfers,signals=signals,ledger=ledger)


def evaluate(days, prices, gross, risk, rule, *, delay=1, fee=.001, partial=1., detail=False):
    if rule in (REFERENCE,'fixed45'):
        outer = book.Rule() if rule == REFERENCE else book.Rule(.45, 0.)
        x = book.outer(days,prices,gross,outer,fee_rate=fee,delay=delay,fill=partial,detail=True)
        x['economic'] = (x['leg'] * risk).sum(axis=1)/x['nav']
        x['reserve'] = np.zeros(len(days))
        x['ledger'] = [(d,*leg,0.,0.,nav,g,eg) for d,leg,nav,g,eg in
                       zip(days,x['leg'],x['nav'],x['gross'],x['economic'],strict=True)] if detail else []
        return x
    return separated(days,prices,gross,risk,rule,delay=delay,fee=fee,partial=partial,detail=detail)


def metrics(r, dates):
    short = book.stats(r,dates)
    return dict(short,maximum_economic_gross=float(max(r['economic'])),
                above_1x_economic_gross=int(sum(r['economic']>1.+1e-12)),average_reserve=float(np.mean(r['reserve'])),
                active_trading_days=len({t[0] for t in r['trades']}),tail_under_review=short['drawdown']<REVIEW)


def inputs():
    index = read_json(AUDIT/'results.json')
    protocol = read_json(AUDIT/'protocol.json')
    if index['protocol_sha256'] != sha(AUDIT/'protocol.json'):
        raise ValueError('audit protocol binding mismatch')
    source = Path(protocol['source_files']['grid'])/'paired_marks.json'
    needed = ('v7_input_export.json','continuous_independent_marks.json','independent_replay_results.json','frozen_jm8.json')
    hashes = {str(AUDIT/name):index['artifacts_sha256'][name] for name in needed}
    hashes[str(source)] = protocol['data_visibility']['hashes'][str(source)]
    hashes.update({str(p):sha(p) for p in (Path(__file__),Path(book.__file__),AUDIT/'results.json',AUDIT/'protocol.json')})
    return source, hashes


def build_panels(data, v7, cost):
    days=sorted(data['closes'])
    prices,gross = (np.array([[data[key][cost][d][i] for key in ('jm8','v7')] for d in days]) for i in (0,1))
    raw={r['date']:r for r in v7[cost]['book']['ledger']}
    markets=v7[cost]['market']
    risk=gross.copy()
    for i,d in enumerate(days):
        v=raw[d]
        s=markets[d]['close_signed_notional']
        sleeves=v['units']/v['nav']
        if not isclose(sum(map(abs,s.values()))*sleeves,gross[i,1],rel_tol=1e-10,abs_tol=1e-12):
            raise ValueError(f'V7 gross is not reproduced from instrument inventory on {d}')
        risk[i,1] = sleeves * sum(abs(n) * (3. if s in ('SOXL','SOXS') else 1.) for s,n in s.items())
    return days, prices, gross, risk


def stress_prices(p, days):
    rr=np.log(p[1:]/p[:-1]); mu=rr.mean(axis=0); center=rr-mu; sd=center.std(axis=0,ddof=1)
    z=center/sd
    c=np.corrcoef(z.T)[0,1]
    orth=(z[:,1] - z[:,0]*c)/(1-c*c)**.5
    linked=mu+np.column_stack((z[:,0], .8*z[:,0]+.6*orth))*sd
    crash=rr.copy()
    crash[days.index('2024-03-05')-1] += np.log([.65,.8])
    return {k:np.vstack((np.ones(2),np.exp(r.cumsum(axis=0)))) for k,r in
            (('volatility_1p5',mu+1.5*center),('correlation_0p8',linked),('joint_gap',crash))}


def conditional_lows(stamps):
    record=read_json(AUDIT/'frozen_jm8.json')
    targets=read_json(jm8.EVIDENCE/'targets.json')['since2022']
    engine=jm8.study
    _,_,_,_,hourly,_,_,anchors,_,btc=engine.read_inputs()
    if btc != record['btc_input_sha256']:
        raise ValueError('JM8 inputs changed')
    start, stop = map(engine.jm7.jm6.bollinger.to_stamp,record['windows']['since2022'])
    outcome={}
    for c in FEES:
        x = book.crypto(hourly,targets[c],start,stop,anchors,seed=record['seed'],fee=record['fee'],
                       slip=record['slippage'][c],drift=record['drift'],maintenance=record['maintenance'])
        if x['limit_event']:
            raise ValueError('frozen JM8 risk ledger has a margin stop')
        raw={t:low/record['seed'] for t,_,_,low,_ in x['marks']}
        days=sorted(d for d in stamps if d>=SAMPLE)
        outcome[c] = {d:min(raw[j] for j in range(stamps[earlier]+3_600_000,stamps[d]+1,3_600_000))
                      for earlier,d in zip(days,days[1:])}
    return outcome


def low_path(r, p, days, crypto, v7):
    ledger=r['ledger']
    peaks=np.maximum.accumulate(r['nav'])
    rows=[]
    for i,d in enumerate(days[1:],1):
        _,a,b,c1,c2,*_=ledger[i-1]
        level=c1+c2+a*crypto[d]/p[i-1,0]+b*v7[d]/p[i-1,1]
        rows.append((1.-level/peaks[i-1],d))
    return dict(zip(('mdd_non_simultaneous_bound','end_of_interval'),max(rows)))


def resample(days, p, gross, risk, fee, seed):
    rng=np.random.default_rng(seed)
    returns = p[1:]/p[:-1]
    summary={k:[] for k in (REFERENCE,'segregated_cash',POLICY)}
    for _ in range(999):
        selected=stationary_indices(rng,len(returns),len(returns),20)
        hist=np.vstack((np.ones(2),np.cumprod(returns[selected],axis=0)))
        g=np.vstack((gross[0],gross[selected+1]))
        er=np.vstack((risk[0],risk[selected+1]))
        for name,rows in summary.items():
            q=evaluate(days,hist,g,er,name,fee=fee)
            d=1-q['nav']/np.maximum.accumulate(q['nav'])
            rows.append(float(max(d)))
    result={name:dict(median=float(np.median(q)),p90=float(np.quantile(q,.9)),
                      observed_ge_35=float(np.mean(np.array(q)>=REVIEW))) for name,q in summary.items()}
    a=np.array(summary[POLICY])-np.array(summary['segregated_cash'])
    result['paired_vs_static_cash']=dict(median_delta=float(np.median(a)),
                                        frequency_of_improvement=float(np.mean(a<0)))
    return result


def run():
    source, hashes = inputs()
    folder=ROOT/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    folder.mkdir(parents=True,exist_ok=False)
    save(folder,'protocol.json',dict(strategy_id=STUDY,baseline=REFERENCE,data_visibility=dict(hashes=hashes),
        parameters=dict(start_shares=SHARES,max_monthly_local_subscription=ACTIVE,observed_economic_gross_cap=EXPO,
            outer_drawdown_review=REVIEW,frequency='common XNYS close',fill_delays=[1,3],normal_cost=FEES,
            exposure_multiplier={'SOXL':3,'SOXS':3,'rest':1},bootstrap=dict(replications=999,block=20,seed=RANDOM)),
        windows=dict(primary=[SAMPLE,'2026-11-18'],legacy=[SAMPLE,'2026-07-28'],native=[NATIVE,'2026-11-18'],
                     late=['2024-01-02','2026-11-18'],historic=['2020-10-05','2026-11-18']),
        execution='会计与现金按场地隔离。月检才补充份额；每日共同收盘若经济名义量超过本地资金风险目标则计算减配。'
                  '下一共同收盘按降配或月度补配，额外分别测试三个收盘后、50%可成交和五倍外层费用。'
                  '保留子策略原路径。没有外层跨场地划转。ETF三倍为经济敞口代理，非盘中维持保证金。',
        scoring='一条预设风控，全年、2021早段和可用实约覆盖均保留。与相同场地账户加固定现金比较。'
                '检验同一批双成本历史、尾部冲击与成对区块下是否降低风险，及回报和换手代价。已见历史不能单独支持升级。'))
    digest=sha(folder/'protocol.json')
    print('RUN',folder,flush=True)
    try:
        verify_hashes(hashes)
        data = read_json(source)
        V7 = read_json(AUDIT/'v7_input_export.json')
        continuous = read_json(AUDIT/'continuous_independent_marks.json')
        lows = conditional_lows(data['closes'])
        outcome, ledger = {}, []
        for c,fee in FEES.items():
            rows=outcome[c]={}
            full, prices, gross, economic = build_panels(data,V7,c)
            idx=full.index(SAMPLE)
            days=full[idx:]
            p,g,r=prices[idx:],gross[idx:],economic[idx:]
            dd,tf,tg,tr=build_panels(continuous,V7,c)
            low_v={r['date']:r['intraday_lower_bound'] for r in V7[c]['book']['ledger']}
            for rule in RULES:
                output=rows[rule]={}
                normal=evaluate(days,p,g,r,rule,fee=fee,detail=True)
                past=100
                truncated=evaluate(days[:past],p[:past],g[:past],r[:past],rule,fee=fee)
                if not np.allclose(normal['nav'][:past],truncated['nav'],rtol=0,atol=0):
                    raise ValueError(f'future observations changed the first {past} sessions')
                output['normal']=metrics(normal,days)
                output['conditional_lows']=low_path(normal,p,days,lows[c],low_v)
                output['historic']=metrics(evaluate(dd,tf,tg,tr,rule,fee=fee),dd)
                for w,start,end in (('legacy',SAMPLE,'2026-07-28'),('native',NATIVE,days[-1]),('late','2024-01-02',days[-1])):
                    lo, hi=indices(days,[start,end])
                    output[w]=metrics(evaluate(days[lo:hi],p[lo:hi],g[lo:hi],r[lo:hi],rule,fee=fee),days[lo:hi])
                output['delayed_partial_5x']=metrics(evaluate(days,p,g,r,rule,delay=3,partial=.5,fee=fee*5),days)
                for w,pp in stress_prices(p,days).items():
                    output[w]=metrics(evaluate(days,pp,g,r,rule,fee=fee),days)
                gross_names = ('session','jm8_invested','v7_invested','jm8_reserve','v7_reserve','nav','nominal','economic_gross')
                ledger.extend(dict(cost=c,policy=rule,**dict(zip(gross_names,vals,strict=True))) for vals in normal['ledger'])
            rows['bootstrap']=resample(days,p,g,r,fee,RANDOM+(c=='stress'))
            print('CHECKED',c,flush=True)
        csv_write(folder/'ledger.csv',ledger)
        lines=['# Z1 隔离账户和经济敞口风控证伪','','预设假设是保留 Z1 的两条子策略和 55/45 初始场地资金预算。'
            '两场地各留闲置资本，收盘经济敞口决定削减资金份额，月度才补配。外部转账不作为备选。','',
            '经济敞口以同日 SOXL 与 SOXS 的每日产品目标绝对值三倍为近似，实际盘中值受路径影响。'
            ' [发行人日目标说明](https://www.direxion.com/education/pursuing-daily-targets-in-volatile-markets)','','| 成本 | 改法 | 年化 | 最大回撤 | Calmar | 同区间子策略低点诊断 | 经济敞口最高 | 经济名义大于一倍日数 |',
            '|---|---|---:|---:|---:|---:|---:|---:|']
        for c,group in outcome.items():
            for k in RULES:
                r=group[k]['normal'];m=group[k]['conditional_lows']['mdd_non_simultaneous_bound']
                lines.append(f"| {c} | {k} | {r['cagr']:.2%} | {r['drawdown']:.2%} | {r['calmar']:.3f} | {m:.2%} | {r['maximum_economic_gross']:.2f} | {r['above_1x_economic_gross']} |")
        lines+=['','两边的盘中最低点未必同时出现，估值代表保守相关冲击。资本份额的线性缩放仍依赖子策略原有可成交流水，'
                 '经济名义观察目标在指令滞后时可能被越过。预留现金未作为保证金认可。',
                 '所有窗口均已见。合约短窗、延迟／部分执行和人为冲击另列于结构化结果。不存在前瞻评级升级。']
        atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode())
        save(folder,'results.json',dict(strategy_id=STUDY,protocol_sha256=digest,scenarios=outcome,
             artifacts_sha256={n:sha(folder/n) for n in ('ledger.csv','report.md')},verification=dict(prefix=True,local_cash=True)))
    except Exception as error:
        save(folder,'failed_run.json',dict(protocol_sha256=digest,error=type(error).__name__,detail=str(error)))
        raise
    print('COMPLETE',folder,flush=True)


if __name__ == '__main__':
    run()
