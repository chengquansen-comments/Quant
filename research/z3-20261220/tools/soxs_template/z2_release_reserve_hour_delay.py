"""Use frozen SIP and native mark archives for the V7 next-hour sensitivity."""

from math import fsum,isclose
from pathlib import Path

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import weather_v7_hourly_inputs as inputs, weather_independent_v7 as weather
from . import z2_release_reserve_robustness as robust
from .backtest_catalog import catalog_lock,read_json

ID,VERSION='z2-release-reserve-hour-delay','0.1.0'
RUN=robust.RUN.parent/f'{ID}-retry_20261205'
P,CLOCK,BASE,PH,Z1,GOAL=robust.primary.P,robust.CLOCK,robust.BASE,robust.PH,robust.Z1,robust.GOAL
HOUR=robust.HOUR
AUDIT=CLOCK.AUDIT


def needed_days(clocks,orders,labels):
    opens={t[0]:d for d,t in clocks.items()}
    return {c:{opens[x['timestamp']] for n in labels for x in table[n]['v7'] if x['timestamp'] in opens}
            for c,table in orders.items()}


def hour_prices(clocks,required):
    """Mark positions one hour after the regular open without using that day's later closes."""
    audit=read_json(AUDIT/'results.json')
    source=AUDIT/'v7_input_export.json'
    hashes={AUDIT/'protocol.json':audit['protocol_sha256'],
            source:audit['artifacts_sha256']['v7_input_export.json']}
    Z1.verify_hashes(hashes)
    manifest=inputs.PATH/'manifest.json'
    listed=read_json(manifest)['files']
    sip_hashes={path:h for path,h in listed.items() if Path(path).name>='2022'}
    Z1.verify_hashes(sip_hashes)
    sip=inputs.load(sip_hashes)
    hashes.update({Path(p):h for p,h in sip_hashes.items()})
    hashes[manifest]=Z1.digest(manifest)
    # Use the same open price anchors and normalized units as the archived V7 replay.
    bundle=weather.load_bundle()
    trades,_,locked=bundle['v5_limits']
    first=weather.v6.V5.FIRST
    calendar=weather.v6.V5.limit.continuous.source.schedule(first,bundle['end'])
    native,native_hashes=inputs.native_marks(calendar)
    hashes.update({Path(p):h for p,h in native_hashes.items()})
    raw=read_json(source)
    prices,unknown={},{}
    for cost,days in required.items():
        entries={row['date']:row for row in raw[cost]['book']['ledger']}
        positions=raw[cost]['market']
        uncertain={row['date'] for row in raw[cost]['orders'] if any(not f['at_open'] and f.get('minute') is None for f in row['fills'])}
        prices[cost],unknown[cost]={},{}
        for d in sorted(days):
            start=clocks[d][0]
            t=start+HOUR
            row=entries[d];inner=positions[d]
            q=inner['post_open_signed_quantity']
            if d in uncertain or any(not isclose(n,inner['close_signed_quantity'][s],rel_tol=1e-10,abs_tol=1e-12) for s,n in q.items()):
                unknown[cost][d]='盘中原委托时间无法逐笔确认，另用收盘代理'
                continue
            active={s:n for s,n in q.items() if abs(n)>1e-14}
            if not active:
                prices[cost][d]=(row['after_open'],0.)
                continue
            open_mark={s:locked[s][d]['open'] for s in active}
            if d>=first:
                if any(t not in native[s] for s in active):
                    unknown[cost][d]='原生合约小时标记不全'
                    continue
                current={s:native[s][t][0] for s in active}
                funding=-fsum(n*amount for s,n in active.items() for stamp,amount in trades[s][d].get('funding',())
                              if start<=stamp<=t)
            else:
                if any(t not in sip[s] or start not in sip[s] for s in active):
                    unknown[cost][d]='历史 ETF 半小时标记不全'
                    continue
                current={s:open_mark[s]*sip[s][t][0]/sip[s][start][0] for s in active}
                funding=0.
            units=row['units']
            gross_open=units*fsum(abs(n)*open_mark[s] for s,n in active.items())
            expected=row['gross_post_open_notional']
            if not isclose(gross_open,expected,rel_tol=2e-8,abs_tol=1e-9):
                unknown[cost][d]='开盘原有名义对账不符'
                continue
            nav=row['after_open']+units*(fsum(n*(current[s]-open_mark[s]) for s,n in active.items())+funding)
            gross=units*fsum(abs(n)*current[s] for s,n in active.items())
            assert nav>0 and gross>=0
            prices[cost][d]=(nav,gross/nav)
    return prices,unknown,hashes


