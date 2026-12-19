"""Z3.63-65 v0.1.0: test the source of the crypto risk multiplier on Z3.62.1."""
from pathlib import Path
import numpy as np
from . import z3_capacity_calendar as engine,z3_calendar_tape as tape,z3_holiday as h
from .z3_holiday import inp,p,d,s,x,g,z,src,q,BASE,OLD,HIGH,TR,SEED,read_json,catalog_lock,gate
from tools.data_center.storage import atomic_write
ROOT=inp.ROOT
RUN=ROOT/'z3-risk-source-verified_20261219'
PREV=ROOT/'z3-holiday-full_20261219'
CASES={f'Z3.{m}-n{n}@0.1.0':(m,n) for m in (63,64,65) for n in ((21,42,63) if m==65 else (14,21,42))}
CONTROLS=(BASE,OLD,HIGH,TR)
NAMES=(*CONTROLS,*CASES)
WARM=252
TAGS=('normal','delay','small','half','lock5')


def features(goal,ratio,original):
    # Row i has only returns ending by close i, and today's authorized unlevered mix.
    gross=goal.sum(axis=1)
    unit=goal/np.maximum(gross[:,None],1e-12)
    r=ratio[:,:4]-1
    one=(r*unit[:-1]).sum(axis=1)
    market=np.array([1/3,1/3,1/3,0])
    values={k:original.copy() for k in CASES}
    audit=[]
    for i in range(WARM,len(goal)):
        basket=unit[i].copy() if gross[i]>1e-10 else market.copy()
        if not np.any(abs(r[:i-WARM+1,3])>0):
            basket=market*basket[3]+np.r_[basket[:3],0.]
        sample=r[i-WARM:i]
        edge=one[i-WARM:i]
        valid=(gross[i-WARM:i]>1e-10)&(edge!=0.)
        for k,(mode,n) in CASES.items():
            if mode in (63,64):
                series=np.log1p(sample@(market if mode==63 else basket))
                def down(y):return np.sqrt(np.mean(np.minimum(y,0.)**2))
                a,b=down(series),down(series[-n:])
                signal=np.clip(2*(a-b)/max(a+b,1e-12),-1.,1.)
            else:
                # Recent active-day win rate and payoff, with one window of prior observations.
                obs=edge[-n:][valid[-n:]]
                prior=edge[:-n][valid[:-n]]
                if len(prior)==0 or len(obs)==0:
                    signal=0.
                else:
                    pooled=np.r_[obs,prior]
                    weights=np.r_[np.ones(len(obs)),np.full(len(prior),n/len(prior))]
                    weights/=weights.sum()
                    prob=weights[pooled>0].sum()
                    gain=weights@np.maximum(pooled,0.)/max(prob,1e-12)
                    loss=weights@np.maximum(-pooled,0.)/max(1-prob,1e-12)
                    mean=prob*gain-(1-prob)*loss
                    downside=np.sqrt(weights@np.minimum(pooled,0.)**2)
                    signal=np.tanh(mean*np.sqrt(len(obs))/max(downside,1e-10))
                    if n==42:audit.append([i,len(obs),float(prob),float(gain),float(loss),float(mean)])
            values[k][i]=signal
    return values,audit


def build(args,signals,book):
    inputs,fund=args
    b,contexts,scores,ratio=inputs
    goal=src.align.inputs(args,signals)
    ctx=contexts[1]
    values,detail=features(goal,ratio,scores[:,0,0])
    output={k:book[k] for k in CONTROLS}
    for k in CASES:
        changed=scores.copy()
        changed[:,0,0]=values[k]
        params=b,contexts,changed,ratio
        ref,_,now=d.cap.replay(params,d.alias(HIGH))
        _,_,target,semi=d.simulate((params,fund),HIGH)
        hedge=target[:,:4]-ref[1][:,:4]
        target[:,:4]=goal*1.05*now[:,0:1]*(1+ctx[1][:,:4])*ref[3][:,:4]+hedge
        np.testing.assert_allclose(target[:WARM+1],np.array(book[HIGH]['target'])[:WARM+1],rtol=1e-10)
        output[k]=dict(target=target.tolist(),semi=semi.tolist(),mult=now[:,0].tolist())
    return output,detail


