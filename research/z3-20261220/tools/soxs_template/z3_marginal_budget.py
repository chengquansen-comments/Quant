"""Frozen daily budget ablation using Z3.62.2. No exchange access."""
from . import z3_no_short_gate as n
from .z3_no_short_gate import (p,g,d,x,z,s,gate,tape,engine,SEED,ROOT,BASE,HIGH,OFF,read_json,catalog_lock,digest,qa,last,exits)
from pathlib import Path
import numpy as np
from . import z3_budget_shocks as old
from datetime import date,timedelta
from . import z3_budget_overlap as prior
RUN=ROOT/'z3-marginal-budget_20261220'
SIX=old.CENTERS[0]
def key(j,v):return f'Z3.{j}-{v}@0.1.0'
CASES={key(j,v):(j,v) for j in range(73,77) for v in (range(0,60,10) if j==73 else [42,63,84])}
CENTERS=[key(73,20),key(73,40),*[key(j,63) for j in (74,75,76)]]
ZERO=key(73,0)
FAMILY=(*CASES,*prior.FAMILY)
assert len(set(FAMILY))==len(FAMILY)==64
CTRL=(BASE,OFF,SIX)
DATES=old.DATES
features=old.features

def regimes(panel):
    h=features(panel)[2]
    # state at decision i formed from returns through close i, used for budget at i+1
    q=np.full(len(h)+1,-1,int)
    for i in range(63,len(q)):
        q[i]=2*int(h[i-63:i].sum()>0)+int(h[i-21:i].sum()>0)
    return q

def diagnostics(source,panel):
    state=np.r_[-1,regimes(panel)[:-2]]
    def count(mask):
        return dict(n=int(mask.sum()),starts=[source['dates'][i] for i in np.flatnonzero(mask&~np.r_[False,mask[:-1]])])
    result=old.diagnostics(source,panel)
    for c,t in source['paths'].items():
        b=np.array(t[HIGH]['mult'][:-1])
        result[c]['tiers']={}
        for v in range(0,60,10):
            mask=b>1+v/100+1e-9
            result[c]['tiers'][v]=dict(on=count(mask),off=count(~mask),states=[count(mask&(state==i)) for i in range(4)])
    return result

def estimate(j,v,panel,labels,active):
    states=regimes(panel)
    past=np.r_[-1,states[:-2]]
    ratio=np.ones(len(states))
    for i in range(63,len(states)):
        # j-th realised interval ends at close j+1. No forward labels.
        a=labels[:i][active[:i]&(past[:i]==states[i])]
        a=a[abs(a)>1e-12]
        if len(a)<2:continue
        gain=a[a>0];loss=-a[a<0]
        if not len(gain) or not len(loss):continue
        win=len(gain)/len(a);odds=gain.mean()/loss.mean()
        shrink=len(a)/(len(a)+v)
        if j==74:edge=a.mean()/np.sqrt(np.mean(a*a))
        elif j==75:edge=win-1/(1+odds)
        else:edge=a.mean()/max(np.sqrt(np.mean(np.minimum(0,a)**2)),1e-12)-1/np.sqrt(len(a))
        ratio[i]=1+shrink*min(0.,np.tanh(edge))
    return ratio

def budget(scores,panel,case,book,sig,shadow):
    j,v=case
    if j in (66,67):return old.budget(scores,panel,case)
    raw,forward=old.budget(scores,panel,(67,5))
    if j==73:return np.minimum(1+v/100,raw),np.minimum(1+v/100,forward)
    ratio=estimate(j,v,panel,shadow,raw[:-1]>1+1e-9)
    cut=len(raw)//2
    alt=shadow.copy();alt[cut:]=.2
    np.testing.assert_array_equal(ratio[:cut+1],estimate(j,v,panel,alt,raw[:-1]>1+1e-9)[:cut+1])
    desired=.6*scores[:,0,0].copy()
    desired=np.minimum(0.,desired)+np.maximum(0.,desired)*ratio
    state=0.;future=[]
    for u in desired:
        state+=np.clip(u-state,-.05,.05)
        future.append(1+state)
    return np.r_[1.,future[:-1]],np.asarray(future)

