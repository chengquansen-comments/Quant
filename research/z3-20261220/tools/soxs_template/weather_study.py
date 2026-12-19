"""Fixed weather-inspired ablations against the unchanged strong SOXS reference."""
import datetime as dt
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from .breadth_study import inputs, ETF, PANEL
from .decade_inputs import load_inputs
from .decade_study import START, END, DELAYS, relative_features, period_metrics
from .decade_credit_study import verify_hashes
from .macro_study import ROOT
from .tail_state_study import read, CURRENT, PRIOR, digest
from .outer_research_study import save, sha
from .strong_baseline import replay as baseline_replay, cashflow, risk_points
from .soxx_duration_study import FUNDING, metrics
from .soxx_duration_policy import total_return, export_account
from .soxx_pullback_inputs import prepare
from . import weather_signals, weather_policy

ARTICLE = Path('H:/文档/如果 2000 年就有 SOXL，1 万美元只剩 $1.06：专防这种崩盘的半导体三倍规则——半导体晴雨.md')
STATE = ROOT/'research_states/weather_v1.json'
SOURCE_NAMES = ('weather_signals', 'weather_policy', 'weather_study', 'test_weather_signals', 'test_weather_policy')
RULES = (('relative126', 'daily'), ('relative126', 'monthly'), ('trend200', 'daily'),
         ('bubble504', 'daily'), ('bubble_trend', 'daily'), ('sahm_trend', 'daily'),
         ('price_combined', 'monthly'), ('macro_combined', 'monthly'), ('deep_repair_combined', 'monthly'))
LABELS = dict(relative126='半年相对弱势', trend200='SOXX跌破年线', bubble504='泡沫即防守',
              bubble_trend='泡沫且破年线', sahm_trend='Sahm代理且破年线',
              price_combined='相对弱势或泡沫破年线', macro_combined='价格组合加Sahm代理',
              deep_repair_combined='价格组合加深坑反弹解除')


def configurations():
    return [dict(id=f'{source}_{release}_cut{int(cut*100)}', source=source, release=release, cut=cut)
            for source, release in RULES for cut in (.25, 1.)]


def cells(m):
    if m.get('cagr') is None:
        return ['不可用', '不可用', '不可用']
    return [f"{m['cagr']:.2%}", f"{-m['max_drawdown']:.2%}", f"{m['calmar']:.3f}" if m.get('calmar') is not None else '—']


