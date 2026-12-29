"""从附档数据复算，默认只在本机写入复算目录。"""
import argparse,csv,hashlib,sys,json
from pathlib import Path
from datetime import date
import numpy as np
import pandas as pd
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here/'engine'))
import run as core
import strategy as st
stocks=[0,5]
names=list(st.SYMBOLS)
costs={'regular':10,'low':5,'high':20,'shares':10,'weight':10}
version=pd.read_csv(here/'versions.csv').set_index('key')
keys=version.index.tolist()
def build():
    global days,start,op,cl,guard,dates,yr,goals,marks,ret,rf,stocks_ret,cap,n,yearmap,win,ref,limit
    for file,h in json.loads((here/'freeze.json').read_text()).items():
        assert hashlib.sha256((here/file).read_bytes()).hexdigest()==h,file
    days,op,cl=core.prices()
    start=days.index(core.CFG['first_day'])
    _,guard,goals,_,_=core.plan(days,op,cl,start)
    dates=np.array(days[start:])
    yr=np.array([int(d[:4]) for d in dates]);n=len(dates)
    marks=np.array([days.index(z['signal_date']) for z in goals if z['included']])
    yearmap=yr[marks+1-start]
    ret=st.returns(cl);rf=ret[start:,6];stocks_ret=ret[start:,0]
    win={'全期':np.ones(n,bool),'2014起':yr>=2014,'2008-15':yr<=2015,'2016-20':(yr>=2016)&(yr<=2020),'2021起':yr>=2021}
    win.update({x.window:(dates>=x.first)&(dates<=x.last) for x in pd.read_csv(here/'windows.csv').itertuples()})
    ref=pd.read_csv(here/'reference.csv')
    assert np.array_equal(ref.date,dates) and n==4654 and len(marks)==222
    limit=np.array([z['limit'] for z in goals[:-1]])
    cap=1-np.min(ref.fund.to_numpy()/np.maximum.accumulate(np.maximum(1e5,ref.fund.to_numpy())))
    assert abs(cap-.1524432788924155)<1e-11
def rc(w,c):
    raw=w*(c@w)
    return (raw[0]+raw[5])/raw[:6].sum()
def cash(w):
    return np.r_[w,1-w.sum()]
def target(key,i,t,prices,mr):
    g=goals[i];L=g['limit'];scale=g['scale']
    c=st.covariance(mr[-210:],.25)*252
    a=np.array([g['w_'+j] for j in names[:6]])
    a[4]=g['pre_guard_DBC']
    def protect(w):return st.protected(w,guard[t],.5)
    def inside(w):return rc(protect(w),c)<=L+1e-10
    long={'FAST':189,'MID':210}.get(key,252)
    momentum=np.mean([np.log(prices[-1]/prices[-1-h]) for h in [63,126,long]],axis=0)
    good=momentum>momentum[6]
    flags=key.split('-')
    if 'BAR' in flags:
        stock=.40
        if 'FIX' in flags:lt=it=.125
        else:
            if not good[stocks].any():stock*=.5
            lt=.25 if good[1] and momentum[1]>momentum[2] else 0.
            it=.25 if not lt and good[2] else 0.
        a=scale*np.array([.25*stock,lt,it,.25,.10,.75*stock])
    if 'Q' in flags or 'QF' in flags:
        delta=max(0,a[0]-.25*(a[0]+a[5]))
        a[0]-=delta;a[5]+=delta
    if 'GOLD' in flags:
        bonds=a[1]+a[2]
        change=min(.5*bonds,max(0,.25-a[3]))
        if change>0:a[1:3]*=(1-change/bonds);a[3]+=change
    if 'DUR' in flags and not good[1]:
        a[1]*=.5
        if good[2]:a[2]+=a[1]
    if 'ROT' in flags or key in ['LIGHT','HEAVY','FAST','MID','CASH','FIRST']:
        rate={'LIGHT':.25,'HEAVY':.75}.get(key,.5)
        freed=rate*a[1:5]*(~good[1:5])
        a[1:5]-=freed
        left=freed.sum()
        elig=[j for j in range(1,5) if good[j] and not (j==4 and guard[t])]
        if key=='CASH':elig=[]
        if key=='FIRST' and elig:elig=[max(elig,key=lambda j:momentum[j])]
        for _ in range(5):
            if left<1e-12 or not elig:break
            space=np.array([0.,.65-a[1:3].sum(),.65-a[1:3].sum(),.30-a[3],.30-a[4],0.])
            space[1:3]/=max(1,len(set(elig)&{1,2}))
            elig=[j for j in elig if space[j]>1e-12]
            if not elig:break
            dis=np.minimum(space[elig],left/len(elig))
            a[elig]+=dis;left-=dis.sum()
    def fit(u,z):
        if inside(z):return z
        low=0.;high=1.
        assert inside(u)
        for _ in range(42):
            mid=.5*(low+high)
            if inside(u+(z-u)*mid):low=mid
            else:high=mid
        return u+(z-u)*low
    old=a[stocks].sum()
    if not inside(a):
        low=a.copy();low[stocks]=0
        a=fit(low,a)
    trimmed=old-a[stocks].sum()
    if ('F' in flags or 'QF' in flags) and good[stocks].all():
        high=a.copy()
        b=a[stocks].sum()
        j=min(.1,max(.50-b,0),a[1:5].sum())
        if j>0 and b>0:
            high[stocks]*=1+j/b
            high[1:5]*=1-j/a[1:5].sum()
            a=fit(a,high)
    assert a.sum()<=scale+1e-8 and a.min()>=-1e-12 and a[stocks].sum()<=.65+1e-8
    assert a[1:3].sum()<=.65+1e-8 and a[3:5].max()<=.30+1e-8 and inside(a)
    w=protect(a)
    return np.r_[w,a[4],rc(w,c),trimmed,np.sqrt(w@c@w)]
