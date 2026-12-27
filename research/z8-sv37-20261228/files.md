# 复现入口与完整证据

[结论](README.md) · [试验设计与版本说明](methods.md) · [目录绑定](catalog/binding.json) · [原始字节指纹](manifest.json)

## 如何复查

下载固定提交中的本目录，保留文件原始字节。Python 3.10 以上、NumPy 1.26 环境下，在该目录运行 `python -B verify37.py`。入口核对 SHA-256、协议及各证据，再基于日路径重算绩效、事件贡献、同轨检验、筛选和归因。与原轮对账另需相邻的 SV33 目录，再运行 `python -B bridge37.py`。资金类小数 0.01 表示 1%，差值 0.01 表示 1 个百分点。

路径数组以 index.json 的 i 和下划线开头。独立仓 x 依次为净值、开盘调拨前权益、收盘名义、开盘名义、调拨后名义、调拨费、借款、单位数、收盘倍率。exp 为分工具敞口，levels 为档位，flow 为交易与费用。三仓 nav 是共同日净值，cal 是日历权益，legs 及 gross 以加密、半导体、第三仓为列序。区间收益归于起始信号日，主窗 1,301 个净值点。撤回表 vs_three 的分母是三账户 SV33，vs_earth 对应 SV12。

完整行情重放和历史试验族检验另需项目工作区及对应版本的冻结行情、预测、上游研究账本。先按[上轮归档](../z8-sv33-20261228/methods.md)核对输入。工作区根目录加入 PYTHONPATH，从根目录用 python -B 按顺序运行本目录下 support37.py、replay37.py、link37.py、follow40.py、link40.py、confirm41.py、link41.py、prune42.py。保留原封存目录，完整重放请在独立研究环境操作。原工作区中的产物位于 data/local/soxs_template/research/z8-sv37_20261228。六个绩效目录分别作为参数传给 verify37.py 与 gate37.py，最后运行 check42.py、bridge37.py、score37.py、verify37.py。稳健性复算需要项目通用审计和 sources.json 中列出的上游目录。

## 首轮单仓

[inside/folds.csv](inside/folds.csv) · [inside/index.json](inside/index.json) · [inside/paths.npz](inside/paths.npz) · [inside/protocol.json](inside/protocol.json) · [inside/rejected.json](inside/rejected.json) · [inside/results.json](inside/results.json)

## 首轮组合

[portfolio/clock.csv](portfolio/clock.csv) · [portfolio/index.json](portfolio/index.json) · [portfolio/paths.npz](portfolio/paths.npz) · [portfolio/protocol.json](portfolio/protocol.json) · [portfolio/results.json](portfolio/results.json) · [portfolio/unsupported.json](portfolio/unsupported.json)

## 急涨补测单仓

[follow/folds.csv](follow/folds.csv) · [follow/index.json](follow/index.json) · [follow/paths.npz](follow/paths.npz) · [follow/protocol.json](follow/protocol.json) · [follow/rejected.json](follow/rejected.json) · [follow/results.json](follow/results.json)

## 急涨补测组合

[linked/clock.csv](linked/clock.csv) · [linked/index.json](linked/index.json) · [linked/paths.npz](linked/paths.npz) · [linked/protocol.json](linked/protocol.json) · [linked/results.json](linked/results.json) · [linked/unsupported.json](linked/unsupported.json)

## 参数反证单仓

[confirm/folds.csv](confirm/folds.csv) · [confirm/index.json](confirm/index.json) · [confirm/paths.npz](confirm/paths.npz) · [confirm/protocol.json](confirm/protocol.json) · [confirm/rejected.json](confirm/rejected.json) · [confirm/results.json](confirm/results.json)

## 参数反证组合

[combined/clock.csv](combined/clock.csv) · [combined/index.json](combined/index.json) · [combined/paths.npz](combined/paths.npz) · [combined/protocol.json](combined/protocol.json) · [combined/results.json](combined/results.json) · [combined/unsupported.json](combined/unsupported.json)

## 同轨验证

[parity/index.json](parity/index.json) · [parity/paths.npz](parity/paths.npz) · [parity/protocol.json](parity/protocol.json) · [parity/results.json](parity/results.json)

## 首轮独立仓

**绩效与变动**

[semi_compare.csv](semi_compare.csv) · [semi_concentration.csv](semi_concentration.csv) · [semi_early.csv](semi_early.csv) · [semi_metrics.csv](semi_metrics.csv) · [semi_periods.csv](semi_periods.csv) · [semi_removal.csv](semi_removal.csv) · [semi_sources.json](semi_sources.json)

