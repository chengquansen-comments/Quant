# SOXS 只读监控交付 · 2026-12-16

仅合入 [GitHub main 0e9f706](https://github.com/chengquansen-comments/Quant/commit/0e9f706d5ff84f65cf75013a06b1210859082dc8)。主工作区有无关改动，使用远端主线 99ba897 的隔离检出，未改动本机主工作区。研究分支、预测参数、仓位和订单均未并入交易策略。没有重启服务或主动触发采集任务。

|主线文件|内容|
|---|---|
|[数学口径](https://github.com/chengquansen-comments/Quant/blob/0e9f706d5ff84f65cf75013a06b1210859082dc8/docs/策略数学引擎.md)|SOXS-R06-v1 事后计量，固定股数的假设空头|
|[日监控](https://github.com/chengquansen-comments/Quant/blob/0e9f706d5ff84f65cf75013a06b1210859082dc8/us_daily_pipeline/soxs_monitor_indicators.py)|metrics.SOXS.observed_short_risk_5d 显示首次盘中触及、开盘时是否触及、收盘确认日期、漏报和正部峰值|
|[行情桥](https://github.com/chengquansen-comments/Quant/blob/0e9f706d5ff84f65cf75013a06b1210859082dc8/us_daily_pipeline/soxs_forward_bridge.py)|按 [SEC 披露](https://www.sec.gov/Archives/edgar/data/1100663/000119312526430480/d156277d497.htm)校验 SOXX 拆股前后两日，8 月原锚点在原始单位比较。原 v11.2 冻结回放依然拒绝新单位|
|[监控测试](https://github.com/chengquansen-comments/Quant/blob/0e9f706d5ff84f65cf75013a06b1210859082dc8/us_daily_pipeline/test_soxs_monitor_indicators.py) · [行情测试](https://github.com/chengquansen-comments/Quant/blob/0e9f706d5ff84f65cf75013a06b1210859082dc8/us_daily_pipeline/test_soxs_forward_bridge.py)|验证周末计息、触线、无效行情、哈希、旧指标、混合单位与错误比例|

## 验收和限制

* [逐窗比对代码](release_check.py)对[原 R405 复核](r405/independent.json)重算，执行 `python -B release_check.py <主线检出根目录>`。在[2,551 个重叠窗口](read-only-check.json)中，假设从首日收盘持有五个交易日，借券年率 5%，以盘中最高价和 3.6 基点回补费计，558 个达到初始名义的 15%。其中 154 个仅看收盘完全漏掉，111 个收盘较晚触及。全部首次日期、峰值和开盘判断与复核一致。未算分配、保证金、召回与真实滑点。日线高价无法给出盘中准确时刻，不能推断实际账户损失或预警收益。
* `go list ./...`、`go test ./...`、58 个 SOXS 专项测试通过。Windows 默认 CRLF 检出的完整 Python 测试，主线及改动后各有 29 个相同失败。用 Git 原始 LF 档重测，278 项基线和 286 项新版都剩相同 8 个分片目录断言相关失败。没有修订无关历史逻辑。GitHub Actions 未返回该提交的运行记录，不能声称远端测试通过。
* 已核对远端 main 提交及文件哈希。未验证下一次 Windows 采集是否拉到新代码和完整统一复权的行情缓存，混合缓存仍会拒绝。没有发布交易服务、执行交易、修改策略 Step 或创建定时任务。
