"""SH5: independent shadow signals, funding, risk accounting and ten closed loops."""
from pathlib import Path
import argparse,hashlib,json,sys
from datetime import date
import numpy as np, pandas as pd
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'parent'))
import experiment as a
import five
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
def init(out):
    global X,R,days,times,dates,marks,which,cov,ref,Q,raw,golden,mon,idx,week,avgtr,signals,scales,series,shadowdd,trigger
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
    cov=np.zeros((len(X),7,7))
    for t in times:cov[t]=a.st.covariance(R[t-209:t+1],.25)*252
    series=np.r_[1.,np.cumprod(1+ref.L02c_regular.to_numpy())]
    shadowdd=1-series/np.maximum.accumulate(series)

    trigger={'total':np.r_[np.nan,pd.Series(ref.L02c_regular).rolling(20).std().values*np.sqrt(252)],
             'sigma':np.r_[np.nan,pd.Series(ref.L02c_regular).rolling(63).std().shift(5).values*np.sqrt(5)]}
    golden=read(root/'pr10.csv.gz')
    assert np.array_equal(golden.date,dates)

def allocation(k,t,scale,actual,lv,prev):
    core=raw['L02c'][which[t]]
    original=clamp(t,a.st.protected(core.copy(),a.guard[t],.5))
    rawdbc=core[4]*scale
    w=close6(original[:6])
    target=clamp(t,close6(w[:6]*scale))
    if t not in mon and (k=='S06' or (k=='S06a' and lv>prev) or (k=='S06b' and lv<prev)):
        q=norm(actual)*target[:6].sum()
        for leg,lim in zip(groups,[.65,.65,.30,target[4]]):
            amt=q[leg].sum()
            if amt>lim:q[leg]*=lim/amt
        # 把保护前预留的商品恢复资金锁在 BIL
        other=[0,1,2,3,5]
        if q[other].sum()>1.-rawdbc:
            q[other]*=(1.-rawdbc)/q[other].sum()
        target=clamp(t,close6(q))
    return target,rawdbc

def risk_step(k,t,nav,peak,st):
    n=t-(a.start-1)
    level=st['level']
    if k in ('P06d','S09c'):return 0
    if k=='P07c':
        value=trigger['total'][n]
        if not np.isfinite(value):return level
        ls=np.array([.08,.10,.12])
        target=int(sum(value>=ls))
        if target>level:
            level+=1;st['clear']=0
        elif level:
            may=value<=ls[level-1]-.01
            st['clear']=st['clear']+1 if may else 0
            if st['clear']>=2:level-=1;st['clear']=0
        else:st['clear']=0
        st['level']=level
        return level
    if n<10:return level
    day={'S02':4,'S02a':3,'S02b':6,'S02c':7}.get(k,5)
    threshold={'P06a':.02,'P06b':.04,'S02d':.025,'S02e':.035}.get(k,.03)*np.sqrt(day/5)
    if k.startswith('S03') and np.isfinite(trigger['sigma'][n]):
        threshold=np.clip(trigger['sigma'][n]*{'S03a':2.,'S03b':3.}.get(k,2.5),.02,.04)
    shock=k!='S08c' and series[n]/series[n-day]-1 < -threshold
    slow=(k.startswith('S08') or k=='S09e') and n>=20 and series[n]/series[n-20]-1 < -{'S08a':.04,'S08b':.06}.get(k,.05)
    st['shock']=st['shock']+1 if shock else 0
    st['slow']=st.get('slow',0)+1 if slow else 0
    alert=shock or st['slow']>=2
    deep=st['shock']>=3 or st['slow']>=3
    if alert and not level:st['entry']=st['low']=series[n]
    if deep:
        prev={'S04':series[n-2],'S04a':series[n-1],'S04b':st['entry'],'S04c':st['low']}.get(k)
        if prev is not None:deep=series[n]<prev
    if level:st['low']=min(st['low'],series[n])
    span={'S05':5,'S05a':3,'S05b':7,'S05c':15,'S05d':5,'S08d':5}.get(k,10)
    st['clear']=st['clear']+1 if not alert else 0
    st['up']=st['up']+1 if not alert and n>=span and series[n]>series[n-span] else 0
    if alert:
        level=max(level,1+int(deep and k!='S01'))
    elif level and (st['clear']>=5 if k=='P06c' else st['up']>=(3 if k=='S05d' else 2)):
        may=True
        if level==1:
            if k in ['S07','S07a','S07b','S08e']:
                fraction={'S07a':.5,'S07b':.75}.get(k,1.)
                may=series[n]>=st['low']+(st['entry']-st['low'])*fraction
            if k in ['S07c','S07d']:may=shadowdd[n]<(.06 if k=='S07c' else .08)
        if may:
            level-=1;st['up']=st['clear']=0
    st['level']=level
    return level
