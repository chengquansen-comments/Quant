param(
    [string]$PgBin=(Join-Path $env:LOCALAPPDATA 'QuantSaaS/portfolio-observer-ms275e/pgserver/pginstall/bin'),
    [switch]$VerifyLatest
)
# This entry never calls submit, cancel, amend, activate, transfer or append.
$ErrorActionPreference='Stop'
$root=Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')
Push-Location -LiteralPath $root
try {
    $env:PYTHONPATH=Join-Path $env:USERPROFILE 'AppData/Local/QuantSaaS/research/numpy126-jlv'
    $env:PYTHONIOENCODING='utf-8'
    $env:OPENBLAS_NUM_THREADS='1'
    $env:OMP_NUM_THREADS='1'
    $env:GOMAXPROCS='2'
    $worker=Join-Path $root 'scripts/ms275e-readonly-observer.ps1'
    & $worker -Action Check
    if(!$VerifyLatest){
        if(!(Test-Path -LiteralPath (Join-Path $PgBin 'initdb.exe'))){throw 'Missing isolated PostgreSQL tools'}
        & $worker -Action Read
        & $worker -Action Now
        python -B -m scripts.observe_pg_rehearsal --pg-bin $PgBin
        if($LASTEXITCODE){throw 'Isolated rehearsal incomplete'}
    }
    python -B -m tools.portfolio_observer.current
    if($LASTEXITCODE){throw 'No current matched pair'}
    & (Join-Path $root 'scripts/check-portfolio-live.ps1') -Action run
    if($LASTEXITCODE){throw 'Validation failed'}
    & (Join-Path $root 'scripts/check-portfolio-live.ps1') -Action final
    $rc=$LASTEXITCODE
}finally{Pop-Location}
exit $rc
