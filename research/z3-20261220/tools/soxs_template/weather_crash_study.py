"""Fixed winter, pullback and MA20 SOXS guards derived from the sunny/rainy rules."""
import datetime as dt
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .soxx_duration_policy import export_account
from .weather_study import cells
from .weather_warmup_study import EARLY, STATE as WARMUP, stitch, three
from . import weather_policy

COVID_START, COVID_END = '2020-02-19','2020-04-30'
CRASH_END = '2020-03-12'
CASES = (
    ('原晴雨25%', 'original', 'monthly', .25),
    ('原晴雨全平', 'original', 'monthly', 1.),
    ('浅跌破位25%', 'shallow', 'monthly', .25),
    ('年线破位25%／月首', 'year', 'monthly', .25),
    ('年线破位25%／反弹', 'year', 'rebound', .25),
    ('年线破位全平／月首', 'year', 'monthly', 1.),
    ('年线破位全平／反弹', 'year', 'rebound', 1.),
    ('15%回撤预警／减25%', 'drawdown', 'rebound', .25),
    ('15%回撤预警／全平', 'drawdown', 'rebound', 1.),
    ('MA20失守且下行／减25%', 'fast', 'rebound', .25),
    ('MA20失守且下行／全平', 'fast', 'rebound', 1.),
    ('首尺破年线同步／减25%', 'first_year', 'rebound', .25),
    ('首尺破年线同步／全平', 'first_year', 'rebound', 1.),
    ('QQQ确认MA20弱势／减25%', 'confirmed_fast', 'rebound', .25),
    ('QQQ确认MA20弱势／全平', 'confirmed_fast', 'rebound', 1.),
    ('高位放量接年线防守／减25%', 'top_to_year', 'rebound', .25),
    ('高位放量接年线防守／全平', 'top_to_year', 'rebound', 1.),
)


def features(days, values):
    dates = sorted(values)
    p = [values[d] for d in dates]
    selected = set(days)
    rows = {}
    for i,d in enumerate(dates):
        if d not in selected:
            continue
        if i<251:
            raise ValueError('WEATHER_CRASH_WARMUP')
        rows[d] = dict(below200=p[i]<math.fsum(p[i-199:i+1])/200,
            dd=1-p[i]/max(p[i-251:i+1]), above20=p[i]>math.fsum(p[i-19:i+1])/20,
            below20=p[i]<math.fsum(p[i-19:i+1])/20, rising20=p[i]>p[i-20],
            falling20=p[i]<p[i-20], year_ratio=p[i]/(math.fsum(p[i-199:i+1])/200))
    if list(rows)!=days:
        raise ValueError('WEATHER_CRASH_FEATURE_CALENDAR')
    return rows


def risk_stream(days, old, features_by_sleeve, qqq, kind, release):
    old_monthly = {s:weather_policy.schedule(days,old[s],'monthly') for s in three.SYMBOLS}
    signals = {s:{} for s in three.SYMBOLS}
    audit = {s:{} for s in three.SYMBOLS}
    active = dict.fromkeys(three.SYMBOLS,False)
    top_lock = dict.fromkeys(three.SYMBOLS,False)
    clear_days = dict.fromkeys(three.SYMBOLS,0)
    bull = True
    previous = ''
    for d in days:
        month_first = previous[:7]!=d[:7]
        ratio = qqq[d]['year_ratio']
        if ratio>1.01:
            bull = True
        elif ratio<.99:
            bull = False
        first_year = any(features_by_sleeve[s][d]['below200'] for s in three.SYMBOLS)
        for s in three.SYMBOLS:
            f = features_by_sleeve[s][d]
            if f['below200']:
                top_lock[s] = False
            elif f.get('top',False):
                top_lock[s] = True
            fast = f['below20'] and f['falling20']
            flags = dict(original=False,shallow=f['below200'] and f['dd']<.15,
                year=f['below200'],drawdown=f['dd']>=.15,
                fast=fast,first_year=first_year,
                confirmed_fast=fast and qqq[d]['below20'] and qqq[d]['falling20'],
                top_to_year=top_lock[s] or f['below200'])
            trigger = flags[kind]
            if trigger:
                active[s],clear_days[s] = True,0
            elif active[s]:
                clear_days[s] = clear_days[s]+1 if f['above20'] and f['rising20'] else 0
                if (month_first if release=='monthly' else clear_days[s]>=(1 if bull else 2)):
                    active[s],clear_days[s] = False,0
            combined = active[s] or old_monthly[s][d]['active']
            signals[s][d] = combined
            audit[s][d] = dict(extra_trigger=trigger,extra_active=active[s],
                original_active=old_monthly[s][d]['active'],combined=combined,qqq_bull=bull,
                top_lock=top_lock[s])
        previous = d
    return signals,audit


