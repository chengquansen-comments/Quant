param(
    [ValidateSet('Build','Read','Install','Check','Daily','Status','Remove')]
    [string]$Action='Status'
)
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$job='QuantSaaS-MS275E-ReadOnly-Observer'
Push-Location -LiteralPath $root
try {
    $env:PYTHONPATH=Join-Path $env:USERPROFILE 'AppData/Local/QuantSaaS/research/numpy126-jlv'
    $env:PYTHONIOENCODING='utf-8'
    $env:OPENBLAS_NUM_THREADS='1'
    $env:OMP_NUM_THREADS='1'
    $env:GOMAXPROCS='2'
    $out=Join-Path $root 'data/local/portfolio-live-development/bridge'
    $manifest=Join-Path $out 'read-only-install.json'
    $names='observer-account','observer-auth','review-observer','review-pg-probe'
    $watch=@('tools/portfolio_observer/agent.py','tools/portfolio_observer/daily.py','tools/portfolio_observer/fees.py',
      'tools/portfolio_observer/observe.py','runbooks/official-portfolio-review.json',
      'tools/soxs_template/z8_ms275e_official.py','tools/soxs_template/z8_ms275e_handoff.py',
      'tools/soxs_template/z8_ms275e_review.py','tools/soxs_template/z8_core_order_review.py',
      'tools/soxs_template/z8_ms275e_cost.py','tools/soxs_template/z8_ms275e_inputs.py',
      'tools/soxs_template/z8_ms275e_preview.py','bin/saas-ms275e.exe')
    foreach($n in $names){$watch+=Join-Path $out ($n+'.exe')}
    if($Action -eq 'Build'){
        if(!(Test-Path $out)){New-Item -ItemType Directory -Path $out | Out-Null}
        foreach($n in $names){
            go build -p 1 -trimpath -o (Join-Path $out ($n+'.exe')) ("./cmd/"+$n)
            if($LASTEXITCODE -ne 0){throw 'Observer build failed'}
        }
        $files=@{}
        foreach($file in $watch){$files[$file]=(Get-FileHash -LiteralPath $file).Hash}
        $settings=@{python=(Get-Command python.exe -CommandType Application|Select-Object -First 1).Source;files=$files}
        $settings|ConvertTo-Json|Set-Content -Encoding utf8 -LiteralPath $manifest
        return
    }
    if($Action -eq 'Status'){
        Get-ScheduledTask -TaskName $job | Select-Object TaskName,State
        Get-ScheduledTaskInfo -TaskName $job | Select-Object NextRunTime,LastRunTime,LastTaskResult
        return
    }
    if($Action -eq 'Remove'){
        $t=Get-ScheduledTask -TaskName $job
        if($t.Actions.Arguments -notlike ('*'+(Join-Path $root 'tools/portfolio_observer/daily.py')+'*')){throw 'Unrelated task'}
        Unregister-ScheduledTask -TaskName $job -Confirm:$false
        return
    }
    if((Get-TimeZone).Id -ne 'China Standard Time'){throw 'Unexpected local timezone'}
    $settings=Get-Content -LiteralPath $manifest -Raw -Encoding utf8|ConvertFrom-Json
    foreach($file in $watch){
        if((Get-FileHash -LiteralPath $file).Hash -ne $settings.files.$file){throw 'Review source changed'}
    }
    if(!(Test-Path -LiteralPath $settings.python -PathType Leaf)){throw 'Python unavailable'}
    if($Action -eq 'Install'){
        if(Get-ScheduledTask -TaskName $job -ErrorAction SilentlyContinue){throw 'Observer already registered'}
        $exe=Join-Path (Split-Path -Parent $settings.python) 'pythonw.exe'
        $entry=Join-Path $root 'tools/portfolio_observer/daily.py'
        if(!(Test-Path -LiteralPath $exe)){throw 'Python windowless runtime missing'}
        & $settings.python -I -B -X utf8 $entry --check
        if($LASTEXITCODE -ne 0){throw 'Python validation failed'}
        $command=New-ScheduledTaskAction -WorkingDirectory $root -Execute $exe -Argument ('-I -B -X utf8 "'+$entry+'"')
        $trigger=New-ScheduledTaskTrigger -Daily -At '05:20'
        $principal=New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
        $options=New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 15) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
        Register-ScheduledTask -TaskName $job -Description 'MS275E independent read-only observation only. No orders, cancellations, transfers, or ledger writes.' -Action $command -Trigger $trigger -Principal $principal -Settings $options | Select-Object TaskName,State
        return
    }
    if($Action -eq 'Check'){Write-Output 'Read-only manifest verified';return}
    $module=if($Action -eq 'Daily'){'tools.portfolio_observer.daily'}else{'tools.portfolio_observer.observe'}
    & $settings.python -B -X utf8 -m $module
    if($LASTEXITCODE -ne 0){throw 'Independent observation blocked'}
}finally{Pop-Location}
