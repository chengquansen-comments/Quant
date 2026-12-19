from . import z3_capacity_calendar as capacity
"""Continuous review with no capital resets between historical windows."""
from pathlib import Path
import numpy as np
from . import z3_calendar_tape as tape,z3_holiday as h
from .z3_holiday import cal,inp,p,d,s,x,g,z,src,q,BASE,OLD,HIGH,TR,REFS,SEED,read_json,catalog_lock,gate,CASES,NAMES,TAGS,INPUT,protocol,policy

def run(win):
    root=inp.ROOT/'z3-holiday-full_20261219'
    proto=protocol('expanded')
    proto['data_visibility']['inputs']=z.pool.shared.old.verified(INPUT)
    proto['data_visibility']['files_extra']={f.name:x.Z1.digest(f) for f in (Path(__file__),Path(tape.__file__),Path(capacity.__file__),Path(h.__file__),tape.feed.ROOT/'receipts.json',tape.feed.ROOT/'funds.json',tape.feed.ROOT/'supplement.json')}
    source=read_json(src.TARGETS/'ledger.json')
    info=read_json(INPUT/'ledger.json')
    signals=read_json(src.align.SIGNAL)
    dates=source['dates'];n=len(dates)
    train,step=504,126
    # Freeze event groups from prior deep drawdowns without looking at candidate outcomes.
    spans=read_json(d.cap.RUN/'protocol.json')['parameters']['events']
    proto.update(strategy_id='z3-holiday-full',windows=[dates[0],dates[-1]],
       execution=proto['execution']+' 全窗统一使用加密真实分钟，V7历史日级代理，10万起独立复利不重置。模拟总委托按汇总量消耗分钟流动性，不代表可单笔提交。Z3.62.1超出已验证名义分档拒绝该新增档并尝试下一档，压力超过最高档列为未定价；另测1万起。',
       scoring='三段已见样本后的连续复核。504训练126重选，沿用原长窗双基准回撤合段。其余同主窗。周末、工作日休市、仅重挂、逐段取消及独立关键周末取消。')
    proto['scoring']=proto['scoring']+'双成本胜51高档终值与自然日回撤，延迟不损失、110%触线不增；较低共同Calmar选择。前后126/252、6/8块、邻档、等名义。'
    proto['parameters'].update(events=spans,train=train,step=step,special=['2024-08-02','2025-01-17'])
    proto['strategy_version']='0.1.1'
    root.mkdir(exist_ok=True)
    with catalog_lock(root):
        p.jm8_v11.write_frozen(root/'protocol.json',proto)
        sl,ds,data=tape.load(dates)
        assert ds==dates
        print('coverage',len(data[0]),len(dates),flush=True)
        inputs={}
        for cost,t in source['paths'].items():
            a=info['paths'][cost]
            pars=tuple(np.asarray(a[n])[sl] for n in ('coeff','hedge','vol'))
            inputs[cost]=({k:(np.array(t[k]['target'])[sl],np.array(t[k]['semi'])[sl][:n-1] ) for k in REFS},pars)
        def simulate(cost,k,tag='normal',selector='both',omit=None,switch=None,risk=False,full=False,seed=SEED):
            t,pars=inputs[cost]
            target,semi=t.get(k,t[HIGH])
            rule=policy(*CASES.get(k,(0,0)),*pars,signals[cost],selector,omit,switch) if k in CASES or switch else None
            return capacity.replay(data,dates,target,semi,x.Z1.FEES[cost],k,rule,tag,risk,full,seed)
        results,ledger,matrix={},{},{}
        for cost in inputs:
            t=results[cost]={};l=ledger[cost]={};panel=[]
            for k in NAMES:
                a=t[k]={};b=l[k]={}
                for tag in TAGS:
                    v,book=simulate(cost,k,tag,risk=tag in ('normal','delay','lock5','stuck'),full=tag=='normal')
                    a[tag]=v
                    if tag=='normal':b.update(book)
                    else:b[tag]=book['nav']
                a['small']=simulate(cost,k,seed=10000.)[0]
                if k in CASES:
                    nav=np.array(b['nav'])
                    panel.append(np.diff(nav)/nav[:-1])
                    for ref in (HIGH,OLD):
                        comp=a[ref]=d.compare(l,k,ref,dates,x.Z1.FEES[cost])
                        delta=np.diff(np.log(nav/l[ref]['nav']))
                        ev={dates[i]:float(delta[i:j].sum()) for i,j in spans}
                        comp.update(events=ev,concentration=gate.concentration(ev))
                    if CASES[k][1] in (.75,1.):
                        a['ablation']={mode:simulate(cost,k,selector=mode)[0] for mode in ('weekend','holiday','repost')}
                        for day in proto['parameters']['special']:
                            i=dates.index(day)
                            a['ablation'][day]=simulate(cost,k,omit=(i,i+1))[0]
                print(win,cost,k,round(a['normal']['total'],4),round(a['normal']['calendar_dd'],4),flush=True)
            matrix[cost]=np.column_stack(panel)
        picks={}
        for i in range(train,n-1,step):
            def score(k):return min(p.engine.nav_stats(t[k]['nav'][:i+1],dates[:i+1])['calmar'] for t in ledger.values())
            picks[i]=max(CASES,key=score)
        switches={}
        for i,k in picks.items():switches.update({j:CASES[k] for j in range(i,min(i+step,n))})
        walk={}
        for cost,t in ledger.items():
            selected=simulate(cost,HIGH,switch=switches)[1]['nav']
            walk[cost]={k:p.engine.nav_stats(v[train:],dates[train:]) for k,v in [('selected',selected),*((k,t[k]['nav']) for k in REFS)]}
        pbo={str(n):gate.audit.pbo(matrix,n,list(CASES)) for n in (6,8)}
        audit={}
        for idx,(k,(m,f)) in enumerate(CASES.items()):
            near=[o for o,(mode,v) in CASES.items() if m==mode and abs(v-f)==.25]
            dsr={cost:gate.dsr(v,idx,len(CASES)) for cost,v in matrix.items()}
            best={t[k][ctrl]['concentration']['best'] for ctrl in (HIGH,OLD) for t in results.values()}-{None}
            for cost,t in results.items():
                t[k]['omitted']={dates[i]:simulate(cost,k,omit=(i,j))[0] for i,j in spans if dates[i] in best}
            def screen(t):
                a,b=t[k],t[HIGH]
                return a['normal']['total']>b['normal']['total'] and a['normal']['calendar_dd']<b['normal']['calendar_dd'] and a['delay']['total']>=b['delay']['total'] and all(a[q]['risk']['days']<=b[q]['risk']['days'] for q in ('normal','delay','lock5','stuck'))
            passed=all(screen(t) for t in results.values())
            audit[k]=dict(dsr=dsr,near=near,passed=passed)
            for ctrl in (HIGH,OLD):
                def improves(o,tag='normal'):return all(t[o][tag]['calmar']>t[ctrl][tag]['calmar'] for t in results.values())
                audit[k][ctrl]=gate.decide({cost:t[k][ctrl]['windows'] for cost,t in results.items()},dsr,pbo['8']['pbo'],[improves(o) for o in near],
                    all(t[k]['normal']['calmar']>t[k][ctrl]['matched']['calmar'] for t in results.values()),improves(k,'delay'),improves(k),
                    independent_events={cost:t[k][ctrl]['events'] for cost,t in results.items()},
                    omissions={cost:{d:v['calmar']>t[ctrl]['normal']['calmar'] for d,v in t[k]['omitted'].items()} for cost,t in results.items()},
                    walk_forward=all(t['selected']['calmar']>t[ctrl]['calmar'] for t in walk.values()),original_limits=passed)
        lines=['# Z3.59 至 Z3.61 休市授权 '+win+' v0.1.0','','|版本|成本|情景|累计收益|共同回撤|逐日回撤|共同Calmar|周末订单|工作日休市订单|不利110%触线区间|','|---|---|---|---:|---:|---:|---:|---:|---:|---:|']
        for tag in TAGS:
            for k in NAMES:
                for cost,t in results.items():
                    v=t[k][tag]
                    lines.append(f"|{k}|{cost}|{tag}|{v['total']:.2%}|{v['drawdown']:.2%}|{v['calendar_dd']:.2%}|{v['calmar']:.3f}|{v['weekend']['orders']}|{v['holiday']['orders']}|{v.get('risk',{}).get('days','—')}|")
        d.save(root,proto,dict(results=results,audit=audit,walk=walk,picks=picks,pbo=pbo),dict(dates=dates,origin=data[-1],symbols=g.SYMS,paths=ledger),lines)


if __name__=='__main__':run('continuous')
