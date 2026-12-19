from .z3_dual_inputs import *
from . import z3_no_short_oracle as o,z2_baseline_transfer_audit as a
from .z3_ledger_signals import layer
import numpy as np
from . import z3_no_short_readiness as ready
import time
def run():
    snap=read_json(x.b.RUN/'ledger.json')
    anchor=read_json(x.b.D.RESEARCH.P.RUN/'anchor_marks.json')['anchors']
    days=x.r.days_between(x.r.FIRST,LAST)
    clocks=x.PH.F.schedule(min(snap['clocks']),LAST)
    sessions=sorted(clocks)
    prices=read_json(OUT/'prices.json')
    basket,checks,levels=src.rebind(src.setup_week,LAST=LAST)(prices,days)
    saved=read_json(s.shared.SOURCE/'ledger.json')
    oracle=read_json(o.RUN/'ledger.json')
    locked=read_json(s.RUN/'ledger.json')
    v7=read_json(OUT/'v7.json')
    old=read_json(s.OLD)
    pending=read_json(OUT.parent.parent/'reports/v7_low_frequency_plan_20261221.json')['model']
    assert pending['as_of']==LAST
    table=o.g.tiers()
    record={}
    for cost,fee in x.Z1.FEES.items():
        dump=read_json(OUT/(cost+'.json'))
        raw=anchor[cost]|{'crypto_hour':dump['hourly']}
        v=v7[cost]
        pair=src.rebind(x.r.fixed_pair,LAST=LAST)(cost,raw,sessions,clocks,{'book':{'ledger':v['book']}},prices,raw['v7_existing'])
        cash={f['timestamp']:f['target'] for f in pair['crypto_orders']}
        week=x.b.official.weekly_schedule(days,basket,checks,levels,pair['daily'])
        def at(t):return tuple(dump['hourly'][(t-x.PH.CRYPTO_START)//src.HOUR])
        marks={x.r.closes(day):at(x.r.closes(day)) for day in days}
        marks.update({t:at(t) if t>=x.PH.CRYPTO_START else raw['crypto'][day] for day,(_,t) in clocks.items()})
        first,u=layer(marks,cash,fee)
        second,b=layer(first,week,fee)
        M=np.array([[second[clocks[d][1]],pair['semi'][d]] for d in sessions])
        archive=saved[cost]
        np.testing.assert_allclose(M[:len(archive['marks'])],archive['marks'],rtol=1e-9)
        px=M[:,:,0]
        start=sessions.index(snap['portfolio_start'])
        base=a.engine.outer(sessions,px,M[:,:,1],x.Z1.RULE,start=start,vol=a.prev.targets(px)['vol252'],fee_rate=fee,seed=x.Z1.SEED,detail=True)
        shares=base['leg']/base['nav'][:,None]
        np.testing.assert_allclose(shares[:len(archive['dates'])],locked[cost]['shares'],rtol=1e-9)
        market={key:{r[0]:r for r in rows} for key,rows in dump['market'].items()}
        wallet=np.zeros(4)
        def vec(l):return np.array([l.get(k,0.) for k in s.CRYPTO],float)
        points={}
        for t in range(x.r.closes(src.LAST),clocks[LAST][1],src.HOUR):
            if t in {x.r.closes(day) for day in dump['positions']}:
                q=vec(next(r for d,r in dump['positions'].items() if x.r.closes(d)==t))
                if points:np.testing.assert_allclose(q,qty,atol=1e-9)
                qty=q
            for k,sym in enumerate(s.CRYPTO):
                row=market[sym][t]
                wallet[k]-=qty[k]*row[6]*row[7]
            for f in dump['fills']:
                if f['timestamp']==t:
                    k=s.CRYPTO.index(f['symbol'])
                    qty[k]+=f['delta']
                    wallet[k]-=f['delta']*f['price']+f['fee']
            value=qty*np.array([market[k][t][5] for k in s.CRYPTO])
            points[t+src.HOUR]=(value,value+wallet)
        state=oracle[cost]['checkpoint']
        record[cost]=[]
        cap=o.g.p.capacity
        seeds=cap.infer_seeds(old[cost],'2026-07-29','2026-11-18')[0]
        rows={r['date']:r for r in v['book']}
        for i in range(sessions.index(src.LAST),len(sessions)):
            day=sessions[i]
            stamp=clocks[day][1]
            val,acc=points[stamp]
            pos=np.zeros((8,7))
            assert abs(val).sum()>0
            pos[:4,:4]=np.diag(val/abs(val).sum()*M[i,0,1])
            if day==src.LAST:
                np.testing.assert_allclose(pos[:4],np.array(locked[cost]['signed'][-1])[:4],atol=1e-9)
                continue
            m=v['market'][day]
            def price(sym):return m['close_signed_notional'][sym]/m['close_signed_quantity'][sym]
            for k,(sym,q) in enumerate(m['closed']):
                if sym and q:pos[k+4,s.ASSETS.index(sym)]=q*m['units'][k]*price(sym)
            tot=abs(pos[4:].sum(0)).sum()
            if tot:pos[4:]*=M[i,1,1]/tot
            share=shares[i-start]
            cut=x.r.closes(day)
            goal=vec(dump['goals'][day])
            protected=goal*u[cut]*b[cut]
            plan=np.r_[goal*share[0],np.zeros(3)]
            for order in v['orders']:
                if order['signal_date']!=day or not order['stages']:continue
                stage=order['stages'][0]
                if stage['phase']!='pre' or stage['from_minute']!=stamp:continue
                k=cap.LAYOUT.index((order['leg'],order['gauge']))
                unit=m['units'][k]*rows[day]['units']
                if order['leg']=='short':unit/=seeds[order['gauge']]
                sym=order['asset']
                plan[s.ASSETS.index(sym)]+=stage['quantity']*unit*price(sym)/rows[day]['nav']*share[1]
            prev=sessions[i-1]
            prior,prevacc=points[clocks[prev][1]]
            part=(acc-prevacc)*M[i-1,0,1]/abs(prior).sum()
            m0=v['market'][prev] if prev!=src.LAST else read_json(s.TAIL)['scenario'][cost]['market'][prev]
            def unit(y):return (np.array(y['sleeve_nav'])-y['reserves'])/y['units']
            prior_total=sum(abs(t) for t in m0['close_signed_notional'].values())
            part=np.r_[part,(unit(m)-unit(m0))*m0['units']*(M[i-1,1,1]/prior_total if prior_total else 0)]
            ratio=[market[k][stamp-src.HOUR][5]/market[k][clocks[prev][1]-src.HOUR][5] for k in s.CRYPTO]
            for sym in s.ASSETS[4:]:
                q0=m0['close_signed_quantity'][sym]
                ratio.append(price(sym)*q0/m0['close_signed_notional'][sym] if q0 and m['close_signed_quantity'][sym] else 1.)
            if day==LAST:
                assert 'limit_order' in pending['sleeves'][3]['next_open'] and pos[7,4]<0
                plan[4]=-pos[7,4]*share[1]
            frame=dict(ratio=ratio,sleeve_returns=(px[i]/px[i-1]-1).tolist(),base_growth=base['nav'][i-start]/base['nav'][i-start-1],day=day,previous=prev,crypto_cut=cut,close=stamp,protected=protected.tolist(),position=pos.tolist(),share=share.tolist(),plan=plan.tolist(),part=part.tolist(),crypto_return=float(np.log(px[i,0]/px[i-1,0])))
            ready.check_packet(frame,prev)
            z2=np.r_[protected*share[0],pos[4:,4:].sum(0)*share[1]]
            z3=o.advance(state,frame,table,fee)
            record[cost].append(dict(frame=frame,z2=z2.tolist(),z3=z3))
            if day==LAST:
                print(cost,share,z2,z3)
                if cost=='main':
                    vs=pending['sleeves']
                    np.testing.assert_allclose(sum(j['notional_weight'] for j in vs)*share[1],z2[4],atol=1e-7)
                    remaining=sum(j['notional_weight'] for j in vs if 'limit_order' not in j['next_open'])
                    record[cost][-1]['post_exit']=[remaining*share[1],remaining*share[1]*1.05*z3['permitted'][4]]
    current=OUT/'complete.json'
    ready.verify()
    if not current.exists():jm8_v11.write_frozen(current,record)
    assert read_json(current)==record
    for i,row in enumerate(record['main']):
        f=row['frame']
        packet=OUT/(f['day']+'.json')
        inputs={k:v[i]['frame'] for k,v in record.items()}
        if not packet.exists():ready.put_new(packet,dict(strategy=o.OFF,observed_ms=int(time.time()*1000),previous=f['previous'],day=f['day'],inputs=inputs))
        assert read_json(packet)['inputs']==inputs
        path=ready.HOME/'shadow'/packet.name
        if not path.exists():ready.append(packet)
        shadow=read_json(path)
        assert shadow['inputs']==inputs and shadow['rows']=={k:v[i]['z3'] for k,v in record.items()} and not shadow['independent_evidence']
        print(f['day'],'shadow checked',flush=True)
if __name__=='__main__':run()
