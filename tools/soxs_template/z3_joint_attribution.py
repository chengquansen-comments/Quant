"""Rebuild BTC perpetual cash and mark attribution without rerunning strategy selection."""
import numpy as np
from . import z3_joint_execution as ex
from .z3_joint_execution import q,read_json,inp,x,SEED,prev,tape,long


def decomposition():
    ex.z.pool.shared.old.verified(ex.RUN)
    ledger=read_json(ex.RUN/'ledger.json')
    all_dates=read_json(inp.PANEL)['dates']
    clocks=x.PH.F.schedule(all_dates[0],all_dates[-1])
    out=[]
    for window in ('expanded','native'):
        first,last=q.WINDOWS[window]
        dates=all_dates[all_dates.index(first):all_dates.index(last)+1]
        if window=='expanded':inputs=tape.history(dates)
        else:
            tail=[long.j.v7.weather.REPORTS/('v7_'+d.replace('-','')+'_close_inputs')/'binance_completed_session.json' for d in all_dates if d>'2026-11-25']
            inputs=prev.native_inputs(read_json(inp.PANEL),read_json(prev.MAN),clocks,tail)
        a,funding,terms,tick,lot,minimum=inputs
        for cost,t in ledger[window].items():
            for name in (ex.OLD,'Z3.48-b60@0.1.0'):
                b=t[name]['normal']
                nav=np.array(b['nav'])
                trough=int(np.argmax(1-nav/np.maximum.accumulate(nav)))
                peak=int(np.argmax(nav[:trough+1]))
                if window=='expanded':trough=dates.index('2025-04-21')
                start,end=terms[peak][0],terms[trough-1][3]
                # Initial quantity is reconstructed from the frozen daily target.
                init=read_json(q.s.RUN/'ledger.json')[cost]
                ctx=q.g.reconstruct(init,cost,read_json(q.s.OLD)[cost],read_json(q.s.TAIL)['scenario'][cost],1)
                raw=read_json(q.s.shared.SOURCE/'ledger.json')[cost]
                parent=None if name==ex.OLD else ex.joint.split(name)[0]
                ref=ex.cap.replay((init,{1:ctx},ex.cap.features(init,raw),np.array(read_json(inp.PANEL)['ratio'])),parent)[0]
                j=all_dates.index(first)
                weight=ref[1][j,0]
                if name!=ex.OLD:weight+=read_json(ex.joint.RUN/'ledger.json')['paths'][cost][name]['overlay'][j][0]
                qty=np.trunc(weight*SEED/a[0,0,0]/lot[0])*lot[0]
                cash=0.
                fills=sorted((at,price,amount) for i,k,at,price,amount in b['fills'] if not k)
                cursor=0
                marks=[]; short=0.
                for stamp in (start,end):
                    for at,price,amount in fills:
                        if at<cursor or at>=stamp:continue
                        if qty<0 and stamp==end:
                            short+=qty*(price-a[cursor-1,0,3]-funding[cursor:at,0].sum()) if cursor==start else qty*(price-last_price-funding[cursor:at,0].sum())
                        if stamp==end and (qty<0 or qty+amount<0):short-=abs(price*amount)*x.Z1.FEES[cost]
                        last_price=price
                        cash-=qty*funding[cursor:at,0].sum()
                        cash-=price*amount+abs(price*amount)*x.Z1.FEES[cost]
                        qty+=amount
                        cursor=at
                    if qty<0 and stamp==end:
                        short+=qty*(a[stamp-1,0,3]-(a[cursor-1,0,3] if cursor==start else last_price)-funding[cursor:stamp,0].sum())
                    cash-=qty*funding[cursor:stamp,0].sum()
                    cursor=stamp
                    marks.append(cash+qty*(a[stamp-1,0,3] if stamp else a[0,0,0]))
                btc=(marks[1]-marks[0])/nav[peak]
                draw=nav[trough]/nav[peak]-1
                out.append((window,cost,name,dates[peak],dates[trough],float(draw),float(btc),float(draw-btc),float(short/nav[peak])))
    return out


if __name__=='__main__':
    print(decomposition())

