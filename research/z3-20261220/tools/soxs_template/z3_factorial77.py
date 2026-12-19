"""Frozen daily budget ablation using Z3.62.2. No exchange access."""
from . import z3_no_short_gate as n
from .z3_no_short_gate import (p,g,d,x,z,s,gate,tape,engine,SEED,ROOT,BASE,HIGH,OFF,read_json,catalog_lock,digest,qa,last,exits)
from pathlib import Path
import numpy as np
from . import z3_budget_shocks as old
from datetime import date,timedelta
from . import z3_budget_overlap as prior
from . import z3_marginal_budget as marg
from itertools import product
from types import FunctionType,SimpleNamespace
from math import factorial
RUN=ROOT/'z3-factorial-77_20261220'
HYPE='2025-09-05'
def case(t,l,g,b):
    if not (t or l or g) and b==-1:return BASE
    if t and l and g:
        if b==-1:return n.OLD
        if b==60:return OFF
        return marg.key(73,b)
    return f"Z3.77-{t}{l}{g}-{'flat' if b<0 else b}@0.1.0"
FULL=case(1,1,1,20)
TEN=case(1,1,1,10)
CORE={case(*a):a for a in product(range(2),range(2),range(2),(-1,0,20))}
BLOCKS=[(1,1,1),(0,1,1),(1,0,1),(0,0,1),(1,1,0)]
CENTERS=[case(*a,20) for a in BLOCKS]
LOCAL={k:[case(*a,b) for b in (10,20,30)] for k,a in zip(CENTERS,BLOCKS)}
CTRL=(BASE,TEN,OFF,FULL)
CASES=CORE|{case(*a,b):(*a,b) for a in BLOCKS for b in (10,30)}|{OFF:(1,1,1,60)}
FAMILY=tuple(dict.fromkeys((*marg.FAMILY,*[k for k in CASES if k!=BASE])))
def protocol():
    m=n.protocol()
    visibility=m['data_visibility']
    visibility.update(script=digest(Path(__file__)),roots={u.name:z.pool.shared.old.verified(u) for u in (marg.RUN,prior.RUN,old.RUN,n.RUN)},tiers=digest(g.TIERS))
    prev=read_json(marg.RUN/'ledger.json')
    q=prev['dates'].index(HYPE)
    summary={}
    for c,l in prev['targets'].items():
        for k in CTRL:assert np.flatnonzero(np.array(l[k])[:,3])[0]==q
        summary[c]=[]
        for w in (prev['budgets'][c][FULL][:q],prev['budgets'][c][FULL][q:-1]):
            summary[c].append([(int(f.sum()),int(f[0])+int(sum(np.diff(f.astype(int))==1))) for f in (np.array(w)>1+1e-9,np.array(w)<1-1e-9)])
    m.update(strategy_id='z3-factorial-77',baseline=BASE,controls=CTRL,variants=CASES,scenarios=['normal','delay','native'],
      scoring='双成本较低共同Calmar。四开关全排列Shapley拆解对数终值、逐日回撤及首尾126/252胜率。全账本分无HYPE和有HYPE，重置区间高水位、不重开；另测8月1日旧切点。20和单项去掉趋势、放大、保护及去趋势与放大为中心，邻域10/30。主压相对20均须年化不降、逐日回撤下降、两段Calmar不降；保留相对正式大增量、标准门槛，风险关闭只诊断。首126后504扩展126步隔一日、分档近邻、原事件交叉撤销、等敞口、延迟、累计族6/8块PBO与DSR。未覆盖更早搜索，无前瞻。')
    m['parameters']=dict(events=m['parameters']['events'],centers=CENTERS,family=FAMILY,neighbors=LOCAL,support=summary,
      flags='三个开关依次为加密趋势配额30%、全仓1.05倍、预测与执行保证金保护。预算-1恒定1，0仅保留原动态预算负半边，其他值为原无空头预算正增量上限点数。所有关闭均保留原Z2底层保护及合约最大名义限制。HYPE入篮从2025-09-05目标生效区间起。按日决策。')
    return m

# Reuse the frozen limit recursion, bypass only its diagnostic NAV that hardcodes 1.05.
def projection(book,ctx,scale):return None,ctx[2]*scale,None
core=d.cap.p
guard=FunctionType(core.replay.__code__,dict(vars(core),g=SimpleNamespace(**(vars(core.g)|dict(replay=projection)))),argdefs=core.replay.__defaults__)
def plan(args,c,signal,panel,config,base):
    trend,leverage,protection,limit=config
    b,contexts,scores,ratio=args[0]
    data,tilt,current,goal,fee=contexts[1]
    if not trend:
        tilt=np.zeros_like(tilt)
        current,goal=current.copy(),goal.copy()
        current[:,:4]=np.einsum('ij,ijk->ik',np.repeat(b['shares'],4,axis=1),data[3])[:,:4]*1.05
        goal[:,:4]=base*1.05
    mult=1.05 if leverage else 1.
    now,future=old.budget(scores,panel,(67,5))
    if limit<0:now,future=np.ones_like(now),np.ones_like(future)
    else:now,future=[np.minimum(a,1+limit/100) for a in (now,future)]
    current=current.copy()/1.05*mult;goal=goal.copy()/1.05*mult
    current[:,:4]*=now[:,None];goal[:,:4]*=future[:,None]
    if protection:
        scale=guard(b,(data,tilt,current,goal,fee),d.cap.c.TABLE,d.cap.c.SEED,d.cap.c.STD,1)[3]
    else:scale=np.ones_like(goal)
    w=current*scale
    w[:,:4]=qa.src.align.inputs(args,signal)*mult*now[:,None]*(1+tilt[:,:4])*scale[:,:4]
    assert w[:,:4].min()>=0
    return w,np.asarray(b['returns'])[:,1]*np.asarray(b['shares'])[:-1,1]*mult