def window(account, bars, left, right):
    failed = account.get('failure_date')
    if failed and failed<=right:
        return dict(status='ACCOUNT_FAILED',failure_date=failed)
    by_date = {b['date']:b for b in bars}
    prior = None
    peak = None
    peak_day = None
    worst = dict(drawdown=0.)
    intraday = dict(drawdown=0.)
    for r in account['ledger']:
        d = r['date']
        if d<left:
            prior = r
            continue
        if d>right:
            break
        if peak is None:
            peak,peak_day = (prior['nav'],prior['date']) if prior else (r['nav'],d)
            initial = peak
        cash_before = (prior['cash'] if prior else 20000.)+r['cash_interest']-r['borrow_charge']-r['distribution_charge']
        pre_open = cash_before-(prior['short_shares'] if prior else 0.)*by_date[d]['open']
        for stage,value in [('before_open',pre_open),('after_open_intraday_low',r['intraday_low_nav'])]:
            dd = 1-value/peak
            if dd>intraday['drawdown']:
                intraday = dict(drawdown=dd,peak=peak_day,trough=d,stage=stage)
        if r['nav']>peak:
            peak,peak_day = r['nav'],d
        dd = 1-r['nav']/peak
        if dd>worst['drawdown']:
            worst = dict(drawdown=dd,peak=peak_day,trough=d)
        prior = r
    return dict(status='PASS',close=worst,intraday=intraday,return_in_window=prior['nav']/initial-1)


