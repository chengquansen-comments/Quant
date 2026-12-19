"""A temporary intraweek cover layer for the frozen SQQQ weather research."""
import datetime as dt
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from tools.soxs_template.decade_credit_study import verify_hashes
from tools.soxs_template.outer_research_study import save, sha
from .risk_search import schedule
from .study import OUTPUT, full_week_endpoints, risk_flags
from .weather_replay import replay
from .weather_study import END, SCALES, START, combine, market, read, stats, three

PREVIOUS = OUTPUT/'weather/20261106T080528_820927Z'
RULES = dict(wtd='本周跌3%',rolling='近5日跌3%',depth='20日高点回撤4%',
             breadth='QQQ及另一尺回撤4%',joint='QQQ及另一尺均达5日跌3%且回撤4%')


def raw_flags(days, prices, calendar_ends):
    rows = {}
    last_week = None
    for i,day in enumerate(days):
        q = prices['QQQ'][i]
        depth = {s:i>=19 and p[i]/max(p[i-19:i+1])-1<=-.04 for s,p in prices.items()}
        rolling = {s:i>=5 and p[i]/p[i-5]-1<=-.03 for s,p in prices.items()}
        joint = {s:depth[s] and rolling[s] for s in SCALES}
        rows[day] = dict(
            wtd=last_week is not None and q/last_week-1<=-.03,
            rolling=rolling['QQQ'],depth=depth['QQQ'],
            breadth=depth['QQQ'] and sum(depth.values())>=2,
            joint=joint['QQQ'] and sum(joint.values())>=2)
        if day in calendar_ends:
            last_week = q
    return rows


def bridge(days, raw, weekly_guard):
    active = False
    native = False
    previous = False
    result = {}
    starts = []
    for day in days:
        risk = raw[day]
        if day in weekly_guard:
            active = False
            native = weekly_guard[day]['cap'] is not None
        elif risk and not previous and not native and not active:
            active = True
            starts.append(day)
        result[day] = active
        previous = risk
    return result,starts


def summary(a):
    return dict(full=stats(a,START,END),covid=stats(a,'2020-02-19','2020-04-30'),
                year2022=stats(a,'2022-01-01','2022-12-31'),recent=stats(a,'2026-06-23',END))


def label(name):
    if name in ('CURRENT','three'):
        return '原周度策略' if name=='CURRENT' else '当前三尺版'
    kind,amount = name.split('_')
    return RULES[kind]+'，回补'+amount+'%'


def report(results, signals):
    lines = ['# SQQQ 晴雨周内提前回补','',
        f'同窗 {START} 至 {END}，最近波段自 2026-06-22 收盘起算。',
        '周内首次跨过跌幅门槛，在下一开盘回补，至完整周收盘交回原周度策略。上周已进入原 5% 防守时无需重复触发。',
        '原三尺、普通晴雨和周度规则均保留。同日取较强回补等级，期间禁止新增。',
        '', '|方案|十年年化|十年收盘回撤|Calmar|近期收盘回撤|近期开盘及日内不利回撤|2020回撤|',
        '|---|---:|---:|---:|---:|---:|---:|']
    for name,values in results['neutralized_main'].items():
        f,r,c = (values[k] for k in ('full','recent','covid'))
        nums = [f'{f["cagr"]:.2%}',f'{f["mdd"]:.2%}',f'{f["calmar"]:.3f}'] if f['status']=='PASS' else ['失败']*3
        rr = [f'{r[k]:.2%}' for k in ('mdd','intraday')] if r['status']=='PASS' else ['失败']*2
        lines.append('|'+ '|'.join([label(name),*nums,*rr,f'{c["mdd"]:.2%}' if c['status']=='PASS' else '失败'])+'|')
    lines += ['', '|预警|评分期周内入险次数|2026年10月首次信号|', '|---|---:|---|']
    for kind,x in signals.items():
        october = next((d for d in x['entries'] if d.startswith('2026-10')), '—')
        lines.append(f'|{RULES[kind]}|{sum(d>=START for d in x["entries"])}|{october}|')
    lines += ['', '资金费和成本沿用原三尺的四个场景。历史数据含本次回撤，结果属于同窗回测。',
        '每日账本、成交、峰谷、压力与非正权益记录见 JSON。']
    return '\n'.join(lines)+'\n'


