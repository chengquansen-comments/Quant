# MS185EM 实仓接管与每日续账

用户于北京时间 2026-12-31 指定按上次独立接管方式承接币安实仓。唯一正式策略为 [Z8.MS185EM@0.1.0](ms185em-official-review.md)。实仓衔接版本 `Z8.MS185EM-takeover@0.1.0` 只用于该策略，主成本、原倍率 1.075。首日纽约 2026-12-30 对应当时最新完整共同收盘。已接管，禁止再次 adopt。原版 official-v1 与历史策略不写入。无下单、改撤、资金划转或生产实例权限。

## 接管依据

- 以 [唯一检阅入口](../tools/soxs_template/z8_official_review.py) 的 account_ledger 核实本版连续状态。verification 单列原始登记结果，其 complete 只对应原版账本。两套账本同时存在实盘记录时停止。原版量化验收及反证不变。
- [市场和仓龄输入](../tools/soxs_template/z8_ms185em_inputs.py)重算共用公式，数据源、独立快照和落盘目录绑定本版。半导体核对两档成本各 1,301 行，首期许可取真实行情重建的前一个原始档。按币安成交从最近一次零库存重建真实风险仓龄，禁止从实仓反推策略资格。
- [接管与续账](../tools/soxs_template/z8_ms185em_handoff.py)核对 253 对调拨前净值、连续共同日、跨日 252 对前缀和双周期投票。首次只在没有在途及第三仓库存时使用。旧策略的目标、增强、延期、追单和持有资格不继承，所有已持仓占用按真实账面记入。首日仓龄扣减最多 12.5 个百分点，保留最多 2.5 个百分点第三仓缓冲。第三仓暂不新开，月检复评，BZ 仍须单独确认。
- 原冻结计算负责势能、压力、增强和最终许可。首期的资金和资格初值只存在于实际接管收据，绝不写成上日审批。每期按日加锁留存快照、活动、仓龄源和市场证据摘要。私有资料只在本机。

## 日常操作

从 H:/Quant 按[统一检阅手册](official-portfolio-review.md)设置环境。先核对主成本上游时钟，纽约收盘和同日 UTC 20 点都完成才决策。按以下顺序操作，遇缺口即停止出目标。无新共同日不重复写入。

```powershell
python -B -m tools.soxs_template.z8_official_review verify
python -B -m tools.soxs_template.z8_ms185em_inputs facts
python -B -m tools.soxs_template.z8_ms185em_inputs semi
$path = python -B -m tools.soxs_template.z8_ms185em_official capture
python -B -m tools.soxs_template.z8_ms185em_official check $path
python -B -m tools.soxs_template.z8_ms185em_inputs age $path
```

仅当最新共同日是本版末条收据的下一共同日且输入已齐时运行 `python -B -m tools.soxs_template.z8_ms185em_handoff append $path`。禁止补造过期日期、再次接管或调用原版 append。核验已有当日收据时跳过追加。再运行以下命令。

```powershell
python -B -m tools.soxs_template.z8_ms185em_handoff verify
python -B -m tools.soxs_template.z8_ms185em_handoff net $path
```

当前独立收据完整且实仓与在途已核对时，按实时权益和标记价计算目标，扣除实仓及同方向在途后按步长向零取整。出现第三仓旧库存、新半导体资金事件、未覆盖工具或订单冲突时须单独核实，不能当成零。收盘许可不是委托授权。

仅当全部净差额为核心减仓时，使用 [只读减仓预览](../tools/soxs_template/z8_ms185em_preview.py) 的 `python -B -m tools.soxs_template.z8_ms185em_preview $path` 核对三段行情的基础建议价、交易所规格和即时 Maker 边界。此处不模拟已错过的挂单与开盘余量。涉及新开、加仓或第三仓时另按本版对应规则核实。

[接管测试](../tools/soxs_template/test_z8_ms185em_handoff.py)与[选择测试](../tools/soxs_template/test_z8_official_review.py)用合成输入，运行 `python -B -m unittest tools.soxs_template.test_z8_ms185em_handoff tools.soxs_template.test_z8_official_review`。本增量依赖本机已冻结的 MS185EM 程序与市场数据，并复用[上次接管的共用行情和在途处理](https://github.com/chengquansen-comments/Quant/blob/8db845803091a06c1f137aad7e492cae8cab302d/runbooks/ms157t-daily.md)。不发布私有收据、成交、账户金额或凭据。
