"""Standalone reader and daily-ledger cross-check for AW-RR-HISTORY-2008."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from tools.market.all_weather_awrr_history2008 import OUT, START, FIRST_SIGNAL
from tools.market.all_weather_stage1r import js,sha


def paired(a,b,duration):
    n=len(a)
    lengths=np.minimum(63,n-np.arange(0,n,63))
    origin=np.random.default_rng(2008).integers(n,size=(10000,len(lengths)))
    def draw(nav):
        increments=np.diff(np.log(np.r_[100000.,nav]))
        sums=np.r_[0.,np.cumsum(np.tile(increments,2))]
        return np.expm1((sums[origin+lengths]-sums[origin]).sum(axis=1)/duration)
    diff=draw(a)-draw(b)
    return dict(block=63,replications=10000,seed=2008,lower=float(np.quantile(diff,.025)),
                upper=float(np.quantile(diff,.975)),positive_fraction=float(np.mean(diff>0.)))


def verify():
    frame=pd.read_csv(OUT/'comparison.csv')
    rows=frame.set_index(['route','bps','mode'])
    activation=pd.read_csv(OUT/'activation.csv').set_index('route')
    assert len(frame)==124 and rows.index.is_unique
    daily={}
    dates=None
    errors=[]
    for key in activation.index:
        f=pd.read_csv(OUT/'daily'/(key+'.csv.gz'),float_precision='round_trip')
        o=pd.read_csv(OUT/'orders'/(key+'.csv.gz'),float_precision='round_trip')
        assert len(f)==4654*4
        for (fee,mode),p in f.groupby(['bps','mode']):
            if dates is None:dates=p.date.tolist()
            assert dates==p.date.tolist() and dates[0]==START and dates[-1]=='2026-11-30'
            assert dates==sorted(set(dates))
            span=((pd.Timestamp(dates[-1])-pd.Timestamp(dates[0])).days+1)/365.2425
            nav=np.r_[100000.,p.nav.to_numpy()]
            pnl=nav[1:]/nav[:-1]-1.
            reference=rows.loc[key,fee,mode]
            check=[abs((nav[-1]/nav[0])**(1./span)-1-reference.cagr),
                   abs((1.-nav/np.maximum.accumulate(nav)).max()-reference.max_drawdown),
                   abs(-np.sort(pnl)[:int(np.ceil(.05*len(pnl)))].mean()-reference.daily_es95)]
            assert max(check)<1e-11
            errors.extend(check)
            trades=o[(o.bps==fee)&(o['mode']==mode)]
            assert trades.signal_date.iloc[0]==FIRST_SIGNAL and trades.execution_date.is_unique
            assert trades.execution_date.iloc[0]==dates[0 if mode=='regular' else 1]
            assert abs(trades.fee.sum()-p.cost.sum())<1e-7
            assert abs(trades.notional.sum()*fee/10000.-p.cost.sum())<1e-7
            assert p.cash.min()>=0 and (p.filter(regex='^w_').sum(axis=1)-1.).abs().max()<1e-10
            if mode=='regular':daily[key,int(fee)]=nav[1:]
    interval=paired(daily['NO-TLT',10],daily['B',10],span)
    assert (frame.first==START).all() and (frame.days==4654).all()
    js(OUT/'recheck.json',dict(paths=len(frame),distinct_routes=len(activation),sessions=len(dates),
        max_absolute_metric_error=max(errors),same_initial_capital=100000,first_signal=FIRST_SIGNAL,
        first_open=START,unlevered=True,NO_TLT_minus_B_exploratory_CAGR_interval=interval,
        terminal_routes_regular_10=frame.query('bps==10 and mode=="regular" and terminal').route.tolist()))
    return frame,dates,daily


LABELS={'A0':'正式基线','B':'S95-RB40 母本','SPY':'SPY 买入持有','HALF-SPY':'半数股票资金转 SPY',
        'FACTOR':'五因子等权','ROT':'五因子轮动','NO-TLT':'移除长期美债','NO-IEF':'移除中期美债',
        'NO-GLD':'移除黄金','NO-DBC':'移除商品','CASH':'20% 现金','CARRY':'20% 信用债','RATES':'20% 中长期美债',
        'TREND':'跨资产趋势','HOLD':'恒持六资产','FIX':'固定多策略','RISK':'动态风险预算','NO-CARRY':'移除信用子组合',
        'NO-TREND':'移除趋势子组合','NO-FACTOR':'移除风格子组合','MF':'管理期货诊断',
        'P-STYLE':'风格与行业','P-EQUAL':'行业等权','P-CREDIT':'宽度与信用','P-GLOBAL':'全球配置',
        'P-BLEND':'全球配置加趋势','P-JOINT':'原联合方案','P-NO-STYLE':'原联合移除风格',
        'P-NO-CREDIT':'原联合移除信用','P-NO-TREND':'原联合移除趋势','P-NO-GLOBAL':'原联合移除海外'}


def report():
    frame,dates,daily=verify()
    assert set(frame.route)==set(LABELS)
    payload={'dates':dates,'names':LABELS,'values':{},'annual':{}}
    annual=pd.read_csv(OUT/'annual.csv')
    for fee in (10,20):
        data=frame[(frame.bps==fee)&(frame['mode']=='regular')].sort_values('cagr',ascending=False)
        payload['values'][fee]={}
        for v in data.itertuples():
            payload['values'][fee][v.route]=dict(cagr=v.cagr,dd=v.max_drawdown,es=v.daily_es95,
                 vol=v.volatility,sharpe=v.sharpe,calmar=v.calmar,stock=v.stock,bill=v.cash,
                 start=v.strategy_from,nav=np.round(daily[v.route,fee]/100000.,7).tolist())
        payload['annual'][fee]=annual[annual.bps==fee].pivot(index='year',columns='route',values='return_total').to_dict('index')
    template=(OUT/'viewer.html.in').read_text('utf8')
    (OUT/'index.html').write_text(template.replace('/*PAYLOAD*/',json.dumps(payload,ensure_ascii=False,separators=(',',':'),allow_nan=False)),encoding='utf8')
    q=frame.query('bps==10 and mode=="regular"').set_index('route')
    altq=frame.query('bps==20 and mode=="regular"').set_index('route')
    r=q.loc['NO-TLT']
    b=q.loc['B']
    interval=json.loads((OUT/'recheck.json').read_text())['NO_TLT_minus_B_exploratory_CAGR_interval']
    history=annual[annual.bps==10].pivot(index='year',columns='route',values='return_total')
    lead=history['NO-TLT']
    parent=history.B
    ex=np.expm1((np.log1p(lead)-np.log1p(parent)).drop(2022).sum())
    rows=['# 全天候研究 · 2008 年 6 月起账','',
          '31 条账户路径从 2008-06-02 同日建仓，期末为 2026-11-30，共 4,654 个美股交易日。'
          '2008-05-30 收盘形成首笔目标。此前数据用于预热，所有账户初始权益均为 100,000 美元。'
          '2008 年收益从 6 月 2 日起算。全部历史已见，2026 年收益只覆盖截至 11 月底的交易日。','',
          '[下载离线交互报告](index.html) · [全部指标](comparison.csv) · [逐年收益和回撤](annual.csv) · [各阶段表现](periods.csv)','',
          '## 长期美债的取舍','',
          f'相对 S95-RB40，移除 TLT 并转入 BIL 的 10bp 净年化变化为 {(r.cagr-b.cagr)*100:+.4f} 个百分点，最大回撤变化为 {(r.max_drawdown-b.max_drawdown)*100:+.4f} 个百分点。'
          f"20bp 下净年化变化为 {(altq.at['NO-TLT','cagr']-altq.at['B','cagr'])*100:+.4f} 个百分点。"
          f"按 63 日同步循环区块抽样 10,000 次，10bp 年化差探索性 95% 区间为 [{interval['lower']*100:+.3f}，{interval['upper']*100:+.3f}] 个百分点。",'',
          f'2008 年 6 月至年底，母本收益 {parent[2008]:.2%}，移除 TLT 后 {lead[2008]:.2%}。2022 年分别为 {parent[2022]:.2%} 和 {lead[2022]:.2%}。'
          f'扣除 2022 年的配对日对数差后，剩余累计相对财富变化为 {ex:+.2%}。该剔除只作归因。','',
          '[原始基准核对](anchor_audit.csv) · [2012 年起复验存档](../history-2012/README.md)','',
          '## 常规开盘结果','',
          '原有 010–021 的 ETF 路径统一重算。相同的绝对趋势与被动组合各列一次。P 前缀指 010–015 中的策略。'
          '启用日为首次允许执行该规则的交易日；若晚于 2008-06-02，账户此前按 S95-RB40 持有并连续复利，切换也按实付费。'
          '五只风格基金达到 252 日预热后的首个可成交月为 2014-08，管理期货沿用 2022-02 的共同窗口。'
          '分项启用后的实际收益见 periods.csv 中的 own_rule 行，保留切换日真实费用。'
          '个股五因子仍缺完整时点财报和退市对价，沿用 [原数据审计](../016_021/stock_audit.json)。','',
          '| 名称与版本 | 规则启用日 | 年化 10bp | 回撤 10bp | 波动率 | 日 ES95 | 年化 20bp | 回撤 20bp |',
          '|---|---|---:|---:|---:|---:|---:|---:|']
    for k in LABELS:
        r=payload['values'][10][k]
        alt=payload['values'][20][k]
        rows.append(f"| {LABELS[k]} · H08-{k}@1.0.0 | {r['start']} | {r['cagr']:.4%} | {r['dd']:.4%} | {r['vol']:.4%} | {r['es']:.4%} | {alt['cagr']:.4%} | {alt['dd']:.4%} |")
    rows+=['','## 复现','',
          '以 2008 年 6 月起真实 ETF 收益和 BIL 计息，初始本金计入净值峰值。自然日年化用 365.2425 日，日 ES95 取最差 233 日。'
          '使用 10bp、20bp 常规开盘及 10bp 两种延迟。原 2016 窗口的 19 条非买入持有策略月度权重已逐项核对。'
          '日期不足的基金均在持仓前验证交易资格，缺报价时期对这些基金的持仓及订单均为零。'
          '原始数据沿用前批归档，风格基金补充此前缺失的复权开收盘，按首个重叠收盘等比例接续。','',
          '[版本](versions.csv) · [账户与启用日](activation.csv) · [输入记录](inputs.json) · [资金核对](checks.csv) · [补充行情来源](../history-2012/factor_sources.csv) · [协议](protocol.json)','',
          '[月末目标](targets.csv) · [日净值与实仓](daily/) · [逐笔成交](orders/) · [等波动和延迟](vs_B.csv) · [逐年剔除](year_influence.csv) · [日账本复算](recheck.json)','',
          '[回放代码](../../../../../tools/market/all_weather_awrr_history2008.py) · [报告代码](../../../../../tools/market/all_weather_awrr_2008_report.py) · [清单](manifest.sha256.json) · [隔离验证](verify.py)','',
          '在完整分支根目录按 RR-2C 离线包的 Python 3.11 依赖运行 python reports/research/all-weather-return-risk-allocation/codex-loops/history-2008/verify.py。']
    (OUT/'README.md').write_text('\n'.join(rows)+'\n',encoding='utf8')
    files=[p for p in OUT.rglob('*') if p.is_file() and p.name!='manifest.sha256.json']
    root=Path(__file__).resolve().parents[2]
    files.extend([Path(__file__),Path(__file__).with_name('all_weather_awrr_history2008.py')])
    js(OUT/'manifest.sha256.json',{p.relative_to(root).as_posix():sha(p) for p in sorted(files)})


if __name__=='__main__':report()
