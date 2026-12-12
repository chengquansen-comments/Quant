param([Parameter(Mandatory=$true)][string]$Source)
$ErrorActionPreference = 'Stop'
$tokens = $null
$errors = $null
$syntax = [System.Management.Automation.Language.Parser]::ParseFile($Source, [ref]$tokens, [ref]$errors)
if ($errors.Count) { throw ($errors | Out-String) }
$stmts = $syntax.EndBlock.Statements
$install = $stmts | Where-Object {$_.Extent.Text.StartsWith('if ($InstallLogon)')}
if (@($install).Count -ne 1) { throw 'Missing installer branch' }
$assignment = $install.Clauses[0].Item2.Statements[0].Extent.Text
if ($assignment -cne '$opsShell = Join-Path $env:SystemRoot ''System32\WindowsPowerShell\v1.0\powershell.exe''') { throw 'Stable shell check failed' }
$exe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
if ($exe -ne (Get-Process -Id $PID).Path -or -not (Test-Path -LiteralPath $exe -PathType Leaf)) { throw 'Host is not the selected stable interpreter' }
"Windows PowerShell $($PSVersionTable.PSVersion) parsed candidate without executing it"
"Installer-only stable executable resolves on this host"
