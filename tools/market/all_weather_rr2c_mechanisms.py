"""Independent RR-2C mechanism summary from exported portfolio ledgers."""
from argparse import ArgumentParser
import json
from pathlib import Path

import numpy as np
import pandas as pd

from tools.market.all_weather_rr2b import OUT as PRIOR, dr
from tools.market.all_weather_stage1r import csv
from tools.market.all_weather_v21.metrics import match_scales


def ledger(out,route):
    fields=['date','nav','bps','mode','cost','turnover','w_SPY','w_QQQ','w_BIL']
    return pd.read_csv(out/'paths'/(route+'.csv.gz'),usecols=fields,float_precision='round_trip')


def returns(frame):
    wealth=np.r_[100000.,frame.nav.to_numpy()]
    return np.diff(wealth)/wealth[:-1]


def annual(r,years):
    return np.expm1(np.log1p(r).sum()/years)


def analyze(out):
    m,_,_=dr.x2.load_frozen()
    dates=np.array(m.dates[m.start:],dtype=object)
    rf=m.cash_returns[m.start:]
    years=((pd.Timestamp(dates[-1])-pd.Timestamp(dates[0])).days+1)/365.2425
    routes=json.loads((out/'feasibility_routes.json').read_text('utf8'))+json.loads((out/'joint_routes.json').read_text('utf8'))
    refs=['A0','RB40','B','SPY']
    tables={k:ledger(out,k) for k in refs+routes}
    frames={k:q.query('bps==10 and mode=="regular"') for k,q in tables.items()}
    r={k:returns(f) for k,f in frames.items()}
    n_tail=int(np.ceil(.05*len(dates)))
    es_cap=-1.05*np.sort(r['A0'])[:n_tail].mean()
    rows=[]
    for key,f in frames.items():
        assert np.array_equal(f.date.to_numpy(),dates)
        a=r[key]
        nav=np.r_[100000.,f.nav]
        dd=float(np.max(1.-nav/np.maximum.accumulate(nav)))
        cagr=annual(a,years)
        es=-np.sort(a)[:n_tail].mean()
        row=dict(route=key,annual=cagr,drawdown=dd,es=es,calmar=cagr/dd,
                 dd_ok=dd<=.157748,es_ok=es<=es_cap,combined_risk_ok=dd<=.157748 and es<=es_cap,
                 final_ok=cagr>=annual(r['SPY'],years) and dd<=.157748 and es<=es_cap and cagr/dd>=.7207,
                 raw_spy_gap=annual(r['SPY'],years)-cagr,
                 volatility=np.std(a,ddof=1)*np.sqrt(252.),
                 beta=np.cov(a-rf,r['SPY']-rf,ddof=1)[0,1]/np.var(r['SPY']-rf,ddof=1),
                 eq_capital=(f.w_SPY+f.w_QQQ).mean(),reserve_w=f.w_BIL.mean(),
                 cumulative_usd_fee=f.cost.sum(),annual_turnover_ex_start=f.turnover.iloc[1:].sum()/years)
        for ref in refs[:3]:
            b=r[ref]
            _,sa,sb=match_scales(a,b,rf)
            row['raw_delta_'+ref]=cagr-annual(b,years)
            row['matched_vol_delta_'+ref]=annual(rf+sa*(a-rf),years)-annual(rf+sb*(b-rf),years)
        for bps,mode in [(20,'regular'),(10,'delay_frozen_shares'),(10,'delay_resize_frozen_target')]:
            x=tables[key].query('bps==@bps and mode==@mode')
            y=tables['A0'].query('bps==@bps and mode==@mode')
            assert len(x)==len(dates)==len(y)
            row[f'delta_A0_{bps}_{mode}']=annual(returns(x),years)-annual(returns(y),years)
        rows.append(row)
    screen=pd.DataFrame(rows).set_index('route')
    csv(out/'mechanism_screen.csv',screen.reset_index())
    # Log returns preserve an exact two-by-two additive decomposition across time.
    ablations=[]
    for window,lo,hi in [('全期',dates[0],dates[-1]),('早段',dates[0],'2015-12-31'),
                         ('中段','2016-01-01','2020-12-31'),('后段','2021-01-01',dates[-1])]:
        take=(dates>=lo)&(dates<=hi)
        d=dates[take]
        years_i=((pd.Timestamp(d[-1])-pd.Timestamp(d[0])).days+1)/365.2425
        log={k:np.log1p(r[k][take]).sum()/years_i for k in ('J-ANCHOR','J-RETURN','J-RISK','J-MV','J-TREND','J-TAIL','J-BL','J-MV2','J-MV4')}
        ablations.append(dict(window=window,days=len(d),return_main=log['J-RETURN']-log['J-ANCHOR'],
            risk_main=log['J-RISK']-log['J-ANCHOR'],joined=log['J-MV']-log['J-ANCHOR'],
            interaction=log['J-MV']-log['J-RETURN']-log['J-RISK']+log['J-ANCHOR'],
            trend_minus_MV=log['J-TREND']-log['J-MV'],tail_minus_MV=log['J-TAIL']-log['J-MV'],
            BL_minus_MV=log['J-BL']-log['J-MV'],aversion2_minus3=log['J-MV2']-log['J-MV'],
            aversion4_minus3=log['J-MV4']-log['J-MV']))
    csv(out/'mechanism_ablation_log.csv',ablations)
    fs=pd.read_csv(out/'feasibility_summary.csv').set_index('route')
    qualified=[k for k in routes if screen.at[k,'combined_risk_ok']]
    assert qualified==['J-RISK']
    def p(key,field):
        return f'{100*screen.at[key,field]:.4f}%'
    def pp(v):
        return f'{100*v:+.3f} 个百分点'
    def value(k):return screen.loc[k]
    note=['# RR-2C 配置机制独立复算','',
          '区间为 2008-06-02 至 2026-11-30。主口径按单边 10bp、下一常规开盘成交逐日净值复算。日 ES95 取全期最差 233 个交易日的平均净损失。', '',
          '## 可行域与收益', '',
          '| 预算约束 | 可成交月末中实际调整 | 净年化 | 最大回撤 | 日 ES95 | 等波动年化差对 RB40 |',
          '|---|---:|---:|---:|---:|---:|']
    for k,label in [('F-EXACT-EQ','精确'),('F-BAND-EQ','各腿 ±2.5pp'),('F-PENALTY-EQ','偏差惩罚')]:
        note.append(f'| {label} | {int(fs.at[k,"adjusted_months"])}/222 | {p(k,"annual")} | {p(k,"drawdown")} | {p(k,"es")} | {pp(value(k).matched_vol_delta_RB40)} |')
    risk=value('J-RISK')
    x=ablations[0]
    note.extend(['',f'保持同一事前波动时，Euler 偏差惩罚把可执行的调仓月扩展到所有 185 个触发月，相对精确约束的净年化仅变化 {pp(value("F-PENALTY-EQ").annual-value("F-EXACT-EQ").annual)}，最大回撤变化 {pp(value("F-PENALTY-EQ").drawdown-value("F-EXACT-EQ").drawdown)}。九种可行域路径全部超过最大回撤上限。允许组合波动只设上限时，精确预算方案的最低事前风险为母本的 {100*fs.at["F-EXACT-CAP","min_vol_ratio"]:.2f}%，一部分可行解依赖大幅持有现金。','',
        '## 联合评价与消融','',
        f'固定资本锚定和换手惩罚后，J-RETURN、J-RISK、J-MV 的净年化分别为 {p("J-RETURN","annual")}、{p("J-RISK","annual")}、{p("J-MV","annual")}。相对 J-ANCHOR，按日对数收益累计后年化，收益项主效应为 {pp(x["return_main"])}，风险项主效应为 {pp(x["risk_main"])}，联合效应为 {pp(x["joined"])}，交互项为 {pp(x["interaction"])}。这衡量本轮固定目标和求解器的历史表现。','',
        f'叠加原趋势后 J-TREND 净年化为 {p("J-TREND","annual")}，相对 J-MV 的对数年化变化为 {pp(x["trend_minus_MV"])}。它持有的平均股票资金为 {p("J-TREND","eq_capital")}，母本为 {p("RB40","eq_capital")}。其最大回撤 {p("J-TREND","drawdown")}、日 ES95 {p("J-TREND","es")} 同时超限。风险厌恶系数从 3 调至 2 和 4 的对数年化变化分别为 {pp(x["aversion2_minus3"])}、{pp(x["aversion4_minus3"])}，两侧最大回撤继续超限。','',
        '## 风险门槛和机会成本','',
        f'19 条新路径中，J-RISK 同时满足 15.7748% 最大回撤门槛及 {100*es_cap:.4f}% 日 ES95 上限。其净年化、最大回撤和日 ES95 分别为 {p("J-RISK","annual")}、{p("J-RISK","drawdown")}、{p("J-RISK","es")}。相对 A0 的原始净年化增量为 {pp(risk.raw_delta_A0)}，相对 RB40 为 {pp(risk.raw_delta_RB40)}，相对已冻结现金替代 B 为 {pp(risk.raw_delta_B)}。同实现波动下三项分别为 {pp(risk.matched_vol_delta_A0)}、{pp(risk.matched_vol_delta_RB40)}、{pp(risk.matched_vol_delta_B)}。距同期 SPY 仍差 {100*risk.raw_spy_gap:.4f} 个百分点。','',
        f'J-RISK 平均股票资金 {p("J-RISK","eq_capital")}，BIL 为 {p("J-RISK","reserve_w")}；RB40 两项分别为 {p("RB40","eq_capital")}、{p("RB40","reserve_w")}。J-RISK 的股票 Beta 为 {risk.beta:.3f}，RB40 为 {value("RB40").beta:.3f}。两者在股票敞口、利率和其他资产敞口上同时发生变化。','',
        '所有收益风险比和增量来自反复使用的历史。事后等波动测算通过 BIL 降低风险，并逐对求共同可达的实现波动率。三个对照的共同波动率可不同。表中成本压力与延迟对照均重新使用相同压力下的 A0。','',
        '[各路径指标与三个原始及等波动对照](mechanism_screen.csv) · [分段对数收益消融](mechanism_ablation_log.csv)'])
    (out/'mechanism_findings.md').write_text('\n'.join(note)+'\n',encoding='utf8')


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('--out',type=Path,default=PRIOR.parent/'rr-2c')
    analyze(p.parse_args().out)
