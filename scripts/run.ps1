param([Parameter(ValueFromRemainingArguments = $true)][string[]]$AppArgs)
$ErrorActionPreference = 'Stop'
$exe = Join-Path (Split-Path -Parent $PSScriptRoot) 'target\bloodterm.exe'
if (-not (Test-Path $exe)) { throw "target\bloodterm.exe not found; run scripts\build.ps1 first" }
& $exe @AppArgs
exit $LASTEXITCODE
