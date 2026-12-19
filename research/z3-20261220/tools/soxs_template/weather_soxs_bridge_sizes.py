"""Isolate SOXS intraweek cover size using the previously frozen trigger."""
import datetime as dt
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_policy, weather_soxs_bridge_study as previous
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .soxx_duration_policy import export_account
from .weather_study import cells

recent = previous.recent
three = previous.three
SOURCE = three.ROOT/'research/weather_soxs_bridge_20261106T082026_764155Z'
LABELS = {**previous.LABELS,'bridge25':'周内回补25%','bridge50':'周内回补50%'}


def levels_for(days, original, bridge, fraction):
    if fraction not in (0.,.25,.5,1.):
        raise ValueError('SOXS_BRIDGE_SIZE_FRACTION')
    return {d:max(1. if original[d]['extra_active'] else .25 if original[d]['original_active'] else 0.,
                   fraction if bridge[d] else 0.) for d in days}


def replay_levels(bars, ends, price, dividends, forecasts, levels, funding, slippage):
    days = [b['date'] for b in bars]
    prior = 0.
    entries = {}
    for d in days:
        level = levels[d]
        if level not in (0.,.25,.5,1.) or isinstance(level,bool):
            raise ValueError('SOXS_BRIDGE_SIZE_RISK_LEVEL:'+d)
        if level>prior:
            entries[d] = prior,level
        prior = level
    gated = {d:{**row,'base_restore_allowed':row['base_restore_allowed'] and not levels[d]}
             for d,row in price.items() if d in levels}
    foundation = weather_policy.foundation_controller(dict(foundation='relative70'),price,{},ends)
    core = weather_policy.ml_controller('cut25',forecasts,gated,ends,days)
    events = []

    def apply(day, close, shares, nav, pending, base_state):
        order = foundation(day,close,shares,nav,pending,base_state)
        if day in entries:
            previous_level,cut = entries[day]
            want = shares*cut
            if want>max(0.,-order['quantity'] if order else 0.):
                order = dict(quantity=-want,reason='WEATHER_COVER',signal_date=day,signal_close=close)
            events.append(dict(date=day,previous_cut=previous_level,cut=cut,
                               signal_shares=shares,proposed_cover=want))
        if levels[day] and order and order['quantity']>0:
            order = None
        result = core(day,close,shares,nav,order,base_state)
        if levels[day] and result and result['quantity']>0:
            raise ValueError('SOXS_BRIDGE_SIZE_RECOVERY_BYPASS:'+day)
        if day in entries and levels[day]==1. and shares and (not result or result['quantity']!=-shares):
            raise ValueError('SOXS_BRIDGE_SIZE_FULL_COVER:'+day)
        return result

    account = weather_policy.simulate(bars,ends,parameters={'base_target':.7},shock_trigger=.15,
        shock_cut=.1,trade_start=three.START,borrow=funding*365.25/365,extra_slippage=slippage,
        dividends=dividends,risk_control=apply)
    return account,events


def summarize(a, bars, ends, days):
    full = three.period_metrics(a,ends,three.START,recent.END) if a['status']=='PASS_PRICE_PROXY' else dict(
        status='FAILED',failure_date=a.get('failure_date',a['ledger'][-1]['date']))
    return dict(full=full,wave=recent.metrics(a,bars,days),status=a['status'])


