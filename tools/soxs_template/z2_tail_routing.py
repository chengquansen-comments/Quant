"""Compare which sleeve to scale under identical precommitted joint-stress signals."""
from pathlib import Path
import numpy as np
from tools.data_center.storage import atomic_write
from tools.market import jm8_v11
from . import z2_tail_attribution as t
from .backtest_catalog import catalog_lock, read_json

x,src = t.x,t.src
RUN = t.RUN.with_name('z2-tail-routing_20261219')
CASES = {f'z2-tail-route-{mode}-p{q}@0.1.0':(mode,q)
         for mode in ('both','crypto','v7','contribution') for q in (75,80,85,90)}


def contribution(returns, weights, start):
    shares = []
    for i,w in enumerate(weights,start):
        weighted = returns[i-60:i]*w
        component = np.maximum(np.cov(weighted.T,ddof=1).sum(axis=1),0)
        shares.append(component/component.sum() if component.sum()>0 else w)
    return np.array(shares)


def path(nav, pnl, exposure, cut, fee):
    # Keep the frozen allocator's paid transfer fees. Charge the overlay separately.
    growth = nav[1:]/nav[:-1] - (pnl*cut[:-1]).sum(axis=1)
    turnover = (np.abs(np.diff(cut,axis=0))*exposure[1:]).sum(axis=1)
    assert np.min(growth)>0
    return np.r_[1.,np.cumprod(growth*(1-fee*turnover))]*nav[0]


def routing(flag, mode, rc, lag):
    # Consecutive signals add a second tranche. One tranche remains on the first recovery day.
    past = np.r_[False,flag[:-1]]
    prior_two = past & np.r_[False,False,flag[:-2]]
    tranche = .1*(flag.astype(int)+(flag & past).astype(int)+(~flag & prior_two).astype(int))
    size = np.r_[np.zeros(lag),tranche[:-lag]]
    if mode == 'contribution':
        # Lock the split at the start of a continuous protection episode.
        starts = (size>0)&(np.r_[0.,size[:-1]]==0)
        index = np.maximum.accumulate(np.where(starts,np.arange(len(size))-lag,0))
        split = rc[index]
    else:
        split = np.array({'both':[1.,1.], 'crypto':[1.,0.], 'v7':[0.,1.]}[mode])
    return size[:,None]*split


def analyze(cost, dates, marks, start, expected, market, prior):
    fee = x.Z1.FEES[cost]
    prices,gross = marks[:,:,0],marks[:,:,1]
    sim = t.engine.outer(dates,prices,gross,x.Z1.RULE,start=start,vol=t.risk.previous.targets(prices)['vol252'],
                         fee_rate=fee,seed=x.Z1.SEED,detail=True)
    dates = dates[start:]
    nav = sim['nav']
    weights = sim['leg']/nav[:,None]
    np.testing.assert_allclose(nav,[r['equity'] for r in expected],rtol=1e-11)
    np.testing.assert_allclose(sim['gross'],[r['gross'] for r in expected],rtol=1e-11)
    returns = prices[1:]/prices[:-1]-1
    pnl = weights[:-1]*returns[start:]
    exposure = weights*gross[start:]
    rc = contribution(returns,weights,start)
    score = t.signals(gross[start-252:],returns[start-252:],weights)[1][:,2]
    signed = []
    for i,d in enumerate(dates):
        values = market[d]['close_signed_notional']
        v = np.array([values[k] for k in ('SOXL','SOXS','SPY')])
        total = abs(v).sum()
        if not total:
            assert exposure[i,1]<1e-10
        signed.append(v*exposure[i,1]/total if total else v)
    signed = np.array(signed)
    worst = np.argsort(np.diff(np.log(nav)))
    stats = {}
    for name,mask in {'short_soxs':signed[:,1]<0,'both_long_sector':(signed[:,0]>0)&(signed[:,1]<0)}.items():
        stats[name] = {}
        for lag in (1,2):
            valid = np.arange(lag-1,len(nav)-1)
            index = valid-lag+1
            active = mask[index]
            stats[name][lag] = dict(days=int(active.sum()),all_days=len(valid),
                worst65=int(mask[worst[:65]-lag+1].sum()),worst13=int(mask[worst[:13]-lag+1].sum()),
                mean_return=float(np.mean((nav[1:]/nav[:-1]-1)[valid[active]])))
    results = {x.BASE:dict(full=t.risk.metrics(nav,dates,nav))}
    history = dict(dates=dates,signed_v7=signed.tolist(),risk_shares=rc.tolist(),base=nav.tolist(),cases={})
    for key,(mode,q) in CASES.items():
        flag = np.zeros(len(nav),dtype=bool)
        flag[252:] = score[252:]>np.percentile(np.lib.stride_tricks.sliding_window_view(score,252)[:-1],q,axis=1)
        if q in (80,90):
            assert [d for d,f in zip(dates,flag) if f]==prior['results'][f'z2-tail-joint-p{q}@0.1.0']['signals']
        def simulate(active,lag):
            return path(nav,pnl,exposure,routing(active,mode,rc,lag),fee)
        cut = routing(flag,mode,rc,1)
        curve = path(nav,pnl,exposure,cut,fee)
        if mode=='both':
            np.testing.assert_allclose(1-cut[:,0],t.staged(flag,1),atol=1e-12)
        average = (exposure*cut).sum(axis=0)/exposure.sum(axis=0)
        flat = path(nav,pnl,exposure,np.broadcast_to(average,cut.shape),fee)
        np.testing.assert_allclose((exposure*(1-cut)).mean(axis=0),(exposure*(1-average)).mean(axis=0))
        m = t.risk.metrics(curve,dates,nav)
        omitted = {}
        for a,b in np.flatnonzero(np.diff(np.r_[False,flag,False].astype(int))).reshape(-1,2):
            removed = flag.copy()
            removed[a:b] = False
            omitted[dates[a]] = t.engine.nav_stats(simulate(removed,1),dates)['calmar']
        worst_start = min(omitted,key=omitted.get)
        results[key] = dict(full=m,matched=t.risk.metrics(flat,dates,nav),gross=float((exposure*(1-cut)).sum(axis=1).mean()),
            delayed=t.risk.metrics(simulate(flag,2),dates,nav),omitted=omitted,worst_start=worst_start,
            early=t.risk.metrics(curve[:dates.index('2023-12-29')+1],dates[:dates.index('2023-12-29')+1],nav[:dates.index('2023-12-29')+1]),
            late=t.risk.metrics(curve[dates.index('2023-12-29'):],dates[dates.index('2023-12-29'):],nav[dates.index('2023-12-29'):]),
            native=t.risk.metrics(curve[-95:],dates[-95:],nav[-95:]),relative=float(curve[-1]/nav[-1]-1))
        history['cases'][key] = dict(nav=curve.tolist(),cut=cut.tolist())
        print(cost,key,round(m['calmar'],3),flush=True)
    return dict(results=results,direction=stats),history


