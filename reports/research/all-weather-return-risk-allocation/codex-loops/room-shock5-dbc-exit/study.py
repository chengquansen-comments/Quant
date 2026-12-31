"""One frozen DBC exit comparison using the SH5 execution rules and immutable parent."""
from pathlib import Path
import argparse,sys,json,hashlib
import numpy as np,pandas as pd
base=Path(__file__).resolve().parent
def folder(link,local):
    return base.parent/link if (base.parent/link).exists() else base.parent/local
origin=folder('room-shock5','room_shock5')
dec=folder('room-shock5-dec','room_shock5_dec')
course=folder('room-goal15-dec','goal15_dec')
close=folder('room-shock5-dec30','room_shock5_dec30')
sys.path.insert(0,str(origin))
import protect as sh,verify as audit,episode,five
from protect import a,SY,read,save,gz,costs,rc,years
versions={'S01':'SH5-S01@1.0.0','P06':'PR10-06@1.0.0','X1':'SH5-S01-DBC0@1.0.0','X2':'PR10-06-DBC0@1.0.0'}
pairs={'X1':'S01','X2':'P06'}
def check_files():
    for name,record in json.loads((base/'inputs.json').read_text()).items():
        home={'history':origin,'dec':dec,'course':course,'close':close,'base':base}[name]
        for path,sha in record.items():
            assert hashlib.sha256((home/path).read_bytes()).hexdigest()==sha,path
def shift(t,w,exit):
    u=w.copy()
    if exit and a.guard[t]:
        u[6]+=u[4];u[4]=0.
    return sh.clamp(t,u) if exit and a.guard[t] else u.copy(),u

# Same engine as room-shock5/protect.py. Midmonth guard trades remain DBC-only.
# In the shares stress freeze the original DBC order quantity as well.
def execute(k,mode,mplan,fixed):
    X,days,dates,which=sh.X,a.days,a.dates,sh.which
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
            pending[t+lag]=(t,'month' if t in sh.mon else 'event',goal[:6].copy(),wanted)
        elif rawdbc>0 and a.guard[t]!=a.guard[t-1]:
            w=values/nav
            if a.guard[t]:w[4]=min(w[4],rawdbc*(0. if k.startswith('X') else .5))
            else:w[4]+=max(0.,min(rawdbc-w[4],.3-w[4],bill/nav))
            q=book.copy();q[4]=nav*w[4]/X[t,4]
            if mode=='regular':fixed[t]=q.copy()
            pending[t+lag]=(t,'guard',w,q)
    return rows,orders,mplan,maxgap,scaled_orders
