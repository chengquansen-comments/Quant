"""五仓独立研究。输入和输出是本地文件，交易回放沿用冻结账户引擎。"""
import numpy as np,pandas as pd,sys,json,argparse,hashlib
from pathlib import Path
from datetime import date
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'parent'))
import experiment as a
sy=a.names
spec=pd.read_csv(root/'versions.csv').set_index('key')
training=pd.read_csv(root/'training_versions.csv')
keys=spec.index.tolist()
anchors=keys[:4]
stocks=[0,5]
ddcap=.1524
bound=.0125856
scenarios=np.array([[-20,5,2.5,-10,-15,-20,0],[-15,-20,-10,-10,5,-15,0],[-10,-15,-7.5,5,15,-10,0],[-15,-10,-5,-10,-10,-15,0]])*.01
shocks=['liquidity','rates','inflation','delever']
steps=[1.,.75,.50,.25,0.]
def read(f):return pd.read_csv(root/f,float_precision='round_trip')
def yrs(d):return ((date.fromisoformat(d[-1])-date.fromisoformat(d[0])).days+1)/365.2425
def es(v):return -np.partition(v,10)[:11].mean()
def fit(ok):
    if ok(1.):return 1.
    if not ok(0.):return 0.
    lo=0.;hi=1.
    for _ in range(36):
        m=(lo+hi)/2
        if ok(m):lo=m
        else:hi=m
    return lo
def initialize():
    global first,base,orig,templates,cov,view,mom,vol,dates,ind,aux
    for f,h in json.loads((root/'freeze.json').read_text()).items():
        assert hashlib.sha256((root/f).read_bytes()).hexdigest()==h,f
    a.build()
    ind={t:i for i,t in enumerate(a.marks)}
    refs=read('anchors.csv');fixed=read('fixed_candidates.csv')
    dates=[a.days[t] for t in a.marks]
    def panel(frame,k):
        x=frame[frame.key==k]
        assert x.signal.tolist()==dates
        assert np.max(abs(x.limit-a.limit))<1.e-10
        return x[sy+['raw_DBC','stock_rc','limit']].values
    orig={k:panel(refs,k) for k in anchors}
    def before(p):
        w=p[:,:6].copy();w[:,4]=p[:,7];return w
    base={k:before(q)for k,q in orig.items()}
    templates={k:before(panel(fixed,k))for k in training.template.unique()}
    first=base['FIRST']
    for k in ['ROOM','FIRST']:
        assert abs(a.build_targets(k)[:,:9]-orig[k][:,:9]).max()<1.e-8
    view=np.stack([a.ret[t-209:t+1]for t in a.marks])
    cov=np.array([a.st.covariance(r,.25)*252 for r in view])
    scores=np.array([a.cl[a.marks]/a.cl[a.marks-n]-1 for n in [63,126,252]]).mean(0)
    mom=scores[:,:6]-scores[:,[6]]
    vol=np.sqrt(np.diagonal(cov,axis1=1,axis2=2)[:,:6])
    ends=np.r_[np.array(a.days,dtype='U7')[1:]!=np.array(a.days,dtype='U7')[:-1],True]
    sleeve=a.st.shadow_portfolio(a.op,a.cl,ends)
    sr=a.st.returns(sleeve)
    aux=[]
    for t in a.marks:
        trend=np.sign(np.log(sleeve[t-21]/sleeve[t-210]))
        excess=np.log(sleeve[t]/sleeve[t-126])-np.log(a.cl[t,6]/a.cl[t-126,6])
        std=sr[t-62:t+1].std(0,ddof=1)
        strong=(excess>0)&(a.st.rank(excess)<=2)&(a.st.rank(std)<=2)
        if a.guard[t]:strong[4]=False
        aux.append((a.st.covariance(sr[t-209:t+1],.25),trend,strong))
def protect(i,q):
    return a.st.protected(q,a.guard[a.marks[i]],.5)
def clip(i,q):
    w=q.copy()
    assert w.min()>=-1.e-9 and w.sum()<=1.+1e-8
    for j,b in [([0,5],.65),([1,2],.65),([3],.30),([4],.30)]:
        if w[j].sum()>b:w[j]*=b/w[j].sum()
    if w.sum()<=1.e-14:return w  # 全短债端点无股票风险分母
    def test(x):
        z=w.copy();z[stocks]*=x
        return a.rc(protect(i,z),cov[i])<=a.limit[i]+2.e-10
    if not test(1.):w[stocks]*=fit(test)
    return w
