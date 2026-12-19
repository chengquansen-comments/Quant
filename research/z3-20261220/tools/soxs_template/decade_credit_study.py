"""Fixed ten-year replay of unchanged source budgets with separately audited archive credit."""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path

from tools.data_center.storage import UTC,atomic_write,canonical
from .alpha_account import simulate
from .alpha_controls import controller as price_controller
from .decade_study import (START,END,DELAYS,audit_inputs,relative_features,adapter_parity,
    macro_coverage,period_metrics,source_hashes as decade_source_hashes,replay as control_replay)
from .macro_source_budget import controller
from .macro_source_budget_study import configurations
from .macro_release import driver_signals
from .macro_study import ROOT,measure,assert_prefix
from .strict_search import COSTS,MAIN

MODE='PUBLIC_ARCHIVE_PLUS_OFFICIAL_RELEASE_LAG_PROXY_NOT_PIT'


def replay(config,bars,ends,price,signals,dividends,cost,margin=None):
    if 'credit_cut' not in config:
        return control_replay(config,bars,ends,price,{},signals,dividends,cost,margin=margin)
    foundation=price_controller(dict(foundation='relative70'),price,{},ends)
    overlay=controller(config,signals,price,ends)
    def apply(day,p,q,nav,pending,state):
        return overlay(day,p,q,nav,foundation(day,p,q,nav,pending,state),state)
    account=simulate(bars,ends,parameters={'base_target':.7},shock_trigger=.15,shock_cut=.1,
        trade_start=START,borrow=cost[0],extra_slippage=cost[1],dividends=dividends,
        risk_control=apply,margin=margin)
    return account,overlay.events


def verify_hashes(hashes):
    for name,expected in hashes.items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=expected:
            raise ValueError('DECADE_CREDIT_FROZEN_SOURCE_CHANGED:'+Path(name).name)


