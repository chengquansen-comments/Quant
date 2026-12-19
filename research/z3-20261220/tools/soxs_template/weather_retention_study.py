"""Reduce false or prolonged full covers while retaining observed top alerts."""
import datetime as dt
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .soxx_duration_policy import export_account
from .weather_study import cells
from .weather_mixed_study import PREVIOUS, crash, replay, three

MIXED = three.ROOT/'research/weather_mixed_20261106T071600_294906Z'
CASES = (
    ('qualified', '先放量再接年线', 'none', 1, False),
    ('qualified_year25', '先放量全平，单破年线减25%', 'none', 1, True),
    ('pending60', '未破年线满60日解锁', 'pending', 1, False),
    ('total60', '全平保护最多60日', 'total', 1, False),
    ('pair60', '两尺确认＋未破年线满60日解锁', 'pending', 2, False),
    ('pair_total60', '两尺确认＋全平最多60日', 'total', 2, False),
    ('all_total60', '三尺确认＋全平最多60日', 'total', 3, False),
)
LABELS = {'CURRENT':'CURRENT','original':'原晴雨25%','mixed':'上轮分级回补',
          **{key:label for key,label,*_ in CASES}}


def trace_candidate(days, features, baseline, year, expiry, breadth, year25):
    symbols = three.SYMBOLS
    latest_alert = dict.fromkeys(symbols,-100)
    used_alert = dict.fromkeys(symbols,-100)
    began = dict.fromkeys(symbols,None)
    saw_break = dict.fromkeys(symbols,False)
    recovery_days = dict.fromkeys(symbols,0)
    result = {s:{} for s in symbols}
    for i,day in enumerate(days):
        for s in symbols:
            f = features[s][day]
            if f['top'] and not f['below200']:
                latest_alert[s] = i
        recent_alerts = sum(i-last<20 for last in latest_alert.values())
        for s in symbols:
            f = features[s][day]
            prior = began[s]
            release = None
            if prior is not None:
                used_alert[s] = latest_alert[s]
                saw_break[s] = saw_break[s] or f['below200']
                repaired = not f['below200'] and f['above20'] and f['rising20']
                recovery_days[s] = recovery_days[s]+1 if repaired else 0
                wait = 1 if baseline[s][day]['qqq_bull'] else 2
                if i-prior>=60 and (expiry=='total' or expiry=='pending' and not saw_break[s]):
                    release = 'EXPIRY'
                elif saw_break[s] and recovery_days[s]>=wait:
                    release = 'REBOUND'
                if release:
                    began[s],saw_break[s],recovery_days[s] = None,False,0
            eligible = (latest_alert[s]>used_alert[s] and
                        (latest_alert[s]==i if breadth==1 else i-latest_alert[s]<20 and recent_alerts>=breadth))
            if began[s] is None and eligible:
                began[s],saw_break[s],recovery_days[s] = i,f['below200'],0
                used_alert[s] = latest_alert[s]
            soft = baseline[s][day]['original_active'] or year25 and year[s][day]['extra_active']
            hard = began[s] is not None
            result[s][day] = dict(original_active=soft,extra_active=hard,combined=soft or hard,
                start=days[began[s]] if hard else None,release=release,saw_year_break=saw_break[s],
                recent_alerts=recent_alerts)
    return result


def summarize(a, bars, ends):
    m = three.summarize(a,ends,'2021-01-05')
    m['covid'] = crash.window(a,bars,crash.COVID_START,crash.COVID_END)
    m['first_crash'] = crash.window(a,bars,crash.COVID_START,crash.CRASH_END)
    rows = [r for r in a['ledger'] if crash.COVID_START<=r['date']<=crash.CRASH_END]
    m['crash_flat_days'] = sum(r['short_shares']==0 for r in rows)
    return m


def markdown(results, counts):
    lines = ['# 晴雨减少全平时间的同窗试验','',
        '十年窗口为 2016-10-14 至 2026-10-14，疫情窗口为 2020-02-19 至 04-30。',
        '候选仅在实际高位放量信号触发后全平。单独破年线维持原晴雨或按普通信号回补25%。',
        '60日取自原放量均值窗口，确认取MA20的20日。原晴雨月首解除、已破年线的防守按原MA20反弹解除。限时版本增加指定到期口径。',
        '四种情景沿用主成本/压力成本和两种公司行动处理。',
        '', '|策略|疫情收盘回撤|疫情不利价回撤|急跌17日空仓日|十年年化|十年回撤|Calmar|',
        '|---|---:|---:|---:|---:|---:|---:|']
    for name,v in results['neutralized_main'].items():
        covid = v['covid']
        protection = [f'{covid[k]["drawdown"]:.2%}' for k in ('close','intraday')] if covid['status']=='PASS' else ['失败']*2
        lines.append('|'+ '|'.join([LABELS[name],*protection,str(v['crash_flat_days']),*cells(v['full'])])+'|')
    lines += ['', '|方案|SOXX强防守日|XSD强防守日|SMH强防守日|', '|---|---:|---:|---:|']
    for n,counts_by_sleeve in counts.items():
        lines.append('|'+ '|'.join([LABELS[n],*[str(counts_by_sleeve[s]) for s in three.SYMBOLS]])+'|')
    lines += ['', '逐年、2021年起和四种配对场景见 results.json。各候选逐日门禁及主情景账本可独立核对。',
        '疫情已经用于提出这些假设，结果属于历史比较。长期曲线为ETF价格与年化资金费代理。']
    return '\n'.join(lines)+'\n'


