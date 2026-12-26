"""WX12 intrawindow fill validation. No new signal or price rule."""
from .z8_wx12_check import *
from collections import defaultdict
extra=R/'z8-wx12-overlap_20261226'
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
    return records,ex.episode(y,c,k,s) if s=='normal'else []
def run():
    extra.mkdir(exist_ok=True)
    p=read_json(out/'protocol.json')
    p.update(strategy_id='Z8.WX12-overlap',data_visibility=dict(parent=verified(out),script=digest(Path(__file__))))
    p['parameters'].update(observation='同窗验证，固定中心与J01。按模拟成交时戳复核第二段放行；从首挂至24小时或下一共同收盘较早者，逐分钟同时占用为已买名义与尚未卖出请求名义之小者，同分钟净合，按信号锚价加权。订单后的残仓见主报告。不计为实盘保证金或收益。')
    freeze(extra,p)
    jobs=list(product(cost,main,['normal','stuck','half']))
    rows=[];stats=[];eps=[];tally=[]
    with ProcessPoolExecutor(2,initializer=base.boot,initargs=(base.prepare(),))as pool:
        for t,(q,events) in zip(jobs,pool.map(job,jobs)):
            rows+=q;c,k,s=t;eps+=events
            if events:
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
    finish(extra,dict(paths=len(jobs),rows=len(rows),forward=0));print(verified(extra))
if __name__=='__main__':run()
