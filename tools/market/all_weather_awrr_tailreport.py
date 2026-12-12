"""Offline report for the single pre-registered tail signal."""
from pathlib import Path
import json
import pandas as pd
from tools.market.all_weather_awrr_roomtail import O,P,V,F,R,STEP,MEAN,ROOMONLY,AUX,SC,dr,sha,js

def read(n):return pd.read_csv(O/(n+'.csv'))
def clean(x):return json.loads(x.to_json(orient='records',force_ascii=False,double_precision=12))
core=read('comparison')
slices=read('windows')
data=dict(rows={},nav={})
columns=['first','last','risk_ok','es_limit','cagr','sortino','calmar','sharpe','max_drawdown','daily_es95','fees','turnover','beta']
order=[R,STEP,ROOMONLY,MEAN,F,'B',AUX,'A0','SPY']
for (w,b,m),g in pd.concat([core,slices]).groupby(['window','bps','mode'],sort=False):
    table=g.set_index('key')
    fields=columns+['vs_ROOM_'+t for t in columns[4:]]
    z=table.loc[[k for k in order if k in table.index],fields].reset_index()
    data['rows'].setdefault(w,{})[str(b)+m]={v['key']:v for v in clean(z)}
for k in order:
    d=pd.read_csv((P if k==AUX else O)/f'daily/{k}.csv.gz')
    for (b,m),g in d.groupby(['bps','mode']):
        data['nav'].setdefault(str(b)+m,{})[k]=(g.nav/1e5).round(9).tolist()
        data['dates']=g.date.tolist()
