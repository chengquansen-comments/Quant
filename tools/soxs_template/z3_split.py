"""Factorial Z3.48 replication, component restrictions and paired audits."""
from pathlib import Path
from types import FunctionType
import sys
import numpy as np
from tools.data_center.storage import atomic_write
from . import z3_joint_execution as ex,z3_bear as bear
from .z3_joint_execution import joint,cap,inp,p,g,z,x,s,read_json,catalog_lock,prev,SEED,TABLE,c,long,tape,q,BASE,OLD
gate=cap.gate
BUD='Z3.40-b60@0.1.0'
SHORT='Z3.44-b60@0.1.0'
FULL='Z3.48-b60@0.1.0'
CONTROLS=(BASE,OLD,BUD,SHORT,FULL)
CASES={f'Z3.{m}-b{d}@0.1.0':(m,d/100) for m in range(51,55) for d in (20,40,60)}
NAMES=(*CONTROLS,*CASES)
RUN=inp.ROOT/'z3-split_20261219'
TAGS=('normal','delay','half','lock5','stuck')
# Same replay code and quote rules as the prior study, with a local name registry.
execute=FunctionType(ex.native.__code__,dict(vars(ex),NAMES={k:(0,0) for k in NAMES}),ex.native.__name__,ex.native.__defaults__)


def prepare():
    marks=read_json(inp.PANEL)
    dates=marks['dates']
    clk=x.PH.F.schedule(dates[0],dates[-1])
    times=[clk[d][1] for d in dates]
    ratio=np.array(marks['ratio'])
    fund=np.zeros((len(ratio),3))
    for t,j,rate,price in read_json(bear.FUNDS):
        i=int(np.searchsorted(times,t,side='right'))-1
        fund[i,j]+=rate*price/marks['prices'][i][j]
    old=read_json(s.OLD);ext=read_json(s.TAIL)['scenario']
    raw=read_json(s.shared.SOURCE/'ledger.json')
    args={}
    for cost,b in read_json(s.RUN/'ledger.json').items():
        ctx={i:g.reconstruct(b,cost,old[cost],ext[cost],i) for i in (1,2)}
        scores=cap.features(b,raw[cost])
        signal=scores[:,2].copy()
        scores[:,0]=signal*[1,0]
        scores[:,1]=signal*[0,1]
        scores[:,2]=np.minimum(signal,0)
        scores[:,3]=np.column_stack([signal[:,0],np.minimum(signal[:,1],0)])
        scores[:,4]=signal
        args[cost]=((b,ctx,scores,ratio),fund)
    return dates,args


def alias(k):
    if k is None or k in (OLD,SHORT):return None
    if k in (BUD,FULL):return 'Z3.42-b60@0.1.0'
    m,d=CASES[k]
    return f'Z3.{m-13}-b{round(d*100)}@0.1.0'


def simulate(params,k,lag=1,off=None,switch=None):
    inputs,fund=params
    b,ctx,scores,ratio=inputs
    semi=np.array(b['returns'])[:,1]*np.asarray(b['shares'])[:-1,1]
    if k==BASE:
        pos=np.einsum('ijk,ij->ik',np.array(b['signed']),np.repeat(b['shares'],4,axis=1))
        return np.array(b['base']),pos,pos,semi
    change={i:alias(n) for i,n in switch.items()} if switch else None
    ref,res,now=cap.replay(inputs,alias(k),lag,(max(0,off[0]-1),off[1]-1) if off else None,change)
    nav,w,peak=res[:3]
    extra=bear.signals(ratio[:,:3],w)
    curve,combined,orders,*_=bear.path((nav,w,peak,extra,ratio[:,:3],fund,ctx[lag][-1]),None if k in (OLD,BUD) else SHORT,lag)
    target=ref[1].copy()
    target[:,:3]+=orders
    return curve,combined,target,semi*now[:-1,1]*1.05


