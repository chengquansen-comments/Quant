"""Evidence index, selection cross-check, risk gate and offline result dashboard."""
from pathlib import Path
import numpy as np
import pandas as pd
import json
from tools.market.all_weather_awrr_tqqq import O,dr,sha,js,save,V,FIX,SC,TQ,QQ,DEFAULT
def read(n):return pd.read_csv(O/(n+'.csv'))
x=read('comparison')
primary=x.query('fee==10 and mode=="regular"')
f=primary.query('window=="full"').set_index('key')
r=primary.query('window=="rolling"').set_index('key')
a=read('annual').query('fee==10').pivot(index='window',columns='key',values='return_total')
p=read('pairs')
se=read('selection').set_index('year')
t=read('targets')
wf=t[t.key==TQ]
assert (wf.QQQ==0).all() and (wf.TQQQ<=wf.q_before*2/3+1e-12).all()
assert len(wf)==179 and wf.breach.isna().all()
assert read('checks').shape[0]==112
# Independently reconstruct annual choice from each account's daily net wealth.
bank={}
for k in FIX+['A0',TQ,'B','TQ-THIRD',QQ,'ROOM']:
    d=pd.read_csv(O/f'daily/{k}.csv.gz',float_precision='round_trip')
    for fee,mode in SC:
        one=d[(d.fee==fee)&(d['mode']==mode)]
        nav=one.nav.values
        assert np.isclose((nav[-1]/1e5)**(365.2425/((pd.Timestamp(one.date.iloc[-1])-pd.Timestamp(one.date.iloc[0])).days+1))-1,
            x[(x.key==k)&(x.window=='full')&(x.fee==fee)&(x['mode']==mode)].cagr.iloc[0],atol=1e-11,rtol=0)
        if mode=='regular':bank[k,fee]=pd.Series(np.diff(np.log(np.r_[1e5,nav])),index=one.date.str[:4].astype(int))
def pieces(k,fee,year):
    g=bank[k,fee]
    v=g[(g.index>=year-5)&(g.index<year)].to_numpy()
    path=np.r_[0.,np.cumsum(v)]
    return v.sum(),1-np.exp((path-np.maximum.accumulate(path)).min()),-np.sort(np.expm1(v))[:int(np.ceil(len(v)*.05))].mean()
for year,row in se.iterrows():
    eligible=[]
    if year>=2017:
        for k in FIX:
            stats=[pieces(k,c,year) for c in (10,20)]
            if all(v[1]<=.157748 and v[2]<=1.05*pieces('A0',c,year)[2] for v,c in zip(stats,(10,20))):
                eligible.append((-min(v[0] for v in stats),V.at[k,'k'],V.at[k,'budget'],k))
    assert len(eligible)==row.eligible and row.chosen==(min(eligible)[-1] if eligible else DEFAULT)
    assert (wf[wf.execution.str.startswith(str(year))].chosen==row.chosen).all()
pairs=p.query('window=="rolling" and key=="TQ-WF"')
pb=pairs[pairs.reference=='B']
z=pb.query('fee==10 and mode=="regular"').iloc[0]
passed=dict(outperform_B=bool(z.delta>0),equal_vol_B=bool(z.equal_risk_delta_cagr>0),
    outperform_third=bool(r.at[TQ,'cagr']>r.at['TQ-THIRD','cagr']),outperform_QQ_match=bool(r.at[TQ,'cagr']>r.at[QQ,'cagr']),
    cost20=bool(pb[pb.fee==20].delta.iloc[0]>0),both_delays=bool((pb[pb['mode']!='regular'].delta>0).all()),
    risk_regular=bool(x.query('key=="TQ-WF" and mode=="regular" and window=="rolling"').risk_ok.all()),
    exceed_spy=bool(r.at[TQ,'cagr']>=r.at['SPY','cagr']),calmar=bool(r.at[TQ,'calmar']>=.7207))
assert not all(passed.values())
js(O/'verdict.json',dict(version='AW-RR-TQQQ@1.0.0',status='NO_PROMOTION',checks=passed,selection_rebuilt=True,
    planning_review='pending',main_candidate=None,production_changed=False))
