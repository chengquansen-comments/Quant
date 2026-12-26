# SOXX 开放选强 · v0.1.0

**不替换 V7。** 按当时已披露的 SOXX 成分每周选六只强股，在 0 至 1.5 倍间分档调仓。在几乎相同的平均敞口下，选强年化 30.75%，直接持有同规则 SOXX 为 35.46%。选强最大回撤 51.92%，同规则 SOXX 为 42.24%。这是已见历史研究，无委托权。

[中文回测报告](../../../data/local/soxs_template/research/soxx-open-leaders-v010-r2_20261226/report.md) · [交互净值与回撤](../../../data/local/soxs_template/backtest_catalog/soxx-open-leaders-v010-r2_20261226/explorer.html) · [原始回测目录页](../../../data/local/soxs_template/backtest_catalog/soxx-open-leaders-v010-r2_20261226/backtest.html)

在 GitHub 打开交互图后，选择 **Download raw file**，保存为 HTML 后在浏览器打开。文件可离线使用，可切换半导体或组合、主压成本、ETF 代理主窗或合约段。日期滑块显示逐日净值和回撤。

## 研究证据

|文件|用途|
|---|---|
|[事前冻结协议](../../../data/local/soxs_template/research/soxx-open-leaders-v010-r2_20261226/protocol.json) · [样本计数](../../../data/local/soxs_template/research/soxx-open-leaders-v010-r2_20261226/support.json)|全部版本、参数、交易时钟、成本、历史披露时点及哈希|
|[完整结果](../../../data/local/soxs_template/research/soxx-open-leaders-v010-r2_20261226/results.json)|主窗、延伸窗、合约段、逐年、事件撤回、组合归因和稳健性|
|[逐日净值](../../../data/local/soxs_template/research/soxx-open-leaders-v010-r2_20261226/curves.json) · [成交与组合账本](../../../data/local/soxs_template/research/soxx-open-leaders-v010-r2_20261226/ledger.json)|双成本模拟路径、目标、成交、费用、借款、原组合和替换归因|
|[目录绑定](../../../data/local/soxs_template/backtest_catalog/soxx-open-leaders-v010-r2_20261226/backtest_record.json)|协议及报告原件指纹|
|[首轮协议](../../../data/local/soxs_template/research/soxx-open-leaders-v010_20261226/protocol.json) · [失败记录](../../../data/local/soxs_template/research/soxx-open-leaders-v010_20261226/failed_run.json) · [目录页](../../../data/local/soxs_template/backtest_catalog/soxx-open-leaders-v010_20261226/backtest.html) · [绑定](../../../data/local/soxs_template/backtest_catalog/soxx-open-leaders-v010_20261226/backtest_record.json)|保留零碎股浮点尾差导致的中止，修正只核销小于浮点精度的残值|

## 复核

以 Python 3.11 或更新版本在仓库根目录执行以下命令。第一条仅用标准库，直接核验随附的 156 组路径和区间、两档成本的逐日账本及指纹。需保留 Git 原始文件字节，自动转为 CRLF 会影响 SHA-256。第二条使用 NumPy 执行纯计算合成测试。

```text
python -B -m tools.soxs_template.soxx_open_verify
python -B -m unittest tools.soxs_template.test_soxx_open_engine tools.soxs_template.test_soxx_open_v7 tools.soxs_template.test_soxx_open_portfolio
```

在已有 Quant 研究环境中，可使用包含完整输入的工作区重新生成结果。需要协议绑定的本地 SIP 行情、SOXX 披露归档、V7 与 J01 的冻结账本、研究公共库与数据中心 Python 环境。只发布本研究新增代码、派生路径和指纹，不分发授权原始行情、账户或凭证。以下两条命令分别运行输入测试和原协议复跑。已存在的冻结结果只有逐字节匹配才会通过。

```text
python -B -m unittest tools.soxs_template.test_soxx_open_inputs
python -B -m tools.soxs_template.soxx_open_study
```

## 源码

- [回测入口](../../../tools/soxs_template/soxx_open_study.py) · [选股与自融资账本](../../../tools/soxs_template/soxx_open_engine.py) · [周度样本](../../../tools/soxs_template/soxx_open_support.py)
- [披露和行情](../../../tools/soxs_template/soxx_open_inputs.py) · [V7 证据核对](../../../tools/soxs_template/soxx_open_v7.py) · [J01 条件归因](../../../tools/soxs_template/soxx_open_portfolio.py)
- [风险与稳健性](../../../tools/soxs_template/soxx_open_audit.py) · [交互图生成器](../../../tools/soxs_template/soxx_open_chart.py) · [离线验证](../../../tools/soxs_template/soxx_open_verify.py)
- [引擎测试](../../../tools/soxs_template/test_soxx_open_engine.py) · [输入测试](../../../tools/soxs_template/test_soxx_open_inputs.py) · [V7 测试](../../../tools/soxs_template/test_soxx_open_v7.py) · [组合测试](../../../tools/soxs_template/test_soxx_open_portfolio.py)
