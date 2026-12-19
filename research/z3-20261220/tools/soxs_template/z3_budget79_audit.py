"""Paired path audits; all subgroup results are retrospective."""
from .z3_budget79 import *
from . import z3_budget79_size as sz
from .z3_factorial77 import CASES as oldcases
AUD=ROOT/'z3-budget-79-audit_20261220'

def performance(dates,l,k,ref,i,j):
    a=l[k]
    nav=np.array(a['nav'][i:j+1])
    vs=np.array(l[ref]['nav'][i:j+1])
    v=z.stats(dates[i:j+1],nav,vs)
    pos=lambda idx:(date.fromisoformat(dates[idx])-date.fromisoformat(dates[0])).days
    daily=np.array(a['calendar'][pos(i):pos(j)+1])
    np.testing.assert_allclose([daily[0],daily[-1]],nav[[0,-1]],rtol=1e-9)
    costs=np.array([r[1:] for r in a['cost'][pos(i):pos(j)]]).sum(0)
    v.update(calendar_dd=float(max(1-daily/np.maximum.accumulate(daily))),gross=float(np.mean(a['gross'][i:j+1])),start=float(nav[0]),
      funding=float(costs[0]),fees=float(costs[1]),turnover=float(costs[2]),relative=float((nav[-1]/nav[0])/(vs[-1]/vs[0])-1))
    if 'delay' in a:
        v['delay']=p.engine.nav_stats(a['delay'][i:j+1],dates[i:j+1])
    return v
def split(dates,ledger,plans):
    i=dates.index(HYPE);j=len(dates)-1
    out={}
    for c,l in ledger.items():
        out[c]={}
        for name,u,v in [('pre',0,i),('prior318',i-(j-i),i),('post',i,j),('full',0,j)]:
            a=out[c][name]={}
            for h in (True,False):
                info=plans['info'][c][str(int(h))]
                mult=np.array(info['mult'][u:v])
                for level in [-1,*CAPS]:
                    k=idof(h,level);ref=idof(h,0)
                    r=a[k]=performance(dates,l,k,ref,u,v)
                    r.update(budget=float(np.minimum(mult,1+level/100).mean()) if level>=0 else 1.,crypto_share=float(np.mean(np.array(info['shares'])[u:v,0])),
                        high=int((mult>1+1e-9).sum()),hype=int((np.array(plans['plans'][c][k][0])[u:v,3]>1e-9).sum()))
                    start=u if u else 126
                    r['windows']={}
                    for comp in (ref,idof(h,-1),FULL):
                        if comp==k or comp not in l:continue
                        r['windows'][comp]={f'{width}-{side}':gate.windows(dates[start:v+1],np.array(l[k]['nav'][start:v+1]),np.array(l[comp]['nav'][start:v+1]),width,side=='tail') for width in (126,252) for side in ('head','tail')}
    return out

