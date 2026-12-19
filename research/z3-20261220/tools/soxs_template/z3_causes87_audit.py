"""Counterfactual execution and event-removal audit on Z3.84, Z3.85 and Z3.86."""
from .z3_causes87 import *
from . import z3_causes87 as sim,z3_passive83_audit as earlier
from datetime import date
def take(k,c,tag='fixed'):return read_json(path((k,c,tag)))
def scope(dates):
    stats={};paths={};cuts={}
    for k in [*CONTROLS,CUT,*CASES]:
        stats[k]={};paths[k]={};cuts[k]={}
        for c in COST:
            q=take(k,c)
            t=stats[k][c]=dict(fixed=q['stats'])
            if k in NAMES:
                for tag in [*CONTEXTS,'slow']:
                    if tag!='fixed':t[tag]=take(k,c,tag)['stats']
                cuts[k][c]=q['cuts']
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
    joint=previous|read_json(r85.OUT/'ledger.json')['paths']|paths
    method=FunctionType(earlier.probabilities.__code__,dict(vars(earlier),CASES=old.CASES|r85.CASES|CASES,CENTERS=CENTERS))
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
    assert digest(Path(sim.__file__))==proto['data_visibility']['script']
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
                pick[i]=max([LABEL]+[key(reg,v) for v in (25,50,75)],key=score)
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
    for k in [*CONTROLS[1:],*[key(r,u) for r in RULES for u in (25,50,75)],PARTIAL]:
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
    lines=['# Z3.87 至 Z3.89 按减仓原因拆解','', '正式 '+OFFICIAL+'。减仓覆盖按请求时锚价加权。加密成交模拟，固定执行规模7.5万，逐日指数回撤。','','|版本|成本|减仓覆盖|减仓未完成|重试请求|重试再失败|年化|回撤|Calmar|相对原版现金U|','|---|---|---|---|---|---|---|---|---|---|']
    for k,t in stats.items():
        for c,q in t.items():
            v=q['fixed'];rt=v['retries']
            lines.append(f"|{k}|{c}|{v['exit']['coverage']:.2%}|{rt['all']['missed']}|{rt['retry']['requests']}|{rt['retry']['missed']}|{v['cagr']:.2%}|{v['calendar_dd']:.2%}|{v['calmar']:.3f}|{v['pnl']-stats[LABEL][c]['fixed']['pnl']:+.2f}|")
    lines+=['','## 从头重放，指定段恢复原挂法','','按两成本相对原版的平均对数增量选各自最大三段。共同口径分别固定为上轮Z3.84与Z3.86各自的前三段。列为相对原版累计净差，单位U。','','|版本|成本|各自前三撤销后|撤销后回撤|共同84三段|共同86三段|','|---|---|---|---|---|---|']
    for k,v in auds.items():
        for ctrl,a in v.items():
            for c in COST:
                m=a[c]
                m['omit']={day:get(k,c,tag) for day,tag in m['omit'].items()}
                m['top3']=get(k,c,m['top3'])
                if k in CENTERS:m['walk']=p.engine.nav_stats(take(k,c,'walk')['nav'][631:],dates[631:])
                if ctrl==LABEL:
                    b=stats[LABEL][c]['fixed']['pnl']
                    lines.append(f"|{k}|{c}|{m['top3']['pnl']-b:+.2f}|{m['top3']['calendar_dd']:.2%}|{cross[k][A][c]['pnl']-b:+.2f}|{cross[k][B][c]['pnl']-b:+.2f}|")
            if k in CONTROLS:continue
            def better(t,tag='fixed'):return all(stats[t][c][tag]['calmar']>stats[ctrl][c][tag]['calmar'] for c in COST)
            def improves(c):
                y,b=(stats[t][c]['fixed'] for t in (k,ctrl))
                return y['exit']['coverage']>b['exit']['coverage'] and y['pnl']>=b['pnl'] and y['cagr']>=b['cagr'] and y['calendar_dd']<b['calendar_dd']
            a['decision']=gate.decide({c:a[c]['windows'] for c in COST},dsr[k],prob['history8']['pbo'],[better(key(CASES[k][0],v)) for v in (25,75)],
                all(stats[k][c]['fixed']['calmar']>a[c]['matched']['calmar'] for c in COST),better(k,'delay'),better(k),
                independent_events={c:a[c]['events'] for c in COST},
                omissions={c:{day:val['calmar']>stats[ctrl][c]['fixed']['calmar'] for day,val in a[c]['omit'].items()} for c in COST},
                walk_forward=all(a[c]['walk']['calmar']>stats[ctrl][c]['fixed']['phase']['wf']['calmar'] for c in COST),original_limits=all(improves(c) for c in COST))
    for ctrl in (A,B):
        assert sorted(common[ctrl])==sorted(auds[ctrl][LABEL]['top'])
        for c in COST:
            expect=read_json(r85.OUT/'results.json')['audits'][ctrl][LABEL][c]['top3']
            np.testing.assert_allclose(cross[ctrl][ctrl][c]['pnl'],expect['pnl'],rtol=1e-10)
    for k,t in sensitivity.items():
        for c,y in t.items():
            for entry in y.values():entry.update(get(k,c,entry['tag']))
    d.save(OUT,proto,dict(results=stats,sensitivity=sensitivity,audits=auds,common=cross,pbo=prob,dsr=dsr,excess_dsr=extra,family=family,picks=picks,replays=len(tasks),script=digest(Path(__file__))),dict(dates=dates,paths=paths,cuts=cuts),lines)
if __name__=='__main__':run()
