# 美股十大策略｜第二阶段：扩大股票池与前瞻样本外（v2.0）

## 目标及验收口径

- 原始唯一策略出处：`us_daily_pipeline/source/top_10_trading_systems.md`；原文SHA256和研究假设版本不做隐式修改。
- **全市场当前资产快照**、**可交易证券类型筛选**、**历史无偏股票池**和**未来时间样本外**是四个不同概念，分开审计。
- 执行系统不下单；每日价格筛选仅属于研究候选。

## 已完成的真实验证

1. Alpaca US Equity assets：返回33,571条资产状态；活跃14,401条，非活跃19,170条，按当前可交易与交易所条件初筛得到13,203条。
2. 稳定资产ID的SHA256确定性分片：64个分片，分片0共201条，实验限额初次8条，6–7条足够历史（采集日期不同）；不足220根日K独立列为历史不足，不做价格填充。
3. 当前股票池资产目录可全量扫描；此口径含ETF、优先股等US-equity类别，**不是13,203只普通股，也不是13,203只具备可回测历史的股票**。
4. 保存完整活跃/非活跃身份与观察UTC时点：`pit_snapshots/YYYY/MM/DD/HHMMSSZ_SHA.json.gz`，文件由GitHub Actions自动提交至仓库；整个资产列表可恢复，不受90天Artifact保存期限制。
5. 原始SIP每日全市场单日多股票分批：`full_market_daily.py`，在每个交易日收盘后读取当次资产目录，对当日完整NY交易日日K依次采集，单日采用raw未复权价，缺失值单独标记，不凭空插补。
6. 首次150条批量接口探测：3次请求实际返回135条日K，15条无返回，以`CAPPED_PROBE`单独标记；完整13,203条自动扫描由每日调度执行。
7. 18标的十套策略日报在2026-10-12已真实运行PASS；研究候选6条；977历史事件增至984；长期OOS不可用，这些均属探索性研究。

## 预注册样本外（从未来才可形成）

协议：`prospective_oos_protocol_v1.json`，起始首个合格美股交易日为**2026-10-14**。

使用Git Blob哈希锁定原始MD、策略规则注册表、88项研究参数、十策略研究引擎。任何内容变更将直接禁止在原协议下输出OOS结果。用户授权更新模型时需另建新协议，不能覆盖旧协议。

未来只有在2026-10-14**及以后**的已结束交易日才可记录当日信号，并在次日开盘价具备后形成参考入场；只有到达1/5/10/20个交易日后，才允许形成对应已成熟参考收益。

冻结样本：之前已有的18只股票，包含SPY；这是**时间前瞻样本**，不是无历史幸存者偏差的横截面。完整市场资产库从今日开始按观察时点连续归档，未来可以独立构建新普通股时点资产队列与新的研究协议。

统计口径：同期方向调整SPY比较、单边15bp研究成本、同策略同标的时间窗口内事件去重叠。预注册评估最低门槛：至少120个前瞻交易日且每策略至少30个成熟20日非重叠样本（实际稀有策略可能长期达不到）；即使达到也必须单独人工评估，自动下单一直关闭。

**现阶段未发生预注册后的市场数据，因此`AWAITING_FIRST_FUTURE_SESSION`和OOS事件0是正确状态，不可以借用2025–2026已有的977/984条历史数据补足。**

## 工作流

- `.github/workflows/us-daily-market.yml`：既有18股SIP数据、研究日报、后验事件分析、SPY对照、未来OOS日志。每日工作日23:30 UTC和手动调度。
- `.github/workflows/us-phase2-universe.yml`：当前美股资产全目录，分片历史数据探测，当日批量SIP日K，完整资产及日K档案写回Git，GitHub审计附件。工作日23:45 UTC和手动调度。
- `.github/workflows/us-daily-tests.yml`：自动回归，要求基本面与资金流缺口标注，禁止将研究候选当成可执行交易。
- 安全边界：API凭据只由GitHub Secrets提供，不输出API密钥、不调用交易下单接口。

## 下一项不能冒充已完成的事项

1. Alpaca当前资产接口不包含**历史每一天的所有上市/退市成分及生效日期**，因此2025年及更早历史样本的无幸存者偏差研究，仍须购买/引入独立的时点成分股与退市价格数据源。
2. 全市场650日历史分片尚未逐一收齐，现有股票池验收仅代表**目录全面**与指定采样/日线横截面覆盖；不表示13,203只股票均可完成200日指标。
3. 当前Alpaca US-equity资产类别需精确证券类型映射才能剔除优先股、ETF等不属于普通股的标的；名称模糊匹配不是合格的证券类型供应商映射。
4. GitHub存放每日完整3万多条资产状态会导致仓库长期增长，需要后续迁移至具备不可变版本与备份的对象存储或每周全量+每日差量归档。
5. 前瞻最低观察期尚未经过，不能把这个系统的历史研究收益称为已经通过样本外的Alpha。

## 运行命令

```bash
python -m unittest discover -s us_daily_pipeline -p 'test_*.py' -v
python us_daily_pipeline/alpaca_collect.py
python us_daily_pipeline/daily_report.py
python us_daily_pipeline/historical_event_study.py
python us_daily_pipeline/market_relative_study.py
python us_daily_pipeline/prospective_oos.py
python us_daily_pipeline/broad_universe.py
python us_daily_pipeline/full_market_daily.py
python us_daily_pipeline/asset_snapshot_archive.py
```

如以手动运行`US Phase2 Universe Coverage`请求全部资产最新日K，应设置`market_cap=0`；`shard_id`、`shard_count`及`symbol_cap=0`可选择采集当前分片的全部650日历史。分片历史覆盖未达全量前，报告必须保留分片缺口数，禁止全覆盖声明。
