"""Z2 dual-cost robustness gates and retrospective family audit."""
from datetime import date
from math import sqrt, e, isfinite
from pathlib import Path
from statistics import NormalDist
import numpy as np
from tools.data_center.storage import atomic_write
from tools.market import jm8_v11
from . import z1_audit_statistics as audit, z1_audit_engine as engine
from .backtest_catalog import read_json, catalog_lock
from .z2_tail_routing import RUN as SOURCE, x

ID = 'z2-robustness@1.0.0'
RUN = SOURCE.with_name('z2-robustness-v1_20261219')
LIMITS = dict(pbo=.20, dsr=.95, win=.60, top1=.30, top3=.60, neighbors=.70, windows=4, events=5)
COSTS = ('main','stress')
PASS, FAIL, UNKNOWN = '通过','未通过','证据不足'


def gate(condition, available=True):
    if not available or condition is None:
        return UNKNOWN
    return PASS if condition else FAIL


def verdict(gates):
    return FAIL if FAIL in gates.values() else UNKNOWN if UNKNOWN in gates.values() else PASS


def concentration(events):
    values = np.array(list(events.values()),dtype=float)
    if not np.isfinite(values).all():
        raise ValueError('事件贡献缺失')
    positive = np.sort(values[values>0])[::-1]
    out = dict(positive=len(positive),negative=int(sum(values<0)),zero=int(sum(values==0)),
               negative_sum=float(values[values<0].sum()),positive_sum=float(positive.sum()))
    if not len(positive):
        return out | dict(top1=None,top3=None,effective=None,best=None)
    shares = positive/positive.sum()
    return out | dict(top1=float(shares[0]),top3=float(shares[:3].sum()),
                      effective=float(1/(shares@shares)),best=max(events,key=events.get))


def dsr(matrix, index, trials):
    returns = matrix[:,index]
    std = matrix.std(axis=0,ddof=1)
    if trials<2 or len(returns)<2 or np.any(std<=1e-14):
        return None
    distribution = matrix.mean(axis=0)/std
    spread = distribution.std(ddof=1)
    if spread<=1e-14:
        return None
    sr = distribution[index]
    z = (returns-returns.mean())/returns.std()
    variance = 1-(z**3).mean()*sr+((z**4).mean()-1)*sr**2/4
    if variance<=0:
        return None
    normal = NormalDist()
    gamma = .5772156649
    cutoff = spread*((1-gamma)*normal.inv_cdf(1-1/trials)+gamma*normal.inv_cdf(1-1/(trials*e)))
    n = len(z)
    ac = sum((1-k/21)*np.dot(z[k:],z[:-k])/n for k in range(1,min(21,n)))
    effective = max(2.,n/max(1.,1+2*ac))
    def probability(size):
        return float(normal.cdf((sr-cutoff)*sqrt((size-1)/variance)))
    return dict(iid=probability(n),adjusted=probability(effective),effective_n=effective,threshold=float(cutoff))


def windows(dates, nav, base, width, tail):
    count = (len(dates)-1)//width
    offset = len(dates)-1-count*width if tail else 0
    rows = []
    for i in range(offset,offset+count*width,width):
        section = slice(i,i+width+1)
        a,b = (engine.nav_stats(v[section],dates[section]) for v in (nav,base))
        defined = a['calmar'] is not None and b['calmar'] is not None
        rows.append(dict(start=dates[i],end=dates[i+width],win=bool(a['calmar']>b['calmar']+1e-10) if defined else None,
            joint=bool(a['total']>=b['total']-1e-10 and a['drawdown']<b['drawdown']-1e-10),
            candidate=a['calmar'],baseline=b['calmar']))
    valid = count>=LIMITS['windows'] and all(r['win'] is not None for r in rows)
    wins = sum(r['win'] is True for r in rows)
    return dict(rows=rows,wins=wins,count=count,remainder=len(dates)-1-count*width,
                status=gate(wins>=LIMITS['win']*count,valid))


def event_groups(nav, base, cut, dates):
    active = np.any(np.asarray(cut)>0,axis=1)
    # Include the return into the first cut and through the final restoration fee.
    contribution = np.diff(np.log(nav/base))
    events = {}
    for a,b in np.flatnonzero(np.diff(np.r_[False,active,False].astype(int))).reshape(-1,2):
        events[dates[a]] = float(contribution[max(0,a-1):b].sum())
    return concentration(events) | dict(events=events,residual=float(contribution.sum()-sum(events.values())))


