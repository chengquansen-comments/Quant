"""Preserve crypto orders to 08:00 and verify all fill quantities."""
import numpy as np
from tools.data_center.storage import atomic_write
from . import z3_orders as core
from .z3_orders import (long,x,SEED,SH,g,TABLE,p,s,inp,read_json,catalog_lock,Path)

RUN=core.RUN.with_name('z3-orders-expiry-verified_20261219')

def native(inputs,w,case,cost,lag):
    # Minute tape only determines fill eligibility and mark P&L.
    a,funding,terms,tick,lot,minimum=inputs
    fee=x.Z1.FEES[cost]
    participation=.01 if cost=='main' else .005
    price=a[0,:,0]
    qty=np.trunc(w[0]*SEED/price/lot)*lot
    cash=SEED-qty@price
    nav=[SEED];logs=[];peaks=[];endpoints=[];blocked=0
    cursor=0
    journal=[]
    for i,(t,m,o,e,offset) in enumerate(terms):
        anchor=a[t-1,:,3] if t else a[0,:,0]
        cash-=qty@funding[cursor:m].sum(axis=0)
        px=a[m,:,0]
        eq=cash+qty@px
        goal=w[max(0,i-lag+1)]*nav[-1]/anchor
        held=qty*px/eq
        target=goal*px/eq
        keep=p.overlap(held,target)
        f=core.fraction(held,target-keep,keep-held,case,eq)
        blocked+=int(f<1)
        request=(keep+f*(target-keep)-held)*eq/px
        request=np.trunc(request/lot)*lot
        request[(abs(request*px)<minimum)&(request*qty>=0)]=0.
        peaks.append((qty*px+np.where(request*qty>=0,request*px,0.))/eq)
        # Integrate executed quantities and funding at the actual simulated fill times.
        changes={}
        for j,r in enumerate(request):
            if not r:continue
            buy=r>0
            deadline=min(len(a),m+1440) if j<4 else e
            stages=[(m,deadline,offset[j])]
            if j<4 and m<o<deadline:
                stages=[(m,o,offset[j]),(o,deadline,.005)]
            remaining=abs(r)
            count=0
            value=0.
            stages_log=[]
            for begin,stop,dep in stages:
                if remaining<lot[j]*.5:break
                limit=long.j.passive_price(anchor[j],a[begin,j,0],buy,dep,tick[j])
                stages_log.append([begin,stop,limit,remaining])
                data=a[begin+1:stop-1,j]
                available=np.where(data[:,1]<limit,data[:,4]-data[:,5],0.) if buy else np.where(data[:,2]>limit,data[:,5],0.)
                for h in np.flatnonzero(available*participation>=lot[j]):
                    amount=min(remaining,np.floor(available[h]*participation/lot[j])*lot[j])
                    at=begin+2+int(h)
                    journal.append([i,j,at,limit,amount if buy else -amount])
                    changes.setdefault(at,[]).append((j,amount if buy else -amount,limit))
                    remaining-=amount
                    count+=1
                    value+=amount*limit
                    if remaining<lot[j]*.5:break
            logs.append([i,j,float(r),float(abs(r)-remaining),float(value),float(remaining*anchor[j]),float(abs(r)*anchor[j]),count,stages_log])
        prev=m
        changes.setdefault(e,[])
        for at,fills in sorted(changes.items()):
            cash-=qty@funding[prev:at].sum(axis=0)
            if at==e:nav.append(float(cash+qty@a[e-1,:,3]))
            for j,q,price in fills:
                qty[j]+=q
                cash-=q*price+abs(q*price)*fee
            prev=at
            mark=a[at-1,:,3]
            endpoints.append((qty*mark,cash+qty@mark))
        cursor=prev
        assert nav[-1]>0
    n=np.array(nav)
    pos,eq=map(np.asarray,zip(*endpoints))
    pressure=g.stress(pos/eq[:,None],SH['severe110'],eq,TABLE)
    return dict(total=float(n[-1]/n[0]-1),dd=float(max(1-n/np.maximum.accumulate(n))),orders=len(logs),
        partial=sum(0<v[3]<abs(v[2])-1e-8 for v in logs),split=sum(v[-1]>1 for v in logs),
        unfilled=sum(v[3]==0 for v in logs),filled=sum(v[4] for v in logs),residual=sum(v[5] for v in logs),
        coverage=1-sum(v[5] for v in logs)/sum(v[6] for v in logs),blocked=blocked,
        worst_fill_buffer=float(1-pressure.max()),nav=nav,logs=logs,journal=journal)



