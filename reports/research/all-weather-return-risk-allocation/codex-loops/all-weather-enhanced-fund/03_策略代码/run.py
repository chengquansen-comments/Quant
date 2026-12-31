"""全天候增强基金课程版。冻结的月末决策和日频保护，读取本地数据，不连接券商。"""
import argparse,hashlib,json,sys
import numpy as np,pandas as pd
from pathlib import Path
from datetime import date
import portfolio as a,carry,yearly,engine
from decimal import Decimal as D
root=Path(__file__).resolve().parent
SY=a.names;EQ=[0,5];costs=a.costs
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
def execute(k,mode,mplan,fixed):
    X,days,dates=a.cl,a.days,a.dates
    rate=costs[mode]/1e4;lag=1 if mode not in ['shares','weight'] else 2
    book=np.zeros(6);bill=nav=peak=1.e5;pending={};orders=[];rows=np.zeros((len(dates),17))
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
                    if mode=='shares':units[4]=fixed[sig][4]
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
        if t in mplan:
            goal,rawdbc,scale,src=mplan[t]
            assert goal.min()>=-1e-9 and abs(goal.sum()-1)<1e-9 and goal[6]+goal[4]>=rawdbc-1e-8
            assert rc(t,goal)<=a.limit[which[t]]+2e-9
            wanted=nav*goal[:6]/X[t,:6]
            if mode=='regular':fixed[t]=wanted.copy()
            pending[t+lag]=(t,'month' if t in mon else 'event',goal[:6].copy(),wanted)
        elif rawdbc>0 and a.guard[t]!=a.guard[t-1]:
            w=values/nav
            if a.guard[t]:w[4]=0.
            else:w[4]+=max(0.,min(rawdbc-w[4],.3-w[4],bill/nav))
            q=book.copy();q[4]=nav*w[4]/X[t,4]
            if mode=='regular':fixed[t]=q.copy()
            pending[t+lag]=(t,'guard',w,q)
    return rows,orders,mplan,maxgap,scaled_orders

def export(name,table):save(out/(name+'.csv'),table)

def signal(t,level,up):
    n=t-a.start+1
    shadow=series[n];hit=n>=10 and shadow/series[n-5]-1<-.03
    prior=level
    up=up+1 if n>=10 and not hit and shadow>series[n-10] else 0
    if hit:level=1
    elif up>=2 and level:level=0;up=0
    return level,up,dict(signal=days[t],level=level,change=level-prior,dbc_guard=int(a.guard[t]),
        shadow=shadow,ret5=shadow/series[n-5]-1 if n>=5 else None,ret10=shadow/series[n-10]-1 if n>=10 else None)

def target(t,level):
    scale=1-level*.25
    raw=master[which[t]]
    v=clamp(t,a.st.protected(raw.copy(),a.guard[t],.5))
    half=clamp(t,close6(v[:6]*scale))
    cash=half.copy()
    if a.guard[t]:cash[6]+=cash[4];cash[4]=0.
    final=clamp(t,cash) if a.guard[t] else cash
    assert rc(t,final)<=a.limit[which[t]]+2e-9 and min(final)>-1e-9
    info=dict(signal=days[t],execution=days[t+1],scale=scale,monthly=int(t in mon),guard=int(a.guard[t]),raw_DBC=raw[4]*scale,
        **dict(zip(SY,final)),limit=a.limit[which[t]],stock_rc=rc(t,final),before_clamp=rc(t,cash),
        direct_to_BIL=half[4]-final[4],stock_to_BIL=(cash[EQ]-final[EQ]).sum(),
        **dict(zip(['RC_'+j for j in SY],a.st.euler(final,cov[t]))))
    return (final,raw[4]*scale,scale,'全天候增强基金'),info