md="""# TQQQ 代替 QQQ，重新估算预算和仓位后有增益吗？

**未通过。保留 S95-RB40 的 QQQ。** 唯一主检验 TQ-WF 在 2017 年起的滚动段净年化 10.188%，低于母本 10.368%，最大回撤 15.339% 高于母本 15.213%。配平实际波动后仅多约 0.002 个百分点。仅研究杠杆产品，不调整生产策略或实盘。

[预注册原文](plan.md) · [版本登记](versions.csv) · [执行口径](protocol.json) · [冻结提交](https://github.com/chengquansen-comments/Quant/commit/7a00ca42c6f3b2b9300df6f4c8bf6fc2b4dab0e6) · [交互报告](index.html) · [判定](verdict.json)

## 同窗对照

全部账户在 2012-01-03 以 100,000 美元从空仓开始，至 2026-11-30 共 3,749 个交易日。初始五年净年化为 TQ-WF 3.805%、B 4.052%。主验证段从 2017-01-03 起沿用既有账户；各段单独重建回撤峰值，换手为成交金额除前收权益后年化，含 BIL 净交易。下表单边 10bp，除全窗年化外均为滚动段。

|版本|全窗年化|滚动年化|最大回撤|日 ES95|Calmar|年化换手|费用 USD|峰值至谷底|目标越线月|
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
"""
for k in [TQ,'B','TQ-THIRD',QQ,'QQ-WF-ACTUAL',DEFAULT,'ROOM','A0','SPY']:
    v=r.loc[k]
    md+=f"|{V.at[k,'version']}|{f.at[k,'cagr']:.3%}|{v.cagr:.3%}|{v.max_drawdown:.3%}|{v.daily_es95:.3%}|{v.calmar:.3f}|{v.turnover:.2%}|{v.fees:,.2f}|{v.peak} 至 {v.trough}|{v.breach}|\n"
md+="""
同预算 QQ-WF-MATCH 按当年申请的股票预算，QQ-WF-ACTUAL 按降档后预算。两者都保留 QQQ，无 TQQQ，均有 29 个月超股票风险份额上限，且滚动 ES95 高于 1.3410% 限制，属于诊断。固定三分之一全窗在 2014 年 12 月至 2015 年 2 月的三个决策月轻微越线。ROOM 滚动尾损亦超限。原 A0、SPY 属独立基准，越线列为套用研究母本限制后的诊断，SPY 仅有首次买入。原 B 没有越线。

## 风险与收益来源

- 2017 年起，主方案相对 B 净年化 −0.180 个百分点，63 日配对区块 95% 区间 [−0.619, +0.319]。BIL 只降风险的等波动差 +0.002 个百分点，区间 [−0.469, +0.547]。相对三分之一 +0.171，相对同预算 QQQ −0.269 个百分点。20bp 相对 B 为 −0.165。额外延迟一开盘，冻结股数与按冻结权重重算分别为 −0.188、−0.113，回撤分别达到 16.170%、15.935%。10bp 和 20bp 常规成交的回撤、尾损均合格，未达到 SPY 和 Calmar 0.7207 门槛。
- 2020 年主策略 12.91%、B 11.26%；2022 年分别 −10.20%、−9.30%。从原路径扣除最大正贡献年份 2020，余下累计对数差 −0.03088；单独扣除 2022 后为 −0.00618。只作贡献核对，未拼接回撤。剔除后的年化差按剩余交易日占比换算。10,000 次同步循环区块，种子 3103，等波动系数事后固定，属于已见历史复验。
- 滚动段 TQQQ 日均资金占 5.20%，账户全额出资。SPY 与 TQQQ 合计仅 21.28%，BIL 从母本的 6.90% 增至 17.75%。按 SPY 加三倍 TQQQ 近似的日均股票敞口为 31.68%，峰值 62.69%；B 为 30.93%、62.25%。实际 SPY Beta 为 0.320，B 为 0.332。该近似不能代表多日固定倍数，也不能穿透底层合约。两者均在 2022-10-20 触底，TQ-WF 到 2023-12-13 才修复，B 在 2023-07-18 已修复。
- 滚动段年化对数收益中，TQQQ 贡献约 2.47 个百分点，B 的 QQQ 贡献约 2.82；新增 BIL 贡献约 0.25，未完全弥补差距。日内各腿损益按 log(1+r)/r 等比链接，包含隔夜、BIL 和费用。贡献表另列各自最差 5% 日期的平均对数损失分解，和简单收益 ES95 单独核算。未将差额单独归因于产品损耗。

## 选档与约束

五个完整自然年已实现的影子账户用于年末选择。两档成本均须满足回撤 15.7748% 与当期 A0 日 ES95 的 105% 门槛。按两档年化较低者降序，同分选较低 k 再选较低 b。次年首个常规开盘执行，不重置本金，延迟测试沿用相同选择。年度选择已从日净值独立重建。全窗 179 个月有 54 个月降低申请档位，滚动段 119 个月中 44 个月降档，其中 17 个月降低股票预算。无现金兜底。全期事后最高的固定 TQQQ 方案 B40/K150 年化 8.207%，回撤 16.843%，风险不合格。通过全窗 10bp 风险门槛的固定档中 B50/K100 年化 7.832% 最高，不能据此追选。

|年份|年度申请|可选档数|降档月数|主策略|原冠军|三分之一|同预算 QQQ|
|---|---|---:|---:|---:|---:|---:|---:|
"""
for yr,v in se.iterrows():
    sub=wf[wf.execution.str.startswith(str(yr))]
    md+=f"|{yr}|{v.chosen}|{v.eligible if yr>=2017 else '初始'}|{(sub.steps>0).sum()}|{a.at[yr,TQ]:.2%}|{a.at[yr,'B']:.2%}|{a.at[yr,'TQ-THIRD']:.2%}|{a.at[yr,QQ]:.2%}|\n"
