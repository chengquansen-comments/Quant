param(
    [Parameter(Mandatory = $true)]
    [string]$StrategyID,

    [switch]$Full,
    [switch]$RestartLocal,
    [string]$DatabasePath = "H:/Quant/data/local/quantsaas.db"
)

$ErrorActionPreference = "Stop"

$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
$ExePath = Join-Path $Root "bin/quantsaas.exe"
$PidPath = Join-Path $Root "logs/quantsaas.pid"

function Invoke-Checked {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Label,
        [Parameter(Mandatory = $true)]
        [string]$Command,
        [string[]]$Arguments = @()
    )

    Write-Host ""
    Write-Host "[strategy-template] $Label"
    & $Command @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Label failed with exit code $LASTEXITCODE"
    }
}

function Get-QuantSaaSProcess {
    if (Test-Path $PidPath) {
        $RawPid = (Get-Content -Raw -Path $PidPath).Trim()
        if ($RawPid -match "^\d+$") {
            $Process = Get-Process -Id ([int]$RawPid) -ErrorAction SilentlyContinue
            if ($Process -and $Process.Path -eq $ExePath) {
                return $Process
            }
        }
    }

    return Get-Process -Name "quantsaas" -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -eq $ExePath } |
        Select-Object -First 1
}

function Get-LaunchSourceFiles {
    param(
        [Parameter(Mandatory = $true)]
        [string]$StrategyDir
    )

    $Paths = @(
        $StrategyDir,
        (Join-Path $Root "internal/saas/strategyregistry"),
        (Join-Path $Root "internal/saas/templates"),
        (Join-Path $Root "internal/saas/instance"),
        (Join-Path $Root "internal/saas/api"),
        (Join-Path $Root "internal/adapters/backtest"),
        (Join-Path $Root "internal/saas/ga"),
        (Join-Path $Root "internal/strategy"),
        (Join-Path $Root "cmd/saas"),
        (Join-Path $Root "web-frontend/src"),
        (Join-Path $Root "web-frontend/index.html"),
        (Join-Path $Root "web-frontend/package.json"),
        (Join-Path $Root "web-frontend/vite.config.ts")
    )

    foreach ($Path in $Paths) {
        if (Test-Path -LiteralPath $Path -PathType Container) {
            Get-ChildItem -LiteralPath $Path -Recurse -File |
                Where-Object { $_.Extension -in @(".go", ".ts", ".tsx", ".json", ".html") }
        } elseif (Test-Path -LiteralPath $Path -PathType Leaf) {
            Get-Item -LiteralPath $Path
        }
    }
}

function Get-NewestLaunchSource {
    param(
        [Parameter(Mandatory = $true)]
        [string]$StrategyDir
    )

    return Get-LaunchSourceFiles -StrategyDir $StrategyDir |
        Sort-Object LastWriteTimeUtc -Descending |
        Select-Object -First 1
}

function Assert-NoStaleRunningBinary {
    param(
        [Parameter(Mandatory = $true)]
        [string]$StrategyDir
    )

    $Running = Get-QuantSaaSProcess
    if (-not $Running -or $RestartLocal) {
        return
    }
    if (-not (Test-Path -LiteralPath $ExePath)) {
        throw "local SaaS is running but $ExePath does not exist; rerun with -RestartLocal"
    }

    $NewestSource = Get-NewestLaunchSource -StrategyDir $StrategyDir
    $Binary = Get-Item -LiteralPath $ExePath
    if ($NewestSource -and $NewestSource.LastWriteTimeUtc -gt $Binary.LastWriteTimeUtc.AddSeconds(1)) {
        throw @"
local SaaS is running from a stale binary.
running_pid: $($Running.Id)
binary: $ExePath
binary_time_utc: $($Binary.LastWriteTimeUtc.ToString("o"))
newest_source: $($NewestSource.FullName)
newest_source_time_utc: $($NewestSource.LastWriteTimeUtc.ToString("o"))

New strategy launch checks that affect UI visibility must rebuild and restart the local SaaS process:
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $Root\scripts\check-strategy-template.ps1 -StrategyID $StrategyID -Full -RestartLocal
"@
    }
}

