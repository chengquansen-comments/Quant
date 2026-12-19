"""Symmetric blocks, walk-forward and removal tests for the precommitted 50% variants."""
from .z3_passive83 import *
from . import z3_size80_audit as prior, z3_passive83 as sim
from .z3_factorial77 import p,d
from datetime import date
from itertools import product

def read_run(k,c,tag='fixed'):
    return read_json(file((c,k,tag)))

def load(dates):
    stats={};paths={}
    for k in (LABEL,*CASES):
        stats[k]={};paths[k]={}
        for c in COST:
            item=read_run(k,c)
            a=stats[k][c]=dict(fixed=item['stats'])
            if k in CENTERS or k==LABEL:
                for tag in CONTEXTS:
                    if tag!='fixed':a[tag]=read_run(k,c,tag)['stats']
            t=paths[k][c]=item['path']
            v=a['fixed']
            y=np.array(t['nav'])
            assert len(y)==len(dates) and y.min()>0 and v['max_error']<1e-6
            np.testing.assert_allclose(np.sum(np.diff(y)/y[:-1])*SIZE,v['pnl'],rtol=1e-9)
            assert abs(sum(q['left'] for q in v['counts'].values())-v['pending'])<1e-5
            v['capture']=z.stats(dates,y,np.array(paths[LABEL][c]['nav']))['capture']
            v['phase']={}
            start=dates.index(HYPE)
            for label,i,j in [('pre',0,start),('hype',start,len(dates)-1),('held',631,len(dates)-1)]:
                q=p.engine.nav_stats(y[i:j+1],dates[i:j+1])
                ix=lambda i:(date.fromisoformat(dates[i])-date.fromisoformat(dates[0])).days
                daily=np.array(t['calendar'][ix(i):ix(j)+1])
                q['calendar_dd']=float(max(1-daily/np.maximum.accumulate(daily)))
                q['pnl']=float(SIZE*sum(np.diff(y[i:j+1])/y[i:j]))
                v['phase'][label]=q
    return stats,paths

def probabilities(paths,dates):
    def matrix(t):return np.diff(t)/t[:-1]
    names=list(CASES)
    m={c:np.column_stack([matrix(paths[k][c]['nav']) for k in names])[126:] for c in COST}
    report={'local'+str(i):gate.audit.pbo(m,i,names) for i in (6,8)}
    history=read_json(SOURCE/'ledger.json')
    assert history['dates']==dates
    names+=prior.FAMILY
    for c in COST:m[c]=np.column_stack([m[c]]+[matrix(history['paths'][k][c]['nav'])[126:] for k in prior.FAMILY])
    report['same_end']=gate.audit.pbo(m,8,names)
    past={c:{} for c in COST}
    for folder in (prior.last.RUN,prior.exits.RUN,prior.qa.RUN,prior.n.RUN,prior.old.RUN,prior.prior.RUN,prior.marg.RUN,f.RUN,prior.prev.OUT):
        z.pool.shared.old.verified(folder)
        for c,book in read_json(folder/'ledger.json')['paths'].items():
            for k,q in book.items():
                if k in prior.EARLIER:past[c][k]=q['nav']
    historical=[k for k in prior.EARLIER if k not in [prior.prev.idof(True,v) for v in prior.CAPS if v>=0]]
    count=dates.index('2026-12-10')-126
    names+=historical
    both={c:np.column_stack([m[c][:count]]+[matrix(past[c][k])[126:] for k in historical]) for c in COST}
    for i in (6,8):report['history'+str(i)]=gate.audit.pbo(both,i,names)
    dsr={k:{c:gate.dsr(both[c],names.index(k),len(names)) for c in COST} for k in CASES}
    return report,dsr,names

