"""AW-RR-ROOM-TAIL. Frozen parent, observable shortfall signal and independent ledgers."""
from dataclasses import replace
from pathlib import Path
import json
import numpy as np
import pandas as pd
from tools.market import all_weather_awrr_roomtune as rt
from tools.market.all_weather_awrr_roomtune import R,W,SY,REG,LAG,years,metrics,save,js,sha,verified,dr
P=rt.O
O=P.parent/'room-tail'
V=pd.read_csv(O/'versions.csv').set_index('key')
F='RT-M4375-R10-F25'
STEP,ROOMONLY,MEAN='RTL-STEP','RTL-ROOM','RTL-MEAN'
OLD=[R,'B',F,'A0','SPY']
NEW=[STEP,ROOMONLY,MEAN]
AUX='RT-WF'
SC=REG+LAG
def load():
    global m,T,days,rf,guard,books,rc,ret7
    spec=json.loads((O/'inputs.json').read_text())
    assert sha(O/'versions.csv')==spec['versions'] and len(spec['files'])==35
    for f,d in spec['files'].items():assert sha(dr.ROOT/f)==d,f
    rt.init()
    m,T,days,rf,guard=rt.m,rt.ts,rt.dates,rt.rf,rt.guard
    rc=rt.test
    ret7=np.c_[m.returns,m.cash_returns]
    assert np.isfinite(ret7).all()
    g=pd.read_csv(verified('paths/A0-targets.csv'),float_precision='round_trip').set_index('date')
    zb={t:(rt.orig[t],True,{}) for t in T}
    a0={}
    for t in T:
        v=g.loc[m.dates[t]]
        a0[t]=(np.array([v.Equity,v.TLT,v.IEF,v.GLD,v.DBC*(2 if guard[t] else 1),0.]),True,{})
        assert rc(t,zb[t][0],True)[0]
    books={R:rt.build(R),F:rt.build(F),'B':zb,'A0':a0,'SPY':{T[0]:(np.eye(6)[0],False,{})}}

def account(key):
    frames=[];orders=[];checks=[]
    for b,mode in REG if key=='SPY' else SC:
        f,o,p,monthly,err=rt.replay(key,books[key],b,mode,pack if mode!='regular' else None)
        if (b,mode)==REG[0]:pack=p
        r=metrics.returns(f)
        idx=np.arange(m.start,len(m.dates))
        held=f[W].values
        old=np.vstack([np.eye(7)[-1],held[:-1]])
        mult=np.c_[m.opens[idx]/m.closes[idx-1],m.bill_open[idx]/m.bill_close[idx-1]]
        gap=(old*(mult-1.)).sum(1)
        starting=np.r_[1e5,f.nav.values[:-1]]
        paid=f.fee.values/starting
        inner=(held*(1-1/np.c_[m.closes[idx]/m.opens[idx],m.bill_close[idx]/m.bill_open[idx]])).sum(1)*(1+r)
        np.testing.assert_allclose(gap+inner-paid,r,atol=1e-11,rtol=0)
        f=f.assign(overnight=gap,intraday=inner,fee_drag=-paid,net=r,bps=b,mode=mode)
        o=o.assign(bps=b,mode=mode)
        rec=dict(key=key,bps=b,mode=mode,months=o.monthly.sum(),protection=(~o.monthly).sum(),cash_min=f.cash.min(),error=err,
                 fee_error=abs(o.notional.sum()*b/10000.-f.fee.sum()),other_legs=int(o.loc[~o.monthly,['delta_'+k for k in SY[:-1] if k!='DBC']].ne(0.).any(axis=1).sum()))
        assert rec['other_legs']==0 and rec['months']==(1 if key=='SPY' else 222)
        if key in OLD and mode=='regular':
            prev=pd.read_csv(P/f'daily/{key}.csv.gz',float_precision='round_trip').query("bps==@b and mode=='regular'")
            po=pd.read_csv(P/f'orders/{key}.csv.gz',float_precision='round_trip').query("bps==@b and mode=='regular'")
            assert f.date.tolist()==prev.date.tolist() and o.signal.tolist()==po.signal.tolist() and o.execution.tolist()==po.execution.tolist()
            rec['nav_diff']=abs(f.nav.values-prev.nav.values).max()
            rec['held_diff']=abs(f[W].values-prev[W].values).max()
            rec['order_diff']=abs(o.filter(regex='^delta_').values-po.filter(regex='^delta_').values).max()
            assert rec['nav_diff']<=1e-5 and rec['held_diff']<=1e-8 and rec['order_diff']<1e-8
            if key==R and b==10:
                use=(days>='2014').values
                s=metrics.risk_metrics(r[use],rf[use],years(days[use]))
                np.testing.assert_allclose([s[v] for v in ['cagr','sortino','calmar','sharpe','daily_es95']],
                                [.091691,1.205009,.601476,.861629,.012634],atol=5.1e-7,rtol=0)
        frames.append(f);orders.append(o);checks.append(rec)
    save(O/f'daily/{key}.csv.gz',pd.concat(frames,ignore_index=True))
    save(O/f'orders/{key}.csv.gz',pd.concat(orders,ignore_index=True))
    return checks

