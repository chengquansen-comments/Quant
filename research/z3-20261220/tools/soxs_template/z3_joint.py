"""Independent trend sleeve, daily USD-M price and funding overlay on Z3.20."""
from pathlib import Path
import numpy as np
from tools.data_center.storage import atomic_write
from . import z3_capital as cap,z3_bear as bear
from .z3_capital import c,s,x,p,g,gate,z,inp,read_json,catalog_lock,BASE,OLD,hurdle

RUN=inp.ROOT/'z3-joint_20261219'
FUNDS=inp.PANEL.parent/'btc-eth-sol-funding.json'
CASES={f'Z3.{m}-b{d}@0.1.0':(m,d/100) for m in range(47,51) for d in (20,40,60)}
NAMES=(BASE,OLD,*CASES)


def split(key):
    if key is None:return None,None
    m,d=CASES[key]
    return f'Z3.{40 if m<49 else 42}-b{round(d*100)}@0.1.0',f'Z3.{43 if m%2 else 44}-b{round(d*100)}@0.1.0'


def path(config,key,lag=1,skip=None,switch=None):
    inputs,fund=config
    k,u=split(key)
    changes={i:split(v)[0] for i,v in switch.items()} if switch else None
    changes2={i:split(v)[1] for i,v in switch.items()} if switch else None
    off=(max(0,skip[0]-1),skip[1]-1) if skip else None
    _,result,_=cap.replay(inputs,k,lag,off,changes)
    nav,w,peak=result[:3]
    args=(nav,w,peak,bear.signals(inputs[3][:,:3],w),inputs[3][:,:3],fund,inputs[1][lag][-1])
    return bear.path(args,u,lag,skip,changes2)


pressure=bear.pressure


