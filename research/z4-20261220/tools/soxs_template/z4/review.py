"""Chronological replay and common gates. Does not select a production strategy."""
from study import *
def rates(a):
    y=np.array(a,float)
    return np.diff(y,axis=0)/y[:-1]
def normalize(l,ref,ds,fee):
    # Scale the benchmark to the candidate. Rebalance synthetic gross and charge the trade.
    b=np.array(ref['nav']);g0=np.array(ref['gross'])
    v=stats(ds,l);m=stats(ds,ref)
    def scale(q):
        y,t=g.p.dyn.prior.scale(b,g0,fee,q)
        return audit.engine.nav_stats(y,ds)|dict(scale=q,gross=q*g0.mean(),down=downside(rates(y))*np.sqrt(252))
    out={'gross':scale(v['gross']/m['gross'])}
    for key in ['annual_vol','down','cagr']:
        try:out[key]=scale(brentq(lambda q:scale(q)[key]-v[key],.001,2.0))
        except (ValueError,AssertionError):out[key]=None
    return out
def pbo_run(ds,results):
    oldrows={c:{} for c in COST}
    for folder in HIST:
        z.pool.shared.old.verified(folder)
        for c,t in read_json(folder/'ledger.json')['paths'].items():
            for k,v in t.items():
                if k in FAMILY:oldrows[c][k]=v['nav']
    total={}
    for scope,keys in [('local',TRIALS),('cumulative',list(FAMILY)+TRIALS)]:
        mats={c:rates(np.column_stack([oldrows[c][k] if k in FAMILY else results[c][k]['path']['nav'] for k in keys]))[126:] for c in COST}
        pack(STUDY,'returns-'+scope,mats)
        scores={}
        for w in [6,8]:
            res=audit.audit.pbo(mats,w,keys)
            ties=0
            for row in res['splits']:
                ix=np.concatenate([np.array_split(np.arange(len(ds)-127),w)[j] for j in row['in_blocks']])
                v=np.minimum(*[audit.audit.batch_calmar(m[ix]) for m in mats.values()])
                ties+=int(np.count_nonzero(np.isclose(v,np.nanmax(v),rtol=0,atol=1e-12))>1)
            scores[str(w)]=res|dict(ties=ties)
        dsr={k:{c:audit.dsr(m,keys.index(k),len(keys)) for c,m in mats.items()} for k in TRIALS}
        total[scope]=dict(keys=keys,pbo=scores,dsr=dsr)
    return total
def account(ds,c,book):
    rank={}
    ref=book['A0']['path'];y=np.array(ref['nav'])
    clock=unpack(PANEL,'clock');fac=factors(clock)
    ok=np.isfinite(np.array(clock['soxx'][1:],float))
    idx=ds.index(HYPE)
    blocks=read_json(STUDY/'protocol.json')['parameters']['events']
    for k,b in book.items():
        l=b['path'];a=np.array(l['nav'])
        assert len(a)==len(ds)
        r=rates(a)
        cy=fac[ok];yr=r[ok]
        load,common=beta(yr,cy)
        marginal=load*(cy.T@(yr-yr.mean()))/np.sum((yr-yr.mean())**2)
        diff=np.diff(np.log(a/y))
        events={ds[i]:diff[i:j].sum() for i,j in blocks}
        e=audit.concentration(events)
        windows={f'{w}-{side}':audit.windows(ds[126:],a[126:],y[126:],w,side=='tail') for w in (126,252) for side in ('head','tail')}
        dd=np.minimum(r,0.)
        tests={'crypto':fac[:,0],'semi':fac[:,1],'joint':np.maximum(fac[:,0],fac[:,1]),'inverse':1-np.array(clock['ratio'])[:,4],'vol':-np.linalg.norm(fac,axis=1)}
        tails={}
        for key,q in tests.items():
            eligible=ok if key in ('semi','joint','vol') else np.ones(len(ok),bool)
            ix=(q<=np.quantile(q[eligible],.05))&eligible&(q<0)
            tails[key]=dict(count=int(ix.sum()),mean=r[ix].mean(),worst=r[ix].min(),es=np.mean(np.sort(r[ix])[:max(1,int(ix.sum()*.1))]))
        rank[k]=dict(metrics=b['metrics'],events=events,concentration=e,unassigned=float(diff.sum()-sum(events.values())),windows=windows,
            factor=dict(beta=load,variance_share=marginal,residual_share=1-marginal.sum()),tails=tails,
            pre=sub(ds,l,0,idx),post=sub(ds,l,idx,len(ds)-1),match=normalize(l,ref,ds,COST[c]),
            cycles=[sub(ds,l,i,j) for i,j in blocks],
            execution={name:b['execution'][name] for name in ('all','fee','funding','turn','blocked','risk') if name in b['execution']})
        for tag in ('native','delay','half'):
            if tag in b:rank[k][tag]={u:b[tag][u] for u in ['metrics','execution']}
    return rank
