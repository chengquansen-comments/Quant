"""Z3.58 shared cash, position, carry and funding ledger for daily and passive fills."""
import numpy as np
from pathlib import Path
from tools.data_center.storage import atomic_write
from . import z3_split as d,z3_split_execution as prior
from .z3_split import inp,prev,p,s,g,x,z,tape,long,q,read_json,catalog_lock,BASE,OLD,SEED,TABLE
MID='Z3.51-b40@0.1.0'
HIGH='Z3.51-b60@0.1.0'
CONTROLS=(BASE,OLD,MID,HIGH)
RUN=inp.ROOT/'z3-ledger_20261219'
MODES=('close','morning','admitted','passive')


def market(window,all_dates):
    first,last=q.WINDOWS[window]
    sl=slice(all_dates.index(first),all_dates.index(last)+1)
    clocks=x.PH.F.schedule(all_dates[0],all_dates[-1])
    if window=='native':
        tail=[long.j.v7.weather.REPORTS/('v7_'+day.replace('-','')+'_close_inputs')/'binance_completed_session.json' for day in all_dates if day>'2026-11-25']
        data=prev.native_inputs(read_json(inp.PANEL),read_json(prev.MAN),clocks,tail)
    else:
        data=tape.history(all_dates[sl])
    a,funding,terms,tick,lot,minimum=data
    return sl,all_dates[sl],(*data,np.flatnonzero(np.any(funding!=0,axis=1)))


