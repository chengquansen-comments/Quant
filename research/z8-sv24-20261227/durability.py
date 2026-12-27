"""Demand labels for evaluation. No functions from this module are used by the order replay."""
from pathlib import Path
from collections import Counter,defaultdict
from datetime import date
import csv,json,math,sys,io
import numpy as np
H=Path(__file__).resolve().parent
P=H.with_name('z8-sv23-20261227')
U=H.with_name('z8-sv19-20261227')
def read(f):return list(csv.DictReader(f.open(encoding='utf-8-sig')))
def js(f):return json.loads(f.read_bytes())
def encode(items):
    b=io.StringIO()
    if not items:raise ValueError('empty table')
    w=csv.DictWriter(b,fieldnames=list(items[0]),lineterminator='\n')
    w.writeheader();w.writerows([{k:format(v,'.11g')if isinstance(v,(float,np.floating))else v for k,v in q.items()}for q in items])
    return b.getvalue().encode('utf8')
def emit(tables,write):
    for key,items in tables.items():
        p=H/(key+'.csv');s=encode(items)
        if write and not p.exists():
            with p.open('xb')as f:f.write(s)
        assert s==p.read_bytes(),key
        print(key,len(items))
def iso(d):return date.fromisoformat(d).isocalendar()[:2]
def ap(x):return np.mean(x)if len(x) else None
def div(x,y):return x/y if y else None
def compact():
    opp={(q['cost'],q['leg']%3,q['d']):q for q in js(U/'opportunities.json')if q['d']>='2021-10-06'}
    v=[]
    for a in read(U/'orders.csv'):
        if 'SV12-earthMetal' not in a['key']:continue
        q=opp[a['cost'],int(a['leg']),a['signal']]
        assert q['asset']==a['asset']and a['day']==q['day']and math.isclose(float(a['qty']),q['shares'],rel_tol=1.e-9,abs_tol=1.e-11)
        v.append(dict(cost=a['cost'],leg=a['leg'],signal=a['signal'],day=a['day'],asset=a['asset'],qty=a['qty'],
          ratio=a['ratio'],tolerance=a['tolerance'],pending=a['pending'],same=a['same'],order=a['order'],action=q['action']))
    t=[dict(cost=q['cost'],leg=q['leg'],signal=q['signal'],day=q['day'],asset=q['asset'],early=q['early_total'],outcome=q['outcome']) for q in read(P/'episodes.csv')if 'SV23-shared'in q['key'] and q['case']=='normal']
    assert len(v)==7800 and len(t)==129
    return dict(base_demand=v,attempts=t)
def score(v):
    return np.sign(float(v['qty']))*float(v['ratio'])/float(v['tolerance'])if float(v['tolerance'])and int(v['same'])and not int(v['pending'])else 0.
def reason(v,asset):
    if v['asset']!=asset or not int(v['same']):return 'state'
    if int(v['pending']):return 'pending'
    if v['action']in ('defer','add')and float(v['qty']):return 'demand'
    if score(v)<=0:return 'reversed'
    return 'below'
def label(c):
    raw=[q for q in read(H/'base_demand.csv')if q['cost']==c]
    src=[q for q in read(H/'attempts.csv')if q['cost']==c]
    ds=sorted({q['signal']for q in raw});ix={d:i for i,d in enumerate(ds)}
    book={(int(q['leg']),ix[q['signal']]):q for q in raw}
    def at(l,i):return book[l,i]
    def roll(l,i):
        v=at(l,i);days=0
        while i>=0 and at(l,i)['action']=='defer'and at(l,i)['asset']==v['asset']:
            days+=1;i-=1
        return days
    def event(l,i,source,attempt=None):
        q=at(l,i);symbol=q['asset'];week=iso(q['day']);k=i+1
        while k<len(ds)and iso(at(l,k)['day'])==week:k+=1
        complete=k<len(ds)
        states=[reason(at(l,j),symbol) for j in range(i+1,min(k+1,len(ds)))]
        broken=next((h+1 for h,s in enumerate(states)if s!='demand'),None)
        y=hit=continuous=recovered=lead=loss=None
        when=closed=''
        if complete:
            u=at(l,k);when=u['day'];closed=ds[k];lead=k-i
            y=int(u['action']=='add' and u['asset']==symbol and float(u['order'])*float(u['qty'])>0)
            continuous=int(y and not broken)
            recovered=int(y and broken is not None)
            if k+1<len(ds):
                hit=int(y and at(l,k+1)['asset']==symbol and abs(float(at(l,k+1)['qty']))>abs(float(u['qty']))+1e-12)
            if not y:loss=reason(u,symbol)
        depth=score(q);run=roll(l,i)
        return dict(cost=c,source=source,leg=l,signal=ds[i],day=q['day'],asset=symbol,year=q['day'][:4],
           week='%04d-%02d'%week,depth=depth,run=run,deep=int(depth>=1.5),repeat=int(run>=2),
           either=int(depth>=1.5 or run>=2),advanced=int(float(attempt['early'])>0) if attempt else None,
           end_signal=closed,end_day=when,lead=lead,complete=int(complete),authorized=y,increased=hit,continuous=continuous,
           returned=recovered,first_break=broken,first_cause=states[broken-1]if broken else None,
           last_cause=loss,**{'survive'+str(h):int(all(z=='demand'for z in states[:h]))if len(states)>=h else None for h in (1,2,3)})
    all0=[event(l,i,'daily')for l,i in sorted(book)if at(l,i)['action']=='defer']
    pilot=[event(int(q['leg']),ix[q['signal']],'attempt',q)for q in src]
    def first(vals,source):
        seen=set()
        for v in sorted(vals,key=lambda t:(t['signal'],t['leg'])):
            key=(v['week'],v['leg'],v['asset'])
            if key in seen:continue
            seen.add(key)
            yield dict(v,source=source)
    return all0+list(first(all0,'first'))+pilot+list(first(pilot,'first_attempt'))
