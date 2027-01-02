"""Two independent invocations. The answer path is read only after native replay."""
from .z8_ms275e_native_freeze import *
from datetime import date,timedelta
from unittest.mock import patch
from . import z8_msupr_intraday as intra
from .z8_wx06_water import du
import argparse

def finish0(p,**kw):
    z.finish(p,dict(orders_enabled=False,promoted=False,**kw))
    a=CAT/p.name;a.mkdir(exist_ok=True,parents=True)
    z.write_frozen(a/'backtest_record.json',dict(strategy_id='Z8.MS275E',artifacts_sha256=dict(protocol=digest(p/'protocol.json'),results=verify(p))))

def collect(p,c,mode):
    # The same observer records executions on both sides. It never writes a price or quantity.
    cls=nb.engine.a.z.engine9.Layer
    record={};orig=cls.execute
    def observe(self,i,eq,d,q,units,cl,op,sold,buys):
        request=units.copy()
        out=orig(self,i,eq,d,q,units,cl,op,sold,buys)
        record[i]=[dict(day=dates[i+cut],symbol=k,old=q.get(k,0.),goal=request[k],
            position=v,fill=v-q.get(k,0.),price=op[k],notional=abs(v-q.get(k,0.))*op[k],
            leaves=abs(request[k]-v)) for k,v in sorted(units.items())]
        return out
    with patch.object(cls,'execute',observe):
        replay(p,c,mode)
    assert len(record)==1300
    csvout(p,'third_orders',[r for i in range(1300) for r in record[i]])
    finish0(p,mode=mode,cost=c,n=N,minute_count=2723100,fills=len(np.load(p/'portfolio.npz')['fills']),requests=len(read(p/'orders.json')))

def replay(p,c,mode):
    if mode=='reference':
        capture0=intra.capture
        def capture(y):
            val=capture0(y)
            context.update(tape=val,orders=y.source['orders'],ledger=y.source['ledger'])
            return val
        context={}
        with patch.object(intra,'capture',capture):
            x,mm=nb.u.sim(c,'275E')
        recorded=nb.u.raw(c,'275E')
        for k,v in recorded.items():np.testing.assert_array_equal(x[k],v,err_msg=k)
        for k,v in nb.u.raw(c,'275E',True).items():np.testing.assert_array_equal(mm[k],v,err_msg=k)
        tape,orders,ledger=context['tape'],context['orders'],context['ledger']
    else:
        with pipe.Session('backtest',dict(Cost=c))as port:
            x,mm,context=nb.run(c,port)
            tape,orders,ledger=context.observed,context.orders,context.ledger
            assert len(ledger)==days[-1]-days[cut]
            print('engine',port.count,port.matches,len(orders),len(tape['fills']),flush=True)
            idx={int(k):j for j,k in enumerate(days)}
            begin=date.fromisoformat(dates[0])
            report=[]
            def settle(q):
                r=port.exchange(dict(Settle=q))['Account']
                assert r.pop('Day')==q['Day']
                pos=r.pop('Position')
                report.append(dict(day=q['Day'],**r,**dict(zip(['btc','eth','sol','hype'],pos))))
            assert len(context.proxy)>=cut,(len(context.proxy),len(context.semi),len(context.third))
            settle(dict(Day=dates[0],Common=True,Proxy=True))
            for i,(held,qty,fx,ratio) in enumerate(context.proxy[-cut:]):
                assert len(ratio)==days[i+1]-days[i]
                for j,mark in enumerate(ratio,int(days[i])+1):
                    early=dict(Held=held,After=qty,Open=fx,Mark=mark)
                    if j in idx:early.update(SemiReturn=x['earlyrows'][i,1],ThirdReturn=x['earlyrows'][i,2])
                    if j==days[cut]:early['BridgeFee']=x['bridge'][0]
                    settle(dict(Day=str(begin+timedelta(days=j)),Common=j in idx,Proxy=True,Early=early))
            assert len(context.semi)==len(context.third)==len(context.debit)==1300
            for i in range(1300):context.semi[i].update(context.debit[i])
            save(p,'proxy.json',json.loads(json.dumps(context.proxy[-cut:],default=pipe.tojson)))
            save(p,'settlements.json',json.loads(json.dumps(dict(semi=context.semi,third=context.third),default=pipe.tojson)))
            bars,fn,terms,_,lot,*_=du.market
            lot=np.asarray(lot[:4])
            q0=np.rint(tape['opened'][0]/bars[terms[0][1],:4,0]/lot)*lot
            cursor=0
            for j,r in enumerate(ledger,days[cut]+1):
                t=int(r[1]);d=str(begin+timedelta(days=j));assert d==r[0],(d,r[0])
                w=fn[cursor:t,:4]
                fund=[dict(At=int(cursor+u),Unit=w[u])for u in np.flatnonzero(np.any(w!=0,axis=1))]
                close=j in idx
                q=dict(Day=d,Common=close,End=t,Funding=fund,Mark=bars[t-1,:4,3],Lot=lot)
                if not cursor:q.update(Initial=q0,Start=bars[0,:4,0])
                if close:
                    i=idx[j]-cut-1
                    assert t==terms[i][3],(i,t,terms[i][3])
                    q.update(Semi=context.semi[i],Third=context.third[i])
                settle(q);cursor=t
            result=port.exchange(dict(Finish=True))['Stats']
            assert result['Fills']==len(tape['fills'])
            print('native',result,flush=True)
            csvout(p,'account',report)
            save(p,'metrics.json',result)
    assert sum(mm['minutes'])==2723100 and len(tape['fills'])>0
    nb.u.j.checks.invariant(x)
    z.store(p/'portfolio.npz',**{k:x[k]for k in ['goal','core','cal','nav','turn','rows','sales','mix','transfer','earlyrows','early','book','order','rights','ticket','decision','prior','third','flow','conditional','limits','fee']},
      fills=tape['fills'],inventory=np.array([r[5][:4]for r in ledger]),ends=np.array([r[1]for r in ledger]),daily=tape['daily'])
    save(p,'orders.json',orders)
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('stage')
    ap.add_argument('mode',choices=['native','reference'])
    ap.add_argument('cost',choices=costs)
    args=ap.parse_args()
    assert args.stage.isalnum()
    p=H/(args.stage+'-'+args.mode+'-'+args.cost)
    with reserve(maximum=1,startup_mib=950,per_process_mib=1300)as slots:
        from .z8_mul_vector import prep
        mod,fn=prep();mod.pressures=fn
        print(p.name,slots,flush=True)
        freeze0(p)
        try:collect(p,args.cost,args.mode)
        except Exception:failed(p);raise
if __name__=='__main__':main()