**当轮稳健性**

[semi_rb_compare.csv](semi_rb_compare.csv) · [semi_rb_concentration.csv](semi_rb_concentration.csv) · [semi_rb_dsr.csv](semi_rb_dsr.csv) · [semi_rb_events.csv](semi_rb_events.csv) · [semi_rb_family.csv](semi_rb_family.csv) · [semi_rb_gates.csv](semi_rb_gates.csv) · [semi_rb_matched.csv](semi_rb_matched.csv) · [semi_rb_neighbors.csv](semi_rb_neighbors.csv) · [semi_rb_pbo.csv](semi_rb_pbo.csv) · [semi_rb_windows.csv](semi_rb_windows.csv)

**扩展试验族**

[semi_archive_rb_compare.csv](semi_archive_rb_compare.csv) · [semi_archive_rb_concentration.csv](semi_archive_rb_concentration.csv) · [semi_archive_rb_dsr.csv](semi_archive_rb_dsr.csv) · [semi_archive_rb_events.csv](semi_archive_rb_events.csv) · [semi_archive_rb_family.csv](semi_archive_rb_family.csv) · [semi_archive_rb_gates.csv](semi_archive_rb_gates.csv) · [semi_archive_rb_matched.csv](semi_archive_rb_matched.csv) · [semi_archive_rb_neighbors.csv](semi_archive_rb_neighbors.csv) · [semi_archive_rb_pbo.csv](semi_archive_rb_pbo.csv) · [semi_archive_rb_windows.csv](semi_archive_rb_windows.csv)

## 首轮三仓

**绩效与变动**

[account_compare.csv](account_compare.csv) · [account_concentration.csv](account_concentration.csv) · [account_metrics.csv](account_metrics.csv) · [account_periods.csv](account_periods.csv) · [account_removal.csv](account_removal.csv) · [account_sources.json](account_sources.json)

**当轮稳健性**

[account_rb_compare.csv](account_rb_compare.csv) · [account_rb_concentration.csv](account_rb_concentration.csv) · [account_rb_dsr.csv](account_rb_dsr.csv) · [account_rb_events.csv](account_rb_events.csv) · [account_rb_family.csv](account_rb_family.csv) · [account_rb_gates.csv](account_rb_gates.csv) · [account_rb_matched.csv](account_rb_matched.csv) · [account_rb_neighbors.csv](account_rb_neighbors.csv) · [account_rb_pbo.csv](account_rb_pbo.csv) · [account_rb_windows.csv](account_rb_windows.csv)

**扩展试验族**

[account_archive_rb_compare.csv](account_archive_rb_compare.csv) · [account_archive_rb_concentration.csv](account_archive_rb_concentration.csv) · [account_archive_rb_dsr.csv](account_archive_rb_dsr.csv) · [account_archive_rb_events.csv](account_archive_rb_events.csv) · [account_archive_rb_family.csv](account_archive_rb_family.csv) · [account_archive_rb_gates.csv](account_archive_rb_gates.csv) · [account_archive_rb_matched.csv](account_archive_rb_matched.csv) · [account_archive_rb_neighbors.csv](account_archive_rb_neighbors.csv) · [account_archive_rb_pbo.csv](account_archive_rb_pbo.csv) · [account_archive_rb_windows.csv](account_archive_rb_windows.csv)

## 补测独立仓

**绩效与变动**

[recheck_semi_compare.csv](recheck_semi_compare.csv) · [recheck_semi_concentration.csv](recheck_semi_concentration.csv) · [recheck_semi_early.csv](recheck_semi_early.csv) · [recheck_semi_metrics.csv](recheck_semi_metrics.csv) · [recheck_semi_periods.csv](recheck_semi_periods.csv) · [recheck_semi_removal.csv](recheck_semi_removal.csv) · [recheck_semi_sources.json](recheck_semi_sources.json)

**当轮稳健性**

[recheck_semi_rb_compare.csv](recheck_semi_rb_compare.csv) · [recheck_semi_rb_concentration.csv](recheck_semi_rb_concentration.csv) · [recheck_semi_rb_dsr.csv](recheck_semi_rb_dsr.csv) · [recheck_semi_rb_events.csv](recheck_semi_rb_events.csv) · [recheck_semi_rb_family.csv](recheck_semi_rb_family.csv) · [recheck_semi_rb_gates.csv](recheck_semi_rb_gates.csv) · [recheck_semi_rb_matched.csv](recheck_semi_rb_matched.csv) · [recheck_semi_rb_neighbors.csv](recheck_semi_rb_neighbors.csv) · [recheck_semi_rb_pbo.csv](recheck_semi_rb_pbo.csv) · [recheck_semi_rb_windows.csv](recheck_semi_rb_windows.csv)

