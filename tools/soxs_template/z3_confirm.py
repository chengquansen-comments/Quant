"""Z3 exit confirmations on the frozen daily order overlay."""
from pathlib import Path
import numpy as np
from tools.data_center.storage import atomic_write
from . import z3_orders as prev,z3_orders_expiry as expiry
from .z3_orders import inp,p,g,s,gate,x,z,STD,TABLE,SEED,SH,read_json,catalog_lock,shock
RUN=inp.ROOT/'z3-confirm_20261219'
OLD='Z3.20-p85@0.1.0'
CONTROLS={STD:(0,1.),OLD:(20,.85),'Z3.21-p85@0.1.0':(21,.85)}
CASES={f'Z3.{m}-p{v}@0.1.0':(m,v/100) for m in range(22,26) for v in (80,85,90)}
NAMES=CONTROLS|CASES
SCENARIOS={'normal':(1.,False,0),'partial':(.5,False,0),'stuck':(0.,False,0),
           'delay':(1.,True,0),'delay_partial':(.5,True,0),'delay_stuck':(0.,True,0),
           'lock3':(1.,False,3),'lock5':(1.,False,5),'delay_lock5':(1.,True,5)}


def exits(red,share,mode,held):
    if mode!=24 or share in (0.,1.) or np.count_nonzero(red)<2:
        return red*share
    budget=abs(red).sum()*share
    # Same total exit notional. Prioritize greatest decrease in stress per dollar.
    trial=held+np.diag(red)
    gain=g.stress(held[None],g.SEVERE,SEED,TABLE)[0]-g.stress(trial,g.SEVERE,SEED,TABLE)
    order=np.argsort(-gain/np.maximum(abs(red),1e-15),kind='stable')
    out=np.zeros(7)
    for j in order:
        n=min(abs(red[j]),max(0.,budget))
        out[j]=np.sign(red[j])*n
        budget-=n
    assert abs(budget)<1e-9
    return out


def simulate(ref,ratio,fee,case,scenario,locked,omit=None,switch=None):
    nav,w=ref
    partial,late,days=SCENARIOS[scenario]
    n=len(w)
    path=nav.copy()
    actual=w.copy()
    peak=w.copy()
    pending=np.zeros(n)
    age=np.zeros(7,int)
    trace=[]
    fractions=np.ones(n)
    for i in range(1,n):
        if switch and i-1 in switch:case=switch[i-1]
        mode,cap=case
        if omit and omit[0]<=i<omit[1]:mode=0
        r=ratio[i-1]
        anchor=nav[i]/nav[i-1]
        before=anchor+(actual[i-1]-w[i-1])@(r-1)
        assert before>0
        held=actual[i-1]*r/before
        goal=w[i-int(late)]
        keep=p.overlap(held,goal)
        add=goal-keep
        red=keep-held
        inc=abs(add).sum()
        cut=abs(red).sum()
        rotate=inc>1e-10 and cut>1e-10
        done=0. if days and locked[days][i] else partial if rotate else 1.
        sold=exits(red,done,mode,held)
        stale=int(np.max(np.where(abs(red)>1e-10,age,0)))
        if mode==23:cap-=min(stale,4)*.025
        style=mode if mode<22 else 20
        safe=prev.fraction(held,add,red,(style,cap))
        initial=f=safe
        active=rotate and safe<1 and mode in (22,25)
        if active:
            # Branch only on confirmed cumulative volume. Never use future fills.
            initial=0. if mode==22 else min(.5,safe)
            f=initial
            for step in (.25,.5,.75,1.):
                if step>done:break
                confirmed=held+step*red
                room=prev.fraction(confirmed,add,red,(20,cap))
                f=max(f,min(room,initial+step,1.))
            assert f<=initial+done+1e-10
            if done==0:assert f==initial
        first=held+initial*add
        new=held+sold+f*add
        peak[i]=first
        if active:
            # Every release follows a reduction. Include all intermediate peaks.
            rows=[first,new]
            k=initial
            for step in (.25,.5,.75,1.):
                if step>done:break
                reduced=held+step*red
                k=max(k,min(prev.fraction(reduced,add,red,(20,cap)),initial+step,1.))
                rows.append(reduced+k*add)
            assert abs(k-f)<1e-10
            trace.append([i,initial,done,f,rows])
        if inc>1e-10:fractions[i]=f
        pending[i]=abs(red-sold).sum()
        age=np.where(abs(red-sold)>1e-10,age+1,0)
        bench=abs(w[i]-w[i-1]*r/anchor).sum()
        change=fee*(abs(new-held).sum()*before-bench*anchor)
        path[i]=path[i-1]*(before-change)
        actual[i]=new
    return path,actual,peak,pending,trace,fractions


