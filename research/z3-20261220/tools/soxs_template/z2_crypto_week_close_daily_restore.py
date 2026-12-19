"""Measure a completed-week entry clock paired with daily staged restoration."""

from datetime import date
from itertools import product
from pathlib import Path

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_crypto_weekly_daily_restore as daily
from .backtest_catalog import catalog_lock, read_json

ID,VERSION='z2-crypto-week-close-daily-restore','0.1.0'
w,Z1,D,prior=daily.w,daily.Z1,daily.D,daily.prior
RUN=daily.RUN.parent/f'{ID}_20261206'
BANDS=((.08,.16,.24),(.10,.20,.30),(.12,.24,.36))
RESTORE=('bounce15-3-ma10','bounce246-ma10')
CASES={f'z2-crypto-weekclose-{i:02d}@{VERSION}':dict(bands=b,mode=r,reserve=w.DOSES[0])
       for i,(b,r) in enumerate(product(BANDS,RESTORE),1)}


def entries(days, structure, gross, bands):
    output={}
    prior_band=0
    for i,d in enumerate(days):
        if date.fromisoformat(d).weekday()!=6:
            continue
        frame=structure[d]['周']; assert frame['last_closed']==d
        band=sum(frame['drawdown']>=x for x in bands)
        if band>prior_band and gross[d]>=.50:
            output[d]=(band,i+6)
        prior_band=band
    return output


def run():
    h=D.ROUTE.source_files((daily.RUN,w.RUN,prior.RUN,w.context.RUN))
    for p in (Path(__file__),Path(daily.__file__),Path(w.__file__)):
        h[p]=Z1.digest(p)
    old=read_json(w.RUN/'ledger.json')['baseline']; days=[x['date'] for x in old['main']['rows']]
    market_days,assets,basket,_=prior.markets(h)
    confirm=daily.daily_checks(market_days,assets)
    _,market=w.context.market_history(market_days,assets,basket)
    state=w.context.contexts(market)
    signals=read_json(prior.RUN/'events.json')['waves']['山寨篮子']['日 8%']
    rebound=w.rebound_windows(days,market,signals)
    path={c:{x['date']:(x['equity'],x['gross']) for x in v['rows']} for c,v in old.items()}
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=w.BASE,comparison_parent='z2-crypto-weekdaily-05@0.1.0',
                  variants=CASES,capital=dict(reference='与 v1.2.0 同一起点加密净值'),costs=Z1.FEES,windows=(days[0],days[-1]),
                  parameters=dict(anchor_weeks=13,expiry=6,recovery={r:daily.TRANCHES[r] for r in RESTORE}),
                  execution='仅在 UTC 周日20:00 完整周线收盘确认升档，减仓在下一日线估值。回补在任一已完成日线上分段判断。',
                  scoring='主、压力成本终值与回撤。记账后一日延迟、逐段撤销、反弹损失和相邻周档。',
                  data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():v for p,v in h.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(len(CASES),'个周收盘确认版本已冻结',flush=True)
        result,ledger,used={},{},{}
        for n,s in CASES.items():
            result[n],ledger[n],used[n]={},{},{}
            for c,base in path.items():
                gross={d:q[1] for d,q in base.items()}
                opened=entries(days,state,gross,s['bands'])
                desired,remarks=daily.restore_daily(days,market,confirm,gross,opened,s)
                t=w.schedule(days,desired,1); used[n][c]=t
                rows,orders=w.replay(days,base,Z1.FEES[c],t)
                late,late_orders=w.replay(days,base,Z1.FEES[c],w.schedule(days,desired,2))
                reference=old[c]['rows']
                result[n][c]=dict(regular=w.metrics(rows,reference),late=w.metrics(late,reference),
                                  missed=w.missed(rows,reference,rebound),entries=len(opened))
                ledger[n][c]=dict(regular=rows,late=late,orders=orders,late_orders=late_orders,signals=remarks)
        def score(n):
            q=result[n]; earns=all(x['regular']['relative']>=0. for x in q.values())
            lower=all(x['regular']['drawdown']<old[c]['metrics']['drawdown'] for c,x in q.items())
            return earns and lower,earns,min(x['regular']['relative'] for x in q.values())
        lead=max(CASES,key=score); chosen=CASES[lead]
        neighbors=[n for n,s in CASES.items() if s['mode']==chosen['mode'] and
                   abs(BANDS.index(s['bands'])-BANDS.index(chosen['bands']))==1]
        audit={}
        for n in (lead,*neighbors):
            audit[n]={}
            for c,base in path.items():
                table=used[n][c]; rows=[]
                for start,stop in w.ablation.deviations(table,{}):
                    replayed,_=w.replay(days,base,Z1.FEES[c],w.ablation.restore(table,{},start,stop))
                    rows.append(dict(start=start,through=stop,**w.metrics(replayed,old[c]['rows'])))
                assert rows
                audit[n][c]=dict(worst=min(rows,key=lambda q:q['relative']),omissions=rows)
        lines=['# Z2 加密仓周收盘减仓与日线回补','',
               '等周线完整收盘确认回撤升级，下一日线减仓。保留六日上限，与日线收盘触及周级阈值的研究结果对照。','',
               '| 版本 | 成本 | 年化 | 终值相比 v1.2.0 | 最大回撤 | ≥10% 次数／日数 | 延迟一日终值差 | 五日反弹少赚次数 | 触发次数 |',
               '|---|---|---:|---:|---:|---:|---:|---:|---:|']
        for n,costs in result.items():
            for c,r in costs.items():
                q=r['regular']; m=r['missed']['5']
                lines.append(f"| {n} | {c} | {q['cagr']:.1%} | {q['relative']:+.2%} | "
                             f"{q['drawdown']:.2%} | {q['episodes']}／{q['deep_closes']} | {r['late']['relative']:+.2%} | "
                             f"{m['worse_windows']}／{m['positive_windows']} | {r['entries']} |")
        lines+=['',f'首选 {lead}。撤销最大贡献阶段后终值相对 v1.2.0 为 '
                 +'／'.join(f"{audit[lead][c]['worst']['relative']:+.2%}" for c in ('main','stress'))+'。均为已见历史。','']
        atomic_write(RUN/'report.md','\n'.join(lines).encode())
        jm8_v11.write_frozen(RUN/'ledger.json',ledger)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,candidates=result,
           lead=lead,near=neighbors,audits=audit,protocol_sha256=Z1.digest(RUN/'protocol.json'),
           artifacts_sha256={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}))
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
