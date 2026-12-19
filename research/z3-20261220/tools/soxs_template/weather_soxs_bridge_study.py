"""Same-window transfer of SQQQ's two-gauge intraweek cover to SOXS."""
import datetime as dt
import math
from pathlib import Path

from tools.data_center.sources import upstream
from tools.data_center.storage import UTC, atomic_write
from tools.sqqq_research.weather_bridge_study import bridge, raw_flags
from . import weather_recent_study as recent, weather_signals
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .soxx_duration_policy import export_account
from .weather_study import cells

three = recent.three
PREVIOUS = three.ROOT/'research/weather_recent_20261106T074830_847398Z'
LABELS = dict(CURRENT='CURRENT',original='原晴雨25%',all_total60='当前三尺版',bridge='周内两尺确认全平')


def inputs():
    frozen = three.read(PREVIOUS/'protocol.json')['inputs']
    verify_hashes(frozen)
    old,_,old_ends,prices,dividends,_,series,hashes = three.inputs(three.ETF,three.PANEL)
    _,raw = three.load_inputs(three.ETF)
    old_raw = dict(raw['raw'])
    prices['SOXX'] = three.prepare(raw,old)['bars']
    issuer = three.read(three.XSD.parent/'issuer_dividends.json')
    for s,path in [('XSD',three.XSD),('SMH',three.SMH)]:
        fund,checked = three.prepare_sleeve(path,s,old)
        three.verify_issuer(fund,issuer[s],old)
        prices[s],dividends[s] = fund['bars'],fund['dividends']
        old_raw[s] = recent.load_snapshot(path,s)[0]['raw']['SOXX']
        hashes.update(checked)
    spy = {**dividends['SPY'],'2016-03-18':1.049604}
    tr = {s:recent.stitch(s,dict(bars=prices[s],dividends=spy if s=='SPY' else dividends[s]),
                           old,recent.EARLY/(s+'.json'),None)[0] for s in ('QQQ','SPY')}
    warm = three.read(recent.WARMUP)
    parent = Path(warm['report']).parent
    prefix = {}
    for s in three.SYMBOLS:
        p = parent/f'signals/{s}.json'
        hashes[str(p)] = warm['artifacts'][str(p)]
        value = three.read(p)
        tr[s],prefix[s] = value['total_return'],value['risk']
    payload,checked = recent.snapshot()
    hashes.update(checked)
    days,raw,_ = recent.extend_market(old,prices,dividends,old_raw,payload)
    bars = [dict(date=r['session'],**{k:r[k] for k in ('open','high','low','close')}) for r in prices['SOXS']]
    dates = [dt.date.fromisoformat(d) for d in days]
    ends = {d.isoformat() for d,_ in upstream('soxs_monitor_indicators').weeks_from_dates(
        dates,{d:r['close'] for d,r in zip(dates,bars)})}
    assert {d for d in ends if d<=recent.CUT}==set(old_ends)
    tr = {s:recent.append_returns(v,prices[s],dividends[s]) for s,v in tr.items()}
    raw_risk = {}
    sector = {}
    feature_path = recent.CRASH/'signal_features.json'
    f = three.read(feature_path)
    for s in three.SYMBOLS:
        full = sorted(tr[s])
        b = weather_signals.build(full,*[{d:tr[k][d] for d in full} for k in (s,'QQQ','SPY')],[])
        raw_risk[s] = {d:b['risks']['price_combined'][d] for d in days}
        assert {d:raw_risk[s][d] for d in old}==prefix[s]
        updated = recent.crash.features(days,tr[s])
        for i,r in enumerate(prices[s][len(old):],len(old)):
            day = r['session']
            avg = math.fsum(x['volume'] for x in prices[s][i-60:i])/60
            updated[day]['top'] = (updated[day]['dd']<=.05 and r['close']<r['open']
                                  and r['volume']>avg*(3.5 if s=='XSD' else 2.))
        sector[s] = {**f['sector'][s],**{d:updated[d] for d in days if d>recent.CUT}}
    q = {**f['QQQ'],**{d:v for d,v in recent.crash.features(days,tr['QQQ']).items() if d>recent.CUT}}
    _,base = recent.crash.risk_stream(days,raw_risk,sector,q,'top_to_year','rebound')
    _,year = recent.crash.risk_stream(days,raw_risk,sector,q,'year','rebound')
    strict = recent.trace_candidate(days,sector,base,year,'total',3,False)
    pred,audit = recent.forecast_extension(days,ends,prices,raw,series,payload)
    return days,bars,ends,prices,dividends,pred,base,strict,{**frozen,**hashes},audit