def replay(data,dates,weights,semi,fee,key,mode='passive',tag='normal',feedback=None,risk=False):
    a,funding,terms,tick,lot,minimum,fidx=data
    lag,cap,lock=q.SCENARIOS[tag]
    hybrid=semi is not None
    exact=mode in ('close','morning')
    passive=mode=='passive'
    start=a[0,:,0]
    qty=weights[0]*SEED/start
    if not exact:qty=np.trunc(qty/lot)*lot
    if hybrid:qty[4:]=0
    cash=SEED-qty@start
    nav=[SEED];gross=[float(abs(qty*start).sum()/SEED)]
    daily=[];journal=[];states=[];peaks=[];v7marks=[]
    records=[(0,qty.copy(),cash)]
    participation=.01 if fee==x.Z1.FEES['main'] else .005
    last=0
    def settle(at):
        nonlocal cash,last
        assert last<=at
        if risk:
            tmp=cash
            for j in fidx[np.searchsorted(fidx,last):np.searchsorted(fidx,at)]:
                tmp-=qty@funding[j]
                records.append((int(j),qty.copy(),tmp))
        cash-=qty@funding[last:at].sum(axis=0)
        last=at
    for i,(t,m,o,e,depth) in enumerate(terms):
        anchor=a[t-1,:,3] if t else start
        initial=nav[-1]
        w=weights[max(0,i-lag+1)].copy()
        if feedback is not None:
            w=feedback(i,max(0,i-lag+1),w,states)
        if hybrid:
            v7=w[4:]*initial
            v7marks.append(v7)
        submit=t if mode=='close' else m
        settle(submit)
        px=anchor if mode=='close' else a[m,:,0]
        eq=cash+qty@px
        target=w*initial/anchor
        held=qty*px/eq
        proposed=target*px/eq
        if hybrid:held[4:]=proposed[4:]=v7/eq
        if exact:
            order=target-qty
            if hybrid:order[4:]=0.
            f=1.
        else:
            proposed[(proposed*held<0)&(abs(qty)>=lot*.5)]=0.
            keep=p.overlap(held,proposed)
            f=prev.fraction(held,proposed-keep,keep-held,(0,1.) if key==BASE else (20,.85),eq)
            order=np.trunc(((keep+f*(proposed-keep)-held)*eq/px)/lot)*lot
            order[(abs(order*px)<minimum)&(order*qty>=0)]=0.
        reducing=(order*qty<0)&(abs(qty)>=lot*.5)
        rotating=reducing.any() and np.any((~reducing)&(order!=0))
        changes={e:[]}
        requested=filled=0.
        for j,r in enumerate(order):
            if not r:continue
            if reducing[j]:requested+=abs(r)*anchor[j]
            if not passive:
                changes.setdefault(submit,[]).append((j,r,px[j]))
                if reducing[j]:filled+=abs(r)*anchor[j]
                continue
            buy=r>0
            stop=min(m+1440,len(a)) if j<4 else e
            stages=[(m,o,depth[j]),(o,stop,.005)] if j<4 and m<o<stop else [(m,stop,depth[j])]
            remaining=abs(r)
            if reducing[j]:
                if lock and i%10<lock:remaining=0.
                elif cap<1 and (cap>0 or rotating):remaining=np.floor(remaining*cap/lot[j])*lot[j]
            for begin,end,offset in stages:
                if remaining<lot[j]*.5:break
                price=long.j.passive_price(anchor[j],a[begin,j,0],buy,offset,tick[j])
                bars=a[begin+1:end-1,j]
                vol=np.where(bars[:,1]<price,bars[:,4]-bars[:,5],0.) if buy else np.where(bars[:,2]>price,bars[:,5],0.)
                for h in np.flatnonzero(vol*participation>=lot[j]):
                    amount=min(remaining,np.floor(vol[h]*participation/lot[j])*lot[j])
                    changes.setdefault(begin+2+int(h),[]).append((j,amount if buy else -amount,price))
                    if reducing[j]:filled+=amount*anchor[j]
                    remaining-=amount
                    if remaining<lot[j]*.5:break
        for at,fills in sorted(changes.items()):
            settle(at)
            if at==e:
                if hybrid:cash+=semi[i]*initial
                marked=qty*a[e-1,:,3]
                closing=cash+marked.sum()
                # Keep the original dot-product rounding for lot boundary parity.
                closing=cash+qty@a[e-1,:,3]
                assert closing>0
                nav.append(float(closing))
                gross.append(float((abs(marked).sum()+(abs(v7).sum() if hybrid else 0))/closing))
                states.append(dict(cash=float(cash),qty=qty.tolist(),crypto=(marked[:4]/closing).tolist(),
                                   desired=w[:4].tolist(),fraction=float(f),exit_request=float(requested),exit_fill=float(filled)))
            for j,amount,price in fills:
                qty[j]+=amount
                cash-=amount*price+abs(amount*price)*fee
                journal.append([i,j,at,float(price),float(amount)])
            if risk:records.append((at,qty.copy(),cash))
    # Independently restate each common close from beginning inventory, trades and variation P&L.
    inventory=weights[0]*SEED/start
    if not exact:inventory=np.trunc(inventory/lot)*lot
    if hybrid:inventory[4:]=0
    pointer=0
    err=0.
    for i,(t,m,o,e,depth) in enumerate(terms):
        mark=a[e-1,:,3]
        pnl=inventory*(mark-(a[t-1,:,3] if t else start))
        paid=charge=turn=0.
        cursor=t
        while pointer<len(journal) and journal[pointer][2]<e:
            _,j,at,price,amount=journal[pointer]
            assert at>=cursor
            paid+=inventory@funding[cursor:at].sum(axis=0)
            cursor=at
            inventory[j]+=amount
            pnl[j]+=amount*(mark[j]-price)
            turn+=abs(amount*price)
            charge+=abs(amount*price)*fee
            pointer+=1
        paid+=inventory@funding[cursor:e].sum(axis=0)
        v=semi[i]*nav[i] if hybrid else 0.
        flow=pnl.sum()+v-paid-charge
        err=max(err,abs(nav[i+1]-nav[i]-flow))
        np.testing.assert_allclose(inventory,states[i]['qty'],atol=1e-9)
        daily.append([float(pnl.sum()),float(v),float(-paid),float(-charge),float(turn),*pnl.tolist()])
    assert err<1e-6,err
    nav=np.array(nav)
    v=z.stats(dates,nav,nav)
    v.update(max_error=float(err),gross=float(np.mean(gross)),blocked=sum(st['fraction']<1 for st in states),
             coverage=sum(st['exit_fill'] for st in states)/max(1.,sum(st['exit_request'] for st in states)),
             fee=sum(-r[3] for r in daily),funding=sum(-r[2] for r in daily),turn=sum(r[4]/nav[i] for i,r in enumerate(daily)))
    if risk:
        index,positions,balances=map(np.asarray,zip(*records))
        assert np.all(np.diff(index)>=0)
        usage=np.empty(len(a))
        for left in range(0,len(a),65536):
            right=min(len(a),left+65536)
            at=np.arange(left+1,right+1)
            ix=np.searchsorted(index,at,side='right')-1
            pos=positions[ix]*a[left:right,:,3]
            equity=balances[ix]+pos.sum(axis=1)
            assert equity.min()>0
            if hybrid:pos[:,4:]=np.array(v7marks)[np.searchsorted([r[3] for r in terms],at)]
            w=pos/equity[:,None]
            shock=-np.sign(w)*abs(g.SEVERE*1.1)
            pressure=-np.sum(w*shock,axis=1)
            for arr,(caps,rates,cum) in zip((abs(pos*(1+shock))).T,TABLE):
                k=np.searchsorted(caps,arr)
                pressure+=1.05*(arr*rates[k]-cum[k])/equity
            usage[left:right]=pressure
        v['adverse110']=g.overview(np.maximum.reduceat(usage,[r[0] for r in terms]),dates[:-1])
    return v,dict(nav=nav.tolist(),gross=gross,daily=daily,states=states,fills=journal)


