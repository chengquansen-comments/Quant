"""Robustness and cross-event replay on the joint fixed/compound trial family."""
from .z3_size80 import *
from . import z3_size80 as sim
from .z3_factorial77 import last,exits,n,old,prior,marg,p,BASE
from .z3_factorial77_audit import OUT as PREV
from .z3_budget79 import FAMILY as EARLIER
from itertools import product
from tools.data_center.storage import atomic_write
from datetime import date
FAMILY=[name(m,b,v) for m,b,v in product(MODES,SIZES,CAPS) if v>=0]
def auditpath(item):
    m,b,c,v,tag,params=item
    return CACHE/(f'{m}-{b}-{c}-{v}-{tag}-'+('_'.join(map(str,params)) if tag=='omit' else 'selected')+'.json')
def extra(items):
    todo=[i for i in items if not auditpath(i).exists()]
    print('additional replays',len(todo),flush=True)
    with ProcessPoolExecutor(max_workers=6,initializer=init) as pool:
        jobs=[pool.submit(job,i) for i in todo]
        for j,o in enumerate(as_completed(jobs),1):
            item,a,b=o.result()
            atomic_write(auditpath(item),canonical(dict(stats=a,path=b)))
            if j%40==0:print(j,flush=True)

def load():
    data=read_json(RUN/'plans.json')
    dates=data['dates']
    stats={};ledger={};pro=read_json(RUN/'protocol.json')
    for m,b,v in product(MODES,SIZES,CAPS):
        k=name(m,b,v);stats[k]={};ledger[k]={}
        for c in COST:
            a=read_json(pathname((m,b,c,v,'normal',None)))
            path=ledger[k][c]=a['path'];t=stats[k][c]=a['stats']
            y=np.array(path['nav'])
            assert len(y)==len(dates) and min(y)>0 and y[0]==b and t['max_error']<1e-6
            t['phases']={}
            pos=dates.index(HYPE);end=len(dates)-1
            for desc,start,stop in [('pre',0,pos),('post',pos,end),('wf',631,end)]:
                sub=p.engine.nav_stats(y[start:stop+1],dates[start:stop+1])
                offset=lambda i:(date.fromisoformat(dates[i])-date.fromisoformat(dates[0])).days
                daily=np.array(path['calendar'][offset(start):offset(stop)+1])
                np.testing.assert_allclose(daily[[0,-1]],y[[start,stop]],rtol=1e-10)
                sub['calendar_dd']=float(max(1-daily/np.maximum.accumulate(daily)))
                t['phases'][desc]=sub
            if m=='fixed':
                check=b*sum(np.diff(y)/y[:-1])
                np.testing.assert_allclose(check,t['pnl'],rtol=1e-10)
                cash=b*np.r_[0,np.cumsum(np.diff(y)/y[:-1])]
                t['cash_drawdown']=float(max(np.maximum.accumulate(cash)-cash))
            if v in LEVEL:t['delay']=read_json(pathname((m,b,c,v,'delay',None)))['stats']
            if v>=0:t['capture']=z.stats(dates,y,np.array(ledger[name(m,b,-1)][c]['nav']))['capture']
    return dates,ledger,stats,pro

def audit_tasks(dates,ledger,stats,pro):
    items=[];selections={};audits={}
    for m,b in product(MODES,SIZES):
        pick={};sel=selections[name(m,b,20)]={}
        for i in range(630,len(dates)-1,126):
            def score(v):return min(p.engine.nav_stats(ledger[name(m,b,v)][c]['nav'][126:i+1],dates[126:i+1])['calmar'] for c in COST)
            pick[i]=max(LEVEL,key=score)
        sel['picks']=pick
        items.extend((m,b,c,20,'walk',pick) for c in COST)
        for v in LEVEL:
            k=name(m,b,v)
            audits[k]={}
            for u in [0,20]:
                if u==v:continue
                ref=name(m,b,u)
                info=audits[k][ref]={}
                best=set()
                for c in COST:
                    l={t:ledger[t][c] for t in [k,ref]}
                    a=info[c]=d.compare(l,k,ref,dates,x.Z1.FEES[c])
                    nav,base=[np.array(l[t]['nav']) for t in [k,ref]]
                    a['windows']={f'{width}-{side}':gate.windows(dates[126:],nav[126:],base[126:],width,side=='tail') for width in (126,252) for side in ('head','tail')}
                    delta=np.diff(np.log(nav/base))
                    a['events']={dates[i]:float(delta[i:j].sum()) for i,j in pro['parameters']['events']}
                    a['concentration']=gate.concentration(a['events'])
                    best.add(a['concentration']['best'])
                    a['omit']={}
                for i,j in pro['parameters']['events']:
                    if dates[i] in best:
                        items.extend((m,b,c,v,'omit',(u,i,j)) for c in COST)
    return items,selections,audits

