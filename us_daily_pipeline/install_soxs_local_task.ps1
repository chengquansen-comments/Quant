# Register a Windows-local scheduled task. No GitHub runner or hosted Actions.
# Default 08:00 in the COMPUTER's local timezone; adjust -At to suit your timezone.
param(
    [string]$At = '08:00',
    [string]$TaskName = 'Quant-SOXS-SIP-Daily'
)
$ErrorActionPreference = 'Stop'
if ($At -notmatch '^([01][0-9]|2[0-3]):[0-5][0-9]$') {
    throw 'TIME_FORMAT_MUST_BE_HH_MM'
}
$runner = Join-Path $PSScriptRoot 'run_soxs_local.ps1'
if (-not (Test-Path $runner)) { throw 'SOXS_LOCAL_RUNNER_MISSING' }
$time = [datetime]::ParseExact($At, 'HH:mm', [Globalization.CultureInfo]::InvariantCulture)
$argument = '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + $runner + '"'
$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $argument -WorkingDirectory (Split-Path -Parent $PSScriptRoot)
$trigger = New-ScheduledTaskTrigger -Daily -At $time
$user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 45)
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
Write-Host "SOXS_LOCAL_TASK_REGISTERED name=$TaskName time=$At computer_timezone=$([TimeZoneInfo]::Local.Id) user=$user"
Write-Host "Task uses the current Windows user's environment credentials and runs only when that user is logged on."
