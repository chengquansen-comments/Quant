"""既有连续账本的逐期归因。所有事件标签只供事后计算。"""
from study import *
def years(ds):
    return ((date.fromisoformat(ds[-1])-date.fromisoformat(ds[0])).days+1)/365.2425
def worst(r):
    return -np.sort(r)[:int(np.ceil(.05*len(r)))].mean()
def episodes(m):
    return np.flatnonzero(np.diff(np.r_[0,m.astype(int),0])).reshape(-1,2)
def repair(clock,price):
    # 月末决定先于次日开盘。t=0 指首个开盘之前的最后收盘。
    ok=clock<2
    through=np.flatnonzero((clock[a.start-1:]==0)&~ok[a.start-2:-1])
    out=[];last=-1;v=price[a.start-1:]
    for t in through:
        if t<last or t+21>=len(v):continue
        out.append((int(t),int(v[t+21]>v[t])));last=t+21
    return out
def compare(out):
    import study as s
    s.build()
    rr=pd.read_csv(out/'returns.csv.gz',float_precision='round_trip')
    ledger=pd.read_csv(out/'ledger.csv.gz',float_precision='round_trip')
    data=pd.read_csv(out/'results.csv',float_precision='round_trip')
    goals=pd.read_csv(out/'targets.csv',float_precision='round_trip')
    trades=pd.read_csv(out/'orders.csv.gz',float_precision='round_trip')
    prefix='full'
    x=data[(data.window==prefix)&(data['mode']=='regular')].set_index('key')
    d=a.dates;N=len(d);tm=years(d);rf=a.rf
    assert (d==rr.date).all()
    ret={m:rr[[k+'_'+m for k in keys]].values for m in modes}
    main=ret['regular'];ll=np.log1p(main);ann=np.expm1(ll.sum(0)/tm)
    np.testing.assert_allclose(ann,x.loc[keys].cagr,rtol=1e-11)
    pro=keys.index('RELAY')
    def savefile(name,r):return save(out,name,r)
    # 共同波动与逐对波动率精确缩放
    def shrink(r,vol):
        if r.std()<=vol+1.e-15:return 1.,r
        lo=0.;hi=1.
        for _ in range(55):
            mid=(lo+hi)/2
            if (rf+(r-rf)*mid).std()>vol:hi=mid
            else:lo=mid
        return lo,rf+(r-rf)*lo
    vol_rows=[];cash_rows=[];matched=[]
    for j,k in enumerate(keys):
        for label,b in [('common',-1),('ROOM',0),('FIRST',1)]:
            tgt=np.std(main,axis=0).min() if b<0 else min(main[:,j].std(),main[:,b].std())
            alpha,test=shrink(main[:,j],tgt)
            cand=a.risk(test,a.win['全期'])
            q=dict(key=k,vs=label,scale=alpha,**cand,residual=cand['volatility']-tgt*np.sqrt(252*N/(N-1)))
            if b>=0:
                gamma,ref=shrink(main[:,b],tgt);base=a.risk(ref,a.win['全期'])
                q.update(ref_scale=gamma,ref_cagr=base['cagr'],delta=cand['cagr']-base['cagr'])
                if b==1:matched.append(q['delta'])
            vol_rows.append(q)
    savefile('equal_vol',vol_rows)
    # 同时比较年、固定压力窗、年度移除及市场状态
    windows=[];impact=[];timing=[];attr=[];water=[];elements=[];windowlist=pd.read_csv(ROOT/'parent/windows.csv')
    wc={row.window:(row.first,row.last) for row in windowlist.itertuples()}
    pieces=windowlist.window.tolist()[3:]
    periods={str(y):a.yr==y for y in np.unique(a.yr)}
    views={**a.win,**periods}
    ph=s.phases[21,63][a.start-1:-1,0]
    links=[]
    for j,k in enumerate(keys):
        q=ledger[ledger.key==k]
        assert (q.date.values==d).all()
        prev=np.r_[1.e5,q.nav.values[:-1]]
        r=main[:,j]
        y=np.r_[1.,np.cumprod(1+r)]
        # 每日会计分解用 log(1+r)/r 连接
        matrix=q[['pnl_'+x0 for x0 in symbols]].values
        z=np.c_[matrix,-q.fee.values]/prev[:,None]*np.divide(ll[:,j],r,out=np.ones_like(r),where=r!=0)[:,None]
        assert abs(z.sum()-ll[:,j].sum())<1e-9
        links.append(z)
        for label,i in views.items():
            metric=a.risk(r,i)
            windows.append(dict(key=k,window=label,**metric,vs_ROOM=(ll[i,j]-ll[i,0]).sum(),vs_FIRST=(ll[i,j]-ll[i,1]).sum()))
            if label in pieces or label in periods:
                for b in [0,1]:
                    delta=ll[:,j]-ll[:,b]
                    impact.append(dict(key=k,base=keys[b],kind='event' if label in pieces else 'year',unit=label,log_edge=delta[i].sum(),ex_log=delta[~i].sum(),ex_wealth=np.expm1(delta[~i].sum())))
        for u,phase in enumerate(['修复','扩张','转弱','收缩']):
            i=ph==u
            timing.append(dict(key=k,phase=phase,count=int(i.sum()),log_gain=ll[i,j].sum(),delta_log_FIRST=(ll[i,j]-ll[i,1]).sum(),daily_average=r[i].mean(),avg_add=q.addon.values[i].mean(),tail=worst(r[i])))
        tg=goals[goals.key==k]
        tx=trades[trades.key==k]
        water.append(dict(key=k,ave_monthly_bill=tg.BIL.mean(),ave_monthly_stock=tg.SPY.mean()+tg.QQQ.mean(),raw_free=tg.free.mean(),stock_space=tg.stock_space.mean(),stock_increment=tg.stock_increment.mean(),defense_increment=tg.defense_increment.mean(),capital_used=(tg.stock_increment+tg.defense_increment).sum()/max(1e-10,tg.free.sum()),addon_days=int((q.addon>1.e-8).sum()),exposure=q.addon.mean(),monthly_stock_room=(tg.stock_space>1e-8).sum(),monthly_stock_used=(tg.stock_increment>1e-8).sum(),peak_vol=tg.vol_after.max(),forecast=tg.vol_after.mean(),rc=tg.stock_rc.mean(),avg_limit=tg.limit.mean(),reserve_gap_days=(q.dbc_shortfall>1.e-8).sum(),reserve_max=q.dbc_shortfall.max(),orders=len(tx),extra_orders=tx.kind.isin(['overlay','joint']).sum(),fees=q.fee.sum(),actual_stock=(q.SPY+q.QQQ).mean(),actual_BIL=q.BIL.mean()))
        for mode in ['regular','high']:
            val=ret[mode][:,j];ref=ret[mode][:,1];room=ret[mode][:,0];unit=np.r_[1.,np.cumprod(1+val)]
            old=pd.Series(unit,index=pd.to_datetime(a.days[a.start-1:])).resample('D').ffill().values
            dd=1-old/np.maximum.accumulate(old)
            spells=episodes(dd>1.e-11)
            dep=np.array([dd[l:h].max() for l,h in spells])
            elements.append(dict(key=k,mode=mode,up_first=val[ref>0].sum()/ref[ref>0].sum(),down_first=val[ref<0].sum()/ref[ref<0].sum(),up_room=val[room>0].sum()/room[room>0].sum(),ulcer=np.sqrt(np.mean(dd**2)),longest=int(np.max(spells[:,1]-spells[:,0])),over10=sum(dep>.10),over15=sum(dep>.15),over20=sum(dep>.20),es95=worst(val)))
    for j,k in enumerate(keys):
        for per,flag in [('all',a.yr>0),('2022',a.yr==2022),('ex2022',a.yr!=2022)]:
            delta=(links[j]-links[1])[flag].sum(0)
            attr.append(dict(key=k,period=per,**dict(zip(symbols+['fee'],delta)),sum_log=delta.sum(),annual_log=delta.sum()/tm if per=='all' else None))
    windows=savefile('windows',windows);impact=savefile('influence',impact)
    savefile('regimes',timing);savefile('attribution',attr);savefile('water',water);savefile('elements',elements)
    # 三组 2×2 分解
    decomposition=[]
    for tag,group in [('防御轮动',['FIRST','WOOD','FIRE','RELAY']),('原策略',['ROOM','ROOM-W','ROOM-F','ROOM-RELAY']),('多资产',['FIRST','ALL-W','ALL-F','ALL'])]:
        for mode,stream in ret.items():
            vals=np.log1p(stream[:,[keys.index(z) for z in group]]).sum(0)/tm
            b,w,f,h=vals
            decomposition.append(dict(group=tag,mode=mode,wood=w-b,fire=f-b,interaction=h-f-w+b,total=h-b))
    savefile('interaction',decomposition)
    # 先剥离次日开盘前旧资产回报
    days0=a.start-1
    prior=ledger[['key','date']+symbols].copy()
    ratio=a.op[a.start:]/a.cl[a.start-1:-1]-1
    events=[];woodtable=[]
    for j,k in enumerate(keys):
        holdings=prior[prior.key==k][symbols].values
        gap=(np.vstack([np.eye(7)[-1],holdings[:-1]])*ratio).sum(1)
        for f,slow in [(21,63),(5,21),(42,126)]:
            ev=repair(s.phases[f,slow][:,0],s.prices[:,0])
            for mode in ['regular','high']:
                unit=np.r_[1.,np.cumprod(1+ret[mode][:,j])]
                cases=[]
                for t,good in ev:
                    v=unit[t:t+22]/unit[t]-1
                    val=dict(key=k,mode=mode,fast=f,signal=a.days[t+days0],entry=d[t],success=good,r5=v[5],r21=v[-1],low5=v[:6].min(),giveback=v.max()-v[-1],gap=gap[t] if mode=='regular' else None,from_open5=(1+v[5])/(1+gap[t])-1 if mode=='regular' else None)
                    cases.append(val)
                    if f==21:events.append(val)
                df=pd.DataFrame(cases)
                pos=df[df.success==1];neg=df[df.success==0]
                woodtable.append(dict(key=k,mode=mode,fast=f,count=len(ev),success=len(pos),success5=pos.r5.mean(),hit=(pos.r5>0).mean(),success21=pos.r21.mean(),failure5=neg.r5.mean(),failure21=neg.r21.mean(),worst5=df.low5.mean(),peak_giveback=pos.giveback.mean(),from_open5=pos.from_open5.mean() if mode=='regular' else None))
    savefile('repair_events',events);savefile('wood',woodtable)

    # 后验归因，不产生新账户。决策日从已执行的盘后账本提取短债回补缺口。
    recovery=[];space=[];decomp=[]
    for k in keys:
        g=goals[goals.key==k]
        l=ledger[ledger.key==k].reset_index(drop=True)
        tx=trades[trades.key==k]
        for t in np.flatnonzero(~a.guard[1:] & a.guard[:-1])+1:
            if t<a.start or t+1>=len(a.cl) or t in s.calendar:continue
            row=l.iloc[t-a.start];opening=g.iloc[s.jmap[t]]
            maxgoal=min(opening.raw_DBC,.30)
            need=max(0.,maxgoal-row.DBC)
            clip=max(0.,need-row.BIL)
            sale=tx[tx.signal==a.days[t]]
            value=float(sale.DBC.sum())
            intent=min(need,row.BIL)*row.nav*a.op[t+1,4]/a.cl[t,4]
            recovery.append(dict(key=k,signal=a.days[t],execution=a.days[t+1],need=need,BIL=row.BIL,unfunded=clip,requested_usd=intent,fill_usd=value,scaled_buy=max(0.,intent-value)))
        cap=g.stock_space
        event=(g.free>1e-8)&(cap<1e-8)
        for text,filt in [('全部',np.ones(len(g),bool))]+[(u,g.phase==j)for j,u in enumerate(['修复','扩张','转弱','收缩'])]:
            u=g[filt]
            space.append(dict(key=k,market=text,n=len(u),no_bill=(u.free<1e-8).sum(),no_stock_room=event[filt].sum(),
            available=(u.stock_space>1e-8).sum(),invested=(u.stock_increment>1e-8).sum(),avg_free=u.free.mean(),capacity=u.stock_space.mean(),
            used=u.stock_increment.mean(),fraction=u.stock_increment.sum()/max(1e-8,u.stock_space.sum())))
    savefile('commodity_restore',recovery);savefile('capacity',space)
    # 两个连续基金每个自然月事后选收益较高者，仅用于识别择时所需强度。
    yy=np.array([t[:7] for t in d])
    for y in np.unique(yy):
        f=yy==y
        df=ll[f,1].sum();fu=ll[f,keys.index('FULL')].sum()
        decomp.append(dict(month=y,FIRST_log=df,FULL_log=fu,best_log=max(df,fu),recoverable=max(0.,df-fu)))
    monthly=savefile('opportunity',decomp)
    upper=np.expm1(monthly.best_log.sum()/tm)
    gap=(tm*np.log1p(.10)-monthly.FULL_log.sum())/monthly.recoverable.sum()
    print('hypothetical post-hoc bound and required share:',upper,gap)
    # 将木火的净增量与费用拆开。收益增量来自两组真实路径，无模拟提款。
    means=[]
    for j,k in enumerate(keys):
        ex=(links[j]-links[1]).sum(axis=0)/tm
        means.append(dict(key=k,net_log=ex.sum(),fee_log=ex[-1],gross_log=ex[:-1].sum(),stock_log=ex[0]+ex[5],bill_log=ex[6]))
    savefile('fee_bridge',means)
    # 两母本与有限比较家族，中心绝对偏差取共同95分位。
    boot=[]
    def paths(v,block):
        rng=np.random.default_rng(3103)
        size=np.minimum(block,N-np.arange(0,N,block))
        c=np.vstack([np.zeros((1,v.shape[1])),np.tile(v,(2,1)).cumsum(0)])
        sims=[]
        for step in range(100):
            start=rng.integers(N,size=(100,len(size)))
            sims.append(np.expm1((c[start+size]-c[start]).sum(1)/tm))
        return np.vstack(sims)
    for block in (21,63,126):
        sims=paths(ll,block)
        radius=np.quantile(np.maximum.reduce([np.abs((sims[:,2:]-sims[:,[b]])-(ann[2:]-ann[b])).max(axis=1) for b in (0,1)]),.95)
        for b in [0,1,keys.index('STATIC'),keys.index('TRAIL'),keys.index('FULL')]:
            for j in range(2,len(keys)):
                if b>=2 and j!=pro:continue
                delta=ann[j]-ann[b]
                gain=sims[:,j]-sims[:,b]
                lo,hi=np.quantile(gain,[.025,.975])
                boot.append(dict(key=keys[j],base=keys[b],block=block,n=10000,delta=delta,lo=lo,hi=hi,positive=(gain>0).mean(),sim_low=delta-radius if b<=1 else None,sim_high=delta+radius if b<=1 else None))
    boot=savefile('bootstrap',boot)
    outrows=[]
    for j,k in enumerate(keys):
        ext=data[(data.window=='full')&(data.key==k)].set_index('mode')
        stress=ext.loc[['high','shares','weight']]
        ref=data[(data.key=='FIRST')&(data.window=='full')].set_index('mode').loc[stress.index]
        press=bool((stress.max_drawdown<=.1524).all() and (stress.cagr>ref.cagr).all())
        iy=impact[(impact.key==k)&(impact.base=='FIRST')]
        year=iy[iy.kind=='year'].nlargest(1,'log_edge').iloc[0];period=iy[iy.kind=='event'].nlargest(1,'log_edge').iloc[0]
        wins=(windows[(windows.key==k)&(windows.window.isin(list(wc)[:3]))].vs_FIRST>1.e-10).sum()
        test=boot[(boot.key==k)&(boot.block==63)&(boot.base=='FIRST')]
        lower=test.sim_low.min()
        item=x.loc[k];target=bool(item.cagr>.10 and item.max_drawdown<=.1524)
        passed=bool(target and k!='STATIC' and item.daily_es95<=.0125856 and wins>=2 and year.ex_log>0 and period.ex_log>0 and lower>0 and matched[j]>0 and press)
        head=dict(key=k,version=variants.loc[k,'version'],name=variants.loc[k,'name'],terminal=1.e5*np.exp(ll[:,j].sum()),gain_to_10=.10-ann[j],target_met=target,confirmed=passed)
        for field in ('cagr','max_drawdown','daily_es95','sortino','calmar','sharpe','stock','BIL','beta','turnover'):
            head[field]=item[field]
            for b in ('ROOM','FIRST'):head['vs_'+b+'_'+field]=item[field]-x.loc[b,field]
        outrows.append(dict(**head,equal_vol_gain=matched[j],stress_pass=press,win_segments=int(wins),year=year.unit,ex_year=year.ex_wealth,pressure=period.unit,ex_pressure=period.ex_wealth,lower=lower))
    screen=savefile('screen',outrows)
    print(screen[['key','cagr','max_drawdown','equal_vol_gain','win_segments','ex_year','ex_pressure','target_met']].round(5).to_string(index=False))
if __name__=='__main__':
    cmd=argparse.ArgumentParser()
    cmd.add_argument('--out',type=Path,default=ROOT/'replay')
    compare(cmd.parse_args().out)