def record(i,q):
    q=clip(i,q);w=protect(i,q)
    rc=a.rc(w,cov[i])
    assert rc<=a.limit[i]+2.e-9
    return np.r_[w,q[4],rc,a.limit[i]]
def pack(z):return np.stack([record(i,q)for i,q in enumerate(z)])
def ratio(x):
    return x/x.sum() if x.sum()>0 else np.zeros_like(x)
def raw_core(i,strength):
    # 重算底仓基础动量和强势增配；原档位和上限保持不变。
    t=a.marks[i];g=a.goals[i]
    rules=dict(a.core.RULES)
    rules['tilt']*=strength;rules['maximum_bonus']*=strength
    cov5,trend0,strong=aux[i]
    w=a.st.candidate(g['stock_budget'],cov5,trend0,strong if strength else np.zeros_like(strong),rules)[0]*g['scale']
    m=dict(g,pre_guard_DBC=w[4],**dict(zip(['w_'+k for k in sy[:6]],w)))
    try:
        a.goals[i]=m
        v=a.target('FIRST',i,t,a.cl[t-252:t+1],view[i])
    finally:a.goals[i]=g
    result=v[:6].copy();result[4]=v[7]
    return result
def dual(i,method):
    stock=ratio(first[i,stocks])
    coeff=np.zeros(6);coeff[stocks]=stock
    v=np.array([np.sqrt(coeff@cov[i,:6,:6]@coeff),vol[i,3]])
    x=np.array([mom[i,stocks]@stock,mom[i,3]])
    if method=='B-FIX':score=1./v
    elif method=='B-REL':score=np.eye(2)[x.argmax()]
    elif method=='B-ABS':score=(x>0)/v
    elif method=='B-STOCK':score=np.array([1.,0.])
    elif method=='B-GOLD':score=np.array([0.,1.])
    else:score=np.maximum(0,x/v)
    y=ratio(score)
    return y[0]*coeff+y[1]*np.eye(6)[3]
def trend(i):
    rate=mom[i]/vol[i]
    groups=[[0,5],[1,2],[3],[4]]
    sel=[u[np.argmax(rate[u])]for u in groups if u!=[4] or not a.guard[a.marks[i]]]
    winners=sorted([j for j in sel if rate[j]>0],key=lambda j:-rate[j])[:2]
    w=np.zeros(6);w[winners]=rate[winners]
    return ratio(w)
def bond(i,strict):
    # 半数长债替换同额中债，另一半先留短债。只是假设久期比。
    b=base['FULL'][i,1:3]
    D=np.eye(7)[[1,2]]-np.eye(7)[6]
    B=D@cov[i]@D.T
    y=(view[i][np.argsort(view[i,:,0])[:21]]@D.T).mean(0)
    pressure=-(scenarios@D.T)
    raw=b@y;var=b@B@b
    def evaluate(x):
        now=b+np.array([.5,-1.])*x*b[1]
        return (raw>0 and now@y>=raw*(1. if strict else .90)-1e-13 and now@B@now<=1.05**2*var+1.e-14
                and (pressure@now<=pressure@b+1.e-12).all())
    limit=fit(lambda x:evaluate(.5*x))*.5
    return limit if limit>1.e-7 else 0.,B,y
