"""水生木、木生火。只读取随附的历史数据与版本，不连接交易端。"""
from pathlib import Path
import sys,hashlib,json,argparse
import numpy as np
import pandas as pd
from datetime import date
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'parent'))
import experiment as a
from strategy import covariance,settle
symbols=a.names
stock=[0,5]
modes=a.costs
variants=pd.read_csv(ROOT/'versions.csv').set_index('key')
keys=list(variants.index)
def save(out,name,rows):
    df=pd.DataFrame(rows)
    df.to_csv(out/(name+'.csv'),index=False,encoding='utf-8-sig')
    return df
def gz(out,name,table):
    table.to_csv(out/(name+'.csv.gz'),index=False,compression={'method':'gzip','mtime':0})
def statuses(prices,f,s):
    avg=lambda n:pd.DataFrame(prices).rolling(n).mean().to_numpy()
    fast,slow=avg(f),avg(s)
    return np.where(prices>fast,np.where(fast>slow,1,0),np.where(fast>slow,2,3))
def intensity(ph,method,n):
    change=np.vstack([np.ones((1,ph.shape[1]),bool),ph[1:]!=ph[:-1]])
    ix=np.arange(len(ph))[:,None]
    age=ix-np.maximum.accumulate(np.where(change,ix,0),axis=0)+1
    w=(ph==0)*np.where(age<n,.25,.5)
    f=(ph==1)*np.where(age<n,.5,1.)
    if method in ['F','AF']:w[:]=0
    if method in ['W','AW']:f[:]=0
    u=w+f
    # 只在首个零值日延续上一非零档，不递归填充。
    return np.maximum(u,np.where(u==0,np.vstack([np.zeros((1,5)),u[:-1]]),0))
def build():
    global z,vol,phases,levels,scales,calendar,jmap,prices,anchors,excess,orderlist
    for f,h in json.loads((ROOT/'freeze.json').read_text()).items():
        assert hashlib.sha256((ROOT/f).read_bytes()).hexdigest()==h,f
    a.build()
    calendar={t:i for i,t in enumerate(a.marks)}
    jmap=np.searchsorted(a.marks,np.arange(len(a.cl)),side='right')-1
    z={k:a.build_targets(k) for k in ('ROOM','FIRST')}
    anchors=pd.read_csv(ROOT/'anchors_returns.csv',float_precision='round_trip')
    assert np.array_equal(anchors.date,a.dates)
    scales=np.array([v['scale'] for v in a.goals[:-1]])
    other=pd.read_csv(ROOT/'anchors_targets.csv',float_precision='round_trip')
    for k in z:
        expect=other[other.key==k]
        assert np.max(abs(expect[symbols+['raw_DBC','stock_rc']].values-z[k][:,:9]))<1e-9
    vol=np.zeros((len(a.cl),7,7))
    for t in range(a.start-1,len(a.cl)):
        vol[t]=covariance(a.ret[t-209:t+1],.25)*252
    prices=np.column_stack([np.sqrt(a.cl[:,0]*a.cl[:,5]),a.cl[:,1:5]])
    phases={(f,s):statuses(prices,f,s) for f,s in [(5,21),(21,63),(42,126)]}
    levels={k:intensity(phases[r.fast,r.slow],r.engine,r.confirm) for k,r in variants.iterrows()}
    excess=np.zeros_like(a.cl)
    excess[252:]=np.mean([np.log(a.cl[252:]/a.cl[252-h:len(a.cl)-h]) for h in (63,126,252)],axis=0)
    for end in [a.start, a.start+1497, a.start+3619]:
        for pair,ph in phases.items():
            assert np.array_equal(ph[:end],statuses(prices[:end],*pair))
        for k,r in variants.iterrows():
            assert np.array_equal(intensity(phases[r.fast,r.slow][:end],r.engine,r.confirm),levels[k][:end])
def rc(w,C):
    q=w*(C@w);return (q[0]+q[5])/q[:6].sum()
def addable(x,delta,C,cap):
    # 在自筹资金的射线上，股票 Euler 约束为二次式；二分核对命中点。
    if rc(x,C)>cap+2e-10:return 0.
    if rc(x+delta,C)<=cap+2e-10:return 1.
    L=0.;U=1.
    for _ in range(37):
        m=(L+U)/2
        if rc(x+delta*m,C)<=cap+2e-10:L=m
        else:U=m
    return L
def budget(w,raw,keep):
    return max(0.,w[6]-max(0.,raw-w[4])-keep)
def add_stock(w,split,t,L,room,rate):
    limit=max(0.,min(room,.65-w[0]-w[5]))
    delta=np.zeros(7);delta[stock]=split*limit;delta[6]=-limit
    avail=limit*addable(w,delta,vol[t],L) if limit>1.e-10 else 0.
    return avail,split*(avail*rate)
