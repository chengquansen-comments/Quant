"""Z3.94 paired 08:00 execution diagnostic. No live order path."""
from .z3_retry85 import *
from . import z3_retry85 as orig, z3_causes87 as prior
from datetime import date
RUN=ROOT/'z3-market-94-retry_20261220'
SH=orig.key('84-risk')
SL={f'Z3.94-mkt{v}@0.1.0':v for v in (0,2,5,10)}
KEYS=[LABEL,SH,*SL]
M=list(SL)[1]
def init94():
    global dates,plans,data,fn
    dates,plans,data=setup()
    code=inspect.getsource(orig.compiler)
    pivot='    original=inspect.getsource(engine.replay)'
    snippet="""                if rules[i] in SL:
                    fill=px[j]*(1+np.sign(r)*SL[rules[i]]/10000)
                    queue.setdefault(submit,[]).append((j,r,fill,oid))
                    orders.append([day, kind,int(j),bool(reduce[j]),float(r),float(anchor[j]),float(abs(r)),float(abs(r)*fill),0.,[]])
                    continue
"""
    code=code.replace(pivot,pivot+'\n    original=original.replace("                for begin,end,dep in stages:",snippet+"                for begin,end,dep in stages:")')
    scope=dict(vars(orig),snippet=snippet)
    exec(code,scope);fn=scope['compiler']()
    fn.__globals__['SL']=SL
    assert all((data[-1]+u[1]*60000)%86400000==0 for u in data[2])
def replay(job):
    k,c,tag,over=job
    schedule=[k]*len(dates)
    for i,j,t in over:schedule[i:j]=[t]*(j-i)
    fn.__globals__['rules']=schedule
    v,b=fn(data,dates,*plans[c],x.Z1.FEES[c],OFFICIAL,tag='delay' if tag=='delay' else 'normal',seed=SIZE,fixed=tag!='compound')
    if tag=='fixed':
        if k in SL:assert v['all']['coverage']==1
        else:np.testing.assert_array_equal(b['nav'],read_json(orig.OUT/'ledger.json')['paths'][k][c]['nav'])
    return (k,c,tag),v,b
def run():
    RUN.mkdir(exist_ok=True)
    failed=ROOT/"z3-market-94_20261220/failed_run.json"
    if not failed.exists():jm.write_frozen(failed,dict(reason="订单行插入冲突，启动失败，保留原试验口径"))
    proto=read_json(orig.OUT/'protocol.json')
    proto.update(strategy_id='z3-market-94',variants=SL,controls=[LABEL,SH],capital=SIZE,scenarios=['fixed','compound','delay'],
        execution='沿用 Z3.73-20 共同日收盘及原数量、换向和分档门控，V7冻结日收益不变。加密北京时间08首分钟开盘价一次全成，买加卖减0/2/5/10bp，沿用双成本10/30bp，资金费按原分钟账本。非真实成交。对照原挂法及84分级，固定规模为主、连续复利复核。',
        scoring='不晋升。主市价假设2bp，0和5相邻，10压力。双成本较低共同Calmar，首126后双端126/252，504扩展每126重选隔一期。13段逐对照交叉撤销最佳及平均前三，等名义、延迟。6/8块PBO及DSR仅本组诊断，历史搜索不全，无前瞻。')
    proto['parameters']=dict(events=proto['parameters']['events'],primary=M,neighbors=[0,5],standard=gate.ID)
    proto['data_visibility']=dict(inputs=verify(),ref=z.pool.shared.old.verified(orig.OUT),script=digest(Path(__file__)))
    jm.write_frozen(RUN/'protocol.json',proto)
    dates=read_json(old.SOURCE/'plans.json')['dates']
    stats={k:{c:{} for c in COST} for k in KEYS};paths={c:{} for c in COST}
    with ProcessPoolExecutor(max_workers=5,initializer=init94) as pool:
        for (k,c,tag),v,b in pool.map(replay,[(k,c,t,[]) for t in ('fixed','delay','compound') for c in COST for k in KEYS]):
            stats[k][c][tag]=v
            if tag=='fixed':
                paths[c][k]=b
                v['capture']=z.stats(dates,np.array(b['nav']),np.array(paths[c][LABEL]['nav']))['capture']
                print(c,k,v['cagr'],v['calendar_dd'],v['pnl'],flush=True)
        finish(pool,proto,dates,stats,paths)