def loss(mat,u,p):
    return np.maximum(0,-(mat@u))*np.maximum(0,mat@(p-u))
def vector(t):
    return [rc(t,books[k][t][0],True)[2] for k in [F,'B',R]]
def signal():
    prev=pd.read_csv(P/'targets.csv.gz',float_precision='round_trip')
    anchors={k:prev[prev.key==k].set_index('signal') for k in (F,R)}
    out=[];level=1.;err=0.
    for t in T:
        u,p,r=vector(t)
        for k,v in [(F,u),(R,r)]:
            err=max(err,float(abs(v-anchors[k].loc[m.dates[t],SY].to_numpy(float)).max()))
        layer='none' if max(abs(u-p))<=1e-8 else 'attack' if max(abs(u-r))<=1e-8 else 'extra'
        if layer!='none':
            z=loss(ret7[t-209:t+1],u,p)
            stress=z[-21:].mean()>z.mean()
            level=max(.50,level-.25) if stress else min(1.,level+.25)
            info=dict(long=z.mean(),short=z[-21:].mean(),short16=z[-16:].mean(),short26=z[-26:].mean(),
                      pressure=stress,status='pressure' if stress else 'normal')
        else:
            level=1.
            info=dict(long=np.nan,short=np.nan,short16=np.nan,short26=np.nan,pressure=False,status='inactive')
        out.append(dict(signal=m.dates[t],execution=m.dates[t+1],layer=layer,level=level,**info))
    assert err<=1e-8
    z=pd.DataFrame(out)
    assert z.layer.value_counts().to_dict()==dict(none=86,extra=72,attack=64)
    return z,err

def event_ids(mask,allow_gap=0):
    i=np.flatnonzero(np.asarray(mask))
    return [] if not len(i) else np.split(i,np.where(np.diff(i)>1+allow_gap)[0]+1)
def support(z):
    yr=z.execution.str[:4].astype(int)
    valid=yr>=2014
    pressure=z.status=='pressure'
    normal=z.status=='normal'
    deep=pressure & pressure.shift(fill_value=False)
    flags={'pressure':pressure,'normal':normal,'deep':deep,'inactive':z.layer=='none',
      'ratio_0.8':z.short>.8*z.long,'ratio_1.2':z.short>1.2*z.long,'16d':z.short16>z.long,'26d':z.short26>z.long}
    rows=[]
    for window,mask in [('full',yr>0),('validation',valid)]:
        for label,grp in [('all',yr>0),('attack',z.layer=='attack'),('extra',z.layer=='extra')]:
            for k,f in flags.items():
                v=f&mask&grp
                rows.append(dict(window=window,layer=label,side=k,months=v.sum(),runs=len(event_ids(v)),merged=len(event_ids(v,1)),
                  years=yr[v].nunique(),early=(v&(yr<=2015)).sum(),middle=(v&yr.between(2016,2020)).sum(),late=(v&(yr>=2021)).sum()))
    x=pd.DataFrame(rows)
    tab=x.set_index(['window','layer','side'])
    for k,r in [('pressure',[50,26,25,5,20]),('normal',[86,36,32,30,24])]:
        assert tab.loc[('full','all',k),['months','runs','early','middle','late']].tolist()==r
    assert tab.loc[('full','all','deep'),['months','runs','middle']].tolist()==[24,12,0]
    for label,val in [('all',[30,58]),('attack',[9,20]),('extra',[21,38])]:
        assert [tab.at[('validation',label,k),'months'] for k in ['pressure','normal']]==val
    assert [tab.at[('full','all',k),'months'] for k in ['ratio_0.8','ratio_1.2','16d','26d']]==[60,40,50,45]
    save(O/'support.csv',x)