def run():
    days,bars,ends,prices,dividends,*_,inputs = three.inputs(three.ETF,three.PANEL)
    prior_state = three.read(WARMUP)
    previous = Path(prior_state['report']).parent
    before = {s:previous/'signals'/(s+'.json') for s in three.SYMBOLS}
    prior_account = previous/'accounts/THREE.json'
    prior_current = previous/'accounts/CURRENT.json'
    for p in (*before.values(),prior_account,prior_current):
        inputs[str(p)] = prior_state['artifacts'][str(p)]
    verify_hashes(inputs)
    qpath = EARLY/'QQQ.json'
    qqq,_ = stitch('QQQ',dict(bars=prices['QQQ'],dividends=dividends['QQQ']),days,qpath,None)
    feat = {s:features(days,three.read(p)['total_return']) for s,p in before.items()}
    _,raw = three.load_inputs(three.ETF)
    daily = {'SOXX':three.prepare(raw,days)['bars']}
    for s,path in [('XSD',three.XSD),('SMH',three.SMH)]:
        frame,hashes = three.prepare_sleeve(path,s,days)
        daily[s] = frame['bars']
        inputs.update(hashes)
    for s in three.SYMBOLS:
        bars_s = daily[s]
        for i,r in enumerate(bars_s):
            f = feat[s][r['session']]
            if i<60:
                f['top'] = False
                continue
            average = math.fsum(p['volume'] for p in bars_s[i-60:i])/60
            if not average>0:
                raise ValueError('WEATHER_CRASH_VOLUME_WARMUP:'+s)
            f['top'] = (f['dd']<=.05 and r['close']<r['open'] and
                        r['volume']>average*(3.5 if s=='XSD' else 2.))
    qfeat = features(days,qqq)
    old = {s:three.read(p)['risk'] for s,p in before.items()}
    inputs.update({str(p):sha(p) for p in (qpath,three.FUNDING,three.PRIOR/'predictions.json',Path(__file__))})
    streams = {}
    for _,kind,release,_ in CASES:
        key = kind,release
        if key not in streams:
            streams[key] = risk_stream(days,old,feat,qfeat,kind,release)
            cutoff = [d for d in days if d<=CRASH_END]
            prefix,_ = risk_stream(cutoff,old,feat,qfeat,kind,release)
            assert all(prefix[s]=={d:streams[key][0][s][d] for d in cutoff} for s in three.SYMBOLS)
    folder = three.ROOT/'research'/('weather_crash_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    folder.mkdir(parents=True)
    save(folder,'protocol.json',dict(version='weather-crash-confirm-v2',inputs=inputs,candidates=CASES,covid=[COVID_START,COVID_END],
        fixed_window=[COVID_START,CRASH_END],initial_equity=20000,training=False))
    save(folder,'signal_features.json',dict(sector=feat,QQQ=qfeat))
    for (kind,release),(_,trace) in streams.items():
        save(folder,f'signals/{kind}_{release}.json',trace)
    price = three.relative_features(days,prices,ends)
    pred = three.read(three.PRIOR/'predictions.json')[three.CURRENT]['0']
    rate = float(three.read(three.FUNDING)['symbols']['SOXSUSDT']['annual_short_cost_rate'])
    costs = {'main':(rate,.001),'stress':(2*rate,.003)}
    all_results = {}
    for neutral in (True,False):
        dv = dividends['SOXS'] if neutral else {}
        for mode,(fund,slip) in costs.items():
            scenario = ('neutralized' if neutral else 'raw')+'_'+mode
            is_main = neutral and mode=='main'
            current,_ = three.baseline_replay('CURRENT_ML',bars,ends,price,dv,pred,(fund*365.25/365,slip))
            if is_main:
                assert export_account(current,neutral,fund)==three.read(prior_current)
            cases = {'CURRENT':current}
            for i,(name,kind,release,cut) in enumerate(CASES):
                risk,trace = streams[kind,release]
                sleeves = {}
                for s in three.SYMBOLS:
                    a,e,_ = weather_policy.replay(bars,ends,price,dv,pred,risk[s],fund,slip,cut,'daily')
                    sleeves[s] = three.sleeve_account(a)
                    if is_main:
                        save(folder,f'sleeves/{i:02}_{s}.json',dict(
                            account=export_account(sleeves[s],neutral,fund),events=e))
                combined = three.combine(sleeves)
                cases[name] = combined
                if is_main and i==0:
                    assert export_account(combined,neutral,fund)==three.read(prior_account)
                if is_main:
                    save(folder,f'accounts/{i:02}.json',export_account(combined,neutral,fund))
            summary = {}
            for name,a in cases.items():
                m = three.summarize(a,ends,'2021-01-05')
                m['covid'] = window(a,bars,COVID_START,COVID_END)
                m['first_crash'] = window(a,bars,COVID_START,CRASH_END)
                summary[name] = m
            all_results[scenario] = summary
            print(scenario+' complete',flush=True)
    verify_hashes(inputs)
    save(folder,'results.json',dict(scenarios=all_results,signal_prefix_checks=len(streams),
        main_original_account_parity=True,main_current_account_parity=True))
    lines = ['# 晴雨三尺防守 SOXS 急跌','',
        '采用原十年交易期和补齐早期历史后的晴雨信号。2020 年观察窗为 2 月 19 日至 4 月 30 日。',
        '原晴雨信号按月首解除，新增层按月首或 MA20 反弹解除。所有调仓在下一开盘，减仓比例按当时实际股数，三个仓位独立记账。',
        '全平方案对原晴雨与新触发均全平，以原晴雨全平作对照。主成本为 4.8783508% 年化名义资金费及 10bp 滑点，另含原手续费与恢复成本。',
        '', '|方案|疫情收盘回撤|疫情不利价回撤|十年年化|十年回撤|Calmar|',
        '|---|---:|---:|---:|---:|---:|']
    for name,x in all_results['neutralized_main'].items():
        cov = x['covid']
        values = [f'{cov[k]["drawdown"]:.2%}' for k in ('close','intraday')] if cov['status']=='PASS' else ['失败']*2
        lines.append('|'+ '|'.join([name,*values,*cells(x['full'])])+'|')
    lines += ['', '不利价回撤包括次开盘成交前的原空仓权益及成交后的日内最高价估值，均相对当时已知的收盘净值高点。',
        '逐年成绩、固定 02-19 至 03-12 子段及四个成本/公司行动配对场景见 results.json。真实合约保证金及成交容量仍待验证。']
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))
    print('COMPLETE '+str(folder),flush=True)


if __name__=='__main__':
    run()