def run():
    source = read(PREVIOUS/'protocol.json')
    verify_hashes(source['inputs'])
    days,funds,_,hashes = market()
    signal_path = PREVIOUS/'signals.json'
    stored = read(signal_path)
    base_levels = stored['levels']['three']
    if any(set(ds)!=set(days) for ds in base_levels.values()):
        raise ValueError('SQQQ_BRIDGE_SIGNAL_CALENDAR')
    px = {s:[r['close'] for r in funds[s]['bars']] for s in SCALES}
    frames = {s:{r['session']:r for r in funds[s]['bars']} for s in ('SQQQ','QQQ')}
    bars = [dict(date=dt.date.fromisoformat(d),SQQQ=frames['SQQQ'][d]['open'],
        SQQQ_close=frames['SQQQ'][d]['close'],SQQQ_high=frames['SQQQ'][d]['high'],
        QQQ=frames['QQQ'][d]['open'],QQQ_close=frames['QQQ'][d]['close']) for d in days if d>=START]
    old_guard = schedule(risk_flags(bars,full_week_endpoints(bars)),'W01_03',False,2,.05)
    calendar = [{'date':dt.date.fromisoformat(d)} for d in days]
    ends = {days[i] for i in full_week_endpoints(calendar)}
    flags = raw_flags(days,px,ends)
    selected = {}
    levels = {'three':base_levels}
    for kind in RULES:
        raw = {d:r[kind] for d,r in flags.items()}
        active,starts = bridge(days,raw,old_guard)
        shortened = [d for d in days if d<='2026-10-14']
        assert bridge(shortened,raw,old_guard)[0]=={d:active[d] for d in shortened}
        assert all(not active[d] for d in old_guard)
        selected[kind] = dict(active=active,entries=starts)
        for cut in (25,50,100) if kind in ('breadth','wtd') else (25,50):
            levels[f'{kind}_{cut}'] = {s:{d:max(v,cut/100 if active[d] else 0.) for d,v in ds.items()}
                                       for s,ds in base_levels.items()}
    funding = float(read(three.FUNDING)['symbols']['SQQQUSDT']['annual_short_cost_rate'])
    prior_path = PREVIOUS/'results.json'
    old = read(prior_path)
    hashes.update({str(p):sha(p) for p in (signal_path,prior_path,Path(__file__),three.FUNDING)})
    folder = OUTPUT/'weather_bridge'/dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')
    folder.mkdir(parents=True)
    save(folder,'protocol.json',dict(inputs={**source['inputs'],**hashes},start=START,end=END,
        candidate_rules=RULES,cover_fractions=[.25,.5],followup_full_cover=['breadth','wtd'],
        next_open=True,release='FULL_WEEK_CLOSE',train=False))
    save(folder,'signals.json',selected)
    result = {}
    parity = 0
    next_session = dict(zip(days,days[1:]))
    before_start = days[days.index(START)-1]
    for adjusted in (True,False):
        b = [dict(row,dividend=funds['SQQQ']['dividends'].get(row['date'].isoformat(),0.) if adjusted else 0.)
             for row in bars]
        for mode,rate,fees in [('main',funding,13.6),('stress',abs(funding),33.6)]:
            scenario = ('neutralized' if adjusted else 'raw')+'_'+mode
            main = scenario=='neutralized_main'
            accounts = {'CURRENT':replay(b,old_guard,None,rate,fees)}
            for name,signals in levels.items():
                sleeves = {s:replay(b,old_guard,ds,rate,fees,initial_level=ds[before_start])
                           for s,ds in signals.items()}
                assert all(next_session[f['signal_date']]==f['date'] for a in sleeves.values()
                           for f in a['fills'] if f['signal_date'])
                accounts[name] = combine(sleeves)
                if main:
                    save(folder,'sleeves/'+name+'.json',sleeves)
            values = {n:summary(a) for n,a in accounts.items()}
            for n in ('CURRENT','three'):
                assert values[n]==old[scenario][n]
                parity+=1
            result[scenario] = values
            if main:
                save(folder,'accounts.json',accounts)
            print(scenario+' complete',flush=True)
    verify_hashes(hashes)
    save(folder,'results.json',dict(scenarios=result,benchmark_parities=parity,signal_prefix_checks=len(RULES)))
    atomic_write(folder/'report.md',report(result,selected).encode('utf-8'))
    print('COMPLETE '+str(folder),flush=True)


if __name__=='__main__':
    run()
