"""Independent execution replay and exact grouped mark-to-market accounting."""
import sys
from pathlib import Path
import numpy as np
from . import z3_split as d
from .z3_split import q,inp,p,s,g,x,z,prev,tape,long,BASE,OLD,FULL,SHORT,BUD,CONTROLS,CASES,NAMES,TAGS,read_json,catalog_lock,SEED,gate


def split_pnl(inputs,target,semi,book,dates,fee):
    a,funding,terms,_,lot,_=inputs
    nav=np.array(book['nav'])
    qty=np.trunc(target[0]*SEED/a[0,:,0]/lot)*lot
    qty[4:]=0
    daily=[]
    fills=sorted([(at,j,price,volume) for _,j,at,price,volume in book['fills']])
    index=0
    for i,(t,m,o,e,depth) in enumerate(terms):
        anchor=a[t-1,:,3] if t else a[0,:,0]
        end=a[e-1,:,3]
        morning=a[m,:,0]
        goal=target[i]*nav[i]/anchor
        goal[4:]=0
        ideal=goal*(end-anchor)
        time=(qty-goal)*(morning-anchor)
        fill=np.zeros(7);fees=np.zeros(7);fund=np.zeros(7)
        cursor=t
        while index<len(fills) and fills[index][0]<e:
            at,j,price,vol=fills[index]
            assert cursor<=at
            fund-=qty*funding[cursor:at].sum(axis=0)
            cursor=at
            if at<=m:time[j]+=vol*(morning[j]-price)
            else:fill[j]+=vol*(end[j]-price)
            fees[j]-=abs(vol*price)*fee
            qty[j]+=vol
            index+=1
        fund-=qty*funding[cursor:e].sum(axis=0)
        # End inventory adjusted back to morning inventory for post-08:00 trades.
        after=qty.copy()
        for at,j,price,vol in reversed(fills[:index]):
            if at<=m:break
            after[j]-=vol
        fill+=(after-goal)*(end-morning)
        v7=semi[i]*nav[i]
        row=np.array([ideal.sum(),time.sum(),fill.sum(),fees.sum(),fund.sum(),v7])
        np.testing.assert_allclose(row.sum(),nav[i+1]-nav[i],atol=1e-6)
        legs=ideal+time+fill+fees+fund
        daily.append([*row,*legs[:4]])
    pnl=np.array(daily)
    start=dates.index('2024-06-05');stop=dates.index('2025-04-21')
    def period(i,j):
        vals=pnl[i:j].sum(axis=0)/nav[i]
        return dict(zip(('target','before08','after08','fees','funding','v7','BTC','ETH','SOL','HYPE'),vals.tolist()))|dict(total=float(nav[j]/nav[i]-1))
    # Counterfactual: crypto target traded in full at each close with fees.
    close_qty=np.zeros(7);cash=SEED;curve=[cash]
    for i,(t,m,o,e,dep) in enumerate(terms):
        anchor=a[t-1,:,3] if t else a[0,:,0]
        end=a[e-1,:,3]
        goal=target[i]*curve[-1]/anchor
        goal[4:]=0
        charge=fee*float(abs((goal-close_qty)*anchor).sum()) if i else 0.
        value=curve[-1]*(1+semi[i])+goal@(end-anchor-funding[t:e].sum(axis=0))-charge
        curve.append(float(value))
        close_qty=goal
    return dict(interval=period(start,stop),entire=period(0,len(terms)),daily=pnl.tolist(),
       idealized=dict(fixed=curve[stop]/curve[start]-1,full=p.engine.nav_stats(curve,dates),nav=curve))


def folder(window):
    return inp.ROOT/f'z3-split-{window}_20261219'


def run(window):
    root=folder(window)
    proto=d.protocol(window)
    proto['data_visibility']['daily']=z.pool.shared.old.verified(d.RUN)
    proto['data_visibility']['analysis']=x.Z1.digest(Path(__file__))
    proto['parameters']['attribution']='固定峰谷逐日分解目标、晨前、晨后、费用、资金费、V7，另算共同收盘加密目标全额成交含费用反事实。'
    root.mkdir(exist_ok=True)
    with catalog_lock(root):
        p.jm8_v11.write_frozen(root/'protocol.json',proto)
        source=read_json(d.RUN/'ledger.json')
        first,last=q.WINDOWS[window]
        all_dates=source['dates']
        sl=slice(all_dates.index(first),all_dates.index(last)+1)
        dates=all_dates[sl]
        clocks=x.PH.F.schedule(all_dates[0],all_dates[-1])
        tail=[long.j.v7.weather.REPORTS/('v7_'+day.replace('-','')+'_close_inputs')/'binance_completed_session.json' for day in all_dates if day>'2026-11-25']
        hybrid=window!='native'
        mins=tape.history(dates) if hybrid else prev.native_inputs(read_json(inp.PANEL),read_json(prev.MAN),clocks,tail)
        prior=read_json(d.ex.RUN/'ledger.json')[window]
        results={};ledger={};matrix={}
        for cost,t in source['paths'].items():
            rows=results[cost]={};book=ledger[cost]={}
            for k in NAMES:
                a=rows[k]={};b=book[k]={}
                target=np.array(t[k]['target'])[sl]
                semi=np.array(t[k]['semi'])[sl][:-1] if hybrid else None
                for tag in TAGS:
                    v,l=d.execute(mins,(target,semi),k,cost,tag)
                    if k in (OLD,FULL):
                        original=prior[cost][k][tag]
                        np.testing.assert_allclose(l['nav'],original['nav'] if tag=='normal' else original,rtol=1e-10)
                    a[tag]=v
                    if tag=='normal':
                        b.update(l)
                        if window=='expanded':
                            a['pnl']=split_pnl(mins,target,semi,l,dates,x.Z1.FEES[cost])
                        a['stats']=p.engine.nav_stats(l['nav'],dates)
                    else:b[tag]=l['nav']
                if k not in (BASE,OLD):
                    a['vs20']=d.compare(book,k,OLD,dates,x.Z1.FEES[cost])
                    a['vs48']=d.compare(book,k,FULL,dates,x.Z1.FEES[cost]) if k not in (BUD,SHORT) else None
                print(window,cost,k,round(a['normal']['total'],3),round(a['normal']['dd'],3),flush=True)
            matrix[cost]=np.column_stack([np.diff(book[k]['nav'])/book[k]['nav'][:-1] for k in CASES])
        pbo={str(n):gate.audit.pbo(matrix,n,list(CASES)) for n in (6,8)}
        lines=['# Z3.48 成交拆分 '+window+' v0.1.0','','|版本|成本|情景|累计收益|回撤|减仓名义覆盖|110%触线区间|','|---|---|---|---:|---:|---:|---:|']
        for tag in TAGS:
            for k in NAMES:
                for cost,t in results.items():
                    a=t[k][tag]
                    lines.append(f"|{k}|{cost}|{tag}|{a['total']:.2%}|{a['dd']:.2%}|{a['exit']['coverage']:.2%}|{a['risk']['110']['hits']}|")
        d.save(root,proto,dict(results=results,pbo=pbo),dict(dates=dates,paths=ledger),lines)


if __name__=='__main__':
    run(sys.argv[1])

