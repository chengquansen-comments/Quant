# SOXS local Alpaca SIP daily pipeline. No GitHub Actions, no orders.
# Run after sourcing APCA_API_KEY_ID and APCA_API_SECRET_KEY in the Windows user environment.
param([switch]$SkipTests)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$py = Join-Path $repo '.venv-soxs\Scripts\python.exe'
if (-not (Test-Path $py)) { throw "SOXS_VENV_MISSING: create .venv-soxs with Python 3.11 and install numpy==1.26.4 pandas==2.2.3 exchange_calendars>=4,<5 tzdata" }
if (-not $env:APCA_API_KEY_ID -or -not $env:APCA_API_SECRET_KEY) {
    throw "ALPACA_ENV_MISSING: set both API credentials in Windows user environment; never save keys in this script"
}
$mutex = New-Object System.Threading.Mutex($false, 'Local\Quant_SOXS_SIP_Collector')
$locked = $false
try {
    $locked = $mutex.WaitOne(0)
    if (-not $locked) { throw "SOXS_COLLECTOR_ALREADY_RUNNING" }
    Set-Location $repo
    $env:US_SYMBOLS = 'SOXS,SOXX,QQQ'
    $env:US_OUTPUT_DIR = 'output/soxs'
    $env:US_START_DATE = '2025-01-02'
    $env:US_MIN_BARS = '350'
    $env:US_INCREMENTAL = '1'
    $logDir = Join-Path $PSScriptRoot 'output\soxs\logs'
    New-Item -ItemType Directory -Force -Path $logDir | Out-Null
    $log = Join-Path $logDir ("local_" + (Get-Date -Format 'yyyyMMdd_HHmmss') + ".log")
    Start-Transcript -Path $log | Out-Null
    try {
        if (-not $SkipTests) {
            foreach ($name in @('test_soxs_forward_bridge.py','test_soxs_monitor_indicators.py',
                                'test_soxs_incremental.py','test_soxs_chatgpt_export.py')) {
                & $py -m unittest discover -s us_daily_pipeline -p $name -v
                if ($LASTEXITCODE -ne 0) { throw "SOXS_LOCAL_TEST_FAILED:$name" }
            }
        }
        foreach ($script in @('alpaca_collect.py','soxs_forward_bridge.py',
                              'soxs_monitor_indicators.py','soxs_chatgpt_export.py')) {
            & $py -u (Join-Path 'us_daily_pipeline' $script)
            if ($LASTEXITCODE -ne 0) { throw "SOXS_LOCAL_STEP_FAILED:$script" }
        }
        Write-Host "SOXS_LOCAL_PIPELINE_PASS (orders disabled)"
    }
    finally {
        Stop-Transcript | Out-Null
    }
}
finally {
    if ($locked) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
