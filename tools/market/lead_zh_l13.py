"""L1.3. Independent intraday event replay, no private data or order route."""
import json
from collections import Counter
from pathlib import Path
from datetime import datetime,timezone
from itertools import combinations
from statistics import mean
import numpy as np
from . import lead_zh_l13_panel as panel,lead_zh_l13_inputs as inp,lead_zh_study as src
from .lead_zh_l13_panel import POOL,BASKET,START,END,FIRST,DAY,B,SECTIONS,stamp
from .lead_zh_study import sha,freeze,summary

RUN=src.ROOT/'l13'
VERSION='0.1.0'
METHODS=['fixed','raw','surprise','skill30','skill45','skill60','noZH']
KEYS=['chase']+[f'{k}-{n}' for k in METHODS for n in (0,3,4)]
CENTER='skill45-4'
CONTROLS=['raw-4','fixed-4','chase']


def read(f):
    return json.loads(f.read_bytes())


def triggers(delta,mask,start,stop,method):
    if method=='fixed':
        active=mask[:,0]&mask[:,1]&(delta[:,0]>=.01)
    else:
        cols=slice(2,None) if method=='noZH' else slice(None)
        active=(mask[:,cols].sum(1)>=2)&((mask[:,cols]&(delta[:,cols]>=.01)).any(1))
    ids=[]
    for u in np.flatnonzero(active[start:stop-18])+start:
        if not ids or u-ids[-1]>=18:
            ids.append(int(u))
    return ids


def weights(t,window,train,mask,fp):
    # Each candidate gets credit only on matured, spaced market-wide impulses.
    ids=[i for i in train if t-window*DAY<=i and i*5+36<t*5]
    if not ids:
        return np.zeros(len(POOL)),np.zeros(len(POOL),dtype=int)
    idx=np.asarray(ids)*5
    gains=np.mean(fp[idx+36]/fp[idx+1]-1,axis=1)
    hit=mask[ids].astype(float)
    count=hit.sum(0)
    return ((gains-gains.mean())@hit)/(count+10),count.astype(int)


def choose(k,t,delta,mask,train,fp):
    if k=='fixed':
        return (0,1),None
    eligible=np.flatnonzero(mask[t])
    if k=='noZH':
        eligible=eligible[eligible>=2]
    history=None
    score=delta[t]
    if k=='surprise':
        score=delta[t]/np.maximum(1e-8,delta[t-7*DAY:t].std(0,ddof=1))
    if k.startswith('skill'):
        score,n=weights(t,int(k[-2:]),train,mask,fp)
        history=dict(score=score.tolist(),support=n.tolist())
    pairs=[(int(j),int(h)) for j,h in combinations(eligible,2) if max(delta[t,j],delta[t,h])>=.01]
    win=max(pairs,key=lambda p:(sum(score[list(p)]),sum(delta[t,list(p)])))
    return win,history


def confirm(t,pair,lp,fo,fp):
    high=fo[(t-1)*5:t*5,:,1].max(0)
    for i in range(t+1,t+9):
        if (fp[i*5]>high).sum()>=2 and np.any(lp[i,list(pair)]>=lp[t,list(pair)]):
            return i
    return None


def build(k,t,pair,hist,lo,lp,fo,fp,delta,basket,oi,section):
    ids=list(pair)
    row=dict(method=k,section=section,signal=stamp(t),t=t,leaders=[POOL[j] for j in pair],
        rise=delta[t,ids].tolist(),basket=float(basket[t]),history=hist)
    i=confirm(t,pair,lp,fo,fp)
    if i is None:
        return row
    active=lo[t-1,ids,5]/lo[t-1,ids,4]
    o=oi[i-1,ids]/oi[i-2,ids]-1
    oi_start=oi[t,ids]/oi[t-1,ids]-1
    assert np.isfinite(o).all() and np.isfinite(active).all() and np.isfinite(oi_start).all(),row
    external=[j for j in range(len(POOL)) if j not in ids]
    beat=int((delta[i,external]>basket[i]).sum())
    hold=lp[i,ids]/lp[t,ids]-1
    ret=np.diff(np.log(fp[t*5-60:t*5-4,0]))
    comp=float(np.sqrt(np.mean(ret[-15:]**2)/np.mean(ret[:-15]**2)))
    votes=[min(active)>=.55,mean(o)>0,beat>=4,min(hold)>=0,comp<1]
    row.update(i=i,confirmed=stamp(i),oi_at=stamp(i-1),active=active.tolist(),oi=o.tolist(),
        lead_oi=oi_start.tolist(),held=hold.tolist(),breadth=beat,compression=comp,
        votes=[bool(v) for v in votes],points=int(sum(votes)))
    return row