def finish(pool,proto,dates,stats,paths):
    mat={c:np.column_stack([np.diff(v['nav'])/v['nav'][:-1] for v in t.values()])[126:] for c,t in paths.items()}
    pbo={str(i):gate.audit.pbo(mat,i,KEYS) for i in [6,8]}
    dsr={k:{c:gate.dsr(m,KEYS.index(k),len(KEYS)) for c,m in mat.items()} for k in KEYS}
    picks=[]
    for i in range(630,len(dates)-1,126):
        def score(k):return min(p.engine.nav_stats(l[k]['nav'][126:i+1],dates[126:i+1])['calmar'] for l in paths.values())
        picks.append((i+1,min(len(dates),i+127),max(KEYS,key=score)))
    jobs=[(LABEL,c,'walk',picks) for c in COST]
    groups=proto['parameters']['events']
    audit={}
    for k,ctrl in [(M,LABEL),(M,SH),(SH,M),(LABEL,M)]:
        label=k+' vs '+ctrl
        a=audit[label]={};best=set()
        for c,l in paths.items():
            q=a[c]=d.compare(l,k,ctrl,dates,x.Z1.FEES[c])
            nav,b=[np.array(l[t]['nav']) for t in (k,ctrl)]
            q['windows']={f'{h}-{side}':gate.windows(dates[126:],nav[126:],b[126:],h,side=='tail') for h in [126,252] for side in ['head','tail']}
            delta=np.diff(np.log(nav/b))
            q['events']={dates[i]:float(delta[i:j].sum()) for i,j in groups}
            q['concentration']=gate.concentration(q['events'])
            best.add(q['concentration']['best'])
        val=lambda ij:sum(a[c]['events'][dates[ij[0]]] for c in COST)
        top=sorted([ij for ij in groups if val(ij)>0],key=val,reverse=True)[:3]
        a['top']=top
        for c in COST:
            for i,j in groups:
                if dates[i] in best:jobs.append((k,c,label+' '+dates[i],[(i,j,ctrl)]))
            jobs.append((k,c,label+' top',[(i,j,ctrl) for i,j in top]))
    checks={};walk={}
    for (k,c,t),v,b in pool.map(replay,jobs):
        if t=='walk':walk[c]={j:p.engine.nav_stats(nav[631:],dates[631:]) for j,nav in [('selected',b['nav']),*((j,paths[c][j]['nav']) for j in KEYS)]}
        else:checks.setdefault(t,{})[c]=v
    for label,a in audit.items():
        k,ctrl=label.split(' vs ')
        def improves(t,tag='fixed'):return all(stats[t][c][tag]['calmar']>stats[ctrl][c][tag]['calmar'] for c in COST)
        a['decision']=gate.decide({c:a[c]['windows'] for c in COST},dsr[k],pbo['8']['pbo'],[improves(t) for t in (list(SL)[0],list(SL)[2])] if k==M else [],
          all(stats[k][c]['fixed']['calmar']>a[c]['matched']['calmar'] for c in COST),improves(k,'delay'),improves(k),
          independent_events={c:a[c]['events'] for c in COST},omissions={c:{t.split()[-1]:v[c]['calmar']>stats[ctrl][c]['fixed']['calmar'] for t,v in checks.items() if t.startswith(label+' ') and not t.endswith('top')} for c in COST},
          walk_forward=all(walk[c]['selected']['calmar']>walk[c][ctrl]['calmar'] for c in COST),original_limits=all(stats[k][c]['fixed']['cagr']>=stats[ctrl][c]['fixed']['cagr'] and stats[k][c]['fixed']['calendar_dd']<stats[ctrl][c]['fixed']['calendar_dd'] for c in COST))
    lines=['# Z3.94 市价与被动报价对照','',proto['execution'],proto['scoring'],'','正式仓位 '+OFFICIAL+'，原挂法 '+LABEL+'，影子 '+SH+'。固定执行收盘后用现金重置，净盈亏与指数分列。','','|账本|版本|成本|年化|最大回撤|共同Calmar|成交覆盖|现金净盈亏U|','|---|---|---|---|---|---|---|---|']
    for tag in ['fixed','compound','delay']:
        for k in KEYS:
            for c in COST:
                v=stats[k][c][tag]
                lines.append(f"|{tag}|{k}|{c}|{v['cagr']:.2%}|{v['calendar_dd']:.2%}|{v['calmar']:.3f}|{v['all']['coverage']:.2%}|{v['pnl']:.2f}|")
    d.save(RUN,proto,dict(results=stats,checks=checks,pbo=pbo,dsr=dsr,walk=walk,picks=picks,audit=audit),dict(paths=paths,dates=dates),lines)
if __name__=='__main__':run()
