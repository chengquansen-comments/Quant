"""Controlled same-mandate and same post-authorization target diagnostics for WX06."""
from .z8_wx06_check import *
xdir=R/'z8-wx06-isolation_20261226'
post=['A25','C25','D25']
def locked(y,c,k):
    # Exogenous target tapes to isolate inventory feedback. No permission to reuse early capital.
    def allocation(i,total,carry,prior,common):
        row=allocation.last=y.trace[i]
        common[:4]*=row['cratio'];common[4:]*=row['vratio']
        x=y.source['rawflow'][i]
        return x[3],x[1],x[4]
    u,h=variants.get(k,('',0))
    def price(i,j,limit,opening,tick,first,flat,rotate):
        use=u=='C'or (u=='A'and first and not flat)or(u=='B'and not first)or(u=='D'and rotate)or(u=='E'and flat)
        return shift(limit,opening,tick,h) if use else limit
    fn=fixed.locally(custom(size,True),pricing=SimpleNamespace(REF=fixed.parent.quotes.REF,choose=fixed.parent.jt.joint(fixed.parent.jt.lead)),wxquote=price)
    a=fn(du.market,du.dates,y.intent,du.clock[c][1],du.ctx[c,'funded'].fee,du.core,allocation=allocation,full=True,seed=size,vols=du.volumes)
    np.testing.assert_array_equal(a['chosen'],y.source['chosen'])
    np.testing.assert_array_equal(a['goals'],y.source['goals'])
    np.testing.assert_array_equal(a['raw'][:,1:],y.source['raw'][:,1:])
    if k=='J01':np.testing.assert_array_equal(a['nav'],y.nav)
    return a
def isolated(y,c):
    # Requote each original sell in isolation. Hold unsold lots to next common close.
    a=y.source;px,funding,terms,tick,lot=du.market[:5];part=.01 if c=='main'else .005
    fee=du.ctx[c,'funded'].fee
    rotate=set(r[0]for r in a['requests']if r[3])
    res=[];shell=[]
    for r,order in zip(a['requests'],a['orders'],strict=True):
        i,day,j,buy,red,flat,v,anchor=r[:8]
        if buy or not red or j>=4:continue
        submit=du.market[7][i][0][2]
        e=terms[i][3];mark=px[e-1,j,3]
        stages=order[-1]
        if len(stages)==1 and submit<terms[i][2]<min(len(px),submit+1440):
            # A fully executed first order may need no second quote; tightening can only increase fills at stage 1.
            assert r[10]<lot[j]*.5
        def single(k):
            u,h=variants.get(k,('',0));left=abs(v);gross=0.;q=0.;saving=0.
            for b,(start,end,limit)in enumerate(stages):
                active=u=='C'or (u=='A'and not b and not flat)or(u=='B'and b)or(u=='D'and i in rotate)or(u=='E'and flat)
                if active:limit=shift(limit,px[start,j,0],tick[j],h)
                end=min(e,end)
                bars=px[start+1:end-1,j]
                vol=np.where(bars[:,2]>limit,bars[:,5],0.)
                for t in np.flatnonzero(vol*part>=lot[j]):
                    amt=min(left,np.floor(vol[t]*part/lot[j])*lot[j])
                    gross+=amt*limit;q+=amt;left-=amt
                    saving+=amt*funding[start+2+int(t):e,j].sum()
                    if left<lot[j]*.5:break
                if left<lot[j]*.5:break
            return q,gross/max(q,1.e-14),saving
        q0,p0,f0=single('J01')
        assert abs(q0*anchor-shellbook[i,j,int(flat),1])<1.e-5
        for k in names:
            q1,p1,f1=single(k)
            same=min(q0,q1)*(p1-p0)*(1-fee)
            more=(q1-q0)*((p1 if q1>q0 else p0)*(1-fee)-mark)
            net=same+more+f1-f0
            assert abs(net-((q1*p1-q0*p0)*(1-fee)-(q1-q0)*mark+f1-f0))<1.e-5
            row=dict(cost=c,key=k,i=i,signal=day,close=du.dates[i+1],coin=coins[j],exit=int(flat),rotation=int(i in rotate),
               requested=abs(v)*anchor,before=q0*anchor,after=q1*anchor,price=same,extra=more,saved_fee=f1-f0,net=net)
            res.append(row)
            if flat and abs(q0-abs(v))>1.e-7:shell.append(row)
    return res,shell
def run():
    global shellbook
    xdir.mkdir(exist_ok=True)
    check_paths();p=read_json(out/'protocol.json')
    p.update(strategy_id='Z8.WX06-isolation',data_visibility=dict(parent=verified(out),script=digest(Path(__file__))))
    tasks=[]
    for c,k in product(cost,post):
        tasks.extend((c,k,t,{})for t in cases[1:])
        masks={(i,) for i in range(len(regions))}
        for cc in cost:
            d=np.log(np.load(path(k,cc))['nav']/np.load(path('J01',cc))['nav'])
            vals=[d[h]-d[l]for l,h in regions]
            top=sorted([i for i,v in enumerate(vals)if v>0],key=lambda i:-vals[i])[:3]
            if top:masks.add(tuple(sorted(top)))
        for mask in sorted(masks):
            sch={}
            for i in mask:
                l,r=regions[i];sch[l]='J01';sch[r]=k
            tasks.append((c,k,'omit-'+'-'.join(map(str,mask)),sch))
    p['parameters'].update(tasks=tasks,posthoc=post,control='全部17条另锁定正式J01每期预留、七腿名义目标、第三仓损益与V7，不允许新资金回流，重做分档和净数量。逐笔固定原J01卖出指令，只算到下次共同收盘，按共同成交价差、额外成交相对收盘价净费用和资金费差分解。看到邻档结果后对A25 C25 D25加测，不是新增先验候选。')
    freeze(xdir,p)
    st=base.prepare();base.boot(st)
    orders=[];rare=[];tapes=[];meta=[];cal=[]
    for c in cost:
        y=execute(c,'J01')
        shellbook=np.load(path('J01',c))['sales']
        res,shorts=isolated(y,c)
        orders.extend(res);rare.extend(shorts)
        for k in names:
            z=locked(y,c,k)
            tapes.append(z['nav']);cal.append(z['calendar']);meta.append(dict(cost=c,key=k,tag='locked'))
        print(c,'locked',flush=True)
    rowsave(xdir,'exit.csv',rare);rowsave(xdir,'orders.csv',orders)
    with ProcessPoolExecutor(4,initializer=base.boot,initargs=(st,))as pool:
        for i,(v,d) in enumerate(pool.map(extra,tasks)):
            c,k,tag,_=tasks[i]
            tapes.append(v);cal.append(d);meta.append(dict(cost=c,key=k,tag=tag))
            if i%32==0:print(i,len(tasks),flush=True)
    rowsave(xdir,'paths.csv',meta)
    store(xdir/'paths.npz',nav=np.stack(tapes),cal=np.stack(cal))
    finish(xdir,dict(orders=len(orders),count=len(meta),forward=0))
    print(verified(xdir))
def extra(task):
    c,k,t,sch=task
    y=execute(c,k,'normal' if sch else t,sch=sch)
    return y.nav,y.calendar
if __name__=='__main__':run()