def prefix(z):
    rows=[]
    for d in ['2009-03-12','2013-12-31','2015-08-25','2020-03-23','2022-10-20','2025-04-09']:
        n=m.dates.index(d)+1
        marks=[t for t in T if t<n-1]
        sub=replace(m,month_ends=tuple(marks),**{k:getattr(m,k)[:n] for k in ('dates','opens','closes','log_index','returns','cash_returns','bill_open','bill_close')})
        feats,guards=rt.features(sub,marks)
        np.testing.assert_array_equal(guard[:n],guards)
        f=rt.build(F,marks,feats)
        level=1.
        for j,t in enumerate(marks):
            np.testing.assert_allclose(feats[t][-1],rt.cov[t],rtol=0,atol=1e-12)
            np.testing.assert_allclose(f[t][0],books[F][t][0],rtol=0,atol=1e-12)
            u=rc(t,f[t][0],True)[2];p=vector(t)[1]
            if abs(u-p).max()<=1e-8:level=1.
            else:
                l=loss(ret7[:n][t-209:t+1],u,p)
                stress=l[-21:].mean()>l.mean()
                assert stress==z.pressure.iloc[j]
                level=max(.5,level-.25) if stress else min(1.,level+.25)
            assert level==z.level.iloc[j]
        rows.append(dict(cutoff=d,months=len(marks),ok=True))
    save(O/'prefix.csv',pd.DataFrame(rows))

def gate():
    load()
    z,err=signal()
    prefix(z);support(z)
    checks=[]
    for k in OLD:checks.extend(account(k))
    save(O/'reproduction.csv',pd.DataFrame(checks).assign(max_target_difference=err))
    print('Anchors and signal support OK',err,flush=True)
    return z,checks

def labels(z):
    prices=np.c_[m.opens,m.bill_open]
    means=[]
    for t,n in zip(T,T[1:]):
        u,p,_=vector(t)
        x=prices[t+2:n+2]/prices[t+1:n+1]-1.
        assert len(x)==n-t and np.isfinite(x).all()
        means.append(loss(x,u,p).mean() if max(abs(u-p))>1e-8 else np.nan)
    z=z.assign(future=means+[np.nan],through=list(z.execution[1:])+[''],complete=[True]*221+[False])
    save(O/'signal.csv',z)
    rows=[];events=[];tests=[]
    for name,start in [('full','2008'),('validation','2014')]:
        f=z[(z.execution>=start)&z.complete].reset_index(drop=True)
        l=f.future.fillna(0).values
        seg=np.select([f.execution<'2016',f.execution<'2021'],[0,1],2)
        n=len(f);count=np.ceil(n/12).astype(int)
        idx=(np.random.default_rng(3103).integers(0,n,size=(10000,count,1))+np.arange(12)).reshape(10000,-1)[:,:n]%n
        total=np.zeros(len(idx));size=np.zeros(len(idx))
        supported=True;values=[];groups=[];largest=[]
        def contrast(hi,low):
            if not hi.any() or not low.any() or not l[hi|low].mean()>0:return np.nan
            return (l[hi].mean()-l[low].mean())/l[hi|low].mean()
        for layer in ('attack','extra'):
            hi=((f.layer==layer)&f.pressure).values
            low=((f.layer==layer)&~f.pressure).values
            eligible=hi|low
            norm=l[eligible].mean()
            v=contrast(hi,low)
            groups.append((hi,low))
            values.append((eligible.sum(),v))
            layer_ok=bool(norm>0)
            for side,mask in [('pressure',hi),('normal',low)]:
                ids=event_ids(mask)
                cover=len(np.unique(seg[mask]))
                layer_ok=layer_ok and len(ids)>=5 and cover>=2
                use=max(ids,key=lambda arr:l[arr].sum())
                for gap in (0,1):
                    for ev in event_ids(mask,gap):
                        events.append(dict(window=name,layer=layer,side=side,gap=gap,first=f.execution.iloc[ev[0]],last=f.execution.iloc[ev[-1]],
                                      months=len(ev),sum_loss=l[ev].sum(),share=l[ev].sum()/l[mask].sum() if l[mask].sum() else np.nan))
                if side=='pressure':
                    largest.append((l[use].sum()/norm,use))
                    remain=hi.copy();remain[use]=False
                    without=contrast(remain,low)
                rows.append(dict(window=name,layer=layer,side=side,months=mask.sum(),runs=len(ids),merged=len(event_ids(mask,1)),
                    coverage=cover,mean_loss=l[mask].mean(),top_event_share=l[use].sum()/l[mask].sum() if l[mask].sum() else np.nan,
                    gap=l[hi].mean()-l[low].mean(),normalized_gap=v,without_top_pressure=without))
            for row in rows[-2:]:row['eligible']=bool(layer_ok)
            supported=supported and layer_ok and v>0 and without>0
            H,L=hi[idx],low[idx]
            nh,nl=H.sum(1),L.sum(1)
            sh,sl=(l[idx]*H).sum(1),(l[idx]*L).sum(1)
            with np.errstate(divide='ignore',invalid='ignore'):
                total+=(nh+nl)*(sh/nh-sl/nl)/((sh+sl)/(nh+nl))
            size+=nh+nl
        sample=total/size
        ok=np.isfinite(sample)
        lo,up=np.quantile(sample[ok],[.025,.975])
        keep=np.ones(n,bool)
        keep[max(largest,key=lambda e:e[0])[1]]=False
        ex=sum(((u|p)&keep).sum()*contrast(u&keep,p) for u,p in groups)/sum(((u|p)&keep).sum() for u,p in groups)
        gap=sum(a*b for a,b in values)/sum(a for a,b in values)
        tests.append(dict(window=name,n_calendar=n,pooled=gap,lo=lo,hi=up,invalid=1-ok.mean(),ex_top=ex,
            supported=bool(supported and lo>0 and ex>0)))
    save(O/'prediction.csv',pd.DataFrame(rows))
    save(O/'prediction_events.csv',pd.DataFrame(events))
    save(O/'prediction_bootstrap.csv',pd.DataFrame(tests))
    print(tests,flush=True)

