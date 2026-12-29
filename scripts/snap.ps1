# Launches target\bloodterm.exe, waits, captures its window into an image, then stops it.
param(
    [string]$Out = "target\shots\shot.png",
    [int]$WaitMs = 2500,
    [string]$AppArgs = "",
    [switch]$KeepOpen
)
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class RTShot {
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out RECT rect);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr hWnd, IntPtr after, int X, int Y, int cx, int cy, uint flags);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint pid);
    [DllImport("user32.dll")] public static extern bool AttachThreadInput(uint a, uint b, bool attach);
    [DllImport("kernel32.dll")] public static extern uint GetCurrentThreadId();
}
"@
[RTShot]::SetProcessDPIAware() | Out-Null
$root = Split-Path -Parent $PSScriptRoot
$exe = Join-Path $root 'target\bloodterm.exe'
if (-not (Test-Path $exe)) { throw "target\bloodterm.exe not found" }
$outPath = if ([System.IO.Path]::IsPathRooted($Out)) { $Out } else { Join-Path $root $Out }
New-Item -ItemType Directory -Force (Split-Path -Parent $outPath) | Out-Null
$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = $exe
$psi.Arguments = $AppArgs
$psi.WorkingDirectory = $root
$p = [System.Diagnostics.Process]::Start($psi)
$deadline = (Get-Date).AddMilliseconds($WaitMs + 8000)
while ((Get-Date) -lt $deadline) {
    Start-Sleep -Milliseconds 200
    $p.Refresh()
    if ($p.HasExited) { break }
    if ($p.MainWindowHandle -ne 0) { break }
}
Start-Sleep -Milliseconds $WaitMs
$p.Refresh()
if ($p.HasExited) { Write-Host "exited code=$($p.ExitCode)"; exit 1 }
$h = $p.MainWindowHandle
[RTShot]::ShowWindow($h, 5) | Out-Null
$fg = [RTShot]::GetForegroundWindow()
$fgt = [RTShot]::GetWindowThreadProcessId($fg, [ref]0)
$cur = [RTShot]::GetCurrentThreadId()
[RTShot]::AttachThreadInput($cur, $fgt, $true) | Out-Null
[RTShot]::SetWindowPos($h, [IntPtr](-1), 0, 0, 0, 0, 0x0003) | Out-Null
[RTShot]::SetForegroundWindow($h) | Out-Null
[RTShot]::AttachThreadInput($cur, $fgt, $false) | Out-Null
Start-Sleep -Milliseconds 700
$r = New-Object RTShot+RECT
[RTShot]::GetWindowRect($h, [ref]$r) | Out-Null
$w = $r.Right - $r.Left; $hh = $r.Bottom - $r.Top
$bmp = New-Object System.Drawing.Bitmap $w, $hh
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($r.Left, $r.Top, 0, 0, $bmp.Size)
$bmp.Save($outPath, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
Write-Host "saved $outPath ($w x $hh) title=$($p.MainWindowTitle)"
if (-not $KeepOpen) { try { $p.Kill() } catch {} } else { Write-Host "pid=$($p.Id)" }