def protocol(window):
    folders=[ex.RUN,joint.RUN,bear.RUN,cap.RUN,cap.prev.RUN,s.RUN,c.RUN]
    hashes={f.name:z.pool.shared.old.verified(f) for f in folders}
    original=read_json(cap.RUN/'protocol.json')
    x.Z1.verify_hashes({x.Z1.REPO/k:h for k,h in read_json(prev.RUN/'protocol.json')['data_visibility']['files'].items()})
    return dict(strategy_id='z3-split-'+window,strategy_version='0.1.0',baseline=OLD,controls=CONTROLS,variants=CASES,
        windows=original['windows'] if window=='daily' else q.WINDOWS[window],capital=SEED,costs=x.Z1.FEES,
        parameters=dict(fixed_interval=['2024-06-05','2025-04-21'],events=original['parameters']['events'],tags=TAGS,
         support='主压加密上调848/846天，V7均745天；原回撤218区间V7上调195，向上跨越1仅一次。沿用20/40/60与每日5点，不拟合新阈值。',
         rules='20为底，40仅预算，44仅空头，48两者。51只调加密，52只调V7，53两仓仅降，54加密双向且V7仅降。51至54都保留44的60点空头上限。'),
        execution='纽约共同收盘日级信号，下一共同收盘生效，沿用原20保险及挂单回放。旧窗只模拟加密分钟成交，V7按冻结日收益乘系数，原生七合约；反转先平。延迟、退半、每十轮前五轮禁退、同时换仓禁退。压力沿用下跌冲击，未覆盖BTC上行挤空。',
        scoring='已见历史，主窗扩展。双成本正常终值不低于48、最大回撤严格缩小且不高于20，日级相对20保留大增量标准。双成本较低Calmar排序。同族邻档；日级合并51组PBO、DSR及冻结事件交叉剔除，504训练126重选。分钟126/252两端、等平均名义、延迟及各窗口分列。无独立前瞻。',
        robustness=gate.ID,data_visibility=dict(hashes=hashes,scripts={f.name:x.Z1.digest(f) for f in (Path(__file__),Path(cap.__file__),Path(bear.__file__),Path(ex.__file__),bear.FUNDS)}))


def compare(t,k,ctrl,dates,fee):
    v=t[k];b=t[ctrl]
    nav=np.array(v['nav']);ref=np.array(b['nav'])
    gross=np.array(b['gross'])
    mult=np.mean(v['gross'])/np.mean(gross)
    match=g.p.dyn.prior.scale(ref,gross,fee,mult)[0]
    return dict(relative=float(nav[-1]/ref[-1]-1),matched=z.stats(dates,match,ref),scale=float(mult),
                windows={f'{n}-{side}':gate.windows(dates,nav,ref,n,side=='tail') for n in (126,252) for side in ('head','tail')})


