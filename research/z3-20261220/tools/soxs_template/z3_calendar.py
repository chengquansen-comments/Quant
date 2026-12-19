"""Z3.62 event settlement on every calendar day; portfolio targets remain daily."""
from datetime import date,timedelta
from pathlib import Path
import numpy as np
from . import z3_realized as src
from .z3_realized import u,d,x,p,s,inp,g,z,prev,q,SEED,read_json,catalog_lock,BASE,OLD,HIGH,gate
from .z3_ledger import TABLE
RUN=inp.ROOT/'z3-calendar_20261219'
TR='Z3.55-x1@0.1.0'
REFS=(BASE,OLD,HIGH,TR)
WINDOWS=q.WINDOWS
DAY=86400000


def calendar(win,source):
    sl,dates,data=u.market(win,source['dates'])
    a,funding,terms,tick,lot,minimum,fidx=data
    origin=x.PH.F.schedule(dates[0],dates[0])[dates[0]][1]
    groups=[]
    for i,(t,m,o,e,depth) in enumerate(terms):
        first=date.fromisoformat(dates[i])
        days=[(dates[i],t,m,depth,'common')]
        for j in range(1,(date.fromisoformat(dates[i+1])-first).days):
            day=first+timedelta(days=j)
            at=(x.r.closes(day.isoformat())-origin)//60000
            morning=((origin+at*60000)//DAY*DAY+DAY-origin)//60000
            assert t<at<morning<e
            block=a[at-4320:at,:4].reshape(3,1440,4,6)
            amp=np.sqrt((np.log(block[:,:,:,1].max(axis=1)/block[:,:,:,2].min(axis=1))**2).mean(axis=0)/(4*np.log(2)))
            days.append((day.isoformat(),at,morning,np.clip(.18*amp,.001,.006),'weekend' if day.weekday()>=5 else 'holiday'))
        groups.append(days)
    return sl,dates,(*data,groups,origin)


def replay(data,dates,weights,semi,fee,key,policy=None,tag='normal',risk=False,full=False):
    a,funding,terms,tick,lot,minimum,fidx,groups,origin=data
    lag,cap,lock=q.SCENARIOS[tag]
    hybrid=semi is not None
    price=a[0,:,0]
    qty=np.trunc(weights[0]*SEED/price/lot)*lot
    if hybrid:qty[4:]=0
    cash=SEED-qty@price
    nav=[SEED];gross=[float(abs(qty*price).sum()/SEED)]
    participation=.01 if fee==x.Z1.FEES['main'] else .005
    journal=[];orders=[];days=[];hold=[];events=[];snap=[(0,qty.copy(),cash)]
    last=0
    # Fill paths are determined by quote, depth and volume. Only matured fills enter state.
    def settle(at):
        nonlocal cash,last
        assert last<=at
        if risk:
            tmp=cash
            for j in fidx[np.searchsorted(fidx,last):np.searchsorted(fidx,at)]:
                tmp-=qty@funding[j]
                snap.append((int(j),qty.copy(),tmp))
        cash-=qty@funding[last:at].sum(axis=0)
        last=at
    def advance(at,include=False):
        nonlocal cash
        for stamp in sorted(h for h in queue if h<at or (include and h==at)):
            settle(stamp)
            for j,amount,fill,oid in queue.pop(stamp):
                qty[j]+=amount
                cash-=amount*fill+abs(amount*fill)*fee
                journal.append([oid,j,stamp,float(fill),float(amount)])
                outstanding[j]-=amount
            if risk:snap.append((stamp,qty.copy(),cash))
    def value(at):
        mark=a[at-1,:,3] if at else price
        bal=cash-qty@funding[last:at].sum(axis=0)
        return bal+qty@mark,bal,mark
    for i,(t,m,o,e,depth) in enumerate(terms):
        initial=nav[-1]
        common=weights[max(0,i-lag+1)].copy()
        v7=common[4:]*initial
        hold.append(v7)
        queue={};outstanding=np.zeros(7)
        for day,at,submit,offset,kind in groups[i]:
            on=kind=='common'
            if not on:
                advance(at)
                equity,bal,anchor=value(at)
                days.append((day,at,equity,bal,qty.copy(),0.))
                if policy is None:continue
                result=policy(i,day,kind,equity,initial,common,qty.copy(),anchor,lag)
                if result is None:continue
                target=result
            else:
                anchor=a[t-1,:,3] if t else price
                equity=initial
                target=common*initial/anchor
            advance(submit,True)
            settle(submit)
            px=a[submit,:,0]
            eq=cash+qty@px
            assert eq>0
            held=qty*px/eq
            planned=target*px/eq
            if hybrid:held[4:]=planned[4:]=v7/eq
            elif not on:
                # No credit for V7 exits until filled. Reserve all pending same-side additions.
                inc=np.where(outstanding[4:]*qty[4:]>=0,outstanding[4:],0.)
                planned[4:]=(qty[4:]+inc)*px[4:]/eq
            planned[(planned*held<0)&(abs(qty)>=lot*.5)]=0.
            keep=p.overlap(held,planned)
            f=prev.fraction(held,planned-keep,keep-held,(0,1.) if key==BASE else (20,.85),eq)
            request=np.trunc(((keep+f*(planned-keep)-held)*eq/px)/lot)*lot
            if not on:request[4:]=0.
            request[(abs(request*px)<minimum)&(request*qty>=0)]=0.
            reduce=(request*qty<0)&(abs(qty)>=lot*.5)
            rotate=reduce.any() and np.any((~reduce)&(request!=0))
            events.append((day,kind,float(f),float(eq),float(abs(request*anchor).sum())))
            for j,r in enumerate(request):
                if not r:continue
                buy=r>0
                stop=min(len(a),submit+1440) if j<4 else e
                stages=[(submit,o,offset[j]),(o,stop,.005)] if j<4 and submit<o<stop else [(submit,stop,offset[j])]
                remain=abs(r)
                if reduce[j]:
                    if lock and i%10<lock:remain=0.
                    elif cap<1 and (cap>0 or rotate):remain=np.floor(remain*cap/lot[j])*lot[j]
                oid=len(orders)
                quotes=[];filled=notional=0.
                outstanding[j]=r
                for begin,end,dep in stages:
                    if remain<lot[j]*.5:break
                    limit=long_price(anchor[j],a[begin,j,0],buy,dep,tick[j])
                    quotes.append([int(begin),int(end),limit])
                    bars=a[begin+1:end-1,j]
                    vol=np.where(bars[:,1]<limit,bars[:,4]-bars[:,5],0.) if buy else np.where(bars[:,2]>limit,bars[:,5],0.)
                    for h in np.flatnonzero(vol*participation>=lot[j]):
                        amount=min(remain,np.floor(vol[h]*participation/lot[j])*lot[j])
                        queue.setdefault(begin+2+int(h),[]).append((j,amount if buy else -amount,limit,oid))
                        remain-=amount
                        filled+=amount;notional+=amount*limit
                        if remain<lot[j]*.5:break
                orders.append([day,kind,int(j),bool(reduce[j]),float(r),float(anchor[j]),float(filled),float(notional),
                               float(max(0.,abs(r)-filled)),quotes])
        advance(e)
        settle(e)
        credit=float(semi[i]*initial) if hybrid else 0.
        cash+=credit
        mark=a[e-1,:,3]
        closing=cash+qty@mark
        assert closing>0
        nav.append(float(closing))
        gross.append(float((abs(qty*mark).sum()+(abs(v7).sum() if hybrid else 0))/closing))
        days.append((dates[i+1],e,closing,cash,qty.copy(),credit))
        if risk:snap.append((e,qty.copy(),cash))
        advance(len(a),True)
        assert not queue and (i+1==len(terms) or last<=terms[i+1][1])
    # Reconstruct equity independently from price P&L, actual quantities, funding and fees.
    pos=np.trunc(weights[0]*SEED/price/lot)*lot
    if hybrid:pos[4:]=0
    index=cursor=0
    start=SEED
    error=0.
    ledger=[];daily=[SEED]
    for day,at,closing,bal,saved,v in days:
        mark=a[at-1,:,3]
        pnl=pos*(mark-(a[cursor-1,:,3] if cursor else price))
        charge=paid=turn=0.
        while index<len(journal) and journal[index][2]<at:
            _,j,h,fill,amount=journal[index]
            assert cursor<=h
            paid+=pos@funding[cursor:h].sum(axis=0)
            cursor=h
            pos[j]+=amount
            pnl[j]+=amount*(mark[j]-fill)
            charge+=abs(amount*fill)*fee
            turn+=abs(amount*fill)
            index+=1
        paid+=pos@funding[cursor:at].sum(axis=0)
        cursor=at
        error=max(error,abs(start+pnl.sum()+v-paid-charge-closing),abs(bal+pos@mark-closing))
        assert np.max(abs(pos-saved))<1e-8
        daily.append(float(closing))
        if full:ledger.append([day,int(at),float(start),float(bal),float(closing),pos.tolist(),mark.tolist(),pnl.tolist(),v,float(-paid),float(-charge),float(turn)])
        start=closing
    assert error<1e-6 and index==len(journal)
    assert (date.fromisoformat(dates[-1])-date.fromisoformat(dates[0])).days==len(days)
    nav=np.array(nav);daily=np.array(daily)
    stats=z.stats(dates,nav,nav)
    stats.update(max_error=float(error),calendar_dd=float(max(1-daily/np.maximum.accumulate(daily))),
        gross=float(np.mean(gross)),blocked=sum(e[2]<1 for e in events))
    for label,which in [('all',None),('weekend','weekend'),('holiday','holiday'),('exit',True)]:
        rows=[r for r in orders if which is None or (r[3] if which is True else r[1]==which)]
        total=sum(abs(v[4])*v[5] for v in rows)
        stats[label]=dict(orders=len(rows),requested=total,coverage=sum(v[6]*v[5] for v in rows)/total if total else None,
                          filled=sum(v[7] for v in rows),residual=sum(v[8]*v[5] for v in rows))
    if risk:
        stamps,positions,balances=map(np.asarray,zip(*snap))
        assert np.all(np.diff(stamps)>=0)
        usage=np.empty(len(a))
        for left in range(0,len(a),65536):
            right=min(len(a),left+65536)
            at=np.arange(left+1,right+1)
            ix=np.searchsorted(stamps,at,side='right')-1
            pos=positions[ix]*a[left:right,:,3]
            equity=balances[ix]+pos.sum(axis=1)
            assert equity.min()>0
            if hybrid:pos[:,4:]=np.array(hold)[np.searchsorted([v[3] for v in terms],at)]
            w=pos/equity[:,None]
            shock=-np.sign(w)*abs(g.SEVERE*1.1)
            loss=-np.sum(w*shock,axis=1)
            for arr,(caps,rates,cum) in zip((abs(pos*(1+shock))).T,TABLE):
                k=np.searchsorted(caps,arr)
                loss+=1.05*(arr*rates[k]-cum[k])/equity
            usage[left:right]=loss
        stats['risk']=g.overview(np.maximum.reduceat(usage,[v[0] for v in terms]),dates[:-1])
    result=dict(nav=nav.tolist(),calendar=daily.tolist(),gross=gross)
    if full:result.update(ledger=ledger,orders=orders,events=events,fills=journal)
    return stats,result


long_price=u.long.j.passive_price


def run():
    meta=d.protocol('expanded')
    meta.update(strategy_id='Z3.62',strategy_version='0.1.0',baseline=HIGH,controls=REFS,variants={k:'unchanged' for k in REFS},
      windows=WINDOWS,parameters=dict(seed=SEED,scenarios=['normal','delay']),
      execution='共同日沿用Z3.58时钟及08被动报价。休市日UTC20估值并入账，不产生额外委托。独立核对每个自然日的持仓损益与现金余额。',
      scoring='三个窗口各10万起，冻结目标与V7。正常和晚一日共同收盘净值逐项一致，资金恒等式误差小于1e-6 USDT。基准复核不选参。')
    meta['data_visibility'].update(inputs={k:z.pool.shared.old.verified(src.folder(k)) for k in WINDOWS},script=x.Z1.digest(Path(__file__)))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',meta)
        source=read_json(src.TARGETS/'ledger.json')
        results={};ledger={}
        lines=['# Z3.62 自然日统一权益账本 v0.1.0','','|窗口|成本|策略|累计收益|共同回撤|逐日回撤|误差U|','|---|---|---|---:|---:|---:|---:|']
        for win in WINDOWS:
            orig=read_json(src.folder(win)/'ledger.json')['paths']
            sl,dates,data=calendar(win,source)
            results[win]={};ledger[win]=dict(dates=dates,origin=data[-1],paths={})
            for cost,t in source['paths'].items():
                results[win][cost]={};ledger[win]['paths'][cost]={}
                for k in REFS:
                    a=results[win][cost][k]={};l=ledger[win]['paths'][cost][k]={}
                    for tag in ('normal','delay'):
                        v,b=replay(data,dates,np.asarray(t[k]['target'])[sl],np.array(t[k]['semi'])[sl][:-1] if win!='native' else None,x.Z1.FEES[cost],k,tag=tag,full=tag=='normal')
                        np.testing.assert_allclose(b['nav'],orig[cost][k]['nav' if tag=='normal' else tag],rtol=1e-10)
                        a[tag]=v;l[tag]=b
                    v=a['normal']
                    lines.append(f"|{win}|{cost}|{k}|{v['total']:.2%}|{v['drawdown']:.2%}|{v['calendar_dd']:.2%}|{v['max_error']:.2g}|")
                print(win,cost,'verified',flush=True)
        d.save(RUN,meta,dict(results=results),ledger,lines)


if __name__=='__main__':
    run()

