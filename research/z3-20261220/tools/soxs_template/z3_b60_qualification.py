"""Read-only qualification of a locked Z3.51-b60, never a live signal source."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib
import numpy as np
from . import z3_btc_short_lots as last
from .z3_btc_short_lots import d,g,z,p,s,x,src,gate,tape,engine,HIGH,SEED,ROOT,read_json,catalog_lock
from .z3_short_lots import BASE,OLD,TR
from .z3_ledger import MID
from . import z3_split_execution as split
from tools.data_center.storage import atomic_write

RUN=ROOT/'z3-b60-qualification-verified_20261219'
LEFT='Z3.51-b50@0.1.0'
RIGHT='Z3.51-b70@0.1.0'
KEYS=(BASE,OLD,MID,HIGH,TR,LEFT,RIGHT)
TAGS=('normal','delay','small','half','lock5')
REG=ROOT.parent/'research_champions'
WARM=126


def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()


def setup():
    meta=last.protocol()
    for folder in (last.RUN,src.TARGETS,src.align.RUN):
        z.pool.shared.old.verified(folder)
    reg=read_json(REG/'active_z2.json')
    assert reg['version']=='1.3.0' and digest(REG/reg['record'])==reg['sha256']
    meta.update(strategy_id='z3-b60-qualification',strategy_version='0.1.0',baseline=BASE,controls=[OLD,MID,TR],
                variants={LEFT:.5,HIGH:.6,RIGHT:.7},windows=['2021-10-06','2025-09-05','2026-07-29','2026-12-10'],
                execution='原b60目标冻结。按Z3.62.2整步、纽约共同日收盘后北京08模拟被动申报。长窗仅加密按分钟，V7冻结日账本。另跑七合约原生。未授权实盘。',
                scoring='不选新冠军。双成本均须严格胜Z2及20的共同Calmar，年化增20点且逐日回撤最多增1点，或回撤少5点年化不降，或逐日Calmar高20%。126预热后两端126/252、504训练126步、同名义、延迟、原分组撤销及上下10点邻档。族内14个研究路径及同引擎9个独立空头候选的重合项按唯一ID统计，非完整历史，前瞻待验证。'.replace('族内14个研究路径及同引擎9个独立空头候选的重合项按唯一ID统计','族内5个预算路径和9个同引擎空头候选'))
    meta['parameters']=dict(events=meta['parameters']['events'],candidate=HIGH,engine='Z3.62.2',seed=SEED,
      support='冻结b60预算高于1主848、压846天，低于1有449/451天，各19次上穿。50/70只作对称扰动，不选参。',
      clocks='UTC20 加密保护后可见目标，提前收盘沿用已完成日线。NY共同收盘，下一共同收盘调整预算，额外延迟一轮。无周末新授权。')
    files=[Path(__file__),Path(engine.__file__),Path(d.__file__),Path(d.cap.__file__),Path(d.bear.__file__),Path(p.__file__),
           Path(g.__file__),Path(src.__file__),Path(src.align.__file__),REG/'active_z2.json',REG/'active_z2_review_execution.json',REG/reg['record'],
           src.TARGETS/'ledger.json',src.align.SIGNAL,last.RUN/'results.json',last.RUN/'ledger.json',g.TIERS]
    meta['data_visibility']['pinned']={f.relative_to(x.Z1.REPO).as_posix():digest(f) for f in files}
    meta['frozen_at_utc']=datetime.now(timezone.utc).isoformat()
    return meta


def generate(params,signal,amplitude):
    inputs,fund=params
    book,contexts,features,ratio=inputs
    ctx=contexts[1]
    scores=features.copy()
    scores[:,0,0]*=amplitude/.60
    scaled=book,contexts,scores,ratio
    ref,sim,now=d.cap.replay(scaled,d.alias(HIGH))
    curve,_,target,semi=d.simulate((scaled,fund),HIGH)
    hedge=target[:,:4]-ref[1][:,:4]
    protected=src.align.inputs(params,signal)
    target[:,:4]=protected*1.05*now[:,0:1]*(1+ctx[1][:,:4])*ref[3][:,:4]+hedge
    return target,semi,now[:,0],hedge[:,0]


def certify_orders(data,book,weights,dates,hybrid,fee):
    a,funding,terms,tick,lot,minimum,_,_,origin=data
    orders=book['orders'];fills=book['fills']
    total=np.zeros((len(orders),2))
    groups={}
    for j,row in enumerate(orders):
        day,kind,leg,reduction,amt,anchor,filled,notional,left,quotes=row
        assert kind=='common' and (origin+quotes[0][0]*60000)%86400000==0
        assert abs(amt/lot[leg]-round(amt/lot[leg]))<1e-6
        assert all(abs(price/tick[leg]-round(price/tick[leg]))<1e-6 for _,_,price in quotes)
        groups.setdefault(day,np.zeros(7))[leg]=amt
    for oid,j,t,px,q in fills:
        row=orders[oid]
        assert j==row[2] and q*row[4]>0 and any(begin<t<end and price==px for begin,end,price in row[9])
        total[oid]+=(abs(q),abs(q*px))
    for j,row in enumerate(orders):
        assert abs(abs(row[4])-row[8]-row[6])<1e-7
        np.testing.assert_allclose(total[j],row[6:8],atol=1e-6,rtol=1e-9)
    # Independent snapshot immediately before each 08:00 batch, including overnight carry.
    ledger={row[0]:row for row in book['ledger']}
    bystamp={}
    for _,j,t,px,q in fills:bystamp.setdefault(t,[]).append((j,px,q))
    initial=np.trunc(weights[0]*SEED/a[0,:,0]/lot)*lot
    if hybrid:initial[4:]=0
    rows=[]
    for i,(t,m,o,e,dep) in enumerate(terms):
        day=dates[i]
        if i:
            qty=np.array(ledger[day][5]);cash=ledger[day][3]
        else:
            qty=initial.copy();cash=SEED-qty@a[0,:,0]
        prior=t
        for ts in range(t,m+1):
            if ts not in bystamp:continue
            cash-=qty@funding[prior:ts].sum(axis=0)
            prior=ts
            for j,px,amount in bystamp[ts]:
                qty[j]=round((qty[j]+amount)/lot[j])*lot[j]
                cash-=amount*px+abs(amount*px)*fee
        cash-=qty@funding[prior:m].sum(axis=0)
        opening=a[m,:,0];equity=cash+qty@opening
        np.testing.assert_allclose(equity,book['events'][i][3],rtol=1e-10)
        delta=groups.get(day,np.zeros(7))
        assert np.all((qty*delta>=0)|(abs(delta)<=abs(qty)+1e-7))
        flat=(weights[i]==0)&(abs(qty)>.5*lot)
        if hybrid:flat[4:]=False
        np.testing.assert_allclose(delta[flat],-qty[flat],atol=1e-8)
        post=(qty+np.where(qty*delta>=0,delta,0.))*opening
        if hybrid:post[4:]=weights[i,4:]*book['nav'][i]
        held=qty*opening
        if hybrid:held[4:]=post[4:]
        rows.append((day,held,post,equity,bool(abs(held-post).sum()>1e-7),float(book['events'][i][2]),bool(flat.any())))
    def usage(values,scale):
        pos=np.array(values);eq=np.array([r[3] for r in rows])
        shock=-np.sign(pos)*abs(g.SEVERE)*scale
        u=-np.sum(pos*shock,axis=1)/eq
        for column,(caps,rates,cum) in zip((abs(pos*(1+shock))).T,engine.TABLE):
            ix=np.searchsorted(caps,column)
            if np.any(ix>=len(caps)):raise ValueError('unpriced proposed stress')
            u+=1.05*(column*rates[ix]-cum[ix])/eq
        return u
    pre=usage([r[1] for r in rows],1)
    post=usage([r[2] for r in rows],1)
    add=np.array([v[4] for v in rows])
    return dict(orders=len(orders),fills=len(fills),flat_days=sum(v[6] for v in rows),
          exceptions=[dict(day=rows[i][0],before=float(pre[i]),after=float(post[i]),fraction=rows[i][5]) for i in np.flatnonzero(add&(post>.85+1e-8))],
          adverse110=g.overview(usage([v[2] for v in rows],1.1),dates[:-1]),
          adverse115=g.overview(usage([v[2] for v in rows],1.15),dates[:-1]))


def run():
    meta=setup()
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',meta)
        dates,args=d.prepare()
        source=read_json(src.TARGETS/'ledger.json')
        original=read_json(last.RUN/'ledger.json')['paths']
        signal=read_json(src.align.SIGNAL)
        assert dates==source['dates']
        plans={}
        for cost,t in source['paths'].items():
            plans[cost]={k:(np.array(t[k]['target']),np.array(t[k]['semi'])) for k in (BASE,OLD,TR)}
            for k,amp in ((MID,.4),(LEFT,.5),(HIGH,.6),(RIGHT,.7)):
                w,v,mult,hedge=generate(args[cost],signal[cost],amp)
                if k in (MID,HIGH):
                    np.testing.assert_allclose(w,t[k]['target'],rtol=1e-10,atol=1e-11)
                    np.testing.assert_allclose(v,t[k]['semi'],rtol=1e-10)
                    w=np.array(t[k]['target']);v=np.array(t[k]['semi'])
                plans[cost][k]=w,v
            print(cost,'targets match',flush=True)
        _,ds,data=tape.load(dates)
        assert ds==dates
        sl,native_dates,minutes=engine.calendar('native',source)
        results={};history={};daily={}
        family=[MID,LEFT,HIGH,RIGHT,TR,*last.CASES]
        for cost,t in plans.items():
            results[cost]={};history[cost]={}
            for k in KEYS:
                w,v=t[k]
                a=results[cost][k]={};l=history[cost][k]={}
                for name in TAGS:
                    stat,b=engine.replay(data,dates,w,v,x.Z1.FEES[cost],k,tag='normal' if name=='small' else name,
                                  risk=name=='normal',full=name=='normal',seed=10000. if name=='small' else SEED)
                    a[name]=stat
                    if name=='normal':
                        if k==HIGH:np.testing.assert_allclose(b['calendar'],original[cost][HIGH]['calendar'],rtol=1e-11)
                        l.update({f:b[f] for f in ('nav','gross','calendar')})
                        stat['turn']=float(sum(row[11]/row[2] for row in b['ledger']))
                        stat['fees']=float(-sum(row[10] for row in b['ledger']))
                        stat['funding']=float(sum(row[9] for row in b['ledger']))
                        stat['check']=certify_orders(data,b,w,dates,True,x.Z1.FEES[cost])
                    else:l[name]=b['nav']
                nv,b=engine.replay(minutes,native_dates,w[sl],None,x.Z1.FEES[cost],k,full=True,risk=True)
                nv['check']=certify_orders(minutes,b,w[sl],native_dates,False,x.Z1.FEES[cost])
                a['native']=nv
                print(cost,k,round(a['normal']['cagr'],4),round(a['normal']['calendar_dd'],4),len(a['normal']['check']['exceptions']),flush=True)
            paths=original[cost]|history[cost]
            daily[cost]=np.column_stack([np.diff(paths[k]['nav'])/paths[k]['nav'][:-1] for k in family])[WARM:]
        picks={}
        for i in range(WARM+504,len(dates)-1,126):
            def score(k):return min(p.engine.nav_stats(l[k]['nav'][WARM:i+1],dates[WARM:i+1])['calmar'] for l in history.values())
            picks[i]=max(family[:5],key=score)
        walk={}
        for cost,l in history.items():
            w,v=plans[cost][HIGH]
            chosen=w.copy()
            for i,k in picks.items():chosen[i+1:i+127]=plans[cost][k][0][i+1:i+127]
            selected=engine.replay(data,dates,chosen,v,x.Z1.FEES[cost],HIGH)[1]['nav']
            walk[cost]={k:p.engine.nav_stats(nav[631:],dates[631:]) for k,nav in [('selected',selected),*((k,l[k]['nav']) for k in KEYS)]}
        pbo={str(n):gate.audit.pbo(daily,n,family) for n in (6,8)}
        pbo['budget']=gate.audit.pbo({c:v[:,:5] for c,v in daily.items()},8,family[:5])
        dsr={c:gate.dsr(v,family.index(HIGH),len(family)) for c,v in daily.items()}
        audits={}
        for ctrl in (BASE,OLD):
            audit=audits[ctrl]={}
            comps={}
            best=set()
            for cost,l in history.items():
                a=comps[cost]=d.compare(l,HIGH,ctrl,dates,x.Z1.FEES[cost])
                nav=np.array(l[HIGH]['nav']);base=np.array(l[ctrl]['nav'])
                a['windows']={f'{n}-{side}':gate.windows(dates[WARM:],nav[WARM:],base[WARM:],n,side=='tail') for n in (126,252) for side in ('head','tail')}
                delta=np.diff(np.log(nav/base))
                a['capture']=z.stats(dates,nav,base)['capture']
                a['events']={dates[i]:float(delta[i:j].sum()) for i,j in meta['parameters']['events']}
                a['concentration']=gate.concentration(a['events'])
                best.add(a['concentration']['best'])
                a['screen']=last.economic(results[cost][HIGH]['normal'],results[cost][ctrl]['normal'])
            for cost,t in plans.items():
                w,v=t[HIGH];comps[cost]['omit']={}
                for i,j in meta['parameters']['events']:
                    if dates[i] in best:
                        weights=w.copy();semi=v.copy()
                        weights[i:j]=t[ctrl][0][i:j];semi[i:j]=t[ctrl][1][i:j]
                        stat=engine.replay(data,dates,weights,semi,x.Z1.FEES[cost],HIGH)[0]
                        comps[cost]['omit'][dates[i]]=stat
            def improves(k,tag='normal'):return all(t[k][tag]['calmar']>t[ctrl][tag]['calmar'] for t in results.values())
            large=any(all(v['screen'][i] for v in comps.values()) for i in range(3))
            decision=gate.decide({c:v['windows'] for c,v in comps.items()},dsr,pbo['8']['pbo'],[improves(o) for o in (LEFT,RIGHT)],
                all(t[HIGH]['normal']['calmar']>comps[c]['matched']['calmar'] for c,t in results.items()),
                improves(HIGH,'delay'),improves(HIGH),independent_events={c:v['events'] for c,v in comps.items()},
                omissions={c:{day:o['calmar']>results[c][ctrl]['normal']['calmar'] for day,o in v['omit'].items()} for c,v in comps.items()},
                walk_forward=all(t['selected']['calmar']>t[ctrl]['calmar'] for t in walk.values()),original_limits=large)
            audit.update(comparisons=comps,decision=decision,large=large)
        lines=['# Z3.51-b60 资格复核 v0.1.0','','|版本|成本|情景|年化|逐日回撤|共同 Calmar|夏普|累计收益|','|---|---|---|---:|---:|---:|---:|---:|']
        for name in (*TAGS,'native'):
            for k in KEYS:
                for cost,t in results.items():
                    v=t[k][name]
                    lines.append(f"|{k}|{cost}|{name}|{v['cagr']:.2%}|{v['calendar_dd']:.2%}|{v['calmar']:.3f}|{v['sharpe']:.3f}|{v['total']:.2%}|")
        d.save(RUN,meta,dict(results=results,audits=audits,pbo=pbo,dsr=dsr,picks=picks,walk=walk),dict(dates=dates,paths=history),lines)


if __name__=='__main__':run()

