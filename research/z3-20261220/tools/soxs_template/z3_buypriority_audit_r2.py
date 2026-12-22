"""Window, episode, exposure and search-family checks."""
from .z3_buypriority import *
from . import z3_buypriority as study,z3_stability99_audit as earlier,z3_passive83_audit as oldaudit
from .z3_factorial77 import d
def get(k,c,tag='fixed'):return read_json(path((k,c,tag)))
def probs(t,dates):
    r=last
    joint=read_json(r.old.OUT/'ledger.json')['paths']|read_json(r.r85.OUT/'ledger.json')['paths']|read_json(r.before.OUT/'ledger.json')['paths']|read_json(r.first.OUT/'ledger.json')['paths']|read_json(r.OUT/'ledger.json')['paths']
    mkt=read_json(r.market94.RUN/'ledger.json')['paths']
    prevset=r.first.CASES|r.old.CASES|r.r85.CASES|r.before.CASES|r.market94.SL|r.CASES|CASES
    joint.update({k:{c:mkt[c][k] for c in COST} for k in r.market94.SL})
    joint.update({k:{c:{'nav':t[k][c]['nav'][:-2]} for c in COST} for k in CASES})
    past=read_json(prev.OUT/'ledger.json')['paths']
    joint.update({k:{c:{'nav':past[k][c]['nav'][:-1]} for c in COST} for k in prev.CASES})
    prevset.update(prev.CASES)
    past=read_json(second.OUT/'ledger.json')['paths']
    joint.update({k:{c:{'nav':past[k][c]['nav'][:-1]} for c in COST} for k in second.CASES})
    prevset.update(second.CASES)
    first=read_json(first_round.OUT/'ledger.json')['paths']
    joint.update({k:{c:{'nav':first[k][c]['nav'][:-2]} for c in COST} for k in first_round.CASES})
    prevset.update(first_round.CASES)
    extra=read_json(last_round.OUT/"ledger.json")["paths"]
    joint.update({k:{c:{"nav":extra[k][c]["nav"][:-2]} for c in COST} for k in last_round.CASES})
    prevset.update(last_round.CASES)
    parent=read_json(round1.OUT/'ledger.json')['paths']
    joint.update({k:{c:{'nav':parent[k][c]['nav'][:-2]} for c in COST} for k in round1.CASES})
    prevset.update(round1.CASES)
    parent=read_json(expstudy.OUT/'ledger.json')['paths']
    joint.update({k:{c:{'nav':parent[k][c]['nav'][:-2]} for c in COST} for k in expstudy.CASES})
    prevset.update(expstudy.CASES)
    parent=read_json(PAST/'ledger.json')['paths']
    joint.update({k:{c:{'nav':parent[k][c]['nav'][:-2]} for c in COST} for k in previous.CASES})
    prevset.update(previous.CASES)
    method=FunctionType(oldaudit.probabilities.__code__,dict(vars(oldaudit),CASES=prevset,CENTERS=CENTERS))
    hist,dsr,family=method(joint,dates[:-2])
    def mat(c):
        return np.column_stack([np.diff(t[k][c]['nav'])/t[k][c]['nav'][:-1] for k in CASES])
    m={c:mat(c) for c in COST}
    for start,lab in ((126,'full'),(dates.index(HYPE),'hype')):
        for n in [6,8]:
            hist[lab+str(n)]=gate.audit.pbo({c:u[start:] for c,u in m.items()},n,list(CASES))
    return hist,{k:dsr[k] for k in CASES},family
def proxy(dates,w,y,data,c):
    a,rate,terms=data[:3]
    ids=[r[0] for r in terms]+[terms[-1][3]]
    closes=a[np.maximum(0,np.array(ids)-1),:4,3].copy();closes[0]=a[0,:4,0]
    flow=rate[:,:4]
    money=np.add.reduceat(flow,ids[:-1],axis=0)/closes[:-1]
    ratios=closes[1:]/closes[:-1]
    r=(w[:-1,:4]*(ratios-1-money)).sum(1)+y
    r-=abs(w[1:,:4]*(1+r[:,None])-w[:-1,:4]*ratios).sum(1)*x.Z1.FEES[c]
    return p.engine.nav_stats(SIZE*np.r_[1,(1+r).cumprod()],dates)