def history():
    global days,mon,series,master,which,cov,t0,up,level,virtual
    a.build();days=list(a.days);t0=len(days)-1
    walk=yearly.build(export)
    assert pd.read_csv(out/'selection.csv').iloc[-1].selected=='FIRST'
    export('risk_base',a.goals)
    diag=[];delay,nav=carry.carry(walk,diag)
    export('delay',diag)
    export('annual_base',pd.DataFrame(walk[:,:8],columns=SY+['raw_DBC']).assign(signal=[days[t] for t in a.marks]))
    master=carry.raw(delay)
    virtual=a.replay(delay[:-1],'regular',{})[0]
    assert abs(virtual[:,0]-nav).max()<1.e-5
    series=np.r_[1.,np.cumprod(1+a.changes(virtual))]
    mon=set(a.marks)
    which=np.searchsorted(np.r_[a.marks,t0],np.arange(len(days)),side='right')-1
    cov=np.zeros((len(days),7,7))
    for t in range(a.start-1,t0+1):cov[t]=a.st.covariance(a.ret[t-209:t+1],.25)*252
    level=up=0;trace=[];goals=[];book={}
    for t in range(a.start-1,t0):
        level,up,s=signal(t,level,up);trace.append(s)
        if t in mon or s['change']:
            book[t],z=target(t,level);goals.append(z)
    assert len(goals)==264
    export('signals',trace);export('targets',goals)
    fixed={};stress=[];navs={};months=[];stats=[];port={}
    def summarize(k,v,turnover,fees):
        stat=a.risk(v,np.ones(a.n,bool))
        stats.append(dict(key=k,**stat,terminal=1.e5*(1+stat['return_total']),turnover=sum(turnover)/years(a.dates),fees=sum(fees)))
        navs[k]=1.e5*np.cumprod(1+v)
        for year in np.unique(a.yr):months.append(dict(key=k,year=year,**a.risk(v,a.yr==year)))
    for m in costs:
        z,tx,_,err,_=execute('全天候增强基金',m,book,fixed)
        ret=a.changes(z)
        stress.append(dict(mode=m,bp=costs[m],balance=err,**a.risk(ret,np.ones(a.n,bool))))
        if m=='regular':
            summarize('全天候增强基金',ret,z[:,2],z[:,1])
            export('holdings',pd.DataFrame(z,columns=['nav','fee','turnover']+SY+['pnl_'+i for i in SY]).assign(date=a.dates))
            export('orders',pd.DataFrame(tx,columns='key mode signal execution kind monthly turnover_usd fee'.split()+SY+['req_'+j for j in SY[:6]]))
            assert np.max(np.abs(z[:,3:10].sum(1)-1))<1e-9
            assert np.max(np.abs(z[a.guard[a.start-1:-1],7]))<1e-10
    for k,b in a.books.items():
        if k not in ('SPY','60/40'):continue
        v,_,_=engine.replay(k,b,a.start,days,a.op,a.cl,a.guard)
        w=pd.DataFrame(v);summarize(k,w.net_return.to_numpy(),w.turnover,w.fees)
    export('benchmark',stats);export('annual',months);export('stress',stress)
    export('nav',pd.DataFrame({'date':a.dates,**navs}))
    assert abs(navs['全天候增强基金'][-1]-585281.5803824418)<.00001
    print('History PASS',len(a.dates),len(goals),navs['全天候增强基金'][-1])