def modules(save):
    allsets={k:[]for k in keys if k.startswith(('B','C','D','FIVE'))}
    rec=[];signals=[];prev={False:0,True:0}
    for i,t in enumerate(a.marks):
        q=first[i];free=min(.15,max(0.,1.-q.sum()))
        assert abs(raw_core(i,1)-q).max()<1.e-8
        sat=trend(i)
        signals.append(dict(signal=dates[i],**dict(zip(['score_'+v for v in sy[:6]],mom[i]/vol[i])),**dict(zip(['trend_'+v for v in sy[:6]],sat)),**dict(zip(['dual_'+v for v in sy[:6]],dual(i,'B'))),free=free))
        cores={0:raw_core(i,0),.5:raw_core(i,.5)}
        fixed=np.zeros(6)
        for g,total in [(stocks,.20),([1,2],.25),([3,4],.30)]:fixed[g]=ratio(q[g])*total
        for strict in [False,True]:
            lim,B,y=bond(i,strict)
            portion=min(lim,.5 if prev[strict] else .25)
            prev[strict]=portion
            v=base['FULL'][i].copy();before=v[1:3].copy();u=portion*v[2]
            v[1]+=.5*u;v[2]-=u
            shift=v[1:3]
            rec.append(dict(signal=dates[i],strict=int(strict),eligible=lim,actual=portion,released=.5*u,
                hedge_before=before@y,hedge_after=shift@y,vol_before=np.sqrt(before@B@before),vol_after=np.sqrt(shift@B@shift),
                duration_before=before@[2.,1.],duration_after=shift@[2.,1.]))
            for k in (['C-STRICT'] if strict else ['C','C-CASH','C-TREND']):
                add=sat if k=='C-TREND' else np.zeros(6) if k=='C-CASH' else dual(i,'B-FIX')
                allsets[k].append(clip(i,v+.5*u*add))
        for k in allsets:
            if k.startswith('B'):w=q+free*dual(i,k)
            elif k.startswith('D'):
                underlying=cores[0] if 'OFF' in k else cores[.5] if k=='D-HALF' else q
                equal=np.array([.125,.125,.125,.25,.25,.125])
                w=.85*underlying+.15*(0. if 'IDLE' in k else equal if k=='D-EQUAL' else sat)
            elif k.startswith('FIVE'):w=fixed+.15*(0. if 'IDLE' in k else sat)
            else:continue
            allsets[k].append(clip(i,w))
    save('signals',signals);save('bond',rec)
    return {k:np.stack(v)for k,v in allsets.items()}

def annual(rr,save,gz):
    # 使用连续影子，先完整回放所有固定档位，再做年度选择。
    tests=[];picks=[];grid={};gs={};rows=[]
    g=training.sort_values('lambda',kind='stable')
    for _,row in g.iterrows():
        k=row.key;u=row['lambda'];v=templates[row.template]
        z=pack(first+(v-first)*u)
        grid[k]=z
        for m in ['regular','high']:
            ar,_,_=a.replay(z,m,{})
            y=a.changes(ar);gs[k,m]=y
            rows.append(dict(key=k,version=row.version,mode=m,**a.risk(y,a.win['全期'])))
    save('training_summary',rows)
    gz('training_returns',pd.DataFrame({'date':a.dates,**{k+'_'+m:v for (k,m),v in gs.items()}}))
    chosen={};binary={}
    for yr in sorted(set(a.yearmap)):
        pick='FIRST';pure='FIRST';top=top0=portion=0.;template='FIRST'
        if yr>=2014:
            b=(a.yr>=yr-5)&(a.yr<yr)
            for _,row in g.iterrows():
                k=row.key;pos=True;deltas=[]
                rec=dict(year=yr,key=k,through=a.dates[b][-1])
                for mode in ('regular','high'):
                    v=a.risk(gs[k,mode],b)
                    pos &= v['max_drawdown']<=ddcap and v['daily_es95']<=bound
                    deltas.append(v['cagr']-a.risk(rr['FIRST',mode],b)['cagr'])
                    rec.update({mode+'_'+j:v[j] for j in ['max_drawdown','daily_es95','cagr']})
                val=min(deltas);tests.append(dict(**rec,eligible=pos,score=val))
                if pos and val>top:
                    top=val;pick=k;portion=row['lambda'];template=row.template
                if pos and val>top0 and row['lambda']==1.:
                    top0=val;pure=row.template
        chosen[yr]=pick;binary[yr]=pure
        picks.append(dict(year=yr,key=pick,template=template,portion=portion,score=top,binary=pure))
    prior=read('annual_choices.csv')
    assert [binary[y] for y in prior.year]==list(prior.selected)
    save('annual',picks);save('training',tests)
    result=[]
    for i,y in enumerate(a.yearmap):
        q=orig['FIRST'][i] if chosen[y]=='FIRST' else grid[chosen[y]][i]
        w=q[:6].copy();w[4]=q[7];result.append(w)
        other=templates[binary[y]][i] if binary[y]!='FIRST' else first[i]
        assert abs(other-base['WALK'][i]).max()<1e-10
    return np.stack(result)
def risk(i,w):
    q=protect(i,w)
    return np.sqrt(q@cov[i]@q),es(view[i]@q),np.max(-scenarios@q)
