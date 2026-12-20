"""Counterfactual execution and event-removal audit on Z3.99."""
from .z3_stability99 import *
from . import z3_stability99 as sim,z3_passive83_audit as earlier
from datetime import date
def take(k,c,tag='fixed'):return read_json(path((k,c,tag)))
def scope(dates):
    stats={};paths={};cuts={}
    for k in [*CONTROLS,*CASES]:
        stats[k]={};paths[k]={};cuts[k]={}
        for c in COST:
            q=take(k,c)
            t=stats[k][c]=dict(fixed=q['stats'])
            if k in NAMES:
                for tag in TAGS:
                    if tag!='fixed':t[tag]=take(k,c,tag)['stats']
                cuts[k][c]=[]
            l=paths[k][c]=q['path']
            a=t['fixed'];y=np.array(l['nav'])
            np.testing.assert_allclose(SIZE*sum(np.diff(y)/y[:-1]),a['pnl'],rtol=1e-10)
            assert a['max_error']<1e-6 and len(y)==len(dates)
            a['capture']=z.stats(dates,y,np.array(paths[LABEL][c]['nav']))['capture']
            a['phase']={}
            for step,i,j in [('pre',0,dates.index(HYPE)),('post',dates.index(HYPE),len(dates)-1),('wf',631,len(dates)-1)]:
                v=p.engine.nav_stats(y[i:j+1],dates[i:j+1])
                off=lambda t:(date.fromisoformat(dates[t])-date.fromisoformat(dates[0])).days
                yy=np.array(l['calendar'][off(i):off(j)+1])
                v.update(pnl=float(SIZE*sum(np.diff(y[i:j+1])/y[i:j])),calendar_dd=float(max(1-yy/np.maximum.accumulate(yy))))
                a['phase'][step]=v
            if k in CONTROLS:
                np.testing.assert_array_equal(y,read_json(r85.OUT/'ledger.json')['paths'][k][c]['nav'])
    return stats,paths,cuts

def probs(paths,dates):
    previous=read_json(old.OUT/'ledger.json')['paths']
    mkt=read_json(market94.RUN/'ledger.json')['paths']
    joint=read_json(first.OUT/"ledger.json")["paths"]|previous|read_json(r85.OUT/'ledger.json')['paths']|read_json(before.OUT/'ledger.json')['paths']|{k:{c:mkt[c][k] for c in COST} for k in market94.SL}|paths
    method=FunctionType(earlier.probabilities.__code__,dict(vars(earlier),CASES=first.CASES|old.CASES|r85.CASES|before.CASES|market94.SL|CASES,CENTERS=CENTERS))
    report,dsr,names=method(joint,dates)
    local=list(CASES)
    def ret(k,c):
        y=np.array(paths[k][c]['nav'])
        return np.diff(y)/y[:-1]
    matrix={c:np.column_stack([ret(k,c) for k in local])[126:] for c in COST}
    for blocks in (6,8):report['new'+str(blocks)]=gate.audit.pbo(matrix,blocks,local)
    extra={k:{c:gate.dsr(matrix[c]-ret(LABEL,c)[126:,None],local.index(k),len(names)) for c in COST} for k in CENTERS}
    return report,{k:dsr[k] for k in local},extra,names