def add_defense(w,raw,room,t,L,stages,pair):
    s=stages[1:].copy()
    if a.guard[t]:s[3]=0.
    only=np.flatnonzero(s>0)
    if len(only)==0 or room<1e-10:return w,raw
    if pair:
        top=only[np.argmax(excess[t,1:5][only])]
        s[np.arange(4)!=top]=0
    left=room*s.max()
    D=np.zeros(7)
    for _ in range(5):
        if left<1e-10 or s.sum()==0:break
        inc=left*s/s.sum()
        space=np.maximum(0.,np.array([.65-w[1]-w[2]-D[1]-D[2],.30-w[3]-D[3],.30-raw-D[4]]))
        if inc[:2].sum()>space[0]:
            inc[:2]*=space[0]/inc[:2].sum()
            s[:2]=0
        for j in (2,3):
            if inc[j]>space[j-1]:
                inc[j]=space[j-1]
                s[j]=0
        D[1:5]+=inc;left-=inc.sum()
    D[6]=-D[:6].sum()
    ratio=addable(w,D,vol[t],L)
    return w+D*ratio, raw+D[4]*ratio
def month_target(k,i,t,share):
    r=variants.loc[k];q=z[r.parent][i]
    w=q[:7].copy();raw=q[7];L=a.limit[i];C=vol[t]
    spl=w[stock]/w[stock].sum() if r.engine!='Q' else np.array([0.,1.])
    keep=(1-scales[i])*r.reserve
    free=budget(w,raw,keep)
    levels0=levels[k][t].copy();u=levels0[0]
    if r.engine=='base':u=0.
    if r.engine=='full':u=1.
    if r.engine in ['static','trail']:u=share
    if r.engine=='AU':levels0[:]=1.;u=1.
    order=np.zeros(2)
    if r.engine=='pair':
        w,raw=add_defense(w,raw,.5*free,t,L,levels0,True)
    allow,order=add_stock(w,spl,t,L,budget(w,raw,keep),u)
    w[stock]+=order;w[6]-=order.sum()
    if r.engine.startswith('A'):
        w,raw=add_defense(w,raw,budget(w,raw,keep),t,L,levels0,False)
    assert w.min()>=-1e-9 and abs(w.sum()-1)<1e-8 and raw<=.300000001
    assert w[stock].sum()<=.650000001 and w[1:3].sum()<=.650000001 and w[3]<=.300000001
    assert rc(w,C)<=L+2e-9 and w[6]+1e-8>=max(0.,raw-w[4])+keep
    rec=dict(signal=a.days[t],parent=r.parent,applied=k,limit=L,stock_rc=rc(w,C),raw_DBC=raw,**dict(zip(symbols,w)),
        phase=phases[r.fast,r.slow][t,0],intensity=u,keep=keep,free=free,stock_space=allow,stock_increment=order.sum(),
        defense_increment=w[1:5].sum()-q[1:5].sum(),vol_before=q[-1],vol_after=np.sqrt(w@C@w))
    return w,raw,order,spl,rec
def plan(k,coeff,select):
    packets={};obs=[];shifts=[];current=None
    for j,t in enumerate(a.marks):
        y=int(a.yearmap[j]);current=select[y] if k=='WALK' else k
        r=variants.loc[current]
        packet=month_target(current,j,t,coeff.get((k,y),0.))
        packets[t]=packet;obs.append(dict(key=k,**packet[-1]))
        h=a.marks[j+1] if j+1<len(a.marks) else len(a.cl)-1
        if r.clock=='day':
            x=levels[current][t:h,0]
            shifts.extend((t+np.flatnonzero(np.diff(x)!=0)+1).tolist())
    return packets,obs,set(shifts)

