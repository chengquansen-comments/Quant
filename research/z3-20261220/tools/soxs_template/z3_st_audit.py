"""Read-only event attribution on the registered historical Z3 path."""
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict
import json
import numpy as np
from . import z3_factorial77 as f
from .z3_official import RECORD, ACTIVE, digest
from tools.data_center.storage import atomic_write
from .backtest_catalog import read_json, catalog_lock

ID = "Z3-ST-Audit"
RUN = f.ROOT / "z3-st-audit_20261221"
write = f.p.jm8_v11.write_frozen
T = (1, 3, 5)
BASE = "Z3.73-20@0.1.0"


def inputs():
    ptr = read_json(ACTIVE)
    assert ptr['strategy'] == BASE == f.FULL and digest(RECORD) == ptr['sha256']
    files = read_json(RECORD)['evidence']
    for name, sha in files.items():
        assert digest(f.x.Z1.REPO / name) == sha, name
    for folder in (f.RUN, f.s.RUN):
        res = read_json(folder / 'results.json')
        assert digest(folder / 'protocol.json') == res['protocol_sha256']
        assert digest(folder / 'ledger.json') == res['artifacts_sha256']['ledger.json']
    src = read_json(f.RUN / 'ledger.json')
    b = read_json(f.s.RUN / 'ledger.json')
    assert all(b[c]['dates'] == src['dates'] for c in b)
    return src, b


def protocol():
    feed = f.tape.feed.ROOT
    files = [RECORD, Path(__file__), Path(f.engine.__file__), Path(f.tape.__file__),
             f.RUN/'ledger.json', f.RUN/'protocol.json', f.RUN/'results.json', f.s.RUN/'ledger.json',
             f.s.OLD, f.s.TAIL, f.tape.q.prev.MAN, feed/'funds.json', feed/'receipts.json', feed/'supplement.json']
    return dict(strategy_id=ID, strategy_version='0.1.0', baseline=BASE, capital=100000,
                windows=['2021-10-06','2026-12-10'], warmup='沿用基线252日，样本首日已有仓位不计',
                costs={'main':.001,'stress':.003}, variants=[], parameters=dict(horizons=T),
                execution='原Z3.62.2模拟成交。纽约共同收盘目标，次日北京时间08时挂单。时钟与成交均不更改。',
                data_visibility='历史归因，后验标签不作输入。原混合长窗，2026-07-29后另列，同期不等于原生七合约重放。',
                scoring='不择优。ETH与SOL由零转正首单，首笔模拟成交后第1/3/5个共同收盘。首单各笔按先进先出，计入实际模拟费用与资金费，剩余按收盘盯市，不虚扣平仓费。未成交单独列，原库存非零单列。V7仅从1到1.25执行日的子仓净值路径。按重叠持仓与五日窗口并组，剔除最佳组，披露年度。无新策略检验或升级。',
                hashes={p.relative_to(f.x.Z1.REPO).as_posix():digest(p) for p in files})


def replay(src, b, data, c, weights=None, tag='normal', full=True):
    semi = np.array(b[c]['returns'])[:,1] * np.array(b[c]['shares'])[:-1,1] * 1.05
    w = np.array(src['targets'][c][BASE]) if weights is None else weights
    stats, book = f.engine.replay(data, src['dates'], w, semi, f.x.Z1.FEES[c], BASE, full=full, tag=tag)
    if weights is None:
        ref = src['paths'][c][BASE]
        np.testing.assert_allclose(book['nav'], ref['nav' if tag == 'normal' else tag], rtol=1e-10)
        if tag == 'normal':
            np.testing.assert_allclose(book['calendar'], ref['calendar'], rtol=1e-10)
    return stats, book


