"""Portable analysis on public simulation arrays. Ratios are fractions, currency is USDT."""
from pathlib import Path
from datetime import date
import hashlib,json,io,csv,math
from collections import defaultdict
import numpy as np
import signal_sv as sig
import episodes
HOME=Path(__file__).resolve().parent
BASE,K=sig.BASE,sig.K
COSTS=('main','stress')
MATCH=sig.ident('constant-gross');DIR=sig.ident('constant-sector')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_bytes())
def read(run):
    log=load(run/'index.json')
    with np.load(run/'paths.npz',allow_pickle=False)as z:
        aux={k:z[k] for k in z.files if not k[0].isdigit()}
        bins=defaultdict(dict)
        for name in z.files:
            if name[0].isdigit():
                index,k=name.split('_',1)
                bins[int(index)][k]=z[name]
    return aux,{(q['cost'],q['key'],q['scenario']):bins[q['index']] for q in log},log
def encode(rows):
    buf=io.StringIO()
    w=csv.DictWriter(buf,list(dict.fromkeys(x for r in rows for x in r)),lineterminator='\n')
    w.writeheader()
    for r in rows:
        w.writerow({k:format(v,'.12g') if isinstance(v,(np.floating,float))else v for k,v in r.items()})
    return buf.getvalue().encode('utf-8-sig')
def ratio(x,y):return x/y if abs(y)>1.e-12 else None
def mean(x):return float(np.mean(x)) if len(x) else None
def stretches(x):
    return np.flatnonzero(np.diff(np.r_[False,x,False].astype(int))).reshape(-1,2)
def risk(v):
    d=1.-v/np.maximum.accumulate(v)
    peaks=np.flatnonzero(d<1.e-12);depth=np.maximum.reduceat(d,peaks)
    return dict(dd=d.max(),d15=sum(depth>.15),d20=sum(depth>.20),days15=sum(d>=.15),days20=sum(d>=.20),
       underwater=max(np.diff(np.r_[peaks,len(v)]))-1,ulcer=np.mean(d*d)**.5)
def performance(ds,nav,cal,ref,turn):
    t=(date.fromisoformat(ds[-1])-date.fromisoformat(ds[0])).days/365.25
    r=np.diff(nav)/nav[:-1];u=np.diff(ref)/ref[:-1];growth=nav[-1]/nav[0];cagr=growth**(1/t)-1
    common=risk(nav)['dd'];m=risk(cal)
    return dict(start=ds[0],end=ds[-1],n=len(r),cagr=cagr,multiple=growth,terminal=nav[-1],cumulative=growth-1,
        relative=growth/(ref[-1]/ref[0])-1,**m,common_dd=common,calmar=ratio(cagr,common),
        calmar_calendar=ratio(cagr,m['dd']),sharpe=ratio(r.mean()*np.sqrt(252),r.std(ddof=1)),
        sortino=ratio(r.mean()*np.sqrt(252),np.mean(r.clip(max=0)**2)**.5),
        es=-np.sort(r)[:math.ceil(.05*len(r))].mean(),worst=min(r),worst_end=ds[r.argmin()+1],
        capture=ratio(r[u>0].sum(),u[u>0].sum()),turn=sum(turn)/t)
def contrib(a):
    r=a['legs'].sum(1)
    return a['legs']*np.divide(np.log1p(r),r,where=r!=0,out=np.ones_like(r))[:,None]
def sector(x):return 3*(x[:,5]-x[:,4])
def stand(aux,c,k,scale):
    ds=aux['dates'].tolist();fee=.001 if c=='main'else .003
    # Raw V7 unit credit before the J01 share, 1.05 multiplier, and the 351 enhancement.
    unit=aux[c+'_unit'];ref=aux[c+'_standalone']
    np.testing.assert_allclose(np.diff(ref)/ref[:-1],unit,atol=1.e-10)
    extra=abs(np.diff(scale,prepend=1.))*aux[c+'_ugross']
    change=scale*unit-extra*fee
    nav=np.r_[1.,np.cumprod(1.+change)]
    row=performance(ds,nav,nav,ref,scale*aux[c+'_uturn']+extra)
    return dict(cost=c,key=k,**row,additional_fee=extra.sum()*fee,cut=sum(scale<1.-1.e-10),
          q05=mean(change[unit<=np.quantile(unit,.05)]))
def single_day(pos):
    return .15*abs(pos[:,:4]).sum(1)+.05*(abs(sector(pos))+abs(pos[:,6]))
