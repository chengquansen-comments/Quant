"""Z2 transfer-neutral loss attribution and delayed tail-risk overlays."""
from pathlib import Path
from math import ceil
import numpy as np
from tools.data_center.storage import atomic_write
from tools.market import jm8_v11
from . import z2_asymmetric_budget as risk
from .backtest_catalog import read_json, catalog_lock

src,x,engine = risk.source,risk.x,risk.engine
RUN = src.RUN.parent/'z2-tail-attribution_20261219'
CASES = {f'z2-tail-{mode}-p{q}@0.1.0':(mode,q) for mode in ('gross','cov','joint') for q in (80,90,95)}


def signals(gross, returns, shares):
    score = np.zeros((len(shares),3))
    for i,w in enumerate(shares):
        j = i+252
        past = returns[j-60:j]
        base = np.sqrt(np.mean(gross[j-60:j]**2,axis=0))
        current = w*gross[j]/np.maximum(base,1e-6)
        hypothetical = past @ current
        score[i] = w@gross[j],np.std(hypothetical,ddof=1),np.mean(np.minimum(past,0).prod(axis=1))*current.prod()
    flags = {}
    for key,(mode,q) in CASES.items():
        v = score[:,('gross','cov','joint').index(mode)]
        flag = np.zeros(len(v),dtype=bool)
        windows = np.lib.stride_tricks.sliding_window_view(v,252)
        flag[252:] = v[252:]>np.percentile(windows[:-1],q,axis=1)
        flags[key] = flag
    return flags,score


def staged(flag,lag):
    s = np.ones(len(flag))
    for i in range(lag,len(flag)):
        j = i-lag
        target = .8 if flag[j] and j and flag[j-1] else (.9 if flag[j] else 1.)
        s[i] = s[i-1]+np.clip(target-s[i-1],-.1,.1)
    return s


def analyze(days, marks, first, cost, expected, market):
    start = days.index(first)
    prices,gross = marks[:,:,0],marks[:,:,1]
    sim = engine.outer(days,prices,gross,x.Z1.RULE,start=start,vol=risk.previous.targets(prices)['vol252'],
                       fee_rate=x.Z1.FEES[cost],seed=x.Z1.SEED,detail=True)
    dates = days[start:]
    nav = sim['nav']
    assert dates==[r['date'] for r in expected]
    np.testing.assert_allclose(nav,[r['equity'] for r in expected],rtol=1e-11)
    np.testing.assert_allclose(sim['gross'],[r['gross'] for r in expected],rtol=1e-11)
    weights = sim['leg']/nav[:,None]
    returns = prices[1:]/prices[:-1]-1
    pnl = weights[:-1]*returns[start:]
    rates = nav[1:]/nav[:-1]-1
    fees = {d:fee for d,_,_,fee in sim['trades']}
    fee_rates = np.array([fees.get(d,0)/v for d,v in zip(dates[1:],nav[:-1])])
    np.testing.assert_allclose(pnl.sum(axis=1)-fee_rates,rates,atol=1e-12)
    flags,score = signals(gross[start-252:],returns[start-252:],weights)
    ranking = np.argsort(rates)
    tails,events = {},[]
    for pct in (1,5):
        ix = ranking[:ceil(len(rates)*pct/100)]
        c,v = pnl[ix].T
        tails[str(pct)] = dict(n=len(ix),crypto_larger=int(sum(c<v)),v7_larger=int(sum(v<c)),
            both=int(sum((c<0)&(v<0))),crypto_mean=float(c.mean()),v7_mean=float(v.mean()),
            crypto_loss_share=float(c.sum()/rates[ix].sum()),mean=float(rates[ix].mean()),
            fee=float(fee_rates[ix].mean()),prior_gross=float(sim['gross'][ix].mean()))
    for i in ranking[:65]:
        m = market[dates[i]]
        signed = m['close_signed_notional']
        total = sum(abs(v) for v in signed.values())
        v7 = {s:float(v/total*weights[i,1]*gross[start+i,1]) if total else 0. for s,v in signed.items()}
        events.append(dict(day=dates[i+1],prior=dates[i],portfolio=float(rates[i]),crypto=float(pnl[i,0]),
            semi=float(pnl[i,1]),outer_cost=float(fee_rates[i]),prior_crypto_gross=float(weights[i,0]*gross[start+i,0]),
            prior_v7_signed=v7,prior_gross=float(sim['gross'][i]),scores=score[i].tolist()))
    results = {}
    for key,flag in {x.BASE:np.zeros(len(nav),dtype=bool),**flags}.items():
        scale = staged(flag,1)
        path = risk.overlay(sim,scale,x.Z1.FEES[cost])
        ratio = (scale@sim['gross'])/sim['gross'].sum()
        flat = risk.overlay(sim,np.full(len(scale),ratio),x.Z1.FEES[cost])
        delta = np.diff(np.log(path/flat))
        hit = {}
        for pct in (1,5):
            ix = ranking[:ceil(len(rates)*pct/100)]
            ix = ix[ix>=253]
            hit[str(pct)] = dict(eligible=len(ix),previous_close=int(flag[ix].sum()),
                                  actionable=int(flag[ix-1].sum()),protected=int(sum(scale[ix]<1)))
        results[key] = dict(full=risk.metrics(path,dates,nav),matched=risk.metrics(flat,dates,nav),
            delayed=risk.metrics(risk.overlay(sim,staged(flag,2),x.Z1.FEES[cost]),dates,nav),
            late=risk.metrics(path[-len([d for d in dates if d>='2023-12-29']):], [d for d in dates if d>='2023-12-29'],nav[dates.index('2023-12-29'):]),
            native=risk.metrics(path[-95:],dates[-95:],nav[-95:]),hit=hit,flagged=int(sum(flag)),
            episodes=int(sum(flag[1:]&~flag[:-1])),gross=float(np.mean(sim['gross']*scale)),
            ex_best=float(np.expm1(sum(delta)-max(delta))),signals=[d for d,f in zip(dates,flag) if f])
    return dict(tails=tails,events=events,results=results,transfers=sim['trades'])