def build(z):
    records=[]
    mean={}
    for key in [*NEW,*OLD]:
        if key in NEW:books[key]={}
        for j,t in enumerate(T):
            row=z.iloc[j]
            layer=row.layer
            active=layer!='none'
            if key in NEW:
                wanted=0.
                if key==MEAN and active:wanted=mean[layer]
                elif key==STEP and active or key==ROOMONLY and layer=='attack':wanted=row.level
                p,u=books['B'][t][0],books[F][t][0]
                w=p+wanted*(u-p)
                fail=not rc(t,w,True)[0]
                if fail:w=p.copy()
                books[key][t]=(w,True,{})
                actual=0. if fail else wanted
            else:
                if t not in books[key]:continue
                fail=False
                w=books[key][t][0]
                actual=wanted=(float(active) if key==F else float(layer=='attack') if key==R else 0. if key=='B' else np.nan)
            if key=='SPY':
                y=rt.full(w)
                e=1.
                vol=np.sqrt(rt.cov[t][0,0])
            else:
                ok,e,y,vol=rc(t,w,books[key][t][1])
            if key not in ('SPY','A0'):
                assert ok
                U,P,_=vector(t)
                np.testing.assert_allclose(y,P+actual*(U-P),atol=1e-10,rtol=0)
            records.append(dict(key=key,signal=row.signal,execution=row.execution,layer=layer,status=row.status,
              state=row.level,request=wanted,actual=actual,fallback=fail,pre_DBC=w[4],guard=guard[t],equity_share=e,
              limit=rt.limit[t],sigma=vol,**dict(zip(SY,y))))
        if key==STEP:
            mean=pd.DataFrame(records).groupby('layer').actual.mean().to_dict()
    x=pd.DataFrame(records)
    save(O/'targets.csv',x)
    levels=[]
    for window,start in [('full','2008'),('validation','2014')]:
        for (key,layer),g in x[(x.execution>=start)&(x.layer!='none')].groupby(['key','layer']):
            levels.append(dict(window=window,key=key,layer=layer,months=len(g),mean=g.actual.mean(),
                            step_full_mean=mean[layer],difference=g.actual.mean()-mean[layer],fallback=g.fallback.sum()))
    save(O/'retention.csv',pd.DataFrame(levels))

def main():
    z,checks=gate()
    labels(z)
    build(z)
    for k in NEW:checks.extend(account(k))
    assert len(checks)==30
    save(O/'checks.csv',pd.DataFrame(checks))
if __name__=='__main__':main()
