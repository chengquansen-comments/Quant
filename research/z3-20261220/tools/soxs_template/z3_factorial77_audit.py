"""Precommitted comparisons and 4-factor Shapley attribution."""
from .z3_factorial77 import *
from . import z3_factorial77 as f
OUT=ROOT/'z3-factorial-77-audit_20261220'

def phases(dates,paths):
    q=dates.index(HYPE)
    rr=dates.index('2025-08-01')
    out={}
    for title,i,j in [('full',0,len(dates)-1),('pre',0,q),('post',q,len(dates)-1),('price_pre',0,rr),('price_post',rr,len(dates)-1)]:
        a=out[title]={}
        span=dates[i:j+1]
        nav={k:np.array(v['nav'][i:j+1]) for k,v in paths.items()}
        for k,y in nav.items():
            daily=np.array(paths[k]['calendar'])
            assert len(daily)==(date.fromisoformat(dates[-1])-date.fromisoformat(dates[0])).days+1
            def pos(t):return (date.fromisoformat(dates[t])-date.fromisoformat(dates[0])).days
            curve=daily[pos(i):pos(j)+1]
            np.testing.assert_allclose([curve[0],curve[-1]],y[[0,-1]],rtol=1e-9)
            v=a[k]=z.stats(span,y,nav[BASE])
            v.update(calendar_dd=float(max(1-curve/np.maximum.accumulate(curve))),gross=float(np.mean(paths[k]['gross'][i:j+1])))
            warm=126 if i==0 else 0
            wins=[]
            for h in (126,252):
                for tail in (False,True):
                    win=gate.windows(span[warm:],y[warm:],nav[BASE][warm:],h,tail)
                    wins.append((win['wins'],win['count'],sum(w['joint'] for w in win['rows'])))
            v['wins']=wins
            v['log']=float(np.log(y[-1]/y[0]))
    return out

def attribute(a):
    # Exact marginal effects averaged over the 24 possible orders of inclusion.
    def vector(bits):
        k=case(*bits[:3],20 if bits[3] else -1)
        v=a[k]
        return np.array([v['log'],v['calendar_dd'],v['calmar'],*[x/y for x,y,_ in v['wins']]])
    values=[];pairs=[]
    for i in range(4):
        total=np.zeros(7);contrib=[]
        for bits in product(range(2),repeat=4):
            if bits[i]:continue
            y=list(bits);y[i]=1
            delta=vector(y)-vector(bits)
            t=sum(bits)
            total+=delta*factorial(t)*factorial(3-t)/24
            contrib.append(delta.tolist())
        values.append(total.tolist())
        pairs.append(contrib)
    np.testing.assert_allclose(np.sum(values,0),vector([1]*4)-vector([0]*4),atol=1e-9)
    return dict(values=values,pairs=pairs)