def decide(windows_by_cost, probabilities, pbo, neighbors, matched, delayed, full, *,
           complete=False, independent_events=None, omissions=None, walk_forward=None,
           forward=None, original_limits=None, insurance=None):
    gates = dict(full=gate(full),matched=gate(matched),delay=gate(delayed),
        pbo=gate(pbo is not None and pbo<=LIMITS['pbo'],complete and pbo is not None),
        dsr=gate(all(v is not None and min(v['iid'],v['adjusted'])>=LIMITS['dsr'] for v in probabilities.values()),
                 complete and all(probabilities.get(c) is not None for c in COSTS)),
        neighbors=gate(sum(neighbors)>=len(neighbors)*LIMITS['neighbors'],len(neighbors)>=2),
        walk_forward=gate(walk_forward),forward=gate(forward),original_limits=gate(original_limits))
    if insurance is None:
        for width in (126,252):
            gates[str(width)] = verdict({(c,end):windows_by_cost[c][f'{width}-{end}']['status']
                                         for c in COSTS for end in ('head','tail')})
    else:
        gates['insurance'] = verdict({k:gate(insurance.get(k)) for k in
            ('preregistered','independent_crises','coverage','tail_improvement','premium')})
    groups = [concentration(independent_events[c]) for c in COSTS] if independent_events else []
    enough = bool(groups) and all(a['positive']>=LIMITS['events'] for a in groups)
    gates['concentration'] = gate(all(a['top1']<=LIMITS['top1'] and a['top3']<=LIMITS['top3']
                                       for a in groups) if enough else None)
    best = {a['best'] for a in groups}
    gates['omit_best'] = verdict({(c,d):gate(omissions.get(c,{}).get(d)) for c in COSTS for d in best}) if enough and omissions else UNKNOWN
    return dict(status=verdict(gates),gates=gates)


def run():
    source = read_json(SOURCE/'results.json')
    frozen = read_json(SOURCE/'protocol.json')
    evidence = {'protocol.json':source['protocol_sha256'],**source['artifacts_sha256']}
    x.Z1.verify_hashes({SOURCE/k:v for k,v in evidence.items()})
    names = sorted(frozen['variants'])
    protocol = dict(strategy_id='z2-robustness',strategy_version='1.0.0',baseline=x.BASE,variants=frozen['variants'],
        capital=frozen['capital'],costs=frozen['costs'],windows=frozen['windows'],parameters=LIMITS,
        execution=frozen['execution'],scoring='原试验族16组，剔除252个预热收益，126和252首尾对齐。局部八块PBO，六块敏感性，DSR采用16次试验。连续保护段仅作集中度诊断。',
        data_visibility=dict(source=SOURCE.name,hashes=evidence,complete_search=False,
            scripts={p.name:x.Z1.digest(p) for p in (Path(__file__),Path(audit.__file__),Path(engine.__file__))}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        book = read_json(SOURCE/'ledger.json')
        dates = book['main']['dates'][252:]
        assert dates==book['stress']['dates'][252:] and all(date.fromisoformat(a)<date.fromisoformat(b) for a,b in zip(dates,dates[1:]))
        matrix = {}
        for c in COSTS:
            panel = np.column_stack([book[c]['cases'][n]['nav'][252:] for n in names])
            assert np.isfinite(panel).all() and panel.min()>0
            matrix[c] = panel[1:]/panel[:-1]-1
        family = {str(k):audit.pbo(matrix,k,names) for k in (6,8)}
        for k,item in family.items():
            assert all(isfinite(r['train']) and isfinite(r['test']) for r in item['splits'])
            item['median_ties'] = sum(r['rank_fraction']==.5 for r in item['splits'])
        ref = {c:source['results'][c]['results'] for c in COSTS}
        def improves(n):
            return all(ref[c][n]['full']['calmar']>ref[c][x.BASE]['full']['calmar'] for c in COSTS)
        results = {}
        lines = ['# Z2 抗过拟合审计 v1.0.0','',f"基准 {x.BASE}。已见历史，局部试验族 PBO 八块 {family['8']['pbo']:.2%}，六块 {family['6']['pbo']:.2%}。DSR 为局部自相关修正读数。事件按相连保护日分组，独立性待核。",'',
            '|候选|成本|126日首／尾胜数|252日首／尾胜数|DSR|最大正贡献|前三正贡献|有效正贡献段|结论|',
            '|---|---|---:|---:|---:|---:|---:|---:|---|']
        for i,n in enumerate(names):
            mode,q = frozen['variants'][n]
            adjacent = [k for k,(other,value) in frozen['variants'].items() if mode==other and abs(q-value)==5]
            scores,periods,events = {},{},{}
            for c in COSTS:
                path = book[c]['cases'][n]
                nav,base = np.array(path['nav'][252:]),np.array(book[c]['base'][252:])
                scores[c] = dsr(matrix[c],i,len(names))
                periods[c] = {f'{width}-{end}':windows(dates,nav,base,width,end=='tail')
                              for width in (126,252) for end in ('head','tail')}
                events[c] = event_groups(nav,base,path['cut'][252:],dates)
            matched = all(ref[c][n]['full']['calmar']>ref[c][n]['matched']['calmar'] for c in COSTS)
            delayed = all(ref[c][n]['delayed']['calmar']>ref[c][x.BASE]['full']['calmar'] for c in COSTS)
            result = decide(periods,scores,family['8']['pbo'],[improves(k) for k in adjacent],matched,delayed,improves(n))
            results[n] = result | dict(windows=periods,dsr=scores,diagnostic_events=events,neighbors=adjacent)
            for c in COSTS:
                def show(width):
                    return '／'.join(str(periods[c][f'{width}-{end}']['wins']) for end in ('head','tail'))
                a = events[c]
                lines.append(f"|{n}|{c}|{show(126)}|{show(252)}|{scores[c]['adjusted']:.2%}|{a['top1']:.2%}|{a['top3']:.2%}|{a['effective']:.2f}|{result['status']}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id='z2-robustness',strategy_version='1.0.0',
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={'report.md':x.Z1.digest(RUN/'report.md')},
            family=family,results=results))


if __name__=='__main__':
    run()