def replay(key,packets,shifts,mode,normal):
    lag=2 if mode in ['shares','weight'] else 1
    fee=modes[mode]/1e4
    n=a.n;start=a.start
    stock_idx=stock
    units=np.zeros(6);bill=nav=100000.;addon=np.zeros(2);held=np.zeros(7)
    rows=np.zeros((n,20));orders=[];hist=[];pending={}
    err=0.;txcost=0.;nblocked=0
    for t in range(start-1,len(a.days)):
        if t>=start:
            old=nav;op=a.op[t,:6];cl=a.cl[t,:6]
            pnl=units*(op-a.cl[t-1,:6]);carry=bill*(a.op[t,6]/a.cl[t-1,6]-1)
            bill+=carry;turnover=charge=0.
            if t in pending:
                sig,kind,tg,po,tag,tagw=pending.pop(t)
                monthly=kind=='month';adjust=kind in ['joint','overlay']
                if mode=='weight':
                    po=tg*old/a.cl[t-1,:6]
                    tag=tagw*old/a.cl[t-1,stock_idx]
                if monthly:
                    if mode=='shares':po,tag=normal[sig]
                    wanted=po.copy()
                else:
                    wanted=units.copy()
                    if kind in ['joint','guard']:wanted[4]=po[4]
                    if adjust:wanted[stock_idx]=np.maximum(units[stock_idx]-addon,0.)+tag
                h,bill,turnover,charge=settle(units,bill,wanted,op,fee)
                flow=(h-units)*op
                if not monthly:
                    assert np.max(np.abs(flow[[1,2,3]]))<1e-10
                    if kind=='guard':assert not flow[stock_idx].any()
                    if kind=='overlay':assert flow[4]==0
                assert abs(abs(flow).sum()+abs(flow.sum())-turnover)<1e-7
                if monthly:
                    addon=np.minimum(tag,h[stock_idx])
                    addon=np.minimum(addon,np.maximum(0.,h[stock_idx]-(wanted[stock_idx]-tag)))
                elif adjust:
                    addon=np.maximum(0.,h[stock_idx]-np.maximum(0.,units[stock_idx]-addon))
                assert np.min(h[stock_idx]-addon)>-1.e-9
                nblocked+=int(np.max(wanted-h)>1e-7)
                txcost+=charge
                if mode=='regular' and turnover>1e-8:
                    orders.append([key,a.days[sig],a.days[t],kind,charge,turnover,*flow,-flow.sum()])
                units=h
            intra=bill*(a.cl[t,6]/a.op[t,6]-1);bill+=intra;carry+=intra
            pnl+=units*(cl-op)
            amounts=units*cl
            nav=amounts.sum()+bill
            held[:6]=amounts/nav;held[6]=bill/nav
            err=max(err,abs(nav-old-pnl.sum()-carry+charge))
            assert err<1e-7 and bill>=0 and units.min()>-1e-10 and nav>0
            r=rows[t-start]
            r[0:3]=nav,charge,turnover/old;r[3:10]=held;r[10:16]=pnl;r[16]=carry
            r[17]=addon@cl[stock_idx]/nav
            r[18]=phases[21,63][t-1,0]
            r[19]=max(0.,raw-held[4]-held[6]) if a.guard[t-1] else 0.
        if t+lag>=len(a.days):continue
        if t in packets:
            target,raw,part,spl,info=packets[t]
            current=info['applied'];keep=info['keep']
            count=target[:6]*nav/a.cl[t,:6]
            tag=part*nav/a.cl[t,stock_idx]
            pending[t+lag]=(t,'month',target[:6],count,tag,part)
            if mode=='regular':normal[t]=(count.copy(),tag.copy())
            continue
        sw=bool(a.guard[t]!=a.guard[t-1] and raw>0)
        update=t in shifts
        if not sw and not update:continue
        w=held.copy()
        if sw:
            if a.guard[t]:goal=min(w[4],raw*.5)
            else:goal=w[4]+max(0.,min(raw-w[4],.30-w[4],w[6]))
            w[6]+=w[4]-goal;w[4]=goal
        tag=np.zeros(2);part=np.zeros(2)
        if update:
            before=addon*a.cl[t,stock_idx]/nav
            w[stock_idx]-=before;w[6]+=before.sum()
            rate=levels[current][t,0]
            free=budget(w,raw,keep)
            cv=vol[t];lim=info['limit']
            allowed,part=add_stock(w,spl,t,lim,free,rate)
            core_rc=rc(w,cv)
            w[stock_idx]+=part;w[6]-=part.sum()
            end=rc(w,cv)
            if part.sum()>1e-10:
                assert end<=lim+2e-9 and w[stock_idx].sum()<=.65+1e-8 and w[6]+1e-8>=max(0.,raw-w[4])+keep
            tag=part*nav/a.cl[t,stock_idx]
            if mode=='regular':
                hist.append([key,a.days[t],a.days[t+lag],current,phases[21,63][t,0],rate,free,allowed,before.sum(),part.sum(),lim,core_rc,end])
        kind='joint' if sw and update else 'guard' if sw else 'overlay'
        pending[t+lag]=(t,kind,w[:6].copy(),nav*w[:6]/a.cl[t,:6],tag,part)
    assert abs(txcost-rows[:,1].sum())<1e-7 and np.max(abs(rows[:,3:10].sum(axis=1)-1))<1e-10
    return rows,orders,hist,err,nblocked
def returns(rows):
    return rows[:,0]/np.r_[1e5,rows[:-1,0]]-1
