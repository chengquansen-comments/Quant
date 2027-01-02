param(
    [ValidateSet('Build','Read','Install','Check','Daily','Status','Remove','Now')]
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
    if($Action -eq 'Now'){
        $t=Get-ScheduledTask -TaskName $job
        $entry=Join-Path $root 'tools/portfolio_observer/daily.py'
        $exe=Join-Path (Split-Path -Parent $settings.python) 'pythonw.exe'
        if($t.State -ne 'Ready' -or $t.Actions.Count -ne 1 -or $t.Actions[0].Execute -ne $exe -or
            $t.Actions[0].WorkingDirectory -ne $root -or $t.Actions[0].Arguments -ne ('-I -B -X utf8 "'+$entry+'"')){
            throw 'Task is busy or binding changed'
        }
        $now=[DateTimeOffset]::Now
        if($now.Hour -eq 5 -and $now.Minute -in 19,20){throw 'Daily trigger has priority'}
        $id=$now.ToUnixTimeMilliseconds()
        $folder=Join-Path $out 'now'
        New-Item -ItemType Directory -Path $folder -Force | Out-Null
        $file=Join-Path $folder "request-$id.json"
        $result=Join-Path $folder "result-$id.json"
        @{requested_ms=$id;orders_enabled=$false}|ConvertTo-Json -Compress|Set-Content -LiteralPath $file -Encoding utf8 -NoNewline
        Start-ScheduledTask -TaskName $job
        $deadline=$now.AddMinutes(5)
        do {
            Start-Sleep -Seconds 2
            $info=Get-ScheduledTaskInfo -TaskName $job
            $started=[DateTimeOffset]$info.LastRunTime
            if($started -ge $now.AddSeconds(-2) -and (Get-ScheduledTask -TaskName $job).State -eq 'Ready'){break}
        }while([DateTimeOffset]::Now -lt $deadline)
        if($info.LastTaskResult -ne 0 -or !(Test-Path -LiteralPath $result)){throw "Immediate observation failed. Task result $($info.LastTaskResult)"}
        $r=Get-Content -Raw -Encoding utf8 -LiteralPath $result|ConvertFrom-Json
        if($r.status -ne 'RECORDED' -or $r.requested_ms -ne $id -or $r.orders_enabled -ne $false){throw 'Invalid receipt'}
        $receipt=Join-Path $folder "scheduler-$id.json"
        @{requested_ms=$id;start_ms=$started.ToUnixTimeMilliseconds();exit_code=$info.LastTaskResult;task=$job;proof=(Get-FileHash -LiteralPath $result).Hash.ToLowerInvariant()}|ConvertTo-Json -Compress|Set-Content -LiteralPath $receipt -Encoding utf8 -NoNewline
        Write-Output "Worker receipt verified. Triggered at $($started.ToString('o')). No orders."
        return
    }
    $module=if($Action -eq 'Daily'){'tools.portfolio_observer.daily'}else{'tools.portfolio_observer.observe'}
    & $settings.python -B -X utf8 -m $module
    if($LASTEXITCODE -ne 0){throw 'Independent observation blocked'}
}finally{Pop-Location}
