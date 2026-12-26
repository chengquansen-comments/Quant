"""WX11. As-of execution cohorts and inventory survival on the archived J01 clock."""
from .z8_wx09_carry import *
from . import z8_wx09_carry as prior,z8_wx10_eval as ten
from collections import defaultdict
exitroot=R/'z8-wx11-exits_20261226'
observed=['J01','X50-110','Y50-110']
def source(k,c,s):
    return ten.late_path(k,c,s)
def episode(y,c,k,s):
    tape,funding,terms,tick,lot,minimum,fidx,groups,origin=du.market
    n=len(tape);ends=terms[-1][3];ds=du.dates
    ctx=du.ctx[c,'funded'];fee=ctx.fee
    req={};journal=defaultdict(list);day=defaultdict(list)
    for oid,r in enumerate(y.source['requests']):
        i,d,j,buy,red,flat,amt,anchor=r[:8]
        if j<4:req[i,j]=(amt,flat,anchor,r[8])
    for oid,j,at,p,q in y.source['fills']:
        if j>=4:continue
        i=y.source['requests'][oid][0]
        journal[j].append((at,q,p))
        day[i,j].append((at,q,p))
    result=[];tags=dict(cost=c,key=k,case=s)
    for j in range(4):
        a=tape[:,j,3];first=tape[0,j,0]
        E=[];lots=[];cycle=None;flat0=None
        def init(i,qty,typ):
            t=terms[i][0];anchor=a[t-1] if t else first
            return dict(**tags,i=i,signal=ds[i],asset=coins[j],kind=typ,t=t,start=terms[i][1],anchor=float(anchor),qty=qty,nominal=qty*anchor,orders=[])
        def end(r,at,status):
            r.update(last=int(at),status=status)
            E.append(r)
        for i,bnd in enumerate(y.source['bounds']):
            t,sub=terms[i][:2]
            assert bnd[0]==i and sub==groups[i][0][2]
            held=round(bnd[10][j]*bnd[4]/bnd[9][j]/lot[j])*lot[j]
            amt,flat,anchor,matched=req.get((i,j),(0.,False,0.,0.))
            needed=max(0.,-amt)
            # Oldest sell mandates persist. A smaller target reduction retires the newest excess at the next formal reconciliation.
            for item in lots:
                remain=item['left'];still=min(remain,needed);needed-=still
                if remain-still>1.e-9:
                    item['orders'].append((sub,remain-still,a[sub-1],'release'))
                item['left']=still
                if still<1.e-9:end(item,sub,'revised')
            lots=[r for r in lots if r['left']>1.e-9]
            if needed>1.e-9:
                r=init(i,needed,'flat_lot'if flat else 'cut_lot')
                r['left']=needed;lots.append(r)
            if flat0 is not None and not (flat and amt<0):
                end(flat0,sub,'revised');flat0=None
            if amt<0:
                if cycle is None:cycle=init(i,held,'inventory')
                if flat and flat0 is None:flat0=init(i,held,'clear')
            for at,q,px in day[i,j]:
                if cycle is not None:cycle['orders'].append((at,-q,px,'fill'))
                if flat0 is not None:flat0['orders'].append((at,-q,px,'fill'))
                if q<0:
                    left=-q
                    for r in lots:
                        if left<1.e-9:break
                        qty=min(left,r['left']);r['orders'].append((at,qty,px,'fill'));left-=qty;r['left']-=qty
                        if r['left']<1.e-9:end(r,at,'done')
                    assert left<1.e-7
                    lots=[r for r in lots if r['left']>1.e-9]
                held+=q
                if held<lot[j]*.5:
                    assert held>=-1.e-7
                    if cycle is not None:end(cycle,at,'done');cycle=None
                    if flat0 is not None:end(flat0,at,'done');flat0=None
            np.testing.assert_allclose(sum(r['left']for r in lots),y.lots[i,j,5],atol=1.e-7)
        for r in [cycle,flat0,*lots]:
            if r is not None:end(r,ends,'censored')
        # Realized sells leave the path at their fill prices. Subsequent movements apply only to surviving units.
        for r in E:
            t=r['t'];sub=r['start'];cursor=t;units=r['qty'];initial=r['nominal']
            px0=r['anchor'];mae=early=0.;time0=t
            cash=-initial;commission=paid=filled=revised=0.;wait=0.;stamps=[]
            max_units=units
            for at,q,price,kind in r.pop('orders')+[(r['last'],0.,0.,'stop')]:
                assert t<=cursor<=at<=ends
                if at>cursor:
                    path=cash+units*(a[cursor:at]-np.cumsum(funding[cursor:at,j]))
                    pos=path.argmin()
                    if -path[pos]>mae:mae=float(-path[pos]);time0=cursor+int(pos)+1
                    if cursor<sub:early=max(early,-min(path[:sub-cursor]))
                    pay=units*funding[cursor:at,j].sum();cash-=pay;paid+=pay
                    wait+=units*(at-cursor);cursor=at
                if kind=='stop':break
                if kind=='fill':
                    commission+=abs(q*price)*fee;cash-=abs(q*price)*fee
                    filled+=max(q,0.);stamps.append(at)
                else:revised+=q
                cash+=q*price;units-=q;max_units=max(units,max_units)
                loss=-(cash+units*a[at-1])
                if loss>mae:mae=float(loss);time0=at
            if r['status']=='done':assert abs(units)<1.e-7
            net=cash+units*a[cursor-1]
            assert mae+1.e-5>=-net
            r.pop('left',None)
            r.update(hours=(cursor-t)/60,fill_hours=(cursor-sub)/60,first_fill=(min(stamps)-sub)/60 if stamps else None,
                fills=len(stamps),partial=int(len(set(stamps))>1),executed=filled,withdrawn=revised,outstanding=max(0.,units),
                adverse=mae,account=mae/size,rate=mae/initial,first_risk=early/initial,loss_time=(time0-t)/60,
                cash=net,net=net/initial,fee=commission,fund=paid,duration=wait/r['qty']/60,peak_units=max_units,
                phase='pre'if r['i']<982 else 'post')
            result.append(r)
    return result