def choose(rr,out):
    sel={};log=[];tape=[]
    for y in sorted(set(a.yearmap)):
        choice='FIRST';top=0.
        if y>=2014:
            i=(a.yr<y)&(a.yr>=y-5)
            for k in ['WOOD','FIRE','RELAY','MONTH','ALL','PAIR']:
                pos=True;gains=[];row=dict(year=y,version=k,through=a.dates[i][-1])
                for mode in ['regular','high']:
                    v=a.risk(rr[k,mode],i);f=a.risk(rr['FIRST',mode],i)
                    gains.append(v['cagr']-f['cagr'])
                    pos &= v['max_drawdown']<=.1524 and v['daily_es95']<=1.05*f['daily_es95']
                    row.update({mode+'_'+g:w for g,w in [('gain',gains[-1]),('dd',v['max_drawdown']),('es',v['daily_es95']),('line',1.05*f['daily_es95'])]})
                log.append(dict(**row,eligible=pos,score=min(gains)))
                if pos and min(gains)>top:choice=k;top=min(gains)
        sel[y]=choice;tape.append(dict(year=y,key=choice,training_gain=top))
    save(out,'training',log);save(out,'selection',tape)
    return sel
def match(daily,coef,out):
    equity=lambda k:daily[k][:,3]+daily[k][:,8]
    ref=equity('FIRST');target=equity('RELAY')-ref;extra=equity('FULL')-ref
    share=lambda i:np.clip(target[i].mean()/extra[i].mean(),0.,1.) if i.any() and extra[i].mean()>1e-8 else 0.
    obs=[]
    for y in sorted(set(a.yearmap)):
        for key,window in [('STATIC',a.yr>0),('TRAIL',a.yr<y)]:
            value=share(window)
            coef[key,y]=value
            obs.append(dict(key=key,year=y,through=a.dates[window][-1] if window.any() else '',fraction=value))
    save(out,'matching',obs)
def main(out):
    out.mkdir(exist_ok=True,parents=True)
    build()
    rr={};daily={};info=[];orders=[];hist=[];goals=[];check=[];coef={};active={}
    for k in keys:
        if k=='WALK':active=choose(rr,out)
        if k=='STATIC':match(daily,coef,out)
        pk,entries,shifts=plan(k,coef,active)
        goals+=entries
        normal={}
        for m,bps in modes.items():
            rows,tx,h,err,bound=replay(k,pk,shifts,m,normal)
            v=returns(rows);rr[k,m]=v
            delta=np.max(abs(v-anchors[k+'_'+m])) if k in z else None
            if k in z:assert delta<1e-10,(k,m,delta)
            if m=='regular':
                daily[k]=rows;orders+=tx;hist+=h
            check.append(dict(key=k,mode=m,error=err,anchor_return_error=delta,cash_scaled_orders=bound,largest_dbc_shortfall=rows[:,19].max(),stock_drift_days=((rows[:,3]+rows[:,8])>.65).sum()))
            for name,i in [('full',a.win['全期']),('since2014',a.win['2014起'])]:
                q=a.risk(v,i)
                du=((date.fromisoformat(q['last'])-date.fromisoformat(q['first'])).days+1)/365.2425
                b=a.stocks_ret[i]
                info.append(dict(key=k,version=variants.loc[k,'version'],mode=m,window=name,**q,fee_bps=bps,
                  beta=np.cov(b,v[i])[0,1]/b.var(ddof=1),stock=rows[i,3].mean()+rows[i,8].mean(),addon=rows[i,17].mean(),
                  **dict(zip(symbols,rows[i,3:10].mean(0))),turnover=rows[i,2].sum()/du,fees=rows[i,1].sum(),pass_both=q['cagr']>.10 and q['max_drawdown']<=.1524))
            if m=='regular':
                print(k,*['%.5f'%(info[-2][h]*100)for h in ['cagr','max_drawdown','daily_es95','stock','addon','BIL']],flush=True)
    save(out,'targets',goals);save(out,'results',info);save(out,'check',check)
    save(out,'events',pd.DataFrame(hist,columns='key signal execution applied phase intensity free room prior requested limit core_rc stock_rc'.split()))
    gz(out,'orders',pd.DataFrame(orders,columns='key signal execution kind fee turnover'.split()+symbols))
    save(out,'nav',pd.DataFrame({'date':a.dates,**{k:v[:,0] for k,v in daily.items()}}))
    gz(out,'returns',pd.DataFrame({'date':a.dates,**{k+'_'+m:v for (k,m),v in rr.items()}}))
    cats=['nav','fee','turnover']+symbols+['pnl_'+x for x in symbols]+['addon','phase','dbc_shortfall']
    gz(out,'ledger',pd.concat([pd.DataFrame(u,columns=cats).assign(key=k,date=a.dates) for k,u in daily.items()],ignore_index=True))
if __name__=='__main__':
    cmd=argparse.ArgumentParser()
    cmd.add_argument('--out',type=Path,default=ROOT/'replay')
    main(cmd.parse_args().out)