def support(delta,mask,raw):
    # Counts only; no trade outcome is used to set the research family.
    out={}
    for j,(lo,hi) in enumerate(zip(SECTIONS,SECTIONS[1:])):
        ix=triggers(delta,mask,lo,hi,'raw')
        out[str(j)]=dict(n=len(ix),days=len(set(i//DAY for i in ix)),
            below=int(np.sum(~((mask[lo:hi].sum(1)>=2)&(delta[lo:hi].max(1)>=.01)))),
            contenders=dict(Counter(str(int(mask[i].sum())) for i in ix)),
            candidates={c:int(mask[ix,k].sum()) for k,c in enumerate(POOL)})
    return out


def protocol(files,delta,mask,raw):
    return dict(strategy_id='L1.3',strategy_version=VERSION,
        frozen=datetime.now(timezone.utc).isoformat(),source_sha256=files,
        scripts={p.name:sha(p) for p in (Path(__file__),Path(panel.__file__),Path(inp.__file__),Path(src.__file__))},
        variants=['L1.3-'+k+'@'+VERSION for k in KEYS],center=CENTER,controls=CONTROLS,
        support=support(delta,mask,raw),universe=POOL,followers=BASKET,
        windows=[stamp(0),*[stamp(i) for i in SECTIONS]],
        scope='60日预热，三个连续60日历史窗口。此前两币研究已见近端行情。每段最后90分钟不取新事件。按北京时间5分钟完成收盘，单方法间隔至少90分钟。',
        selection='固定ZEC≥1%、HYPE≥0.5%。动态要求至少两币各≥0.5%、其中一币≥1%，选中币均跑赢跟随三币。raw按涨幅，surprise按涨幅除以此前7天五分钟波动率，noZH排除原两币。技能评分取此前30/45/60日已成熟的全池去重脉冲，某币入围时跟随篮子随后35分钟毛涨幅减同窗全部脉冲均值的偏差和除以入围次数加10。信号后1至36分钟开盘参考，成熟时点严格早于当前决策。二币合分最高者入选，同分按涨幅和。',
        confirm='40分钟内首次至少两枚跟随币突破信号五分钟最高价且至少一枚领涨币不低于信号收盘。0为仅突破，3与4为L1五票至少三票或四票。首确认时锁分。主动买额均≥55%、滞后5分钟双币OI相对变化均值正、其余8币至少4币跑赢跟随均值、双币守价、信号前15分钟BTC波动低于此前40分钟。',
        execution='独立历史影子。chase在raw预警后直接跟随，其他按首次确认等1或5分钟，以随后分钟开盘价参考持有35分钟。三币等名义，主压每侧10/30基点和资金费。无盘口或复利，未接交易。OI仅按增减描述，不识别真实开平意图。',
        scoring='主比较skill45四票与同预警raw四票，未参与计零；另对固定组和直接追涨按自然日配对。按日聚类重采样1万次。逐段检查、去最佳两笔与最佳日、延迟、双成本。至少要求两成本各段为正、主成本置信下界正、删最佳日和最佳两笔及延迟压力成本正、配对增量下界正。仅作探索。')


def outcome(i,fo,funds,lag):
    a=i*5+lag
    b=a+35
    gain=fo[b,:,0]/fo[a,:,0]-1
    gross=float(np.mean(gain))
    paid=float(np.mean((funds[b]-funds[a])/fo[a,:,0]))
    return dict(gross=gross,asset=gain.tolist(),funding=paid,
                net10=gross-paid-.001*(2+gross),net30=gross-paid-.003*(2+gross))


def stats(rows,field='trade'):
    dates=[r['signal'][:10] for r in rows]
    res={}
    for col in ('gross','net10','net30'):
        gains=[row[field][col] for row in rows]
        res[col]=summary(gains,dates)
        if len(gains)>2:
            res[col]['omit2']=mean(sorted(gains)[:-2])
    return res


def select(rows,name):
    method,cut=name.split('-')
    return [r for r in rows if r['method']==method and r.get('points',-1)>=int(cut)]


def report(rows,fo,funds):
    groups={}
    for row in rows:
        if row['method']=='raw':
            direct=dict(row)
            direct.update(trade=outcome(row['t'],fo,funds,1),late=outcome(row['t'],fo,funds,5))
            groups.setdefault('chase',[]).append(direct)
            row.update(chase=direct['trade'],late_chase=direct['late'])
        if 'i' in row:
            row.update(trade=outcome(row['i'],fo,funds,1),late=outcome(row['i'],fo,funds,5))
    stats_all={}
    for key in KEYS:
        if key!='chase':
            groups[key]=select(rows,key)
        events=groups[key]
        q=stats_all[key]=stats(events)
        q['late']=stats(events,'late')
        q['sections']=[stats([e for e in events if e['section']==j]) for j in range(3)]
        q['leaders']=dict(Counter(n for e in events for n in e['leaders']))
    raw={e['t']:e for e in rows if e['method']=='raw'}
    linked={e['t']:e for e in rows if e['method']=='skill45'}
    assert set(raw)==set(linked)
    pairs={}
    for cutoff in [0,3,4]:
        changes=[]
        for t,x in raw.items():
            y=linked[t]
            if y['leaders']==x['leaders']:
                continue
            a,b=[u['trade']['net10'] if u.get('points',-1)>=cutoff else 0. for u in (x,y)]
            changes.append(dict(time=x['signal'],raw=a,dynamic=b,difference=b-a,raw_pair=x['leaders'],new_pair=y['leaders']))
        pairs[str(cutoff)]=dict(changes=changes,stats=summary([u['difference'] for u in changes],[u['time'][:10] for u in changes]),
            affected=sum(abs(u['difference'])>1e-12 for u in changes))
    dates=[stamp(i)[:10] for i in range(FIRST,B,DAY)]
    daily={}
    for name,events in groups.items():
        daily[name]=Counter()
        for e in events:
            daily[name][e['signal'][:10]]+=e['trade']['net10']
    paired={name:summary([daily[CENTER][day]-daily[name][day] for day in dates],dates) for name in CONTROLS}
    sub=groups[CENTER]
    buckets={}
    for k in ('both_up','both_down','mixed'):
        def label(v):
            return 'both_up' if min(v)>0 else ('both_down' if max(v)<0 else 'mixed')
        buckets[k]=stats([q for q in sub if label(q['oi'])==k])
    return dict(results=stats_all,pairs=pairs,paired=paired,buckets=buckets,
                alerts=dict(Counter(q['method'] for q in rows)))


def run():
    lo,lp=panel.leaders()
    fo,fp=panel.followers()
    funds=panel.fees()
    delta,basket,mask=panel.basic(lp,fp)
    keys=panel.get_oi_days(lp)
    oi=panel.holdings(keys)
    paths=set(inp.local(k) for k in keys)
    for s in POOL+BASKET:
        paths.update(inp.local(k) for k in inp.bars(s))
    for s in BASKET:
        paths.update(inp.local(k) for k in inp.rates(s))
        paths.add(inp.local(inp.june(s)))
    paths.update(src.cache.glob('fundingRate*.json'))
    files={p.as_posix():sha(p) for p in sorted(paths)}
    raw=triggers(delta,mask,0,B,'raw')
    freeze(RUN/'protocol.json',protocol(files,delta,mask,raw))
    print('frozen',len(paths),flush=True)
    rows=[]
    for section,(left,right) in enumerate(zip(SECTIONS,SECTIONS[1:])):
        for method in METHODS:
            for t in triggers(delta,mask,left,right,method):
                pair,history=choose(method,t,delta,mask,raw,fp)
                row=build(method,t,pair,history,lo,lp,fo,fp,delta,basket,oi,section)
                rows.append(row)
                if history is not None:
                    # Truncation checks: later prices cannot affect ranking.
                    assert choose(method,t,delta[:t+1],mask[:t+1],[i for i in raw if i<t],fp[:t*5+1])==(pair,history)
    audited=report(rows,fo,funds)
    prior=read(src.ROOT/'l1'/'ledger.json')
    original={t['signal']:t for k in ('recent','earlier') for t in prior[k]}
    matched=0
    for row in rows:
        if row['method']=='fixed' and 'i' in row and row['signal'] in original:
            old=original[row['signal']]
            assert row['confirmed']==old['decision'] and row['points']==old['score']
            assert abs(row['trade']['net10']-old['outcomes']['basket1']['net10'])<1e-10
            matched+=1
    print('fixed overlap',matched,flush=True)
    freeze(RUN/'ledger.json',rows)
    freeze(RUN/'results.json',dict(strategy_id='L1.3',strategy_version=VERSION,overlap=matched,
        artifacts_sha256={'ledger.json':sha(RUN/'ledger.json')},protocol_sha256=sha(RUN/'protocol.json'),**audited))
    print('done',audited['alerts'],audited['results'][CENTER]['net10'],flush=True)


if __name__=='__main__':
    RUN.mkdir()
    try:
        run()
    except Exception as exc:
        freeze(RUN/'failed_run.json',dict(error=repr(exc)))
        raise
