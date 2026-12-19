"""Keep the existing defense budget and preferentially cut the weakest positions."""

from hashlib import sha256
from itertools import product
from math import fsum, isclose
from pathlib import Path
from statistics import stdev
from types import FunctionType

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z2_leg_defense_experiment as leg, z2_review_tilt_defense as review_tilt
from .backtest_catalog import catalog_lock, read_json

ID, VERSION = 'z2-prioritized-cut-defense', '0.1.0'
GOAL, PH, Z1 = leg.goal, leg.goal.phase, leg.Z1
BASE, SEAM, ANCHOR = leg.BASE, leg.SEAM, leg.ANCHOR
BTC = GOAL.CORE.BTC
RUN = leg.RUN.parent / f'{ID}_20261205'
CASES = {f'z2-prioritized-{i:02d}@{VERSION}':dict(anchor=anchor, lookback=n, risk_normalized=normalize, preference=bias)
         for i,(anchor,(n,normalize),bias) in enumerate(product((ANCHOR,PH.PEAK),((3,False),(15,False),(3,True)),(.50,1.)),1)}


def readings(prices):
    result={}
    for n,normalize in ((3,False),(15,False),(3,True)):
        marks={}
        for s,x in prices.items():
            days=sorted(x)
            changes=[x[d]/x[days[i-n]]-1. for i,d in enumerate(days[n:],start=n)]
            marks[s]={}
            for i,d in enumerate(days[n:]):
                if normalize and i<63:
                    continue
                denom=max(stdev(changes[i-63:i-3]),1e-6) if normalize else 1.
                marks[s][d]=changes[i]/denom
        result[n,normalize]=marks
    return result


def assign(raw, anchor, signals, day, bias):
    cut=fsum(raw.values())-fsum(anchor.values())
    if cut < 1e-12:
        return anchor
    available={s:w for s,w in raw.items() if w>0. and day in signals[s]}
    if not available or set(available)!={s for s,w in raw.items() if w>0.}:
        return anchor
    preferential=cut*bias
    target=raw.copy()
    for s in sorted(available,key=lambda s:(signals[s][day],s)):
        reduction=min(target[s],preferential)
        target[s]-=reduction
        preferential-=reduction
    remainder=fsum(target.values())
    if remainder<=1e-12:
        result={s:0. for s in target}
    else:
        scale=fsum(anchor.values())/remainder
        result={s:w*scale for s,w in target.items()}
    assert isclose(fsum(result.values()),fsum(anchor.values()),rel_tol=1e-12,abs_tol=1e-12)
    assert all(-1e-12<=v<=raw[s]+1e-12 for s,v in result.items())
    return result


def targets_for(adjusted, raw, signals, bias):
    first,second=adjusted
    return ({d:assign(raw[0][d],w,signals,d,bias) for d,w in first.items()},
            {d:w if d<=SEAM else assign(raw[1][d],w,signals,d,bias) for d,w in second.items()})


def neighbors(label):
    case=CASES[label]
    return [n for n,s in CASES.items() if n!=label and s['anchor']==case['anchor'] and (
        s['preference']==case['preference'] or (s['lookback'],s['risk_normalized'])==(case['lookback'],case['risk_normalized']))]


def make_report(r):
    m,g=r['metrics'],r['gates']
    lines=['# Z2 固定减仓预算的分腿优先研究','',
           '保留既定防守信号、总名义削减和恢复时间。按已完成价格的动量从弱到强分配既有减仓。'
           '分配在三腿与四腿间使用同一算法，仍使用冻结基准和原组合调拨时钟。','',
           '| 版本 | 期末增量 主／压 | 最大回撤 主／压 | ≥10% 次数 主／压 | ≥10% 收盘 主／压 | 通过项 主／压 |',
           '|---|---:|---:|---:|---:|---:|']
    for n in (BASE,ANCHOR,PH.PEAK,*CASES):
        a,b=(m[c][n] for c in ('main','stress'))
        gain=[x['whole']['ending']/m[c][BASE]['whole']['ending']-1 for c,x in (('main',a),('stress',b))]
        gates='／'.join(str(sum(g[n][c].values())) for c in ('main','stress')) if n in g else '—'
        lines.append(f"| `{n}` | {gain[0]:+.3%}／{gain[1]:+.3%} | {a['whole']['drawdown']:.3%}／{b['whole']['drawdown']:.3%} | "
                     f"{a['episodes']}／{b['episodes']} | {a['deep_closes']}／{b['deep_closes']} | {gates} |")
    lines+=['',f"历史全门槛通过 {len(r['history_pass'])} 个，稳健性通过 {len(r['robust_pass'])} 个。已见历史。",'']
    atomic_write(RUN/'report.md',('\n'.join(lines)).encode())


