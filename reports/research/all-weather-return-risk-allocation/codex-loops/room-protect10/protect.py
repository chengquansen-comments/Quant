"""PR10: independent shadow signals, funding, risk accounting and ten closed loops."""
from pathlib import Path
import argparse,hashlib,json,sys
from datetime import date
import numpy as np, pandas as pd
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'parent'))
import experiment as a
import boost,five
V=pd.read_csv(root/'versions.csv').set_index('key')
keys=V.index.tolist();anchors=keys[:4]
SY=a.names;EQ=[0,5];groups=[EQ,[1,2],[3],[4]]
bound=.0125856;costs=a.costs
def read(f):return pd.read_csv(f,float_precision='round_trip')
def save(path,x):pd.DataFrame(x).to_csv(path,index=False,encoding='utf-8-sig')
def gz(path,x):pd.DataFrame(x).to_csv(path,index=False,compression={'method':'gzip','mtime':0})
def years(d):return ((date.fromisoformat(str(d[-1]))-date.fromisoformat(str(d[0]))).days+1)/365.2425
def fit(ok):
    if ok(1.):return 1.
    if not ok(0.):return 0.
    l,h=0.,1.
    for _ in range(35):
        m=(l+h)/2
        if ok(m):l=m
        else:h=m
    return l
def close6(q):return np.r_[q,1-q.sum()]
def rc(t,w):
    g=w*(cov[t]@w)
    return (g[0]+g[5])/g[:6].sum() if w[:6].sum()>1.e-12 else 0.
def clamp(t,w):
    j=which[t]
    q=w.copy()
    assert q.min()>=-1e-9 and abs(q.sum()-1)<1e-8
    def ok(s):
        v=q.copy();v[EQ]*=s;v[6]=1.-v[:6].sum()
        return rc(t,v)<=a.limit[j]+1e-10
    if not ok(1.):
        v=fit(ok);q[EQ]*=v;q[6]=1.-q[:6].sum()
    return q
def norm(x):return x/x.sum() if x.sum()>0 else x*0.
def guards(fast,slow,confirm):
    g=np.stack([a.st.commodity_guard(X[:,j],(fast,slow))for j in range(6)],1)
    g[:,4]|=a.guard
    if confirm>1:
        g=pd.DataFrame(g).rolling(confirm,min_periods=1).max().to_numpy().astype(bool)
    return g