def build_targets(k):
    return np.vstack([target(k,i,t,cl[t-252:t+1],ret[t-209:t+1]) for i,t in enumerate(marks)])
def replay(z,mode,normal):
    fee=costs[mode]/10000
    lag=2 if mode in ('weight','shares') else 1
    holding=np.zeros(6);nav=bill=1e5;amt=np.zeros(6)
    rows=np.zeros((n,17));pending={};m={t:i for i,t in enumerate(marks)}
    err=0.;orders=[]
    for t in range(start-1,len(days)):
        if t>=start:
            old=nav
            opening=op[t,:6]
            carry=bill*(op[t,-1]/cl[t-1,-1]-1.)
            bill+=carry
            pnl=holding*(opening-cl[t-1,:6]);vol=cost=0.
            if t in pending:
                s,u,w,monthly=pending.pop(t)
                if monthly and mode=='shares':u=normal[s].copy()
                if mode=='weight':u=old*w/cl[t-1,:6]
                if not monthly:
                    tmp=holding.copy();tmp[4]=u[4];u=tmp
                h,bill,vol,cost=st.settle(holding,bill,u,opening,fee)
                flow=(h-holding)*opening
                if not monthly:assert not np.delete(flow,4).any()
                assert abs(vol-abs(flow).sum()-abs(flow.sum()))<1e-7
                holding=h
                orders.append([days[s],days[t],int(monthly),vol,cost,*flow,-flow.sum()])
            pnl+=holding*(cl[t,:6]-opening)
            intra=bill*(cl[t,-1]/op[t,-1]-1.)
            bill+=intra;carry+=intra
            amt=holding*cl[t,:6]
            nav=amt.sum()+bill
            err=max(err,abs(nav-old-pnl.sum()-carry+cost))
            assert err<1e-7 and holding.min()>=0 and bill>=0
            rows[t-start]=np.r_[nav,vol/old,cost,amt/nav,bill/nav,pnl,carry]
        if t+lag>=len(days):continue
        if t in m:
            a=z[m[t]];dbc=a[7]
            pending[t+lag]=(t,nav*a[:6]/cl[t,:6],a[:6].copy(),True)
            if mode=="regular":normal[t]=pending[t+lag][1].copy()
        elif guard[t]!=guard[t-1] and dbc>0:
            w=amt/nav
            if guard[t]:w[4]=min(w[4],dbc*.5)
            else:w[4]+=max(0,min(dbc-w[4],.3-w[4],bill/nav))
            pending[t+lag]=(t,nav*w/cl[t,:6],w,False)
    assert np.max(np.abs(rows[:,3:10].sum(1)-1))<1e-10
    return rows,orders,err
def changes(a):return a[:,0]/np.r_[1e5,a[:-1,0]]-1
def risk(v,i):
    return core.risk_metrics(dates[i],v[i],rf[i])
def yearly(z,rr):
    train=[];picks=[]
    for y in sorted(set(yearmap)):
        choice='ROOM';top=0.
        if y>=2014:
            i=(yr>=y-5)&(yr<y)
            for k in ['ROT','GOLD','QF-ROT','BAR']:
                d={'year':y,'key':k}
                delta=[];ok=True
                for m in ['regular','high']:
                    u=risk(rr['ROOM',m],i);a=risk(rr[k,m],i)
                    ok &= a['max_drawdown']<=cap and a['daily_es95']<=1.05*u['daily_es95']
                    delta.append(a['cagr']-u['cagr'])
                    d.update({m+'_gain':delta[-1],m+'_dd':a['max_drawdown'],m+'_es':a['daily_es95'],m+'_es_cap':1.05*u['daily_es95']})
                train.append(dict(**d,eligible=ok,score=min(delta)))
                if ok and min(delta)>top:choice=k;top=min(delta)
        picks.append(dict(year=y,choice=choice,score=top))
    select={a['year']:a['choice'] for a in picks}
    z['WF']=np.array([z[select[y]][j] for j,y in enumerate(yearmap)])
    return train,picks

