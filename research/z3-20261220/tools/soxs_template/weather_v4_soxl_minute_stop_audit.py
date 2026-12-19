"""Check native SOXL fixed-stop exits using actual 24-hour minute marks and trade bars."""
from datetime import datetime
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_v3_capped_overnight as marks
from . import weather_v3_two_stage_prices as trades
from .weather_v3_continuous_prices import CONTINUOUS
from .weather_v4_soxl_exit_study import BASELINE, first
from .backtest_catalog import read_json
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


SOURCE = 'weather_v4_soxl_exit_20261123T003900_156872Z'
LIMIT = .12


def minute_quotes(start, end):
    bars, slots, evidence = {}, set(), {}
    for folder in (trades.QUOTES/'raw',CONTINUOUS,trades.ARCHIVES):
        for path in sorted(folder.glob('SOXLUSDT-1m-*.zip')):
            slot = path.name.removeprefix('SOXLUSDT-1m-').removesuffix('.zip')
            if not start[:len(slot)] <= slot <= end[:len(slot)]:
                continue
            checksum = path.with_name(path.name+'.CHECKSUM')
            for row in trades.trades_with_volume([path.read_bytes(),checksum.read_bytes()],path.name):
                t = row['time']
                if t in bars or not trades.valid_ohlc(row):
                    raise ValueError(f'Invalid trade minute {t}')
                bars[t] = row
            evidence.update({str(p):sha(p) for p in (path,checksum)})
            slots.add(slot)
    for slot in sorted(slots):
        _, rows, frozen = marks._archive('SOXL',slot,None)
        date_ranges = {row['time']:row for row in rows}
        evidence.update(frozen)
        for t,d in date_ranges.items():
            if t in bars:
                bars[t]['mark_high']=d['high']
    return bars,evidence


def utc(t):
    return datetime.fromtimestamp(t/1000,UTC).isoformat() if t is not None else None


def audit_entry(gauge, entry, exit, calendar, bars, funds, slip, fee):
    start, end = calendar[entry['date']][0], calendar[exit['date']][0]
    timeline = [(t,bars[t]) for t in range(start,end+trades.MINUTE,trades.MINUTE)]
    if not all('mark_high' in b for _,b in timeline):
        raise ValueError(f"Incomplete minutes for {entry['date']}")
    assert math.isclose(bars[start]['open']*(1-slip),entry['price'],rel_tol=1e-12)
    assert math.isclose(bars[end]['open']*(1+slip),exit['price'],rel_tol=1e-12)
    buyback = entry['price']*(1+LIMIT)
    trigger = next((t for t,b in timeline if t<end and b['mark_high']>=buyback),None)

    def pnl(t):
        cover = bars[t]['open']*(1+slip)
        credit = math.fsum(x for when,x in funds if start<=when<t)
        return (entry['price']-cover-fee*(entry['price']+cover)+credit)/entry['price']

    original = pnl(end)
    assert math.isclose(original,exit['pnl_on_entry'],abs_tol=1e-10)
    cases = {}
    for delay in (1,3):
        executed = next((t for t,b in timeline if trigger is not None and
                         trigger+delay*trades.MINUTE<=t<end and b['trades']>0),end)
        cases[str(delay)] = dict(time=utc(executed), pnl=pnl(executed), impact=pnl(executed)-original,
                                hours_earlier=(end-executed)/3_600_000)
    return dict(gauge=gauge,entry=entry['date'],original_exit=exit['date'], original_pnl=original,
                signal_time=utc(trigger), stop=buyback, delays=cases)