def targets(args,sig,panel,case,shadow=None):
    b,ctx,scores,ratio=args[0]
    now,future=budget(scores,panel,case,b,sig,shadow)
    data,trend,current,goal,fee=ctx[1]
    mult=np.column_stack((now,np.ones(len(now))))
    ahead=np.column_stack((future,np.ones(len(now))))
    params=(data,(1+trend)*np.repeat(mult,4,axis=1)-1,current*np.repeat(mult,[4,3],axis=1),goal*np.repeat(ahead,[4,3],axis=1),fee)
    cap=d.cap
    ref=cap.p.replay(b,params,cap.c.TABLE,cap.c.SEED,cap.c.STD,1)
    w=ref[1].copy()
    w[:,:4]=qa.src.align.inputs(args,sig)*1.05*now[:,None]*(1+trend[:,:4])*ref[3][:,:4]
    assert np.min(w[:,:4])>=0
    return w,now

def protocol(support):
    meta=n.protocol()
    meta.update(strategy_id='z3-marginal-budget',variants=CASES,controls=CTRL,scenarios=['normal','delay','native'],
      scoring='按双成本较低共同Calmar排名。73固定20及40和74至76各63中心，73上限0为归因端点，邻档不替换。双成本年化不低于无空头版、高预算突跌均损收窄、126和252两端胜率均达60%，另保留Z2大增量及全部标准。首126排除后504扩展训练126测试，切换空出一日，连续重放。64组6和8块PBO及15组诊断，DSR，平均名义，延迟一日，冻结事件撤销。无独立前瞻。')
    meta['parameters']=dict(candidate=CENTERS,events=meta['parameters']['events'],shared_family=FAMILY,support=support,
      rules='73按原无空头已递推的正增量截顶0、10、20、30、40、50点，60点沿用原无空头，不重置预算状态。相邻上限成对重放。篮子为可用币等权对数收益，按预算决定时点21及63期正负分四类，未满单列。边际胜率为额外预算生效区间内相对对数收益正值占非零比，盈亏比为均赢除均亏绝对值，全路径含滞后残余，单列连续段、分年、HYPE、最大事件剔除。74到76只观察截至当日已结算的60对0影子对数收益差，以同状态、原预算高于1的非零记录为样本，有盈有亏才启用，依次按均值除均方根、胜率减盈亏平衡胜率、均值除下行均方根减1/根号样本数估计优势。目标正增量乘1+n/(n+v)*min(0,tanh(优势))，v为42/63/84；保留5点日步长，下一共同收盘执行。',
      shocks='原51预算>=1.3且当期可用币等权平均对数收益最差5%，仅事后分层。1.2/1.4敏感性。相距不超过5个收益合并，事件仅加总命中日；原四日另列。统计同期最好5%，分HYPE和非HYPE。')
    meta['data_visibility'].update(previous=z.pool.shared.old.verified(prior.RUN),prior=z.pool.shared.old.verified(old.RUN),prior_code=digest(Path(old.__file__)),parent=z.pool.shared.old.verified(n.RUN),script=digest(Path(__file__)),panel=digest(d.inp.PANEL))
    return meta

