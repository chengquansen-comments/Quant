"""AW-RR-ROOM-TUNE@1.0.0 evidence viewer and summary."""
import pandas as pd
import json
from pathlib import Path
from tools.market.all_weather_awrr_roomtune import O,dr,sha,js,GRID,AB,R,WF,V
def read(s):return pd.read_csv(O/(s+'.csv'))
x=read('comparison')
r=x[x['mode']=='regular']
w=read('windows')
ci=read('bootstrap')
selected=read('selection').query('year>=2014')
yearly=w.query("bps==10 and window.str.isnumeric() and key in ('ROOM','B','RT-WF')").pivot(index='window',columns='key',values='return_total')
ab=read('ablation').merge(read('shapley'),on=['bps','window','module'])
tags={(n,b):n+str(b) for n in ['validation','full'] for b in [10,20]}
data=dict(scores={},grid=GRID,annual=yearly.to_dict('index'),selections=selected.to_dict('records'),series={},abl={})
for pair,tag in tags.items():
    n,b=pair
    data['scores'][tag]=r[(r.window==n)&(r.bps==b)].set_index('key').to_dict('index')
    data['abl'][tag]=ab[(ab.window==n)&(ab.bps==b)].to_dict('records')
for key in [R,'B',WF]:
    f=pd.read_csv(O/f'daily/{key}.csv.gz').query("mode=='regular'")
    for b in [10,20]:
        z=f[f.bps==b]
        data['series'].setdefault(b,{})[key]=(z.nav/1e5).round(7).tolist()
        data['dates']=z.date.tolist()
