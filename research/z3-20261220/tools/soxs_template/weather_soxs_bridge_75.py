"""One additional SOXS cover size on the frozen intraweek signal."""
import datetime as dt
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_soxs_bridge_sizes as sizes, weather_policy
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .soxx_duration_policy import export_account
from .weather_study import cells

three = sizes.three
recent = sizes.recent
PREVIOUS = three.ROOT/'research/weather_soxs_bridge_sizes_20261106T082624_219722Z'
LABELS = dict(all_total60='当前三尺版',bridge50='周内回补50%',bridge75='周内回补75%',bridge='周内全平')


def replay(bars, ends, price, dividends, forecasts, levels, funding, slippage):
    days = [b['date'] for b in bars]
    entries = {}
    prior = 0.
    for day in days:
        level = levels[day]
        if type(level) is bool or level not in (0.,.25,.5,.75,1.):
            raise ValueError('SOXS_BRIDGE_75_INVALID_LEVEL')
        if level>prior:
            entries[day] = level
        prior = level
    gated = {d:{**row,'base_restore_allowed':row['base_restore_allowed'] and not levels[d]}
             for d,row in price.items() if d in levels}
    foundation = weather_policy.foundation_controller(dict(foundation='relative70'),price,{},ends)
    core = weather_policy.ml_controller('cut25',forecasts,gated,ends,days)
    events = []

    def apply(day, close, shares, nav, pending, base_state):
        order = foundation(day,close,shares,nav,pending,base_state)
        if day in entries:
            cut = entries[day]
            wanted = shares*cut
            if wanted>max(0.,-order['quantity'] if order else 0.):
                order = dict(quantity=-wanted,reason='WEATHER_COVER',signal_date=day,signal_close=close)
            events.append(dict(date=day,cut=cut,signal_shares=shares,proposed_cover=wanted))
        if levels[day] and order and order['quantity']>0:
            order = None
        accepted = core(day,close,shares,nav,order,base_state)
        if levels[day] and accepted and accepted['quantity']>0:
            raise ValueError('SOXS_BRIDGE_75_RECOVERY_BYPASS')
        return accepted

    a = weather_policy.simulate(bars,ends,parameters={'base_target':.7},shock_trigger=.15,shock_cut=.1,
        trade_start=three.START,borrow=funding*365.25/365,extra_slippage=slippage,
        dividends=dividends,risk_control=apply)
    return a,events


def run():
    source = three.read(PREVIOUS/'protocol.json')
    verify_hashes(source['inputs'])
    days,bars,ends,prices,dividends,forecast,_,strict,hashes,_ = sizes.previous.inputs()
    signals_path = PREVIOUS/'signals.json'
    signals = three.read(signals_path)
    active = signals['active']
    assert active==three.read(sizes.SOURCE/'signals.json')['active']
    assert set(active)==set(days) and not any(active[d] for d in ends)
    prior_results = PREVIOUS/'results.json'
    archive = three.read(prior_results)['scenarios']
    intensity = {s:{d:max(1. if row['extra_active'] else .25 if row['original_active'] else 0.,
                       .75 if active[d] else 0.) for d,row in rows.items()} for s,rows in strict.items()}
    price = three.relative_features(days,prices,ends)
    funding = float(three.read(three.FUNDING)['symbols']['SOXSUSDT']['annual_short_cost_rate'])
    folder = three.ROOT/'research'/('weather_soxs_bridge_75_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    folder.mkdir(parents=True)
    hashes.update({str(p):sha(p) for p in (signals_path,prior_results,Path(__file__),
        PREVIOUS/'protocol.json',PREVIOUS/'accounts/bridge50.json',PREVIOUS/'accounts/bridge.json')})
    save(folder,'protocol.json',dict(inputs={**source['inputs'],**hashes},fraction=.75,
        signals_unchanged=True,release='FULL_WEEK_CLOSE',start=three.START,end=recent.END))
    result = {}
    checks = 0
    next_day = dict(zip(days,days[1:]))
    for neutral in (True,False):
        dv = dividends['SOXS'] if neutral else {}
        for cost,(fund,slip) in {'main':(funding,.001),'stress':(2*funding,.003)}.items():
            scenario = ('neutralized' if neutral else 'raw')+'_'+cost
            main = scenario=='neutralized_main'
            accounts = {n:{} for n in ('bridge50','bridge','bridge75')}
            for s in three.SYMBOLS:
                args = bars,ends,price,dv,forecast
                for n,fraction in [('bridge50',.5),('bridge',1.),('bridge75',.75)]:
                    levels = intensity[s] if n=='bridge75' else sizes.levels_for(days,strict[s],active,fraction)
                    a,events = replay(*args,levels,fund,slip)
                    if n!='bridge75':
                        assert a==sizes.replay_levels(*args,levels,fund,slip)[0]
                        checks+=1
                    assert all(next_day[f['signal_date']]==f['execution_date'] for f in a['fills'])
                    accounts[n][s] = three.sleeve_account(a)
                    if main and n=='bridge75':
                        save(folder,f'sleeves/{s}.json',dict(account=export_account(accounts[n][s],neutral,fund),
                            unit_actions=events))
            combined = {n:three.combine(a) for n,a in accounts.items()}
            variants = {n:sizes.summarize(a,bars,ends,days) for n,a in combined.items()}
            for n in ('bridge50','bridge'):
                assert variants[n]==archive[scenario][n]
                if main:
                    assert export_account(combined[n],neutral,fund)==three.read(PREVIOUS/f'accounts/{n}.json')
                checks+=1
            result[scenario] = {'all_total60':archive[scenario]['all_total60'],**variants}
            if main:
                save(folder,'account.json',export_account(combined['bridge75'],neutral,fund))
            print(scenario+' complete',flush=True)
    verify_hashes(hashes)
    save(folder,'results.json',dict(scenarios=result,parity_checks=checks))
    lines = ['# SOXS 周内回补75%','',
        f'交易窗口 {three.START} 至 {recent.END}。最近波段从 {recent.WAVE} 收盘起算。',
        '两尺确认、收盘决定、下一开盘执行和完整周交接均沿用冻结信号，只有回补比例改变。',
        '', '|方案|最近收盘回撤|最近不利价回撤|全期年化|全期最大回撤|Calmar|',
        '|---|---:|---:|---:|---:|---:|']
    for n in LABELS:
        x = result['neutralized_main'][n]
        w = x['wave']
        v = [f'{w[k]["drawdown"]:.2%}' for k in ('close','intraday')] if w['status']=='PASS' else ['失败']*2
        lines.append('|'+ '|'.join([LABELS[n],*v,*cells(x['full'])])+'|')
    lines += ['',f'两档旧规则与汇总指标复现 {checks} 项。四成本情景、逐日账本与逐笔成交见 JSON。',
              '本次为已知历史波段比较，使用 ETF 价格与资金费代理。']
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))
    print('COMPLETE '+str(folder),flush=True)


if __name__=='__main__':
    run()
