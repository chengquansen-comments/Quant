"""Same-request opportunity accounting, replayed without resubmitting new signals."""
from .z3_passive83 import *
from .z3_factorial77 import d
def tally(trades,amount):
    pnl=0.
    for qty,profit in trades:
        use=min(amount,qty)
        pnl+=use*profit;amount-=use
        if amount<=1e-9:break
    return pnl
def fills(row,data,fee,rate):
    a,fund,terms,ticks,lots,*_=data
    j=SYMS.index(row['bucket'].split('-')[0]);ticket=row['qty'];side=1 if ticket>0 else -1
    _,start,op,end,depth=terms[row['i']]
    stop=min(len(a),start+1440)
    periods=[(start,op,depth[j]),(op,stop,.005)] if start<op<stop else [(start,stop,depth[j])]
    left=abs(ticket);profit=[];actual=0.;stage=[];touched=False
    share=.01 if fee==x.Z1.FEES['main'] else .005
    for t,u,dep in periods:
        if left<lots[j]*.5:break
        limit=quote(('all',rate) if rate else None,j,side<0,t==start,row['anchor'],a[t,j,0],side>0,dep,ticks[j])
        stage.append([t,u,limit])
        bars=a[t+1:u-1,j]
        hit=bars[:,1]<limit if side>0 else bars[:,2]>limit
        touched=touched or bool(hit.any())
        vol=np.where(hit,bars[:,4]-bars[:,5] if side>0 else bars[:,5],0.)
        for h in np.flatnonzero(vol*share>=lots[j]):
            used=min(left,np.floor(vol[h]*share/lots[j])*lots[j])
            moment=t+2+h
            profit.append((used,side*(row['mark']-limit-fund[moment:stop,j].sum())-fee*limit))
            actual+=used*limit
            left-=used
            if left<lots[j]*.5:break
    if not rate:
        assert stage==row['quotes']
        np.testing.assert_allclose([left,actual],[row['left'],row['actual']],rtol=1e-10,atol=1e-8)
    return profit,sum(q for q,v in profit),touched

def summarize(rows):
    req=sum(abs(i['qty'])*i['anchor'] for i in rows)
    miss=[i for i in rows if i['left']>0]
    left=sum(i['left']*i['anchor'] for i in miss)
    cost=np.array([i['cost'] for i in miss])
    details=dict(requests=len(rows),missed=len(miss),partial=sum(i['filled']>0 for i in miss),requested=req,residual=left,coverage=1-left/req if req else None,
        never_touched=sum(not i['touched'] for i in miss),truncated=sum(i['minutes']<1440 for i in miss),total=float(cost.sum()),
        benefit=float(cost[cost>0].sum()),avoided=float(-cost[cost<0].sum()),win=int((cost>0).sum()),
        cost_per_10k=float(cost.sum()*10000/left) if left else None,without_best=float(cost.sum()-max(cost,default=0.)))
    for rate in ('50','100'):
        extra=sum(i[rate]['extra'] for i in rows)
        concession=sum(i[rate]['common'] for i in rows)
        amount=sum(i[rate]['more'] for i in rows)
        details[rate]=dict(extra=extra,common=concession,net=extra+concession,amount=amount,cover=1-(left-amount)/req if req else None)
    return details

def run():
    verify()
    assert digest(R/'requests.json')==read_json(OUT/'protocol.json')['data_visibility']['reference']
    dates,_,data=setup()
    rows=read_json(R/'requests.json')
    evidence=read_json(OUT/'results.json')['results']
    result={}
    lines=['# Z3.82 参考订单与未成交成本','','正式 '+OFFICIAL+'，参考执行 '+LABEL+'。7.5万固定规模。事后估值按08时至到期净价差，正数表示错失，负数表示避免损失。金额均为 USDT。50%档的共同成交差含价格、费用与资金费。单方向闭环试验只改对应一组。','','|成本|分组|请求|有余量|部分成交|未穿价|覆盖|未成交名义|错失|避免|净差|同请求新增成交收益|共同成交差|同请求净额|闭环单组净额|','|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for c,orders in rows.items():
        fee=x.Z1.FEES[c]
        for r in orders:
            original,q,hit=fills(r,data,fee,0)
            r['touched']=hit
            for rate in (50,100):
                new,n,more=fills(r,data,fee,rate)
                assert n>=q-1e-8
                shared=tally(new,q)
                r[str(rate)]=dict(more=float((n-q)*r['anchor']),common=float(shared-tally(original,q)),extra=float(tally(new,n)-shared))
        items=result[c]={}
        for group in (*BUCKETS,'add','cut','all'):
            selected=[i for i in orders if group=='all' or i['bucket']==group or i['bucket'].endswith('-'+group)]
            a=items[group]=summarize(selected)
            a['segments']={name:summarize([i for i in selected if (i['day']>=HYPE)==later]) for name,later in [('early',False),('late',True)]}
            a['annual']={year:summarize([i for i in selected if i['day'][:4]==year]) for year in sorted(set(i['day'][:4] for i in selected))}
            a['closed']=evidence[key(group,50)][c]['fixed']['pnl']-evidence[LABEL][c]['fixed']['pnl']
            lines.append(f"|{c}|{group}|{a['requests']}|{a['missed']}|{a['partial']}|{a['never_touched']}|{a['coverage']:.2%}|"+''.join(f"{v:.2f}|" for v in (a['residual'],a['benefit'],a['avoided'],a['total'],a['50']['extra'],a['50']['common'],a['50']['net'],a['closed'])))
            print(lines[-1],flush=True)
        assert abs(items['all']['coverage']-evidence[LABEL][c]['fixed']['all']['coverage'])<1e-10
    proto=read_json(R/'protocol.json')
    d.save(R,proto,dict(results=result,analysis=digest(Path(__file__)),paired=digest(OUT/'results.json'),requests=digest(R/'requests.json'),support=digest(R/'support.json')),rows,lines)
if __name__=='__main__':run()