def selection(k,rr,plans,choices,training):
    look={'S10a':3,'S10b':7}.get(k,5)
    menu=['P06','P07c']+['S%02d'%j for j in range(1,10)]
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
    if k.startswith('S10'):return selection(k,rr,plans,choices,training)
    return None
def simulate(k,mode,plan,fixed,match,log,states):
    rate=costs[mode]/1e4;lag=1 if mode not in ['shares','weight'] else 2
    book=np.zeros(6);bill=nav=peak=1.e5;pending={};orders=[];rows=np.zeros((len(dates),17))
    mplan={} if plan is None else plan
    dyn=plan is None
    risk=k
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
            lvl=risk_step(k,t,nav,peak,state)
            base=({'S09a':.75,'S09b':.85}.get(k,.8) if k.startswith('S09') else 1.)
            cut={'S01a':.15,'S01b':.30,'SHAM':0.,'S09d':0.}.get(k,.25)
            scale=base*(1.-cut*lvl)*match
            states.append([k,days[t],shadowdd[t-a.start+1],1.-nav/peak,last_level,lvl,scale])
            if t in mon or lvl!=last_level:
                w,dbc=allocation(k,t,scale,None if t in mon else values/nav,lvl,last_level)
                mplan[t]=(w,dbc,scale,k)
            last_level=lvl
        elif mode=='regular' and k.startswith('S10'):
            if t in mplan:
                _,_,scale,src=mplan[t]
                lvl=0 if src=='L01' else state_lookup[src,days[t]]
            states.append([k,days[t],shadowdd[t-a.start+1],1.-nav/peak,last_level,lvl,scale])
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
    global state_lookup
    rr={};ledger={};plans={};stages=[];choices=[];orders=[];log=[];states=[];info=[];tg=[];checks=[];reviews=[]
    for k,row in V.iterrows():
        loop=int(row['loop'])
        plan=mode_plan(k,rr,plans,choices,stages);fixed={}
        if k=='S10':state_lookup={(s[0],s[1]):s[5] for s in states}
        match=1.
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
            if k+'_'+mode in golden:
                gap=abs(v-golden[k+'_'+mode].values).max()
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
            key='S%02d'%loop
            check=next(z for z in info if z['key']==key and z['mode']=='regular' and z['window']=='full')
            x=review(key,rr,ledger,check);reviews.append(x)
            print('Review',loop,*['%.3f'%(x[c]*100) for c in ['wood5','up','ulcer','es','turnover']],flush=True)
            save(out/'checkpoints.csv',reviews);save(out/'results.csv',info)
    save(out/'training.csv',stages);save(out/'selection.csv',choices);save(out/'checks.csv',checks)
    save(out/'targets.csv',tg)
    gz(out/'states.csv.gz',pd.DataFrame(states,columns='key decision shadow_dd own_dd old_level new_level scale'.split()))
    save(out/'nav.csv',pd.DataFrame({'date':dates,**{k:v[:,0]for k,v in ledger.items()}}))
    gz(out/'ledger.csv.gz',pd.concat([pd.DataFrame(v,columns=['nav','fee','turnover']+SY+['pnl_'+s for s in SY]).assign(key=k,date=dates)for k,v in ledger.items()],ignore_index=True))
    gz(out/'returns.csv.gz',pd.DataFrame({'date':dates,**{k+'_'+m:v for (k,m),v in rr.items()}}))
    gz(out/'orders.csv.gz',pd.DataFrame(orders,columns='key mode signal execution kind monthly turnover_usd fee'.split()+SY+['req_'+s for s in SY[:6]]))
if __name__=='__main__':
    cmd=argparse.ArgumentParser();cmd.add_argument('--out',type=Path,default=root/'replay');run(cmd.parse_args().out)