def run():
    proto=read_json(OUT/'protocol.json')
    assert digest(Path(sim.__file__))==proto['data_visibility']['code']
    dates=read_json(old.SOURCE/'plans.json')['dates']
    stats,paths,cuts=scope(dates)
    groups=proto['parameters']['events']
    assert groups[0][0]==0 and groups[-1][1]==len(dates)-1
    tasks=[];references={};auds={};picks={}
    def add(k,ctrl,indices,c):
        if not indices:return 'fixed'
        tag='off_'+ctrl+'_'+'_'.join(map(str,sorted(indices)))
        item=(k,c,tag,[(groups[n][0],groups[n][1],ctrl) for n in sorted(indices)])
        if item not in tasks:tasks.append(item)
        return tag
    common={label:[groups.index(i) for i in spans] for label,spans in proto['parameters']['common'].items()}
    for k in NAMES:
        if k!=LABEL:
            for v,index in common.items():
                references.setdefault(k,{})[v]={c:add(k,LABEL,index,c) for c in COST}
        if k in CENTERS:
            reg=CASES[k][0];pick=picks[k]={}
            for i in range(630,len(dates)-1,126):
                def score(u):return min(p.engine.nav_stats(paths[u][c]['nav'][126:i+1],dates[126:i+1])['calmar'] for c in COST)
                pick[i]=max([A]+[key(reg,v) for v in (25,50,75)],key=score)
            tasks.extend((k,c,'walk',[(i+1,min(len(dates),i+127),t) for i,t in pick.items()]) for c in COST)
        if k==LABEL:continue
        auds[k]={}
        for ctrl in CONTROLS if k in CENTERS else [LABEL]:
            meta=auds[k][ctrl]={}
            best=set()
            for c in COST:
                a=meta[c]=d.compare({j:paths[j][c] for j in (k,ctrl)},k,ctrl,dates,x.Z1.FEES[c])
                y,b=[np.array(paths[j][c]['nav']) for j in (k,ctrl)]
                a['windows']={f'{w}-{side}':gate.windows(dates[126:],y[126:],b[126:],w,side=='tail') for w in (126,252) for side in ('head','tail')}
                delta=np.diff(np.log(y/b))
                a['events']={dates[i]:float(delta[i:j].sum()) for i,j in groups}
                a['concentration']=gate.concentration(a['events'])
                best.add(a['concentration']['best'])
            contributions=[sum(meta[c]['events'][dates[i]] for c in COST)/2 for i,j in groups]
            top=meta['top']=sorted([i for i,v in enumerate(contributions) if v>0],key=lambda i:-contributions[i])[:3]
            for c in COST:
                meta[c]['omit']={dates[i]:add(k,ctrl,[n],c) for n,(i,j) in enumerate(groups) if dates[i] in best}
                meta[c]['top3']=add(k,ctrl,top,c)
    # Also retain cost-specific and cash-ranked removals for all one-at-a-time variants.
    sensitivity={}
    for k in [A,*CASES]:
        sensitivity[k]={}
        for c in COST:
            nav,raw=[np.array(paths[t][c]['nav']) for t in (k,LABEL)]
            sensitivity[k][c]={}
            for metric,moves in [('cash',np.diff(nav)/nav[:-1]-np.diff(raw)/raw[:-1]),('log',np.diff(np.log(nav/raw)))]:
                scores=[moves[i:j].sum() for i,j in groups]
                top=sorted([n for n,x0 in enumerate(scores) if x0>0],key=lambda n:-scores[n])[:3]
                sensitivity[k][c][metric]=dict(top=top,tag=add(k,LABEL,top,c))
    execute(tasks)
    prob,dsr,extra,family=probs(paths,dates)
    print('PBO',len(family),[(k,v['pbo']) for k,v in prob.items()],flush=True)
    def get(k,c,tag):
        q=take(k,c,tag)['stats']
        return dict(calmar=q['calmar'],cagr=q['cagr'],pnl=q['pnl'],calendar_dd=q['calendar_dd'],coverage=q['exit']['coverage'],dd10=q['dd10'])
    cross={LABEL:{ctrl:{c:get(LABEL,c,'fixed') for c in COST} for ctrl in common}}
    for k,v in references.items():
        cross[k]={ctrl:{c:get(k,c,tags[c]) for c in COST} for ctrl,tags in v.items()}
    lines=['# Z3.99 影子稳健性复核','','正式仓位 '+OFFICIAL+'，固定7.5万。原挂法 '+LABEL+'，现影子 '+A+'。主／压成本10／30基点。加密成交使用分钟模拟，V7使用冻结日收益代理。','','|版本|成本|年化|逐日回撤|共同Calmar|覆盖|净差对原价U|净差对84U|','|---|---|---|---|---|---|---|---|']
    for k,t in stats.items():
        for c,q in t.items():
            v=q['fixed']
            lines.append(f"|{k}|{c}|{v['cagr']:.2%}|{v['calendar_dd']:.2%}|{v['calmar']:.3f}|{v['all']['coverage']:.2%}|{v['pnl']-stats[LABEL][c]['fixed']['pnl']:+.2f}|{v['pnl']-stats[A][c]['fixed']['pnl']:+.2f}|")
    lines+=['','## 撤销反证','','共同列为所有方案在84或86前三段切回原挂法，与同样处理的基准比较。','','|版本|对照|成本|各自前三段撤销后U|共同84后U|共同86后U|126首尾胜数|252首尾胜数|最大正段|前三占比|','|---|---|---|---|---|---|---|---|---|---|']
    for k,v in auds.items():
        for ctrl,a in v.items():
            for c in COST:
                m=a[c]
                m['omit']={day:get(k,c,tag) for day,tag in m['omit'].items()}
                m['top3']=get(k,c,m['top3'])
                if k in CENTERS:m['walk']=p.engine.nav_stats(take(k,c,'walk')['nav'][631:],dates[631:])
                y=m['windows'];u=m['concentration']
                win=lambda w:'/'.join(str(y[str(w)+'-'+side]['wins']) for side in ('head','tail'))
                lines.append(f"|{k}|{ctrl}|{c}|{m['top3']['pnl']-stats[ctrl][c]['fixed']['pnl']:+.2f}|{cross[k][A][c]['pnl']-cross[ctrl][A][c]['pnl']:+.2f}|{cross[k][B][c]['pnl']-cross[ctrl][B][c]['pnl']:+.2f}|{win(126)}|{win(252)}|{u['top1']}|{u['top3']}|")
            if k in CONTROLS:continue
            def better(t,tag='fixed'):return all(stats[t][c][tag]['calmar']>stats[ctrl][c][tag]['calmar'] for c in COST)
            def improves(c):
                y,b=(stats[t][c]['fixed'] for t in (k,ctrl))
                return y['pnl']>=b['pnl'] and y['cagr']>=b['cagr'] and y['calendar_dd']<=b['calendar_dd']+1e-12
            a['decision']=gate.decide({c:a[c]['windows'] for c in COST},dsr[k],prob['history8']['pbo'],[better(key(CASES[k][0],v)) for v in (25,75)],
                all(stats[k][c]['fixed']['calmar']>a[c]['matched']['calmar'] for c in COST),better(k,'delay'),better(k),
                independent_events={c:a[c]['events'] for c in COST},
                omissions={c:{day:val['calmar']>stats[ctrl][c]['fixed']['calmar'] for day,val in a[c]['omit'].items()} for c in COST},
                walk_forward=all(a[c]['walk']['calmar']>stats[ctrl][c]['fixed']['phase']['wf']['calmar'] for c in COST),original_limits=all(improves(c) for c in COST))
    for ctrl in [A]:
        assert sorted(common[ctrl])==sorted(auds[ctrl][LABEL]['top'])
        for c in COST:
            expect=read_json(r85.OUT/'results.json')['audits'][ctrl][LABEL][c]['top3']
            np.testing.assert_allclose(cross[ctrl][ctrl][c]['pnl'],expect['pnl'],rtol=1e-10)
    for k,t in sensitivity.items():
        for c,y in t.items():
            for entry in y.values():entry.update(get(k,c,entry['tag']))
    d.save(OUT,proto,dict(results=stats,sensitivity=sensitivity,audits=auds,common=cross,pbo=prob,dsr=dsr,excess_dsr=extra,family=family,picks=picks,replays=len(tasks),script=digest(Path(__file__))),dict(dates=dates,paths=paths,cuts=cuts),lines)
if __name__=='__main__':run()