def run():
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        proto=protocol()
        p.jm8_v11.write_frozen(RUN/'protocol.json',proto)
        dates,args=d.prepare()
        panel=read_json(d.inp.PANEL)
        signal=read_json(qa.src.align.SIGNAL)
        parent=read_json(marg.RUN/'ledger.json')
        source=read_json(qa.src.TARGETS/'ledger.json')
        assert source['dates']==dates==parent['dates']==panel['dates']
        plans={}
        for c,t in source['paths'].items():
            raw=g.p.intentions(args[c][0][0],c,read_json(s.OLD)[c],read_json(s.TAIL)['scenario'][c])[:,:4]
            plans[c]={}
            for k,v in CASES.items():
                w,semi=plan(args[c],c,signal[c],panel,v,raw)
                if k in parent['targets'][c]:
                    ref=np.asarray(parent['targets'][c][k])
                    np.testing.assert_allclose(w,ref,atol=1e-11,rtol=0)
                    w=ref
                if k==n.OLD:np.testing.assert_allclose(w,t[k]['target'],atol=1e-11,rtol=0)
                plans[c][k]=(w,semi)
            print(c,'verified targets',flush=True)
        execute(proto,dates,plans,source,parent)

def execute(proto,dates,plans,source,parent):
    _,ds,data=tape.load(dates)
    assert ds==dates
    sl,nd,minutes=engine.calendar('native',source)
    results={};ledger={}
    def simulate(c,k,tag='normal',omit=None,switch=None,risk=False):
        w,v=plans[c][k]
        if switch:
            w=w.copy()
            for i,t in switch.items():w[i+1:i+127]=plans[c][t][0][i+1:i+127]
        if omit:
            i,j,ctrl=omit
            w=w.copy();v=v.copy()
            w[i:j]=plans[c][ctrl][0][i:j];v[i:j]=plans[c][ctrl][1][i:j]
        native=tag=='native'
        return engine.replay(minutes if native else data,nd if native else dates,w[sl] if native else w,None if native else v,x.Z1.FEES[c],k if CASES[k][2] else BASE,tag='delay' if tag=='delay' else 'normal',risk=risk,full=tag=='normal' and not omit and not switch)
    from tools.data_center.storage import atomic_write
    import json
    for c in plans:
        l=ledger[c]={};t=results[c]={}
        for k in dict.fromkeys((*CTRL,*CENTERS,*CORE,*CASES)):
            t[k]={};l[k]={}
            detailed=k in (*CTRL,*CENTERS,n.OLD,marg.ZERO)
            for tag in (('normal','delay','native') if detailed else ('normal',)):
                v,b=simulate(c,k,tag,risk=detailed and tag!='native')
                if k in parent['paths'][c]:
                    ref=parent['paths'][c][k].get('nav' if tag=='normal' else tag)
                    if ref:np.testing.assert_allclose(b['nav'],ref,rtol=1e-10)
                if tag=='normal':
                    l[k].update({name:b[name] for name in ('nav','gross','calendar')})
                    v['capture']=z.stats(dates,np.array(b['nav']),np.array(l[BASE]['nav']))['capture']
                    v['fees']=float(-sum(row[10] for row in b['ledger']))
                    v['funding']=float(sum(row[9] for row in b['ledger']))
                    v['turn']=float(sum(row[11]/row[2] for row in b['ledger']))
                else:l[k][tag]=b['nav']
                t[k][tag]=v
            print(c,k,round(t[k]['normal']['cagr'],4),round(t[k]['normal']['calendar_dd'],4),flush=True)
        atomic_write(RUN/(c+'.json'),json.dumps(dict(paths=l,results=t),allow_nan=False).encode())
    lines=['# Z3.77 组件拆解','','依次为趋势、放大、保证金保护，flat 无动态预算，0 仅保留下行防守。','','|版本|成本|年化|逐日回撤|共同Calmar|夏普|累计收益|','|---|---|---:|---:|---:|---:|---:|']
    for k in CASES:
        for c,t in results.items():
            v=t[k]['normal']
            lines.append(f"|{k}|{c}|{v['cagr']:.2%}|{v['calendar_dd']:.2%}|{v['calmar']:.3f}|{v['sharpe']:.3f}|{v['total']:.2%}|")
    d.save(RUN,proto,dict(results=results),dict(dates=dates,paths=ledger,targets={c:{k:w.tolist() for k,(w,_) in a.items()} for c,a in plans.items()}),lines)
if __name__=='__main__':run()
