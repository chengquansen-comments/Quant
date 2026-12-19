"""Test an early V7 reserve using daily semiconductor averages and signed holdings."""

from hashlib import sha256
from itertools import product
from math import isclose, log, log1p
from pathlib import Path
from statistics import median

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z2_v7_daily_pressure as pressure
from .backtest_catalog import catalog_lock, read_json

ID, VERSION = 'z2-v7-directional-ma', '0.1.0'
D, Z1, ROUTE, STUDY = pressure.D, pressure.Z1, pressure.ROUTE, pressure.STUDY
BASE, ANCHOR = pressure.BASE, pressure.ANCHOR
RUN = D.RUN.parent/f'{ID}_20261206'
AUDIT = D.tier.HOUR.AUDIT
RECENT = (RUN.parent.parent/'reports/v7_20261204_close_inputs/recent_bounded/20261204T212520_909723Z')
ETFS = ('SOXX','SMH')
SPANS, MODES, CAPS = (10,20), ('early','confirmed'), (.1,.2,.3)
CASES = {f'z2-v7-ma-{i:02d}@{VERSION}':dict(span=span,mode=mode,cap=cap)
         for i,(span,mode,cap) in enumerate(product(SPANS,MODES,CAPS),1)}
MIN_EXPOSURE, NEAR, SAFE = .45, log1p(.012), log1p(.03)


def inputs(clocks):
    audit=read_json(AUDIT/'results.json')
    history,positions=(AUDIT/p for p in ('etf_market_inputs.json','v7_input_export.json'))
    manifest=RECENT/'manifest.json'
    current=read_json(manifest)
    split=next(r for r in current['responses'] if r['name']=='split')
    snapshot=RECENT/split['path']
    hashes={p:audit['artifacts_sha256'][p.name] for p in (history,positions)}
    hashes.update({manifest:Z1.digest(manifest),snapshot:split['sha256']})
    Z1.verify_hashes(hashes)
    archived=read_json(history)['etf']
    recent=read_json(snapshot)
    assert not recent.get('next_page_token')
    merged={}
    for s in ETFS:
        prev=archived[s]
        bars={r['t'][:10]:float(r['c']) for r in recent['bars'][s]}
        shared=sorted(prev.keys() & bars.keys())
        factor=median(prev[d][0]/bars[d] for d in shared)
        assert len(shared)>=10 and max(abs(prev[d][0]/(bars[d]*factor)-1.) for d in shared)<.0001
        series={d:x[0] for d,x in prev.items() if d in clocks}
        assert all(prev[d][1]==clocks[d][1] for d in series)
        series.update({d:x*factor for d,x in bars.items() if d in clocks and d>max(prev)})
        assert set(series)==set(clocks) and min(series.values())>0.
        merged[s]=series
    return merged,read_json(positions),hashes


def distances(days, prices, span):
    output=[]
    for s in ETFS:
        x=[prices[s][d] for d in days]
        ma=x[0]
        dist=[]
        for v in x:
            ma+=2./(span+1)*(v-ma)
            dist.append(log(v/ma))
        output.append((x,dist))
    return {d:tuple((dist[i],dist[i]-dist[i-2],log(x[i]/x[i-2])) for x,dist in output)
            for i,d in enumerate(days) if i>=3*span}


def exposures(clocks, marks, holdings, base_rows, v7_targets, fee):
    closing={v[1]:d for d,v in clocks.items()}; opening={v[0]:d for d,v in clocks.items()}
    quotes={t:marks['v7'][d] for t,d in closing.items()}
    quotes.update({t:marks['v7_open'][opening[t]] for t in v7_targets if t in opening})
    adjusted,_=D.CLOCK.overlay(quotes,v7_targets,closing,fee)
    book={r['date']:r for r in holdings['book']['ledger']}
    out={}
    for row in base_rows:
        d=row['date']; line=book[d]
        assert isclose(line['nav'],marks['v7'][d][0],rel_tol=1e-12)
        signed=holdings['market'][d]['close_signed_notional']
        gross=marks['v7'][d][1]
        invested=adjusted[d][1]/gross if gross>0. else 0.
        assert -1e-12<=invested<=1.+1e-12
        out[d]=3.*(signed['SOXL']-signed['SOXS'])*line['units']/line['nav']*invested*row['v7_equity']/row['equity']
    return out


