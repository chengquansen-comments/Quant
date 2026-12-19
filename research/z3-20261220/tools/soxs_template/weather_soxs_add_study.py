"""Increase permitted ordinary refills selectively on the frozen 75% defense."""
import datetime as dt
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_policy, weather_soxs_bridge_75 as prior
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .soxx_duration_policy import export_account
from .weather_study import cells

three, recent, sizes = prior.three, prior.recent, prior.sizes
SOURCE = three.ROOT/'research/weather_soxs_bridge_75_20261106T083249_982319Z'
CASES = {'base':('原75%防守',.7,False),
         'strong85':('强趋势补到85%',.85,False),'strong100':('强趋势补到100%',1.,False),
         'repair85':('解除防守后补到85%',.85,True),'repair100':('解除防守后补到100%',1.,True)}


def eligibility(days, prices, levels):
    close = {s:[r['close'] for r in prices[s]] for s in (*three.SYMBOLS,'QQQ')}
    trend = {}
    for i,d in enumerate(days):
        if i<199:
            trend[d] = False
            continue
        year_ok = all(close[s][i]>math.fsum(close[s][i-199:i+1])/200 for s in ('QQQ','SOXX'))
        rising = sum(p[i]>math.fsum(p[i-19:i+1])/20 and p[i]>p[i-20]
                     for s,p in close.items() if s in three.SYMBOLS)
        trend[d] = year_ok and rising>=2
    repair = {s:{} for s in three.SYMBOLS}
    for s in three.SYMBOLS:
        last_exit = None
        previous = 0.
        for i,d in enumerate(days):
            level = levels[s][d]
            if level:
                last_exit = None
            elif previous:
                last_exit = i
            repair[s][d] = trend[d] and last_exit is not None and i-last_exit<20
            previous = level
    return trend,repair


def replay(bars, ends, price, dividends, forecasts, levels, allowed, target, funding, slippage):
    days = [b['date'] for b in bars]
    entries = {}
    last = 0.
    for d in days:
        if levels[d]>last:
            entries[d] = levels[d]
        last = levels[d]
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
        if (target>.7 and not levels[day] and day in ends and allowed[day] and order
                and order['reason']=='REFILL' and order['quantity']>0 and not base_state['risk']
                and not base_state.get('restore_pending',False) and gated[day]['base_restore_allowed']):
            qty = target*nav/close-shares
            if qty>order['quantity']:
                order = dict(order,quantity=qty,extra_short=qty-order['quantity'],boost_target=target)
        accepted = core(day,close,shares,nav,order,base_state)
        if levels[day] and accepted and accepted['quantity']>0:
            raise ValueError('SOXS_ADD_RISK_BYPASS')
        return accepted

    return weather_policy.simulate(bars,ends,parameters={'base_target':.7},shock_trigger=.15,shock_cut=.1,
        trade_start=three.START,borrow=funding*365.25/365,extra_slippage=slippage,
        dividends=dividends,risk_control=apply)