def allowed(i,w,dd,mod,stress):
    # 按当日已知风险从最高允许档位向下逐一检查。
    basev,baset,bases=risk(i,first[i])
    mx=.10 if mod in ['E','E-VOL','A-MONTH','A-GATE'] else np.inf
    mt=bound if mod in ['E','E-ES','A-MONTH','A-GATE'] else np.inf
    ms={'F':.12,'F-LIMIT':.1524,'F-REL':bases}.get(stress,np.inf)
    ceiling=max(0.,1-dd/ddcap) if mod in ['E','E-DD'] else 1.
    def ok(q):
        v,t,s=risk(i,q)
        return v<=mx+1.e-12 and t<=mt+1.e-12 and s<=ms+1.e-12
    levels=[1.,0.] if mod=='A-GATE' else steps
    for k in levels:
        if k>ceiling+1e-12:continue
        goal=clip(i,first[i]+k*(w-first[i]))
        if ok(goal):return goal,k,1.,ceiling
    if mod in ['A-GATE','A-MONTH']:return first[i].copy(),0.,1.,ceiling
    # 底仓也超出时先撤全部增强，再从原底仓缩至短债
    shrink=fit(lambda c:ok(clip(i,c*first[i])))
    h=clip(i,first[i]*shrink)
    assert ok(h)
    return h,0.,shrink,ceiling
def manage(k,items,rec):
    units=np.zeros(6);nav=cash=peak=100000.;held=np.zeros(6);pending=None
    results=[];navs=[]
    for t in range(a.start-1,len(a.days)):
        if t>=a.start:
            cash*=a.op[t,6]/a.cl[t-1,6]
            if pending is not None:
                units,cash,_,_=a.st.settle(units,cash,pending,a.op[t,:6],.001)
                pending=None
            cash*=a.cl[t,6]/a.op[t,6]
            nav=units@a.cl[t,:6]+cash
            held=units*a.cl[t,:6]/nav
            peak=max(nav,peak);navs.append(nav)
        if t==len(a.days)-1:break
        if t in ind:
            i=ind[t];w,mod,stress=items[i]
            draw=1.-nav/peak
            h,part,factor,ceiling=allowed(i,w,draw,mod,stress)
            y=record(i,h);results.append(y);dbc=y[7]
            prev=risk(i,w);final=risk(i,h)
            rec.append(dict(key=k,signal=a.days[t],drawdown=draw,vol_headroom=.1-prev[0],tail_headroom=bound-prev[1],drawdown_headroom=ddcap-draw,ceiling=ceiling,portion=part,core_scale=factor,
                         prior_vol=prev[0],prior_tail=prev[1],prior_stress=prev[2],final_vol=final[0],final_tail=final[1],final_stress=final[2],risk=mod,scenario=stress))
            pending=nav*y[:6]/a.cl[t,:6]
        elif a.guard[t]!=a.guard[t-1] and dbc>0:
            pending=units.copy()
            goal=min(held[4],dbc*.5) if a.guard[t] else held[4]+max(0.,min(dbc-held[4],.30-held[4],cash/nav))
            pending[4]=goal*nav/a.cl[t,4]
    return np.stack(results),np.array(navs)
def screen_modules(rr,save):
    log=[];eligible={}
    for yr in sorted(set(a.yearmap)):
        use=[]
        if yr>=2014:
            m=(a.yr>=yr-5)&(a.yr<yr)
            for k in 'ABCDEF':
                ref='FIRST' if k in 'ABCD' else 'WALK'
                flag=True;obs=dict(year=yr,through=a.dates[m][-1],key=k,base=ref)
                for mode in ['regular','high']:
                    y=a.risk(rr[k,mode],m);b=a.risk(rr[ref,mode],m)
                    gain=y['cagr']-b['cagr']
                    if k in 'ABCD':
                        flag &= gain>1.e-12 and y['max_drawdown']<=ddcap and y['daily_es95']<=bound
                    else:
                        flag &= gain>=-.003 and y['max_drawdown']<=b['max_drawdown']+1.e-12 and y['daily_es95']<=b['daily_es95']+1.e-12
                    obs.update({mode+'_gain':gain,mode+'_dd':y['max_drawdown'],mode+'_es':y['daily_es95']})
                log.append(dict(**obs,keep=flag))
                if flag:use.append(k)
        eligible[yr]=use
    save('admission',log)
    save('admitted_years',[dict(year=y,engines=''.join(z) or 'FIRST')for y,z in eligible.items()])
    return eligible