def markdown(result):
    lines = ['# 半导体晴雨启发的SOXS空头研究', '',
        '这是单SOXX尺的独立迁移研究，不是原文SOXL三尺复刻。行情截至2026-10-14，尚未接入今日报价。',
        '20,000美元初始权益、复利；完成收盘判断，下一开盘成交。旧策略和暂停日报保留，不交易、不晋升。',
        '主成本：年化名义资金费代理4.8783508%、单边额外滑点10bp、费用3.6bp、原恢复另25bp。无ETF借券或额外融资费；主表对ETF分配款中性化。',
        '另列双倍资金费/30bp、公司行动不调整、宏观0/1/3/5交易日延迟配对；均不是Binance十年实盘或保证金可执行性认证。', '',
        '## 文档提取与迁移边界', '',
        '- 126日相对弱势；月首恢复是解除新增限制，原策略仍在完整周判断补空/恢复。',
        '- 泡沫100%/100个百分点/50%门槛固定；首次触发504日不重置，提前解禁未定义，故未推测。泡沫且破年线单独消融。',
        '- Sahm当前版本代理采用连续15个月失业率与保守可见时间；不是实时Sahm。2025-10缺失使后续相关窗口未知，未知禁止新增，不能将此门禁收益当alpha。',
        '- 52周跌30%再加两日站上MA20及正5日收益，仅作为新的解除许可实验，不冒称原文抄底法。',
        '- XSD缺完整raw/公司行动准入；SMH虽能通过精度验收，本轮没有构造三份独立账户。2000/2008未验证。', '',
        '来源：[用户文档]('+str(ARTICLE).replace('\\','/')+')；[Sahm定义](https://fred.stlouisfed.org/series/SAHMREALTIME)；'
        '[Bubbles for Fama](https://www.hbs.edu/ris/Publication%20Files/Bubbles%20for%20Fama_e680848b-4f23-478a-b6cd-e5564e6a431b.pdf)；'
        '[Direxion每日杠杆说明](https://www.direxion.com/product/daily-semiconductor-bull-bear-3x-etfs)。论文的过热条件不直接保证随后平均负收益，长SOXL不等于短SOXS。', '',
        '## 同窗主成本比较', '', '|规则|解除|回补|十年年化|最大收盘回撤|Calmar|入险次数|额外回补成交|',
        '|---|---|---:|---:|---:|---:|---:|---:|']
    for name in ('CURRENT', 'RELATIVE70', 'PURE625', 'SYMM50'):
        x = result['cases'][name]['neutralized']['0']['main']
        lines.append('|'+ '|'.join([name, '原规则', '—', *cells(x['full']), '—', '—'])+'|')
    for cfg in result['configurations']:
        x = result['cases'][cfg['id']]['neutralized']['0']['main']
        lines.append('|'+ '|'.join([LABELS[cfg['source']], '每日' if cfg['release']=='daily' else '月首',
            f"{cfg['cut']:.0%}", *cells(x['full']), str(x['weather_entries']), str(x['weather_cover_fills'])])+'|')
    lines += ['', '泡沫首次完整预热日：'+result['bubble_ready_start']+'。此前未判断泡沫，不能声称十年全程验证泡沫规则。',
        '', '## 共同预热后窗口', '', '|路径|年化|最大收盘回撤|Calmar|', '|---|---:|---:|---:|']
    for name in ('CURRENT', 'RELATIVE70', *[c['id'] for c in result['configurations']]):
        x = result['cases'][name]['neutralized']['0']['main']
        lines.append('|'+ '|'.join([name, *cells(x['common_window'])])+'|')
    lines += ['', '## 全部配对场景', '', '|路径|存活/场景数|年化不低且回撤更浅且Calmar更高|最差年化差(百分点)|', '|---|---:|---:|---:|']
    for cfg in result['configurations']:
        x = result['comparisons'][cfg['id']]
        lines.append(f"|{cfg['id']}|{x['survived']}/{x['scenarios']}|{x['joint_improvements']}|{100*x['worst_cagr_delta']:.2f}|" if x['worst_cagr_delta'] is not None else f"|{cfg['id']}|{x['survived']}/{x['scenarios']}|{x['joint_improvements']}|不可用|")
    lines += ['', '## 逐年收益（主成本；2016/2026为部分年）', '',
        '|路径|'+'|'.join(str(y) for y in range(2016,2027))+'|', '|---|'+'---:|'*11]
    for name in ('CURRENT', 'RELATIVE70', 'PURE625', *[c['id'] for c in result['configurations']]):
        annual = result['cases'][name]['neutralized']['0']['main']['annual']
        lines.append('|'+name+'|'+'|'.join(f"{annual[str(y)]['total_return']:.1%}" if annual[str(y)].get('total_return') is not None else '失败/不可用' for y in range(2016,2027))+'|')
    lines += ['', '详细信号及缺失日期见signals，逐日权益/成交见accounts与events；主场景库存轨迹见traces。',
        '未独立验证严格PIT、真实合约基差/公司行动/保证金、成交容量及2000/2008；窗口已反复研究，结果只是探索证据。']
    return '\n'.join(lines)+'\n'