def run():
    days,bars,ends,prices,dividends,pred,base,strict,hashes,forecast_audit = inputs()
    alias = {'QQQ':'SOXX','QQQE':'XSD','XLK':'SMH'}
    px = {slot:[r['close'] for r in prices[s]] for slot,s in alias.items()}
    flags = raw_flags(days,px,ends)
    raw = {d:v['breadth'] for d,v in flags.items()}
    # Only the clock transfers here. SOXS has its own existing week-end policy.
    weekly = {d:{'cap':None} for d in ends}
    active,starts = bridge(days,raw,weekly)
    prefix = [d for d in days if d<=recent.CUT]
    assert bridge(prefix,raw,weekly)[0]=={d:active[d] for d in prefix}
    assert not any(active[d] for d in ends)
    traces = {'original':{s:{d:dict(v,extra_active=False,combined=v['original_active']) for d,v in rows.items()}
                          for s,rows in base.items()},
              'all_total60':strict,
              'bridge':{s:{d:dict(v,extra_active=v['extra_active'] or active[d],
                   combined=v['combined'] or active[d]) for d,v in rows.items()} for s,rows in strict.items()}}
    folder = three.ROOT/'research'/('weather_soxs_bridge_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    folder.mkdir(parents=True)
    for n in ('CURRENT','original','all_total60'):
        p = PREVIOUS/'accounts'/f'{n}.json'
        hashes[str(p)] = sha(p)
    hashes[str(Path(__file__))] = sha(Path(__file__))
    save(folder,'protocol.json',dict(inputs=hashes,start=three.START,end=recent.END,
        anchor=recent.WAVE,primary='SOXX',peers=['XSD','SMH'],lookback=20,drawdown=.04,
        action='full_next_open',release='full_week_close',scenario_selection=False))
    save(folder,'signals.json',dict(raw=raw,active=active,starts=starts,forecast=forecast_audit,
        new_wave_entries=[d for d in starts if d>=recent.WAVE]))
    price = three.relative_features(days,prices,ends)
    funding = float(three.read(three.FUNDING)['symbols']['SOXSUSDT']['annual_short_cost_rate'])
    next_day = dict(zip(days,days[1:]))
    scenarios = {}
    for neutral in (True,False):
        dv = dividends['SOXS'] if neutral else {}
        for cost,(fund,slip) in {'main':(funding,.001),'stress':(2*funding,.003)}.items():
            name = ('neutralized' if neutral else 'raw')+'_'+cost
            main = name=='neutralized_main'
            current,_ = three.baseline_replay('CURRENT_ML',bars,ends,price,dv,pred,(fund*365.25/365,slip))
            accounts = {'CURRENT':current}
            for n,trace in traces.items():
                sleeves = {}
                for s in three.SYMBOLS:
                    a,e = recent.replay(bars,ends,price,dv,pred,trace[s],fund,slip)
                    assert all(next_day[f['signal_date']]==f['execution_date'] for f in a['fills'])
                    sleeves[s] = three.sleeve_account(a)
                    if main and n=='bridge':
                        save(folder,f'sleeves/{s}.json',dict(account=export_account(sleeves[s],neutral,fund),unit_actions=e))
                accounts[n] = three.combine(sleeves)
            result = {}
            for n,a in accounts.items():
                full = three.period_metrics(a,ends,three.START,recent.END) if a['status']=='PASS_PRICE_PROXY' else dict(
                    status='FAILED',failure_date=a.get('failure_date',a['ledger'][-1]['date']))
                result[n] = dict(full=full,wave=recent.metrics(a,bars,days),status=a['status'])
                if main:
                    exported = export_account(a,neutral,fund)
                    if n!='bridge':
                        assert exported==three.read(PREVIOUS/f'accounts/{n}.json')
                    save(folder,f'accounts/{n}.json',exported)
            scenarios[name] = result
            print(name+' complete',flush=True)
    verify_hashes(hashes)
    save(folder,'results.json',dict(scenarios=scenarios,reference_accounts_exact=3,signal_prefix_exact=True))
    lines = ['# SOXS 两尺周内全平','',
        f'历史窗口 {three.START} 至 {recent.END}，最近波段从 {recent.WAVE} 收盘起算。',
        'SOXX 与 XSD 或 SMH 从各自近 20 日收盘高点回落 4%，首次确认后下一开盘全平。完整周收盘将新增控制交回原策略。',
        'SOXS 沿用原底层风控、三尺状态及原周度恢复，额外层没有独立补空动作。',
        '', '|策略|最近收盘回撤|最近不利价回撤|年化|全期收盘回撤|Calmar|',
        '|---|---:|---:|---:|---:|---:|']
    for n,m in scenarios['neutralized_main'].items():
        w = m['wave']
        values = [f'{w[k]["drawdown"]:.2%}' for k in ('close','intraday')] if w['status']=='PASS' else ['失败']*2
        lines.append('|'+ '|'.join([LABELS[n],*values,*cells(m['full'])])+'|')
    lines += ['', '四个成本和公司行动情景、逐日账本、预警和成交详见 JSON。',
        '对照与截至 11 月 5 日的原账本逐笔一致。全部使用 ETF 价格与资金费代理。']
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))
    print('COMPLETE '+str(folder),flush=True)


if __name__=='__main__':
    run()