def historical(out):
    check_files();sh.init(out)
    tag=read(origin/'evidence/returns.csv.gz')
    frozen=read(origin/'evidence/targets.csv')
    days,start,op,cl,months,_,guard=audit.load_inputs()
    np.testing.assert_array_equal(a.guard,guard)
    assert list(a.dates)==tag.date.tolist() and len(a.dates)==4654
    g=guard[start-1:-1];segs=episode.spans(g)
    assert len(segs)==25 and sum(g)==2208
    summary=[];targets=[];led=[];trades=[];checks=[];data={};regimes=[];spells=[];rr={};plans={};shadow={}
    for k in ['S01','P06']:
        fix={}
        for mode in costs:
            v,tx,m,err,_=sh.simulate(k,mode,plans.get(k),fix,1.,[],[])
            plans[k]=m
            delta=np.max(abs(a.changes(v)-tag[k+'_'+mode].values))
            assert delta<1.e-10,(k,mode,delta)
            checks.append(dict(key=k,mode=mode,check='parent',daily_difference=delta,balance=err))
        ref=frozen[frozen.key==k]
        assert list(ref.signal)==[a.days[t]for t in m]
        np.testing.assert_allclose(ref[SY].values,[y[0]for y in m.values()],atol=1e-11,rtol=0)
    for k,version in versions.items():
        parent=pairs.get(k,k);full=k in pairs;plan={}
        rows=[]
        for t,(w,dbc,scale,source) in plans[parent].items():
            target,pre=shift(t,w,full)
            assert not(full and guard[t] and target[4]!=0.)
            if full:assert abs(target[6]-w[6]-(w[4]-target[4])-(pre[[0,5]]-target[[0,5]]).sum())<1e-10
            plan[t]=(target,dbc,scale,k)
            rows.append(dict(key=k,signal=days[t],execution=days[t+1],monthly=int(t in sh.mon),guard=int(guard[t]),scale=scale,
                raw_DBC=dbc,**dict(zip(SY,target)),limit=a.limit[sh.which[t]],stock_rc=rc(t,target),before_clamp=rc(t,pre),
                direct_to_BIL=w[4]-target[4],stock_to_BIL=(pre[[0,5]]-target[[0,5]]).sum(),
                vol=np.sqrt(target@sh.cov[t]@target)))
        panel=pd.DataFrame(rows)
        audit.inspect_targets(panel,[k],days,start,cl,months)
        targets.extend(rows)
        fixed={};mainnav=None
        for mode,rate in costs.items():
            v,tx,_,err,scaled=execute(k,mode,plan,fixed)
            ret=a.changes(v)
            orders=pd.DataFrame(tx,columns='key mode signal execution kind monthly turnover_usd fee'.split()+SY+['req_'+s for s in SY[:6]])
            trades.append(orders)
            tpath=audit.inspect_path(k,mode,orders,panel,days,start,op,cl,guard,mainnav)
            delta=np.max(abs(ret-tpath['net']))
            assert delta<1e-10 and np.max(abs(v[:,0]-tpath['nav']))<1e-5
            lag=int(mode in ('shares','weight'))
            observed=guard[start-1-lag:-1-lag]
            if full:
                assert np.max(np.abs(v[observed,7]))<1e-10,(k,mode)
            base_err=None if full else np.max(abs(ret-tag[k+'_'+mode].values))
            if not full and mode!='shares':assert base_err<1.e-10
            checks.append(dict(key=k,mode=mode,check='replay',daily_difference=delta,vs_archive=base_err,balance=err,orders=len(tx),partial=scaled,guard_peak_dbc=v[observed,7].max(),max_actual_stock=(v[:,3]+v[:,8]).max()))
            rr[k+'_'+mode]=ret
            extra=five.underwater(np.r_[1.,v[:,0]/1e5],days[start-1:],k,mode,spells)
            up=a.stocks_ret>0;down=a.stocks_ret<0
            metrics=a.risk(ret,a.win['全期'])
            stats=dict(key=k,version=version,mode=mode,bp=rate,terminal=v[-1,0],**metrics,**extra,turnover=v[:,2].sum()/years(a.dates),fees=v[:,1].sum(),
                **dict(zip(SY,v[:,3:10].mean(0))),stock=v[:,3].mean()+v[:,8].mean(),up_vs_spy=ret[up].sum()/a.stocks_ret[up].sum(),
                down_vs_spy=ret[down].sum()/a.stocks_ret[down].sum(),beta=np.cov(ret,a.stocks_ret)[0,1]/np.var(a.stocks_ret,ddof=1))
            summary.append(stats)
            if mode=='regular':
                mainnav=v[:,0]
                data[k]=v
                frame=pd.DataFrame(v,columns=['nav','fee','turnover']+SY+['pnl_'+s for s in SY]).assign(key=k,date=a.dates,dbc_guard=g.astype(int))
                led.append(frame)
                for name,idx in {**a.win,**{str(y):a.yr==y for y in np.unique(a.yr)}}.items():
                    regimes.append(dict(key=k,window=name,**a.risk(ret,idx)))
        print(k,*[round(summary[-5][col]*100,5) for col in ('cagr','max_drawdown','daily_es95','DBC','BIL')],flush=True)
    save(out/'results.csv',summary);save(out/'audit.csv',checks);save(out/'targets.csv',targets)
    save(out/'windows.csv',regimes);save(out/'drawdowns.csv',spells)
    gz(out/'ledger.csv.gz',pd.concat(led,ignore_index=True));gz(out/'orders.csv.gz',pd.concat(trades,ignore_index=True))
    save(out/'nav.csv',pd.DataFrame({'date':a.dates,**{k:v[:,0]for k,v in data.items()}}))
    gz(out/'returns.csv.gz',pd.DataFrame({'date':a.dates,**rr}))
    return rr,led,data,segs
if __name__=='__main__':
    command=argparse.ArgumentParser();command.add_argument('--out',type=Path,default=base/'replay')
    out=command.parse_args().out;out.mkdir(exist_ok=True,parents=True);historical(out)

