"""WX14 intrawindow fill validation. No new signal or price rule."""
from .z8_wx14_check import *
from collections import defaultdict
extra=R/'z8-wx14-overlap_20261226'
def observe_joint(y,c,k):
    src=inspect.getsource(sync.observe_paths)
    key='    return rows,combined'
    assert src.count(key)==1
    env=dict(vars(sync));exec(src.replace(key,'    return rows,combined,joint'),env)
    events,groups,joint=env['observe_paths'](y,c)
    for r in events:
        r['key']=k
        if r['withdrawn']>1.e-9:r['status']='revised'
    for (kind,i),lines in list(joint.items()):joint['all',i].extend(lines)
    rows=[]
    for (kind,i),legs in joint.items():
        assert len({v[2]for v in legs})==len(legs)
        n=max(len(a)for _,a,*_ in legs)
        x=np.stack([np.pad(a,(0,n-len(a)),mode='edge')for _,a,*_ in legs])
        v=x.sum(0);j=int(v.argmin());sums=-x.min(1).sum();risk=-v[j];nom=sum(q[0]for q in legs)
        assert risk<=sums+1.e-5
        rows.append(dict(key=k,cost=c,kind=kind,i=i,signal=du.dates[i],phase='pre'if i<982 else 'post',legs=len(legs),assets='+'.join(sorted(q[2]for q in legs)),
                nominal=nom,hours=(n-1)/60,adverse=risk,account=risk/size,relative=risk/nom,at=j/60,cash=v[-1],sum_low=sums,same_loss=sum(x[:,j]<-1.e-7),
                **{q[2]:x[a,j]for a,q in enumerate(legs)}))
    if k in refs:
        ref0={(r['kind'],int(r['i'])):float(r['adverse'])for r in data(exits.strict,'daily')if r['cost']==c and r['key']==k}
        for r in rows:
            if r['kind']!='all':np.testing.assert_allclose(r['adverse'],ref0[r['kind'],r['i']],atol=1.e-6)
    shock,stats=daily_path(y,c,k)
    return events,rows,shock,stats