def mix(k,panels,eligible):
    formula=[]
    for i,y in enumerate(a.yearmap):
        pick=list('ABC' if k=='TOP' else 'ABCDEF' if k=='SIX' else eligible[y])
        if k.startswith('NO-'):pick=[s for s in pick if s!=k[-1]]
        funds=[panels[h][i] for h in pick if h in 'ABCD']
        w=clip(i,np.mean(funds,axis=0)) if funds else first[i].copy()
        formula.append((w,'E' if 'E' in pick else '', 'F' if 'F' in pick else ''))
    return formula

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    def save(name,d):pd.DataFrame(d).to_csv(out/(name+'.csv'),index=False,encoding='utf-8-sig')
    def zipc(name,d):pd.DataFrame(d).to_csv(out/(name+'.csv.gz'),index=False,compression={'method':'gzip','mtime':0})
    initialize();targets={};reference=read('anchor_returns.csv');assert np.array_equal(a.dates,reference.date)
    rr={};daily={};orders=[];checks=[];main=[];goals=[];refs={}
    diagnostics=[];panels={};eligible=None
    for k in keys:
        shadow=None
        if k in anchors:
            goal=orig[k];panels[k]=base[k]
        elif k=='A':
            panels['A']=annual(rr,save,zipc)
            panels['A-HALF']=.5*(panels['WALK']+first)
            panels.update(modules(save))
            goal=pack(panels[k])
        elif k in panels:
            goal=pack(panels[k])
        else:
            if k=='TOP':eligible=screen_modules(rr,save)
            if k in ('A-MONTH','A-GATE') or k.startswith(('E','F-')) or k=='F':
                mod,stress=('',k) if k.startswith('F') else (k,'')
                items=[(w,mod,stress) for w in panels['WALK']]
            else:items=mix(k,panels,eligible)
            goal,shadow=manage(k,items,diagnostics)
        targets[k]=goal
        normal={}
        for i,t in enumerate(a.marks):
            w=goal[i,:7];hist=a.ret[t-209:t+1]
            C=a.st.covariance(hist,.25)
            rc=w*(C@w)/(w@C@w)
            assert abs(rc[[0,5]].sum()/rc[:6].sum()-goal[i,8])<2.e-9
            assert goal[i,8]<=a.limit[i]+2.e-9
            goals.append(dict(key=k,signal=a.days[t],execution=a.days[t+1],**dict(zip(sy,w)),raw_DBC=goal[i,7],stock_rc=goal[i,8],limit=a.limit[i],**dict(zip(['rc_'+s for s in sy],rc)),vol=np.sqrt(w@C@w*252),tail=es(hist@w)))
        for mode,c in a.costs.items():
            row,tx,err=a.replay(goal,mode,normal)
            y=a.changes(row);rr[k,mode]=y
            gap=None
            if k in anchors:
                gap=abs(y-reference[k+'_'+mode]).max()
                assert gap<1e-10,(k,mode,gap)
            checks.append(dict(key=k,mode=mode,balance=err,anchor=gap,gross_drift_days=((row[:,3]+row[:,8])>.65).sum()))
            if mode=='regular':
                if shadow is not None:assert np.max(abs(shadow-row[:,0]))<1.e-5
                daily[k]=row;orders.extend([[k]+z for z in tx])
                book={t:(goal[i,:6],goal[i,7]) for i,t in enumerate(a.marks)}
                backup,_,_=a.core.replay('fund',book,a.start,a.days,a.op,a.cl,a.guard)
                diff=np.max(abs(np.array([b['nav'] for b in backup])-row[:,0]))
                checks[-1]['second_replay_error']=diff
                assert diff<1.e-5
            for name,b in [('full',a.win['全期']),('since2014',a.win['2014起'])]:
                v=a.risk(y,b)
                main.append(dict(key=k,version=spec.loc[k,'version'],mode=mode,bps=c,window=name,**v,**dict(zip(sy,row[b,3:10].mean(0))),
                    stock=(row[b,3]+row[b,8]).mean(),turnover=row[b,1].sum()/yrs(a.dates[b]),fee=row[b,2].sum(),beta=np.cov(y[b],a.stocks_ret[b])[0,1]/np.var(a.stocks_ret[b],ddof=1),
                    target=v['cagr']>.10 and v['max_drawdown']<=ddcap,tail_pass=v['daily_es95']<=bound))
            if mode=='regular':print(k,' '.join(f'{main[-2][v]*100:.4f}' for v in ['cagr','max_drawdown','daily_es95','stock','GLD','IEF']),flush=True)
    save('risk_steps',diagnostics)
    save('results',main);save('targets',goals);save('checks',checks)
    save('nav',pd.DataFrame({'date':a.dates,**{k:v[:,0]for k,v in daily.items()}}))
    zipc('orders',pd.DataFrame(orders,columns=['key','signal','execution','monthly','turnover_usd','fee']+sy))
    zipc('returns',pd.DataFrame({'date':a.dates,**{k+'_'+m:v for (k,m),v in rr.items()}}))
    zipc('ledger',pd.concat([pd.DataFrame(z,columns=['nav','turnover','fee']+sy+['pnl_'+b for b in sy]).assign(date=a.dates,key=k) for k,z in daily.items()],ignore_index=True))
    analysis(out,rr,daily,main,goals,save)