def run():
    study = first.ROOT/'research'/SOURCE
    record = read_json(first.ROOT/'backtest_catalog'/SOURCE/'backtest_record.json')
    protocol, source = (read_json(study/name) for name in ('protocol.json','results.json'))
    hashes = {str(study/name):value for name,value in record['artifacts_sha256'].items()}
    assert source['protocol_sha256']==hashes[str(study/'protocol.json')]
    verify_hashes(hashes)
    file = f'{BASELINE}_fills.json'
    hashes[str(study/file)] = source['fills_hashes'][file]
    verify_hashes(hashes)
    fills = read_json(study/file)
    episodes = [(g,a,b) for g,rows in fills.items() for a,b in zip(rows,rows[1:])
                if a['side']=='short' and b['side']=='cover' and a['date']>=marks.FIRST]
    if len(episodes)!=source['results']['main'][BASELINE]['activity']['native']['entries']:
        raise ValueError('Open or missing native trades in audit')
    start, end = min(a['date'] for _,a,_ in episodes),max(b['date'] for _,_,b in episodes)
    calendar = marks.schedule(start,end)
    quotes, raw = minute_quotes(start,end)
    funding = first.ROOT/'research'/marks.COHORT/'inputs'/'binance'/'SOXLUSDT_funding.json'
    hashes[str(funding)]=protocol['data_visibility']['hashes'][str(funding)]
    verify_hashes(hashes)
    funds = [(r['funding_time'],float(r['rate'])*float(r['settlement_mark'])) for r in read_json(funding)]
    folder = first.ROOT/'research'/datetime.now(UTC).strftime('weather_v4_soxl_minute_stop_audit_%Y%m%dT%H%M%S_%fZ')
    save(folder,'protocol.json',dict(strategy_id=protocol['strategy_id']+'-minute-audit',
        baseline=protocol['baseline'], baseline_sha256=protocol['baseline_sha256'], parameters=dict(stop=LIMIT,latency_minutes=[1,3]),
        costs=protocol['costs']['main'], windows=dict(native_episodes=(start,end)), initial_equity=1.,
        data_visibility=dict(hashes={**hashes,**raw,str(Path(__file__).resolve()):sha(__file__)}), source_run=SOURCE,
        execution='固定原真实合约段已完成开空和回补的逐份记录。分钟标记高价触发收盘版所用的固定12%阈值后，'
        '从下一分钟或第三分钟起取首个有实际成交的分钟的首笔价及原滑点、费用。观察时点早于原回补开盘才替换。'
        '资金费按成交时间截断，先逐笔反算核对原账本。', scoring='只对原交易的出场做配对审计，按开仓名义报告每笔净收益及变化。'))
    print('RUN',folder,flush=True)
    try:
        slip, fee, _ = protocol['costs']['main']['soxl']
        rows = [audit_entry(*episode,calendar,quotes,funds,slip,fee) for episode in episodes]
        summary = {}
        for delay in ('1','3'):
            changes = [r['delays'][delay] for r in rows if r['delays'][delay]['hours_earlier']>0]
            summary[delay] = dict(earlier=len(changes),better=sum(c['impact']>0 for c in changes),
                mean_trade_impact=math.fsum(r['delays'][delay]['impact'] for r in rows)/len(rows),
                mean_changed_impact=math.fsum(c['impact'] for c in changes)/len(changes) if changes else None)
        lines = ['# V4 SOXL 真实合约分钟止损逐笔审计','',
                 '|长份|入场|原回补|原收益|提前 1 分钟模型|提前 3 分钟模型|','|---|---|---|---:|---:|---:|']
        for r in rows:
            lines.append(f"|{r['gauge']}|{r['entry']}|{r['original_exit']}|{r['original_pnl']:.2%}|"
                         f"{r['delays']['1']['pnl']:.2%}|{r['delays']['3']['pnl']:.2%}|")
        atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode())
        save(folder,'results.json',dict(protocol_sha256=sha(folder/'protocol.json'),rows=rows,summary=summary))
        print('COMPLETE',folder,summary,flush=True)
    except Exception as e:
        save(folder,'failed_run.json',dict(protocol_sha256=sha(folder/'protocol.json'),error=type(e).__name__,detail=str(e)))
        raise


if __name__=='__main__':
    run()
