"""Two-tier Z3 insurance with stateful recovery and paired stress controls."""
from pathlib import Path
import numpy as np
from tools.market import jm8_v11
from tools.data_center.storage import atomic_write
from . import z3_tier_guard as g, z3_insurance as prior, z3_reserve as first
from .backtest_catalog import catalog_lock,read_json

x,z,gate,engine,BASE=g.x,g.z,g.gate,g.engine,g.BASE
RUN=g.ROOT/'z3-increment_20261219'
HALF='Z3.13-x0.5@0.1.0'
FIX=prior.MAIN
CASES={f'Z3.{m}-x{v:g}@0.1.0':(m,v) for m in range(14,18) for v in (.5,1.,1.5)}
MAIN='Z3.17-x1@0.1.0'
SHOCKS={**g.SHOCKS,'severe105':g.SEVERE*1.05,'severe115':g.SEVERE*1.15}


def overlap(current,goal):
    return np.where(current*goal>0,np.sign(goal)*np.minimum(abs(current),abs(goal)),0.)


def replay(book,ctx,table,size,key,lag=1,skip=None,choice=None):
    if key not in CASES:
        return first.replay(book,ctx,table,size,key,lag)
    current,goal=ctx[2:4]
    q=g.stress(goal,g.SEVERE,size,table)
    h=g.stress(current,g.SEVERE,size,table)
    high=np.maximum(q,h)
    rise=first.rms(np.diff(q,prepend=q[0]))
    gross_add=first.rms(q-g.stress(overlap(current,goal),g.SEVERE,size,table))
    ceiling=np.ones(len(q))
    modes=np.zeros(len(q),int)
    requested=q.copy()
    m,v=CASES[key]
    for i in range(len(q)):
        if choice and i in choice:
            m,v=choice[i]
        modes[i]=m
        if skip and skip[0]<=i<skip[1]:
            continue
        if m==14:
            requested[i]+=v*(high[i]-q[i])
            continue
        excess=(v*(q[i]-.85) if m==15 else high[i]-.85+v*(rise[i] if m==16 else gross_add[i]))
        last=1-ceiling[i-1] if i else 0.
        ceiling[i]=1-max(last-.05,min(last+.10,np.clip(excess,0.,.20)))
    # Only the precommitted fraction is queued. At the effective close distinguish
    # the same-side amount already held from the additional notional.
    applied=np.ones_like(goal)
    limits=np.ones_like(goal)
    allowed=goal.copy()
    cuts=[]
    for i,raw in enumerate(goal):
        j=i-lag
        if j>=0:
            applied[i]=limits[j]
            if modes[j] in (16,17) and ceiling[j]<1:
                target=current[i]*limits[j]
                held=overlap(current[i-1]*applied[i-1],target)
                actual=held+ceiling[j]*(target-held)
                assert np.all(abs(actual)+1e-10>=abs(held))
                applied[i]=np.divide(actual,current[i],out=limits[j].copy(),where=abs(current[i])>1e-12)
        if skip and skip[0]<=i<skip[1]:
            continue
        prev=applied[i]
        if requested[i]<=.85 and prev.min()>=1-1e-10 and ceiling[i]==1:
            continue
        keep=overlap(current[i]*prev,raw)
        new=keep+np.clip((.90-requested[i])/.05,0,1)*(raw-keep)
        if g.stress(keep[None,:],g.SEVERE,size,table)[0]>.95:
            new=g.guard(keep[None,:],keep[None,:],'both',.90,size,table)[1][0]
            cuts.append(i)
        restore=np.sign(raw)*np.minimum(np.maximum(abs(new)-abs(keep),0),
                                       (1-prev)*abs(current[i]))*(current[i]*prev*raw>=0)
        amount=abs(restore).sum()
        if amount>.05:
            new-=restore*(1-.05/amount)
        limits[i]=np.divide(new,raw,out=np.ones(7),where=abs(raw)>1e-12)
        if modes[i]==15:
            limits[i]=np.minimum(limits[i],ceiling[i])
        allowed[i]=raw*limits[i]
    assert applied.min()>=-1e-9 and applied.max()<=1+1e-9
    nav,w,turn=g.replay(book,ctx,applied)
    return nav,w,turn,applied,allowed,cuts


def compare(a,b):
    return all(a[k]['days']<=b[k]['days'] and a[k]['episodes']<=b[k]['episodes']
               and a[k]['min_buffer']>=b[k]['min_buffer']-1e-10 and set(a[k]['dates'])<=set(b[k]['dates'])
               for k in ('severe','severe110'))