def run():
    days,bars,ends,prices,dividends,*_,inputs = three.inputs(three.ETF,three.PANEL)
    old_protocol = three.read(PREVIOUS/'protocol.json')
    mixed_protocol = three.read(MIXED/'protocol.json')
    verify_hashes({**old_protocol['inputs'],**mixed_protocol['inputs']})
    files = dict(features=PREVIOUS/'signal_features.json',baseline=PREVIOUS/'signals/top_to_year_rebound.json',
        year=PREVIOUS/'signals/year_rebound.json',reference=MIXED/'results.json')
    feat = three.read(files['features'])
    base = three.read(files['baseline'])
    year = three.read(files['year'])
    ref = three.read(files['reference'])['scenarios']
    traces = {'original':{s:{d:dict(v,extra_active=False,combined=v['original_active'])
                              for d,v in rows.items()} for s,rows in base.items()},
              'mixed':base}
    prefix = [d for d in days if d<=crash.CRASH_END]
    for n,_,expiry,breadth,year25 in CASES:
        traces[n] = trace_candidate(days,feat['sector'],base,year,expiry,breadth,year25)
        shortened = trace_candidate(prefix,feat['sector'],base,year,expiry,breadth,year25)
        assert all(shortened[s]=={d:traces[n][s][d] for d in prefix} for s in three.SYMBOLS)
    counts = {n:{s:sum(v['extra_active'] for d,v in stream.items() if d>=three.START)
                 for s,stream in trace.items()} for n,trace in traces.items()}
    inputs.update({str(p):sha(p) for p in (*files.values(),Path(__file__),three.FUNDING,three.PRIOR/'predictions.json')})
    folder = three.ROOT/'research'/('weather_retention_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    folder.mkdir(parents=True)
    save(folder,'protocol.json',dict(inputs={**mixed_protocol['inputs'],**inputs},candidates=CASES,
        horizon_sessions=60,confirmation_sessions=20,soft_cut=.25,hard_cut=1.,research=True,
        sequential_followups=['pair_total60','all_total60']))
    for n in traces:
        save(folder,f'signals/{n}.json',traces[n])
    price = three.relative_features(days,prices,ends)
    pred = three.read(three.PRIOR/'predictions.json')[three.CURRENT]['0']
    rate = float(three.read(three.FUNDING)['symbols']['SOXSUSDT']['annual_short_cost_rate'])
    scenarios = {}
    parity = 0
    for neutral in (True,False):
        dv = dividends['SOXS'] if neutral else {}
        for mode,(fund,slip) in {'main':(rate,.001),'stress':(2*rate,.003)}.items():
            scenario = ('neutralized' if neutral else 'raw')+'_'+mode
            main = scenario=='neutralized_main'
            current,_ = three.baseline_replay('CURRENT_ML',bars,ends,price,dv,pred,(fund*365.25/365,slip))
            cases = {'CURRENT':current}
            for n,trace in traces.items():
                sleeves = {}
                for s in three.SYMBOLS:
                    a,e = replay(bars,ends,price,dv,pred,trace[s],fund,slip)
                    sleeves[s] = three.sleeve_account(a)
                    if main:
                        save(folder,f'sleeves/{n}_{s}.json',dict(
                            account=export_account(sleeves[s],neutral,fund),unit_actions=e))
                cases[n] = three.combine(sleeves)
            summary = {n:summarize(a,bars,ends) for n,a in cases.items()}
            for n in ('CURRENT','original','mixed'):
                assert {k:v for k,v in summary[n].items() if k!='crash_flat_days'}==ref[scenario][n]
                parity+=1
            if main:
                for n,a in cases.items():
                    save(folder,'accounts/'+n+'.json',export_account(a,neutral,fund))
            scenarios[scenario] = summary
            print(scenario+' complete',flush=True)
    verify_hashes(inputs)
    save(folder,'results.json',dict(scenarios=scenarios,strong_days=counts,baseline_parities=parity,
        signal_prefix_checks=len(CASES)))
    atomic_write(folder/'report.md',markdown(scenarios,counts).encode('utf-8'))
    print('COMPLETE '+str(folder),flush=True)


if __name__=='__main__':
    run()