def run():
    frozen = read_json(t.RUN/'protocol.json')
    ref = read_json(t.RUN/'results.json')
    hashes = {x.Z1.REPO/k:v for k,v in frozen['data_visibility']['inputs'].items()}
    hashes.update({src.RUN/k:v for k,v in frozen['data_visibility']['hashes'].items()})
    hashes.update({t.RUN/'protocol.json':ref['protocol_sha256'],t.RUN/'report.md':ref['artifacts_sha256']['report.md']})
    x.Z1.verify_hashes(hashes)
    protocol = dict(frozen,strategy_id='z2-tail-routing',variants=CASES,
        parameters=dict(lookback=60,history=252,thresholds=[75,80,85,90],steps=[.1,.2],lags=[1,2]),
        execution='同一两仓同跌信号，纽约共同收盘确认，下一共同收盘生效，连续确认加一档，解除每日恢复一档。两仓各减、单仓减、两仓按正方差贡献分摊同一缩减系数。风险份额锁定在首次信号收盘。母组合分账及其调拨费用冻结，现金无息，另扣换手。',
        scoring='每仓平均名义分别匹配，延迟、逐段删除、原生段及最大回撤次数。历史归因含代理。',
        parent_sha256=x.Z1.digest(t.RUN/'results.json'),script=x.Z1.digest(Path(__file__)))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        snap = read_json(x.b.RUN/'ledger.json')
        anchors = read_json(x.b.D.RESEARCH.P.RUN/'anchor_marks.json')['anchors']
        archive = read_json(src.RUN/'ledger.json')
        ext = read_json(src.RUN/'v7_extension.json')['books']
        market = read_json(x.b.D.CLOCK.AUDIT/'v7_input_export.json')
        tail = read_json(src.RUN.parent/'z2-joint-order-replay_20261211/v7_order_inputs.json')['scenario']
        days = x.r.days_between(x.r.FIRST,src.LAST)
        clocks = x.PH.F.schedule(min(snap['clocks']),src.LAST)
        sessions = sorted(clocks)
        start = sessions.index(snap['portfolio_start'])
        ctx,plans,prices,_ = src.targets_and_prices(read_json(src.RUN/'hype_extension.json'))
        basket,checks,levels = src.setup_week(prices,days)
        results,ledger = {},{}
        for cost in x.Z1.FEES:
            native = src.replay(ctx[cost],plans[cost][x.PARENT],x.BASE)
            raw = anchors[cost] | {'crypto_hour':native['hourly']}
            pair = src.rebind(x.r.fixed_pair,LAST=src.LAST)(cost,raw,sessions,clocks,ext[cost],prices,raw['v7_existing'])
            week = x.b.official.weekly_schedule(days,basket,checks,levels,pair['daily'])
            daily = {x.r.closes(d):v for d,v in pair['daily'].items()}
            common = {clocks[d][1]:v for d,v in pair['common'].items()}
            tape,_ = x.r.nightly(daily,common,week,x.Z1.FEES[cost])
            marks = np.array([[tape[clocks[d][1]],pair['semi'][d]] for d in sessions])
            results[cost],ledger[cost] = analyze(cost,sessions,marks,start,archive[cost][x.BASE]['portfolio'],
                market[cost]['market']|tail[cost]['market'],ref['results'][cost])
        lines = ['# Z2 同跌保护分仓对照 v0.1.0','', '正式基准 z2@1.3.0，2021-10-06 至 2026-12-10，含代理预热。','',
            '|方案|成本|年化|最大回撤|≥10%次数|Calmar|分仓同敞口Calmar|上行捕获|晚一日Calmar|撤销单段最低Calmar|原生段收益|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for key in (x.BASE,*CASES):
            for cost,table in results.items():
                a = table['results'][key]
                m = a['full']
                low = min(a.get('omitted',{'base':m['calmar']}).values())
                recent = a.get('native',t.engine.nav_stats(ledger[cost]['base'][-95:],sessions[-95:]))
                lines.append(f"|{key}|{cost}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['dd10']}|{m['calmar']:.3f}|{a.get('matched',m)['calmar']:.3f}|{m['capture']:.2%}|{a.get('delayed',m)['calmar']:.3f}|{low:.3f}|{recent['total']:.2%}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'ledger.json',ledger)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={f:x.Z1.digest(RUN/f) for f in ('report.md','ledger.json')},results=results))


if __name__=='__main__':
    run()