def run():
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        source=read_json(qa.src.TARGETS/'ledger.json')
        panel=read_json(d.inp.PANEL)
        proto=protocol(diagnostics(source,panel))
        lock=RUN/'protocol.json'
        if not lock.exists():p.jm8_v11.write_frozen(lock,proto)
        else:
            import json
            assert read_json(lock)==json.loads(json.dumps(proto))
        dates,args=d.prepare()
        assert dates==source['dates']==panel['dates']
        sig=read_json(qa.src.align.SIGNAL)
        parent=read_json(n.RUN/'ledger.json')
        previous_run=read_json(old.RUN/'ledger.json')
        original=read_json(old.RUN/'results.json')['results']
        for c in original:parent['paths'][c].update(previous_run['paths'][c])
        plans={};budgets={}
        _,ds,data=tape.load(dates)
        assert dates==ds
        history=read_json(prior.RUN/'ledger.json')['paths']
        for c,t in source['paths'].items():
            semi=np.array(t[HIGH]['semi'])
            w,now=targets(args[c],sig[c],panel,(67,5))
            np.testing.assert_allclose(now,t[HIGH]['mult'],atol=1e-11,rtol=0)
            np.testing.assert_allclose(w,parent['targets'][c],atol=1e-11,rtol=0)
            plans[c]={OFF:(np.array(parent['targets'][c]),semi),BASE:(np.array(t[BASE]['target']),np.array(t[BASE]['semi']))}
            budgets[c]={OFF:now.tolist()}
            w,m=targets(args[c],sig[c],panel,(66,21))
            np.testing.assert_allclose(w,previous_run['targets'][c][SIX],atol=1e-11,rtol=0)
            plans[c][SIX]=w,semi
            budgets[c][SIX]=m.tolist()
            shadow=None
            for k,case in CASES.items():
                w,m=targets(args[c],sig[c],panel,case,shadow)
                if k==ZERO:
                    _,zero=engine.replay(data,dates,w,semi,x.Z1.FEES[c],k)
                    shadow=np.diff(np.log(np.array(parent['paths'][c][OFF]['nav'])/zero['nav']))
                plans[c][k]=w,semi
                budgets[c][k]=m.tolist()
            print(c,'plans verified',flush=True)
        sl,nd,minutes=engine.calendar('native',source)
        results={};ledger={};matrix={}
        def simulate(c,k,tag='normal',omit=None,switch=None):
            w,v=plans[c][k]
            if switch:
                w=w.copy()
                for i,t in switch.items():w[i+1:i+127]=plans[c][t][0][i+1:i+127]
            if omit:
                i,j,ctrl=omit
                w=w.copy();v=v.copy()
                w[i:j]=plans[c][ctrl][0][i:j];v[i:j]=plans[c][ctrl][1][i:j]
            native=tag=='native'
            return engine.replay(minutes if native else data,nd if native else dates,w[sl] if native else w,None if native else v,x.Z1.FEES[c],k,tag='delay' if tag=='delay' else 'normal',full=tag=='normal')
        raw=read_json(last.RUN/'ledger.json')['paths']
        previous=read_json(exits.RUN/'ledger.json')['paths']
        archive=read_json(qa.RUN/'ledger.json')['paths']
        for c in plans:
            l=ledger[c]={k:parent['paths'][c][k] for k in CTRL}
            t=results[c]={k:original[c][k] for k in CTRL}
            for k in (*CTRL,*CENTERS,*[v for v in CASES if v not in CENTERS]):
                if k in CASES:t[k]={};l[k]={}
                for tag in (['normal'] if k in CTRL else ['normal','delay','native'] if k in (*CENTERS,ZERO) else ['normal']):
                    v,b=simulate(c,k,tag)
                    if k in CTRL:
                        np.testing.assert_allclose(b['nav'],l[k]['nav'],rtol=1e-10)
                        continue
                    if tag=='normal':
                        l[k].update({name:b[name] for name in ('nav','gross','calendar')})
                        v['capture']=z.stats(dates,np.array(b['nav']),np.array(l[BASE]['nav']))['capture']
                        v['fees']=float(-sum(row[10] for row in b['ledger']))
                        v['funding']=float(sum(row[9] for row in b['ledger']))
                        v['turn']=float(sum(row[11]/row[2] for row in b['ledger']))
                    else:l[k][tag]=b['nav']
                    t[k][tag]=v
                print(c,k,round(t[k]['normal']['cagr'],4),round(t[k]['normal']['calendar_dd'],4),flush=True)
            merged=raw[c]|previous[c]|archive[c]|parent['paths'][c]|history[c]|l
            matrix[c]=np.column_stack([np.diff(merged[k]['nav'])/merged[k]['nav'][:-1] for k in FAMILY])[126:]
        finish(proto,dates,ledger,results,matrix,simulate,budgets,plans,panel)

def shocks(l,bud,panel,dates):
    _,valid,h=features(panel)
    out={}
    ret={k:np.diff(v['nav'])/v['nav'][:-1] for k,v in l.items()}
    for cutoff in (1.2,1.3,1.4):
        high=np.array(bud[OFF][:-1])>=cutoff
        for direction in (-1,1):
            ids=np.flatnonzero(high&(direction*h>=np.quantile(direction*h,.95)))
            groups=np.split(ids,np.where(np.diff(ids)>5)[0]+1)
            info={}
            for k,v in ret.items():
                delta=np.log1p(v)-np.log1p(ret[OFF])
                gains=[float(delta[u].sum()) for u in groups if len(u)]
                info[k]=dict(mean=float(v[ids].mean()),worst=float(min(v[ids])),groups=gains,wins=sum(g>0 for g in gains),
                    without_best=sum(gains)-max(gains),split=[float(v[u].mean()) if len(u) else None for u in (ids[~valid[ids]],ids[valid[ids]])])
            out[f'{cutoff}/{direction}']=dict(days=[dates[j+1] for j in ids],stats=info)
    out['known']={day:{k:float(r[dates.index(day)-1]) for k,r in ret.items()} for day in DATES}
    return out

