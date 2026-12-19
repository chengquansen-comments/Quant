"""Read-only terminal diagnostics from the frozen monthly 75/25 replay."""
import copy
import datetime as dt
import math
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

from tools.data_center.storage import UTC, atomic_write, xnys_calendar
from . import weather_mix_study as mix, weather_policy
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .soxx_duration_policy import export_account

three, recent, sizes = mix.three,mix.recent,mix.sizes
RECORD = three.ROOT/'research_champions/soxs_soxl_monthly_75_25_v1.json'
SOURCE = three.ROOT/'research/weather_mix_20261106T124649_975546Z'


def observe(call, selectors, *args):
    # Read terminal locals from checksum-verified engines without altering their execution.
    probes = {fn.__code__:select for fn,select in selectors.items()}
    snapshots = {}
    previous = sys.getprofile()

    def capture(frame,event,arg):
        if event=='return' and frame.f_code in probes:
            snapshots[frame.f_code] = copy.deepcopy(probes[frame.f_code](frame.f_locals))

    try:
        sys.setprofile(capture)
        value = call(*args)
    finally:
        sys.setprofile(previous)
    if set(snapshots)!=set(probes):
        raise ValueError('WEATHER_CHAMPION_TERMINAL_STATE_MISSING')
    return value,{fn:snapshots[fn.__code__] for fn in selectors}


def market_clock(now):
    cal = xnys_calendar()
    eastern = ZoneInfo('America/New_York')
    local = now.astimezone(eastern).date()
    latest = cal.date_to_session(local.isoformat(),direction='previous')
    if cal.session_close(latest).to_pydatetime()>now:
        latest = cal.previous_session(latest)
    next_session = cal.next_session(latest)
    return latest.date().isoformat(),next_session.date().isoformat(),cal.session_open(next_session).to_pydatetime()


def active_ml(events):
    changes = [e for e in events if e['event'] in ('MACRO_ENTER','MACRO_EXIT')]
    return bool(changes and changes[-1]['event']=='MACRO_ENTER')


def long_intent(row, pending, marks, date):
    if pending is None:
        return dict(action='无')
    state,target,weight,signal,tolerance,second = pending
    asset = row['asset']
    base = dict(target=target,target_weight=weight,signal_date=signal,state=state)
    if asset and asset!=target:
        return {**base,'action':'卖出'+asset,'following_open_purchase':target}
    if not target:
        return {**base,'action':'无'}
    if asset is None:
        return {**base,'action':'买入'+target,'second_leg':second}
    weight_now = row['quantity']*marks[asset][date]['close']/row['nav']
    return {**base,'action':'同标的开盘补差条件','weight_now':weight_now,'tolerance':tolerance,
        'direction_at_close':'减持' if weight_now>weight else '补买' if weight_now<weight else '持平',
        'beyond_threshold_at_close':abs(weight_now-weight)>=tolerance}


