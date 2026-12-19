"""Two-tier Z3 insurance with stateful recovery and paired stress controls."""
from pathlib import Path
import numpy as np
from tools.market import jm8_v11
from tools.data_center.storage import atomic_write
from . import z3_tier_guard as g, z3_insurance as prior, z3_recovery as first
from .backtest_catalog import catalog_lock,read_json

x,z,gate,engine,BASE=g.x,g.z,g.gate,g.engine,g.BASE
RUN=g.ROOT/'z3-recovery-budget_20261219'
ADD='Z3.09-add-85@0.2.1'
MAIN='Z3.09-budget10@0.4.1'
FIX=prior.MAIN
NOW='Z3.09-immediate@0.4.0'
CASES={NOW:(0,None),**{k:v for k,v in prior.CASES.items() if v[0]==0},
       **{f'Z3.09-budget{n}@0.4.0':(0,-n/100) for n in (25,50,75)}}
CASES.update({f'Z3.09-budget{n}@0.4.1':(0,-n/100) for n in (5,10,15)})
SHOCKS={**g.SHOCKS,'severe105':g.SEVERE*1.05,'severe115':g.SEVERE*1.15}


def limits(ctx,table,size,shift,step,lag=1,skip=None,choice=None):
    current,goal=ctx[2:4]
    requested=g.stress(goal,g.SEVERE,size,table)
    scale=np.ones_like(goal)
    allowed=goal.copy()
    cuts=[]
    for i,raw in enumerate(goal):
        if choice and i in choice:
            shift,step=choice[i]
        if skip and skip[0]<=i<skip[1]:
            continue
        prior=scale[i-lag] if i>=lag else np.ones(7)
        if requested[i]<=.85+shift and min(prior)>=1-1e-10:
            continue
        held=current[i]*prior
        keep=np.where(held*raw>0,np.sign(raw)*np.minimum(abs(held),abs(raw)),0.)
        fraction=np.clip((.90+shift-requested[i])/.05,0.,1.)
        new=keep+fraction*(raw-keep)
        if g.stress(keep[None,:],g.SEVERE,size,table)[0]>.95+shift:
            _,reduced=g.guard(held[None,:],keep[None,:],'both',.90+shift,size,table)
            new=reduced[0]
            cuts.append(i)
        # Rate-limit only the previously withheld notional, never a fresh ordinary order.
        restore=np.sign(raw)*np.minimum(np.maximum(abs(new)-abs(keep),0),
                                        (1-prior)*abs(current[i]))*(held*raw>=0)
        amount=abs(restore).sum()
        if amount>1e-12 and step is not None:
            if step>0:
                new-=restore*max(0.,1-step/amount)
            else:
                # Keep fresh orders intact. Allocate a share of unused pressure budget to withheld legs.
                fresh=new-restore
                usage=g.stress(fresh[None,:],g.SEVERE,size,table)[0]
                cap=usage+(-step)*max(0.,.85-usage)
                lo,hi=0.,min(1.,.10/amount)
                for _ in range(32):
                    mid=(lo+hi)/2
                    if g.stress((fresh+mid*restore)[None,:],g.SEVERE,size,table)[0]<=cap:
                        lo=mid
                    else:
                        hi=mid
                new=fresh+lo*restore
        allowed[i]=new
        scale[i]=np.divide(new,raw,out=np.ones(7),where=abs(raw)>1e-12)
    assert scale.min()>=-1e-9 and scale.max()<=1+1e-9
    return np.vstack((np.ones((lag,7)),scale[:-lag])),allowed,cuts