def finish(proto,dates,ledger,results,matrix,simulate,budgets,plans,panel):
    pbo={str(i):gate.audit.pbo(matrix,i,list(FAMILY)) for i in (6,8)}
    pbo['local']=gate.audit.pbo({c:m[:,:15] for c,m in matrix.items()},8,list(CASES))
    dsr={k:{c:gate.dsr(m,FAMILY.index(k),len(FAMILY)) for c,m in matrix.items()} for k in CASES}
    shocks_by={c:shocks(l,budgets[c],panel,dates) for c,l in ledger.items()}
    print('PBO',[(k,v['pbo']) for k,v in pbo.items()],flush=True)
    audits={};walk={};picks={}
    for k in CENTERS:
        local=[j for j in CASES if CASES[j][0]==CASES[k][0] and (CASES[k][0]!=73 or abs(CASES[j][1]-CASES[k][1])<=10)]
        picks[k]={}
        for i in range(630,len(dates)-1,126):
            def score(j):return min(p.engine.nav_stats(l[j]['nav'][126:i+1],dates[126:i+1])['calmar'] for l in ledger.values())
            picks[k][i]=max(local,key=score)
        walk[k]={}
        for c,l in ledger.items():
            chosen=simulate(c,k,switch=picks[k])[1]['nav']
            walk[k][c]={j:p.engine.nav_stats(v[631:],dates[631:]) for j,v in [('selected',chosen),*((j,l[j]['nav']) for j in (*CTRL,k))]}
        audits[k]={}
        for ctrl in CTRL:
            comps={};best=set()
            for c,l in ledger.items():
                a=comps[c]=d.compare(l,k,ctrl,dates,x.Z1.FEES[c])
                nav=np.array(l[k]['nav']);base=np.array(l[ctrl]['nav'])
                a['windows']={f'{width}-{side}':gate.windows(dates[126:],nav[126:],base[126:],width,side=='tail') for width in (126,252) for side in ('head','tail')}
                delta=np.diff(np.log(nav/base))
                a['events']={dates[i]:float(delta[i:j].sum()) for i,j in proto['parameters']['events']}
                a['concentration']=gate.concentration(a['events'])
                best.add(a['concentration']['best'])
                a['screen']=last.economic(results[c][k]['normal'],results[c][ctrl]['normal'])
            for c in ledger:
                comps[c]['omit']={dates[i]:simulate(c,k,omit=(i,j,ctrl))[0] for i,j in proto['parameters']['events'] if dates[i] in best}
            def improves(j,tag='normal'):return all(t[j][tag]['calmar']>t[ctrl][tag]['calmar'] for t in results.values())
            large=any(all(a['screen'][j] for a in comps.values()) for j in range(3))
            keep=all(t[k]['normal']['cagr']>=t[OFF]['normal']['cagr'] and shocks_by[c]['1.3/-1']['stats'][k]['mean']>shocks_by[c]['1.3/-1']['stats'][OFF]['mean'] for c,t in results.items())
            decision=gate.decide({c:a['windows'] for c,a in comps.items()},dsr[k],pbo['8']['pbo'],[improves(j) for j in local if j!=k],
                all(t[k]['normal']['calmar']>comps[c]['matched']['calmar'] for c,t in results.items()),improves(k,'delay'),improves(k),
                independent_events={c:v['events'] for c,v in comps.items()},
                omissions={c:{day:o['calmar']>results[c][ctrl]['normal']['calmar'] for day,o in v['omit'].items()} for c,v in comps.items()},
                walk_forward=all(t['selected']['calmar']>t[ctrl]['calmar'] for t in walk[k].values()),original_limits=keep and (ctrl!=BASE or large))
            audits[k][ctrl]=dict(comparisons=comps,decision=decision,large=large,keep=keep)
            print(k,ctrl,decision,flush=True)
    lines=['# 边际收益与风险预算 · Z3.73 至 Z3.76','','2021-10-06 至 2026-12-10，Z3.62.2。完整版本和失败邻档均保留。主压成本10及30基点。V7长历史采用日收益代理。共同收盘Calmar和逐日最大回撤分列。','','|版本|成本|情景|年化|逐日回撤|共同Calmar|夏普|累计收益|','|---|---|---|---:|---:|---:|---:|---:|']
    for tag in ('normal','delay','native'):
        for k in (*CTRL,*CASES):
            for c,t in results.items():
                if tag not in t[k]:continue
                v=t[k][tag]
                lines.append(f"|{k}|{c}|{tag}|{v['cagr']:.2%}|{v['calendar_dd']:.2%}|{v['calmar']:.3f}|{v['sharpe']:.3f}|{v['total']:.2%}|")
    d.save(RUN,proto,dict(results=results,audits=audits,pbo=pbo,dsr=dsr,picks=picks,walk=walk,shocks=shocks_by),
        dict(dates=dates,paths=ledger,budgets=budgets,targets={c:{k:v[0].tolist() for k,v in t.items()} for c,t in plans.items()}),lines)
if __name__=='__main__':run()
