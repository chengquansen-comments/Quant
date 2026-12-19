"""Z3.55-57 signals applied to Z3.58 aligned order settlement."""
import sys
from pathlib import Path
import numpy as np
from . import z3_aligned as align
from .z3_aligned import u,d,x,p,s,inp,g,z,prev,prior,q,SEED,read_json,catalog_lock,BASE,OLD,MID,HIGH,CONTROLS
gate=d.gate
CASES={f'Z3.{m}-x{strength:g}@0.1.0':(m,strength) for m in (55,56,57) for strength in (.5,1.,1.5)}
NAMES=(*CONTROLS,*CASES)
TAGS=('normal','delay','half','lock5','stuck')
TARGETS=inp.ROOT/'z3-budget-targets_20261219'


def folder(win):
    return inp.ROOT/f'z3-budget-{win}_20261219'


def protocol(win):
    meta=d.protocol('expanded' if win=='targets' else win)
    meta.update(strategy_id='z3-budget-'+win,strategy_version='0.1.0',baseline=HIGH,controls=CONTROLS,variants=CASES,
        parameters=dict(tags=TAGS,primary='expanded',center=1.,support='主窗三币均值5/21/63区间动量为负187/175/149次，向下穿零43/17/5次。旧快照与授权目标的总绝对差超过10点77次。无离散择时阈值，三档强度，基础预算60点、每日5点。',
        rules='55压缩趋势不支持的正预算，56在短期跌势中先削弱放大，反弹确认时减轻原预算缩减，57按上一共同收盘成交名义与目标的未对齐程度和实际下行风险削减正预算。'),
        execution='各窗独立复利，纽约共同日收盘决策。55/56预算下一共同收盘生效。57用截止上个已完成共同收盘可见状态，延迟测试整套目标晚一日。加密目标按UTC20已完成信号乘保护份额。统一账本比较close及passive。半退、锁五轮及同时增减禁退。早期与扩展V7冻结，原生七合约。',
        scoring='主窗被动成交双成本累计均不低于51高档且回撤均严格下降，同时回撤不高于20。按双成本较低Calmar排序。126训练63重选，6/8块PBO；前后126/252窗、等平均名义、延迟。按至少21收益及基准10%回撤恢复分组，交叉撤销最佳段。历史与前瞻分列。',
        windows=q.WINDOWS if win=='targets' else q.WINDOWS[win])
    meta['data_visibility'].update(aligned=z.pool.shared.old.verified(align.RUN),scripts3={f.name:x.Z1.digest(f) for f in (Path(__file__),Path(u.__file__),Path(align.__file__),align.SIGNAL)})
    return meta


def build():
    meta=protocol('targets')
    TARGETS.mkdir(exist_ok=True)
    with catalog_lock(TARGETS):
        p.jm8_v11.write_frozen(TARGETS/'protocol.json',meta)
        dates,args=d.prepare()
        signals=read_json(align.SIGNAL)
        ledger=read_json(align.RUN/'ledger.json')['paths']
        paths={}
        lines=['# Z3.55 至 Z3.57 目标输入 v0.1.0','',*NAMES]
        for cost,(inputs,fund) in args.items():
            b,ctx,scores,ratio=inputs
            prices=np.log(ratio[:,:3])
            trend={}
            for n in (5,21,63):
                values=np.zeros(len(dates))
                for i in range(n,len(dates)):
                    x0=prices[i-n:i]
                    values[i]=np.mean(np.tanh(x0.sum(axis=0)/np.maximum(np.linalg.norm(x0,axis=0),1e-10)))
                trend[n]=values
            a=paths[cost]={k:dict(target=v['target'],semi=v['semi']) for k,v in ledger[cost].items()}
            goal=align.inputs((inputs,fund),signals[cost])
            raw=scores[:,0,0]
            direction=(trend[21]+trend[63])/2
            for k,(mode,strength) in CASES.items():
                if mode==57:continue
                changed=scores.copy()
                if mode==55:
                    unsupported=np.clip(strength*(1-direction)/2,0,1)
                    desired=raw-np.maximum(0,raw)*unsupported
                else:
                    # The five-session confirmation changes only the speed of releasing risk.
                    lower=np.clip(-trend[5]*strength,0,1)
                    repair=np.clip(trend[5]*strength,0,1)
                    desired=raw*(1-np.where(raw>0,lower,repair))
                changed[:,0,0]=desired
                params=(b,ctx,changed,ratio)
                ref,sim,now=d.cap.replay(params,d.alias(HIGH))
                curve,_,target,semi=d.simulate((params,fund),HIGH)
                hedge=target[:,:4]-ref[1][:,:4]
                target[:,:4]=goal*1.05*now[:,0:1]*(1+ctx[1][1][:,:4])*ref[3][:,:4]+hedge
                a[k]=dict(target=target.tolist(),semi=semi.tolist(),mult=now[:,0].tolist())
            _,_,now=d.cap.replay(inputs,d.alias(HIGH))
            a[HIGH]['mult']=now[:,0].tolist()
        d.save(TARGETS,meta,dict(variants=list(NAMES)),dict(dates=dates,paths=paths),lines)