def protocol():
    parent=read_json(PREV/'protocol.json')
    ref={q.name:z.pool.shared.old.verified(q) for q in (PREV,src.TARGETS,d.RUN)}
    x.Z1.verify_hashes({x.Z1.REPO/k:v for k,v in read_json(h.cal.prev.RUN/'protocol.json')['data_visibility']['files'].items()})
    x.Z1.verify_hashes({(Path(__file__).parent if k.endswith('.py') else tape.feed.ROOT)/k:v for k,v in parent['data_visibility']['files_extra'].items()})
    files=(Path(__file__),Path(engine.__file__),Path(tape.__file__),Path(d.__file__),Path(d.cap.__file__),
           Path(gate.__file__),inp.PANEL,src.align.SIGNAL,tape.feed.ROOT/'receipts.json',tape.feed.ROOT/'supplement.json',tape.feed.ROOT/'funds.json')
    return dict(strategy_id='z3-risk-source',strategy_version='0.1.0',baseline=HIGH,controls=CONTROLS,variants=CASES,
        capital=SEED,costs=x.Z1.FEES,windows=parent['windows'],scenarios=TAGS,
        parameters=dict(warmup=WARM,transfer='原252日调拨，前252个收益沿用原b60；保留V7、风险限额、独立BTC空头、60%预算幅度及每日5点上限。只换加密预算信号。',events=parent['parameters']['events'],
        support='预查21日敞口均值低于0.25有381/394日，向上穿越各13次。重新开仓32轮。252日单位收益最少60胜57负，42/63日收益转负30/22次。未按收益选切点。',
        rules='63以BTC、ETH、SOL等权组合下行波动取代策略波动。64以当日已知保护后目标归一到一倍，按同一篮子回看历史，空仓及无完整HYPE历史的对应份额回退等权。短窗14/21/42，长窗252。65用既往非零单位持仓方向收益估胜率、盈亏比与期望，按同长度先验收缩，不含预测费用，短窗21/42/63。三族中心21/21/42，同族相邻。'),
        execution='沿用Z3.62.1，纽约共同收盘决策，预算下次共同收盘生效。次日北京08被动挂单，加密分钟只用于成交和风险，V7冻结日级代理。无新增休市交易。压力按各腿同时不利110%。',
        scoring='相对b60双成本同一项目标：年化多20点且逐日回撤最多增1点，或回撤少5点且年化不降，或逐日回撤口径Calmar高20%。稳健性仍按共同Calmar双成本取小，252预热后首尾126/252不重叠，504训练126递推重选，6/8块，合并同账本前9组。冻结事件跨成本重跑撤销，匹配平均名义，延迟一轮，1万规模和压力对照，未过关不升级。',
        robustness=gate.ID,data_visibility=dict(hashes=ref,files={f.name:x.Z1.digest(f) for f in files}))


def economic(v,b):
    return [v['cagr']>=b['cagr']+.20 and v['calendar_dd']<=b['calendar_dd']+.01,
            v['calendar_dd']<=b['calendar_dd']-.05 and v['cagr']>=b['cagr'],
            v['cagr']/v['calendar_dd']>=1.2*b['cagr']/b['calendar_dd']]