def run():
    folders=(first.RUN,prior.RUN,g.RUN,z.pool.source.RUN,g.p.RUN)
    hashes={f.name:z.pool.shared.old.verified(f) for f in folders}
    parent=read_json(g.RUN/'protocol.json')
    assert x.Z1.digest(g.TIERS)==parent['data_visibility']['tiers']
    x.Z1.verify_hashes({x.Z1.REPO/k:v for k,v in read_json(g.p.RUN/'protocol.json')['data_visibility']['inputs'].items()})
    protocol=dict(strategy_id='z3-increment',strategy_version='0.1.0',baseline=BASE,controls=[HALF,FIX],variants=CASES,
        capital=x.Z1.SEED,costs=x.Z1.FEES,windows=parent['windows'],parameters=dict(primary=MAIN,limits=[.85,.90,.95],
        support='前轮预查主压延迟拟仓与现仓较大值加预计新增压力，80%上74/66天，85%上59/56天各6段，90%上48/41天。沿用固定5点版的基础保险。额外限制首日10点累计20点每日恢复5点。相邻倍数0.5、1、1.5，四组中心1。',
        sizes=g.SIZES,shocks={k:list(v) for k,v in SHOCKS.items()},uniMMR=1.05,
        model='q拟仓压力，H现仓与拟仓较大值。14只将新增保险压力改成q+x(H-q)。15全腿上限按x(q-85%)超额。16只限新增，预警H+x乘20日q正增量均方根。17同16，改用20日拟仓相对同向保留腿的新增压力均方根，换仓不净额抵消。'),
        execution='纽约共同收盘决策，下一共同收盘执行，联动延迟趋势和保险一天，另测仅保险延迟。16/17预先锁定新增扣减比例，生效日按底层获准目标与前一日实际模拟权重的同向重叠区分存量，额外限制不卖存量，基础保险仍有效。拟仓压力为额外增量限制前。日级权重代理，不模拟数量漂移。',
        scoring='主档10万，双成本正常终值严格高于13半倍，正常与联合延迟严重和110%触线日期子集且天数、连续段和最低缓冲不恶化，另列115%及异规模。以双成本较低Calmar排序，合并五空日内保险段撤销重跑，另减对照路径最佳差异段。60预热后504训练每126重选，平均名义匹配，独立前瞻不足。',
        robustness=dict(standard=gate.ID,complete_search=False,forward=False,blocks=[6,8]),
        data_visibility=dict(hashes=hashes,tiers=x.Z1.digest(g.TIERS),scripts={p.name:x.Z1.digest(p) for p in (Path(__file__),Path(g.__file__),Path(prior.__file__),Path(first.__file__),Path(gate.__file__))}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        table=g.tiers()
        old=read_json(z.pool.source.OLD)
        tail=read_json(z.pool.source.TAIL)['scenario']
        books=read_json(z.pool.source.RUN/'ledger.json')
        frozen=read_json(first.RUN/"ledger.json")
        check=read_json(first.RUN/"results.json")["results"]
        original=read_json(g.RUN/'ledger.json')['paths']
        results,ledger,daily,context={},{},{},{}
        for c,b in books.items():
            dates=b['dates']
            ctx=context[c]=g.reconstruct(b,c,old[c],tail[c],1)
            slow=g.reconstruct(b,c,old[c],tail[c],2)
            base=np.array(original[c][BASE]['nav'])
            ref=np.array(frozen[c][HALF]['nav'])
            results[c],ledger[c],panel={},{},[]
            for k in (BASE,HALF,FIX,*CASES):
                sizes={}
                for size in g.SIZES:
                    sim=replay(b,ctx,table,size,k)
                    nav,w,turn,scale,approved,cuts=sim
                    shocks={n:g.overview(g.stress(w,np.array(v),size,table),dates) for n,v in SHOCKS.items()}
                    pre=g.overview(g.stress(approved[:-1],g.SEVERE,size,table),dates[:-1])
                    sizes[str(size)]=dict(shocks=shocks,pre=pre,relative=float(nav[-1]/base[-1]-1),cut_dates=[dates[i] for i in cuts],
                        restricted=int(sum(np.any(scale<1-1e-10,axis=1))))
                    if size==100000:
                        central=sim
                nav,w,turn,scale,approved,cuts=central
                if k in frozen[c]:
                    np.testing.assert_allclose(nav,frozen[c][k]['nav'],rtol=1e-11)
                    np.testing.assert_allclose(scale,frozen[c][k]['scale'],atol=1e-10)
                if k==BASE:
                    np.testing.assert_allclose(nav,original[c][k]['nav'],rtol=1e-11)
                    np.testing.assert_allclose(scale,original[c][k]['scale'],atol=1e-10)
                gross=abs(w).sum(axis=1)
                stats=z.stats(dates,nav,base)
                a=dict(full=stats,sizes=sizes,vs_half=float(nav[-1]/ref[-1]-1),gross=float(gross.mean()),
                    turnover=float(turn.sum()),fee_sum=float(ctx[-1]*turn.sum()),native=engine.nav_stats(nav[-95:],dates[-95:]))
                delayed=replay(b,slow,table,100000,k,2)
                a['delay']=z.stats(dates,delayed[0],base)
                a['delay_stress']={n:g.overview(g.stress(delayed[1],np.array(v),100000,table),dates) for n,v in SHOCKS.items()}
                isolated=replay(b,ctx,table,100000,k,2)
                a['only']=z.stats(dates,isolated[0],base)
                a['only_stress']={n:g.overview(g.stress(isolated[1],np.array(v),100000,table),dates) for n,v in SHOCKS.items()}
                if k in frozen[c]:
                    np.testing.assert_allclose(a['delay']['ending'],check[c][k]['delay']['ending'],rtol=1e-10)
                    np.testing.assert_allclose(delayed[0],frozen[c][k]['delay_nav'],rtol=1e-11)
                    np.testing.assert_allclose(isolated[0],frozen[c][k]['only_nav'],rtol=1e-11)
                    assert a['delay_stress']==check[c][k]['delay_stress']
                a['delay_sizes']={}
                for size in g.SIZES:
                    d=delayed if size==100000 else replay(b,slow,table,size,k,2)
                    a['delay_sizes'][str(size)]=g.overview(g.stress(d[1],g.SEVERE*1.1,size,table),dates)
                if k in CASES:
                    panel.append(np.diff(nav)/nav[:-1])
                    a['protected']={s:compare(v['shocks'],results[c][HALF]['sizes'][s]['shocks']) for s,v in sizes.items()}
                    ratio=gross.mean()/abs(ctx[2]).sum(axis=1).mean()
                    matched=g.p.dyn.prior.scale(base,abs(ctx[2]).sum(axis=1),ctx[-1],ratio)[0]
                    a['matched']=z.stats(dates,matched,base)
                    a['windows']={f'{n}-{side}':gate.windows(dates[60:],nav[60:],base[60:],n,side=='tail')
                        for n in (126,252) for side in ('head','tail')}
                    active=np.flatnonzero(np.any(scale<1-1e-10,axis=1))
                    events,omissions={},{}
                    delta=np.diff(np.log(nav/base))
                    for segment in np.split(active,np.where(np.diff(active)>6)[0]+1):
                        if not len(segment):
                            continue
                        i,j=int(segment[0]),int(segment[-1])+1
                        events[dates[i]]=float(delta[i-1:j].sum())
                        other=replay(b,ctx,table,100000,k,skip=(i-1,j-1))[0]
                        omissions[dates[i]]=engine.nav_stats(other,dates)['calmar']
                    a.update(events=events,omitted=omissions,concentration=gate.concentration(events))
                results[c][k]=a
                ledger[c][k]=dict(nav=nav.tolist(),delay_nav=delayed[0].tolist(),only_nav=isolated[0].tolist(),
                    delay_pressure=g.stress(delayed[1],g.SEVERE*1.1,100000,table).tolist(),scale=scale.tolist(),pre=g.stress(approved,g.SEVERE,100000,table).tolist(),
                    post=g.stress(w,g.SEVERE,100000,table).tolist())
                print(c,k,round(stats['relative'],5),flush=True)
            for k in CASES:
                a=results[c][k]
                a['paired']={}
                for ctrl in (FIX,HALF):
                    if ctrl==k:
                        continue
                    v,u=ledger[c][k],ledger[c][ctrl]
                    active=np.flatnonzero(np.any(abs(np.array(v['scale'])-u['scale'])>1e-9,axis=1))
                    delta=np.diff(np.log(np.array(v['nav'])/u['nav']))
                    spans={}
                    for seg in np.split(active,np.where(np.diff(active)>6)[0]+1):
                        if len(seg):
                            i,j=int(seg[0]),int(seg[-1])+1
                            spans[dates[i]]=float(delta[i-1:j].sum())
                    assert abs(sum(spans.values())-delta.sum())<1e-7
                    a['paired'][ctrl]=dict(events=spans,relative=float(np.expm1(delta.sum())),
                        without_best=float(np.expm1(delta.sum()-max(spans.values(),default=0))))
            daily[c]=np.column_stack(panel)[60:]
        picks={}
        for i in range(564,len(dates)-1,126):
            def score(k):
                return min(engine.nav_stats(t[k]['nav'][60:i+1],dates[60:i+1])['calmar'] for t in ledger.values())
            picks[i]=max(CASES,key=score)
        walk={}
        for c,b in books.items():
            selected=replay(b,context[c],table,100000,MAIN,choice={i:CASES[k] for i,k in picks.items()})[0]
            walk[c]={k:engine.nav_stats(v[564:],dates[564:]) for k,v in [('selected',selected),(BASE,ledger[c][BASE]['nav']),(HALF,ledger[c][HALF]['nav']),(FIX,ledger[c][FIX]['nav'])]}
        pbo={str(n):gate.audit.pbo(daily,n,list(CASES)) for n in (6,8)}
        def improves(k):
            return all(t[k]['full']['calmar']>t[BASE]['full']['calmar'] for t in results.values())
        audit={}
        for i,(k,(s,r)) in enumerate(CASES.items()):
            neighbors=[o for o,(m,v) in CASES.items() if m==s and abs(v-r)==.5]
            dsr={c:gate.dsr(v,i,len(CASES)) for c,v in daily.items()}
            audit[k]=gate.decide({c:t[k]['windows'] for c,t in results.items()},dsr,pbo['8']['pbo'],[improves(o) for o in neighbors],
                all(t[k]['full']['calmar']>t[k]['matched']['calmar'] for t in results.values()),
                all(t[k]['delay']['calmar']>t[BASE]['full']['calmar'] for t in results.values()),improves(k),
                independent_events={c:t[k]['events'] for c,t in results.items()},
                omissions={c:{d:h>t[BASE]['full']['calmar'] for d,h in t[k]['omitted'].items()} for c,t in results.items()},
                walk_forward=all(v['selected']['calmar']>v[BASE]['calmar'] for v in walk.values()),
                original_limits=all(t[k]['full']['relative']>=0 for t in results.values()))
            def passes(t):
                a=t[k]
                return a['protected']['100000'] and a['vs_half']>0 and compare(a['delay_stress'],t[HALF]['delay_stress'])
            audit[k].update(dsr=dsr,neighbors=neighbors,insurance=all(passes(t) for t in results.values()))
        lines=['# Z3.14 至 Z3.17 新增额度 v0.1.0','','2021-10-06 至 2026-12-10，10万 USDT 分档估值。x 为各机制的强度倍数，主动削减日仅计原95%保险。','',
            '|版本|成本|年化|回撤|Calmar|相对07终值|相对13半倍终值|严重触线日|加强触线日|加强最低缓冲|主动削减日|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for k in (BASE,HALF,FIX,MAIN,*[n for n in CASES if n!=MAIN]):
            for c,t in results.items():
                a=t[k]
                m,b=a['full'],a['sizes']['100000']
                h=b['shocks']
                lines.append(f"|{k}|{c}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['calmar']:.3f}|{m['relative']:+.2%}|{a['vs_half']:+.2%}|{h['severe']['days']}|{h['severe110']['days']}|{h['severe110']['min_buffer']:+.2%}|{len(b['cut_dates'])}|")
        lines+=['','|版本|成本|延迟年化|延迟回撤|延迟加强触线日|延迟加强最低缓冲|正常115%触线日|126胜窗|252胜窗|去最佳事件Calmar|','|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
        for k in (BASE,HALF,FIX,*CASES):
            for c,t in results.items():
                a=t[k]
                d=a['delay']
                h=a['delay_stress']['severe110']
                w=a.get('windows',{})
                wins=[str(w[f'{n}-head']['wins'])+'/'+str(w[f'{n}-head']['count']) if w else '—' for n in (126,252)]
                rem=round(a['omitted'][a['concentration']['best']],3) if w and a['concentration']['best'] else '—'
                lines.append(f"|{k}|{c}|{d['cagr']:.2%}|{d['drawdown']:.2%}|{h['days']}|{h['min_buffer']:+.2%}|{a['sizes']['100000']['shocks']['severe115']['days']}|{wins[0]}|{wins[1]}|{rem}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'ledger.json',ledger)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',protocol_sha256=x.Z1.digest(RUN/'protocol.json'),
            artifacts_sha256={f:x.Z1.digest(RUN/f) for f in ('report.md','ledger.json')},results=results,audit=audit,pbo=pbo,walk=walk,picks=picks))


if __name__=='__main__':
    run()