def run(win):
    meta=protocol(win)
    meta['data_visibility']['targets']=z.pool.shared.old.verified(TARGETS)
    raw=read_json(TARGETS/'ledger.json')
    dates=raw['dates']
    sl=slice(dates.index(meta['windows'][0]),dates.index(meta['windows'][1])+1)
    n=len(dates[sl])
    train,step=(126,63) if win=='expanded' else (42,21)
    meta['parameters'].update(train=train,step=step)
    # Cut only after all reference drawdowns of at least ten percent have recovered.
    deep=np.zeros(n,bool)
    if win=='expanded':
        for t in read_json(align.RUN/'ledger.json')['paths'].values():
            for key in (OLD,HIGH):
                v=np.asarray(t[key]['paths']['passive'])
                dd=1-v/np.maximum.accumulate(v)
                below=np.flatnonzero(dd>1e-9)
                for group in np.split(below,np.where(np.diff(below)>1)[0]+1):
                    if len(group) and max(dd[group])>=.10:deep[group]=True
    cuts=[0]
    for i in range(1,n-1):
        if not deep[i] and i-cuts[-1]>=21 and n-i>10:cuts.append(i)
    spans=list(zip(cuts,cuts[1:]+[n-1]))
    meta['parameters']['spans']=spans
    out=folder(win);out.mkdir(exist_ok=True)
    with catalog_lock(out):
        p.jm8_v11.write_frozen(out/'protocol.json',meta)
        _,days,data=u.market(win,dates)
        history=read_json(align.RUN/'ledger.json')['paths']
        targets={}
        def runone(cost,key,mode='passive',tag='normal',skip=None,switch=None,risk=False):
            panel=targets[cost]
            schedule=[key]*n
            for i,v in (switch or {}).items():schedule[i:]=[v]*(n-i)
            if skip:schedule[skip[0]:skip[1]]=[HIGH]*(skip[1]-skip[0])
            # All variants share the frozen V7 plan. Only 57 observes realized inventory.
            def adjust(i,j,w,states):
                name=schedule[j]
                plan=panel.get(name,panel[HIGH])[0][j].copy()
                if name not in CASES or CASES[name][0]!=57 or not j:return plan
                old=states[j-1]
                actual=np.array(old['crypto'])
                signal=np.array(old['desired'])
                gap=min(1.,abs(actual-signal).sum()/max(.1,abs(signal).sum(),abs(actual).sum()))
                # Realized losses of the held crypto quantities over completed intervals.
                a=data[0]
                history=[]
                for h in range(max(0,j-21),j):
                    t,_,_,e,_=data[2][h]
                    pos=np.array(states[h-1]['crypto']) if h else panel[HIGH][0][0,:4]
                    ret=a[e-1,:4,3]/(a[t-1,:4,3] if t else a[0,:4,0])-1
                    history.append(min(0.,float(pos@ret))**2)
                downside=np.sqrt(np.mean(history))
                # Fraction of the 85-point pressure limit consumed by an adverse 110% move.
                pressure=min(1.,abs(actual).sum()*.44/.85)
                severity=1-(1-gap)*(1-pressure)*(1-min(1.,downside/.05))
                surplus=max(0.,panel[HIGH][2][j]-1)
                trim=min(1.,CASES[name][1]*severity)*surplus/(1+surplus)
                plan[:4]-=np.maximum(plan[:4],0)*trim
                return plan
            w,semi,_=panel.get(key,panel[HIGH])
            return u.replay(data,days,w,semi,x.Z1.FEES[cost],key,mode,tag,adjust,risk)
        results={};ledger={};daily={}
        for cost,t in raw['paths'].items():
            targets[cost]={k:(np.asarray(v['target'])[sl],np.asarray(v['semi'])[sl][:-1] if win!='native' else None,np.asarray(v.get('mult',[]))[sl]) for k,v in t.items()}
            a=results[cost]={};l=ledger[cost]={};matrix=[]
            for k in NAMES:
                entry=a[k]={};path=l[k]={}
                for tag in ('close',*TAGS):
                    v,b=runone(cost,k,'close' if tag=='close' else 'passive','normal' if tag=='close' else tag,risk=tag in ('normal','delay','lock5','stuck'))
                    entry[tag]=v
                    if tag=='normal':path.update(b)
                    else:path[tag]=b['nav']
                    if win=='expanded' and k in CONTROLS and tag in ('normal','close'):
                        np.testing.assert_allclose(b['nav'],history[cost][k]['paths']['passive' if tag=='normal' else tag],rtol=1e-11)
                if k in CASES:
                    nav=np.array(path['nav'])
                    matrix.append(np.diff(nav)/nav[:-1])
                    for ctrl in (HIGH,OLD):
                        entry[ctrl]=d.compare(l,k,ctrl,days,x.Z1.FEES[cost])
                        delta=np.diff(np.log(nav/l[ctrl]['nav']))
                        values={days[i]:float(delta[i:j].sum()) for i,j in spans}
                        entry[ctrl].update(events=values,concentration=gate.concentration(values))
                print(win,cost,k,round(entry['normal']['total'],4),round(entry['normal']['drawdown'],4),flush=True)
            daily[cost]=np.column_stack(matrix)
        picks={}
        for i in range(train,n-1,step):
            def rank(k):return min(p.engine.nav_stats(v[k]['nav'][:i+1],days[:i+1])['calmar'] for v in ledger.values())
            picks[i]=max(CASES,key=rank)
        walk={}
        for cost,t in ledger.items():
            selected=runone(cost,HIGH,switch=picks)[1]['nav']
            walk[cost]={k:p.engine.nav_stats(v[train:],days[train:]) for k,v in [('selected',selected),*((k,t[k]['nav']) for k in CONTROLS)]}
        pbo={str(count):gate.audit.pbo(daily,count,list(CASES)) for count in (6,8)}
        audit={}
        for idx,(k,(m,a)) in enumerate(CASES.items()):
            near=[o for o,(mode,v) in CASES.items() if m==mode and abs(a-v)==.5]
            dsr={cost:gate.dsr(v,idx,len(CASES)) for cost,v in daily.items()}
            best={t[k][ctrl]['concentration']['best'] for ctrl in (HIGH,OLD) for t in results.values()}-{None}
            for cost,t in results.items():
                t[k]['omitted']={days[i]:runone(cost,k,skip=(i,j))[0] for i,j in spans if days[i] in best}
            passed=all(t[k]['normal']['total']>=t[HIGH]['normal']['total'] and t[k]['normal']['drawdown']<t[HIGH]['normal']['drawdown'] and t[k]['normal']['drawdown']<=t[OLD]['normal']['drawdown'] for t in results.values())
            audit[k]=dict(dsr=dsr,near=near,passed=passed)
            for ctrl in (HIGH,OLD):
                def improves(o,tag='normal'):return all(t[o][tag]['calmar']>t[ctrl][tag]['calmar'] for t in results.values())
                audit[k][ctrl]=gate.decide({cost:t[k][ctrl]['windows'] for cost,t in results.items()},dsr,pbo['8']['pbo'],[improves(o) for o in near],
                    all(t[k]['normal']['calmar']>t[k][ctrl]['matched']['calmar'] for t in results.values()),improves(k,'delay'),improves(k),
                    independent_events={cost:t[k][ctrl]['events'] for cost,t in results.items()},
                    omissions={cost:{day:v['calmar']>t[ctrl]['normal']['calmar'] for day,v in t[k]['omitted'].items()} for cost,t in results.items()},
                    walk_forward=all(v['selected']['calmar']>v[ctrl]['calmar'] for v in walk.values()),original_limits=passed)
        lines=['# Z3.55 至 Z3.57 统一成交回测 '+win+' v0.1.0','','|版本|成本|假设|累计收益|回撤|Calmar|夏普|减仓覆盖|双向不利110%触线|','|---|---|---|---:|---:|---:|---:|---:|---:|']
        for tag in ('normal','close','delay','half','lock5','stuck'):
            for k in NAMES:
                for cost,t in results.items():
                    v=t[k][tag]
                    lines.append(f"|{k}|{cost}|{tag}|{v['total']:.2%}|{v['drawdown']:.2%}|{v['calmar']:.3f}|{v['sharpe']:.3f}|{v['coverage']:.2%}|{v.get('adverse110',{}).get('days','—')}|")
        d.save(out,meta,dict(results=results,audit=audit,walk=walk,picks=picks,pbo=pbo),dict(dates=days,paths=ledger),lines)


if __name__=='__main__':
    if sys.argv[1]=='targets':build()
    else:run(sys.argv[1])

