# MS185EM 独立正式只读检阅

北京时间 2026-12-31，用户直接指定 `Z8.MS185EM@0.1.0` 为独立正式只读策略。按本版原倍率 1.075、主成本核对。同日用户进一步指定本版为唯一正式策略，手动与每日检阅按[统一入口](official-portfolio-review.md)选取。旧版登记、MS157T 接管账本与 JLR96 研究基准保留，均不得代替本版前态。无创建生产实例、自动接管、划拨、委托、改撤或补账权限。

## 身份与时钟

在 Quant 主目录使用冻结的 NumPy 1.26 环境并启用断言。

```powershell
$env:PYTHONPATH=Join-Path $env:USERPROFILE 'AppData/Local/QuantSaaS/research/numpy126-jlv'
$env:OPENBLAS_NUM_THREADS='1'
$env:PYTHONIOENCODING='utf-8'
python -B -m tools.soxs_template.z8_ms185em_official verify
```

核查 `data/local/soxs_template/research_champions/active_ms185em.json`、登记摘要、纽约共同日、上游和本版相邻收据。纽约常规收盘和同日 UTC 20 点均已完成才可用。最早可接纽约 2026-12-30 当时的最新共同日，后续首次衔接只取当时最新完成日。缺件只报告可核实的事实与缺口，禁止输出未确认的组合目标。

## 规则

- 加密按 no03B、345 和原有信号。半导体沿用 MS157T 的 SV44-live 三本、plainStep 和原始档位连续性。首次 1.4 仅给 1.2，连续获准给原档。第三仓延续 BZW39S 与 124E 的资格、回收、旧仓和预留处理。
- 核心申请原倍率为 1.075。按 63、252 共同期倒波动票与原 MS177C 许可计算。在母版完整同向增强 25% 时，余量 h=max(0,1−P/0.85)，P 按 1.3 倍组合压力核算。短势和中势分别使用 21、63 期对数收益之和除以平方和开根。衰减系数 d 为 1 加短势减中势正部，再截断到 0 至 1。增强增幅为 0.15+(0.10+0.20h)×d。分歧与第三仓清仓期保留原许可。原倍率和各成本配平倍率分开。历史实际增强峰值约 31.21%，不设为新上限。
- 每期增强幅度上调最多 5 点，普通退出 10 点，增加名义合计不超过账户 5 点。包含存量、未退义务、在途和半导体净结转。按剩余承载力、原分档保证金、仓龄、联合新增审批和成交限制依次核实。仅给收盘许可，执行前另核对实际权益、实仓、在途与最新成交。

## 已获授权的实仓接管

北京时间 2026-12-31 用户要求独立承接币安实仓。使用 [MS185EM 接管与每日续账](ms185em-handoff.md)。手动及每日实仓检阅只续该账本。原版 verify 保留，账户接管分支用独立的 verify 和 net。禁止再次接管或向原版重复写入。

## 原版独立凭证（历史校验）

原版只使用下列 capture 和 check 采集及核实快照。下方 append 与 targets 是原账本接口，接管分支不使用。私有文件限本地 `data/local/soxs_template/private/ms185em/`。缺少本版独立前态时不得用旧账户凭证、他版接管、空状态或历史模拟替代。

```powershell
python -B -m tools.soxs_template.z8_ms185em_official capture
python -B -m tools.soxs_template.z8_ms185em_official check <本版私有快照>
python -B -m tools.soxs_template.z8_ms185em_official append <本版核对包>
python -B -m tools.soxs_template.z8_ms185em_official targets
```

1. capture 只读核对账户与活动，不能生成上游信号或本版上期状态。每次输入包需 strategy、registration、parent、day、clock、upstream、decision_ms、source_end_ms、cost、modules 和 assets。取本版登记与上游摘要，顺序按 BTC、ETH、SOL、HYPE、SOXS、SOXL、SPY、LLY、XAU、XAG、BZ。stage 为 post_base_pre_enhancement，allocation_windows 为 [63,252]，third_windows 为 [84,105,126]。
2. 需本版独立核实的 scale、semi_base、semi_used、unboosted_core、prior_core、inventory_age、brake、third、third_limit 和 reserve。unboosted_core 为基础倍率已计一次、扣第三仓份额和增强前的七腿有符号申请。prior_core 按前四腿核实库存和本版上期半导体净义务。mark_days 和 sleeve_marks 分别为连续 253 个共同收盘日及每期加密、半导体调拨前参考净值对。增强、仓龄扣留和联合审批由入口复算，不接受成品目标。
3. 首次须有本版 initial_state，含 strategy、day、verified、state。上期 state 含 semi_base、intention、age_cut、deferred、recovering、next_v7、granted、prevnom 和 marks_tail。后者为上期末 252 对参考净值按 canonical 序列化后的 SHA-256。此后只接前一共同日的本版收据。
4. 按 snapshot、snapshot_sha256、activity_hash、inventory_asof 核对快照与活动。只有各项输入独立核实后才能标记 reconciled、allocation_verified、funding_state_verified、semi_verified、age_verified、third_verified、marks_verified。登记本身不创建真实账户状态。

## 历史证据

原始主压双成本各 1,409 期，执行段 1,300 期，75,000 U 仅用于历史模拟。用 `python -B -m tools.soxs_template.z8_ms185em_official replay` 复核冻结历史与逐期增强审批。资格为用户直接指定，量化门槛仍为 36 项通过、22 项未通过、5 项证据不足。后段稳定性、贡献集中、时间重选和极端压力仍有反证。全部属于已见历史。