def compute(aux,data,log,stress=None):
    tab=defaultdict(list);ds=aux['dates'].tolist()
    lookup,wood=episodes.analyze(aux,data,K,BASE)
    tab.update(wood)
    for c in COSTS:
        px=aux['prices'][:-1];market=aux['market'][:-1];raw=aux[c][:-1,4:]
        bank=sig.path_bank(px,market,raw)
        np.testing.assert_array_equal(bank,aux[c+'_bank'])
        for k in sig.family:
            f=sig.policy(px,market,raw,k)
            active=f['mult']<1-1.e-10
            id0=stretches(f['risk'])[:,0]
            apart=[]
            for t in id0:
                if not apart or t-apart[-1]>=21:apart.append(int(t))
            tab['support'].append(dict(cost=c,key=k,at_risk=f['risk'].sum(),signals=len(id0),spaced=len(apart),
                pre=sum(id0<982),post=sum(id0>=982),native=sum(id0>=1206),adverse=sum(f['adverse']&f['risk']),
                other=sum(~f['adverse']&f['risk']),first=sum(f['action']==1),further=sum(f['action']==2),
                restore=sum(f['action']==3),timeout=sum(f['action']==4),base_reset=sum(f['action']==5),
                active=active.sum(),episodes=len(stretches(active)),peak_cut=max(1-f['mult'])))
            if k==K:
                for i in range(len(active)):
                    anchor=f['anchor'][i]
                    tab['daily'].append(dict(cost=c,day=ds[i],end=ds[i+1],phase=['修复','扩张','转弱','收缩'][aux['phase'][i]],
                       last_break=ds[anchor] if anchor>=0 else '',mult=f['mult'][i],sector_raw=3*(raw[i,1]-raw[i,0]),
                       **{a:f[a][i] for a in ('coef','resid','returns','market','up','down','eligible','adverse','risk','increment','fail','action')}))
    for item in log:
        c,k,t=item['cost'],item['key'],item['scenario'];tag=t.split('_match')[0]
        a=data[c,k,t];ref=data.get((c,BASE,tag),data[c,BASE,'normal'])
        nav=a['nav'];cal=a['cal'];n=len(nav)-1;dates=ds[-n-1:];m=a['sv'][:,0]
        info=dict(cost=c,key=k,scenario=t)
        if t=='normal':tab['standalone'].append(stand(aux,c,k,m))
        assert n==len(ref['nav'])-1 and m.min()>0 and m.max()<=1.+1e-10
        assert np.isfinite(nav).all()and min(nav)>0
        np.testing.assert_allclose(np.diff(nav)/nav[:-1],a['legs'].sum(1),atol=1.e-9)
        np.testing.assert_allclose(a['book'][:,10],a['sv'][:,2]+a['sv'][:,3],atol=1.e-11)
        met=performance(dates,nav,cal,ref['nav'],a['turn'])
        book=a['book'];fees=a['fees'];j=a['legs'][:,1];y=ref['legs'][:,1]
        marked=a['held'];target=a['target'];fill=a['filled'].sum(0)
        assert np.all(book[:,0]+1.e-9>=np.maximum(book[:,3],book[:,4]))
        weighted=contrib(a);z=weighted.sum(0)
        np.testing.assert_allclose(z.sum(),np.log(met['multiple']),atol=1.e-8)
        if stress:
            amount=nav[:-1] if tag not in ('native','fixed') else np.full(n,75000.)
            pressure=stress(marked,amount)
            met.update(pressure=max(pressure),over85=sum(pressure>.85))
        e=sector(target)
        old=a['start'].copy()
        initial=nav[:-1] if tag not in ('native','fixed') else np.full(n,75000.)
        old[1:]=marked[:-1]*(initial[:-1]/initial[1:])[:,None]
        envelope=np.maximum(abs(old),abs(target))
        # Absolute SOXS and SOXL count in the same direction. Add 5% of the third reservation.
        worst=.15*envelope[:,:6].sum(1)+.05*(envelope[:,6]+book[:,0])
        met.update(gross=a['gross'].sum(1).mean(),v7gross=a['gross'][:,1].mean(),v7mean_target=abs(target[:,4:]).sum(1).mean(),
                   peak_sector=e.max(),mean_spy=abs(target[:,6]).mean(),first_stress=max(worst[1:]),
                   reserve=book[:,0].mean(),resize=book[:,10].sum(),third_fee=book[:,9].sum(),
                   order_fee=fees[:,0].sum(),funding=fees[:,1].sum(),v7_requests=fill[1,0],v7_filled=fill[1,1],
                   worst_v7=min(j),positive=sum(j>0),v7_pnl=j.sum())
        tab['metrics'].append(dict(**info,**met))
        effect=m<1.-1.e-10;changes=np.abs(np.diff(m,prepend=1.))>1.e-10
        net=weighted-contrib(ref);bret=ref['legs'].sum(1);y0=a['legs'].sum(1)
        netlog=net.sum(1)
        shared=lookup.get((c,k,t),{})
        tab['sv'].append(dict(**info,days=effect.sum(),episodes=len(stretches(effect)),changes=changes.sum(),
               sector=e.mean(),wood=shared.get('wood'),fire=ratio(j[y>0].sum(),y[y>0].sum()),earth=met['ulcer'],metal=met['es'],
               water=ratio(fill[1,1],fill[1,0]) if tag=='native' else None,cut_fee=book[:,10].sum()-ref['book'][:,10].sum(),
               recovery3=shared.get('recovery3'),v7log=z[1],crypto_log=z[0],third_log=z[2],
               delta_v7=net[:,1].sum(),delta_crypto=net[:,0].sum(),delta_third=net[:,2].sum(),
               up=netlog[bret>0].sum(),down=netlog[bret<0].sum(),total=netlog.sum(),v7_positive_cost=net[y>0,1].sum(),
               v7_negative_saved=net[y<0,1].sum(),actionable=sum(effect&(a['filled'][:,1,0]>0)) if tag=='native' else None,
               delta_charge=a['sv'][:,2].sum(),peak_reduction=max(1.-m),**{j:v for j,v in shared.items() if j not in ('wood','recovery3')}))
        if t in ('normal','fixed','native'):
            ii=np.arange(n)
            for window in ['pre','post',*sorted(set(d[:4] for d in dates[:-1]))]:
                mask=ii[np.array([d<'2025-09-05' if window=='pre'else d>='2025-09-05' if window=='post'else d[:4]==window for d in dates[:-1]])]
                if not len(mask):continue
                l,h=mask[0],mask[-1]+1
                tab['periods'].append(dict(**info,period=window,start=dates[l],end=dates[h],n=len(mask),cut=effect[mask].sum(),
                     relative=np.expm1(netlog[mask].sum()),v7_log=net[mask,1].sum(),dd=risk(nav[l:h+1])['dd']))
            for i,label in enumerate(['修复','扩张','转弱','收缩']):
                mask=aux['phase'][-n:]==i
                tab['cycle'].append(dict(**info,phase=label,n=mask.sum(),cut=effect[mask].sum(),sector=mean(e[mask]),
                    log_gain=netlog[mask].sum(),v7_log=net[mask,1].sum(),capture=ratio(j[mask&(y>0)].sum(),y[mask&(y>0)].sum()),
                    v7_down=net[mask&(y<0),1].sum()))
        if k==K and t in ('normal','native','fixed'):
            for i in range(n):
                tab['actions'].append(dict(**info,signal=dates[i],end=dates[i+1],mult=m[i],sector=e[i],baseline_sector=sector(ref['target'][i:i+1])[0],
                    v7=j[i],base_v7=y[i],net=y0[i],original=bret[i],log_gain=netlog[i],delta_resize=a['sv'][i,2],
                    req_v7=a['filled'][i,1,0] if tag=='native' else None,fill_v7=a['filled'][i,1,1] if tag=='native' else None))
            for l,h in stretches(effect):
                hi=min(h+3,n)
                tab['interventions'].append(dict(**info,first=dates[l],last=dates[h-1],n=h-l,peak=max(1-m[l:h]),
                     log_gain=netlog[l:h].sum(),v7_log=net[l:h,1].sum(),next3=netlog[h:hi].sum() if hi>h else None,
                     total_with_next3=netlog[l:hi].sum(),cut_fee=a['sv'][l:hi,2].sum()))
            peak=np.maximum.accumulate(ref['nav'])[:-1]
            for label,mask in [('J01跌',bret<0),('J01涨',bret>0),('J01水下上涨',(bret>0)&(ref['nav'][:-1]<peak-1.e-9)),
                               ('作用日',effect),('非作用日',~effect),('最差5%',bret<=np.quantile(bret,.05))]:
                tab['contrast'].append(dict(**info,period=label,n=mask.sum(),log_gain=netlog[mask].sum(),
                    v7=net[mask,1].sum(),crypto=net[mask,0].sum(),third=net[mask,2].sum()))
    for c in COSTS:
        for tag in ('normal','fixed','native'):
            for ctrl in (MATCH,DIR):
                tries=[q for q in log if q['key']==ctrl and q['cost']==c and q['scenario'].split('_match')[0]==tag]
                for i,q in enumerate(tries):
                    def value(row):
                        p=data[c,row['key'],row['scenario']]
                        return (p['gross'][:,1] if ctrl==MATCH else sector(p['target'])).mean()
                    trial=dict(key=K,scenario=tag)
                    goal=value(trial);v=value(q);x=data[c,K,tag];y=data[c,ctrl,q['scenario']]
                    tab['matched'].append(dict(cost=c,scenario=tag,control=ctrl,attempt=i+1,final=i==len(tries)-1,
                          scale=q['constant'],mean=goal,matched=v,error=v-goal,within=abs(v-goal)<=1.e-4,
                          total_error=y['gross'].sum(1).mean()-x['gross'].sum(1).mean(),
                          relative=x['nav'][-1]/y['nav'][-1]-1,calmar_diff=next(q['calmar']for q in tab['metrics']if q['cost']==c and q['key']==K and q['scenario']==tag)-next(r['calmar']for r in tab['metrics']if r['cost']==c and r['key']==ctrl and r['scenario']==q['scenario'])))
    return tab