def run():
    proto=protocol()
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',proto)
        dates,args=d.prepare()
        source=read_json(src.TARGETS/'ledger.json')['paths']
        signals=read_json(src.align.SIGNAL)
        frozen=read_json(PREV/'results.json')['results']
        prior=read_json(PREV/'ledger.json')['paths']
        family=[*h.CASES,*CASES]
        panel={};targets={};extra={}
        for cost,t in args.items():
            out,details=build(t,signals[cost],source[cost])
            targets[cost]={k:(np.array(v['target']),np.array(v['semi'])) for k,v in out.items()}
            extra[cost]=dict(payoff=details,mult={k:v['mult'] for k,v in out.items() if 'mult' in v})
            panel[cost]=[np.diff(prior[cost][k]['nav'])/prior[cost][k]['nav'][:-1] for k in h.CASES]
        print('signals verified',flush=True)
        _,ds,data=tape.load(dates)
        assert ds==dates
        results={};ledger={}
        def simulate(cost,k,tag='normal',skip=None,choices=None,risk=False):
            plans=targets[cost]
            w,v=plans[k]
            if skip:
                w=w.copy()
                w[skip[0]:skip[1]]=plans[HIGH][0][skip[0]:skip[1]]
            if choices:
                w=w.copy()
                for i,name in choices.items():w[i+1:i+127]=plans[name][0][i+1:i+127]
            return engine.replay(data,dates,w,v,x.Z1.FEES[cost],k,tag='normal' if tag=='small' else tag,
                                 risk=risk,full=False,seed=10000. if tag=='small' else SEED)
        for cost in args:
            t=results[cost]={};l=ledger[cost]={}
            for k in NAMES:
                a=t[k]={};b=l[k]={}
                if k in CONTROLS:
                    for tag in TAGS:a[tag]=frozen[cost][k][tag]
                    b.update({v:prior[cost][k][v] for v in ('nav','gross','calendar')})
                    if k==HIGH:
                        chk=simulate(cost,k)[1]
                        np.testing.assert_allclose(chk['calendar'],b['calendar'],rtol=1e-10)
                    continue
                for tag in TAGS:
                    v,book=simulate(cost,k,tag,risk=tag=='normal')
                    a[tag]=v
                    if tag=='normal':b.update(book)
                    else:b[tag]=book['nav']
                nav=np.array(b['nav'])
                panel[cost].append(np.diff(nav)/nav[:-1])
                base=np.array(l[HIGH]['nav'])
                a['normal']['capture']=z.stats(dates,nav,base)['capture']
                a['screen']=economic(a['normal'],t[HIGH]['normal'])
                a['comparison']=d.compare(l,k,HIGH,dates,x.Z1.FEES[cost])
                a['windows']={f'{n}-{side}':gate.windows(dates[WARM:],nav[WARM:],base[WARM:],n,side=='tail') for n in (126,252) for side in ('head','tail')}
                delta=np.diff(np.log(nav/base))
                values={dates[i]:float(delta[i:j].sum()) for i,j in proto['parameters']['events']}
                a.update(events=values,concentration=gate.concentration(values))
                print(cost,k,round(a['normal']['cagr'],4),round(a['normal']['calendar_dd'],4),a['screen'],flush=True)
        matrix={c:np.column_stack(a)[WARM:] for c,a in panel.items()}
        pbo={str(n):gate.audit.pbo(matrix,n,family) for n in (6,8)}
        pbo['new']=gate.audit.pbo({c:a[:,-len(CASES):] for c,a in matrix.items()},8,list(CASES))
        picks={}
        for i in range(WARM+504,len(dates)-1,126):
            def score(k):return min(p.engine.nav_stats(v[k]['nav'][WARM:i+1],dates[WARM:i+1])['calmar'] for v in ledger.values())
            picks[i]=max(CASES,key=score)
        walk={}
        for cost,l in ledger.items():
            selected=simulate(cost,HIGH,choices=picks)[1]['nav']
            walk[cost]={k:p.engine.nav_stats(v[757:],dates[757:]) for k,v in [('selected',selected),*((k,l[k]['nav']) for k in NAMES)]}
        def beats(k,tag='normal'):return all(t[k][tag]['calmar']>t[HIGH][tag]['calmar'] for t in results.values())
        audit={}
        for k,(mode,n) in CASES.items():
            lengths=[v for m,v in CASES.values() if m==mode]
            near=[o for o,(m,v) in CASES.items() if m==mode and abs(lengths.index(v)-lengths.index(n))==1]
            best={t[k]['concentration']['best'] for t in results.values()}-{None}
            dsr={c:gate.dsr(v,family.index(k),len(family)) for c,v in matrix.items()}
            large=any(all(t[k]['screen'][i] for t in results.values()) for i in range(3))
            for cost,t in results.items():
                t[k]['omit']={dates[i]:simulate(cost,k,skip=(i,j))[0] for i,j in proto['parameters']['events'] if dates[i] in best}
            audit[k]=gate.decide({c:t[k]['windows'] for c,t in results.items()},dsr,pbo['8']['pbo'],[beats(o) for o in near],
                all(t[k]['normal']['calmar']>t[k]['comparison']['matched']['calmar'] for t in results.values()),
                beats(k,'delay'),beats(k),independent_events={c:t[k]['events'] for c,t in results.items()},
                omissions={c:{day:v['calmar']>t[HIGH]['normal']['calmar'] for day,v in t[k]['omit'].items()} for c,t in results.items()},
                walk_forward=all(v['selected']['calmar']>v[HIGH]['calmar'] for v in walk.values()),original_limits=large)
            audit[k].update(dsr=dsr,neighbors=near,large=large)
        lines=['# Z3.63 至 Z3.65 风险来源 v0.1.0','','|版本|成本|情景|年化|逐日回撤|共同回撤|共同Calmar|夏普|平均名义|','|---|---|---|---:|---:|---:|---:|---:|---:|']
        for tag in TAGS:
            for k in NAMES:
                for cost,t in results.items():
                    v=t[k][tag]
                    lines.append(f"|{k}|{cost}|{tag}|{v['cagr']:.2%}|{v['calendar_dd']:.2%}|{v['drawdown']:.2%}|{v['calmar']:.3f}|{v['sharpe']:.3f}|{v['gross']:.2%}|")
        d.save(RUN,proto,dict(results=results,pbo=pbo,audit=audit,picks=picks,walk=walk),dict(dates=dates,paths=ledger,features=extra),lines)


if __name__=='__main__':run()