def daily(dates,args,protocol):
    spans=protocol['parameters']['events']
    prior=[read_json(f/'ledger.json')['paths'] for f in (cap.RUN,bear.RUN,joint.RUN)]
    family=[*cap.CASES,*bear.CASES,*joint.CASES,*CASES]
    results,ledger,matrix={},{},{}
    for cost,params in args.items():
        frozen={k:v for panel in prior for k,v in panel[cost].items()}
        l=ledger[cost]={};t=results[cost]={}
        for k in NAMES:
            nav,pos,target,semi=simulate(params,k)
            if k in CONTROLS:np.testing.assert_allclose(nav,frozen[k]['nav'],rtol=1e-10)
            l[k]=dict(nav=nav.tolist(),gross=abs(pos).sum(axis=1).tolist(),target=target.tolist(),semi=semi.tolist())
            a=t[k]=dict(full=z.stats(dates,nav,np.array(frozen[BASE]['nav'])))
            if k in (BASE,OLD):continue
            a['delay']=p.engine.nav_stats(simulate(params,k,2)[0],dates)
            a['screen']=cap.hurdle(a['full'],t[OLD]['full'])
            a['comparison']=compare(l,k,OLD,dates,x.Z1.FEES[cost])
            delta=np.diff(np.log(nav/l[OLD]['nav']))
            values={dates[i]:float(delta[i:j].sum()) for i,j in spans}
            a.update(events=values,concentration=gate.concentration(values))
        matrix[cost]=np.column_stack([np.diff(v)/v[:-1] for v in (np.array((frozen|l)[k]['nav']) for k in family)])
        print(cost,'daily verified',flush=True)
    picks={}
    for i in range(504,len(dates)-1,126):
        def score(k):return min(p.engine.nav_stats(t[k]['nav'][:i+1],dates[:i+1])['calmar'] for t in ledger.values())
        picks[i]=max(CASES,key=score)
    walk={}
    for cost,l in ledger.items():
        # Start with the existing short overlay, no dynamic budget before training.
        nav=simulate(args[cost],SHORT,switch=picks)[0]
        walk[cost]={k:p.engine.nav_stats(v[504:],dates[504:]) for k,v in [('selected',nav),*((k,l[k]['nav']) for k in NAMES)]}
    pbo={str(n):gate.audit.pbo(matrix,n,family) for n in (6,8)}
    audit={}
    def improves(k):return all(t[k]['full']['calmar']>t[OLD]['full']['calmar'] for t in results.values())
    for k,(mode,d) in CASES.items():
        best={v[k]['concentration']['best'] for v in results.values()}-{None}
        neighbors=[o for o,(m,a) in CASES.items() if m==mode and abs(abs(a-d)-.2)<1e-9]
        dsr={cost:gate.dsr(v,family.index(k),len(family)) for cost,v in matrix.items()}
        for cost,t in results.items():
            t[k]['omit']={dates[i]:p.engine.nav_stats(simulate(args[cost],k,off=(i,j))[0],dates) for i,j in spans if dates[i] in best}
        large=any(all(t[k]['screen'][n] for t in results.values()) for n in ('growth','defense','efficiency'))
        audit[k]=gate.decide({cost:t[k]['comparison']['windows'] for cost,t in results.items()},dsr,pbo['8']['pbo'],[improves(o) for o in neighbors],
            all(t[k]['full']['calmar']>t[k]['comparison']['matched']['calmar'] for t in results.values()),
            all(t[k]['delay']['calmar']>t[OLD]['full']['calmar'] for t in results.values()),improves(k),
            independent_events={cost:t[k]['events'] for cost,t in results.items()},
            omissions={cost:{d:v['calmar']>t[OLD]['full']['calmar'] for d,v in t[k]['omit'].items()} for cost,t in results.items()},
            walk_forward=all(t['selected']['calmar']>t[OLD]['calmar'] for t in walk.values()),original_limits=large)
        audit[k].update(large=large,dsr=dsr,neighbors=neighbors)
    return dict(results=results,pbo=pbo,audit=audit,picks=picks,walk=walk),dict(dates=dates,paths=ledger)


def save(folder,proto,out,ledger,lines):
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode())
    p.jm8_v11.write_frozen(folder/'ledger.json',ledger)
    p.jm8_v11.write_frozen(folder/'results.json',dict(strategy_id=proto['strategy_id'],strategy_version='0.1.0',protocol_sha256=x.Z1.digest(folder/'protocol.json'),
       artifacts_sha256={v:x.Z1.digest(folder/v) for v in ('report.md','ledger.json')},**out))


def run_daily():
    proto=protocol('daily')
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',proto)
        dates,args=prepare()
        out,ledger=daily(dates,args,proto)
        lines=['# Z3.48 组件拆分与约束 v0.1.0','','|策略|成本|年化|回撤|Calmar|夏普|10%回撤次数|','|---|---|---:|---:|---:|---:|---:|']
        for k in NAMES:
            for cost,t in out['results'].items():
                a=t[k]['full']
                lines.append(f"|{k}|{cost}|{a['cagr']:.2%}|{a['drawdown']:.2%}|{a['calmar']:.3f}|{a['sharpe']:.3f}|{a['dd10']}|")
        save(RUN,proto,out,ledger,lines)


if __name__=='__main__':
    run_daily()