def probabilities(ledger,dates):
    def matrix(path):return np.diff(path)/path[:-1]
    current={c:np.column_stack([matrix(ledger[k][c]['nav']) for k in FAMILY])[126:] for c in COST}
    out={str(i):gate.audit.pbo(current,i,FAMILY) for i in (6,8)}
    dsr={k:{c:gate.dsr(current[c],i,len(FAMILY)) for c in COST} for i,k in enumerate(FAMILY)}
    for m,b in product(MODES,SIZES):
        keys=[name(m,b,v) for v in CAPS if v>=0]
        out[name(m,b,20)]=gate.audit.pbo({c:current[c][:,[FAMILY.index(k) for k in keys]] for c in COST},8,keys)
    past={c:{} for c in COST}
    for folder in (last.RUN,exits.RUN,qa.RUN,n.RUN,old.RUN,prior.RUN,marg.RUN,f.RUN,prev.OUT):
        z.pool.shared.old.verified(folder)
        for c,book in read_json(folder/'ledger.json')['paths'].items():
            for k,q in book.items():
                if k in EARLIER:past[c][k]=q['nav']
    historical=[k for k in EARLIER if k not in [prev.idof(True,v) for v in CAPS if v>=0]]
    count=dates.index('2026-12-10')-126
    both={c:np.column_stack([current[c][:count]]+[matrix(past[c][k])[126:] for k in historical]) for c in COST}
    for i in (6,8):out['history'+str(i)]=gate.audit.pbo(both,i,FAMILY+historical)
    return out,dsr

def run():
    dates,ledger,stats,pro=load()
    items,selections,audits=audit_tasks(dates,ledger,stats,pro)
    extra(items)
    for item in items:
        m,b,c,v,tag,params=item
        result=read_json(auditpath(item))
        if tag=='walk':selections[name(m,b,20)][c]=p.engine.nav_stats(result['path'][631:],dates[631:])
        else:
            u,i,j=params
            audits[name(m,b,v)][name(m,b,u)][c]['omit'][dates[i]]=result['stats']['calmar']
    pbo,dsr=probabilities(ledger,dates)
    for m,b,v in product(MODES,SIZES,LEVEL):
        k=name(m,b,v)
        for ref,q in audits[k].items():
            def improves(t):return all(stats[t][c]['calmar']>stats[ref][c]['calmar'] for c in COST)
            neighbors=[improves(name(m,b,i)) for i in NEAR[v] if name(m,b,i)!=ref]
            q['decision']=gate.decide({c:q[c]['windows'] for c in COST},dsr[k],pbo['8']['pbo'],neighbors,
              all(stats[k][c]['calmar']>q[c]['matched']['calmar'] for c in COST),
              all(stats[k][c]['delay']['calmar']>stats[ref][c]['delay']['calmar'] for c in COST),improves(k),
              independent_events={c:q[c]['events'] for c in COST},omissions={c:{day:cal>stats[ref][c]['calmar'] for day,cal in q[c]['omit'].items()} for c in COST},
              walk_forward=all(selections[name(m,b,20)][c]['calmar']>stats[ref][c]['phases']['wf']['calmar'] for c in COST),
              original_limits=all(stats[k][c]['cagr']>=stats[ref][c]['cagr'] and stats[k][c]['calendar_dd']<stats[ref][c]['calendar_dd'] for c in COST))
    lines=['# Z3.80 和 Z3.81 双账本全历史回放','','2021-10-06 至 2026-12-18。80 连续复利，81 固定执行规模，指数按共同收盘收益复合，现金净盈亏单列。覆盖率只统计加密模拟请求。','','|版本|成本|指数年化|逐日回撤|共同Calmar|成交覆盖|减仓覆盖|净盈亏U|','|---|---|---|---|---|---|---|---|']
    for k,t in stats.items():
        for c,v in t.items():lines.append(f"|{k}|{c}|{v['cagr']:.2%}|{v['calendar_dd']:.2%}|{v['calmar']:.3f}|{v['all']['coverage']:.2%}|{v['exit']['coverage']:.2%}|{v['pnl']:.0f}|")
    d.save(RUN,pro,dict(results=stats,walk=selections,audits=audits,pbo=pbo,dsr=dsr,audit_code=digest(Path(__file__))),dict(dates=dates,paths=ledger),lines)
if __name__=='__main__':run()