def run():
    orig = read_json(src.RUN/'results.json')
    evidence = {'protocol.json':orig['protocol_sha256'],**orig['artifacts_sha256']}
    x.Z1.verify_hashes({src.RUN/k:v for k,v in evidence.items()})
    snap = read_json(x.b.RUN/'ledger.json')
    anchors = read_json(x.b.D.RESEARCH.P.RUN/'anchor_marks.json')['anchors']
    archive = read_json(src.RUN/'ledger.json')
    ext = read_json(src.RUN/'v7_extension.json')['books']
    old = x.b.D.CLOCK.AUDIT/'v7_input_export.json'
    recent = src.RUN.parent/'z2-joint-order-replay_20261211/v7_order_inputs.json'
    market = read_json(old)
    tail = read_json(recent)['scenario']
    days = x.r.days_between(x.r.FIRST,src.LAST)
    clocks = x.PH.F.schedule(min(snap['clocks']),src.LAST)
    sessions = sorted(clocks)
    first = snap['portfolio_start']
    protocol = dict(strategy_id='z2-tail-attribution',strategy_version='0.1.0',baseline=x.BASE,variants=CASES,
        capital=x.Z1.SEED,costs=x.Z1.FEES,windows=[first,'2023-12-29','2026-07-29',src.LAST],
        parameters=dict(lookback=60,history=252,quantiles=[80,90,95],tail=[1,5],precheck_gross_episodes=[54,44,32]),
        execution='纽约共同收盘与前252个得分比较，下一共同收盘减10%，连续两次最高减20%，解除每日恢复10个百分点。原两仓净值及分账路径冻结，额外换手按总名义扣费。',
        scoring='双成本逐日扣除外层调拨，按收益最差1%和5%归因。分开统计前收可见与延迟可执行。比较同敞口、额外延迟、去最佳日。',
        data_visibility=dict(source=src.RUN.name,hashes=evidence,inputs={str(p.relative_to(x.Z1.REPO)):x.Z1.digest(p)
            for p in (old,recent,x.b.RUN/'ledger.json',x.b.D.RESEARCH.P.RUN/'anchor_marks.json',Path(__file__),Path(risk.__file__),Path(src.__file__))}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        ctx,plans,prices,_ = src.targets_and_prices(read_json(src.RUN/'hype_extension.json'))
        basket,checks,levels = src.setup_week(prices,days)
        results = {}
        for cost in x.Z1.FEES:
            native = src.replay(ctx[cost],plans[cost][x.PARENT],x.BASE)
            raw = anchors[cost] | {'crypto_hour':native['hourly']}
            pair = src.rebind(x.r.fixed_pair,LAST=src.LAST)(cost,raw,sessions,clocks,ext[cost],prices,raw['v7_existing'])
            week = x.b.official.weekly_schedule(days,basket,checks,levels,pair['daily'])
            daily = {x.r.closes(d):v for d,v in pair['daily'].items()}
            common = {clocks[d][1]:v for d,v in pair['common'].items()}
            tape,_ = x.r.nightly(daily,common,week,x.Z1.FEES[cost])
            marks = np.array([[tape[clocks[d][1]],pair['semi'][d]] for d in sessions])
            results[cost] = analyze(sessions,marks,first,cost,archive[cost][x.BASE]['portfolio'],
                market[cost]['market']|tail[cost]['market'])
            print(cost,results[cost]['tails'],flush=True)
        lines = ['# Z2 尾部亏损归因与分步防守 v0.1.0','',f'{first} 至 {src.LAST}。历史代理与原生段连续复利。','',
            '|版本|成本|信号段|年化|最大回撤|≥10%次数|Calmar|同敞口Calmar|上行捕获|最差5%均损|最差5%可执行信号数|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for key in (x.BASE,*CASES):
            for cost,table in results.items():
                a = table['results'][key]
                m,h = a['full'],a['hit']['5']
                lines.append(f"|{key}|{cost}|{a['episodes']}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['dd10']}|{m['calmar']:.3f}|{a['matched']['calmar']:.3f}|{m['capture']:.2%}|{m['cvar95']:.2%}|{h['actionable']}/{h['eligible']}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={'report.md':x.Z1.digest(RUN/'report.md')},results=results))


if __name__ == '__main__':
    run()