def run():
    parent = three.read(SOURCE/'protocol.json')
    verify_hashes(parent['inputs'])
    days,bars,ends,prices,dividends,pred,base,strict,hashes,_ = previous.inputs()
    archived = three.read(SOURCE/'signals.json')
    aliases = {'QQQ':'SOXX','QQQE':'XSD','XLK':'SMH'}
    px = {k:[r['close'] for r in prices[s]] for k,s in aliases.items()}
    raw = {d:v['breadth'] for d,v in previous.raw_flags(days,px,ends).items()}
    active,starts = previous.bridge(days,raw,{d:{'cap':None} for d in ends})
    assert (raw,active,starts)==(archived['raw'],archived['active'],archived['starts'])
    previous_stats = three.read(SOURCE/'results.json')['scenarios']
    original = {s:{d:dict(v,extra_active=False,combined=v['original_active']) for d,v in rows.items()}
                for s,rows in base.items()}
    hard = {s:{d:dict(v,extra_active=v['extra_active'] or active[d],combined=v['combined'] or active[d])
               for d,v in rows.items()} for s,rows in strict.items()}
    soft = {s:{d:dict(v,original_active=v['original_active'] or active[d],combined=v['combined'] or active[d])
               for d,v in rows.items()} for s,rows in strict.items()}
    intensity = {n:{s:levels_for(days,ds,active,cut) for s,ds in strict.items()}
                 for n,cut in [('bridge25',.25),('bridge50',.5),('bridge',1.)]}
    folder = three.ROOT/'research'/('weather_soxs_bridge_sizes_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    folder.mkdir(parents=True)
    extra = [SOURCE/'protocol.json',SOURCE/'signals.json',SOURCE/'results.json',Path(__file__)]
    extra.extend(SOURCE/'accounts'/f'{n}.json' for n in ('CURRENT','original','all_total60','bridge'))
    hashes.update({str(p):sha(p) for p in extra})
    save(folder,'protocol.json',dict(inputs={**parent['inputs'],**hashes},bridge_cover=[.25,.5,1.],
        signal_exact=True,release='FULL_WEEK_CLOSE',only_risk_escalation=True))
    save(folder,'signals.json',dict(active=active,starts=starts))
    price = three.relative_features(days,prices,ends)
    next_day = dict(zip(days,days[1:]))
    funding = float(three.read(three.FUNDING)['symbols']['SOXSUSDT']['annual_short_cost_rate'])
    results = {}
    parity = 0
    for neutral in (True,False):
        dv = dividends['SOXS'] if neutral else {}
        for mode,(fund,slip) in {'main':(funding,.001),'stress':(2*funding,.003)}.items():
            scenario = ('neutralized' if neutral else 'raw')+'_'+mode
            main = scenario=='neutralized_main'
            current,_ = three.baseline_replay('CURRENT_ML',bars,ends,price,dv,pred,(fund*365.25/365,slip))
            accounts = {'CURRENT':current}
            for n in LABELS:
                if n=='CURRENT':
                    continue
                sleeves = {}
                for s in three.SYMBOLS:
                    args = bars,ends,price,dv,pred
                    if n in intensity:
                        a,e = replay_levels(*args,intensity[n][s],fund,slip)
                        if n!='bridge50':
                            known = hard[s] if n=='bridge' else soft[s]
                            assert a==recent.replay(*args,known,fund,slip)[0]
                            parity+=1
                    else:
                        known = original[s] if n=='original' else strict[s]
                        a,e = recent.replay(*args,known,fund,slip)
                    assert all(next_day[x['signal_date']]==x['execution_date'] for x in a['fills'])
                    sleeves[s] = three.sleeve_account(a)
                    if main and n in ('bridge25','bridge50'):
                        save(folder,f'sleeves/{n}_{s}.json',dict(
                            account=export_account(sleeves[s],neutral,fund),unit_actions=e))
                accounts[n] = three.combine(sleeves)
            summary = {n:summarize(a,bars,ends,days) for n,a in accounts.items()}
            for n in ('CURRENT','original','all_total60','bridge'):
                assert summary[n]==previous_stats[scenario][n]
                parity+=1
            if main:
                for n,a in accounts.items():
                    exported = export_account(a,neutral,fund)
                    if n in ('CURRENT','original','all_total60','bridge'):
                        assert exported==three.read(SOURCE/'accounts'/f'{n}.json')
                    save(folder,f'accounts/{n}.json',exported)
            results[scenario] = summary
            print(scenario+' complete',flush=True)
    verify_hashes(hashes)
    save(folder,'results.json',dict(scenarios=results,parity_checks=parity,signal_and_recovery_exact=True))
    lines = ['# SOXS 两尺周内回补幅度','',
        f'全窗 {three.START} 至 {recent.END}，最近波段从 {recent.WAVE} 收盘起算。',
        '仅变化周内回补幅度。同日取最高等级，已按同档回补时不重复减仓。完整周交回原规则。',
        '', '|策略|近期收盘回撤|近期不利价回撤|年化|全期回撤|Calmar|',
        '|---|---:|---:|---:|---:|---:|']
    for n,x in results['neutralized_main'].items():
        w = x['wave']
        v = [f'{w[k]["drawdown"]:.2%}' for k in ('close','intraday')] if w['status']=='PASS' else ['失败']*2
        lines.append('|'+ '|'.join([LABELS[n],*v,*cells(x['full'])])+'|')
    lines += ['',f'{parity} 项旧账本和同幅度对照复现。四情景、逐日账本及成交见 JSON。',
              '价格和资金费沿用历史代理。本轮未改变预警日期、解除日期及原策略。']
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))
    print('COMPLETE '+str(folder),flush=True)


if __name__=='__main__':
    run()