(O/'index.html').write_text((O/'viewer.html.in').read_text('utf8').replace('/*DATA*/',json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'))),encoding='utf8')
md="""# ROOM 第一批调优 · AW-RR-ROOM-TUNE@1.0.0

**STOP · 停止本版。** 唯一主策略 RT-WF 全窗净年化 8.7261%，距 9% 还差 0.2739 个百分点。2014 年起验证段年化比原 ROOM 低 0.0391 个百分点，低于要求的 +0.25，等波动差 −0.0041。验证段 10bp 和 20bp 日 ES95 均超限，无候选晋级。生产策略保持不变。

[离线热力图与净值回撤](index.html) · [研究单](plan.md) · [输入及版本冻结提交](https://github.com/chengquansen-comments/Quant/commit/4b41df355d97b3610b9cd10deffca54f7fc904da) · [判定](verdict.json) · [两档成本及延迟结果](comparison.csv)

## 连续账户

全窗 2008-06-02 至 2026-11-30，4,654 个交易日。验证段从 2014-01-02 起，按前收权益重建峰值，账户不清零。此前均采用原 ROOM。各户初始资金 100,000 美元。比较使用同窗、同费率和同一上游时钟。所有样本均已见。

|路径|全窗年化|验证年化|验证回撤|日 ES95|Calmar|年化换手|验证费用 USD|
|---|---:|---:|---:|---:|---:|---:|---:|
"""
for key in [WF,R,'B','A0','SPY','RT-M4375-R10-F25','RT-M4375-R10-F50']:
    v=data['scores']['validation10'][key]
    md+=f"|{V.at[key,'version']}|{data['scores']['full10'][key]['cagr']:.4%}|{v['cagr']:.4%}|{v['max_drawdown']:.4%}|{v['daily_es95']:.4%}|{v['calmar']:.4f}|{v['turnover']:.2%}|{v['fees']:,.2f}|\n"
md+="""
- 验证段 10bp 日 ES95 上限为 A0 的 105%，即 1.2517%。RT-WF 为 1.2564%，ROOM 为 1.2634%，两者均未通过。20bp 下主策略年化 8.8099%，落后 ROOM 0.0474 个百分点。相对 B 两档均领先，但不能替代相对 ROOM 的主检验。全窗最大回撤和尾损两档均合格。
- 全窗距年化 10% 还差 1.2739 个百分点，距同期 SPY 还差约 2.64 个百分点，Calmar 约 0.572，距 0.7207 约 0.148。SPY 仅作为买入持有参照，20bp 对应 SPY 见其自身行，表中 vs_SPY 字段固定以 10bp 常规 SPY 作为里程碑。
- 每年末以此前五个完整年度的 27 个连续影子账户选档，按两档相对 ROOM 年化差的较小值排序，正分和风险门槛缺一不可。2014–2017 年均选 M3125-R15-F50，2018–2021 年逐年改选。2022–2025 年没有合格正分，按协议回到 ROOM，这四个年度使用的训练窗中 ROOM 自身也未通过风险线。2026 年选 M5625-R10-F00。13 次决策均从已完成的净值序列重新核对，未借用其他格的历史资格。见[年度选择](selection.csv)、[训练窗口全表](training.csv)、[独立核算](wf_audit.csv)。
- 换手率按交易金额除以前收净值逐日加总再按自然日年化，含 BIL 净交易及当窗首笔建仓。主策略验证段最大回撤与 ROOM 相同，均为 15.2443%。[逐年、三段和八个压力窗](windows.csv)列有净收益、峰谷日、实际持仓和费用。2026 年截至 11 月末。

## 反证

- 验证段年化增量的 63 日同步循环区块区间为 [−0.518, +0.410] 个百分点，等波动区间 [−0.484, +0.447]。两种对比均跨零。区块重复 10,000 次，种子 3103，按已选账户配对，等波动只用 BIL 降风险，缩放系数在抽样中冻结。区间没有消除既往研究消费和选档不确定性。
- 2014–2017、2018–2021、2022 至期末三段分别为 +1.027、−0.711、−0.395 个年化百分点，仅一段为正。验证段累计对数差 −0.00462，扣除最佳年份 2017 后为 −0.02129，分别扣除 2020、2022 后为 +0.00137、−0.00455。删除 2020 才转正。剔除仅做贡献影响分析。
- 验证期 88 个目标偏离月，归并为 9 段。最大三段为 2015-12 至 2017-08、2014-07 至 2014-10、2014-01 至 2014-02，累计对数差分别 +0.02595、+0.00794、+0.00227。扣除首段后 −0.03058，三段全扣后 −0.04078。按执行月开盘成交前至下一月成交前归因，末段止于样本末收盘。详见[连续偏离段](deviations.csv)及[贡献剔除](influence.csv)。
- 额外延迟一开盘，冻结月末股数、冻结目标重算股数两种情景的验证段分别落后 ROOM 0.0293、0.0204 个百分点，两种日 ES95 均超限。月内按各自账户生成 DBC 信号，其他五条风险腿股数保持不动，376 笔延迟月内订单的最大非 DBC 交易为零。月末常规交易可调整全组合。

## 战术模块消融

下表为全窗 10bp，差值方向为全开减单关，收益和回撤差以百分点计。贡献按 24 种顺序的年化对数收益均值计算。校正区间按四个移除项中最大绝对中心差，二阶差为其余开关四种组合的均值。

|模块|年化差|等波动差|回撤差|日 ES95 差|费用差 USD|单关进攻月|强制回 B 月|Shapley|校正 95% 区间|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
"""
for row in ab.query('bps==10 and window=="full"').itertuples():
    z=ci[(ci.bps==10)&(ci.window=='full')&(ci.metric=='raw')&(ci.key==row.without)].iloc[0]
    md+=f"|{row.module}|{100*row.cagr:+.3f}|{100*row.equal_vol:+.3f}|{100*row.dd:+.3f}|{100*row.es:+.3f}|{row.fees:+,.2f}|{row.attack_without}|{row.forced_B}|{100*row.annual_log:+.3f}|[{100*z.sim_lo:+.3f}, {100*z.sim_hi:+.3f}]|\n"
md+="""
M 为资金动量，G 为金债转移，R 为 RV10，D 为 DBC 保护。四项年化对数贡献合计约 1.803 个百分点，与全开减全关对齐。R 的单关差最大，但其进攻资格变化部分贡献约 0.616 个年化对数百分点，且单关有 14 个月强制回 B。G 单关有 55 个月强制回 B。直接效应、重新分配与资格变化不能分离。四项校正区间全部跨零。M 与 R 的平均二阶差约 +0.206 个年化对数百分点。

[全部单关差异](ablation.csv) · [Shapley](shapley.csv) · [六对二阶差](interactions.csv) · [资格和回退归因](qualification.csv) · [主检验与两类家族校正区间](bootstrap.csv)

## 事后热力图与回退

原 ROOM 有 64 个进攻月，158 个退回月。后者中 72 个月可在防守端基础上保留 25% 全部目标差额，42 个月能在上月和本月该档均可行后升到 50% 档。中间仓位在 DBC 保护前混合，保护后以实际七资产协方差重新核对股票风险份额。防守端也超限时整月回到完整 B，继续保留其商品保护。各格只共用价格、信号和母本资本系数。

全窗 10bp 的最高事后格 M4375-R15-F50 年化 9.048%，回撤 16.421%，日 ES95 为 1.280%，两条风险线均失败。另一个超过 9% 的格 M5625-R15-F50 也失败。全窗 10bp 过风险线的最高格 M4375-R10-F25 年化 8.860%，但验证段日 ES95 1.285% 超限。26 格相对中心的全窗和验证段 10bp 校正下界均未大于零。没有用固定格替换主路径。

[参数相邻一档](neighbors.csv) · [全部版本](versions.csv) · [两侧样本](support.csv) · [月末资格和权重](targets.csv.gz) · [按执行月收益](month_returns.csv.gz)

## 复现与数据边界

[输入哈希](inputs.json) · [基准复现](reproduction.csv) · [可行月份](feasibility.csv) · [前缀验证](prefix.csv) · [成交及时钟检查](ledger_checks.csv) · [逐日账本](daily/) · [成交数量与费用](orders/)

原始 ROOM 20bp 仅存逐日净值，持仓通过原有逐月目标与原 X1 交易引擎重建后与本次账本比对。其他基准常规两档及 ROOM 10bp 直接使用归档逐日记录。七资产策略无杠杆、无做空。16 组消融和 27 个固定格共享中心的单一账本 ROOM，另有主路径及 B、A0、SPY，共 46 条。常规两档加上四条路径各两种延迟，共 100 次复利回放。影子状态在原完整数据上按已完成交易日计算，六个历史截断点核对风险、动量和商品保护；先有预热再从 10 万美元起账。

[回放](../../../../../tools/market/all_weather_awrr_roomtune.py) · [分析](../../../../../tools/market/all_weather_awrr_roomstats.py) · [报告](../../../../../tools/market/all_weather_awrr_roomreport.py) · [隔离入口](verify.py) · [SHA256](manifest.sha256.json)

完整分支根目录，使用 [RR-2C 冻结包](../../rr-2c/reproduce-rr2c.zip) 中 requirements-rr2c.txt 的 Python 3.11 依赖。执行 `python reports/research/all-weather-return-risk-allocation/codex-loops/room-tuning/verify.py` 隔离核对 113 份文件。报告重建使用 `python -m tools.market.all_weather_awrr_roomreport`。
"""
(O/'README.md').write_text(md,encoding='utf8')
files=[p for p in O.rglob('*') if p.is_file() and p.name!='manifest.sha256.json']
files.extend(Path(__file__).parent.glob('all_weather_awrr_room*.py'))
js(O/'manifest.sha256.json',{p.relative_to(dr.ROOT).as_posix():sha(p) for p in sorted(files)})