def run():
    hashes={q.name:z.pool.shared.old.verified(q) for q in (cap.RUN,bear.RUN,c.RUN,s.RUN)}
    inputs=read_json(inp.PANEL)
    dates=inputs['dates']
    clk=x.PH.F.schedule(dates[0],dates[-1])
    times=[clk[d][1] for d in dates]
    ratio=np.array(inputs['ratio'])
    fund=np.zeros((len(ratio),3))
    for t,j,rate,mark in read_json(FUNDS):
        i=int(np.searchsorted(times,t,side='right'))-1
        assert times[i]<=t<times[i+1]
        fund[i,j]+=rate*mark/inputs['prices'][i][j]
    oldbook=read_json(cap.RUN/'ledger.json')['paths']
    earlier=read_json(bear.RUN/'ledger.json')['paths']
    raw=read_json(s.shared.SOURCE/'ledger.json')
    for cost in oldbook:oldbook[cost].update(earlier[cost])
    spans=read_json(cap.RUN/'protocol.json')['parameters']['events']
    protocol=dict(strategy_id='z3-joint',strategy_version='0.1.0',baseline=BASE,controls=[OLD],variants=CASES,
        windows=[dates[0],'2025-09-05','2026-07-29',dates[-1]],capital=x.Z1.SEED,costs=x.Z1.FEES,
        parameters=dict(screens=cap.SCREENS,events=spans,step=.05,
        support='63日负收益主币616/648/659日，转负25/27/29次；126日484/608/671日，9/26/17次。使用连续标准化动量，未选最佳阈值。',
        rules='47为40加43，48为40加44，49为42加43，50为42加44。两个部件共用同一档强度，无额外交叉挑选。各腿按既有步长上限，独立仓仍需通过剩余风险限制。'),
        execution='两部件均按纽约共同收盘日级决策，下一共同收盘生效，联合延迟再晚一天，按原资金费和换手核算，额外空头只为可成交情景，未模拟排队。',
        scoring='事后组合检验。双成本较低Calmar，504训练每126重选。合并39组PBO及DSR，另列新增族。继承分段，同期撤销两个机制，等平均名义。无独立前瞻。',
        robustness=gate.ID,data_visibility=dict(hashes=hashes,files={q.name:x.Z1.digest(q) for q in (Path(__file__),FUNDS,inp.PANEL,Path(cap.__file__),Path(bear.__file__))}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        books=read_json(s.RUN/'ledger.json')
        old=read_json(s.OLD);ext=read_json(s.TAIL)['scenario']
        results,ledger,daily,args={},{},{},{}
        family=list(cap.CASES)+list(bear.CASES)+list(CASES)
        for cost,b in books.items():
            fee=x.Z1.FEES[cost]
            ctx=g.reconstruct(b,cost,old[cost],ext[cost],1)
            ref=p.replay(b,ctx,c.TABLE,c.SEED,c.STD)
            nav,w,peak,*_=c.prev.runpath(ref[:2],ratio,fee,(20,.85))
            np.testing.assert_allclose(nav,oldbook[cost][OLD]['nav'],rtol=1e-10)
            ctx2=g.reconstruct(b,cost,old[cost],ext[cost],2)
            args[cost]=((b,{1:ctx,2:ctx2},cap.features(b,raw[cost]),ratio),fund)
            np.testing.assert_allclose(path(args[cost],None)[0],nav,rtol=1e-10)
            t=results[cost]={}
            l=ledger[cost]={}
            for k in NAMES:
                if k==BASE:
                    pos=np.einsum('ijk,ij->ik',np.array(b['signed']),np.repeat(b['shares'],4,axis=1))
                    curve,pos,high,*_=c.prev.runpath((np.array(b['base']),pos),ratio,fee,(0,1))
                    stages=(high,pos)
                else:
                    curve,pos,orders,trade,stages=path(args[cost],None if k==OLD else k)
                gross=abs(pos).sum(axis=1)
                a=t[k]=dict(full=z.stats(dates,curve,np.array(b['base'])),gross=float(gross.mean()),
                  native=p.engine.nav_stats(curve[-95:],dates[-95:]),peak={},
                  periods={d:p.engine.nav_stats(curve[i:j],dates[i:j]) for d,i,j in [('early',0,dates.index('2025-09-05')+1),('late',dates.index('2025-09-05'),len(dates))]})
                for n,v in c.SH.items():
                    a['peak'][n]=g.overview(np.maximum.reduce([pressure(h,v) for h in stages]),dates)
                l[k]=dict(nav=curve.tolist(),gross=gross.tolist())
                if k in (BASE,OLD):continue
                l[k]['overlay']=orders.tolist()
                a['turn']=float(trade.sum());a['fee_proxy']=float(fee*trade.sum())
                a['funding_paid']=float((orders[:-1]*fund).sum())
                a['delay']=z.stats(dates,path(args[cost],k,2)[0],nav)
                for ctrl in (BASE,OLD):
                    compare=a[ctrl]={}
                    anchor=np.asarray(l[ctrl]['nav'])
                    xgross=np.array(l[ctrl]['gross'])
                    m=gross.mean()/xgross.mean()
                    match=g.p.dyn.prior.scale(anchor,xgross,fee,m)[0]
                    compare.update(relative=float(curve[-1]/anchor[-1]-1),scale=float(m),matched=z.stats(dates,match,anchor),
                        windows={f'{n}-{side}':gate.windows(dates,curve,anchor,n,side=='tail') for n in (126,252) for side in ('head','tail')})
                    delta=np.diff(np.log(curve/anchor))
                    values={dates[i]:float(delta[i:j].sum()) for i,j in spans}
                    compare.update(events=values,concentration=gate.concentration(values),screen=hurdle(a['full'],t[ctrl]['full']))
                print(cost,k,round(a['full']['cagr']*100,2),round(a['full']['drawdown']*100,2),flush=True)
            daily[cost]=np.column_stack([np.diff(np.array((oldbook[cost]|l)[k]['nav']))/np.array((oldbook[cost]|l)[k]['nav'][:-1]) for k in family])
        picks={}
        for i in range(504,len(dates)-1,126):
            def score(k):return min(p.engine.nav_stats(t[k]['nav'][:i+1],dates[:i+1])['calmar'] for t in ledger.values())
            picks[i]=max(CASES,key=score)
        walk={}
        for cost,l in ledger.items():
            selected=path(args[cost],None,switch=picks)[0]
            walk[cost]={k:p.engine.nav_stats(v[504:],dates[504:]) for k,v in [('selected',selected),*((k,l[k]['nav']) for k in NAMES)]}
        pbo={str(n):gate.audit.pbo(daily,n,family) for n in (6,8)}
        pbo['new']=gate.audit.pbo({k:v[:,-len(CASES):] for k,v in daily.items()},8,list(CASES))
        audit={}
        for ix,(k,(m,d)) in enumerate(CASES.items()):
            dsr={cost:gate.dsr(v,ix+len(cap.CASES)+len(bear.CASES),len(family)) for cost,v in daily.items()}
            near=[o for o,(n,u) in CASES.items() if m==n and abs(abs(d-u)-.2)<1e-9]
            best={v[k][ctrl]['concentration']['best'] for v in results.values() for ctrl in (BASE,OLD)}-{None}
            for cost,t in results.items():
                a=t[k]
                a['omit']={}
                for i,j in spans:
                    if dates[i] not in best:continue
                    alt=path(args[cost],k,skip=(i,j))[0]
                    a['omit'][dates[i]]=p.engine.nav_stats(alt,dates)
            audit[k]=dict(neighbors=near,dsr=dsr)
            for ctrl in (BASE,OLD):
                def improves(o):return all(t[o]['full']['calmar']>t[ctrl]['full']['calmar'] for t in results.values())
                passed=[n for n in ('growth','defense','efficiency') if all(t[k][ctrl]['screen'][n] for t in results.values())]
                decision=gate.decide({cost:t[k][ctrl]['windows'] for cost,t in results.items()},dsr,pbo['8']['pbo'],[improves(o) for o in near],
                    all(t[k]['full']['calmar']>t[k][ctrl]['matched']['calmar'] for t in results.values()),
                    all(t[k]['delay']['calmar']>t[ctrl].get('delay',t[ctrl]['full'])['calmar'] for t in results.values()),improves(k),
                    independent_events={cost:t[k][ctrl]['events'] for cost,t in results.items()},
                    omissions={cost:{d:a['calmar']>t[ctrl]['full']['calmar'] for d,a in t[k]['omit'].items()} for cost,t in results.items()},
                    walk_forward=all(t['selected']['calmar']>t[ctrl]['calmar'] for t in walk.values()),original_limits=bool(passed))
                audit[k][ctrl]=dict(decision,large=passed)
        lines=['# Z3.47 至 Z3.50 下行预算和熊市独立仓 v0.1.0','','|版本|成本|年化|最大回撤|Calmar|Sharpe|平均名义|相对20终值|等名义20年化|逐腿不利重叠110%触线日|',
          '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
        for k in NAMES:
            for cost,t in results.items():
                a=t[k];b=a['full']
                match=f"{a[OLD]['matched']['cagr']:.2%}" if k in CASES else '—'
                lines.append(f"|{k}|{cost}|{b['cagr']:.2%}|{b['drawdown']:.2%}|{b['calmar']:.3f}|{b['sharpe']:.3f}|{a['gross']:.2%}|{b['ending']/t[OLD]['full']['ending']-1:+.2%}|{match}|{a['peak']['severe110']['days']}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        p.jm8_v11.write_frozen(RUN/'ledger.json',dict(dates=dates,paths=ledger))
        p.jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id='z3-joint',strategy_version='0.1.0',protocol_sha256=x.Z1.digest(RUN/'protocol.json'),
            artifacts_sha256={v:x.Z1.digest(RUN/v) for v in ('report.md','ledger.json')},results=results,pbo=pbo,audit=audit,walk=walk,picks=picks))


if __name__=='__main__':
    run()