def run():
    prev=read_json(core.RUN/'protocol.json')
    for k,v in prev['data_visibility']['files'].items():assert x.Z1.digest(x.Z1.REPO/k)==v
    hashes=p.z.pool.shared.old.verified(core.RUN)
    protocol=dict(prev,strategy_id='z3-orders-expiry',strategy_version='0.1.1',
        execution='补充原生独立短窗。加密订单到次日北京08，保留纽约收盘后余量，样本尾截断。其余同首轮。无周末新信号。',
        scoring='只对照截断差异，不选参，长窗验收不变。',data_visibility=dict(prev['data_visibility'],parent=hashes,script=x.Z1.digest(Path(__file__))))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        panel=read_json(inp.PANEL)
        dates=panel['dates']
        clocks=x.PH.F.schedule(dates[0],dates[-1])
        tail=[long.j.v7.weather.REPORTS/('v7_'+d.replace('-','')+'_close_inputs')/'binance_completed_session.json' for d in dates if d>'2026-11-25']
        minutes=core.native_inputs(panel,read_json(core.MAN),clocks,tail)
        books=read_json(s.RUN/'ledger.json')
        old=read_json(s.OLD)
        ext=read_json(s.TAIL)['scenario']
        out={}
        fills={}
        rows=['# Z3.18 至 Z3.21 加密完整挂期补验 v0.1.1','','2026-07-29 至 2026-12-10，同一盘面每次仅换限额。收益为累计。','',
          '|版本|成本|额外延迟日|收益|回撤|订单|到期部分成交|无成交|成交名义覆盖|限增日|','|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
        for c,b in books.items():
            ctx=g.reconstruct(b,c,old[c],ext[c],1)
            refs={k:p.replay(b,ctx,TABLE,SEED,k)[1][-95:] for k in core.CONTROLS}
            out[c]={}
            for k in core.NAMES:
                out[c][k]={}
                for lag in (1,2):
                    a=native(minutes,refs.get(k,refs[core.STD]),core.CASES.get(k,(0,1)),c,lag)
                    journal=a.pop('journal')
                    logs=a.pop('logs')
                    assert abs(sum(abs(v[4])*v[3] for v in journal)-a['filled'])<1e-5
                    import hashlib,json
                    record=dict(orders=logs,fills=journal,nav=a.pop('nav'))
                    ident=hashlib.sha256(json.dumps(record,sort_keys=True).encode()).hexdigest()
                    fills[ident]=record
                    out[c][k][lag]=dict(a,path=ident)
                    rows.append(f"|{k}|{c}|{lag-1}|{a['total']:.2%}|{a['dd']:.2%}|{a['orders']}|{a['partial']}|{a['unfilled']}|{a['coverage']:.2%}|{a['blocked']}|")
        atomic_write(RUN/'report.md',('\n'.join(rows)+'\n').encode())
        p.jm8_v11.write_frozen(RUN/'ledger.json',dict(dates=dates[-95:],start=long.feed.START,symbols=g.SYMS,paths=fills))
        p.jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.1',protocol_sha256=x.Z1.digest(RUN/'protocol.json'),
            artifacts_sha256={v:x.Z1.digest(RUN/v) for v in ('report.md','ledger.json')},results=out))


if __name__=='__main__':
    run()