def run():
    sources = {str(Path(__file__).with_name(n+'.py')):sha(Path(__file__).with_name(n+'.py')) for n in SOURCE_NAMES}
    protected = {str(p):sha(p) for p in Path(__file__).parent.glob('*.py') if str(p) not in sources}
    for directory in ('research_states', 'benchmark_audits', 'outer_research'):
        protected.update({str(p):sha(p) for p in (ROOT/directory).glob('*.json') if p!=STATE})
    days, bars, ends, prices, dividends, core_audit, series, frozen = inputs(ETF, PANEL)
    _, raw = load_inputs(ETF)
    soxx = prepare(raw, days)
    tr = {s:total_return(days, prices[s], dividends[s]) for s in ('QQQ', 'SPY')}
    for path in (FUNDING, ARTICLE, PRIOR/'predictions.json'):
        frozen[str(path)] = sha(path)
    rate = float(read(FUNDING)['symbols']['SOXSUSDT']['annual_short_cost_rate'])
    costs = dict(main=(rate,.001), stress=(rate*2,.003))
    identity = dict(version='weather-v1', source_hashes=sources, inputs=frozen, configurations=configurations(),
        start=START, end=END, delays=DELAYS, costs=costs, company_action=['neutralized','raw_price'])
    pid = digest(identity)
    if STATE.exists():
        previous = read(STATE)
        if previous['protocol_id']!=pid:
            raise ValueError('WEATHER_PROTOCOL_CHANGED_REQUIRES_NEW_VERSION')
        verify_hashes(previous['artifacts'])
        protocol=read(Path(previous['report']).parent/'protocol.json')
        verify_hashes({**protocol['protected_hashes'],**protocol['source_hashes'],**protocol['inputs']})
        print('ALREADY_COMPLETED '+previous['report'], flush=True)
        return Path(previous['report']).parent
    folder = ROOT/'research'/('weather_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    folder.mkdir(parents=True)
    save(folder,'protocol.json',dict(**identity, protocol_id=pid, protected_hashes=protected,
        core_input_audit=core_audit, soxx_input_audit=soxx['audit'], automation='PAUSED', orders_enabled=False))
    for path in sources:
        atomic_write(folder/'source_snapshot'/Path(path).name,Path(path).read_bytes())
    atomic_write(folder/'source_snapshot'/'article.md', ARTICLE.read_bytes())
    print('protocol_saved '+str(folder), flush=True)
    signals = {lag:weather_signals.build(days, soxx['total_return'], tr['QQQ'], tr['SPY'], series['UNRATE']['rows'],lag) for lag in DELAYS}
    first = next(d for d in days if signals[0]['rows'][d]['bubble_ready'])
    prefix_count = 0
    for lag, bundle in signals.items():
        save(folder,f'signals/lag{lag}.json',bundle)
        for boundary in ('2022-12-30','2025-12-31'):
            ds = [d for d in days if d<=boundary]
            values=[{d:x[d] for d in ds} for x in (soxx['total_return'],tr['QQQ'],tr['SPY'])]
            sub = weather_signals.build(ds,*values,series['UNRATE']['rows'],lag)
            assert sub['rows']=={d:r for d,r in bundle['rows'].items() if d<=boundary}
            assert all(sub['risks'][n]=={d:r for d,r in v.items() if d<=boundary} for n,v in bundle['risks'].items())
            prefix_count += 1
    price = relative_features(days,prices,ends)
    forecasts = read(PRIOR/'predictions.json')[CURRENT]
    configs = configurations()
    cases = {}; parities = prefixes = count = inventory_checks = funding_rows = 0
    for cfg in [dict(id=n) for n in ('CURRENT','RELATIVE70','PURE625','SYMM50')]+configs:
        name = cfg['id']; cases[name] = {}
        for adjustment in ('neutralized','raw_price'):
            dv = dividends['SOXS'] if adjustment=='neutralized' else {}
            cases[name][adjustment] = {}
            for lag in (DELAYS if name=='CURRENT' or 'source' in cfg else (0,)):
                cases[name][adjustment][str(lag)] = {}
                for cost_name, (fund, slip) in costs.items():
                    risk = signals[lag]['risks'][cfg['source']] if 'source' in cfg else {d:False for d in days}
                    if name in ('RELATIVE70','PURE625','SYMM50'):
                        account, events = baseline_replay(name,bars,ends,price,dv,forecasts[str(lag)],(fund*365.25/365,slip))
                        trace = {}
                    else:
                        args = (bars,ends,price,dv,forecasts[str(lag)],risk,fund,slip)
                        account,events,trace = weather_policy.replay(*args,cut=cfg.get('cut',0.),release=cfg.get('release','daily'))
                    count += 1
                    summary = metrics(account,ends)
                    common = period_metrics(account,ends,first,END)
                    if 'borrow_charges' in common:common['funding_proxy_charges']=common.pop('borrow_charges')
                    summary.update(common_window=common,weather_entries=sum(e['event']=='WEATHER_ENTER' for e in events),
                        weather_cover_fills=sum(e['event']=='WEATHER_COVER_FILLED' for e in events),
                        raw_unknown_days=sum(risk[d] is None for d in days if d>=START))
                    if account['status']=='PASS_PRICE_PROXY':
                        flow = cashflow(account,bars)
                        flow['dollar_contributions']['funding_proxy']=flow['dollar_contributions'].pop('borrow')
                        flow['dollar_contributions']['company_action_neutralization']=flow['dollar_contributions'].pop('distribution')
                        summary['cashflow']=flow
                    for before,after in zip(account['ledger'],account['ledger'][1:]):
                        gap=(dt.date.fromisoformat(after['date'])-dt.date.fromisoformat(before['date'])).days
                        expected=before['short_shares']*before['close']*fund*gap/365
                        assert abs(expected-after['borrow_charge'])<=max(1e-7,abs(expected)*1e-12)
                        funding_rows+=1
                    if trace:
                        for row in trace.values():
                            assert row['remaining']>=-1e-8
                            assert row['risk']['new_allowed'] or not row['submitted'] or row['submitted']['quantity']<=0
                        inventory_checks+=1
                    if name=='CURRENT':
                        original,ee=baseline_replay('CURRENT_ML',bars,ends,price,dv,forecasts[str(lag)],(fund*365.25/365,slip))
                        assert account==original and events==ee
                        parities+=1
                    stem=f'{name}_{adjustment}_lag{lag}_{cost_name}'
                    save(folder,'accounts/'+stem+'.json',export_account(account,adjustment=='neutralized',fund))
                    save(folder,'events/'+stem+'.json',events)
                    summary['account_path']=str(folder/'accounts'/(stem+'.json'))
                    if lag==0 and adjustment=='neutralized' and cost_name=='main':
                        summary['risk_audit']=risk_points(account,bars)
                        if trace:save(folder,'traces/'+stem+'.json',trace)
                        if 'source' in cfg:
                            boundary='2022-12-30';bs=[b for b in bars if b['date']<=boundary]
                            aa,ee,tt=weather_policy.replay(bs,ends,price,dv,forecasts[str(lag)],risk,fund,slip,cfg['cut'],cfg['release'])
                            assert aa['ledger']==[r for r in account['ledger'] if r['date']<=boundary]
                            assert ee==[e for e in events if e['date']<=boundary]
                            assert tt=={d:r for d,r in trace.items() if d<=boundary}
                            if aa['status']=='PASS_PRICE_PROXY':assert aa['pending']==tt[aa['ledger'][-1]['date']]['submitted']
                            prefixes+=1
                    cases[name][adjustment][str(lag)][cost_name]=summary
        print('weather_complete '+name,flush=True)
    comparisons={}
    for cfg in configs:
        deltas=[];joint=survived=n=0
        for adjustment in ('neutralized','raw_price'):
            for lag in DELAYS:
                for cost in costs:
                    x=cases[cfg['id']][adjustment][str(lag)][cost];b=cases['CURRENT'][adjustment][str(lag)][cost]
                    n+=1;survived+=x['status']=='PASS_PRICE_PROXY'
                    a,c=x['full'],b['full']
                    if a.get('cagr') is not None and c.get('cagr') is not None:
                        deltas.append(a['cagr']-c['cagr'])
                        joint+=a['cagr']>=c['cagr']-1e-10 and a['max_drawdown']>c['max_drawdown']+1e-10 and a['calmar']>c['calmar']
        comparisons[cfg['id']]=dict(scenarios=n,survived=survived,joint_improvements=joint,worst_cagr_delta=min(deltas) if deltas else None)
    result=dict(configurations=configs,cases=cases,comparisons=comparisons,bubble_ready_start=first,
        signal_audits={str(k):v['audit'] for k,v in signals.items()},replays=count,no_automatic_promotion=True)
    verify_hashes({**protected,**sources,**frozen})
    save(folder,'results.json',result)
    save(folder,'verification.json',dict(financial_replays=count,signal_prefix_checks=prefix_count,
        policy_account_event_pending_prefix_checks=prefixes,current_full_account_parities=parities,
        inventory_paths_checked=inventory_checks,funding_daily_rows_checked=funding_rows,
        source_inputs_old_states_hashes_unchanged=True))
    atomic_write(folder/'report.md',markdown(result).encode('utf-8'))
    artifacts={str(p):sha(p) for p in folder.rglob('*') if p.is_file()}
    atomic_write(STATE,canonical(dict(protocol_id=pid,report=str(folder/'report.md'),artifacts=artifacts)))
    print('COMPLETE '+str(folder),flush=True)
    return folder


if __name__=='__main__':
    run()
