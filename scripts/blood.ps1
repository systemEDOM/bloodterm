param([Parameter(ValueFromRemainingArguments = $true)][string[]]$BloodArgs)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\env.ps1"
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    & $env:BLOOD_BIN @BloodArgs
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