def evaluate(sim,dates,base):
    nav,actual,peak,waiting,trace,f=sim
    risks={}
    details=[]
    for k,shock in SH.items():
        usage=g.stress(peak,shock,SEED,TABLE)
        for i,a,d,b,rows in trace:
            usage[i]=g.stress(np.array(rows),shock,SEED,TABLE).max()
            if k=='severe110':details.append([dates[i],a,d,b,float(usage[i])])
        risks[k]=g.overview(usage,dates)
    return dict(full=z.stats(dates,nav,base),peak=risks,close=shock110(actual,dates),
                blocked=int((f<1).sum()),mean_pending=float(waiting.mean()),trace=details)


def shock110(w,dates):
    return g.overview(g.stress(w,SH['severe110'],SEED,TABLE),dates)


def run():
    verified={f.name:z.pool.shared.old.verified(f) for f in (prev.RUN,expiry.RUN,p.RUN)}
    parent=read_json(prev.RUN/'protocol.json')
    x.Z1.verify_hashes({x.Z1.REPO/k:h for k,h in parent['data_visibility']['files'].items()})
    protocol=dict(strategy_id='z3-confirm',strategy_version='0.1.0',baseline=STD,controls=CONTROLS,variants=CASES,
        windows=parent['windows'],capital=SEED,costs=x.Z1.FEES,scenarios=SCENARIOS,
        parameters=dict(shocks=parent['parameters']['shocks'],primary='Z3.22-p85@0.1.0',
        support='标准版80/85/90压力以上主21/10/5天压24/11/6天。旧20卡单110%仅2/2段。沿用三档，25%分批。只有旧新重叠超限才启用条件放行。',
        rules='22首批零，旧仓每确认25%才可放新增25%，且重算分档。23同腿未退每次将20上限降2.5点至多10点。24固定减仓总名义优先单位风险释放高的腿。25先放安全档且至多一半，之后同22。'),
        execution='纽约共同收盘日级目标，底账沿用17标准，延迟全部目标一次共同收盘。22/25日内仅按预先授权的条件批次模拟，假定获准新增可成交。沿用旧未退定义并补标准版新旧重叠严重压力超过85%的每个日期起锁3/5个共同收盘，纯减仓也不成交，窗口取并集。峰值按冲击逐段取最差。短窗原生分钟单仅做触发覆盖检查，不能推断队列。',
        scoring='双成本较低正常Calmar，6/8块，60预热504训练每126重选。各族相邻，平均名义匹配。相隔五空日合并逐段撤销。要求双成本正常、半退、卡单、延迟终值均不低于20，110%卡单天数及缺口严格改善，半退、延迟、锁五天均不恶化。独立前瞻不足。',
        robustness=gate.ID,data_visibility=dict(verified=verified,scripts={q.name:x.Z1.digest(q) for q in (Path(__file__),Path(prev.__file__),Path(expiry.__file__))}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        panel=read_json(inp.PANEL)
        dates=panel['dates'];ratio=np.array(panel['ratio'])
        old=read_json(s.OLD);extension=read_json(s.TAIL)['scenario']
        history=read_json(prev.RUN/'results.json')['results']
        results,ledger,daily,refs,locks={},{},{},{},{}
        for c,b in read_json(s.RUN/'ledger.json').items():
            ctx=g.reconstruct(b,c,old[c],extension[c],1)
            ref=refs[c]=p.replay(b,ctx,TABLE,SEED,STD)[:2]
            base=ref[0];fee=x.Z1.FEES[c]
            raw=prev.runpath(ref,ratio,fee,(0,1.))[2]
            hazard=g.stress(raw,g.SEVERE,SEED,TABLE)>.85
            locked=locks[c]={d:np.convolve(hazard,np.ones(d))[:len(dates)]>0 for d in (3,5)}
            results[c],ledger[c],matrix={},{},[]
            for key,case in NAMES.items():
                a={}
                ledger[c][key]={}
                for tag in SCENARIOS:
                    sim=simulate(ref,ratio,fee,case,tag,locked)
                    a[tag]=evaluate(sim,dates,base)
                    ledger[c][key][tag]=sim[0].tolist()
                    if key in CONTROLS and tag in ('normal','partial','stuck','delay','delay_partial'):
                        check=history[c][key]
                        if tag!='normal':check=check[tag]
                        np.testing.assert_allclose(a[tag]['full']['ending'],check['full']['ending'],rtol=1e-10)
                        assert a[tag]['peak']['severe110']['dates']==check['peak']['severe110']['dates']
                    if tag=='normal':normal=sim
                nav,w,_,_,trace,release=normal
                if key in CASES:
                    matrix.append(np.diff(nav)/nav[:-1])
                    a['windows']={f'{n}-{side}':gate.windows(dates[60:],nav[60:],base[60:],n,side=='tail') for n in (126,252) for side in ('head','tail')}
                    gross=abs(ref[1]).sum(axis=1)
                    matched=g.p.dyn.prior.scale(base,gross,fee,abs(w).sum(axis=1).mean()/gross.mean())[0]
                    a['matched']=z.stats(dates,matched,base)
                    active=np.flatnonzero(release<1)
                    events,omissions={},{}
                    delta=np.diff(np.log(nav/base))
                    for seg in np.split(active,np.where(np.diff(active)>6)[0]+1):
                        if not len(seg):continue
                        i,j=int(seg[0]),int(seg[-1])+1
                        events[dates[i]]=float(delta[i-1:j].sum())
                        other=simulate(ref,ratio,fee,case,'normal',locked,omit=(i,j))[0]
                        omissions[dates[i]]=float(other[-1]/base[-1]-1)
                    a.update(events=events,omitted=omissions,concentration=gate.concentration(events))
                results[c][key]=a
                print(c,key,a['stuck']['peak']['severe110']['days'],flush=True)
            daily[c]=np.column_stack(matrix)[60:]
        picks={}
        for i in range(564,len(dates)-1,126):
            def score(k):return min(p.engine.nav_stats(t[k]['normal'][60:i+1],dates[60:i+1])['calmar'] for t in ledger.values())
            picks[i]=max(CASES,key=score)
        walk={}
        for c,t in ledger.items():
            selected=simulate(refs[c],ratio,x.Z1.FEES[c],CASES[next(iter(CASES))],'normal',locks[c],switch={i+1:CASES[k] for i,k in picks.items()})[0]
            walk[c]={k:p.engine.nav_stats(v[564:],dates[564:]) for k,v in [('selected',selected),*((k,t[k]['normal']) for k in CONTROLS)]}
        pbo={str(n):gate.audit.pbo(daily,n,list(CASES)) for n in (6,8)}
        def improves(k):
            return all(t[k]['normal']['full']['calmar']>t[STD]['normal']['full']['calmar'] for t in results.values())
        audit={}
        for i,(k,(m,r)) in enumerate(CASES.items()):
            neighbors=[o for o,(a,b) in CASES.items() if a==m and abs(abs(r-b)-.05)<1e-6]
            dsr={c:gate.dsr(v,i,len(CASES)) for c,v in daily.items()}
            audit[k]=gate.decide({c:t[k]['windows'] for c,t in results.items()},dsr,pbo['8']['pbo'],[improves(o) for o in neighbors],
                all(t[k]['normal']['full']['calmar']>t[k]['matched']['calmar'] for t in results.values()),
                all(t[k]['delay']['full']['calmar']>t[STD]['delay']['full']['calmar'] for t in results.values()),improves(k),
                walk_forward=all(v['selected']['calmar']>v[STD]['calmar'] for v in walk.values()),
                original_limits=all(t[k]['normal']['full']['ending']>=t[OLD]['normal']['full']['ending'] for t in results.values()))
            def passes(t):
                def risk(tag):
                    a,b=[t[n][tag]['peak']['severe110'] for n in (k,OLD)]
                    if tag=='stuck':return a['days']<b['days'] and a['min_buffer']>b['min_buffer']
                    return a['days']<=b['days'] and a['min_buffer']>=b['min_buffer']-1e-10
                return all(risk(tag) for tag in ('stuck','partial','delay','lock5')) and all(t[k][tag]['full']['ending']>=t[OLD][tag]['full']['ending']*(1-1e-12) for tag in ('normal','partial','stuck','delay'))
            audit[k].update(dsr=dsr,neighbors=neighbors,insurance=all(passes(t) for t in results.values()))
        lines=['# Z3.22 至 Z3.25 成交确认 v0.1.0','','每行均按110%冲击复核同日各阶段。','',
          '|版本|成本|路径|年化|回撤|相对20终值|触线日|最差缓冲|','|---|---|---|---:|---:|---:|---:|---:|']
        for k in NAMES:
            for c,t in results.items():
                for tag in SCENARIOS:
                    a=t[k][tag]
                    h=a['peak']['severe110']
                    v=a['full']
                    lines.append(f"|{k}|{c}|{tag}|{v['cagr']:.2%}|{v['drawdown']:.2%}|{v['ending']/t[OLD][tag]['full']['ending']-1:+.2%}|{h['days']}|{h['min_buffer']:+.2%}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        p.jm8_v11.write_frozen(RUN/'ledger.json',dict(dates=dates,paths=ledger,locks={c:{d:q.tolist() for d,q in v.items()} for c,v in locks.items()}))
        p.jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',protocol_sha256=x.Z1.digest(RUN/'protocol.json'),
            artifacts_sha256={v:x.Z1.digest(RUN/v) for v in ('report.md','ledger.json')},results=results,pbo=pbo,audit=audit,walk=walk,picks=picks))


if __name__=='__main__':
    run()

