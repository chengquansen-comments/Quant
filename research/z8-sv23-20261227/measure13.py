"""Independent daily measurement shared between the three studies."""
from pathlib import Path
import numpy as np,csv,io,json,hashlib,math
from datetime import date
from collections import defaultdict
def read(p):return json.loads(p.read_bytes())
def rows(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
def ratio(x,y):return x/y if abs(y)>1e-12 else None
def wealth(ds,v,bench,cal=None):
    a=np.diff(v)/v[:-1];b=np.diff(bench)/bench[:-1]
    years=(date.fromisoformat(ds[-1])-date.fromisoformat(ds[0])).days/365.25
    if cal is None:cal=v
    draw=1-cal/np.maximum.accumulate(cal);peak=np.flatnonzero(draw<1e-12)
    depth=np.maximum.reduceat(draw,peak)
    multiple=v[-1]/v[0];annual=multiple**(1/years)-1
    d0=1-v/np.maximum.accumulate(v)
    return dict(start=ds[0],end=ds[-1],n=len(a),multiple=multiple,terminal=v[-1],cagr=annual,
                relative=multiple/(bench[-1]/bench[0])-1,dd=max(draw),d15=sum(depth>.15),d20=sum(depth>.20),
                days15=sum(draw>=.15),days20=sum(draw>=.20),ulcer=np.mean(draw**2)**.5,
                underwater=max(np.diff(np.r_[peak,len(draw)]))-1,calmar=ratio(annual,max(d0)),
                sharpe=ratio(a.mean()*np.sqrt(252),a.std(ddof=1)),sortino=ratio(a.mean()*np.sqrt(252),np.mean(a.clip(max=0)**2)**.5),
                tail=-np.sort(a)[:math.ceil(.05*len(a))].mean(),worst=min(a),capture=ratio(a[b>0].sum(),b[b>0].sum()),
                calendar_dd_days=len(draw))
def reader(folder):
    items=read(folder/'index.json')
    with np.load(folder/'paths.npz')as z:
        aux={k:z[k]for k in z.files if not k[0].isdigit()}
        d=defaultdict(dict)
        for k in z.files:
            if k[0].isdigit():
                i,name=k.split('_',1);d[int(i)][name]=z[k]
    return aux,{(item['cost'],item['key'],item['case']):d[item['i']]for item in items}
def single(folder):
    cfg=read(folder/'protocol.json');B=cfg['baseline'];K=cfg['parameters']['primary']
    aux,data=reader(folder);ds=aux['dates'].tolist();idx=ds.index('2021-10-06')
    table=defaultdict(list);paths={}
    for (c,k,t),a in data.items():
        y=data.get((c,B,t),data[c,B,'normal'])
        x=a['x'];v=x[:,0];ref=y['x'][:,0]
        np.testing.assert_allclose(abs(a['exposure']).sum(1),x[:,2],atol=1.e-9)
        assert max(x[:,3:5].max(0))<1.700001
        log=json.loads(a['log'].item()) if 'log'in a else []
        act=[q for q in log if q['withheld']>0]
        if 'wood_orders' in a:
            for order in json.loads(a['wood_orders'].item()):
                day,signal,gauge,reason,qty,filled,status=order
                table['restored'].append(dict(cost=c,key=k,case=t,signal=signal,day=day,gauge=gauge,qty=qty,filled=filled,status=status))
        if 'bindings' in a:
            for day,p1,p2,p3 in json.loads(a['bindings'].item()):
                table['limits'].append(dict(cost=c,key=k,case=t,day=day,desired=p1,baseline=p2,actual=p3))
        if t=='normal':
            for item in act:table['sizes'].append(dict(cost=c,key=k,**item))
        for phase,l,h in [('main',idx,len(ds)-1),('pre',idx,idx+982),('post',idx+982,len(ds)-1),('early',0,idx)]:
            if (phase=='early')!=(t=='early'):continue
            if phase not in ('main','early')and t!='normal':continue
            s=slice(l,h+1);q=slice(l,h);bars=ds[s];turn=a['execution'][q]
            cost=turn[:,4]+x[l+1:h+1,5]/v[q]
            ab=a['exposure'][q]
            signal=[entry for entry in act if ds[l]<=entry['signal']<ds[h]]
            years=(date.fromisoformat(ds[h])-date.fromisoformat(ds[l])).days/365.25
            table['metrics'].append(dict(cost=c,key=k,case=t,window=phase,**wealth(bars,v[s],ref[s]),
                gross=x[q,2].mean(),direction=(3*(ab[:,1]-ab[:,0])).mean(),peak_open=x[l+1:h+1,3:5].max(),
                turn=(turn[:,3].sum()+a['outer'][q].sum())/years,changed=len(signal) if t=='normal'else None,
                changed_days=len(set(z['signal'] for z in signal)) if t=='normal'else None,
                orders=turn[:,0].sum(),full_rate=ratio(turn[:,1].sum(),turn[:,0].sum()),filled=turn[:,5].sum(),
                fee=cost.sum(),borrow=(x[l+1:h+1,6]/v[q]).sum(),longturn=turn[:,6].sum()/years))
        if t=='early':continue
        v=v[idx:];ref=ref[idx:];u=v[1:]/v[:-1]-1
        part=np.diff(np.log(v/ref))
        if t=='normal':
            dates=ds[idx:-1];draw=ref[:-1]<np.maximum.accumulate(ref[:-1])
            monthly=np.array([day[:4] for day in dates])
            for name,mask in [('up',np.diff(ref)>0),('down',np.diff(ref)<0),('rebound',draw&(np.diff(ref)>0)),
                              *[(yr,monthly==yr)for yr in np.unique(monthly)]]:
                table['breakdown'].append(dict(cost=c,key=k,period=name,n=sum(mask),log_delta=part[mask].sum(),relative=np.expm1(part[mask].sum())))
        mask=np.zeros(len(u))
        paths[c,k,{'walk0':'walk','walk504':'roll'}.get(t,t)]=dict(nav=v,cal=v,
              gross=np.c_[mask,x[idx:-1,2],mask],legs=np.c_[mask,u,mask])
    return table,paths,ds[idx:]