def analysis(out,rr,daily,main,goals,save):
    N=keys.index('WALK')
    d=a.dates;Y=yrs(d);n=len(d);R=np.stack([rr[k,'regular'] for k in keys],1)
    log=np.log1p(R);annual=np.expm1(log.sum(0)/Y)
    stats=pd.DataFrame(main);base=stats[stats.window=='full'];g=pd.DataFrame(goals)
    z=base[base['mode']=='regular'].set_index('key')
    assert np.max(abs(annual-z.loc[keys].cagr.values))<1e-10
    walk_bad=np.argsort(R[:,N])[:int(np.ceil(.05*n))]
    spy_bad=np.argsort(a.stocks_ret)[:len(walk_bad)]
    parts=[];window=[];match=[];influence=[];tail=[];boot=[];linked=[]
    def scale(v,tgt):
        if v.std()<=tgt+1e-15:return 1.,v
        b=fit(lambda x:(a.rf+x*(v-a.rf)).std()<=tgt)
        return b,a.rf+b*(v-a.rf)
    event=pd.read_csv(root/'parent/windows.csv')
    yrs0={str(t):a.yr==t for t in np.unique(a.yr)}
    for j,k in enumerate(keys):
        v=R[:,j];rows=daily[k]
        before=np.r_[1.e5,rows[:-1,0]]
        pnl=np.c_[rows[:,10:],-rows[:,2]]/before[:,None]
        assert np.max(abs(pnl.sum(1)-v))<1.e-9
        ix=np.argsort(v)[:len(walk_bad)]
        euler=g[g.key==k][['rc_'+s for s in sy]].values
        comp=pnl*np.divide(log[:,j],v,out=np.ones(n),where=v!=0)[:,None]
        linked.append(comp)
        dd=1-np.r_[1.e5,rows[:,0]]/np.maximum.accumulate(np.r_[1.e5,rows[:,0]])
        end=np.argmax(dd);begin=np.argmax(np.r_[1.e5,rows[:end,0]])
        worst=np.c_[rows[begin:end,10:],-rows[begin:end,2]].sum(0)/before[begin]
        assert abs(worst.sum()+dd.max())<1.e-9
        for i,s in enumerate(sy+['fee']):
            parts.append(dict(key=k,asset=s,mean_weight=rows[:,3+i].mean() if i<7 else None,mean_rc=euler[:,i].mean() if i<7 else None,annual_log=comp[:,i].sum()/Y,
                    own_tail=pnl[ix,i].mean(),walk_tail=pnl[walk_bad,i].mean(),spy_tail=pnl[spy_bad,i].mean(),worst_drawdown=worst[i],stock_shock_annuity=pnl[spy_bad,i].sum()))
        same=(pnl[:,0]+pnl[:,5]<0)&(pnl[:,3]<0)&(pnl[:,4]<0)
        tail.append(dict(key=k,days=len(ix),common_loss_days=same[ix].sum(),share=v[ix][same[ix]].sum()/v[ix].sum(),walk_es=-v[walk_bad].mean(),spy_bad=v[spy_bad].mean(),bond_bad=pnl[spy_bad,1:3].mean(0).sum(),joint_worst=worse(v),active_limit=(g[g.key==k].stock_rc>=g[g.key==k].limit-1.e-8).sum()))
        for label,t in {**a.win,**yrs0}.items():
            q=a.risk(v,t)
            window.append(dict(key=k,window=label,**q,vs_WALK=log[t,j].sum()-log[t,N].sum(),vs_FIRST=log[t,j].sum()-log[t,1].sum()))
            if label in yrs0 or label in event.window.values[3:]:
                for b in [1,N]:
                    gain=log[:,j]-log[:,b]
                    influence.append(dict(key=k,ref=keys[b],kind='year' if label in yrs0 else 'event',name=label,log_delta=gain[t].sum(),ex_wealth=np.expm1(gain[~t].sum())))
        for b in [1,N]:
            tgt=min(v.std(),R[:,b].std());av,x=scale(v,tgt);aq,y=scale(R[:,b],tgt)
            assert abs(x.std()-y.std())<1.e-12
            test=a.risk(x,a.win['全期']);ref=a.risk(y,a.win['全期'])
            match.append(dict(key=k,ref=keys[b],factor=av,ref_factor=aq,**test,ref_cagr=ref['cagr'],delta=test['cagr']-ref['cagr']))
    save('sleeves',parts);save('windows',window);save('influence',influence);save('equal_vol',match);save('tail',tail)
    diffs=[]
    for j,k in enumerate(keys):
        for b in [1,N]:
            effect=(linked[j]-linked[b]).sum(0)/Y
            diffs.append(dict(key=k,ref=keys[b],**dict(zip(sy+['fee'],effect)),total=effect.sum()))
    save('attribution',diffs)
    # 资金、模拟情景与历史压力表。全部后验标签均不参与配置。
    stressrows=[];assetyears=[];ablate=[];pair=[];coverage=[]
    walks=keys.index('WALK');fp=keys.index('FIRST')
    snapshots=pd.DataFrame(goals)
    gold_prices=a.cl[a.start:,3]/a.cl[a.start-1:-1,3]
    gold_year=max(np.unique(a.yr),key=lambda y:np.log(gold_prices[a.yr==y]).sum())
    fullmask=a.win['全期']
    for j,k in enumerate(keys):
        obs=snapshots[snapshots.key==k]
        total=linked[j]
        for tag,w in [('月末目标',obs[sy].values),('收盘持仓',daily[k][:,3:10])]:
            stress_matrix=-w@scenarios.T
            for name,dmg in zip(shocks+['worst'],list(stress_matrix.T)+[stress_matrix.max(1)]):
                stressrows.append(dict(key=k,when=tag,scenario=name,avg=dmg.mean(),worst=dmg.max(),above12=int(sum(dmg>.12+1e-10)),above1524=int(sum(dmg>.1524+1e-10))))
        for y in np.unique(a.yr):
            b=a.yr==y
            assetyears.append(dict(key=k,year=y,**dict(zip(sy+['fee'],total[b].sum(0))),total=total[b].sum(),gold_fund=np.expm1(np.log(gold_prices[b]).sum())))
        for ref in ['WALK','FIRST','B-FIX','MIX','D-IDLE','D-EQUAL','FULL']:
            b=keys.index(ref)
            diff=total-linked[b]
            top=max(np.unique(a.yr),key=lambda yr:diff[a.yr==yr,3].sum())
            pair.append(dict(key=k,ref=ref,ann_difference=annual[j]-annual[b],annual_log=diff.sum()/Y,
                gold_log=diff[:,3].sum()/Y,best_gold_year=top,drop_best_gold_year=diff[a.yr!=top].sum(),
                fund_best_year=gold_year,drop_fund_best_year=diff[a.yr!=gold_year].sum(),pre2022=diff[a.yr<2022].sum(),since2022=diff[a.yr>=2022].sum(),
                ex_2022=diff[a.yr!=2022].sum(),delta_annual20=base[(base.key==k)&(base['mode']=='high')].cagr.iloc[0]-base[(base.key==ref)&(base['mode']=='high')].cagr.iloc[0]))
        z0=z.loc[k];idxrisk=obs['tail'].to_numpy()
        coverage.append(dict(key=k,months=len(obs),pct_stock_rc_limit=np.mean(obs.stock_rc>=obs.limit-2e-8),above_es=sum(idxrisk>bound+1.e-10),above_vol=sum(obs.vol>.1+1.e-10),
            stock_avg=z0.stock,remaining_bill=z0.BIL,stock_drift_over_65=int(np.sum(daily[k][:,3]+daily[k][:,8]>.65)),
            metrics_pass=bool(z0.sharpe>=1 and z0.sortino>=1.4 and z0.calmar>=.75),
            spy_gap=.11369306968428854-z0.cagr,final_metrics_pass=bool(z0.cagr>=.11369306968428854 and z0.sharpe>=1.1 and z0.sortino>=1.6 and z0.calmar>=.8 and z0.tail_pass and z0.max_drawdown<=ddcap)))
    for module in 'ABCDEF':
        b=keys.index('NO-'+module);j=keys.index('MIX')
        for mode in a.costs:
            both=rr['MIX',mode];less=rr['NO-'+module,mode]
            m1=a.risk(both,fullmask);m2=a.risk(less,fullmask)
            ablate.append(dict(module=module,mode=mode,annual_log=(np.log1p(both)-np.log1p(less)).sum()/Y,
                    cagr_difference=m1['cagr']-m2['cagr'],dd_difference=m1['max_drawdown']-m2['max_drawdown'],es_difference=m1['daily_es95']-m2['daily_es95']))
    save('shock',stressrows);save('leg_years',assetyears);save('ablation',ablate);save('pairs',pair);save('coverage',coverage)
    impact=pd.DataFrame(influence)
    for span in [21,63,126]:
        rng=np.random.default_rng(3103);length=np.minimum(span,n-np.arange(0,n,span))
        c=np.vstack([np.zeros(len(keys)),np.tile(log,(2,1)).cumsum(0)])
        dist=[]
        for _ in range(100):
            q=rng.integers(n,size=(100,len(length)))
            dist.append(np.expm1((c[q+length]-c[q]).sum(axis=1)/Y))
        sim=np.vstack(dist)
        radius=np.quantile(np.maximum.reduce([abs((sim[:,4:]-sim[:,[b]])-(annual[4:]-annual[b])).max(1) for b in [1,N]]),.95)
        for b in [1,N]:
            for j,k in enumerate(keys[4:],4):
                pair=sim[:,j]-sim[:,b];delta=annual[j]-annual[b]
                lo,hi=np.quantile(pair,[.025,.975])
                boot.append(dict(key=k,ref=keys[b],block=span,delta=delta,lo=lo,hi=hi,corrected_lo=delta-radius,corrected_hi=delta+radius,positive=(pair>0).mean()))
    save('bootstrap',boot)
    def worst_leave(k,kind):
        A=impact[(impact.key==k)&(impact['ref']=='WALK')&(impact.kind==kind)].nlargest(1,'log_delta').iloc[0]
        return A['name'],A.ex_wealth
    score=[]
    for j,k in enumerate(keys):
        best,remain=worst_leave(k,'year');stress,res=worst_leave(k,'event')
        q=z.loc[k]
        low=next((m['corrected_lo'] for m in boot if m['key']==k and m['ref']=='WALK' and m['block']==63),None)
        eq=next(m['delta'] for m in match if m['key']==k and m['ref']=='WALK')
        robust=True
        for mode in ['high','shares','weight']:
            p=base[base['mode']==mode].set_index('key')
            robust &= (p.loc[k,'max_drawdown']<=ddcap and p.loc[k,'cagr']>p.loc['WALK','cagr'])
        pos=sum((log[mask,j]-log[mask,N]).sum()>0 for mask in [a.win['2008-15'],a.win['2016-20'],a.win['2021起']])
        stable=bool(k not in ("TOP","SIX") and q.target and q.tail_pass and robust and remain>0 and res>0 and pos>=2 and low and low>0 and eq>0)
        h=dict(key=k,name=spec.loc[k,'name'],version=spec.loc[k,'version'],terminal=daily[k][-1,0],target=q.target,tail_pass=q.tail_pass,stable=stable)
        for col in ['cagr','max_drawdown','sortino','calmar','sharpe','daily_es95','beta','stock','BIL','volatility','turnover']:
            h[col]=q[col]
            for b in anchors:h['vs_'+b+'_'+col]=q[col]-z.loc[b,col]
        score.append(dict(**h,positive_windows=pos,pressure=robust,eq_vol_vs_walk=eq,year=best,ex_year=remain,event=stress,ex_event=res,lower=low))
    save('screen',score)
    print('complete',len(score),'target',sum(y['target']for y in score),'stable',sum(y['stable']for y in score))
def worse(v):
    return v.min()
if __name__=='__main__':
    c=argparse.ArgumentParser()
    c.add_argument('--out',type=Path,default=root/'replay')
    run(c.parse_args().out)