def run():
    now = dt.datetime.now(UTC)
    end,next_date,next_open = market_clock(now)
    record = three.read(RECORD)
    verify_hashes(record['frozen_evidence'])
    if end!=recent.END or next_open<=now:
        raise ValueError(f'WEATHER_CHAMPION_MONITOR_REQUIRES_CURRENT_WINDOW:{end}:{next_date}')
    parent = three.read(SOURCE/'protocol.json')['inputs']
    verify_hashes(parent)
    days,bars,ends,prices,dividends,pred,_,strict,hashes,_ = sizes.previous.inputs()
    market,distributions,signals,carry,checked,_ = mix.long.long_inputs(days,prices,dividends)
    hashes.update(checked)
    sample = list(signals)
    signal_path = sizes.SOURCE/'signals.json'
    bridge = three.read(signal_path)
    levels = {s:{d:max(1. if v['extra_active'] else .25 if v['original_active'] else 0.,
                       .75 if bridge['active'][d] else 0.) for d,v in rows.items()} for s,rows in strict.items()}
    price = three.relative_features(days,prices,ends)
    funding = float(three.read(three.FUNDING)['symbols']['SOXSUSDT']['annual_short_cost_rate'])
    short_sleeves,long_sleeves = {},{}
    short_info,long_info = {},{}
    direct = mix.targets.direct.replay
    for s in three.SYMBOLS:
        a,views = observe(direct,{
            weather_policy.simulate:lambda v:dict(state=v['state'],shock_today=v['last_shock']==len(v['bars'])-1),
            direct:lambda v:v['core'].events,
        },bars,ends,price,dividends['SOXS'],pred,levels[s],1.,funding,.001)
        short_sleeves[s] = three.sleeve_account(a)
        state = views[weather_policy.simulate]
        q = a['ledger'][-1]
        tags = []
        if strict[s][end]['original_active']:
            tags.append('普通25%防守')
        if strict[s][end]['extra_active']:
            tags.append('三尺全平')
        if bridge['active'][end]:
            tags.append('两尺75%防守')
        if state['state']['risk']:
            tags.append('原周度趋势防守')
        if state['shock_today']:
            tags.append('当日涨幅保护')
        if price[end]['relative_weak']:
            tags.append('QQQ相对弱势')
        elif not price[end]['base_restore_allowed']:
            tags.append('相对弱势恢复等待')
        if active_ml(views[direct]):
            tags.append('ML防守期')
        intent = a['pending']
        short_info[s] = dict(asset='SOXS 空头' if q['short_shares'] else '现金',
            sleeve_exposure=-q['exposure'],defense=tags,weather_level=levels[s][end],
            next_open=dict(action='无') if intent is None else dict(
                action='补空' if intent['quantity']>0 else '回补',
                signed_order_to_sleeve_nav=intent['quantity']*q['close']/q['nav'],
                reason=intent['reason'],signal_date=intent['signal_date']))
        ((rows,fills),views_long) = observe(mix.long.replay,{
            mix.long.replay:lambda v:dict(pending=v['pending'],weak=v['weak']),
        },s,signals,market,distributions,carry,.00136,{})
        path = SOURCE/f'long_sleeves/long_{s}.json'
        assert dict(ledger=rows,fills=fills)==three.read(path)
        hashes[str(path)] = sha(path)
        long_sleeves[s] = rows
        r = rows[end]
        signal = signals[end][s]
        view = views_long[mix.long.replay]
        tags = []
        if signal['bubble']:
            tags.append('泡沫观察，限制SOXL')
        if signal['bull'] and view['weak']:
            tags.append('半年相对弱势')
        if r['state'] in ('DEFENSE','SHALLOW_DEEP','BUBBLE','SAHM','RELATIVE','RELATIVE_CASH','CASH','TOP','WAIT','WAIT_CASH'):
            tags.append({'DEFENSE':'年线下的一倍防守','SHALLOW_DEEP':'深坑确认不足，保留一倍',
                         'BUBBLE':'泡沫门禁','SAHM':'衰退防守','RELATIVE':'相对弱势降档',
                         'RELATIVE_CASH':'相对弱势持现金','CASH':'破位现金','TOP':'高位退出',
                         'WAIT':'等待修复','WAIT_CASH':'现金等待修复'}[r['state']])
        long_info[s] = dict(asset=r['asset'] or '现金',sleeve_exposure=(
            r['quantity']*market[r['asset']][end]['close']/r['nav'] if r['asset'] else 0.),
            defense=tags,state=r['state'],qqq_bull=signal['bull'],sahm=signal['sahm'],
            next_open=long_intent(r,view['pending'],market,end))
    short = three.combine(short_sleeves)
    baseline = mix.SOURCE/'accounts/100.json'
    assert export_account(short,True,funding)==three.read(baseline)
    hashes[str(baseline)] = sha(baseline)
    sr,lr = mix.short_marks(short,bars,sample),mix.aggregate_long(long_sleeves,sample)
    months = {d for d,e in zip(sample,sample[1:]) if d[:7]!=e[:7]}
    ledger,events = mix.mix(sample,(sr,lr),(.75,.25),dict.fromkeys(months,(.75,.25)),.00136)
    comparison = three.read(SOURCE/'accounts/monthly75_independent.json')
    assert ledger==comparison['ledger']
    for a,b in zip(events,comparison['allocations'],strict=True):
        assert {**a,'weights':list(a['weights'])}==b
    short_weight = ledger[-1]['short_weight']
    for weight,info,navs in (
        (short_weight,short_info,{s:a['ledger'][-1]['nav'] for s,a in short_sleeves.items()}),
        (1-short_weight,long_info,{s:a[end]['nav'] for s,a in long_sleeves.items()}),
    ):
        total = math.fsum(navs.values())
        for s,m in info.items():
            m['capital_weight'] = weight*navs[s]/total
            m['portfolio_exposure'] = m['capital_weight']*m['sleeve_exposure']
    next_monthly = end[:7]!=next_date[:7]
    hashes.update({str(p):sha(p) for p in (Path(__file__),RECORD,signal_path)})
    verify_hashes(hashes)
    local_open = next_open.astimezone(ZoneInfo('Asia/Shanghai'))
    result = dict(champion=record['id'],as_of=end,next_session=next_date,
        next_open_beijing=local_open.isoformat(),rebalance_at_next_open=next_monthly,
        weekly_signal_complete=end in ends,short_capital_weight=short_weight,short=short_info,long=long_info,
        short_notional_weight=-math.fsum(m['portfolio_exposure'] for m in short_info.values()),
        long_notional_weight=math.fsum(m['portfolio_exposure'] for m in long_info.values()),
        soxs_close=prices['SOXS'][-1]['close'],soxl_close=market['SOXL'][end]['close'],
        current_ledger_verified=True)
    folder = three.ROOT/'reports'/('weather_monthly75_monitor_'+now.strftime('%Y%m%dT%H%M%S_%fZ'))
    folder.mkdir(parents=True)
    save(folder,'report.json',result)
    save(folder,'protocol.json',dict(inputs=hashes,champion=record['id'],completed_session=end))
    lines = ['# 半导体晴雨月度 75/25 模拟监控','',
        f'使用美东 {end} 完整收盘，下一开盘为北京时间 {local_open:%Y-%m-%d %H:%M}。',
        f'模拟资本空腿 {short_weight:.2%}，长腿 {1-short_weight:.2%}。',
        f'占组合净值的实际名义持仓为 SOXS 空头 {result["short_notional_weight"]:.2%}、'
        f'一倍 ETF 多头 {result["long_notional_weight"]:.2%}。']
    for label,info in [('SOXS 空腿',short_info),('晴雨长腿',long_info)]:
        lines += ['',label,'','|份额|当前持有|占本份敞口|占组合敞口|防守|次开盘意图|',
                  '|---|---|---:|---:|---|---|']
        for s,m in info.items():
            plan = m['next_open']
            detail = plan['action']
            if detail=='同标的开盘补差条件' and plan['beyond_threshold_at_close']:
                detail = f'拟{plan["direction_at_close"]}{plan["target"]}，开盘复核门槛'
            if plan.get('target_weight') and plan.get('target'):
                detail+=f'，目标 {plan["target_weight"]:.0%}'
            if 'signed_order_to_sleeve_nav' in plan:
                detail+=f'，信号名义 {abs(plan["signed_order_to_sleeve_nav"]):.2%} 本份净值'
            lines.append('|'+ '|'.join([s,m['asset'],f'{m["sleeve_exposure"]:.2%}',
                f'{m["portfolio_exposure"]:.2%}','；'.join(m['defense']) or '常态',detail])+'|')
    lines += ['', '下一开盘'+('有' if next_monthly else '无')+'月度资本再平衡。仓位和意图均为冻结策略的模拟账本。',
              '同标的补差须在开盘估值下达到策略门槛。']
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))
    print('COMPLETE '+str(folder),flush=True)


if __name__=='__main__':
    run()
