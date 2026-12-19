"""Build a common-close eight-leg shadow panel from frozen Z2 inputs."""
from collections import defaultdict
from pathlib import Path
import numpy as np
from tools.market import jm8_v11
from . import z2_bottom_entry_through_latest as src, z2_sharing as shared
from .backtest_catalog import catalog_lock, read_json

x = src.x
ROOT = shared.SOURCE.parent
RUN = ROOT/'z3-sleeves-verified_20261219'
CRYPTO = ('BTCUSDT','ETHUSDT','SOLUSDT','HYPEUSDT')
ASSETS = CRYPTO + ('SOXS','SOXL','SPY')
LEGS = CRYPTO + ('short-SOXX','short-SMH','long-SOXX','long-SMH')
OLD = x.b.D.CLOCK.AUDIT/'v7_input_export.json'
TAIL = ROOT/'z2-joint-order-replay_20261211/v7_order_inputs.json'


def crypto_segment(fn, series, goals, slip, parent, options, times):
    book,audit = fn(series,goals,slip,parent_targets=parent,audit_start=times[0]-src.HOUR,
                    audit_stop=times[-1],**options)
    assert book['status']=='complete' and not audit['alerts']
    daily = {x.r.closes(r['date']):r for r in book['ledger']}
    points = {a['timestamp']+src.HOUR:a['closing'] for a in audit['audit']}
    tape = {s:{r[0]:r for r in rows} for s,rows in series.items()}
    fills = defaultdict(list)
    for f in book['fills']:
        fills[f['timestamp']].append(f)
    inventory = np.zeros(4)
    wallet = np.zeros(4)
    result = {}
    first = next(iter(series.values()))[0][0]
    wanted = set(times)
    for stamp in range(first,times[-1]+1,src.HOUR):
        if stamp in daily:
            inventory = np.array([daily[stamp]['positions'].get(s,0.) for s in CRYPTO])
        if stamp in wanted:
            if stamp in daily:
                row = daily[stamp]
                value = np.array([row['leverage'].get(s,0.)*row['equity'] for s in CRYPTO])
            else:
                row = points[stamp]
                value = inventory*np.array([tape[s][stamp-src.HOUR][5] if s in tape else 0. for s in CRYPTO])
            result[stamp] = row['equity'],value,wallet+value
        if stamp==times[-1]:
            break
        for s,rows in tape.items():
            r = rows[stamp]
            k = CRYPTO.index(s)
            wallet[k] -= inventory[k]*r[6]*r[7]
        for f in fills[stamp]:
            k = CRYPTO.index(f['symbol'])
            inventory[k] += f['delta']
            wallet[k] -= f['delta']*f['price']+f['fee']
    assert set(result)==wanted
    return result


def panel(context,plan,book,market):
    cfg,cost,slip,pre,pre_market,market4,opts,closes,_,build,_ = context
    dates = book['dates']
    clocks = x.PH.F.schedule(dates[0],dates[-1])
    times = [clocks[d][1] for d in dates]
    seam = closes[x.SEAM]
    before = {s:[r for r in rows if r[0]<seam] for s,rows in pre_market.items()}
    left = crypto_segment(pre['engine'],before,plan[0],slip,pre['parent'],pre['opts'],[t for t in times if t<=seam])
    right = crypto_segment(build(),market4,plan[1],slip,cfg['parent'],opts,[t for t in times if t>=seam])
    data = shared.prepare(book,cost)
    _,base,shares,returns,_,gross,*_ = data
    signed = np.zeros((len(dates),8,7))
    parts = np.zeros((len(dates)-1,8))
    errors = []
    for i,(d,t) in enumerate(zip(dates,times)):
        segment = left if t<seam else right
        equity,value,acc = segment[t]
        if t==seam:
            value=left[t][1]
        if sum(abs(value))>0:
            signed[i,:4,:4] = np.diag(value/sum(abs(value))*gross[i,0])
        m=market[d]
        legs=np.zeros((4,3))
        for k,(symbol,q) in enumerate(m['closed']):
            if symbol and q:
                price=m['close_signed_notional'][symbol]/m['close_signed_quantity'][symbol]
                legs[k,ASSETS.index(symbol)-4]=q*m['units'][k]*price
        np.testing.assert_allclose(legs.sum(axis=0),[m['close_signed_notional'][s] for s in ASSETS[4:]],rtol=1e-9,atol=1e-9)
        total=abs(legs.sum(axis=0)).sum()
        if total>0:
            signed[i,4:,4:]=legs*(gross[i,1]/total)
        if i==len(dates)-1:
            break
        next_equity,_,next_acc=segment[times[i+1]]
        delta=(next_acc-acc)/equity
        errors.append(abs(delta.sum()-(next_equity/equity-1)))
        raw_gross=abs(segment[t][1]).sum()/equity
        parts[i,:4]=delta*(gross[i,0]/raw_gross if raw_gross>1e-9 and t!=seam else 1.)
        next_v=market[dates[i+1]]
        # Strip internal capital transfers and cash reserves before attributing P&L.
        def unit_nav(row):
            return (np.array(row['sleeve_nav'])-row['reserves'])/row['units']
        assert min(m['units'])>0 and min(next_v['units'])>0
        dnav=(unit_nav(next_v)-unit_nav(m))*m['units']
        parts[i,4:]=dnav*(gross[i,1]/total if total else 0.)
    np.testing.assert_allclose(abs(signed[:,:4].sum(axis=1)).sum(axis=1),gross[:,0],atol=1e-8)
    np.testing.assert_allclose(abs(signed[:,4:].sum(axis=1)).sum(axis=1),gross[:,1],atol=1e-8)
    remainder=returns-np.column_stack([parts[:,:4].sum(axis=1),parts[:,4:].sum(axis=1)])
    assert max(errors)<1e-8
    print(cost,'raw error',max(errors),'residual',np.percentile(abs(remainder),[50,95,100],axis=0),flush=True)
    return dict(dates=dates,base=base['nav'].tolist(),shares=shares.tolist(),returns=returns.tolist(),
                signed=signed.tolist(),parts=parts.tolist(),remainder=remainder.tolist(),max_raw_error=max(errors))


def run():
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        hashes={p.name:shared.old.verified(p) for p in (shared.SOURCE,src.RUN)}
        protocol=dict(strategy_id='z3-sleeves',strategy_version='0.1.0',baseline=x.BASE,capital=x.Z1.SEED,
            costs=x.Z1.FEES,windows=['2021-10-06',x.SEAM,'2026-12-10'],parameters=dict(legs=LEGS,assets=ASSETS),
            scoring='逐日核对原净值、两仓总名义及V7合约净量。剩余损益保留在各自子仓。',
            execution='沿用原日线授权，按纽约共同收盘记录，切换日旧仓估值、新仓起算。小时数据只用于估值与资金费。',
            data_visibility=dict(hashes=hashes,sources={str(p.relative_to(x.Z1.REPO)):x.Z1.digest(p)
                for p in (OLD,TAIL,Path(__file__),Path(src.__file__),Path(shared.__file__))}))
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        ctx,plans,_,_=src.targets_and_prices(read_json(src.RUN/'hype_extension.json'))
        original=read_json(OLD)
        recent=read_json(TAIL)['scenario']
        books=read_json(shared.SOURCE/'ledger.json')
        rows={c:panel(ctx[c],plans[c][x.PARENT],book,original[c]['market']|recent[c]['market']) for c,book in books.items()}
        jm8_v11.write_frozen(RUN/'ledger.json',rows)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={'ledger.json':x.Z1.digest(RUN/'ledger.json')}))


if __name__=='__main__':
    run()
