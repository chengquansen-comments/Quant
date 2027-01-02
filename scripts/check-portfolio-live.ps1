param(
    [ValidateSet('run','status','next','preflight','final','watch')]
    [string]$Action='status',
    [ValidateRange(1,480)] [int]$Minutes=30
)
$ErrorActionPreference='Stop'
$root=Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')
Push-Location -LiteralPath $root
try {
    $env:PYTHONPATH=Join-Path $env:USERPROFILE 'AppData/Local/QuantSaaS/research/numpy126-jlv'
    $env:OPENBLAS_NUM_THREADS='1'
    $env:OMP_NUM_THREADS='1'
    $env:PYTHONIOENCODING='utf-8'
    python -B -X utf8 -m scripts.portfolio_live_loop.run $Action --minutes $Minutes
    $rc=$LASTEXITCODE
} finally {
    Pop-Location
}
exit $rc