def source_hashes():
    paths=[Path(__file__),Path(__file__).with_name('decade_credit_inputs.py'),
           Path(__file__).with_name('macro_source_budget.py'),Path(__file__).with_name('macro_source_budget_study.py')]
    return {**decade_source_hashes(),**{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}


def cells(metrics,annual=False):
    key='total_return' if annual else 'cagr'
    return ([f"{metrics[key]:.2%}",f"{metrics['max_drawdown']:.2%}",
             f"{metrics['calmar']:.3f}" if metrics.get('calmar') is not None else '—']
            if key in metrics else ['N/A']*3)


def report(result):
    lines=['# SOXS十年信用归档研究比较','',
        '**公开历史归档＋当前官方数据＋发布时间滞后代理；不是直接可得的官方十年信用输入，不是历史PIT或独立样本外。**',
        f'证据身份：{MODE}。',
        f'同窗{START}至{END}完整十周年，20,000美元初始权益、净值复利、分配款负债；原六成本与0/1/3/5交易日发布延迟固定。',
        '直接复用上一轮7个预算及原控制器，不改入险、fast解除、zero重新武装、两半恢复和价格门禁；不优化、无90%筛选或晋升。',
        '信用仅在官方首个观测日之前补入归档，官方区间的空值不由归档回填；原官方only十年报告及原信用N/A结论保持。',
        'Wayback原FRED快照与两个不同维护者的固定归档交叉核对；重叠一致不等于当年逐日可见、不可消除历史修订偏差。','',
        '|固定路径|额外延迟|主成本年化|最大收盘回撤|Calmar|六成本状态|','|---|---:|---:|---:|---:|---|']
    for row in result['full']:
        for lag,value in row['delays'].items():
            runs=value.get('runs',[]);main=runs[MAIN] if runs else {}
            state=', '.join(r['account_status'] for r in runs) if runs else value['status']
            lines.append('|'+ '|'.join([row['config']['id'],lag,*cells(main.get('metrics',{})),state])+'|')
    lines+=['','## 主成本、原发布模型逐年实际账户收益','',
        '每年承接此前实际NAV和持仓，包含原风控、费用、借券和分配款反馈，不重置资金。2016/2026为窗口内部分年份。',
        '|固定路径|年份|实际收益|年内最大收盘回撤|Calmar|状态|','|---|---:|---:|---:|---:|---|']
    for row in result['full']:
        runs=row['delays']['0'].get('runs',[])
        for year in range(2016,2027):
            metric=runs[MAIN]['annual'][str(year)] if runs else {}
            lines.append('|'+ '|'.join([row['config']['id'],str(year),*cells(metric,True),metric.get('status','N/A')])+'|')
    lines+=['','## 2020与2022跨延迟比较','',
        '|固定路径|延迟|年份|实际收益|年内最大收盘回撤|Calmar|','|---|---:|---:|---:|---:|---:|']
    for row in result['full']:
        for lag,value in row['delays'].items():
            runs=value.get('runs',[])
            for year in ('2020','2022'):
                metric=runs[MAIN]['annual'][year] if runs else {}
                lines.append('|'+ '|'.join([row['config']['id'],lag,year,*cells(metric,True)])+'|')
    lines+=['','所有七候选、六成本、四延迟和逐年明细见results.json；主成本账户、事件与末日pending保留在accounts/。',
        '破产账户立即停止，不继续计算正常全期年化；仅已完整结束的此前年度可报告实际收益。',
        '信用来源及交叉验证见credit_archive_audit.json，ETF全量单位差异及现金事件去重见input_audit.json。',
        'SOXX仅诊断且未参与本轮信号；SOXS/QQQ/SPY核心单位门禁、旧适配器整账户parity及2020/2022前缀检查保留。',
        '当前快照固定截至2026-10-14，不称当前行情；真实借券、召回、保证金及发布修订时点仍未通过。',
        '不修改旧源码、旧报告、日报、checkpoint、凭据或生产策略，不连接私有账户、不下单、不晋升。']
    return '\n'.join(lines)+'\n'


def run(path,archives):
    from .decade_inputs import load_inputs
    from .decade_credit_inputs import load_credit
    path=Path(path).resolve();archives=Path(archives).resolve()
    manifest,inputs=load_inputs(path);credit,archive_audit=load_credit(path,archives)
    if archive_audit.get('mode')!=MODE:raise ValueError('INVALID_DECADE_CREDIT_MODE')
    hashes=source_hashes();frozen_inputs=archive_audit['frozen_input_hashes'];verify_hashes({**hashes,**frozen_inputs})
    input_sha=hashlib.sha256(path.read_bytes()).hexdigest();credit_sha=hashlib.sha256(canonical(credit)).hexdigest()
    folder=ROOT/'research'/('decade_credit_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    protocol=dict(start=START,end=END,mode=MODE,initial_equity=20000.,grid=configurations(),costs=COSTS,
        main_cost=COSTS[MAIN],delays=DELAYS,input_manifest=str(path),input_sha256=input_sha,input_identity=manifest,
        archive_folder=str(archives),credit_series_sha256=credit_sha,credit_rows=len(credit['rows']),
        source_hashes=hashes,frozen_archive_input_hashes=frozen_inputs,
        selection='None; all seven original budgets and three controls; no optimization or 90% filter',
        official_only_previous_results_unchanged=True,historical_pit=False,orders_enabled=False)
    atomic_write(folder/'protocol.json',canonical(protocol));atomic_write(folder/'credit_archive_audit.json',canonical(archive_audit))
    parity=adapter_parity();days,bars,ends,prices,dividends,audit=audit_inputs(inputs)
    price=relative_features(days,prices,ends);series={**inputs['macro'],'BAMLH0A0HYM2':credit}
    streams={lag:driver_signals(days,series,lag) for lag in DELAYS}
    coverage={str(lag):macro_coverage(days,streams[lag],'both') for lag in DELAYS};prefixes={}
    for boundary in ('2020-12-31','2022-12-31'):
        dd=[d for d in days if d<=boundary];pp={s:[r for r in rows if r['session']<=boundary] for s,rows in prices.items()}
        ps=relative_features(dd,pp,ends);ss={s:{**v,'rows':[r for r in v['rows'] if r['date']<=boundary]} for s,v in series.items()}
        for lag in DELAYS:
            ds=driver_signals(dd,ss,lag)
            if ps!={d:price[d] for d in ps} or ds!={d:streams[lag][d] for d in dd}:
                raise ValueError('DECADE_CREDIT_SIGNAL_PREFIX_CHANGED')
            prefixes[(boundary,lag)]=(ps,ds)
    full=[];cache={};solvent_prefix=failed_prefix=0
    for config in configurations():
        delays={}
        for lag in DELAYS:
            cov=coverage[str(lag)] if 'credit_cut' in config else None
            if cov and cov['known_days']!=cov['days']:
                delays[str(lag)]=dict(status='N/A_UNKNOWN_REQUIRED_MACRO',coverage=cov,runs=[]);continue
            runs=[]
            for index,cost in enumerate(COSTS):
                key=(config['id'],cost)
                if 'credit_cut' not in config and key in cache:measured,account,events=cache[key]
                else:
                    account,events=replay(config,bars,ends,price,streams[lag],dividends['SOXS'],cost)
                    measured=measure(account,ends,START,events)
                    measured['annual']={str(y):period_metrics(account,ends,max(START,f'{y}-01-01'),min(END,f'{y}-12-31')) for y in range(2016,2027)}
                    if 'credit_cut' not in config:cache[key]=(measured,account,events)
                runs.append(measured)
                if index==MAIN:
                    if lag==0 or 'credit_cut' in config:
                        atomic_write(folder/'accounts'/(config['id']+'_'+str(lag)+'.json'),canonical(account))
                        atomic_write(folder/'accounts'/(config['id']+'_'+str(lag)+'_events.json'),canonical(events))
                    for boundary in ('2020-12-31','2022-12-31'):
                        ps,ds=prefixes[(boundary,lag)]
                        prefix,pe=replay(config,[b for b in bars if b['date']<=boundary],ends,ps,ds,dividends['SOXS'],cost)
                        if account['status']=='PASS_PRICE_PROXY':assert_prefix(account,events,prefix,pe,boundary);solvent_prefix+=1
                        else:
                            if prefix['ledger']!=[r for r in account['ledger'] if r['date']<=boundary] or pe!=[e for e in events if e['date']<=boundary]:
                                raise ValueError('DECADE_CREDIT_FAILED_PREFIX_CHANGED')
                            failed_prefix+=1
            delays[str(lag)]=dict(status='EVALUATED',coverage=cov,runs=runs)
            print(json.dumps(dict(strategy=config['id'],delay=lag,status='EVALUATED')),flush=True)
        full.append(dict(config=config,delays=delays))
    verify_hashes({**hashes,**frozen_inputs});load_inputs(path)
    again,_=load_credit(path,archives)
    if (hashlib.sha256(path.read_bytes()).hexdigest()!=input_sha
        or hashlib.sha256(canonical(again)).hexdigest()!=credit_sha):raise ValueError('DECADE_CREDIT_INPUT_CHANGED_DURING_RUN')
    verification=dict(adapter_parity=parity,signal_prefix=True,solvent_ledger_pending_event_prefix=solvent_prefix,
        failed_ledger_event_prefix=failed_prefix,source_and_archive_hashes_unchanged=True,orders_enabled=False)
    result=dict(start=START,end=END,mode=MODE,full=full,coverage=coverage,input_audit=audit,
        credit_archive_audit=archive_audit,verification=verification,historical_pit=False,orders_enabled=False)
    atomic_write(folder/'input_audit.json',canonical(audit));atomic_write(folder/'coverage.json',canonical(coverage))
    atomic_write(folder/'verification.json',canonical(verification));atomic_write(folder/'results.json',canonical(result))
    atomic_write(folder/'report.md',report(result).encode('utf-8'))
    print(json.dumps(dict(report=str(folder/'report.md'),verification=verification)),flush=True)
    return folder


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs',type=Path,required=True);parser.add_argument('--archives',type=Path,required=True)
    args=parser.parse_args();run(args.inputs,args.archives)