function Assert-RestartedRuntimeFresh {
    param(
        [Parameter(Mandatory = $true)]
        [string]$StrategyDir
    )

    $Running = Get-QuantSaaSProcess
    if (-not $Running) {
        throw "local SaaS was expected to be running after -RestartLocal, but no quantsaas process was found"
    }
    if (-not (Test-Path -LiteralPath $ExePath)) {
        throw "local SaaS binary was expected at $ExePath after -RestartLocal"
    }

    $NewestSource = Get-NewestLaunchSource -StrategyDir $StrategyDir
    $Binary = Get-Item -LiteralPath $ExePath
    if ($NewestSource -and $NewestSource.LastWriteTimeUtc -gt $Binary.LastWriteTimeUtc.AddSeconds(1)) {
        throw "rebuilt binary is still older than launch source $($NewestSource.FullName); restart verification failed"
    }
    if ($Running.StartTime.ToUniversalTime().AddSeconds(2) -lt $Binary.LastWriteTimeUtc) {
        throw "local SaaS process PID $($Running.Id) started before the rebuilt binary timestamp; restart verification failed"
    }
}

function Assert-TemplateVisibleInLocalDB {
    if (-not (Get-Command sqlite3 -ErrorAction SilentlyContinue)) {
        throw "sqlite3 is required to verify local strategy_templates after -RestartLocal"
    }
    if (-not (Test-Path -LiteralPath $DatabasePath)) {
        throw "local database was not found at $DatabasePath"
    }

    $EscapedStrategyID = $StrategyID.Replace("'", "''")
    $Sql = "select count(*) from strategy_templates where strategy_id = '$EscapedStrategyID' and deleted_at is null;"
    $Count = (& sqlite3 $DatabasePath $Sql).Trim()
    if ($LASTEXITCODE -ne 0) {
        throw "sqlite3 template visibility check failed with exit code $LASTEXITCODE"
    }
    if ($Count -ne "1") {
        throw "strategy $StrategyID is not visible in local strategy_templates after restart; count=$Count"
    }
}

Push-Location $Root
try {
    $ManifestHit = Get-ChildItem -LiteralPath (Join-Path $Root "internal/strategies") -Recurse -Filter "*.go" |
        Select-String -Pattern ("StrategyID\s*=\s*`"" + [regex]::Escape($StrategyID) + "`"") |
        Select-Object -First 1

    if (-not $ManifestHit) {
        throw "strategy id $StrategyID was not found in internal/strategies"
    }
    $StrategyDir = Split-Path -Parent $ManifestHit.Path

    Assert-NoStaleRunningBinary -StrategyDir $StrategyDir

    $PreviousCheckStrategyID = $env:QUANTSAAS_CHECK_STRATEGY_ID
    $env:QUANTSAAS_CHECK_STRATEGY_ID = $StrategyID
    try {
        Invoke-Checked "targeted Go launch-gate tests" "go" @(
            "test",
            "./internal/saas/strategyregistry",
            "./internal/saas/templates",
            "./internal/saas/instance",
            "./internal/saas/api"
        )
    } finally {
        if ($null -eq $PreviousCheckStrategyID) {
            Remove-Item Env:\QUANTSAAS_CHECK_STRATEGY_ID -ErrorAction SilentlyContinue
        } else {
            $env:QUANTSAAS_CHECK_STRATEGY_ID = $PreviousCheckStrategyID
        }
    }

    if ($Full) {
        Invoke-Checked "go list" "go" @("list", "./...")
        Invoke-Checked "full Go test suite" "go" @("test", "./...")
        Invoke-Checked "frontend production build" "npm.cmd" @("--prefix", "web-frontend", "run", "build")
    }

    if ($RestartLocal) {
        Invoke-Checked "stop local SaaS" "powershell.exe" @(
            "-NoProfile",
            "-ExecutionPolicy", "Bypass",
            "-File", (Join-Path $Root "scripts/quantsaas-service.ps1"),
            "-Action", "stop"
        )
        Invoke-Checked "start local SaaS with rebuild" "powershell.exe" @(
            "-NoProfile",
            "-ExecutionPolicy", "Bypass",
            "-File", (Join-Path $Root "scripts/quantsaas-service.ps1"),
            "-Action", "start",
            "-Rebuild",
            "-NoBrowser",
            "-DatabasePath", $DatabasePath
        )
        Assert-RestartedRuntimeFresh -StrategyDir $StrategyDir
        Assert-TemplateVisibleInLocalDB
    }

    Write-Host ""
    Write-Host "[strategy-template] OK: $StrategyID passed launch checks"
} finally {
    Pop-Location
}