**扩展试验族**

[recheck_semi_archive_rb_compare.csv](recheck_semi_archive_rb_compare.csv) · [recheck_semi_archive_rb_concentration.csv](recheck_semi_archive_rb_concentration.csv) · [recheck_semi_archive_rb_dsr.csv](recheck_semi_archive_rb_dsr.csv) · [recheck_semi_archive_rb_events.csv](recheck_semi_archive_rb_events.csv) · [recheck_semi_archive_rb_family.csv](recheck_semi_archive_rb_family.csv) · [recheck_semi_archive_rb_gates.csv](recheck_semi_archive_rb_gates.csv) · [recheck_semi_archive_rb_matched.csv](recheck_semi_archive_rb_matched.csv) · [recheck_semi_archive_rb_neighbors.csv](recheck_semi_archive_rb_neighbors.csv) · [recheck_semi_archive_rb_pbo.csv](recheck_semi_archive_rb_pbo.csv) · [recheck_semi_archive_rb_windows.csv](recheck_semi_archive_rb_windows.csv)

## 补测三仓

**绩效与变动**

[recheck_account_compare.csv](recheck_account_compare.csv) · [recheck_account_concentration.csv](recheck_account_concentration.csv) · [recheck_account_metrics.csv](recheck_account_metrics.csv) · [recheck_account_periods.csv](recheck_account_periods.csv) · [recheck_account_removal.csv](recheck_account_removal.csv) · [recheck_account_sources.json](recheck_account_sources.json)

**当轮稳健性**

[recheck_account_rb_compare.csv](recheck_account_rb_compare.csv) · [recheck_account_rb_concentration.csv](recheck_account_rb_concentration.csv) · [recheck_account_rb_dsr.csv](recheck_account_rb_dsr.csv) · [recheck_account_rb_events.csv](recheck_account_rb_events.csv) · [recheck_account_rb_family.csv](recheck_account_rb_family.csv) · [recheck_account_rb_gates.csv](recheck_account_rb_gates.csv) · [recheck_account_rb_matched.csv](recheck_account_rb_matched.csv) · [recheck_account_rb_neighbors.csv](recheck_account_rb_neighbors.csv) · [recheck_account_rb_pbo.csv](recheck_account_rb_pbo.csv) · [recheck_account_rb_windows.csv](recheck_account_rb_windows.csv)

**扩展试验族**

[recheck_account_archive_rb_compare.csv](recheck_account_archive_rb_compare.csv) · [recheck_account_archive_rb_concentration.csv](recheck_account_archive_rb_concentration.csv) · [recheck_account_archive_rb_dsr.csv](recheck_account_archive_rb_dsr.csv) · [recheck_account_archive_rb_events.csv](recheck_account_archive_rb_events.csv) · [recheck_account_archive_rb_family.csv](recheck_account_archive_rb_family.csv) · [recheck_account_archive_rb_gates.csv](recheck_account_archive_rb_gates.csv) · [recheck_account_archive_rb_matched.csv](recheck_account_archive_rb_matched.csv) · [recheck_account_archive_rb_neighbors.csv](recheck_account_archive_rb_neighbors.csv) · [recheck_account_archive_rb_pbo.csv](recheck_account_archive_rb_pbo.csv) · [recheck_account_archive_rb_windows.csv](recheck_account_archive_rb_windows.csv)

## 反证独立仓

**绩效与变动**

[late_semi_compare.csv](late_semi_compare.csv) · [late_semi_concentration.csv](late_semi_concentration.csv) · [late_semi_early.csv](late_semi_early.csv) · [late_semi_metrics.csv](late_semi_metrics.csv) · [late_semi_periods.csv](late_semi_periods.csv) · [late_semi_removal.csv](late_semi_removal.csv) · [late_semi_sources.json](late_semi_sources.json)

**当轮稳健性**