md+="""
## 16 个固定档及邻档

各档独立回放，均在股票风险超限时依次降 k 和 b。以下为事后诊断，未改变主策略，固定档排名含多重选择偏差。年化差按各档减原 B。

|版本|全窗年化|滚动年化|滚动回撤|滚动 ES95|滚动降档月|等波动年化差（百分点）|
|---|---:|---:|---:|---:|---:|---:|
"""
for k in FIX:
    v=r.loc[k]
    eq=p[(p.key==k)&(p.reference=='B')&(p.fee==10)&(p['mode']=='regular')&(p.window=='rolling')].iloc[0]
    md+=f"|{v.version}|{f.at[k,'cagr']:.3%}|{v.cagr:.3%}|{v.max_drawdown:.3%}|{v.daily_es95:.3%}|{v.fallback}|{eq.equal_risk_delta_cagr*100:+.3f}|\n"
md+="""
## 输入与复算

[ProShares 产品页](https://www.proshares.com/our-etfs/leveraged-and-inverse/tqqq)标示基金成立于 2010-02-09，目标为纳斯达克 100 指数单日收益的三倍，实际多日表现会偏离该倍数。Yahoo 归档从 2010-02-11 起，未补造前两天或更早数据。4,226 日开收盘有效、成交量为正，2012 年前 477 日。8 次拆分的开盘缺口最大 5.85%；22 次分配，调整因子重建日收益的最大绝对误差小于 0.000001。2020-03-17 与三倍 QQQ 日回报的偏差最大，约 6.46 个百分点，保留真实行情，不将 QQQ 当作基金标的指数。价格查验及来源见下列文件。

实际 TQQQ 目标 = q × min(2/3, k × σQQQ / σTQQQ)。波动率使用截至信号日的 63 日总回报样本标准差。主策略的实际目标占原 q 的 25.07% 至 51.72%。QQQ 只作信号和比较，TQQQ 账户全期零 QQQ 持仓。保留原 S95 逐月系数和资金层战术模块；最终目标按真实 TQQQ 协方差核对。日内无新增择时。回退试算见 attempts，滚动账户逐月引用 chosen 对应月份的试算。开盘成交和持有漂移保留在账本。

[行情来源](receipt.json) · [原始归档](TQQQ.json.gz) · [归一价格](market.csv.gz) · [分配和拆股](actions.csv) · [输入核对](input_checks.json) · [基准复核](anchors.csv) · [资金核对](checks.csv)

[逐年训练](training.csv) · [年度选择](selection.csv) · [请求与实际目标](targets.csv) · [逐级回退](attempts.csv) · [每日净值持仓](daily/) · [成交](orders/) · [分窗结果](comparison.csv) · [逐年收益风险](annual.csv) · [风险配平](pairs.csv) · [收益与尾损归因](contribution.csv) · [区块区间](bootstrap.csv) · [逐年剔除](influence.csv)

[回放](../../../../../tools/market/all_weather_awrr_tqqq.py) · [分析](../../../../../tools/market/all_weather_awrr_tqqq_analysis.py) · [报告](../../../../../tools/market/all_weather_awrr_tqqq_report.py) · [离线复核](verify.py) · [SHA256](manifest.sha256.json)

完整检出分支，在根目录使用 [RR-2C 离线包](../../rr-2c/reproduce-rr2c.zip) 的 Python 3.11 环境，执行 `python reports/research/all-weather-return-risk-allocation/codex-loops/tqqq-retune/verify.py` 隔离复核 71 份结果，再用 `python -m tools.market.all_weather_awrr_tqqq_report` 生成索引、裁决与图表。
"""
(O/'README.md').write_text(md,encoding='utf8')
payload={}
for k in V.index:
    g=pd.read_csv(O/f'daily/{k}.csv.gz').query('fee==10 and mode=="regular"')
    payload[k]=dict(nav=(g.nav.to_numpy()/1e5).round(6).tolist(),metrics={w:primary[(primary.window==w)&(primary.key==k)].iloc[0].dropna().to_dict() for w in ('full','rolling','initial')})
vals=dict(data=payload,dates=g.date.tolist(),annual=a.to_dict('index'),pick=se.chosen.to_dict(),targets=wf.fillna('').to_dict('records'))
page=(O/'viewer.html.in').read_text('utf8').replace('/*DATA*/',json.dumps(vals,ensure_ascii=False,separators=(',',':'),allow_nan=False))
(O/'index.html').write_text(page,encoding='utf8')
files=[p for p in O.rglob('*') if p.is_file() and p.name!='manifest.sha256.json']
files.extend(Path(__file__).parent.glob('all_weather_awrr_tqqq*.py'))
js(O/'manifest.sha256.json',{p.relative_to(dr.ROOT).as_posix():sha(p) for p in sorted(files)})
