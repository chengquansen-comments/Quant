# MS157T 独立正式只读检阅

用户于北京时间 2026-12-31 直接指定 `Z8.MS157T@0.1.0`。使用 `data/local/soxs_template/research_champions/active_ms157t.json` 和其所指向的原倍率登记。只在点名 MS157T 或 157T 时调用。其他版本、默认检阅和研究基准继续保持独立。无下单、改价、撤单、真实资金迁移或创建实例的授权。

## 核对身份

在 Quant 主目录，使用原研究的 NumPy 1.26 环境，不得关闭断言。

```powershell
$env:PYTHONPATH=Join-Path $env:USERPROFILE 'AppData/Local/QuantSaaS/research/numpy126-jlv'
$env:OPENBLAS_NUM_THREADS='1'
$env:PYTHONIOENCODING='utf-8'
python -B -m tools.soxs_template.z8_ms157t_official verify
```

核对策略 ID、只读状态、原倍率 1.075、纽约共同日期、上游与本版独立凭证。主成本，纽约常规收盘及 UTC 20 点均完成才可用。只读检阅按已对账实际权益折算。75,000 U 仅是历史执行规模。等风险比较的 1.068540／1.068125、MS157E 的补空改动和 MS109b 的接管凭证均不得用于本版。

## 规则和独立衔接

- 沿用 MS129E。双核心按 63／252 共同期投票，分歧按当日绝对名义需求分配增强。加密沿用 no03B 与 345，新增类别按相邻策略意向判定。旧库存继续占用，不继承策略资格。
- 半导体沿用 SV44-live 三本 30／30／40 及 plainStep。原始许可 0.5、1.0 不变。原始许可为 1.4 时，上个共同收盘也为 1.4 才用 1.4，否则用 1.2。只记录原档作为下次判断依据。复算该档下的半导体净值、减速与组合申请，禁止将整仓现有目标再直接乘一次。
- 第三仓沿用 BZW39S 多周期 84／105／126 资格与 MS129E 的审批，申请最高 75%，旧仓未退仍占用，未承诺预留保留 2.5 点缓冲、额外回收每次最多 5 点。联合新增线 97.5%，应退压力最多再扣 2.5 点。保留 95% 半导体保护、两步恢复和执行前的原有约束。
- 不自动接管。首次仅接受当时最新已完成的纽约共同日，最早为 2026-12-30。须核清本版前一共同日的独立状态和真实账户。不得补旧日，不可移植其他版本的目标、仓龄或模拟库存。没有可核验状态时保留缺口。

## 只读入口

仅在检阅需要时采集。调用双核心在途核对的共用采集、活动和去重检查，私有目录为 `data/local/soxs_template/private/ms157t/`。本版采用专用命令，禁止回退其他采集程序。

```powershell
python -B -m tools.soxs_template.z8_ms157t_official capture
python -B -m tools.soxs_template.z8_ms157t_official check <本版快照>
python -B -m tools.soxs_template.z8_ms157t_official append <已核对的本版私有输入包>
python -B -m tools.soxs_template.z8_ms157t_official targets
```

`capture` 只采集账户快照与活动，不能代替上游策略计算。`check` 核对快照与活动。`append` 只在下述输入齐备、已核实且衔接获准后使用。登记或通知本身不写入任何账户收据。

1. 本地输入包按登记给出 `strategy, registration, parent, day, clock, upstream, decision_ms, source_end_ms, cost, modules, assets`。登记和上期摘要取自 verify，上游摘要绑定当日时钟收据。资产顺序为 BTC、ETH、SOL、HYPE、SOXS、SOXL、SPY、LLY、XAU、XAG、BZ 的 USDT 合约。阶段 `stage=post_allocation_pre_age`。窗口 `allocation_windows=[63,252]`、`third_windows=[84,105,126]`。
2. 独立上游须已核实 `scale, semi_base, semi_used, pre_age_core, prior_core, inventory_age, boost, brake, third, third_limit, reserve`。日级上游负责完整策略、调拨与仓龄前申请，本入口校验档位、计算仓龄和风险许可。首次需 `initial_state`，含本版 strategy、上一共同日 day、verified 及 state。状态包含 `semi_base, intention, age_cut, deferred, recovering, next_v7`。后续只接上期本版收据。
3. 本版快照和活动通过 `snapshot, snapshot_sha256, activity_hash, inventory_asof` 绑定。核查真实权益、实仓、未平委托及累计成交金额，明确独立核实后才能确认 `reconciled, allocation_verified, funding_state_verified, semi_verified, age_verified, third_verified`。仓龄和上游不得由对账标记替代。
4. `complete=false` 时列出可独立核实的事实和缺口，不输出组合目标。读取当前收据也仅得到收盘许可，执行前须另核最新成交、在途、压力、实际权益与净差。私人记录不得上传。

## 验收记录

MS162 保留 34 项通过、6 项未通过、4 项证据不足。2026 年 5 月两次调整影响集中，后段过拟合风险高，极端压力仍存在资金缺口。用户指定与历史验收分列，绝不据此自动交易。