[late_semi_rb_compare.csv](late_semi_rb_compare.csv) · [late_semi_rb_concentration.csv](late_semi_rb_concentration.csv) · [late_semi_rb_dsr.csv](late_semi_rb_dsr.csv) · [late_semi_rb_events.csv](late_semi_rb_events.csv) · [late_semi_rb_family.csv](late_semi_rb_family.csv) · [late_semi_rb_gates.csv](late_semi_rb_gates.csv) · [late_semi_rb_matched.csv](late_semi_rb_matched.csv) · [late_semi_rb_neighbors.csv](late_semi_rb_neighbors.csv) · [late_semi_rb_pbo.csv](late_semi_rb_pbo.csv) · [late_semi_rb_windows.csv](late_semi_rb_windows.csv)

**扩展试验族**

[late_semi_archive_rb_compare.csv](late_semi_archive_rb_compare.csv) · [late_semi_archive_rb_concentration.csv](late_semi_archive_rb_concentration.csv) · [late_semi_archive_rb_dsr.csv](late_semi_archive_rb_dsr.csv) · [late_semi_archive_rb_events.csv](late_semi_archive_rb_events.csv) · [late_semi_archive_rb_family.csv](late_semi_archive_rb_family.csv) · [late_semi_archive_rb_gates.csv](late_semi_archive_rb_gates.csv) · [late_semi_archive_rb_matched.csv](late_semi_archive_rb_matched.csv) · [late_semi_archive_rb_neighbors.csv](late_semi_archive_rb_neighbors.csv) · [late_semi_archive_rb_pbo.csv](late_semi_archive_rb_pbo.csv) · [late_semi_archive_rb_windows.csv](late_semi_archive_rb_windows.csv)

## 反证三仓

**绩效与变动**

[late_account_compare.csv](late_account_compare.csv) · [late_account_concentration.csv](late_account_concentration.csv) · [late_account_metrics.csv](late_account_metrics.csv) · [late_account_periods.csv](late_account_periods.csv) · [late_account_removal.csv](late_account_removal.csv) · [late_account_sources.json](late_account_sources.json)

**当轮稳健性**

[late_account_rb_compare.csv](late_account_rb_compare.csv) · [late_account_rb_concentration.csv](late_account_rb_concentration.csv) · [late_account_rb_dsr.csv](late_account_rb_dsr.csv) · [late_account_rb_events.csv](late_account_rb_events.csv) · [late_account_rb_family.csv](late_account_rb_family.csv) · [late_account_rb_gates.csv](late_account_rb_gates.csv) · [late_account_rb_matched.csv](late_account_rb_matched.csv) · [late_account_rb_neighbors.csv](late_account_rb_neighbors.csv) · [late_account_rb_pbo.csv](late_account_rb_pbo.csv) · [late_account_rb_windows.csv](late_account_rb_windows.csv)

**扩展试验族**

[late_account_archive_rb_compare.csv](late_account_archive_rb_compare.csv) · [late_account_archive_rb_concentration.csv](late_account_archive_rb_concentration.csv) · [late_account_archive_rb_dsr.csv](late_account_archive_rb_dsr.csv) · [late_account_archive_rb_events.csv](late_account_archive_rb_events.csv) · [late_account_archive_rb_family.csv](late_account_archive_rb_family.csv) · [late_account_archive_rb_gates.csv](late_account_archive_rb_gates.csv) · [late_account_archive_rb_matched.csv](late_account_archive_rb_matched.csv) · [late_account_archive_rb_neighbors.csv](late_account_archive_rb_neighbors.csv) · [late_account_archive_rb_pbo.csv](late_account_archive_rb_pbo.csv) · [late_account_archive_rb_windows.csv](late_account_archive_rb_windows.csv)

## 汇总、代码及核对

[activity.csv](activity.csv) · [bridge37.py](bridge37.py) · [bridge_inside.csv](bridge_inside.csv) · [bridge_portfolio.csv](bridge_portfolio.csv) · [check42.py](check42.py) · [confirm41.py](confirm41.py) · [core37.py](core37.py) · [follow40.py](follow40.py) · [gate37.py](gate37.py) · [inventory.csv](inventory.csv) · [legs.csv](legs.csv) · [link37.py](link37.py) · [link40.py](link40.py) · [link41.py](link41.py) · [measure13.py](measure13.py) · [parity_check.csv](parity_check.csv) · [prune42.py](prune42.py) · [replay37.py](replay37.py) · [results.csv](results.csv) · [score37.py](score37.py) · [screen.csv](screen.csv) · [support37.py](support37.py) · [verify37.py](verify37.py) · [versions.csv](versions.csv)
