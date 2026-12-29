param(
    [switch]$Release,
    [switch]$Dev,
    [string]$Out = "target\bloodterm.exe",
    [string]$Entry = "bloodterm.main",
    [string]$Opt = "",
    [string]$Lto = "",
    [switch]$Upx
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\env.ps1"
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    # Size-first release defaults: -Oz + full LTO (~6.3 MB vs ~8.9 MB for plain --release).
    if ($Release) {
        if (-not $Opt) { $Opt = 'z' }
        if (-not $Lto) { $Lto = 'full' }
    }
    $bloodArgs = @('build', $Entry, '-o', $Out)
    if ($Release) { $bloodArgs += '--release' } elseif ($Dev) { $bloodArgs += '--dev' }
    if ($Opt) { $bloodArgs += @('--opt', $Opt) }
    if ($Lto) { $bloodArgs += @('--lto', $Lto) }
    & $env:BLOOD_BIN @bloodArgs
    $code = $LASTEXITCODE
    if ($code -ne 0) { exit $code }

    # Blood emits console-subsystem executables (PE subsystem 3). BloodTerm is a GUI app: a
    # console subsystem makes Explorer open a terminal window (and closing it kills the app).
    # Flip OptionalHeader.Subsystem to Windows GUI (2) so double-clicking opens only the window.
    $exePath = if ([System.IO.Path]::IsPathRooted($Out)) { $Out } else { Join-Path $root $Out }
    if ($exePath.EndsWith('.exe') -and (Test-Path -LiteralPath $exePath)) {
        $bytes = [System.IO.File]::ReadAllBytes($exePath)
        if ($bytes.Length -gt 0x40 -and $bytes[0] -eq 0x4D -and $bytes[1] -eq 0x5A) {
            $pe = [BitConverter]::ToInt32($bytes, 0x3C)
            $off = $pe + 24 + 68
            if ($off + 2 -le $bytes.Length) {
                $sub = [BitConverter]::ToUInt16($bytes, $off)
                if ($sub -eq 3) {
                    $bytes[$off] = 2
                    $bytes[$off + 1] = 0
                    [System.IO.File]::WriteAllBytes($exePath, $bytes)
                    Write-Host "patched PE subsystem -> Windows GUI (2): $exePath"
                } elseif ($sub -ne 2) {
                    Write-Warning "unexpected PE subsystem $sub in $exePath"
                }
            }
        }
        # Optional extra size cut: UPX packs the native binary ~3x smaller (e.g. 6.2 MB -> 2.2 MB).
        # Off by default because packed executables can trip antivirus heuristics; enable with -Upx.
        if ($Upx) {
            $upxExe = (Get-Command upx -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty Source)
            if (-not $upxExe) {
                Write-Warning "upx not found on PATH; skipping UPX packing"
            } else {
                & $upxExe --best --lzma $exePath | Out-Null
                if ($LASTEXITCODE -eq 0) {
                    $packed = (Get-Item -LiteralPath $exePath).Length
                    Write-Host "packed with UPX --best --lzma -> $packed bytes: $exePath"
                } else {
                    Write-Warning "UPX packing failed with exit code $LASTEXITCODE"
                }
            }
        }
    }
    exit $code
} finally {
    Pop-Location
}