def run():
    OUT.mkdir(exist_ok=True)
    with catalog_lock(OUT):
        proto=read_json(RUN/'protocol.json')
        proto.update(strategy_id='z3-factorial-77-audit')
        proto['data_visibility'].update(parent=z.pool.shared.old.verified(RUN),audit=digest(Path(__file__)))
        p.jm8_v11.write_frozen(OUT/'protocol.json',proto)
        l=read_json(RUN/'ledger.json');dates=l['dates'];ledger=l['paths']
        results=read_json(RUN/'results.json')['results']
        phase={c:phases(dates,t) for c,t in ledger.items()}
        shap={c:{k:attribute(a) for k,a in v.items()} for c,v in phase.items()}
        for c,t in phase.items():
            print(c,'shap',np.round(shap[c]['full']['values'],4),flush=True)
            for k in (*CTRL,*CENTERS[1:],marg.ZERO,n.OLD):
                print(c,k,[(round(t[j][k]['cagr'],3),round(t[j][k]['calendar_dd'],4)) for j in ('full','pre','post')],t['full'][k]['wins'],flush=True)
        from tools.data_center.storage import atomic_write
        import json
        atomic_write(OUT/'split.json',json.dumps(dict(phase=phase,shapley=shap),allow_nan=False).encode())
        matrix={}
        merged={c:{} for c in ledger}
        for folder in (last.RUN,exits.RUN,qa.RUN,n.RUN,old.RUN,prior.RUN,marg.RUN,RUN):
            hist=read_json(folder/'ledger.json')['paths']
            for c,t in hist.items():
                for k,q in t.items():
                    if k in FAMILY:merged[c][k]=q['nav']
        for c,t in merged.items():
            matrix[c]=np.column_stack([np.diff(t[k])/t[k][:-1] for k in FAMILY])[126:]
        pbo={str(i):gate.audit.pbo(matrix,i,list(FAMILY)) for i in (6,8)}
        family=[k for k in CASES if k!=BASE]
        pbo['local']=gate.audit.pbo({c:m[:,[FAMILY.index(k) for k in family]] for c,m in matrix.items()},8,family)
        dsr={k:{c:gate.dsr(m,FAMILY.index(k),len(FAMILY)) for c,m in matrix.items()} for k in family}
        print('PBO',len(FAMILY),[(k,v['pbo']) for k,v in pbo.items()],flush=True)
        _,ds,data=tape.load(dates)
        assert ds==dates
        prev=read_json(qa.src.TARGETS/'ledger.json')['paths']
        def simulate(c,k,omit=None,switch=None):
            w=np.array(l['targets'][c][k])
            v=np.asarray(prev[c][BASE]['semi'])*(1.05 if CASES[k][1] else 1)
            if switch:
                for i,t in switch.items():w[i+1:i+127]=l['targets'][c][t][i+1:i+127]
            if omit:
                i,j,ctrl=omit
                w[i:j]=l['targets'][c][ctrl][i:j]
                v[i:j]=np.asarray(prev[c][BASE]['semi'][i:j])*(1.05 if CASES[ctrl][1] else 1)
            return engine.replay(data,dates,w,v,x.Z1.FEES[c],k if CASES[k][2] else BASE)
        audits={};walk={};picks={}
        for k in CENTERS:
            local=LOCAL[k]
            picks[k]={}
            for i in range(630,len(dates)-1,126):
                def score(j):return min(p.engine.nav_stats(l[j]['nav'][126:i+1],dates[126:i+1])['calmar'] for l in ledger.values())
                picks[k][i]=max(local,key=score)
            walk[k]={}
            for c,book in ledger.items():
                chosen=simulate(c,k,switch=picks[k])[1]['nav']
                walk[k][c]={j:p.engine.nav_stats(v[631:],dates[631:]) for j,v in [('selected',chosen),*((j,book[j]['nav']) for j in (*CTRL,k))]}
            audits[k]={}
            for ctrl in CTRL:
                if ctrl==k:continue
                comps={};best=set()
                for c,book in ledger.items():
                    a=comps[c]=d.compare(book,k,ctrl,dates,x.Z1.FEES[c])
                    nav=np.array(book[k]['nav']);base=np.array(book[ctrl]['nav'])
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
                keep=all(t[k]['normal']['cagr']>=t[FULL]['normal']['cagr'] and t[k]['normal']['calendar_dd']<t[FULL]['normal']['calendar_dd'] and all(phase[c][u][k]['calmar']>=phase[c][u][FULL]['calmar'] for u in ('pre','post')) for c,t in results.items())
                decision=gate.decide({c:a['windows'] for c,a in comps.items()},dsr[k],pbo['8']['pbo'],[improves(j) for j in local if j!=k and j!=ctrl],
                    all(t[k]['normal']['calmar']>comps[c]['matched']['calmar'] for c,t in results.items()),improves(k,'delay'),improves(k),
                    independent_events={c:v['events'] for c,v in comps.items()},
                    omissions={c:{day:o['calmar']>results[c][ctrl]['normal']['calmar'] for day,o in v['omit'].items()} for c,v in comps.items()},
                    walk_forward=all(t['selected']['calmar']>t[ctrl]['calmar'] for t in walk[k].values()),original_limits=(k==FULL or keep) and (ctrl!=BASE or large))
                audits[k][ctrl]=dict(comparisons=comps,decision=decision,large=large,keep=keep)
                print(k,ctrl,decision['status'],flush=True)
        lines=['# 组件拆解 · 全窗口审计','','|版本|对照|成本|126首尾|252首尾|等敞口对照Calmar|最大正贡献|前三|有效正段|负贡献|','|---|---|---|---|---|---|---|---|---|---|']
        for k,q in audits.items():
            for ctrl,y in q.items():
                for c,m in y['comparisons'].items():
                    def show(w):return '/'.join(str(m['windows'][f'{w}-{side}']['wins']) for side in ('head','tail'))
                    u=m['concentration']
                    lines.append(f"|{k}|{ctrl}|{c}|{show(126)}|{show(252)}|{m['matched']['calmar']:.3f}|{u['top1']}|{u['top3']}|{u['effective']}|{u['negative_sum']:.3%}|")
        d.save(OUT,proto,dict(audits=audits,pbo=pbo,dsr=dsr,picks=picks,walk=walk),dict(phase=phase,shapley=shap),lines)
if __name__=='__main__':run()
