"""Replay the same weather signals with separate 25% and full-cover actions."""
import datetime as dt
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_crash_study as crash, weather_policy
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .soxx_duration_policy import export_account
from .weather_study import cells

three = crash.three
PREVIOUS = three.ROOT/'research/weather_crash_20261106T071006_874937Z'
LABELS = dict(CURRENT='CURRENT', original='原晴雨25%', uniform='上轮统一全平', mixed='分级回补')


def replay(bars, ends, price, dividends, forecasts, trace, funding, slippage, soft_cut=.25):
    days = [b['date'] for b in bars]
    levels = {}
    entries = {}
    previous = 0.
    for day in days:
        row = trace[day]
        soft,hard = row['original_active'],row['extra_active']
        if type(soft) is not bool or type(hard) is not bool or row['combined']!=(soft or hard):
            raise ValueError('WEATHER_MIXED_RISK_IDENTITY:'+day)
        level = 1. if hard else soft_cut if soft else 0.
        levels[day] = level
        if level>previous:
            entries[day] = (previous,level)
        previous = level
    gated = {day:{**signal,'base_restore_allowed':signal['base_restore_allowed'] and levels[day]==0.}
             for day,signal in price.items() if day in levels}
    foundation = weather_policy.foundation_controller(dict(foundation='relative70'),price,{},ends)
    core = weather_policy.ml_controller('cut25',forecasts,gated,ends,days)
    decisions = []

    def apply(day, close, shares, nav, pending, base_state):
        order = foundation(day,close,shares,nav,pending,base_state)
        if day in entries:
            previous_level,cut = entries[day]
            wanted = shares*cut
            base_cover = max(0.,-order['quantity']) if order else 0.
            if wanted>base_cover:
                order = dict(quantity=-wanted,reason='WEATHER_COVER',signal_date=day,signal_close=close)
            decisions.append(dict(date=day,previous_cut=previous_level,cut=cut,
                signal_shares=shares,proposed_cover=wanted))
        if levels[day] and order and order['quantity']>0:
            order = None
        accepted = core(day,close,shares,nav,order,base_state)
        if levels[day] and accepted and accepted['quantity']>0:
            raise ValueError('WEATHER_MIXED_RECOVERY_BYPASS:'+day)
        if day in entries and levels[day]==1. and shares>0 and (
                not accepted or accepted['quantity']!=-shares):
            raise ValueError('WEATHER_MIXED_FULL_COVER_PRIORITY:'+day)
        return accepted

    account = weather_policy.simulate(bars,ends,parameters={'base_target':.7},shock_trigger=.15,
        shock_cut=.1,trade_start=three.START,borrow=funding*365.25/365,extra_slippage=slippage,
        dividends=dividends,risk_control=apply)
    return account,decisions


def report(scenarios, flat, checks):
    lines = ['# 晴雨分级回补同窗对比','',
        f'十年窗口为 {three.START} 至 {three.END}，疫情窗口为 {crash.COVID_START} 至 {crash.COVID_END}。',
        '逐尺沿用前轮信号。高位放量接年线分支全平，单独跌破年线仍属于该分支。原晴雨分支回补 25%。',
        '两分支同时触发时全平。原晴雨防守期间触发强防守时，平掉剩余空头。原晴雨月首解除、强防守按 MA20 反弹解除，均解除后允许原策略按周补空。',
        '三份独立复利，收盘信号下一开盘成交。主情景沿用名义年化资金费 4.8783508% 及 10bp 滑点。',
        '', '|方案|疫情收盘回撤|疫情不利价回撤|十年年化|十年收盘回撤|Calmar|',
        '|---|---:|---:|---:|---:|---:|']
    for name,label in LABELS.items():
        v = scenarios['neutralized_main'][name]
        covid = v['covid']
        tail = [f'{covid[k]["drawdown"]:.2%}' for k in ('close','intraday')] if covid['status']=='PASS' else ['失败']*2
        lines.append('|'+ '|'.join([label,*tail,*cells(v['full'])])+'|')
    lines += ['',f'2 月 19 日至 3 月 12 日共 {flat["sessions"]} 个交易日，分级回补收盘空仓 {flat["flat_sessions"]} 日。',
        '', '|场景|方案|疫情回撤|十年年化|十年回撤|Calmar|', '|---|---|---:|---:|---:|---:|']
    for scenario,values in scenarios.items():
        for n,v in values.items():
            cov = v['covid']
            dd = f'{cov["close"]["drawdown"]:.2%}' if cov['status']=='PASS' else '失败'
            lines.append('|'+ '|'.join([scenario,LABELS[n],dd,*cells(v['full'])])+'|')
    lines += ['',f'逐日账本复现与前缀核对共 {checks} 项。逐年、2021 年起及疫情固定子段指标见 results.json。',
        '已知疫情窗口属于历史情境测试。使用 ETF 价格及资金费代理，合约实际成交与保证金另待验证。']
    return '\n'.join(lines)+'\n'


