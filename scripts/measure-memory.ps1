# Launches target\bloodterm.exe (windowed), waits for its main window, lets the app settle,
# samples the memory of the process it started, then stops only that process.
#
# Samples: Get-Process WorkingSet64 + PrivateMemorySize64 and the perf-counter
# WorkingSetPrivate (Win32_PerfFormattedData_PerfProc_Process, matched by pid).
#
# Examples (run from anywhere; paths resolve against the repo root):
#   .\scripts\measure-memory.ps1                                   # default: --scene workspace, default env
#   .\scripts\measure-memory.ps1 -Env @{ BLOOD_UI_CLEARTYPE = '1' }    # compare ClearType atlas on
#   .\scripts\measure-memory.ps1 -Env @{ BLOODTERM_LOW_MEMORY = '1' }  # low-memory opt-in (WARP)
#   .\scripts\measure-memory.ps1 -Env @{ BLOOD_UI_CLEARTYPE = $null }  # unset for this launch
#   .\scripts\measure-memory.ps1 -LaunchArgs '--scene workspace' -SettleSeconds 10
#   .\scripts\measure-memory.ps1 -LaunchArgs '--scene workspace' -KeepOpen
#
# -Env (alias -EnvVars) entries apply only to the launched child process; the caller's
# environment is never modified. A $null or empty-string value removes that variable from
# the child's environment (so the app's built-in default applies). Any other value is set
# verbatim (stringified). PowerShell 5.1 compatible.
param(
    [string]$LaunchArgs = '--scene workspace',
    [Alias('Settle')]
    [double]$SettleSeconds = 6,
    [int]$StartupTimeoutSeconds = 20,
    [Alias('Env')]
    [hashtable]$EnvVars = @{},
    [string]$Exe = '',
    [switch]$KeepOpen
)
$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
if (-not $Exe) {
    $Exe = Join-Path $root 'target\bloodterm.exe'
} elseif (-not [System.IO.Path]::IsPathRooted($Exe)) {
    $Exe = Join-Path $root $Exe
}
if (-not (Test-Path -LiteralPath $Exe)) {
    throw "app not found: $Exe (build first: scripts\build.ps1 -Release)"
}

$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = $Exe
$psi.Arguments = $LaunchArgs
$psi.WorkingDirectory = $root
$psi.UseShellExecute = $false
$psi.CreateNoWindow = $false
foreach ($k in @($EnvVars.Keys)) {
    $name = [string]$k
    $val = $EnvVars[$k]
    if ($null -eq $val -or [string]$val -eq '') {
        if ($psi.EnvironmentVariables.ContainsKey($name)) { $psi.EnvironmentVariables.Remove($name) }
    } else {
        $psi.EnvironmentVariables[$name] = [string]$val
    }
}

$p = $null
try {
    $p = [System.Diagnostics.Process]::Start($psi)
    $pidSpawned = $p.Id
    Write-Host "launched pid=$pidSpawned args='$LaunchArgs' exe=$Exe"
    if ($EnvVars.Count -gt 0) {
        $parts = @()
        foreach ($k in @($EnvVars.Keys)) {
            $v = $EnvVars[$k]
            if ($null -eq $v -or [string]$v -eq '') { $parts += "$k=<unset>" } else { $parts += "$k=$v" }
        }
        $sorted = @($parts | Sort-Object)
        Write-Host ("env overrides: " + ($sorted -join ' '))
    } else {
        Write-Host 'env overrides: (none; app defaults apply)'
    }

    # Wait for the main window (or an early exit), bounded by StartupTimeoutSeconds.
    $deadline = (Get-Date).AddSeconds($StartupTimeoutSeconds)
    $windowSeen = $false
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Milliseconds 150
        $p.Refresh()
        if ($p.HasExited) { break }
        if ($p.MainWindowHandle -ne [IntPtr]::Zero) { $windowSeen = $true; break }
    }
    $p.Refresh()
    if ($p.HasExited) {
        Write-Host "process exited before sampling (exit code $($p.ExitCode))"
        exit 1
    }
    if (-not $windowSeen) {
        throw "no main window within $StartupTimeoutSeconds s (pid=$pidSpawned); not sampling"
    }

    # Let rendering/allocations settle, then sample this pid only.
    if ($SettleSeconds -gt 0) { Start-Sleep -Milliseconds ([int][math]::Round($SettleSeconds * 1000)) }
    $p.Refresh()
    if ($p.HasExited) {
        Write-Host "process exited during settle (exit code $($p.ExitCode))"
        exit 1
    }
    $ws = $p.WorkingSet64
    $priv = $p.PrivateMemorySize64

    $wsp = $null
    $wspNote = ''
    try {
        $cim = Get-CimInstance -ClassName Win32_PerfFormattedData_PerfProc_Process -Filter "IDProcess=$pidSpawned" -ErrorAction Stop
        $row = @($cim) | Where-Object { $_.IDProcess -eq $pidSpawned } | Select-Object -First 1
        if ($null -ne $row -and $null -ne $row.WorkingSetPrivate) {
            $wsp = [double]$row.WorkingSetPrivate
        } else {
            $wspNote = ' (no matching perf row)'
        }
    } catch {
        $wspNote = " (perf counter query failed: $($_.Exception.Message))"
    }

    Write-Host ("pid={0} settle={1}s" -f $pidSpawned, $SettleSeconds)
    Write-Host ("  WorkingSet64        : {0,8:N1} MB ({1} bytes)" -f ($ws / 1MB), $ws)
    Write-Host ("  PrivateMemorySize64 : {0,8:N1} MB ({1} bytes)" -f ($priv / 1MB), $priv)
    if ($null -ne $wsp) {
        Write-Host ("  WorkingSetPrivate   : {0,8:N1} MB ({1} bytes)" -f ($wsp / 1MB), [int64]$wsp)
    } else {
        Write-Host ("  WorkingSetPrivate   : n/a{0}" -f $wspNote)
    }
} finally {
    if ($null -ne $p) {
        if ($KeepOpen) {
            if (-not $p.HasExited) { Write-Host "left running: pid=$($p.Id) (close it manually)" }
        } else {
            try {
                if (-not $p.HasExited) {
                    $p.Kill()
                    if (-not $p.WaitForExit(5000)) {
                        Write-Host "warning: pid=$($p.Id) did not exit within 5s of Kill()"
                    }
                }
            } catch {
                Write-Host "warning: could not stop pid=$($p.Id): $($_.Exception.Message)"
            }
        }
    }
}
