param(
    [Parameter(Mandatory)][string]$Run,
    [string]$Python='python'
)

$ErrorActionPreference='Stop'
$Run=[IO.Path]::GetFullPath($Run)
New-Item -ItemType Directory -Path $Run -Force | Out-Null
$env:PYTHONPATH=Join-Path $PSScriptRoot '.deps'
$env:PYTHONIOENCODING='utf-8'
foreach($tab in 'videos','streams','shorts'){
    $output=Join-Path $Run "$tab.jsonl"
    $absent=Join-Path $Run "$tab.absent"
    if((Test-Path -LiteralPath $output) -or (Test-Path -LiteralPath $absent)){ continue }
    $log=Join-Path $Run "$tab.catalog.log"
    & $Python -X utf8 -m yt_dlp --ignore-config --no-cache-dir --flat-playlist --no-progress --socket-timeout 20 --retries 0 --extractor-retries 0 --sleep-requests 1.5 --dump-single-json "https://www.youtube.com/@zxhy189/$tab" > "$output.tmp" 2> $log
    if($LASTEXITCODE -eq 0){
        Move-Item -LiteralPath "$output.tmp" -Destination $output
    } elseif($tab -ne 'videos' -and (Get-Content -Raw -LiteralPath $log) -match "does not have a $tab tab"){
        Copy-Item -LiteralPath $log -Destination $absent
    } else {
        throw "Catalog request failed for $tab. See $log"
    }
}
