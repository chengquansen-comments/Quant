# FH-VAL-20261212-01-EXEC-RUN-01 复现说明

运行于 QuantSaaS 工作区，Go 基线 d36c1264c6d0e87c37d8e04b5a1fe21e06476a3b 加实际本地尚未入库的 Factor Hub 文件。使用验收前已存在的授权 Parquet 清单、既有虚拟环境和本地研究分库。固定提交包含验收产物和脚本。运行源码、启动脚本及数据仓库的部分依赖只存在验收机器，机器识别信息、代理、原始账本和行情不随公共交付。独立机器需要用户授权的同字节工作区和数据快照。核心 SHA-256 与数据版本详见 results.json。

以下在项目根目录运行。证据目录放到临时路径，JSON 只打印摘要。已有 Go/Python 环境即可运行。Go 依赖此前已入缓存。

~~~powershell
$run = Join-Path ([IO.Path]::GetTempPath()) 'FH-VAL-20261212-01-EXEC-RUN-01'
$py = 'data/local/data_center/.venv/Scripts/python.exe'
$env:GOPROXY = 'off'
$env:GOSUMDB = 'off'
$env:GOMAXPROCS = '2'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = (Get-Location).Path
go list ./...
go test -p 1 -parallel 1 ./...
go test -p 1 -parallel 1 -count=1 -v ./internal/quant/factorhub ./internal/saas/factors ./internal/saas/researchauto ./internal/saas/researchops ./internal/saas/api ./internal/strategies/donchian -run 'Factor|MarketForward|Lease|Engineering|Donchian|ObservedLogReturns'
& $py -m unittest -v tools.data_center.test_factor_hub tools.researchops.test_btc_spot tools.researchops.test_activation tools.researchops.test_arrivals tools.researchops.test_release_handoff
go build -p 1 -o (Join-Path $run 'factor-query.exe') ./tools/factorhub
& $py -P (Join-Path $run 'check_formulas.py') (Join-Path $run 'factor-query.exe')
& $py -P (Join-Path $run 'check_ledger.py')
& $py -P (Join-Path $run 'check_cutoffs.py')
& $py -P (Join-Path $run 'loopback_replay.py') tools/researchops/btc_spot.py data/local/factorhub_phase10/rollback/FH-P0-20261208-03/btc_spot-original.py
~~~

临时 Go 探针从 overlay 加载。测试中的认证值和账户均为合成夹具，所有 HTTP 只走本机。断言保留两项已复现问题。健康状态下的将来代码不应再保留这些失败。go test 的仓库本身正文不引入新的 package。

~~~powershell
$probe = Join-Path $run 'fh_val_probe_test.go'
Copy-Item -LiteralPath (Join-Path $run 'fh_val_probe_test.go.txt') -Destination $probe
$path = Join-Path (Get-Location).Path 'internal/saas/api/fh_val_probe_test.go'
$overlay = Join-Path $run 'go-overlay.json'
$mapping = @{Replace=@{$path=$probe}} | ConvertTo-Json -Compress
[IO.File]::WriteAllText($overlay,$mapping,[Text.UTF8Encoding]::new($false))
$env:FH_VAL_CATALOG_OUT = Join-Path $run 'catalog-raw.json'
go test -p 1 -parallel 1 -vet=off -overlay $overlay -v -count 1 ./internal/saas/api -run '^TestFHVAL'
~~~

原仓库没有变更。补充探针出口为 1，指向乱序面板和重复研究记录两个失败。要采集进程驻留内存，用相同 overlay 以 go test -c 生成临时测试二进制，单独运行 -test.run=^TestFHVALHTTP$，读取该进程 PeakWorkingSet64。此轮没有全链负载测试。

Windows 修复差异是在原 scripts/research-ops.ps1 上生成。先 git -c core.autocrlf=false apply --check。若需解析验证，在临时复刻 scripts/research-ops.ps1，应用差异后，用 Windows 自带解释器以进程级 RemoteSigned 运行 check_launcher.ps1 验证目标脚本 AST 和解释器路径。验证脚本仅读取和解析。实际调度切换须按索引中的授权、回退和两分钟运行验收继续。原现场失败日期、冻结窗口和真实收据定义由冻结方案管理。
