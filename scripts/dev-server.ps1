# Starts the Rust synthetic SSH/SFTP dev_server for Blood integration tests.
# Writes its banner to %TEMP%\opencode\devserver.out (the path integration tests read).
# Uses Win32_Process.Create so the server is detached and never holds the caller's stdout pipe.
param(
    [int]$Port = 2222,
    [string]$Exe = "C:\Users\edom_\RustProjects\rustyterm\target\debug\examples\dev_server.exe"
)
$ErrorActionPreference = 'Stop'
$outDir = Join-Path $env:TEMP 'opencode'
New-Item -ItemType Directory -Force $outDir | Out-Null
$out = Join-Path $outDir 'devserver.out'
$err = Join-Path $outDir 'devserver.err'
if (-not (Test-Path $Exe)) { throw "dev_server.exe not found at $Exe (build it from RustProjects\rustyterm with: cargo build -p rustyterm-ssh --features testing --example dev_server)" }
Get-Process dev_server -ErrorAction SilentlyContinue | Stop-Process -Force
Remove-Item $out,$err -ErrorAction SilentlyContinue
$cmdLine = "cmd.exe /c `"set DEV_SSH_PORT=$Port&& `"$Exe`" > `"$out`" 2> `"$err`"`""
$res = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmdLine }
if ($res.ReturnValue -ne 0) { throw "Win32_Process.Create failed ($($res.ReturnValue))" }
$serverPid = 0
$deadline = (Get-Date).AddSeconds(12)
while ((Get-Date) -lt $deadline) {
    Start-Sleep -Milliseconds 200
    if ((Test-Path $out) -and (Select-String -Path $out -Pattern '^READY' -Quiet)) { break }
}
$srv = Get-Process dev_server -ErrorAction SilentlyContinue | Select-Object -First 1
if ($srv) { $serverPid = $srv.Id }
Write-Host "dev_server pid=$serverPid listening on 127.0.0.1:$Port; banner: $out"
Get-Content $out -ErrorAction SilentlyContinue | Select-Object -First 4