def replay(book,ctx,table,size,key,lag=1,skip=None,choice=None):
    if key==BASE:
        scale,approved,cuts=np.ones_like(ctx[2]),ctx[3],[]
    elif key==ADD:
        ratio,approved=g.stateful(ctx[2],ctx[3],'add',.85,size,table,lag)
        scale=np.vstack((np.ones((lag,7)),ratio[:-lag]))
        cuts=[]
    else:
        scale,approved,cuts=limits(ctx,table,size,*CASES[key],lag,skip,choice)
    nav,w,turn=g.replay(book,ctx,scale)
    return nav,w,turn,scale,approved,cuts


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
    protocol=dict(strategy_id='z3-recovery-budget',strategy_version='0.4.1',baseline=BASE,controls=[ADD],variants=CASES,
        capital=x.Z1.SEED,costs=x.Z1.FEES,windows=parent['windows'],parameters=dict(primary=MAIN,limits=[.85,.90,.95],
        support='85%以上主压26/18日各4段，95%以上8/3日仅2/1段。固定2.5/5/10点，立即不限速，动态25/50/75%剩余压力且每天最多10点名义，首轮动态50与固定10仅1/2日不同。追加动态5/10/15%，主比较固定5和动态10，事后补充探索。邻档按同族相邻，立即无同族。', 
        sizes=g.SIZES,shocks={k:list(v) for k,v in SHOCKS.items()},uniMMR=1.05),
        execution='纽约共同日收盘合并已知目标，下一共同收盘执行。拟仓严重压力85至90点线性降低新增放行比例，90点起拒绝新增；同向保留存量超过95点才同比压至90点。恢复只限制此前扣留名义。负步长为动态比例。先扣除可恢复部分，按余仓含新增冲击压力到85%的剩余额度乘比例，用分档求解恢复量。延迟测试保险再晚一日，对照也同样处理。',
        scoring='主档10万。严重和加强冲击实施后触线日期须为85版子集，天数、连续段数、最差缺口均不恶化，同时双成本终值提高。双成本较低Calmar排序，附相对固定5及85版按放行比例差异合段剔除贡献，平分取协议声明顺序。合并相隔五空日内保险段并重新递推撤销。60日预热后504训练，每126重选。全窗平均名义匹配，独立前瞻不足。',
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
        original=read_json(g.RUN/'ledger.json')['paths']
        results,ledger,daily,context={},{},{},{}
        for c,b in books.items():
            dates=b['dates']
            ctx=context[c]=g.reconstruct(b,c,old[c],tail[c],1)
            slow=g.reconstruct(b,c,old[c],tail[c],2)
            base=np.array(original[c][BASE]['nav'])
            ref=np.array(original[c][ADD]['nav'])
            results[c],ledger[c],panel={},{},[]
            for k in (BASE,ADD,*CASES):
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
                if k in (BASE,ADD):
                    np.testing.assert_allclose(nav,original[c][k]['nav'],rtol=1e-11)
                    np.testing.assert_allclose(scale,original[c][k]['scale'],atol=1e-10)
                gross=abs(w).sum(axis=1)
                stats=z.stats(dates,nav,base)
                a=dict(full=stats,sizes=sizes,vs_add=float(nav[-1]/ref[-1]-1),gross=float(gross.mean()),
                    turnover=float(turn.sum()),fee_sum=float(ctx[-1]*turn.sum()),native=engine.nav_stats(nav[-95:],dates[-95:]))
                delayed=replay(b,slow,table,100000,k,2)
                a['delay']=z.stats(dates,delayed[0],base)
                a['delay_stress']={n:g.overview(g.stress(delayed[1],np.array(v),100000,table),dates) for n,v in SHOCKS.items()}
                if k in CASES:
                    panel.append(np.diff(nav)/nav[:-1])
                    a['protected']={s:compare(v['shocks'],results[c][ADD]['sizes'][s]['shocks']) for s,v in sizes.items()}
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
                ledger[c][k]=dict(nav=nav.tolist(),scale=scale.tolist(),pre=g.stress(approved,g.SEVERE,100000,table).tolist(),
                    post=g.stress(w,g.SEVERE,100000,table).tolist())
                print(c,k,round(stats['relative'],5),flush=True)
            for k in CASES:
                a=results[c][k]
                a['paired']={}
                for ctrl in (FIX,ADD,NOW):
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
            walk[c]={k:engine.nav_stats(v[564:],dates[564:]) for k,v in [('selected',selected),(BASE,ledger[c][BASE]['nav']),(ADD,ledger[c][ADD]['nav'])]}
        pbo={str(n):gate.audit.pbo(daily,n,list(CASES)) for n in (6,8)}
        def improves(k):
            return all(t[k]['full']['calmar']>t[BASE]['full']['calmar'] for t in results.values())
        audit={}
        for i,(k,(s,r)) in enumerate(CASES.items()):
            val=CASES[k][1]
            family=sorted(v for _,v in CASES.values() if v and val and v*val>0)
            neighbors=[o for o,(_,v) in CASES.items() if v in family and abs(family.index(v)-family.index(val))==1]
            dsr={c:gate.dsr(v,i,len(CASES)) for c,v in daily.items()}
            audit[k]=gate.decide({c:t[k]['windows'] for c,t in results.items()},dsr,pbo['8']['pbo'],[improves(o) for o in neighbors],
                all(t[k]['full']['calmar']>t[k]['matched']['calmar'] for t in results.values()),
                all(t[k]['delay']['calmar']>t[BASE]['full']['calmar'] for t in results.values()),improves(k),
                independent_events={c:t[k]['events'] for c,t in results.items()},
                omissions={c:{d:h>t[BASE]['full']['calmar'] for d,h in t[k]['omitted'].items()} for c,t in results.items()},
                walk_forward=all(v['selected']['calmar']>v[BASE]['calmar'] for v in walk.values()),
                original_limits=all(t[k]['full']['relative']>=0 for t in results.values()))
            audit[k].update(dsr=dsr,neighbors=neighbors,insurance=all(t[k]['protected']['100000'] and t[k]['vs_add']>0 for t in results.values()))
        lines=['# Z3.09 两级保险恢复机制 v0.4.1','','2021-10-06 至 2026-12-10，10万 USDT 分档估值。r 为每日恢复百分点，budget 为剩余压力额度使用百分比，immediate 为立即恢复。','',
            '|版本|成本|年化|回撤|Calmar|相对07终值|相对85版终值|严重触线日|加强触线日|加强最低缓冲|主动削减日|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for k in (BASE,ADD,MAIN,*[n for n in CASES if n!=MAIN]):
            for c,t in results.items():
                a=t[k]
                m,b=a['full'],a['sizes']['100000']
                h=b['shocks']
                lines.append(f"|{k}|{c}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['calmar']:.3f}|{m['relative']:+.2%}|{a['vs_add']:+.2%}|{h['severe']['days']}|{h['severe110']['days']}|{h['severe110']['min_buffer']:+.2%}|{len(b['cut_dates'])}|")
        lines+=['','|版本|成本|延迟年化|延迟回撤|延迟加强触线日|延迟加强最低缓冲|正常115%触线日|126胜窗|252胜窗|去最佳事件Calmar|','|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
        for k in (BASE,ADD,*CASES):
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
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.4.1',protocol_sha256=x.Z1.digest(RUN/'protocol.json'),
            artifacts_sha256={f:x.Z1.digest(RUN/f) for f in ('report.md','ledger.json')},results=results,audit=audit,pbo=pbo,walk=walk,picks=picks))


if __name__=='__main__':
    run()
