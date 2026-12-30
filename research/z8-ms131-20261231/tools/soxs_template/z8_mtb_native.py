"""Post-hoc receipt timing from the isolated 94-period simulated contract journal."""
from .z8_mtb_proof import *
Q=Y/'09-native'
def capture(c,k,fn):
    seen=[];others=[]
    def watch(frame,event,val):
        if event=='return'and isinstance(val,dict) and 'fills'in val and 'orders'in val and 'nav'in val and len(val['nav'])==95:
            if all(q.get('fills') is not val['fills']for q in seen):seen.append(val)
    oldp=sys.getprofile()
    try:
        sys.setprofile(watch);x,t=fn(c,k,'native')
    finally:sys.setprofile(oldp)
    if k in newkeys and k!=lead():
        h.store(Q/f'native-{c}-{k}.npz',**x,**t)
        ref0=eng.load(Q/f'native-{c}-{k}.npz')
    else:ref0=eng.load(T/f'native-{c}.npz')if k==lead()else panel(c,k,'native')
    for name,arr in x.items():np.testing.assert_array_equal(arr,ref0[name],err_msg=name)
    for name,arr in t.items():np.testing.assert_array_equal(arr,ref0[name],err_msg=name)
    assert len(seen)==1,[(list(q),len(q['orders']))for q in seen]
    return seen[0],x,t
def summarize(c,k,obj,detail):
    orders=obj['orders'];fills=obj['fills']
    byid={};daily={}
    assert len(orders)>0 and len(fills)>0
    for oid,j,stamp,px,amount in fills:
        assert orders[oid][2]==j
        byid.setdefault(oid,[]).append((int(stamp),abs(amount)))
    for oid,o in enumerate(orders):
        day,kind,j,red,q,anchor,done,paid,left,stages=o
        j=int(j);by=byid.get(oid,[])
        amount=sum(v for _,v in by)
        assert abs(done-amount)<1.e-6 and abs(abs(q)-amount-left)<1.e-6
        if kind!='common':continue
        if not str(day) in dates[-95:-1]:raise ValueError(str(day))
        group=daily.setdefault(str(day),dict(reduce=[],add=[],core=[]))
        if j>=4 and red:
            first=stages[0][0] if stages else None
            delay=(max(t for t,_ in by)-first if first is not None and left<=1.e-9 and by else '')
            group['reduce'].append((oid,abs(q),anchor,by))
            detail.append(dict(key=k,cost=c,day=day,leg=['SOXS','SOXL','SPY'][j-4],nominal=abs(q)*anchor,filled=amount*anchor,remaining=left*anchor,fillCount=len(by),untilComplete=delay))
        elif not red:group['add'if j>=4 else 'core'].extend(by)
    def stats(name):
        n=collision=first=0;exposed=0.
        for day,g0 in daily.items():
            items=g0['reduce']
            if not items:continue
            n+=1
            buys=g0['add']+g0['core'] if name=='any'else g0[name]
            if not buys:continue
            collision+=1;t=min(v[0]for v in buys)
            due=sum(max(0.,q-sum(amt for h,amt in by if h<t))*px for oid,q,px,by in items)
            if due>1.e-6:first+=1;exposed+=due
        return dict(days=n,both=collision,early=first,openNotional=exposed)
    rows=[x for x in detail if x['key']==k and x['cost']==c]
    assert rows
    total=sum(x['nominal']for x in rows);valid=sum(x['filled']for x in rows)
    times=[x['untilComplete']for x in rows if x['untilComplete']!='']
    return [dict(key=k,cost=c,scope=a0,orders=len(rows),complete=sum(t['remaining']<1.e-6 for t in rows),
        ratio=valid/total,missing=total-valid,median=np.median(times)if times else '',q90=np.quantile(times,.90)if times else '',**stats(a0))for a0 in ['any','add','core']]
def evaluate():
    valid(T)
    ks=['109b','109','102',*newkeys]
    seal(Q,'MS115-118-native-timing',[T,checks.T,an.W1,ap.T],dict(ks=ks,method='事后只读提取原生94期模拟订单与成交，对三条对照与入选项复核冻结路径逐字段一致，其余三条补充回放。按信号共同日的V7实际减仓请求，用该笔锚价折算。包括减空，不是净卖出。同日第一笔新增成交之前尚未成交的减仓都算旧义务，同分钟按新增先行。无后续交易决策。模拟没有真实交易所回执，不能外推到2024。'))
    try:
        fn=entry(settings())[1];detail=[];rows=[];checks0=[]
        for c in COST:
            for k in ks:
                x,book0,log=capture(c,k,fn)
                rows+=summarize(c,k,x,detail)
                q=log['approval']
                t0=panel(c,'109b','native')
                red=[v for v in detail if v['cost']==c and v['key']==k]
                incomplete={r['day']for r in red if r['remaining']>1.e-6}
                fewer={dates[-95+i]for i in range(93)if q[i+1,8]>1.e-9}
                cut=(q[:,3]<.975-1.e-10)
                checks0.append(dict(key=k,cost=c,n=len(q),openDays=len(incomplete),observable=sum(d in dates[-95:-2]for d in incomplete),priorSignal=len(fewer),
                    shared=len(fewer&incomplete),tightened=sum(cut),limited=sum(cut&(q[:,4]>0)),changeGoal=sum(np.max(abs(q[:,24:31]-t0['approval'][:,24:31]),axis=1)>1.e-9),
                    relative=book0['nav'][-1]/t0['nav'][-1]-1))
                print(c,k,len(x['orders']),len(x['fills']),flush=True)
        tab(Q/'alignment.csv',checks0);tab(Q/'orders.csv',detail);tab(Q/'timing.csv',rows)
        done(Q,diagnostic=True)
    except Exception as exc:fail(Q,exc);raise
if __name__=='__main__':evaluate()
