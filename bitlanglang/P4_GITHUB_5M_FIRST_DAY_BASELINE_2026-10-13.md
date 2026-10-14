# Bit浪浪｜P4 GitHub 5分钟运行覆盖率首次审计（真实GitHub记录）

**审计UTC日期：2026-10-13；只读研究，不允许任何模拟/真实交易。**

## 核对口径

- 初始5分钟 GitHub Action 启用：2026-10-13T13:35:09Z，初始工作流提交 `915a93d1e44d8d`。
- cron `1-56/5 * * * *`；启用后当天理论上应出现的分钟为13:36、13:41……23:56 UTC，共 **125** 个计划触发时刻。
- 使用GitHub Actions API `GET /repos/chengquansen-comments/Quant/actions/runs?event=schedule&created=2026-10-13..2026-10-13&per_page=100`，过滤 `path=.github/workflows/bitlanglang-okx-5m.yml`。
- **真实查到2个** 5分钟工作流定时事件：
  - [38458920034](https://github.com/chengquansen-comments/Quant/actions/runs/38458920034)，2026-10-13T19:57:07Z，success；
  - [38485772970](https://github.com/chengquansen-comments/Quant/actions/runs/38485772970)，2026-10-13T23:41:30Z，success。
- 以定时运行创建次数衡量覆盖率 **2/125 = 1.60%**；少于计划 **123次**。该短缺不能定位到每一个确切的“GitHub未触发”cron时刻，因为GitHub created_at不是原定cron槽位，也可能延后创建。
- 这2次运行的成功表示门控工作流正确执行，**不**表示每5分钟采到了合约K线。目前市场春夏许可未通过，5分钟行情作业按设计SKIPPED，**5分钟行情API请求为0**，不能称为“2次成功的市场监控采集”。
- 同UTC日另有其他定时工作流，因此非GitHub API完全查不到定时运行；这份缺口属于专门的OKX 5m workflow。

## 2026-10-14 上午新增CI阻塞

最新多种互不相关的GitHub Actions工作流（美股门控、Bit浪浪Market、P4单元测试）在2026-10-14T00:22Z后出现失败。部分GitHub REST结果中的job步骤为`null`，失败作业日志服务返回BlobNotFound。**因此本轮P4新增Python测试无法宣称GitHub绿灯；也不能由这些失败判定Python代码确实错误。**

可能涉及GitHub runner、账户配额、仓库级权限或基础设施，应核对每个失败run的GitHub网页诊断及Actions/Billing设置后再归因。避免大量重复提交/触发Actions进一步增加负荷。

## 运行质量治理结论

1. **5分钟实时监控SLA目前不成立。** 即使市场以后春夏放行，也不能根据当前GitHub定时可靠性承诺每5分钟捕获信号。
2. 新增`okx_p4_operational_audit_v1.py`和`bitlanglang-okx-p4.yml`将审计每个完整UTC日的实际计划运行创建数、失败数、连续创建时间间隔、真实5分钟观察日志、内部缺棒、重复候选及P3只读风险几何；没有5分钟K线日志时不会错误判定市场数据中断。
3. **启用日不以288次作为分母**：2026-10-13启用当日仅125个预期槽位，此后完整UTC日最多288个。GitHub的定时运行创建时间不能精确复原计划槽位，结果应标记为创建次数覆盖率而不是已实现5分钟实时性。
4. 当前仍属于**仅研究、零下单**；Binance原模拟盘HALTED保持不变。若未来要求持续实时入场/Mark止损，需独立验收常驻合规运行环境，不可仅靠GitHub cron。

## 对应代码

- `okx_p4_operational_audit_v1.py`：纯离线审计器，拒绝非零交易数、虚假已授权P3信号、未来K线等。
- `test_okx_p4_operational_audit_v1.py`：离线测试，尚待Runner恢复执行并取得可查验日志。
- `.github/workflows/bitlanglang-okx-p4.yml`：每日UTC 01:19审计前一完整UTC日，workflow_dispatch可指定审计日；仅读GitHub Actions元数据与隔离分支日志，不请求OKX合约行情。