def daily_path(y,c,k):
    # Re-mark all trades exactly at UTC 20, not at New York's different winter cutoff.
    tape,funding,terms,tick,lot,minimum,fidx,groups,origin=du.market
    a=y.source;fee=du.ctx[c,'funded'].fee;N=len(tape)//1440
    with np.load(market/'matrix.npz')as z:
        days=z['days'];raw=z['r']
    import datetime
    base_day=datetime.datetime.fromtimestamp(origin/1000,datetime.timezone.utc)
    assert base_day.hour==20 and base_day.minute==0
    first=np.searchsorted(days,str(base_day.date()))+1
    assert str(base_day.date()+datetime.timedelta(days=N))==days[-1]
    calendar=[r for r in data(market,'calendar')if r['basket']=='actual']
    assert len(calendar)==N and [r['day']for r in calendar]==days[first:].tolist()
    marks=np.vstack([tape[0,:4,0],tape[1439:N*1440:1440,:4,3]])
    sums=funding[:N*1440,:4].reshape(N,1440,4).sum(1)
    # Account for every actual minute fill from the existing journal. Include all funding from its exact settlement minute.
    qty=np.trunc(y.intent[0,:4]*size/marks[0]/lot[:4])*lot[:4]
    orders=defaultdict(list)
    for oid,j,t,p,q in a['fills']:
        if j<4:orders[int(t//1440)].append((int(t),j,q,p))
    total=np.zeros(4);rows=[];stats=[]
    for d,r in enumerate(calendar):
        off0=d*1440;stop=off0+1440
        before=qty.copy();st=before*marks[d]
        profit=before*(marks[d+1]-marks[d]-sums[d])
        for t,j,q,p in orders[d]:
            profit[j]+=q*(marks[d+1,j]-p-funding[t:stop,j].sum())-abs(q*p)*fee
            qty[j]+=q
        total+=profit
        info=dict(key=k,cost=c,phase=r['phase'],day=r['day'],market_loss=r['loss'],crisis=int(r['crisis']),co=int(r['co']),prior=float(r['previous']),held=sum(st>1.e-6),gross=st.sum()/size,net=profit.sum(),loss=-profit.sum()/size,losers=sum(profit< -1.e-6),**{coins[j]:profit[j]for j in range(4)})
        stats.append(info)
        if not int(r['crisis']):continue
        px=tape[off0:stop,:4,3];fund=funding[off0:stop,:4]
        path=before*(px-marks[d]-np.cumsum(fund,axis=0))
        for t,j,q,p in orders[d]:
            u=t-off0
            path[u:,j]+=q*(px[u:,j]-p-np.cumsum(fund[u:,j]))-abs(q*p)*fee
        np.testing.assert_allclose(path[-1],profit,atol=1.e-6)
        pnl=path.sum(1);id0=int(pnl.argmin())
        rows.append(dict(**info,worst=max(0.,-min(pnl))/size,at=(id0+1)/60,co_losses=sum(path[id0]<-1.e-6),sum_low=-np.minimum(path.min(0),0.).sum()/size))
    # Spend the last residual slice (NY after UTC 20) before comparing the full frozen account.
    t=N*1440;end=terms[-1][3];px=tape[end-1,:4,3]
    total+=qty*(px-marks[-1]-funding[t:end,:4].sum(0))
    for at,j,q,p in orders[N]:total[j]+=q*(px[j]-p-funding[at:end,j].sum())-abs(q*p)*fee
    np.testing.assert_allclose(total,a['coinp'].sum(0),atol=1.e-4)
    return rows,stats
def job(task):
    c,k,s=task
    y=execute(c,k,s);a=y.source
    with np.load(path(k,c,s))as z:
        np.testing.assert_array_equal(z['nav'],y.nav)
        np.testing.assert_array_equal(z['stage'],y.stage)
    # Rebuild outstanding sells from complete requests and actual timestamps, independently of allocation.
    tape=defaultdict(lambda:defaultdict(lambda:np.zeros(2)))
    for oid,j,at,p,amount in a['fills']:
        if j>=4:continue
        r=a['requests'][oid]
        tape[r[0]][at][int(amount<0)]+=abs(amount)*r[7]
    # Check the exposure before and after the change without treating an unresolved sale as cash.
    lots=y.lots
    np.testing.assert_allclose(lots[1:,:,0],lots[:-1,:,5],atol=1.e-8)
    np.testing.assert_allclose(lots[:,:,1],np.minimum(lots[:,:,0],lots[:,:,3]),atol=1.e-8)
    assert np.all(y.roll[:,4]<=y.roll[:,3]+1.e-6)
    records=[]
    for i,x in enumerate(y.stage):
        buy,sell=x[5:7]
        if min(buy,sell)<=0:continue
        start=du.market[7][i][0][2];o,e=du.market[2][i][2:4]
        stop=min(e,start+1440)
        cutoff=o if start<o<min(start+1440,len(du.market[0]))else None
        end=start;added=done=total=hours=peak=early=confirmed=0.
        for at,v in sorted(tape[i].items()):
            if cutoff and at<cutoff:
                early+=v[0];confirmed+=v[1]
            if at>=stop:continue
            assert start<=end<=at
            overlap=max(0.,min(added,sell-done))
            total+=overlap*(at-end)
            hours+=(at-end)*(overlap>.01)
            peak=max(peak,overlap)
            added+=v[0];done+=v[1];end=at
        last=max(0.,min(added,sell-done))
        total+=last*(stop-end);peak=max(peak,last)
        hours+=(stop-end)*(last>.01)
        if x[7]>0:
            if cutoff:
                np.testing.assert_allclose([x[8],x[12]],[confirmed,early],atol=1.e-5)
                legacy=min(buy,sell)*(params0[k][4]/100.)
                assert abs(x[7]-max(legacy,y.roll[i,3]))<1.e-5
                assert abs(x[10]-max(legacy*(1.-confirmed/sell),y.roll[i,5]))<1.e-5
            else:assert x[9]==0
            assert early<=buy-x[7]+1.e-5
            assert sum(z[0]for z in tape[i].values())<=buy-x[10]+1.e-5
        records.append(dict(cost=c,key=k,case=s,i=i,signal=du.dates[i],stage=int(cutoff is not None),buy=buy,sell=sell,early=early,confirmed=confirmed,old=y.roll[i,1],old_hold=y.roll[i,3],extra_hold=y.roll[i,4],age=y.roll[i,2],hold=x[7],unlock=x[9],wait=x[10],peak=peak,last=last,hours=hours/60,integral=total/60))
    return records,observe_joint(y,c,k) if s=='normal'else None
def run():
    extra.mkdir(exist_ok=True)
    p=read_json(out/'protocol.json')
    p.update(strategy_id='Z8.WX14-overlap',data_visibility=dict(parent=verified(out),script=digest(Path(__file__))))
    p['parameters'].update(observation='重算每个UTC20日的分币损益，含费用及实际持仓资金费，末端残片单列对齐。按同步日逐分钟求共同最大净损失。同日同类或混合退出任务同时点合并，不相加各自极值，独立验算WX12。固定中心与四个对照。按模拟成交时戳复核第二段放行；从首挂至24小时或下一共同收盘较早者，逐分钟同时占用为已买名义与尚未卖出请求名义之小者，同分钟净合，按信号锚价加权。订单后的残仓见主报告。不计为实盘保证金或收益。')
    freeze(extra,p)
    jobs=list(product(cost,main,['normal','stuck','half']))
    rows=[];stats=[];eps=[];tally=[];sells=[];waves=[];exposure=[]
    with ProcessPoolExecutor(2,initializer=base.boot,initargs=(base.prepare(),))as pool:
        for t,(q,events) in zip(jobs,pool.map(job,jobs)):
            rows+=q;c,k,s=t
            if events:
                events,groups,shock,totals=events
                eps+=events;sells+=groups;waves+=shock;exposure+=totals
                for ph,l,h in spans:
                    for tag in ['clear','inventory','cut_lot','flat_lot']:
                        part=[v for v in events if l<=v['i']<h and v['kind']==tag]
                        if part:tally.append(dict(key=k,cost=c,phase=ph,kind=tag,**ex.quant(part)))
            for ph,l,r in spans:
                seq=[v for v in q if l<=v['i']<r];h=[v for v in seq if v['stage']]
                stats.append(dict(cost=c,key=k,case=s,phase=ph,count=len(seq),both=sum(t['peak']>.01 for t in seq),peak=max(t['peak']for t in seq),
                    second=len(h),held=sum(v['hold']for v in seq),unlock=sum(v['unlock']for v in seq),
                    no_stage=sum(v['wait']for v in seq if not v['stage']),no_sale=sum(v['wait']for v in h),
                    hours=sum(v['hours']for v in seq),usd_hours=sum(v['integral']for v in seq),end=sum(v['last']for v in seq)))
    rowsave(extra,'orders.csv',rows);rowsave(extra,'stats.csv',stats)
    rowsave(extra,'episodes.csv',eps);rowsave(extra,'exits.csv',tally)
    for n,values in [('sell_days',sells),('crisis_days',waves),('daily',exposure)]:rowsave(extra,n+'.csv',values)
    finish(extra,dict(paths=len(jobs),rows=len(rows),forward=0));print(verified(extra))
if __name__=='__main__':run()