def init(out):
    global X,R,days,times,dates,marks,which,cov,ref,Q,raw,neutral,flags,stockdir,history,mon,idx,week,avgtr,signals,scales,series,shadowdd,trigger
    for f,h in json.loads((root/'freeze.json').read_text()).items():
        assert hashlib.sha256((root/f).read_bytes()).hexdigest()==h,f
    a.build()
    X=a.cl;R=a.ret;days=a.days;dates=a.dates;marks=a.marks
    times=range(a.start-1,len(X)-1);which=np.searchsorted(marks,np.arange(len(X)),side='right')-1
    mon=set(marks);idx={t:i for i,t in enumerate(marks)}
    week=set(t for t in times if date.fromisoformat(days[t]).isocalendar()[:2]!=date.fromisoformat(days[t+1]).isocalendar()[:2])
    ref=read(root/'ref_returns.csv');assert np.array_equal(ref.date,dates)
    tg=read(root/'ref_targets.csv')
    Q={k:tg[tg.key==k][SY+['raw_DBC','stock_rc','limit']].values for k in anchors}
    for k in anchors:
        normal={}
        for md in costs:
            q,_,err=a.replay(Q[k],md,normal)
            assert abs(a.changes(q)-ref[k+'_'+md]).max()<1.e-10
    raw={k:x[:,:6].copy() for k,x in Q.items()}
    for k in anchors:raw[k][:,4]=Q[k][:,7]
    history=boost.compute()
    save(out/'counterfactuals.csv',history)
    neutral={}
    for mode in ['off','full']:
        u=raw['WALK'].copy()
        for j,leg in enumerate(boost.LEGS):
            b=history[history.leg==leg];assert np.array_equal(b.signal,np.array(days)[marks])
            for h in (EQ if j==0 else [j]):
                u[:,h]=np.minimum(raw['WALK'][:,h],b[mode+'_'+SY[h]].values)
        neutral[mode]=u
    cov=np.zeros((len(X),7,7))
    for t in times:cov[t]=a.st.covariance(R[t-209:t+1],.25)*252
    flags={cfg:guards(*cfg)for cfg in [(20,120,1),(20,120,2),(20,120,3),(20,120,5),(15,100,3),(25,140,3)]}
    scores={}
    for n in [63,126,252]:
        ar=np.zeros_like(X)
        ar[n:]=np.log(X[n:]/X[:-n])
        scores[n]=ar[:,:6]-ar[:,[6]]
    scores[0]=(scores[63]+scores[126]+scores[252])/3
    signals=scores
    avgtr=pd.DataFrame(R[:,:6]).rolling(63).std().values*np.sqrt(252)
    series=np.r_[1.,np.cumprod(1+ref.L02c_regular.to_numpy())]
    shadowdd=1-series/np.maximum.accumulate(series)
    trigger={}
    for n in [10,20,30]:
        r=pd.Series(ref.L02c_regular)
        trigger[n]=np.r_[np.nan,np.sqrt(r.clip(upper=0.).pow(2).rolling(n).mean()*504)]
    trigger['total']=np.r_[np.nan,pd.Series(ref.L02c_regular).rolling(20).std().values*np.sqrt(252)]
    scales={}
def asset_version(k):
    if k in ['P09','P09b','P09c','P09d']:return 'P02'
    if k=='P09a':return 'P01'
    if k.startswith(('P01','P02','P03','P04')):return k
    return ''
def parameter(k):
    return {'P04':(20,120,3),'P04a':(20,120,2),'P04b':(20,120,5),'P04c':(15,100,3),'P04d':(25,140,3)}.get(k,(20,120,1))
def status(k,t):
    u=flags[parameter(k)][t].copy()
    if k=='P01a':u[[0,1,2,3,5]]=False
    return u