def part(t,dates,i,j):
    days=dates[i:j+1];nav=np.array(t['nav'][i:j+1])
    pos=lambda k:(date.fromisoformat(dates[k])-date.fromisoformat(dates[0])).days
    daily=np.array(t['calendar'][pos(i):pos(j)+1])
    np.testing.assert_allclose(daily[[0,-1]],nav[[0,-1]],rtol=1e-9)
    v=p.engine.nav_stats(nav,days)
    v.update(calendar_dd=float(max(1-daily/np.maximum.accumulate(daily))),gross=float(np.mean(t['gross'][i:j+1])),
        pnl=float(SIZE*(np.diff(nav)/nav[:-1]).sum()))
    return v
def run():
    proto=read_json(OUT/'protocol.json')
    report=ROOT/'z3-buypriority-r2_20261223'
    report.mkdir(exist_ok=True)
    assert digest(Path(study.__file__).with_name('z3_buypriority_audit.py'))==proto['data_visibility']['audit']
    proto['data_visibility'].update(retry=digest(OUT/'failed_run.json'),audit=digest(Path(__file__)))
    jm.write_frozen(report/'protocol.json',proto)
    assert digest(Path(study.__file__))==proto['data_visibility']['code']
    assert digest(Path(__file__))==proto['data_visibility']['audit']
    dates,plans=paths();i=dates.index(HYPE);j=len(dates)-1
    tt=read_json(OUT/'target.json')
    t={};stats={}
    for k in [REF,A,*CASES]:
        t[k]={};stats[k]={}
        for c in COST:
            data=get(k,c);w=t[k][c]=data['path'];a=stats[k][c]=dict(fixed=data['stats'])
            b=a['fixed'];nav=np.array(w['nav'])
            np.testing.assert_allclose(SIZE*(np.diff(nav)/nav[:-1]).sum(),b['pnl'],atol=1e-6)
            b['capture']=z.stats(dates,nav,np.array(t[REF][c]['nav']))['capture']
            b['phase']={label:part(w,dates,q,h) for label,q,h in [('pre',0,i),('post',i,j),('test',631,j)]}
            if k in NAMES:
                for tag in TAGS[1:-1]:
                    rr=get(k,c,tag);a[tag]=rr['stats']
                    if tag!='compound':a[tag]['post']=part(rr['path'],dates,i,j)
                    if tag=='postonly':np.testing.assert_array_equal(rr['path']['nav'][:i+1],get(A,c)['path']['nav'][:i+1])
    events=proto['parameters']['events']
    def windows(y,b,start):return {f'{h}-{side}':gate.windows(dates[start:len(y)],y[start:],b[start:],h,side=='tail') for h in (126,252) for side in ('head','tail')}
    aud={};tasks=[];choices={}
    for k in CENTERS:
        info=aud[k]={};best=set();postbest=set()
        for c in COST:
            q=info[c]=d.compare({v:t[v][c] for v in [k,A]},k,A,dates,x.Z1.FEES[c])
            y,b=[np.array(t[u][c]['nav']) for u in (k,A)]
            q['windows']=windows(y,b,126)
            q['short']=windows(y,b,i)
            q['pre']=windows(y[:i+1],b[:i+1],126)
            q['official_windows']=windows(y,np.array(t[REF][c]['nav']),126)
            delta=np.diff(np.log(y/b))
            q['events']={dates[x0]:float(delta[x0:y0].sum()) for x0,y0 in events}
            q['concentration']=gate.concentration(q['events'])
            best.add(q['concentration']['best'])
            v=get(k,c,'postonly')['path']
            nav=np.array(v['nav']);post=np.diff(np.log(nav/b))
            q['post_events']={dates[max(i,x0)]:float(post[max(i,x0):y0].sum()) for x0,y0 in events if y0>i}
            q['post_concentration']=gate.concentration(q['post_events'])
            postbest.add(q['post_concentration']['best'])
            gross=np.array(t[A][c]['gross'][i:])
            ratio=np.mean(v['gross'][i:])/gross.mean()
            match=g.p.dyn.prior.scale(b[i:],gross,x.Z1.FEES[c],ratio)[0]
            q['post_match']=p.engine.nav_stats(match,dates[i:])
            q['omit']={};q['post_omit']={}
        def tops(pairs,field):
            def score(pair):return sum(info[c][field][dates[pair[0]]] for c in COST)
            return sorted([a for a in pairs if score(a)>0],key=score,reverse=True)[:3]
        top=info['top']=tops(events,'events')
        postevents=[(max(i,q),u) for q,u in events if u>i]
        pt=info['post_top']=tops(postevents,'post_events')
        for c in COST:
            tasks.extend((k,c,'off'+dates[a],[(a,b,A)]) for a,b in events if dates[a] in best)
            tasks.extend((k,c,'postoff'+dates[a],[(0,i,A),(a,b,A)]) for a,b in postevents if dates[a] in postbest)
            tasks.append((k,c,'top',[(a,b,A) for a,b in top]))
            tasks.append((k,c,'posttop',[(0,i,A)]+[(a,b,A) for a,b in pt]))
        pick=choices[k]={}
        for q in range(630,j,126):
            def score(h):return min(p.engine.nav_stats(t[h][c]['nav'][126:q+1],dates[126:q+1])['calmar'] for c in COST)
            pick[q]=max([A,k,*NEAR[k]],key=score)
        for c in COST:tasks.append((k,c,'walk',[(q+1,min(q+127,len(dates)),h) for q,h in pick.items()]))
    execute(tasks)
    for k,c,tag,change in tasks:
        q=aud[k][c];r=get(k,c,tag)
        if tag.startswith('postoff'):q['post_omit'][tag[7:]]=part(r['path'],dates,i,j)
        elif tag.startswith('off'):q['omit'][tag[3:]]=r['stats']
        elif tag=='top':q['top3']=r['stats']
        elif tag=='posttop':q['post_top3']=part(r['path'],dates,i,j)
        else:q['walk']=part(r['path'],dates,631,j)
    prob,dsr,family=probs(t,dates)
    print(len(family),[(n,v['pbo']) for n,v in prob.items()],flush=True)
    for k,v in aud.items():
        def better(h,tag='fixed'):return all(stats[h][c][tag]['calmar']>stats[A][c][tag]['calmar'] for c in COST)
        def improves(c):
            a=stats[k][c]['fixed']
            return all(a['pnl']>=b['pnl'] and a['cagr']>=b['cagr'] and a['calendar_dd']<=b['calendar_dd'] and a['calmar']>b['calmar'] for b in (stats[REF][c]['fixed'],stats[A][c]['fixed']))
        v['decision']=gate.decide({c:v[c]['windows'] for c in COST},dsr[k],prob['history8']['pbo'],[better(h) for h in NEAR[k]],
             all(stats[k][c]['fixed']['calmar']>v[c]['matched']['calmar'] for c in COST),better(k,'delay'),better(k),
             independent_events={c:v[c]['events'] for c in COST},
             omissions={c:{day:t0['calmar']>stats[A][c]['fixed']['calmar'] for day,t0 in v[c]['omit'].items()} for c in COST},
             walk_forward=all(v[c]['walk']['calmar']>stats[A][c]['fixed']['phase']['test']['calmar'] for c in COST),
             original_limits=all(improves(c) for c in COST))
    lines=['# Z3.V08—15 首建与加仓差异报价','','固定75000 USDT，2021-10-06 至 2026-12-22。正式 '+REF+'。现金差相对 '+A+'。主压成本10及30基点。V7冻结日收益代理。','','|版本|成本|年化|逐日回撤|共同Calmar|覆盖|全期现金净差U|仅入篮后启用净差U|','|---|---|---|---|---|---|---|---|']
    for k,m in stats.items():
        for c,e0 in m.items():
            b=stats[A][c]['fixed']['pnl'];v=e0['fixed']
            late=f"{e0['postonly']['pnl']-b:+.2f}" if 'postonly' in e0 else '—'
            lines.append(f"|{k}|{c}|{v['cagr']:.2%}|{v['calendar_dd']:.2%}|{v['calmar']:.3f}|{v['all']['coverage']:.2%}|{v['pnl']-b:+.2f}|{late}|")
    d.save(report,proto,dict(results=stats,audits=aud,pbo=prob,dsr=dsr,family=family,picks=choices,code=digest(Path(__file__)),targets=digest(OUT/'target.json')),dict(dates=dates,paths=t),lines)
if __name__=='__main__':run()
