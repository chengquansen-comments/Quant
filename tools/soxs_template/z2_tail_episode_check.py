"""Leave out each joint-stress episode and perturb its trailing percentile."""
from pathlib import Path
import numpy as np
from tools.data_center.storage import atomic_write
from tools.market import jm8_v11
from . import z2_tail_attribution as t
from .backtest_catalog import catalog_lock, read_json

RUN=t.RUN.with_name('z2-tail-episode-check_20261219')
CASES={f'z2-tail-joint-p{n}@0.1.0':n for n in (75,80,85,90)}


def run():
    source=read_json(t.RUN/'results.json')
    path=t.src.RUN/'ledger.json'
    frozen=read_json(t.RUN/'protocol.json')
    t.x.Z1.verify_hashes({t.RUN/'protocol.json':source['protocol_sha256'],path:frozen['data_visibility']['hashes']['ledger.json'],
                         t.RUN/'report.md':source['artifacts_sha256']['report.md']})
    protocol=dict(frozen,strategy_id='z2-tail-episode-check',variants=CASES,
        scoring='原80分位逐段删除连续信号，保留前后信号与延迟，75/85/90分位邻档。已见后的反证。',
        parent_sha256=t.x.Z1.digest(t.RUN/'results.json'),script=t.x.Z1.digest(Path(__file__)))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        snap=read_json(t.x.b.RUN/'ledger.json')
        anchors=read_json(t.x.b.D.RESEARCH.P.RUN/'anchor_marks.json')['anchors']
        archive=read_json(path)
        ext=read_json(t.src.RUN/'v7_extension.json')['books']
        x,src=t.x,t.src
        days=x.r.days_between(x.r.FIRST,src.LAST)
        clocks=x.PH.F.schedule(min(snap['clocks']),src.LAST)
        sessions=sorted(clocks)
        first=snap['portfolio_start']
        ctx,plans,prices,_=src.targets_and_prices(read_json(src.RUN/'hype_extension.json'))
        basket,checks,levels=src.setup_week(prices,days)
        results={}
        lines=['# Z2 同跌风险邻档与逐段撤销 v0.1.0','', '对照 z2@1.3.0。已见历史。','',
               '|版本|成本|年化|回撤|Calmar|同敞口Calmar|撤销单段后最低Calmar|','|---|---|---:|---:|---:|---:|---:|']
        for cost in x.Z1.FEES:
            native=src.replay(ctx[cost],plans[cost][x.PARENT],x.BASE)
            raw=anchors[cost] | {'crypto_hour':native['hourly']}
            pair=src.rebind(x.r.fixed_pair,LAST=src.LAST)(cost,raw,sessions,clocks,ext[cost],prices,raw['v7_existing'])
            week=x.b.official.weekly_schedule(days,basket,checks,levels,pair['daily'])
            daily={x.r.closes(d):v for d,v in pair['daily'].items()}
            common={clocks[d][1]:v for d,v in pair['common'].items()}
            tape,_=x.r.nightly(daily,common,week,x.Z1.FEES[cost])
            marks=np.array([[tape[clocks[d][1]],pair['semi'][d]] for d in sessions])
            start=sessions.index(first)
            dates=sessions[start:]
            price,gross=marks[:,:,0],marks[:,:,1]
            fee=x.Z1.FEES[cost]
            sim=t.engine.outer(sessions,price,gross,x.Z1.RULE,start=start,vol=t.risk.previous.targets(price)['vol252'],
                               fee_rate=fee,seed=x.Z1.SEED,detail=True)
            nav=sim['nav']
            np.testing.assert_allclose(nav,[r['equity'] for r in archive[cost][x.BASE]['portfolio']],rtol=1e-11)
            ret=price[1:]/price[:-1]-1
            scores=t.signals(gross[start-252:],ret[start-252:],sim['leg']/nav[:,None])[1][:,2]
            results[cost]={}
            for key,q in CASES.items():
                flag=np.zeros(len(nav),dtype=bool)
                flag[252:]=scores[252:]>np.percentile(np.lib.stride_tricks.sliding_window_view(scores,252)[:-1],q,axis=1)
                scale=t.staged(flag,1)
                curve=t.risk.overlay(sim,scale,fee)
                m=t.risk.metrics(curve,dates,nav)
                if q in (80,90):
                    assert m==source['results'][cost]['results'][key]['full']
                match=scale@sim['gross']/sim['gross'].sum()
                flat=t.risk.overlay(sim,np.full(len(nav),match),fee)
                control=t.risk.metrics(flat,dates,nav)
                episodes={}
                boundaries=np.flatnonzero(np.diff(np.r_[False,flag,False].astype(int))).reshape(-1,2)
                for a,b in boundaries:
                    removed=flag.copy()
                    removed[a:b]=False
                    path_nav=t.risk.overlay(sim,t.staged(removed,1),fee)
                    episodes[dates[a]]=t.engine.nav_stats(path_nav,dates)['calmar']
                worst=min(episodes,key=episodes.get)
                results[cost][key]=dict(full=m,matched=control,omissions=episodes,worst=worst)
                lines.append(f"|{key}|{cost}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['calmar']:.3f}|{control['calmar']:.3f}|{episodes[worst]:.3f} ({worst})|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',
            protocol_sha256=t.x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={'report.md':t.x.Z1.digest(RUN/'report.md')},results=results))


if __name__=='__main__':
    run()