def main(out):
    build()
    out.mkdir(parents=True,exist_ok=True)
    def save(name,v):
        table=pd.DataFrame(v)
        table.to_csv(out/(name+'.csv'),index=False,encoding='utf-8-sig')
        return table
    z={};rr={};summary=[];target_rows=[];windows=[];daily={};tx=[];attrs=[];diag=[]
    for k in keys:
        if k!='WF':z[k]=build_targets(k)
        else:
            train,picks=yearly(z,rr)
            save('training',train);save('choices',picks)
        a=z[k]
        for j,t in enumerate(marks):
            target_rows.append(dict(key=k,date=days[t],open_date=days[t+1],**dict(zip(names,a[j,:7])),raw_DBC=a[j,7],stock_rc=a[j,8],limit=limit[j],stock_cut=a[j,9],vol=a[j,10]))
        if k!='WF':
            for j in [0,67,138,174,221]:
                t=marks[j];cl0=cl[:t+1].copy()
                xa=target(k,j,t,cl0,st.returns(cl0))
                assert np.max(np.abs(a[j]-xa))<1e-10
        normal={}
        for m,bps in costs.items():
            rows,orders,err=replay(a,m,normal)
            v=changes(rows);rr[k,m]=v
            base=rr['ROOM',m]
            if m=='regular' and k=='ROOM':
                assert abs(rows[:,0]-ref.fund.values).max()<1e-5
            if k=='ROOM' and m in ('regular','high','shares','weight'):
                assert abs(risk(v,win['全期'])['cagr']-dict(regular=.0875324157039717,high=.0842056159661569,shares=.0870976333667077,weight=.087732537428639)[m])<1e-10
            if m=='regular':
                # 复用课程包独立回放，检查逐日复利、费用和保护成交。
                account={t:(a[j,:6],a[j,7]) for j,t in enumerate(marks)}
                chk,od,_=core.replay('fund',account,start,days,op,cl,guard)
                gap=np.max(abs(rows[:,0]-np.array([d['nav'] for d in chk])))
                assert gap<1e-5 and len(orders)==len(od)
                diag.append(dict(key=k,replay_max_error=gap,rc_max_over=(a[:,8]-limit).max(),monthly=len(marks),trades=len(orders),balance_error=err))
                daily[k]=rows
                tx.extend([[k]+h for h in orders])
                before=np.r_[1e5,rows[:-1,0]]
                # 按日净收益的对数/算术比将费用及各腿归因链接到总对数收益
                link=np.divide(np.log1p(v),v,out=np.ones(n),where=v!=0)
                att=((np.column_stack((rows[:,10:],-rows[:,2]))/before[:,None])*link[:,None]).sum(axis=0)
                assert abs(att.sum()-np.log1p(v).sum())<1e-9
                attrs.append(dict(key=k,**dict(zip(names+['fee'],att))))
            for label,i in win.items():
                if m!='regular' and label not in ['全期','2014起']:continue
                a1=risk(v,i);b1=risk(base,i)
                score={v_:a1[v_]-b1[v_] for v_ in ['cagr','max_drawdown','sortino','calmar','sharpe','daily_es95']}
                result=dict(key=k,version=version.loc[k,'version'],mode=m,bps=bps,window=label,**a1,**{'d_'+j:q for j,q in score.items()},fees=rows[i,2].sum(),turnover=rows[i,1].sum()*365.2425/((date.fromisoformat(dates[i][-1])-date.fromisoformat(dates[i][0])).days+1),beta=np.cov(v[i],stocks_ret[i])[0,1]/np.var(stocks_ret[i],ddof=1),
                            stock=rows[i,3].mean()+rows[i,8].mean(),**dict(zip(names,rows[i,3:10].mean(0))),max_error=err)
                if label in ('全期','2014起'):summary.append(result)
                else:windows.append(result)
            if m=='regular':
                a1=summary[-2];print(k,*['%.5f'%(a1[j]*100) for j in ['cagr','max_drawdown','daily_es95']],flush=True)
    save('results',summary);save('windows',windows);save('attribution',attrs);save('targets',target_rows);save('checks',diag)
    save('orders',pd.DataFrame(tx,columns=['key','signal','execution','monthly','turnover_usd','fee']+names))
    save('nav',pd.DataFrame({'date':dates,**{k:h[:,0] for k,h in daily.items()}}))
    pd.concat([pd.DataFrame(v,columns=['nav','turnover','fee']+names+['pnl_'+b for b in names]).assign(key=k,date=dates) for k,v in daily.items()],ignore_index=True).to_csv(out/'ledger.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    pd.DataFrame({'date':dates,**{k+'_'+m:v for (k,m),v in rr.items()}}).to_csv(out/'returns.csv.gz',index=False,compression={'method':'gzip','mtime':0})
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=here/'replay')
    main(p.parse_args().out)