def allocation(k,t,scoreday):
    # Pre-guard target, reserve only the actual proceeds, not the DBC buyback amount.
    i=which[t];core=raw['L02c'][i].copy()
    protected=status(k,t) if k else np.zeros(6,bool)
    cap=neutral['off' if k=='P01b' else 'full'][i]
    if k=='P01d':protected[:]=False
    limit=core.copy()
    limit[protected]=np.minimum(core[protected],cap[protected])
    orig=a.st.protected(core,a.guard[t],.5)
    cut=a.st.protected(limit,a.guard[t],.5)
    released=orig[:6]-cut[:6]
    nominal=released.copy()
    clean=clamp(t,cut)
    source=clamp(t,orig)
    # 同一时点旧目标先接受当日协方差上限。已被上限收回的部分无权再次转出。
    released=np.minimum(nominal,(source[:6]-cut[:6]).clip(min=0))
    released*=min(1.,max(0.,clean[6]-source[6])/max(1e-18,released.sum()))
    retained=np.minimum(released,(source[:6]-a.st.protected(raw['WALK'][i],a.guard[t],.5)[:6]).clip(min=0))
    cash=released.sum()
    upper=source@cov[t]@source
    bottom=clean@cov[t]@clean
    freed=max(0.,upper-bottom)
    transfer=np.zeros(6);eligible=[];winners=[]
    if cash>1.e-10 and k and not k.startswith('P01'):
        horizon=({'P03a':63,'P03b':252}.get(k,126) if k.startswith('P03') else 0)
        ex=signals[horizon][scoreday];std=avgtr[scoreday]
        score=ex/std if k.startswith('P03') else ex
        ok=(ex>0)&~protected
        if a.guard[t]:ok[4]=False
        eligible=[max([j for j in g if ok[j]],key=lambda j:score[j]) for g in groups if ok[g].any()]
        count={'P02a':1,'P02b':4,'P03c':4}.get(k,2)
        winners=sorted(eligible,key=lambda j:-score[j])[:count]
        if winners and (freed>1.e-16 or k=='P02c'):
            direction=np.zeros(6)
            direction[winners]=(score[winners] if k.startswith('P03') else 1.)/std[winners]
            direction=norm(direction)
            # 受限接收组先封顶，余款只在已选合格组间继续分配。
            proposed=np.zeros(6)
            for _ in range(5):
                if direction.sum()<=1.e-12 or cash-proposed.sum()<=1.e-12:break
                inc=(cash-proposed.sum())*norm(direction)
                for group,ceiling in zip(groups,[.65,.65,.30,.30]):
                    v=inc[group].sum()
                    room=max(0.,ceiling-clean[group].sum()-proposed[group].sum())
                    if v>room:
                        inc[group]*=room/v
                        direction[group]=0.
                proposed+=inc
            change=np.r_[proposed,-proposed.sum()]
            def feasible(c):
                q=clean+change*c
                return (rc(t,q)<=a.limit[i]+2.e-10 and (k=='P02c' or q@cov[t]@q<=upper+1.e-15))
            transfer=fit(feasible)*change[:6]
    w=close6(clean[:6]+transfer)
    assert not np.any(transfer[protected]>1e-10)
    assert transfer.sum()<=max(0.,clean[6]-source[6])+1.e-9 and transfer.sum()<=cash+1.e-9 and w.min()>-1e-9
    use=w@cov[t]@w-bottom
    if k!='P02c':assert use<=freed+1.e-12
    predbc=limit[4]+transfer[4]
    row=dict(protected=' '.join(np.array(SY[:6])[protected]),eligible=' '.join(SY[j]for j in eligible),
        winners=' '.join(SY[j]for j in winners),nominal=nominal.sum(),capacity=max(0.,clean[6]-source[6]),cash=cash,momentum=cash-retained.sum(),delayed=retained.sum(),
        equity_clamp=clean[-1]-cut[-1],sent=transfer.sum(),cash_left=cash-transfer.sum(),base_var=upper,removed_var=bottom,release_var=freed,net_var_used=use,
        **dict(zip(['out_'+v for v in SY[:6]],released)),**dict(zip(['in_'+v for v in SY[:6]],transfer)))
    return w,predbc,row

def rtype(k):
    if k=='P09e' or k=='P09d' or k.endswith(('05f','06d','07d','08c')):return ''
    return {'P09':'P05','P09a':'P05','P09b':'P07','P09c':'P08','P05e':'P05'}.get(k,k if k.startswith(('P05','P06','P07','P08')) else '')
def risk_step(k,t,nav,peak,st):
    n=t-(a.start-1)
    level=st['level'];last=level
    if k=='P05a' and t not in week or k=='P05b' and t not in mon:return level
    if k.startswith('P06'):
        if n<10:return level
        change=series[n]/series[n-5]-1
        shock=change<-{'P06a':.02,'P06b':.04}.get(k,.03)
        st['shock']=st['shock']+1 if shock else 0
        st['clear']=st['clear']+1 if not shock else 0
        st['up']=st['up']+1 if not shock and series[n]>series[n-10] else 0
        if shock:level=max(level,1+int(st['shock']>=3))
        elif (st['clear']>=5 if k=='P06c' else st['up']>=2) and level:
            level-=1;st['up']=st['clear']=0
    else:
        if k.startswith('P05'):
            value=shadowdd[n];ls=np.array([.04,.06,.08])+{'P05c':-.01,'P05d':.01}.get(k,0.)
        elif k.startswith('P07'):
            value=trigger[{'P07a':10,'P07b':30,'P07c':'total'}.get(k,20)][n]
            if not np.isfinite(value):return level
            ls=np.array([.08,.10,.12])
        else:
            value=shadowdd[n] if k=='P08a' else 1-nav/peak
            ls=np.array([.025,.05,.075])
        if level==0:st['trough']=value
        st['trough']=max(st['trough'],value)
        target=int(sum(value>=ls))
        if target>level:
            level+=1;st['clear']=0
        elif level:
            may=value<=ls[level-1]-.01
            if k=='P08b':may=value<=.5*st['trough']
            st['clear']=st['clear']+1 if may else 0
            if st['clear']>=2:level-=1;st['clear']=0
        else:st['clear']=0
    st['level']=level
    return level
