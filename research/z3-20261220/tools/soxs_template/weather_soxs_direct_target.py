"""Test constant higher refill targets on the frozen SOXS 75% defense."""
import datetime as dt
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_policy, weather_soxs_add_study as timed
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .soxx_duration_policy import export_account
from .weather_study import cells

three, recent, sizes = timed.three,timed.recent,timed.sizes
SOURCE = three.ROOT/'research/weather_soxs_add_20261106T084141_455545Z'
LABELS = dict(base='原75%防守，目标70%',strong85='择机85%（强趋势）',direct85='固定目标85%',
              repair100='择机100%（修复期）',direct100='固定目标100%')


def replay(bars, ends, price, dividends, forecasts, levels, target, funding, slippage):
    days = [b['date'] for b in bars]
    prior = 0.
    entries = {}
    for d in days:
        if levels[d]>prior:
            entries[d] = levels[d]
        prior = levels[d]
    gated = {d:{**row,'base_restore_allowed':row['base_restore_allowed'] and not levels[d]}
             for d,row in price.items() if d in levels}
    foundation = weather_policy.foundation_controller(dict(foundation='relative70'),price,{},ends)
    core = weather_policy.ml_controller('cut25',forecasts,gated,ends,days)

    def apply(day, close, shares, nav, pending, base_state):
        order = foundation(day,close,shares,nav,pending,base_state)
        if day in entries:
            wanted = shares*entries[day]
            if wanted>max(0.,-order['quantity'] if order else 0.):
                order = dict(quantity=-wanted,reason='WEATHER_COVER',signal_date=day,signal_close=close)
        if levels[day] and order and order['quantity']>0:
            order = None
        accepted = core(day,close,shares,nav,order,base_state)
        if levels[day] and accepted and accepted['quantity']>0:
            raise ValueError('SOXS_DIRECT_TARGET_RISK_BYPASS')
        return accepted

    return weather_policy.simulate(bars,ends,parameters={'base_target':target},shock_trigger=.15,shock_cut=.1,
        trade_start=three.START,borrow=funding*365.25/365,extra_slippage=slippage,
        dividends=dividends,risk_control=apply)


def run():
    old_protocol = three.read(SOURCE/'protocol.json')
    verify_hashes(old_protocol['inputs'])
    days,bars,ends,prices,dividends,pred,_,strict,hashes,_ = sizes.previous.inputs()
    active_path = timed.prior.PREVIOUS/'signals.json'
    active = three.read(active_path)['active']
    assert active==three.read(sizes.SOURCE/'signals.json')['active']
    levels = {s:{d:max(1. if v['extra_active'] else .25 if v['original_active'] else 0.,
                       .75 if active[d] else 0.) for d,v in rows.items()} for s,rows in strict.items()}
    previous_stats = SOURCE/'results.json'
    archived = three.read(previous_stats)['scenarios']
    price = three.relative_features(days,prices,ends)
    funding = float(three.read(three.FUNDING)['symbols']['SOXSUSDT']['annual_short_cost_rate'])
    folder = three.ROOT/'research'/('weather_soxs_direct_target_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    folder.mkdir(parents=True)
    hashes.update({str(p):sha(p) for p in (Path(__file__),previous_stats,active_path,SOURCE/'accounts/base.json')})
    save(folder,'protocol.json',dict(inputs={**old_protocol['inputs'],**hashes},fixed_targets=[.7,.85,1.],
        start=three.START,end=recent.END,only_target_changes=True,execution='next_open'))
    next_open = dict(zip(days,days[1:]))
    result = {}
    matches = 0
    for neutral in (True,False):
        dv = dividends['SOXS'] if neutral else {}
        for cost,(fund,slip) in {'main':(funding,.001),'stress':(2*funding,.003)}.items():
            scenario = ('neutralized' if neutral else 'raw')+'_'+cost
            main = scenario=='neutralized_main'
            rows = {k:archived[scenario][k] for k in ('strong85','repair100')}
            for n,target in [('base',.7),('direct85',.85),('direct100',1.)]:
                sleeves = {}
                for s in three.SYMBOLS:
                    a = replay(bars,ends,price,dv,pred,levels[s],target,fund,slip)
                    if n=='base':
                        assert a==timed.prior.replay(bars,ends,price,dv,pred,levels[s],fund,slip)[0]
                        matches+=1
                    assert all(next_open[f['signal_date']]==f['execution_date'] for f in a['fills'])
                    sleeves[s] = three.sleeve_account(a)
                    if main and n!='base':
                        save(folder,f'sleeves/{n}_{s}.json',export_account(sleeves[s],neutral,fund))
                combined = three.combine(sleeves)
                m = sizes.summarize(combined,bars,ends,days)
                if n=='base':
                    assert all(v==archived[scenario]['base'][k] for k,v in m.items())
                    matches+=1
                m['covid'] = recent.crash.window(combined,bars,'2020-02-19','2020-04-30')
                m['maximum_close_exposure'] = max(r['exposure'] for r in combined['ledger'] if r['date']>=three.START)
                rows[n] = m
                if main:
                    exported = export_account(combined,neutral,fund)
                    if n=='base':
                        assert exported==three.read(SOURCE/'accounts/base.json')
                    save(folder,f'accounts/{n}.json',exported)
            result[scenario] = rows
            print(scenario+' complete',flush=True)
    verify_hashes(hashes)
    save(folder,'results.json',dict(scenarios=result,baseline_parities=matches))
    lines = ['# SOXS 晴雨版直接提高常态目标','',
        f'历史窗口 {three.START} 至 {recent.END}。近期波段自 {recent.WAVE} 收盘。',
        '固定档仅提高原周度补空目标，原75%防守、其他风险控制和恢复规则沿用。',
        '', '|方案|全期年化|全期回撤|Calmar|近期回撤|2020回撤|最高收盘敞口|',
        '|---|---:|---:|---:|---:|---:|---:|']
    for n,label in LABELS.items():
        m = result['neutralized_main'][n]
        v = [f'{m[k]["close"]["drawdown"]:.2%}' if m[k]['status']=='PASS' else '失败' for k in ('wave','covid')]
        lines.append('|'+ '|'.join([label,*cells(m['full']),*v,f'{m["maximum_close_exposure"]:.2f}×'])+'|')
    lines += ['',f'70% 对照复现 {matches} 项。四情景及逐日账本见 JSON。',
              '使用历史 ETF 价格与资金费代理，下一开盘成交。']
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))
    print('COMPLETE '+str(folder),flush=True)


if __name__=='__main__':
    run()