def run():
    days,bars,ends,prices,dividends,*_,inputs = three.inputs(three.ETF,three.PANEL)
    protocol_path = PREVIOUS/'protocol.json'
    last = three.read(protocol_path)
    verify_hashes(last['inputs'])
    feature_path = PREVIOUS/'signal_features.json'
    features = three.read(feature_path)
    warmup = three.read(crash.WARMUP)
    warmed = Path(warmup['report']).parent
    original_risk = {s:three.read(warmed/f'signals/{s}.json')['risk'] for s in three.SYMBOLS}
    combined,trace = crash.risk_stream(days,original_risk,features['sector'],features['QQQ'],'top_to_year','rebound')
    trace_path = PREVIOUS/'signals/top_to_year_rebound.json'
    if trace!=three.read(trace_path):
        raise ValueError('WEATHER_MIXED_RECOVERY_PARITY')
    previous_results = PREVIOUS/'results.json'
    before = three.read(previous_results)['scenarios']
    for p in (feature_path,protocol_path,trace_path,previous_results,Path(__file__),
              Path(weather_policy.__file__),Path(crash.__file__)):
        inputs[str(p)] = sha(p)
    folder = three.ROOT/'research'/('weather_mixed_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    folder.mkdir(parents=True)
    save(folder,'protocol.json',dict(inputs={**last['inputs'],**inputs},soft_cut=.25,hard_cut=1.,
        prior_recovery='top_to_year_rebound',next_open=True,train=False,weights=[1/3]*3))
    price = three.relative_features(days,prices,ends)
    predictions = three.read(three.PRIOR/'predictions.json')[three.CURRENT]['0']
    rate = float(three.read(three.FUNDING)['symbols']['SOXSUSDT']['annual_short_cost_rate'])
    cases = {}
    checks = 0
    for neutral in (True,False):
        dv = dividends['SOXS'] if neutral else {}
        for cost,(fund,slip) in {'main':(rate,.001),'stress':(2*rate,.003)}.items():
            scenario = ('neutralized' if neutral else 'raw')+'_'+cost
            main = scenario=='neutralized_main'
            current,_ = three.baseline_replay('CURRENT_ML',bars,ends,price,dv,predictions,(fund*365.25/365,slip))
            sleeves = {n:{} for n in ('original','uniform','mixed')}
            for s in three.SYMBOLS:
                args = bars,ends,price,dv,predictions
                a,_,_ = weather_policy.replay(*args,original_risk[s],fund,slip,.25,'monthly')
                b,_,_ = weather_policy.replay(*args,combined[s],fund,slip,1.,'daily')
                old_only = {day:dict(row,extra_active=False,combined=row['original_active']) for day,row in trace[s].items()}
                assert a==replay(*args,old_only,fund,slip)[0]
                assert b==replay(*args,trace[s],fund,slip,soft_cut=1.)[0]
                c,events = replay(*args,trace[s],fund,slip)
                checks+=2
                for n,account in zip(sleeves,(a,b,c)):
                    sleeves[n][s] = three.sleeve_account(account)
                if main:
                    prefix = [bar for bar in bars if bar['date']<=crash.CRASH_END]
                    truncated,_ = replay(prefix,ends,price,dv,predictions,trace[s],fund,slip)
                    assert truncated['ledger']==[r for r in c['ledger'] if r['date']<=crash.CRASH_END]
                    assert truncated['fills']==[f for f in c['fills'] if f['execution_date']<=crash.CRASH_END]
                    checks+=1
                    save(folder,'sleeves/'+s+'.json',dict(account=export_account(sleeves['mixed'][s],neutral,fund),
                        unit_actions=events))
            accounts = {'CURRENT':current,**{n:three.combine(a) for n,a in sleeves.items()}}
            summary = {}
            for n,a in accounts.items():
                m = three.summarize(a,ends,'2021-01-05')
                m['covid'] = crash.window(a,bars,crash.COVID_START,crash.COVID_END)
                m['first_crash'] = crash.window(a,bars,crash.COVID_START,crash.CRASH_END)
                summary[n] = m
                if main:
                    save(folder,'accounts/'+n+'.json',export_account(a,neutral,fund))
            for n,label in [('CURRENT','CURRENT'),('original','原晴雨25%'),('uniform','高位放量接年线防守／全平')]:
                assert summary[n]==before[scenario][label]
                checks+=1
            cases[scenario] = summary
            if main:
                crisis = [r for r in accounts['mixed']['ledger'] if crash.COVID_START<=r['date']<=crash.CRASH_END]
                flat = dict(sessions=len(crisis),flat_sessions=sum(r['short_shares']==0 for r in crisis),
                    maximum_exposure=max(r['exposure'] for r in crisis))
            print(scenario+' complete',flush=True)
    verify_hashes(inputs)
    save(folder,'results.json',dict(scenarios=cases,fixed_crisis=flat,replay_checks=checks,
        recovery_trace_exact=True))
    atomic_write(folder/'report.md',report(cases,flat,checks).encode('utf-8'))
    print('COMPLETE '+str(folder),flush=True)


if __name__=='__main__':
    run()