def delayed(clocks,orders,one_hour):
    opened={t[0]:d for d,t in clocks.items()}
    closed={t[1]:d for d,t in clocks.items()}
    days=list(clocks)
    next_day={d:days[i+1] for i,d in enumerate(days[:-1])}
    crypto={o['timestamp']+HOUR:o['target'] for o in orders['crypto']}
    v7,exact={},{ }
    for o in orders['v7']:
        t=o['timestamp']
        if t in opened:
            date=opened[t]
            if date in one_hour:
                t+=HOUR
                exact[t]=one_hour[date]
            else:
                t=clocks[date][1]
        elif t in closed:
            date=closed[t]
            if date not in next_day:
                continue
            t=clocks[next_day[date]][0]
        else:
            raise ValueError(f'unsupported V7 clock {t}')
        v7[t]=o['target']
    return (crypto,v7),exact


def evaluate(days,clocks,a,c,times,hour_marks):
    close={v[1]:d for d,v in clocks.items()}
    crypto={t:a['crypto'][d] for t,d in close.items()}
    for t in times[0]:
        i=(t-PH.CRYPTO_START)//HOUR
        assert 0<=i<len(a['crypto_hour'])
        if t not in crypto:
            crypto[t]=tuple(a['crypto_hour'][i])
    v7={t:a['v7'][d] for t,d in close.items()}
    opens={t[0]:d for d,t in clocks.items()}
    for t in times[1]:
        if t in hour_marks:
            v7[t]=hour_marks[t]
        elif t not in v7:
            v7[t]=a['v7_open'][opens[t]]
    cp,_=CLOCK.overlay(crypto,times[0],close,Z1.FEES[c])
    vp,_=CLOCK.overlay(v7,times[1],close,Z1.FEES[c])
    m,l,_=CLOCK.prior.CASH.evaluate(days,cp,vp,Z1.FEES[c])
    return m,l


def run():
    folder=robust.primary.RUN
    parent=read_json(folder/'results.json')
    witness=read_json(folder/'ledger.json')
    hashes={folder/'protocol.json':parent['protocol_sha256'],**{folder/n:h for n,h in parent['artifacts_sha256'].items()}}
    Z1.verify_hashes(hashes)
    record,days,clocks,anchors,verified=P.anchors_from_sources()
    hashes.update(verified)
    labels=parent['history_pass']
    assert labels and set(labels) <= set(witness['orders']['main'])
    required=needed_days(clocks,witness['orders'],labels)
    assert all(required.values())
    prices,unknown,evidence=hour_prices(clocks,required)
    hashes.update(evidence)
    hashes[Path(__file__)]=Z1.digest(Path(__file__))
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=labels,capital=record['seed'],
                  windows=(PH.OUTER_START,PH.OUTER_END),costs=dict(outer=Z1.FEES,fee=record['fee'],slip=record['slippage']),
                  execution='加密使用后一小时。V7 常规开盘动作使用实际冻结一小时标记。'
                            '原盘中交易未能核对分钟戳的日期等至该日收盘。'
                            '原收盘动作触发晚一小时后，采取下一常规开盘，保留相同资本与资金归位规则。',
                  parameters=dict(limits=GOAL.LIMITS,cutover=CLOCK.SEAM),
                  scoring='同四项硬门槛和实际可用代理，逐日期标明缺失数据。一小时敏感性独立于原模拟。',
                  data_visibility=dict(evidence_class='已见历史',hashes={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        checks,ledgers={},{}
        for n in labels:
            checks[n],ledgers[n]={},{}
            for c,a in anchors.items():
                times,actual=delayed(clocks,witness['orders'][c][n],prices[c])
                m,book=evaluate(days,clocks,a,c,times,actual)
                checks[n][c]=dict(metrics=m,gates=GOAL.risk_gates(m,parent['metrics'][c][BASE],c),
                                  reconstructed_hour_events=len(actual))
                ledgers[n][c]=book
        result=dict(strategy_id=ID,strategy_version=VERSION,checks=checks,
                    unavailable=unknown,protocol_sha256=Z1.digest(RUN/'protocol.json'))
        lines=['# Z2 实际冻结行情的一小时敏感性','',
               'V7 在可还原持仓日按 30 分钟 SIP 或原生分钟标记复核。缺原盘中分钟戳时以当天收盘代理；'
               '收盘订单延后超出常规时段时按下一合法开盘。加密按实际后一小时。','',
               '| 版本 | 成本 | 期末对基准 | MaxDD | ≥10% 次数／收盘 | 通过项 | 小时价格事件 |',
               '|---|---|---:|---:|---:|---:|---:|']
        for n,m in checks.items():
            for c,x in m.items():
                a=x['metrics'];g=x['gates']; gain=a['whole']['ending']/parent['metrics'][c][BASE]['whole']['ending']-1.
                lines.append(f"| {n} | {c} | {gain:+.3%} | {a['whole']['drawdown']:.3%} | {a['episodes']}／{a['deep_closes']} | "
                             f"{sum(g.values())}/4 | {x['reconstructed_hour_events']} |")
        for c,u in unknown.items():
            lines+=['',f"{c} 不能逐时证实的开盘日期 {len(u)} 个。详见结构化结果。"]
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'ledger.json',ledgers)
        result['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('ledger.json','report.md')}
        jm8_v11.write_frozen(RUN/'results.json',result)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