def run():
    hashes=leg.inputs()
    for folder in (leg.RUN,review_tilt.RUN):
        r=read_json(folder/'results.json')
        hashes.update({folder/'protocol.json':r['protocol_sha256'],**{folder/n:h for n,h in r['artifacts_sha256'].items()}})
    Z1.verify_hashes(hashes)
    record,pre_env,pre_market,_,saved=GOAL.pre.inputs()
    hashes.update(saved)
    hashes[Path(__file__)]=Z1.digest(Path(__file__))
    source=jm8_v11.source_tool()
    groups,env,market,opts,_,post,bars,_=PH.crash.prepare(source)
    prices={s:{d:v for d,v,*_ in env['daily'][s]} for s in GOAL.pre.SYMBOLS if s!=BTC}
    prices[BTC]={d.isoformat():v for d,_,v,*_ in env['tape']}
    # Only the original outcome window is scored; the appended hour bars after the cutoff are not used in the signal to that date.
    prices['HYPEUSDT']={d:v for d,v,*_ in bars}
    signals=readings(prices)
    original=read_json(PH.RUN/'ledger.json')['costs']
    frozen=read_json(GOAL.RUN/'ledger.json')['targets']
    sealed=read_json(Z1.MARKS)
    earlier=read_json(GOAL.pre.RUN/'ledger.json'); earlier['paired']=sealed['jm8']
    plans,contexts={},{}
    for cfg,cost,slip,_ in groups:
        base=frozen[cost][BASE]
        raw=(base[0],{d:{s:2*w for s,w in row.items()} for d,row in post[cost].items()})
        archived_peak=original[cost][PH.PEAK]['targets']
        peak=({d:archived_peak.get(d,w) for d,w in base[0].items()},
              {d:archived_peak[d] if d>SEAM else w for d,w in base[1].items()})
        table={BASE:base,ANCHOR:frozen[cost][ANCHOR],PH.PEAK:peak}
        plans[cost]=table|{n:targets_for(table[s['anchor']],raw,signals[s['lookback'],s['risk_normalized']],s['preference']) for n,s in CASES.items()}
        contexts[cost]=cfg,cost,slip,pre_env,pre_market,market,opts,sealed['closes'],earlier,source.old.four_leg_engine,sealed
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,capital=record['seed'],
                  windows=(PH.OUTER_START,PH.OUTER_END),costs=dict(outer=Z1.FEES,crypto_fee=record['fee'],slip=record['slippage']),
                  parameters=dict(cutover=SEAM,limits=GOAL.LIMITS),execution='原一体化日线与小时执行。任一时点保留母本同样总名义，优先削减相对较弱的已有腿。',
                  data_visibility=dict(evidence_class='已见历史',origins={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()},
                                       targets_sha256=sha256(canonical(plans)).hexdigest()),
                  scoring='同一四项双成本门槛，延后一小时、剔除最大贡献段、参数邻档复核同首轮。')
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        metrics,ledgers={},{}
        previous=read_json(GOAL.RUN/'results.json')['metrics']
        for c,ctx in contexts.items():
            metrics[c],ledgers[c]=GOAL.simulate(plans[c],ctx)
            assert all(metrics[c][n]==previous[c][n] for n in (BASE,ANCHOR))
            print(f'{c} 基准与 19 号对上，分腿分配候选已复算',flush=True)
        review=FunctionType(GOAL.check_candidates.__code__,{**GOAL.check_candidates.__globals__,'CASES':CASES,'neighbors':neighbors})
        gates,passed,diag,books,accepted=review(metrics,ledgers,contexts,plans)
        results=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gates,history_pass=passed,
                     diagnostics=diag,robust_pass=accepted,protocol_sha256=Z1.digest(RUN/'protocol.json'))
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=ledgers,review=books))
        make_report(results)
        results['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}
        jm8_v11.write_frozen(RUN/'results.json',results)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
