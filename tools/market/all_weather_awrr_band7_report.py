"""Publish the verified threshold ledger index."""
from tools.market.all_weather_awrr_band7 import *

df=pd.read_csv(O/'results.csv')
neighbors=pd.read_csv(O/'neighbors.csv')
z=pd.concat([df,neighbors],ignore_index=True)
main=z.query('bps==10 and mode=="regular"')
assert main.version.is_unique
lines="""# 七只 ETF 独立配比与阈值再平衡

AW-F7-BAND@1.0.0　2008-06-02 至 2026-11-30 · 4,654 个交易日 · 初始 10 万美元 · 主成本单边 10bp

[结果表](results.csv) · [上次权重单独复验](original.csv) · [稳定性](neighbors.csv) · [逐年收益](annual.csv) · [净值与实仓](daily/) · [订单](orders/)

## 最佳比例

|比较|SPY|QQQ|GLD|TLT|IEF|DBC|BIL|净年化|最大回撤|再平衡次数|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|原比例每月必调|1%|24%|25%|0%|22%|0%|28%|7.262%|15.759%|221|
|原比例每日检查 4 个百分点|1%|24%|25%|0%|22%|0%|28%|7.656%|15.734%|30|
|新比例每月必调|1%|23%|28%|0%|24%|0%|24%|7.345%|16.020%|221|
|新比例每日检查 5 个百分点|1%|23%|28%|0%|24%|0%|24%|7.782%|15.767%|22|

第一笔建仓不计为再平衡。七只 ETF 分别计量，允许零权重。阈值指任一资产收盘实际资金占比与自身目标的绝对差，达到阈值即按该收盘的账户权益和价格冻结全组合目标股数，下一常规开盘先卖后买，购买力不足同比缩减。BIL 有独立目标，实际余额计息，其净变动计费。不使用任何趋势、商品保护、融资或做空。

## 选择限制

- 1、2、3、4、5 个百分点各自筛查 5 个百分点全网格，另在各档受限领先点与原比例附近按 1 个百分点细化，继续检查单次 1 个百分点调换至无增益。共 1,250,915 个权重与阈值组合。固定七资产无分组限制。风险筛选为最大回撤不超过 15.7748%，日 ES95 不超过 1.25856%。排名只看符合者的净年化。月末阈值组只复验旧权重。原组合相同窗口的动态冠军 S95-RB40 年化 8.353%，最大回撤 15.213%。
- 5 个百分点领先方案的日 ES95 为 1.1482%。20bp 回撤 15.787%，延迟一开盘两种口径回撤分别 15.783%、15.827%。固定该配比，将阈值改为 4.5、4.75、5.25、5.5 个百分点后，回撤均超过 16%。参数敏感，不能据此认定为稳健最优。邻域为事后反证，不参与筛选。
- 取消组合风险限制后，本次筛查最高为 95% QQQ、5% TLT，5 个百分点阈值，年化 15.979%，最大回撤 46.009%，全期只调一次。所有结果为已见样本的事后比较，未经独立验证，不更新生产。
- 批量筛查以 Go 逐日计算，另用原 Python 撮合引擎重放每档领先者与对照，核验每天是否触发、成交次数、净年化、回撤与日尾损。20bp 重新计算触发路径。延迟测试冻结原信号后分别使用原份额和延迟前收盘重算份额。

## 账户版本

D 表示每日检查，M 表示月末检查，数字单位为百分点。M0 表示月末必调。W 后的七个数字依次为 SPY、TLT、IEF、GLD、DBC、QQQ、BIL 的目标百分数。净值文件名和订单文件名均为版本标识加 .csv.gz。

|版本|净年化|最大回撤|日 ES95|年换手|次数|
|---|---:|---:|---:|---:|---:|
"""
for r in main.itertuples():
    assert (O/'daily'/(r.version+'.csv.gz')).is_file()
    assert (O/'orders'/(r.version+'.csv.gz')).is_file()
    lines+=f'|{r.version}|{r.cagr:.4%}|{r.max_drawdown:.4%}|{r.daily_es95:.4%}|{r.turnover:.2%}|{r.rebalance_count}|\n'
lines+="""
## 复现

[实验定义](protocol.json) · [邻域定义](neighbors.json) · [批量引擎](screen.go) · [回放](../../../../../tools/market/all_weather_awrr_band7.py) · [校验](../../../../../tools/market/all_weather_awrr_band7_check.py) · [报告](../../../../../tools/market/all_weather_awrr_band7_report.py) · [SHA256](manifest.sha256.json)

逐档搜索记录包含 weights、cagr、mdd、es95、count、stage。权重按上述 W 顺序，收益与损失为小数。stage 0 为全网格，1 起为局部细化。

[D1](D1.npz) · [D2](D2.npz) · [D3](D3.npz) · [D4](D4.npz) · [D5](D5.npz)

完整分支根目录使用 Go 和 [RR-2C 包](../../rr-2c/reproduce-rr2c.zip) 中的 Python 3.11 环境。设置 OPENBLAS_NUM_THREADS=1 后依次运行

```
python -m tools.market.all_weather_awrr_band7
python -m tools.market.all_weather_awrr_band7_check
python -m tools.market.all_weather_awrr_band7_report
```
"""
(O/'README.md').write_text(lines,encoding='utf8')
files=[p for p in O.rglob('*') if p.is_file() and p.name!='manifest.sha256.json']
files+=list(Path(__file__).parent.glob('all_weather_awrr_band7*.py'))
js(O/'manifest.sha256.json',{p.relative_to(dr.ROOT).as_posix():sha(p) for p in sorted(files)})