def run():
    AUD.mkdir(exist_ok=True)
    proto=read_json(OUT/'protocol.json')
    proto.update(strategy_id='z3-budget-79-audit')
    proto['data_visibility'].update(source=z.pool.shared.old.verified(OUT),audit=digest(Path(__file__)))
    jm.write_frozen(AUD/'protocol.json',proto)
    inputs=read_json(OUT/'ledger.json');dates=inputs['dates'];l=inputs['paths']
    plans=read_json(OUT/'plans.json')
    start=dates.index(HYPE)
    phase=split(dates,l,plans)
    atomic_write(AUD/'phase.json',canonical(phase))
    print('phases done',flush=True)
    merged={c:{} for c in l}
    for folder in (last.RUN,exits.RUN,qa.RUN,n.RUN,old.RUN,prior.RUN,marg.RUN,f.RUN,OUT):
        for c,book in read_json(folder/'ledger.json')['paths'].items():
            for k,b in book.items():
                if k in FAMILY:merged[c][k]=b['nav']
    matrix={c:np.column_stack([np.diff(t[k])/t[k][:-1] for k in FAMILY])[126:] for c,t in merged.items()}
    pbo={str(i):gate.audit.pbo(matrix,i,list(FAMILY)) for i in (6,8)}
    local=[idof(h,a) for h in [True,False] for a in CAPS]
    mpost={c:m[start-126:,[FAMILY.index(k) for k in local]] for c,m in matrix.items()}
    pbo['post']=gate.audit.pbo(mpost,8,local)
    dsr={k:{c:gate.dsr(m[start-126:],FAMILY.index(k),len(FAMILY)) for c,m in matrix.items()} for k in local}
    print('PBO',len(FAMILY),[v['pbo'] for v in pbo.values()],flush=True)
    _,_,data=tape.load(dates)
    def replay(c,k,swap=None,picks=None):
        w,y=map(np.array,plans['plans'][c][k])
        if picks:
            for i,j in picks.items():w[i+1:i+127]=plans['plans'][c][j][0][i+1:i+127]
        if swap:
            i,j,ctrl=swap
            w[i:j]=plans['plans'][c][ctrl][0][i:j]
        return engine.replay(data,dates,w,y,x.Z1.FEES[c],k)[1]['nav']
    results={};walk={}
    for h in [True,False]:
        ref=idof(h,0);picks={}
        for i in range(630,len(dates)-1,126):
            def score(k):return min(p.engine.nav_stats(t[k]['nav'][126:i+1],dates[126:i+1])['calmar'] for t in l.values())
            picks[i]=max([idof(h,u) for u in MAIN],key=score)
        trial=walk[ref]=dict(picks=picks)
        for c in l:
            path=replay(c,ref,picks=picks)
            trial[c]=p.engine.nav_stats(path[start:],dates[start:])
        for level in [10,20,60]:
            k=idof(h,level)
            a=results[k]={}
            best=set()
            for c,book in l.items():
                v=phase[c]['post']
                nav=np.array(book[k]['nav']);base=np.array(book[ref]['nav'])
                item=a[c]={}
                gross=np.array(book[ref]['gross'][start:])
                mult=v[k]['gross']/v[ref]['gross']
                matched=g.p.dyn.prior.scale(base[start:],gross,x.Z1.FEES[c],mult)[0]
                item['matched']=p.engine.nav_stats(matched,dates[start:])
                diff=np.diff(np.log(nav/base))
                item['events']={dates[max(i,start)]:float(diff[max(i,start):j].sum()) for i,j in proto['parameters']['events'] if j>start}
                item['concentration']=gate.concentration(item['events'])
                best.add(item['concentration']['best'])
                item['omit']={}
            for i,j in proto['parameters']['events']:
                i=max(start,i)
                if j<=start or dates[i] not in best:continue
                for c in l:
                    path=replay(c,k,(i,j,ref))
                    a[c]['omit'][dates[i]]=p.engine.nav_stats(path[start:],dates[start:])
            def better(t,tag=None):
                def val(c,j):
                    y=phase[c]['post'][j]
                    return (y[tag] if tag else y)['calmar']
                return all(val(c,t)>val(c,ref) for c in l)
            a['decision']=gate.decide({c:phase[c]['post'][k]['windows'][ref] for c in l},dsr[k],pbo['8']['pbo'],
                [better(idof(h,b)) for b in proto['parameters']['neighbors'][str(level)]],
                all(phase[c]['post'][k]['calmar']>a[c]['matched']['calmar'] for c in l),better(k,'delay'),better(k),
                independent_events={c:a[c]['events'] for c in l},
                omissions={c:{day:r['calmar']>phase[c]['post'][ref]['calmar'] for day,r in a[c]['omit'].items()} for c in l},
                walk_forward=all(trial[c]['calmar']>phase[c]['post'][ref]['calmar'] for c in l),
                original_limits=all(phase[c]['post'][k]['total']>=phase[c]['post'][ref]['total'] and phase[c]['post'][k]['calendar_dd']<=phase[c]['post'][ref]['calendar_dd'] for c in l))
            print(k,a['decision']['status'],flush=True)
    lines=['# Z3.78 和 Z3.79 真实入篮后同窗对照','','2025-09-05 至 2026-12-10，318 个共同收盘收益。正式含 HYPE 对照 '+FULL+'。相对终值以同篮子零额外预算为基准。','','|成本|篮子|版本|年化|累计|回撤|Calmar|相对终值|','|---|---|---|---|---|---|---|---|']
    for c,series in phase.items():
        for h in [True,False]:
            for v in [-1,*CAPS]:
                k=idof(h,v);r=series['post'][k]
                lines.append(f"|{c}|{4 if h else 3}|{k}|{r['cagr']:.2%}|{r['total']:.2%}|{r['calendar_dd']:.2%}|{r['calmar']:.3f}|{r['relative']:+.2%}|")
    d.save(AUD,proto,dict(audits=results,walk=walk,pbo=pbo,dsr=dsr),dict(phase=phase),lines)
if __name__=='__main__':run()