def quality(arr):
    complete=[v for v in arr if v['complete']];n=len(complete)
    weeks=defaultdict(list)
    for v in complete:weeks[v['week']].append(v['authorized'])
    success=sum(v['authorized']for v in complete)
    val=dict(events=len(arr),closed=n,weeks=len(weeks),positive=success,rate=div(success,n),
             equal_week=ap([ap(a)for a in weeks.values()]),continuous=sum(v['continuous'] for v in complete),
             returned=sum(v['returned']for v in complete),
             increased=sum(v['increased']or 0 for v in complete),fill_known=sum(v['increased']is not None for v in complete),
             sessions=ap([v['lead'] for v in complete]),shortfall=sum(v['last_cause']=='below'for v in complete),
             reverse=sum(v['last_cause']=='reversed'for v in complete),state=sum(v['last_cause']=='state'for v in complete),
             pending=sum(v['last_cause']=='pending'for v in complete))
    for h in (1,2,3):
        v=[x['survive'+str(h)]for x in complete if x['survive'+str(h)] is not None]
        val['risk'+str(h)]=len(v);val['survive'+str(h)]=sum(v)
    return val
def evaluate():
    tab=defaultdict(list)
    for c in ('main','stress'):
        series=label(c)
        tab['demands']+=series
        for source in ('daily','first','attempt','first_attempt'):
            pool=[v for v in series if v['source']==source]
            groups=[('all',pool)]
            for name in ['deep','repeat','either','advanced']:
                for j in (0,1):groups.append((name+str(j),[x for x in pool if x[name]==j]))
            for name in ['year','lead']:
                for v in sorted({x[name]for x in pool if x[name] is not None}):groups.append((name+str(v),[x for x in pool if x[name]==v]))
            for a,b in [(0,1.25),(1.25,1.5),(1.5,2),(2,9999)]:groups.append(('ratio'+str(a),[x for x in pool if a<=x['depth']<b]))
            for group,arr in groups:
                if arr:tab['duration'].append(dict(cost=c,source=source,group=group,**quality(arr)))
            done=[x for x in pool if x['complete']]
            for lead in (1,2,3,4):
                for deep in (0,1):
                    w=[q for q in done if q['lead']==lead and q['deep']==deep]
                    if w:tab['by_lead'].append(dict(cost=c,source=source,lead=lead,deep=deep,**quality(w)))
            for tag in ('deep','repeat','either'):
                ok=[x for x in done if x[tag]]
                total=sum(x['authorized'] for x in done);tp=sum(x['authorized']for x in ok)
                tab['selection'].append(dict(cost=c,source=source,test=tag,n=len(done),allow=len(ok),right=tp,false_positive=len(ok)-tp,
                      false_negative=total-tp,true_negative=len(done)-len(ok)-(total-tp),precision=div(tp,len(ok)),recall=div(tp,total)))
            if source not in ('first','first_attempt'):continue
            # Prequential probabilities. Bucket by weekday of the planned execution, never future realized lead.
            done=sorted(done,key=lambda q:q['signal'])
            def group(x,policy):
                weekday=date.fromisoformat(x['day']).weekday()
                return {'base':(), 'clock':(weekday,), 'clock_depth':(weekday,x['deep']), 'clock_both':(weekday,x['either'])}[policy]
            for policy in ('base','clock','clock_depth','clock_both'):
                valid=[]
                for x in done:
                    past=[v for v in done if v['end_signal']<x['signal']]
                    if len(past)<20:continue
                    hist=[v for v in past if group(v,policy)==group(x,policy)]
                    prob=(.5+sum(v['authorized']for v in hist))/(1+len(hist))
                    valid.append(dict(cost=c,source=source,model=policy,week=x['week'],leg=x['leg'],signal=x['signal'],last_label=max(v['end_signal']for v in past),
                         available=len(past),in_cell=len(hist),probability=prob,y=x['authorized'],error=(prob-x['authorized'])**2))
                tab['predictions']+=valid
                weeks=defaultdict(list)
                for v in valid:weeks[v['week']].append(v['error'])
                tab['brier'].append(dict(cost=c,source=source,model=policy,n=len(valid),weeks=len(weeks),
                   brier=ap([v['error']for v in valid]),equal_week=ap([ap(q)for q in weeks.values()]),thin=sum(v['in_cell']<5 for v in valid)))
    return tab
if __name__=='__main__':
    emit(compact(),True)
    emit(evaluate(),True)