def alerts(days,clocks,trend,beta,spec,only=None):
    result,events={},[]
    prior=side=0
    started=-1
    old=1.
    for i,(d,tomorrow) in enumerate(zip(days,days[1:])):
        b=beta.get(d,0.)
        direction=(1 if b>0 else -1) if abs(b)>=MIN_EXPOSURE else 0
        fields=trend.get(d,())
        hit=0
        if direction and fields and (only is None or direction==only):
            gaps=[direction*gap for gap,_,_ in fields]
            limit=NEAR if spec['mode']=='early' else 0.
            sliding=all(direction*delta<0. and direction*ret<0. for _,delta,ret in fields)
            if max(gaps)<=limit and sliding and (spec['mode']=='confirmed' or max(gaps)>0.):
                hit=direction
        if side and (i>=started+2 or direction!=side or all(side*gap>=SAFE for gap,_,_ in fields)):
            side=0
        if not side and hit and hit!=prior:
            side,started=hit,i
            events.append(dict(signal=d,execution=tomorrow,side=side,net_exposure=b,
                               gaps={s:side*x[0] for s,x in zip(ETFS,fields,strict=True)}))
        desired=1.-spec['cap']*(1. if i==started else .5) if side else 1.
        if desired!=old:
            result[clocks[tomorrow][0]]=desired
        prior,old=hit,desired
    return result,events


def write_report(results, lead, review, sides):
    lines=['# Z2 V7 双指数日线均线预警','',
           '按 SOXL 和 SOXS 当日签名名义估计净半导体方向，仓位对组合的方向敞口达到门槛才预警。'
           'SOXX、SMH 均出现与当时方向相反的两日走势，且距离各自均线收窄或穿线。按下一常规开盘估值。','',
           '| 版本 | 成本 | 期末比 v1.2.0 | 延迟后期末比 v1.2.0 | MaxDD | ≥10% 次数／收盘 | 原生段相对终值 | 偏多／偏空警报 |',
           '|---|---|---:|---:|---:|---:|---:|---:|']
    for n, costs in results.items():
        for c,r in costs.items():
            q=r['regular']; m=q['metrics']; long=sum(e['side']==1 for e in r['alerts'])
            lines.append(f"| {n} | {c} | {q['vs_v12']:+.3%} | {r['late']['vs_v12']:+.3%} | {m['whole']['drawdown']:.3%} | "
                         f"{m['episodes']}／{m['deep_closes']} | {q['vs_v12_native']:+.3%} | {long}／{len(r['alerts'])-long} |")
    lines += ['',f'全窗双成本优先排序的首选为 {lead}。', '',
              '| 成本 | 仅偏多预警终值比 v1.2.0 | 仅偏空预警终值比 v1.2.0 | 最大贡献段撤销后 | 连续阶段数 |',
              '|---|---:|---:|---:|---:|']
    for c,val in review.items():
        lines.append(f"| {c} | {sides[c]['long']['vs_v12']:+.3%} | {sides[c]['short']['vs_v12']:+.3%} | "
                     f"{val['worst']['vs_v12']:+.3%} | {len(val['omissions'])} |")
    lines+=['','原生重叠段自 2026-07-29 的纽约共同收盘归一。信号样本与全部结果均为已见历史。','']
    atomic_write(RUN/'report.md','\n'.join(lines).encode())


