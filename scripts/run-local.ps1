param(
  [switch]$SkipBuild,
  [string]$DatabasePath = "H:/Quant/data/local/quantsaas.db",
  [string]$JwtSecret = "local-dev-change-me"
)

$ErrorActionPreference = "Stop"

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $repoRoot

$env:Path = "C:\Program Files\nodejs;C:\Program Files\Go\bin;C:\Program Files\Git\cmd;C:\Program Files\Git\bin;$env:Path"
$env:APP_ROLE = "dev"
$env:DATABASE_DSN = "sqlite://$DatabasePath"
$env:REDIS_ADDRESS = "memory"
$env:JWT_SECRET = $JwtSecret

New-Item -ItemType Directory -Force -Path "data/local", "logs", "bin" | Out-Null

if (-not $SkipBuild) {
  & "C:\Program Files\nodejs\npm.cmd" --prefix web-frontend ci
  & "C:\Program Files\nodejs\npm.cmd" --prefix web-frontend run build
  go build -o ".\bin\quantsaas.exe" ".\cmd\saas"
}

Write-Host "Starting QuantSaaS locally at http://127.0.0.1:8080"
Write-Host "Stable browser entry: http://127.0.0.1:8080"
Write-Host "Vite dev entry, only when explicitly running npm run dev: http://127.0.0.1:5173"
Write-Host "Database: $DatabasePath"
Write-Host "Redis: in-memory"
& ".\bin\quantsaas.exe"
