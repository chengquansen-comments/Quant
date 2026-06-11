param(
  [ValidateSet("toggle", "start", "stop", "status")]
  [string]$Action = "toggle",
  [switch]$Rebuild,
  [switch]$NoBrowser,
  [string]$DatabasePath = "H:/Quant/data/local/quantsaas.db",
  [string]$JwtSecret = "local-dev-change-me",
  [int]$Port = 8080
)

$ErrorActionPreference = "Stop"

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$exePath = Join-Path $repoRoot "bin/quantsaas.exe"
$logDir = Join-Path $repoRoot "logs"
$pidPath = Join-Path $repoRoot "logs/quantsaas.pid"
$stdoutPath = Join-Path $repoRoot "logs/quantsaas.out.log"
$stderrPath = Join-Path $repoRoot "logs/quantsaas.err.log"
$fixedPort = 8080
$stableUrl = "http://127.0.0.1:$fixedPort"
$frontendDevUrl = "http://127.0.0.1:5173"

if ($Port -ne $fixedPort) {
  throw "Local QuantSaaS service is fixed to port $fixedPort. Use $frontendDevUrl only when running the Vite dev server explicitly."
}

function Get-QuantSaaSProcess {
  if (Test-Path $pidPath) {
    $rawPid = (Get-Content -Raw -Path $pidPath).Trim()
    if ($rawPid -match "^\d+$") {
      $process = Get-Process -Id ([int]$rawPid) -ErrorAction SilentlyContinue
      if ($process -and $process.Path -eq $exePath) {
        return $process
      }
    }
  }

  return Get-Process -Name "quantsaas" -ErrorAction SilentlyContinue |
    Where-Object { $_.Path -eq $exePath } |
    Select-Object -First 1
}

function Test-QuantSaaSHealth {
  try {
    $response = Invoke-WebRequest -UseBasicParsing "$stableUrl/" -TimeoutSec 3
    return $response.StatusCode -ge 200 -and $response.StatusCode -lt 500
  } catch {
    return $false
  }
}

function Build-QuantSaaS {
  Set-Location $repoRoot
  $env:Path = "C:\Program Files\nodejs;C:\Program Files\Go\bin;C:\Program Files\Git\cmd;C:\Program Files\Git\bin;$env:Path"

  if ($Rebuild -or -not (Test-Path $exePath)) {
    Write-Host "Building frontend and SaaS binary..."
    if (-not (Test-Path (Join-Path $repoRoot "web-frontend/node_modules"))) {
      & "C:\Program Files\nodejs\npm.cmd" --prefix web-frontend ci
    }
    & "C:\Program Files\nodejs\npm.cmd" --prefix web-frontend run build
    go build -o $exePath ".\cmd\saas"
  }
}

function Start-QuantSaaS {
  $running = Get-QuantSaaSProcess
  if ($running) {
    Write-Host "QuantSaaS is already running. PID: $($running.Id)"
    Write-Host "Stable URL: $stableUrl"
    if (-not $NoBrowser) {
      Start-Process $stableUrl
    }
    return
  }

  New-Item -ItemType Directory -Force -Path (Join-Path $repoRoot "data/local"), $logDir, (Join-Path $repoRoot "bin") | Out-Null
  Build-QuantSaaS

  $env:APP_ROLE = "dev"
  $env:DATABASE_DSN = "sqlite://$DatabasePath"
  $env:REDIS_ADDRESS = "memory"
  $env:JWT_SECRET = $JwtSecret

  Write-Host "Starting QuantSaaS at $stableUrl ..."
  $process = Start-Process -FilePath $exePath `
    -WorkingDirectory $repoRoot `
    -RedirectStandardOutput $stdoutPath `
    -RedirectStandardError $stderrPath `
    -WindowStyle Hidden `
    -PassThru
  Set-Content -Path $pidPath -Value $process.Id -Encoding ASCII

  $ready = $false
  for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 1
    if (Test-QuantSaaSHealth) {
      $ready = $true
      break
    }
    if (-not (Get-Process -Id $process.Id -ErrorAction SilentlyContinue)) {
      break
    }
  }

  if ($ready) {
    Write-Host "QuantSaaS started. PID: $($process.Id)"
    Write-Host "Stable URL: $stableUrl"
    Write-Host "Dev frontend URL, only when running npm run dev: $frontendDevUrl"
    Write-Host "Logs: $stdoutPath"
    if (-not $NoBrowser) {
      Start-Process $stableUrl
    }
  } else {
    Write-Host "QuantSaaS did not become ready. Check logs:"
    Write-Host $stderrPath
    exit 1
  }
}

function Stop-QuantSaaS {
  $running = Get-QuantSaaSProcess
  if (-not $running) {
    Write-Host "QuantSaaS is not running."
    if (Test-Path $pidPath) {
      Remove-Item -Force $pidPath
    }
    return
  }

  Write-Host "Stopping QuantSaaS. PID: $($running.Id)"
  Stop-Process -Id $running.Id -Force
  Start-Sleep -Seconds 1
  if (Test-Path $pidPath) {
    Remove-Item -Force $pidPath
  }
  Write-Host "QuantSaaS stopped."
}

function Show-QuantSaaSStatus {
  $running = Get-QuantSaaSProcess
  if ($running) {
    $health = if (Test-QuantSaaSHealth) { "healthy" } else { "starting_or_unhealthy" }
    Write-Host "QuantSaaS running. PID: $($running.Id), status: $health, url: $stableUrl"
  } else {
    Write-Host "QuantSaaS stopped."
  }
}

switch ($Action) {
  "start" { Start-QuantSaaS }
  "stop" { Stop-QuantSaaS }
  "status" { Show-QuantSaaSStatus }
  "toggle" {
    if (Get-QuantSaaSProcess) {
      Stop-QuantSaaS
    } else {
      Start-QuantSaaS
    }
  }
}