def selection(k,rr,plans,choices,training):
    look={'P10a':3,'P10b':7}.get(k,5)
    menu=['P%02d'%j for j in range(1,10)]
    if k!='P10c':menu=['WALK','L02c','L01']+menu
    schedule={};picks={}
    for yr in sorted(set(a.yearmap)):
        win='L01';top=-np.inf;admissible=0
        if yr>=2009+look:
            ix=(a.yr>=yr-look)&(a.yr<yr)
            for route in menu:
                row=dict(key=k,year=yr,source=route,first=dates[ix][0],last=dates[ix][-1])
                ok=True;gains=[]
                for m in ['regular','high']:
                    v=a.risk(rr[route,m],ix)
                    ok &= v['max_drawdown']<=.1 and v['daily_es95']<=bound
                    gains.append(v['cagr'])
                    row.update({m+'_'+j:v[j]for j in ['cagr','max_drawdown','daily_es95']})
                training.append(dict(**row,eligible=int(ok),score=min(gains)))
                if ok:
                    admissible+=1
                    if min(gains)>top:win=route;top=min(gains)
        picks[yr]=win
        choices.append(dict(key=k,year=yr,lookback=look,selected=win,eligible=admissible,fallback=int(admissible==0)))
    for t in times:
        src=picks[a.yearmap[which[t]]]
        if t in plans[src]:schedule[t]=plans[src][t]
    return schedule
def mode_plan(k,rr,plans,choices,training):
    if k in anchors:return {t:(q[:7],q[7],1.,k) for t,q in zip(marks,Q[k])}
    if k.startswith('P10'):return selection(k,rr,plans,choices,training)
    return None