def run():
    proto=d.protocol('expanded')
    proto.update(strategy_id='Z3.58',strategy_version='0.1.0',baseline=OLD,controls=CONTROLS,variants={f'Z3.58-{mode}@0.1.0':mode for mode in MODES},
        parameters=dict(fixed=['2024-06-05','2025-04-21'],seed=SEED),
        execution='同初始权益、同目标、相同V7日收益、资金费及交易费。close收盘足量，morning在北京08按原数量足量，admitted加入原85%限额、步长、先平后开，passive再加入真实分钟成交量代理。前两种仅作诊断。额外核算原来日级账本。',
        scoring='先对账再比较。逐日现金加市值与独立损益差低于1e-6 USDT，冻结收盘与被动两端必须重现。诊断不选参，最大回撤峰谷可变，另设固定区间。')
    proto['data_visibility'].update(source=z.pool.shared.old.verified(d.RUN),prior=z.pool.shared.old.verified(prior.folder('expanded')),script=x.Z1.digest(Path(__file__)))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',proto)
        source=read_json(d.RUN/'ledger.json')
        sl,dates,inputs=market('expanded',source['dates'])
        check=read_json(prior.folder('expanded')/'ledger.json')['paths']
        check2=read_json(prior.folder('expanded')/'results.json')['results']
        start,end=[dates.index(v) for v in proto['parameters']['fixed']]
        lines=['# Z3.58 同一资本账本 v0.1.0','','|版本|成本|成交假设|累计收益|回撤|同期收益|最长水下期|','|---|---|---|---:|---:|---:|---:|']
        result={};ledger={}
        for cost,t in source['paths'].items():
            result[cost]={};ledger[cost]={}
            for k in CONTROLS:
                a=result[cost][k]={};l=ledger[cost][k]={}
                for mode in ('archive',*MODES):
                    if mode=='archive':
                        nav=np.array(t[k]['nav'][sl])
                        nav=nav/nav[0]*SEED
                        v=z.stats(dates,nav,nav)
                        book={'nav':nav.tolist()}
                    else:
                        v,book=replay(inputs,dates,np.array(t[k]['target'])[sl],np.array(t[k]['semi'])[sl][:-1],x.Z1.FEES[cost],k,mode)
                        nav=np.array(book['nav'])
                    if mode=='close':np.testing.assert_allclose(nav,check2[cost][k]['pnl']['idealized']['nav'],rtol=1e-10)
                    if mode=='passive':np.testing.assert_allclose(nav,check[cost][k]['nav'],rtol=1e-10)
                    v['fixed']=float(nav[end]/nav[start]-1)
                    a[mode]=v;l[mode]=book
                    lines.append(f"|{k}|{cost}|{mode}|{v['total']:.2%}|{v['drawdown']:.2%}|{v['fixed']:.2%}|{v['duration']}|")
                print(cost,k,flush=True)
        d.save(RUN,proto,dict(results=result),dict(dates=dates,paths=ledger),lines)


if __name__=='__main__':
    run()