def replay_checks(ds,results,summary):
    _,d0,data=tape.load(ds);assert d0==ds
    blocks=read_json(STUDY/'protocol.json')['parameters']['events']
    picks={}
    for k in ['all']+CENTERS:
        picks[k]={}
        for i in range(630,len(ds)-1,126):
            def value(j):return min(audit.engine.nav_stats(l[j]['path']['nav'][126:i+1],ds[126:i+1])['calmar'] for l in results.values())
            picks[k][i]=max(TRIALS if k=='all' else [k,k+'-lo',k+'-hi'],key=value)
    hold={};withdraw={};resets={}
    for c in COST:
        plans=unpack(STUDY,c+'-plans');hold[c]={};withdraw[c]={};resets[c]={}
        def replay(k,overrides):
            w,v,dly=map(np.array,plans[k])
            for i,j,t in overrides:
                w[i:j]=plans[t][0][i:j];v[i:j]=plans[t][1][i:j]
            return execute(data,ds,(w,v,dly),c)[1]
        ref=results[c]['A0']['path']['nav']
        hold[c]['A0']=audit.engine.nav_stats(ref[631:],ds[631:])
        for key in picks:
            q=replay('A0' if key=='all' else key,[(i+1,min(i+127,len(ds)-1),j) for i,j in picks[key].items()])
            hold[c][key]=audit.engine.nav_stats(q['nav'][631:],ds[631:])|dict(nav=q['nav'])
        for k in CENTERS:
            remove={rank[k]['concentration']['best'] for rank in summary.values()}
            withdraw[c][k]={}
            for i,j in blocks:
                if ds[i] in remove:
                    l=replay(k,[(i,j,'A0')])
                    withdraw[c][k][ds[i]]=stats(ds,l)|dict(nav=l['nav'])
        # Same cash and identical decision clock, no P&L before admission carried in.
        i=ds.index(HYPE)
        a,funding,terms,tick,lot,minimum,idx,groups,origin=data
        shift=terms[i][0]
        sliced=[(t-shift,m-shift,o-shift,e-shift,h) for t,m,o,e,h in terms[i:]]
        days=[[(day,t-shift,m-shift,h,kind) for day,t,m,h,kind in row] for row in groups[i:]]
        short=(a[shift:],funding[shift:],sliced,tick,lot,minimum,idx[idx>=shift]-shift,days,origin+shift*60000)
        for k in ['A0','A7']+HCASES:
            plan=[np.array(u[i:]) for u in plans[k]]
            st,l=execute(short,ds[i:],plan,c)
            resets[c][k]=stats(ds[i:],l)|dict(execution=st,nav=l['nav'])
        print(c,'checks complete',flush=True)
    return dict(picks=picks,walk=hold,omit=withdraw,reset=resets)
def evaluate(summary,family,checks):
    out={}
    pb=family['cumulative']
    for k in CENTERS:
        def better(j):
            return all(l[j]['metrics']['calmar']>l['A0']['metrics']['calmar'] for l in summary.values())
        matched=all(l[k]['metrics']['calmar']>l[k]['match']['gross']['calmar'] for l in summary.values())
        late=all(l[k]['delay']['metrics']['calmar']>l['A0']['delay']['metrics']['calmar'] for l in summary.values())
        walk=all(l[k]['calmar']>l['A0']['calmar'] for l in checks['walk'].values())
        omission={c:{t:r['calmar']>summary[c]['A0']['metrics']['calmar'] for t,r in o[k].items()} for c,o in checks['omit'].items()}
        trial=audit.decide({c:l[k]['windows'] for c,l in summary.items()},pb['dsr'][k],pb['pbo']['8']['pbo'],[better(k+t) for t in ['-lo','-hi']],matched,late,better(k),
          complete=False,independent_events={c:l[k]['events'] for c,l in summary.items()},omissions=omission,walk_forward=walk,forward=None,
          original_limits=all(l[k]['metrics']['ES99']<=l['A0']['metrics']['ES99'] and l[k]['execution']['risk']['days']<=l['A0']['execution']['risk']['days'] for l in summary.values()))
        trial.update(neighbor_rate=sum(better(k+t) for t in ['-lo','-hi'])/2,observed_pbo=audit.gate(pb['pbo']['8']['pbo']<=.20),
            observed_dsr=audit.gate(min(v['adjusted'] for v in pb['dsr'][k].values())>=.95),omit=omission)
        out[k]=trial
    return out
def run():
    ds=unpack(PANEL,'clock')['dates']
    results={c:{k:unpack(STUDY,c+'-'+k) for k in ALL} for c in COST}
    family=pbo_run(ds,results)
    jm.write_frozen(STUDY/'family.json',clean(family))
    summary={c:account(ds,c,t) for c,t in results.items()}
    pack(STUDY,'comparisons',summary)
    print('statistics ready',flush=True)
    checks=replay_checks(ds,results,summary)
    pack(STUDY,'replays',checks)
    verdict=evaluate(summary,family,checks)
    jm.write_frozen(STUDY/'gates.json',clean(verdict))
    print('gates ready',flush=True)
if __name__=='__main__':run()

