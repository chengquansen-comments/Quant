from .z8_may_panel import *
from . import z8_ms275e_pipe as pipe
days=b.days;dates=ds
def settle(p,c,x,mm,context,port):
    tape,orders,ledger=context.observed,context.orders,context.ledger
    assert len(ledger)==days[-1]-days[0]
    print('engine',port.count,port.matches,len(orders),len(tape['fills']),flush=True)
    idx={int(k):j for j,k in enumerate(days)}
    begin=date.fromisoformat(dates[0])
    report=[]
    def settle(q):
        r=port.exchange(dict(Settle=q))['Account']
        assert r.pop('Day')==q['Day']
        pos=r.pop('Position')
        report.append(dict(day=q['Day'],**r,**dict(zip(['btc','eth','sol','hype'],pos))))
    settle(dict(Day=dates[0],Common=True,Proxy=True))
    assert len(context.semi)==len(context.third)==len(context.debit)==1409
    for i in range(1409):context.semi[i].update(context.debit[i])
    bars,fn,terms,_,lot,*_=du.market
    lot=np.asarray(lot[:4])
    q0=np.rint(tape['opened'][0]/bars[terms[0][1],:4,0]/lot)*lot
    cursor=0
    for j,r in enumerate(ledger,days[0]+1):
        t=int(r[1]);d=str(begin+timedelta(days=j));assert d==r[0],(d,r[0])
        w=fn[cursor:t,:4]
        fund=[dict(At=int(cursor+u),Unit=w[u])for u in np.flatnonzero(np.any(w!=0,axis=1))]
        close=j in idx
        q=dict(Day=d,Common=close,End=t,Funding=fund,Mark=bars[t-1,:4,3],Lot=lot)
        if not cursor:q.update(Initial=q0,Start=bars[0,:4,0])
        if close:
            i=idx[j]-1
            assert t==terms[i][3],(i,t,terms[i][3])
            q.update(Semi=context.semi[i],Third=context.third[i])
        settle(q);cursor=t
    result=port.exchange(dict(Finish=True))['Stats']
    assert result['Fills']==len(tape['fills'])
    print('native',result,flush=True)
    csvout(p,'account',report)
    save(p,'metrics.json',result)

    assert sum(mm['minutes'])==2947740
    assert result['Decisions']==1409
    assert not x['goal'][:join,3].any()
    np.testing.assert_allclose(x['cal'],[v['Nav'] for v in report],rtol=1.e-9,atol=1.e-12)
    np.testing.assert_allclose(x['nav'],x['cal'][days],rtol=1.e-10)
    np.testing.assert_allclose(np.diff(x['nav'])/x['nav'][:-1],x['rows'][:,:3].sum(1),rtol=0,atol=1.e-10)
    np.testing.assert_array_equal(x['rights'][1:,:7],x['rights'][:-1,7:14])
    assert np.max(abs(x['goal'])-abs(x['rights'][:,7:14]))<1.e-8
    assert np.min(x['book'][:,4]/75000-x['prior'])>=-1.e-8
    assert np.min(x['decision'][:,22]-np.maximum(x['prior'],x['third']))>=-1.e-8
    z.store(p/'portfolio.npz',**{k:x[k]for k in ['goal','core','cal','nav','turn','rows','sales','mix','transfer','book','order','rights','ticket','decision','prior','third','flow','conditional','limits','fee']},
      fills=tape['fills'],inventory=np.array([r[5][:4]for r in ledger]),ends=np.array([r[1]for r in ledger]),daily=tape['daily'])
    save(p,'orders.json',orders)
    save(p,'days.json',list(ds))
    np.testing.assert_allclose(np.array([[r[k] for k in ('btc','eth','sol','hype')]for r in report[1:]]),np.array([r[5][:4]for r in ledger]),atol=1.e-9,rtol=0)
    z.store(p/'pressure.npz',**mm)
    print('native matched',port.count//5,len(orders),flush=True)