def crypto(src, data, c, book):
    d = src['dates']
    w = np.array(src['targets'][c][BASE])
    bars, funds, terms, _, lots = data[:5]
    ends = np.array([t[3] for t in terms])
    fee = f.x.Z1.FEES[c]
    order = {(v[0],v[2]):i for i,v in enumerate(book['orders'])}
    by_leg = defaultdict(list)
    for oid,j,h,p,q in book['fills']:
        by_leg[j].append((h,oid,p,q))
    rows = []
    for j in (1,2):
        funding = np.r_[0., np.cumsum(funds[:,j])]
        fills = by_leg[j]
        start_qty = np.trunc(w[0,j]*f.SEED/bars[0,j,0]/lots[j])*lots[j]
        for i in np.flatnonzero((w[:-1,j]==0)&(w[1:,j]>0))+1:
            stop = next((z for z in range(i+1,len(d)) if w[z,j]==0),len(d))
            row = dict(asset=['BTC','ETH','SOL'][j], date=d[i], index=int(i), end=stop,
                       duration=stop-int(i) if stop<len(d) else None, path=[])
            rows.append(row)
            oid = order.get((d[i],j))
            if oid is None:
                row['status']='no_order'
                continue
            o = book['orders'][oid]
            row.update(request=o[4], filled=o[6], amount=o[7], anchor=o[5])
            own = [(h,p,q) for h,z,p,q in fills if z==oid]
            assert abs(sum(q*p for h,p,q in own)-o[7])<1e-5 or o[4]<0
            if not own:
                row['status']='unfilled'
                continue
            at = own[0][0]
            old = start_qty + sum(q for h,z,p,q in fills if h<at)
            if abs(old)>lots[j]*.5 or o[4]<0:
                row['status']='inventory'
                continue
            row.update(status='partial' if o[8]>lots[j]*.5 else 'filled', first_minute=int(at))
            # Attribute only the initial order. Later buys are behind it in FIFO.
            held = gross = costs = paid = basis = 0.
            last = at
            cursor = next(z for z,v in enumerate(fills) if v[1]==oid)
            for u in range(int(ends.searchsorted(at,side='right')),len(ends)):
                close = int(ends[u])
                while cursor<len(fills) and fills[cursor][0]<close:
                    h,z,p,q = fills[cursor]
                    cursor+=1
                    if z!=oid and q>0:
                        continue
                    q = max(-held,q)
                    paid += held*(funding[h]-funding[last])
                    last = h
                    held += q
                    gross -= q*p
                    costs += abs(q*p)*fee
                    basis += max(0.,q*p)
                paid += held*(funding[close]-funding[last])
                last = close
                pnl = gross + held*bars[close-1,j,3]
                row['path'].append(dict(close=d[u+1],value=basis, gross=pnl, fees=costs,
                                        funding=-paid, net=pnl-costs-paid, held=held))
                if len(row['path'])==max(T):
                    break
            assert abs(row['path'][-1]['value']-o[7])<1e-5
    return sorted(rows,key=lambda r:r['index'])


def weather(d,c):
    old = read_json(f.s.OLD)[c]['book']['ledger']
    tail = read_json(f.s.TAIL)['scenario'][c]['book']
    r = {v['date']:v for v in old+tail}
    rows=[]
    for i in range(1,len(d)):
        if (r[d[i-1]]['target'],r[d[i]]['target'])!=(1,1.25):
            continue
        end=next((z for z in range(i+1,len(d)) if r[d[z]]['target']!=1.25),len(d))
        rows.append(dict(asset='V7',date=d[i],index=i,end=end,duration=end-i,status='context',
                         path=[dict(close=d[z],value=1.,net=r[d[z]]['nav']/r[d[i-1]]['nav']-1)
                               for z in range(i,min(i+5,end))]))
        # Freeze the sleeve's mark after the ordinary tier ends.
        while len(rows[-1]['path'])<min(5,len(d)-i):
            path=rows[-1]['path']
            path.append(dict(path[-1],close=d[i+len(path)]))
    return rows


def run():
    src,b=inputs()
    proto=protocol()
    d=src['dates']
    assert [d[0],d[-1]]==proto['windows'] and f.SEED==proto['capital'] and f.x.Z1.FEES==proto['costs']
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        if (RUN/'protocol.json').exists():
            raise FileExistsError(RUN)
        proto['frozen_at_utc']=datetime.now(timezone.utc).isoformat()
        write(RUN/'protocol.json',proto)
        try:
            print('frozen',RUN,flush=True)
            _,ds,data=f.tape.load(d)
            assert ds==d
            out={}
            for c in proto['costs']:
                stats,book=replay(src,b,data,c)
                rows=crypto(src,data,c,book)
                v=weather(d,c)
                assert len(rows)==98 and len(v)==38
                out[c]=dict(crypto=rows,weather=v, max_error=stats['max_error'], fills=len(book['fills']))
                print(c,len(rows),len(v),stats['max_error'],flush=True)
            write(RUN/'ledger.json',out)
            write(RUN/'results.json',dict(strategy_id=ID,strategy_version='0.1.0',baseline=BASE,
                protocol_sha256=digest(RUN/'protocol.json'),artifacts_sha256={'ledger.json':digest(RUN/'ledger.json')},
                audit={c:dict(crypto=len(v['crypto']),weather=len(v['weather']),max_error=v['max_error'],fills=v['fills']) for c,v in out.items()}))
        except Exception as exc:
            write(RUN/'failed_run.json',dict(error=repr(exc),protocol_sha256=digest(RUN/'protocol.json')))
            raise


if __name__=='__main__':
    run()