def simulate(k,mode,plan,fixed,match,log,states):
    rate=costs[mode]/1e4;lag=1 if mode not in ['shares','weight'] else 2
    book=np.zeros(6);bill=nav=peak=1.e5;pending={};orders=[];rows=np.zeros((len(dates),17))
    mplan={} if plan is None else plan
    dyn=plan is None
    module=asset_version(k);risk=rtype(k)
    last_status=None;last_level=0;scoreday=None
    state=dict(level=0,up=0,shock=0,clear=0,trough=0.)
    maxgap=0.;scaled_orders=0
    for t in range(a.start-1,len(X)):
        if t>=a.start:
            old=nav;px=a.op[t,:6];close=X[t,:6]
            overnight=bill*(a.op[t,6]/X[t-1,6]-1.)
            bill+=overnight
            pnl=book*(px-X[t-1,:6]);tr=fee=0.
            if t in pending:
                sig,kind,weight,units=pending.pop(t)
                if mode=='weight':units=old*weight/X[t-1,:6]
                if kind=='guard':
                    q=book.copy();q[4]=units[4];units=q
                elif mode=='shares':units=fixed[sig]
                held,bill,tr,fee=a.st.settle(book,bill,units,px,rate)
                flow=(held-book)*px
                assert abs(tr-abs(flow).sum()-abs(flow.sum()))<1.e-7
                if kind=='guard':assert np.abs(np.delete(flow,4)).max()<1e-10
                scaled_orders+=int(np.max((units-held)*px)>1e-6)
                orders.append([k,mode,days[sig],days[t],kind,int(kind=='month'),tr,fee,*flow,-flow.sum(),*units])
                book=held
            pnl+=book*(close-px)
            intraday=bill*(X[t,6]/a.op[t,6]-1.);bill+=intraday
            values=book*close
            nav=bill+values.sum();peak=max(peak,nav)
            maxgap=max(maxgap,abs(nav-old-pnl.sum()-overnight-intraday+fee))
            assert nav>0 and bill>=0 and book.min()>=0 and maxgap<1.e-7
            row=rows[t-a.start]
            row[:3]=nav,fee,tr/old;row[3:9]=values/nav;row[9]=bill/nav;row[10:16]=pnl;row[16]=overnight+intraday
        if t+lag>=len(X):continue
        if dyn:
            changed=False
            if module:
                flag=status(module,t)
                changed=module!='P01c' and (last_status is None or np.any(flag!=last_status) or a.guard[t]!=a.guard[t-1])
                last_status=flag
            lvl=risk_step(risk,t,nav,peak,state) if risk else 0
            scale=(1.-.25*lvl) if k!='P05e' else 1.
            scale*=match
            if risk:states.append([k,days[t],shadowdd[t-a.start+1],1.-nav/peak,last_level,lvl,scale])
            if t in mon or changed:scoreday=t
            if t in mon or changed or lvl!=last_level:
                w,dbc,obs=allocation(module,t,scoreday)
                w=clamp(t,close6(w[:6]*scale));dbc*=scale
                if module:log.append(dict(key=k,signal=days[t],AssetEvent=int(changed),scale=scale,**obs))
                mplan[t]=(w,dbc,scale,k)
            last_level=lvl
        if t in mplan:
            goal,rawdbc,scale,src=mplan[t]
            assert goal.min()>=-1e-9 and abs(goal.sum()-1)<1e-9 and goal[6]+goal[4]>=rawdbc-1e-8
            assert rc(t,goal)<=a.limit[which[t]]+2e-9
            wanted=nav*goal[:6]/X[t,:6]
            if mode=='regular':fixed[t]=wanted.copy()
            pending[t+lag]=(t,'month' if t in mon else 'event',goal[:6].copy(),wanted)
        elif rawdbc>0 and a.guard[t]!=a.guard[t-1]:
            w=values/nav
            if a.guard[t]:w[4]=min(w[4],rawdbc*.5)
            else:w[4]+=max(0.,min(rawdbc-w[4],.3-w[4],bill/nav))
            q=book.copy();q[4]=nav*w[4]/X[t,4]
            pending[t+lag]=(t,'guard',w,q)
    return rows,orders,mplan,maxgap,scaled_orders

def review(k,rr,ledger,signal):
    q=ledger[k];r=rr[k,'regular'];ref0=rr['WALK','regular']
    nav=np.r_[1.,np.cumprod(1+r)]
    _,_,_,_,ids,gain=next(five.markets(X,a.start-1,len(dates)))
    success=gain>0
    stats=five.wood(nav,ids,success,None)[0]
    stats.update(five.underwater(nav,np.array(days[a.start-1:]),k,'regular',[]))
    stats.update(key=k,loop=int(V.loc[k,'loop']),up=r[ref0>0].sum()/ref0[ref0>0].sum(),down=r[ref0<0].sum()/ref0[ref0<0].sum(),es=five.es95(r),
        turnover=q[:,2].sum()/years(dates),BIL=q[:,9].mean(),cagr=signal['cagr'],max_drawdown=signal['max_drawdown'])
    return stats