sig=read('signal')
t=read('targets').query("key==@STEP").reset_index(drop=True)
data['signals']=clean(sig.assign(actual=t.actual,stock=t.SPY+t.QQQ))
(O/'index.html').write_text((O/'viewer.html.in').read_text('utf8').replace('/*DATA*/',json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'))),encoding='utf8')
md="""# ROOM 第二批 · 共同损失预警与尾部风险

**AW-RR-ROOM-TAIL@1.0.0 · STOP**。事前预测证据不足，账户主检验失败。2014 年起单边 10bp，RTL-STEP 年化 9.1358%，相对 ROOM −0.0333 个百分点。Sortino 1.190292（−0.014717）、Calmar 0.590742（−0.010733）、Sharpe 0.852289（−0.009340），三项均下降；最大回撤加深，日 ES95 增加 1.58 个基点。未晋级、未改变生产配置。

[交互图及逐窗三比率](index.html) · [冻结单](plan.md) · [事前登记](https://github.com/chengquansen-comments/Quant/commit/91f46eaa9d8c4fbb5831fecdd613c934ce29f8eb) · [判定](verdict.json) · [成本和延迟](comparison.csv) · [三段、逐年及八个压力窗](windows.csv)

## 同窗比较

各列括号为该策略减同一期间、成本与执行方式的 ROOM。收益与损失差单位为百分点，三项比率差为绝对差。日 ES95 和最大回撤均按正损失列示，越小越好。B 为 S95-RB40。F25 为 RT-M4375-R10-F25，RT-WF 仅读取上批账本。MEAN 使用事后均值，不能晋级。
"""
header="""
|账户或情景|净年化（差）|Sortino（差）|Calmar（差）|Sharpe（差）|最大回撤（差）|日 ES95（差）|换手|费用 USD|Beta|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
"""
def line(label,q):
    cells=[label]
    for v in columns[4:10]:
        d=q['vs_ROOM_'+v]
        cells.append(f'{q[v]:.6f} ({d:+.6f})' if v in ['sortino','calmar','sharpe'] else f'{q[v]:.4%} ({100*d:+.4f})')
    cells.extend([f"{q.turnover:.2%}",f"{q.fees:,.2f}",f"{q.beta:.4f}"])
    return '|'+'|'.join(cells)+'|\n'
for w,label in [('validation','验证段 2014-01-02 至 2026-11-30'),('full','全窗 2008-06-02 至 2026-11-30')]:
    md+='\n### '+label+' · 10bp\n'+header
    g=core[(core.window==w)&(core.bps==10)&(core['mode']=='regular')].set_index('key')
    for k in order:md+=line('F25' if k==F else k,g.loc[k])
md+='\n### 主账户 · 验证段成本与延迟\n'+header
for (b,m),label in zip(SC,['10bp','20bp','10bp 冻结份额延迟','10bp 重算份额延迟']):
    md+=line(label,core[(core.window=='validation')&(core.key==STEP)&(core.bps==b)&(core['mode']==m)].iloc[0])
md+="""
- 三个比率反映不同代价。相对 ROOM 下行单位超额收益下降，且净年化更低、最大回撤更深，Calmar 也下滑。总波动口径的 Sharpe 同样没有改善。10bp 验证段日 ES95 上限 1.2517%，ROOM 与主账户均超限。20bp 验证段上限 1.2532%，主账户 1.2805%，仍超限。两类延迟回撤和日尾损都未守住。全窗两档常规风险合格。
- 验证段主账户对 B 年化 +0.5664 个百分点，三项差依次 +0.065188、+0.027461、+0.044925。对 F25 年化 −0.1462 个百分点，三项差 −0.017056、−0.002483、−0.010874。对 MEAN 年化 −0.0375 个百分点，三项差 −0.005504、+0.000999、−0.003168。对 MEAN 的回撤较浅带来微弱 Calmar 改善，但年化、尾损均未达到择时门槛。
- 固定每对账户的事后 BIL 降风险系数后，验证段对 ROOM 年化差 −0.0867 个百分点。正比例缩放相对 BIL 的日超额收益不会改变 Sortino 和 Sharpe；Calmar 差变为 −0.009862。对 B、F25、ROOM、MEAN 的同风险值和残差见[配平对照](matched.csv)。
- 同步 63 日循环区块重抽 10,000 次，种子 3103。10bp 验证段年化差 95% 区间为 [−0.3230, +0.2295] 个百分点。Sortino、Calmar、Sharpe 差分别为 [−0.0590, +0.0263]、[−0.0659, +0.0225]、[−0.0394, +0.0188]。日 ES95 损失差区间约 [+0.72, +2.53] 个基点。每次同步重抽 BIL 并重建峰值和回撤。见[全部配对区间](bootstrap.csv)。

## 原因一 · 预警不稳定

每月投影同一组 F25 和 B 目标，取组合亏损与相对 B 增量亏损的正部乘积，只有两者同时发生才记损失。短窗 21 日均值严格大于 210 日均值才触发。50 个月压力分成 26 段，86 个月正常分成 36 段。连续第二次及之后压力仅 24 月、12 段，2016–2020 年没有深档事件，证据稀疏。验证段压力和正常分别 30、58 个月。2026 年 11 月无完整后续开盘，仅进账户。

未来标签是下一次开盘至再下一次月初开盘间，固定目标在逐日开盘到开盘总回报上的平均共同损失，未扣费用。各层压力减正常再除以本层总体均值。原进攻层 22 个压力月对 42 个正常月，标准化差 +0.030，去掉最大压力段后 −0.119。额外层 27 对 44，差 +0.853，去掉最大压力段后 +0.445。两层按样本月数加权 +0.463，12 个月日历循环区块区间 [−0.119,+0.914]，无效抽样 0%。验证段两层分别 +0.250、+0.993，合并 +0.745，区间 [−0.089,+1.263]，无效抽样 0.07%。两层都达到最低两侧覆盖要求，但区间不能排除零。

[信号与标签](signal.csv) · [双侧与邻域支持](support.csv) · [分层预测](prediction.csv) · [压力段与隔月归并](prediction_events.csv) · [预测抽样](prediction_bootstrap.csv)

## 原因二 · 少亏不足以抵消错失上涨

- RTL-STEP 沿用 F25 的 64 个原进攻月和 72 个额外月。压力降一档、正常升一档，无增量重置。档位 100%、75%、50% 作用于 F25 与 B 的整组差额，保护前混合后只施加一次 DBC 保护。三条路径均未出现混合后再次越限。RTL-ROOM 仅在 64 个原进攻月启用同一状态序列；RTL-MEAN 全窗按层固定保留 83.9844%、85.4167%。主路径验证段实际保留 85.3448%、87.7119%，分别比均值高 1.36 和 2.30 个百分点。[保留比例](retention.csv)
- 10bp 验证段对 MEAN，下跌日少亏 0.748 个累计对数百分点，上涨日少赚 1.144 个，费用再少赚 0.048 个，合计 −0.444 个。对 F25 下跌少亏 3.338 个，上涨少赚 5.092 个，费用节省 0.025 个。仅保护原进攻仓的 RTL-ROOM 相对 ROOM，下跌少亏 1.845 个，上涨少赚 3.942 个，费用节省 0.042 个。
- 另一种分解按日收益对数链接。主路径对 ROOM 隔夜 +0.187、盘中 −0.725、费用 +0.145 个累计对数百分点。两种口径各自加总，避免重复计费。[账户归因](attribution.csv)
- ROOM 验证期最差 163 日中，29 日分布在 13 个原进攻月。按新目标归属，相对 B 多亏的日均尾损中进攻贡献 1.833、其他月 0.031 个基点。将调仓开盘前的隔夜损益还给上一期后变为 1.848 和 0.016 个基点。各户各取自身尾日，差为 1.420 个基点。固定尾日的会计归因不代表事前可识别。[逐尾日](tail_dates.csv) · [开盘归属](tail_origin.csv)

## 反证与停止

验证三段 10bp 年化差 +0.285、+0.299、−0.571 个百分点。全验证段累计对数差 −0.003934。单独剔除 2023 年、最大正贡献连续调整段、2020 年、2022 年后分别为 −0.010606、−0.009375、−0.006628、+0.006838。只有去掉 2022 年转正。连续调整以主路径相对对应参照目标任一资产相差超过 1e-8 的相邻执行月归并，按成交前开盘至下次成交前开盘归因；期末用收盘，首日隔夜另列。剔除不作为重新交易或风险指标。[逐月差](monthly_deltas.csv) · [调整事件](adjustments.csv) · [剔除](influence.csv)

上批升级门槛中仅两档均领先 B 成立。全窗年化 8.7134% 低于 9%，验证增量未达 +0.25 个百分点，等波动差为负。全窗低于 SPY 的 11.3693%，Calmar 0.563425 低于 0.7207。研究在此停止，未调整信号或搜索参数。

## 复现

[版本与角色](versions.csv) · [冻结输入](inputs.json) · [前缀检查](prefix.csv) · [原路径复算](reproduction.csv) · [执行检查](checks.csv) · [逐月目标](targets.csv) · [每日持仓、净值与损益](daily/) · [逐笔交易与费用](orders/)

各户 10 万美元起账，月末收盘定股数，次开盘执行。两类延迟多等一个开盘，月内仅允许 DBC 与 BIL 变动。Sortino 和 Sharpe 使用日净收益减 BIL，年化因子为 √252，前者分母为全期负部平方均值的平方根，后者为样本标准差。Calmar 用自然日净复合年化除以最大回撤，分母为零记缺失。Beta 对 SPY 复权日收益估计。换手包含划转和期初实际成交。已见历史，不能推断未来表现。

[信号及回放](../../../../../tools/market/all_weather_awrr_roomtail.py) · [预测与账户统计](../../../../../tools/market/all_weather_awrr_tailstats.py) · [图表生成](../../../../../tools/market/all_weather_awrr_tailreport.py) · [文件清单](manifest.sha256.json)

完整检出分支并采用 [RR-2C 归档包](../../rr-2c/reproduce-rr2c.zip) 的 Python 3.11 依赖，运行 [verify.py](verify.py) 进行隔离复算，根目录命令为 `python reports/research/all-weather-return-risk-allocation/codex-loops/room-tail/verify.py`。图表由 `python -m tools.market.all_weather_awrr_tailreport` 生成。
"""
(O/'README.md').write_text(md,encoding='utf8')
files=[p for p in O.rglob('*') if p.is_file() and p.name!='manifest.sha256.json']
files.extend(Path(__file__).with_name('all_weather_awrr_'+v+'.py') for v in ('roomtail','tailstats','tailreport'))
js(O/'manifest.sha256.json',{p.relative_to(dr.ROOT).as_posix():sha(p) for p in sorted(files)})