def run():
    hashes=ROUTE.source_files((STUDY.RUN,D.RUN,ROUTE.asym.RUN))
    active=read_json(pressure.selected.z2.SERIES_ACTIVE)
    assert active['version']==pressure.selected.VERSION and active['sha256']==Z1.digest(pressure.selected.REGISTRATION)
    hashes[pressure.selected.REGISTRATION]=active['sha256']
    for path in (Path(__file__),Path(pressure.__file__),Path(D.__file__)):
        hashes[path]=Z1.digest(path)
    source=read_json(D.RUN/'daily_inputs.json'); clocks,marks=source['clocks'],source['marks']; days=sorted(clocks)
    prices,holdings,verified=inputs(clocks); hashes.update(verified)
    anchor=read_json(D.RUN/'protocol.json')
    prior=read_json(STUDY.RUN/'results.json')['candidates'][pressure.selected.CASE]
    book=read_json(STUDY.RUN/'ledger.json')[pressure.selected.CASE]
    baseline=read_json(ROUTE.asym.RUN/'results.json')['metrics']
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=ANCHOR,comparison_reference=BASE,variants=CASES,
                  windows=anchor['windows'],capital=anchor['capital'],costs=anchor['costs'],
                  parameters=dict(indicators=ETFS,min_net_exposure=MIN_EXPOSURE,near=NEAR,safe=SAFE,hold=2,
                                  native_since=pressure.NATIVE,cutover=D.CLOCK.SEAM),
                  execution='净方向按加减保护前的 v1.2.0 实际已部署名义和冻结 V7 持仓估算。'
                            '每个指数用当日已完成的日线和当前方向判断两日反向走势。提前档要求至少一尺仍在有利侧，'
                            '且两尺已逼近均线；确认档要求两尺均已穿线。下一常规开盘生效，第二个交易日减半。',
                  scoring='双成本同窗、下一可用日线估值、原生窗口、方向消融、逐段及参数容量邻档。',
                  data_visibility=dict(evidence_class='已见历史',market_sha256=sha256(canonical(prices)).hexdigest(),
                    sources={f.relative_to(Z1.REPO).as_posix():h for f,h in hashes.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(len(CASES),'个 V7 双指数均线版本已冻结',flush=True)
        trend={s:distances(days,prices,s) for s in SPANS}; beta,normal={},{}
        for c,a in marks.items():
            normal[c]=tuple({f['timestamp']:f['target'] for f in book[c]['normal_orders'][s]} for s in ('crypto','v7'))
            m,rows,_=D.evaluate(days,clocks,a,c,normal[c],baseline[c][BASE]); assert m==prior[c]['regular'] and rows==book[c]['regular']
            beta[c]=exposures(clocks,a,holdings[c],rows,normal[c][1],Z1.FEES[c])
        results,ledgers,plans={},{},{}
        for n,s in CASES.items():
            results[n],ledgers[n],plans[n]={},{},{}
            for c,a in marks.items():
                extra,seen=alerts(days,clocks,trend[s['span']],beta[c],s)
                plans[n][c]=pressure.combine(normal[c][1],extra)
                t=(normal[c][0],plans[n][c]); results[n][c]=dict(alerts=seen); ledgers[n][c]={}
                for k,times in (('regular',t),('late',D.daily_delay(days,clocks,t))):
                    m,rows,orders=D.evaluate(days,clocks,a,c,times,baseline[c][BASE])
                    results[n][c][k]=pressure.section(m,rows,prior[c][k],book[c][k])
                    ledgers[n][c][k]=dict(rows=rows,orders=orders)
        def rank(n):
            r=[x['regular'] for x in results[n].values()]
            return (all(q['vs_v12']>=0 for q in r),sum(sum(q['gates'].values()) for q in r),min(q['vs_v12'] for q in r))
        lead=max(CASES,key=rank); spec=CASES[lead]; review,sides={},{}
        for c,a in marks.items():
            baseline_v7=normal[c][1]
            v7=plans[lead][c]; checks=[]
            for start,stop in pressure.deviations(v7,baseline_v7):
                altered=pressure.restore(v7,baseline_v7,start,stop)
                m,rows,orders=D.evaluate(days,clocks,a,c,(normal[c][0],altered),baseline[c][BASE])
                checks.append(dict(start=start,through=stop,outer=orders['outer'],**pressure.section(m,rows,prior[c]['regular'],book[c]['regular'])))
            assert checks
            review[c]=dict(worst=min(checks,key=lambda q:q['vs_v12']),omissions=checks)
            sides[c]={}
            for name,side in (('long',1),('short',-1)):
                extra,events=alerts(days,clocks,trend[spec['span']],beta[c],spec,side)
                v7=pressure.combine(baseline_v7,extra)
                m,rows,_=D.evaluate(days,clocks,a,c,(normal[c][0],v7),baseline[c][BASE])
                sides[c][name]=dict(events=events,**pressure.section(m,rows,prior[c]['regular'],book[c]['regular']))
            print(c,lead,'最大贡献段已复核',flush=True)
        neighbors=[n for n,s in CASES.items() if s['span']==spec['span'] and s['mode']==spec['mode'] and
                   abs(CAPS.index(spec['cap'])-CAPS.index(s['cap']))==1]
        jm8_v11.write_frozen(RUN/'ledger.json',ledgers)
        write_report(results,lead,review,sides)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,candidates=results,lead=lead,
           neighbors=neighbors,reviews=review,side_ablation=sides,protocol_sha256=Z1.digest(RUN/'protocol.json'),
           artifacts_sha256={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}))
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