def run():
    frozen = three.read(SOURCE/'protocol.json')
    verify_hashes(frozen['inputs'])
    days,bars,ends,prices,dividends,pred,_,strict,hashes,_ = sizes.previous.inputs()
    signal_path = prior.PREVIOUS/'signals.json'
    active = three.read(signal_path)['active']
    assert active==three.read(sizes.SOURCE/'signals.json')['active']
    levels = {s:{d:max(1. if row['extra_active'] else .25 if row['original_active'] else 0.,
                       .75 if active[d] else 0.) for d,row in rows.items()} for s,rows in strict.items()}
    strong,repair = eligibility(days,prices,levels)
    base_results = three.read(SOURCE/'results.json')['scenarios']
    price = three.relative_features(days,prices,ends)
    funding = float(three.read(three.FUNDING)['symbols']['SOXSUSDT']['annual_short_cost_rate'])
    folder = three.ROOT/'research'/('weather_soxs_add_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    folder.mkdir(parents=True)
    hashes.update({str(p):sha(p) for p in (signal_path,SOURCE/'account.json',SOURCE/'results.json',Path(__file__))})
    save(folder,'protocol.json',dict(inputs={**frozen['inputs'],**hashes},cases=CASES,
        signal_clock='full_week_close',execution='next_open',exit_policy='original_cuts_and_asymmetric_refill'))
    save(folder,'signals.json',dict(strong=strong,repair=repair))
    next_day = dict(zip(days,days[1:]))
    result = {}
    checks = 0
    for neutral in (True,False):
        dv = dividends['SOXS'] if neutral else {}
        for mode,(fund,slip) in {'main':(funding,.001),'stress':(2*funding,.003)}.items():
            scenario = ('neutralized' if neutral else 'raw')+'_'+mode
            main = scenario=='neutralized_main'
            result[scenario] = {}
            for n,(_,target,after_defense) in CASES.items():
                sleeves = {}
                for s in three.SYMBOLS:
                    allowed = repair[s] if after_defense else strong
                    a = replay(bars,ends,price,dv,pred,levels[s],allowed,target,fund,slip)
                    if n=='base':
                        assert a==prior.replay(bars,ends,price,dv,pred,levels[s],fund,slip)[0]
                        checks+=1
                    fills = [f for f in a['fills'] if 'extra_short' in f]
                    assert all(f['signal_date'] in ends and allowed[f['signal_date']] and
                        not levels[s][f['signal_date']] and next_day[f['signal_date']]==f['execution_date'] for f in fills)
                    if main and n!='base':
                        save(folder,f'boost_fills/{n}_{s}.json',fills)
                    sleeves[s] = three.sleeve_account(a)
                    for fill in sleeves[s]['fills']:
                        if 'extra_short' in fill:
                            fill['extra_short'] /= 3
                combined = three.combine(sleeves)
                m = sizes.summarize(combined,bars,ends,days)
                if n=='base':
                    assert m==base_results[scenario]['bridge75']
                    if main:
                        assert export_account(combined,neutral,fund)==three.read(SOURCE/'account.json')
                    checks+=1
                m['covid'] = recent.crash.window(combined,bars,'2020-02-19','2020-04-30')
                m['boost_fills'] = sum('extra_short' in f for f in combined['fills'])
                m['maximum_close_exposure'] = max(r['exposure'] for r in combined['ledger'] if r['date']>=three.START)
                result[scenario][n] = m
                if main:
                    save(folder,f'accounts/{n}.json',export_account(combined,neutral,fund))
            print(scenario+' complete',flush=True)
    verify_hashes(hashes)
    save(folder,'results.json',dict(scenarios=result,baseline_parities=checks))
    lines = ['# SOXS 75% 晴雨版择机提高空头目标','',
        f'回测窗口 {three.START} 至 {recent.END}，最近波段自 {recent.WAVE} 收盘。',
        '只扩大原规则允许的普通补空。强趋势要求 QQQ 与 SOXX 高于 MA200，且三尺至少两只高于上升 MA20。',
        '解除防守版本还要求本份在 20 交易日内退出全部晴雨防守。目标恢复后沿用原不强制回补规则。',
        '', '|方案|全期年化|全期回撤|Calmar|近期回撤|2020 回撤|最高收盘敞口|加档成交|',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for n,m in result['neutralized_main'].items():
        values = [f'{m[k]["close"]["drawdown"]:.2%}' if m[k]['status']=='PASS' else '失败' for k in ('wave','covid')]
        lines.append('|'+ '|'.join([CASES[n][0],*cells(m['full']),*values,
            f'{m["maximum_close_exposure"]:.2f}×',str(m['boost_fills'])])+'|')
    lines += ['',f'原 75% 账本与指标复现 {checks} 项。四成本情景与成交详见 JSON。',
              'ETF 价格和资金费代理沿用前轮。本研究使用已观察历史。']
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))
    print('COMPLETE '+str(folder),flush=True)


if __name__=='__main__':
    run()