def paper():
    global series,days,which,cov,up,level
    src=root/'data';feed=pd.read_csv(src/'prices.csv',dtype=str)
    bars={(v.date,v.symbol):(D(v.open),D(v.close))for v in feed.itertuples()}
    for v in pd.read_csv(src/'closes.csv',dtype=str).itertuples():
        bars['2026-12-30',v.symbol]=(D(v.open_30),D(v.close_30))
    cal=sorted({u for u,s in bars})
    assert cal[0]==days[-1] and len(cal)==22
    days+=cal[1:];mon.add(t0)
    events=json.loads((src/'distributions.json').read_text(),parse_float=D)
    history=[a.cl[-1]]
    for h,t in zip(cal,cal[1:]):
        history.append(history[-1]*np.array([float(bars[t,j][1]+sum(ev['rate'] for ev in events if ev['ex']==t and ev['symbol']==j))/float(bars[h,j][1])for j in SY]))
    X=np.vstack([a.cl,history[1:]]);R=a.st.returns(X)
    a.guard=a.st.commodity_guard(X[:,4],(20,120))
    assert all(a.guard[t0:]) and not a.guard[t0-1]
    which=np.r_[which,np.full(len(cal)-1,len(master)-1,int)]
    cov=np.concatenate([cov[:t0],[a.st.covariance(R[t-209:t+1],.25)*252 for t in range(t0,len(X))]])
    open0=X[t0+1]*np.array([float(bars[cal[1],j][0]/bars[cal[1],j][1])for j in SY])
    old=virtual[-1,0];held=old*virtual[-1,3:9]/X[t0,:6]
    warm=a.st.protected(master[-1],True,.5)
    units,bill,_,_=a.st.settle(held,old*virtual[-1,9]*open0[-1]/X[t0,-1],old*warm[:6]/X[t0,:6],open0[:6],.001)
    series=np.r_[series,(X[t0+1:,:6]@units+bill*X[t0+1:,6]/open0[-1])/1e5]
    plans={};trace=[];goals=[]
    for t in range(t0,len(days)):
        level,up,s=signal(t,level,up);trace.append(s)
        if t<len(days)-1 and (s['change'] or t==t0):
            plans[t],q=target(t,level);goals.append(q)
    assert list(plans)==[t0,t0+4]
    export('paper_signals',trace)
    initial=pd.read_csv(src/'initial.csv').pivot(index='key',columns='asset',values='shares')
    summary=[];daily=[];legs=[];trades=[];income=[]
    for k in ['全天候增强基金','SPY','60/40']:
        B=D(100000);cash=peak=prev=B;dd=D(0);maxdate=cal[0];owed={}
        shares=[0]*7;gross=[D(0)]*7;fees=gross.copy();div=gross.copy()
        for i,dt in enumerate(cal[1:]):
            t=t0+i;sig=days[t]
            for z in events:
                if z['ex']==dt:
                    j=SY.index(z['symbol']);amt=z['rate']*shares[j]
                    owed[z['pay']]=owed.get(z['pay'],D(0))+amt;div[j]+=amt
                    income.append(dict(key=k,symbol=SY[j],ex=dt,pay=z['pay'],per_share=z['rate'],qty=shares[j],amount=amt))
            cash+=owed.pop(dt,D(0))
            if i==0 or (k=='全天候增强基金' and t in plans):
                wish=[int(prev*D(str(w))/(bars[sig,j][1]*D('1.001')))for j,w in zip(SY,plans[t][0])] if k=='全天候增强基金' else [int(initial.at[k,j])for j in SY]
                delta=[w-o for w,o in zip(wish,shares)]
                sold=-sum(min(0,q)*bars[dt,j][0]for j,q in zip(SY,delta))
                buy=sum(max(0,q)*bars[dt,j][0]for j,q in zip(SY,delta))
                if buy*D('1.001')>cash+sold*D('.999'):
                    ratio=(cash+sold*D('.999'))/(buy*D('1.001'))
                    delta=[int(ratio*q)if q>0 else q for q in delta]
                for j in sorted(range(7),key=lambda i:delta[i]):
                    price=bars[dt,SY[j]][0];amt=delta[j]*price;fee=abs(amt)/1000
                    cash-=amt+fee;shares[j]+=delta[j];fees[j]+=fee;gross[j]+=amt
                    if delta[j]:trades.append(dict(key=k,signal=sig,trade=dt,symbol=SY[j],qty=delta[j],price=price,fee=fee,shares=shares[j]))
                    assert cash>=0 and shares[j]>=0
                if k=='全天候增强基金':
                    val=np.array([float(bars[dt,j][0]*n)for j,n in zip(SY,shares)])
                    next(q for q in goals if q['signal']==sig)['actual_rc']=rc(t,val/(sum(val)+float(cash+sum(owed.values()))))
            market=[n*bars[dt,j][1] for j,n in zip(SY,shares)]
            nav=sum(market)+cash+sum(owed.values())
            if nav>=peak:peak=nav;maxdate=dt
            if 1-nav/peak>dd:dd=1-nav/peak;top=maxdate;bottom=dt
            assert nav-B==sum(market)+sum(div)-sum(gross)-sum(fees)
            daily.append(dict(key=k,date=dt,equity=nav,total=nav/B-1,drawdown=1-nav/peak,daily_pnl=nav-prev,cash=cash,receivable=sum(owed.values()),fees=sum(fees),**dict(zip(SY,shares))))
            prev=nav
        summary.append(dict(key=k,equity=nav,total=nav/B-1,net=nav-B,dd=dd,peak=top,trough=bottom,fees=sum(fees),income=sum(div),market=sum(market),cash=cash,receivable=sum(owed.values())))
        for j,c in enumerate(SY):
            legs.append(dict(key=k,symbol=c,shares=shares[j],price_pnl=market[j]-gross[j],income=div[j],fee=fees[j],net=market[j]-gross[j]+div[j]-fees[j],value=market[j],weight=market[j]/nav))
    assert summary[0]['equity']==D('99992.97610')
    for n,v in [('summary',summary),('daily',daily),('legs',legs),('orders',trades),('income',income),('targets',goals)]:
        export('paper_'+n,v)
    print('Paper PASS',summary[0]['equity'],summary[0]['dd'])

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--out',type=Path,default=root/'replay')
    out=cli.parse_args().out
    out.mkdir(parents=True,exist_ok=True)
    history()
    paper()