def quant(rows0):
    values=np.array([r['hours']for r in rows0 if r['status']=='done'])
    worst=max(rows0,key=lambda r:r['adverse'])
    r=np.array([q['rate']for q in rows0])
    return dict(count=len(rows0),complete=len(values),revised=sum(r['status']=='revised'for r in rows0),censored=sum(r['status']=='censored'for r in rows0),
        partial=sum(v['partial']for v in rows0),n_days=len(set(t['i']for t in rows0)),days24=sum(x['status']=='done'and x['hours']<=24 for x in rows0),
        p50=np.median(values)if len(values)else None,p90=np.quantile(values,.90)if len(values)else None,p95=np.quantile(values,.95)if len(values)else None,slowest=max(values,default=None),
        adverse50=np.median(r),adverse90=np.quantile(r,.9),adverse95=np.quantile(r,.95),tail=np.mean(np.sort(r)[-int(np.ceil(len(r)*.05)):]),
        wmean=sum(v['adverse']for v in rows0)/sum(v['nominal']for v in rows0),worst=worst['adverse'],signal=worst['signal'],asset=worst['asset'],worst_rate=worst['rate'],worst_hours=worst['hours'],net=worst['cash'],
        pre95=np.quantile([q['first_risk']for q in rows0],.95),end_loss=sum(q['cash']< -1.e-7 for q in rows0))
def record(task):
    c,k,s=task
    y=prior.execute(c,k,s)
    with np.load(source(k,c,s))as z:np.testing.assert_array_equal(y.nav,z['nav'])
    return episode(y,c,k,s)
def run():
    exitroot.mkdir(exist_ok=True)
    p=read_json(prior.out/'protocol.json')
    p.update(strategy_id='Z8.WX11-exits',controls=[prior.ids[k]for k in observed],variants={k:prior.ids[k]for k in observed},
        data_visibility=dict(previous={v.name:verified(v)for v in (prior.out,ten.final,ten.addendum)},script=digest(Path(__file__)),engine=digest(Path(prior.__file__))))
    p['parameters']=dict(spans=spans,cases=['normal','half','stuck'],rule='按币与日级请求，FIFO逐批跟踪净减仓，已退出数量按模拟真实成交价离开，保留余量，目标反向调整后不再需要的部分按下一次首挂核对时标记撤回，样本末截尾。另计每次首次要求全平到实际清零，以及每次首次减仓到整币清零（含主动持有和再加仓）。以信号估值价为起点，逐分钟收盘计已实现损益及余量市值，含手续费和资金费，记录最大浮亏、首挂前最大浮亏、净结果。时间分位仅用完成样本，风险分位含撤回及截尾。以初始请求日分段，交界不重置。')
    p['scoring']='预分析。分列等待成本与主动留仓，不按结果选择信号阈值，分钟仅作成交与误差估计。固定合约历史回放未取得账户真实排队资料。'
    freeze(exitroot,p)
    jobs=[(c,k,s)for c,k in product(cost,observed)for s in (['normal','half','stuck']if k=='J01'else ['normal'])]
    all0=[];stats=[]
    with ProcessPoolExecutor(3,initializer=base.boot,initargs=(base.prepare(),))as pool:
        for task,seq in zip(jobs,pool.map(record,jobs)):
            c,k,s=task
            all0+=seq
            for ph,l,h in spans:
                for tag in ['cut_lot','flat_lot','inventory','clear']:
                    sample=[r for r in seq if l<=r['i']<h and r['kind']==tag]
                    if sample:stats.append(dict(cost=c,key=k,case=s,phase=ph,kind=tag,**quant(sample)))
            print(task,len(seq),flush=True)
    rowsave(exitroot,'episodes.csv',all0);rowsave(exitroot,'stats.csv',stats)
    finish(exitroot,dict(count=len(all0),forward=0));print(verified(exitroot))
if __name__=='__main__':run()