def run(out):
    out.mkdir(exist_ok=True,parents=True);init(out)
    rr={};ledger={};plans={};stages=[];choices=[];orders=[];log=[];states=[];info=[];tg=[];checks=[];reviews=[]
    for k,row in V.iterrows():
        loop=int(row['loop'])
        plan=mode_plan(k,rr,plans,choices,stages);fixed={}
        match={'P09d':.70,'P09e':.70}.get(k,1.)
        if row.role=='posthoc':match=(1-ledger[k[:3]][:,9].mean())/(1-ledger['L02c'][:,9].mean())
        assert match<=1.+1.e-8
        for mode,bps in costs.items():
            data,tx,plan,err,scaled_orders=simulate(k,mode,plan,fixed,match,log,states)
            v=a.changes(data)
            rr[k,mode]=v
            gap=None
            if k in anchors:
                gap=abs(v-ref[k+'_'+mode].values).max()
                assert gap<1.e-10,(k,mode,gap)
            orders+=tx
            checks.append(dict(key=k,mode=mode,anchor_error=gap,balance_error=err,orders=len(tx),scaled_orders=scaled_orders,
               stock_drift=int(sum(data[:,3]+data[:,8]>.65000001)),stock_peak=max(data[:,3]+data[:,8])))
            if mode=='regular':
                ledger[k]=data;plans[k]=plan
                assert len([t for t in plan if t in mon])==222
                for t,(w,dbc,frac,fromkey) in plan.items():
                    var=w*(cov[t]@w)
                    tg.append(dict(key=k,signal=days[t],execution=days[t+1],monthly=int(t in mon),source=fromkey,scale=frac,
                        **dict(zip(SY,w)),raw_DBC=dbc,stock_rc=rc(t,w),limit=a.limit[which[t]],vol=np.sqrt(var.sum()),**dict(zip(['rc_'+s for s in SY],var/var.sum()))))
            for label,ix in [('full',a.win['全期']),('since2014',a.win['2014起'])]:
                metrics=a.risk(v,ix)
                info.append(dict(key=k,name=row['name'],version=row.version,role=row.role,loop=loop,mode=mode,bps=bps,window=label,**metrics,
                    stock=data[ix,3].mean()+data[ix,8].mean(),**dict(zip(SY,data[ix,3:10].mean(0))),
                    turnover=data[ix,2].sum()/years(dates[ix]),fee=data[ix,1].sum(),beta=np.cov(v[ix],a.stocks_ret[ix])[0,1]/np.var(a.stocks_ret[ix],ddof=1),
                    target=metrics['cagr']>=.15 and metrics['max_drawdown']<=.10,tail_pass=metrics['daily_es95']<=bound))
        print(k,*['%.4f'%(info[-10][c]*100) for c in ['cagr','max_drawdown','daily_es95']],len(plan),flush=True)
        if loop and k==V[V['loop']==loop].index[-1]:
            key='P%02d'%loop
            check=next(z for z in info if z['key']==key and z['mode']=='regular' and z['window']=='full')
            x=review(key,rr,ledger,check);reviews.append(x)
            print('Review',loop,*['%.3f'%(x[c]*100) for c in ['wood5','up','ulcer','es','turnover']],flush=True)
            save(out/'checkpoints.csv',reviews);save(out/'results.csv',info)
    save(out/'training.csv',stages);save(out/'selection.csv',choices);save(out/'checks.csv',checks)
    save(out/'targets.csv',tg);save(out/'transfer.csv',log)
    gz(out/'states.csv.gz',pd.DataFrame(states,columns='key decision shadow_dd own_dd old_level new_level scale'.split()))
    save(out/'nav.csv',pd.DataFrame({'date':dates,**{k:v[:,0]for k,v in ledger.items()}}))
    gz(out/'ledger.csv.gz',pd.concat([pd.DataFrame(v,columns=['nav','fee','turnover']+SY+['pnl_'+s for s in SY]).assign(key=k,date=dates)for k,v in ledger.items()],ignore_index=True))
    gz(out/'returns.csv.gz',pd.DataFrame({'date':dates,**{k+'_'+m:v for (k,m),v in rr.items()}}))
    gz(out/'orders.csv.gz',pd.DataFrame(orders,columns='key mode signal execution kind monthly turnover_usd fee'.split()+SY+['req_'+s for s in SY[:6]]))
if __name__=='__main__':
    cmd=argparse.ArgumentParser();cmd.add_argument('--out',type=Path,default=root/'replay');run(cmd.parse_args().out)