def audit():
    proto=read_json(OUT/'protocol.json')
    assert digest(Path(sim.__file__))==proto['data_visibility']['script']
    dates=read_json(SOURCE/'plans.json')['dates']
    stats,paths=load(dates)
    audits={};tasks=[];picks={}
    for k in CENTERS:
        reg=CASES[k][0]
        a=audits[k]={}
        best=set()
        for c in COST:
            nav=np.array(paths[k][c]['nav']);raw=np.array(paths[LABEL][c]['nav'])
            info=a[c]=d.compare({q:paths[q][c] for q in (k,LABEL)},k,LABEL,dates,x.Z1.FEES[c])
            delta=np.diff(np.log(nav/raw))
            info['windows']={f'{h}-{side}':gate.windows(dates[126:],nav[126:],raw[126:],h,side=='tail') for h in (126,252) for side in ('head','tail')}
            info['events']={dates[i]:float(delta[i:j].sum()) for i,j in proto['parameters']['events']}
            info['concentration']=gate.concentration(info['events'])
            best.add(info['concentration']['best'])
            info['omit']={}
        for i,j in proto['parameters']['events']:
            if dates[i] in best:
                tasks.extend((c,k,'fixed',i,j) for c in COST)
        pick=picks[k]={}
        for i in range(630,len(dates)-1,126):
            def score(u):
                return min(p.engine.nav_stats(paths[u][c]['nav'][126:i+1],dates[126:i+1])['calmar'] for c in COST)
            pick[i]=max([LABEL]+[key(reg,v) for v in (25,50,75)],key=score)
        tasks.extend((c,k,'fixed',pick) for c in COST)
    execute(tasks)
    pbo,dsr,names=probabilities(paths,dates)
    print('PBO',len(names),[(k,q['pbo']) for k,q in pbo.items()],flush=True)
    for item in tasks:
        c,k,_,*q=item
        refdata=read_json(file(item))
        if len(q)==1:audits[k][c]['walk']=p.engine.nav_stats(refdata['nav'][631:],dates[631:])
        else:audits[k][c]['omit'][dates[q[0]]]=refdata
    lines=['# Z3.83 被动挂单对照','','正式 '+OFFICIAL+'，原执行 '+LABEL+'。固定7.5万执行，指数年化与现金净盈亏分列。每行独立复算，不能相加。','','|版本|成本|覆盖|整单成交|减仓覆盖|指数年化|自然日回撤|共同Calmar|现金净盈亏U|相对基线U|','|---|---|---|---|---|---|---|---|---|---|']
    for k,t in stats.items():
        for c,v in t.items():
            q=v['fixed'];base0=stats[LABEL][c]['fixed']
            lines.append(f"|{k}|{c}|{q['all']['coverage']:.2%}|{q['complete']:.2%}|{q['exit']['coverage']:.2%}|{q['cagr']:.2%}|{q['calendar_dd']:.2%}|{q['calmar']:.3f}|{q['pnl']:.2f}|{q['pnl']-base0['pnl']:+.2f}|")
    for k,a in audits.items():
        def improves(t,tag='fixed'):return all(stats[t][c][tag]['calmar']>stats[LABEL][c][tag]['calmar'] for c in COST)
        def economic(c):
            q,b=(stats[u][c]['fixed'] for u in (k,LABEL))
            return q['all']['coverage']>b['all']['coverage'] and q['pnl']>=b['pnl'] and q['cagr']>=b['cagr'] and q['calendar_dd']<b['calendar_dd']
        a['decision']=gate.decide({c:a[c]['windows'] for c in COST},dsr[k],pbo['history8']['pbo'],
          [improves(key(CASES[k][0],v)) for v in (25,75)],
          all(stats[k][c]['fixed']['calmar']>a[c]['matched']['calmar'] for c in COST),improves(k,'delay'),improves(k),
          independent_events={c:a[c]['events'] for c in COST},omissions={c:{day:r['calmar']>stats[LABEL][c]['fixed']['calmar'] for day,r in a[c]['omit'].items()} for c in COST},
          walk_forward=all(a[c]['walk']['calmar']>stats[LABEL][c]['fixed']['phase']['held']['calmar'] for c in COST),
          original_limits=all(economic(c) for c in COST))
        print(k,a['decision']['status'],flush=True)
    d.save(OUT,proto,dict(results=stats,audits=audits,pbo=pbo,dsr=dsr,family=names,picks=picks,audit_script=digest(Path(__file__))),dict(dates=dates,paths=paths),lines)
if __name__=='__main__':audit()
