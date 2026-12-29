# Blood toolchain environment for BloodTerm.
# Dot-source this file (or use scripts\blood.ps1 / scripts\build.ps1) before running `blood`.
#
# Toolchain resolution order:
#   1. $env:BLOOD_TOOLCHAIN_DIR — an install root containing bin\blood.exe (CI / custom installs),
#   2. the local dev toolchain C:\Users\edom_\BloodProjects\bloodshot\v0.0.26 (this machine),
#   3. the official per-user Windows installer location %LOCALAPPDATA%\Programs\Blood.
# The local dev LLVM / xwin header overrides below only apply when that dev tree exists; on other
# machines (e.g. GitHub Actions windows runners with LLVM + MSVC) the caller's compiler environment
# is left untouched.

$localTool = 'C:\Users\edom_\BloodProjects\bloodshot\v0.0.26'
$userTool = if ($env:LOCALAPPDATA) { Join-Path $env:LOCALAPPDATA 'Programs\Blood' } else { '' }
$tool = ''
if ($env:BLOOD_TOOLCHAIN_DIR -and (Test-Path -LiteralPath (Join-Path $env:BLOOD_TOOLCHAIN_DIR 'bin\blood.exe'))) {
    $tool = $env:BLOOD_TOOLCHAIN_DIR
} elseif (Test-Path -LiteralPath (Join-Path $localTool 'bin\blood.exe')) {
    $tool = $localTool
} elseif ($userTool -and (Test-Path -LiteralPath (Join-Path $userTool 'bin\blood.exe'))) {
    $tool = $userTool
}

if ($tool) {
    $bloodBin = Join-Path $tool 'bin'
    if ((";$env:PATH;").IndexOf(";$bloodBin;", [System.StringComparison]::OrdinalIgnoreCase) -lt 0) {
        $env:PATH = "$bloodBin;$env:PATH"
    }
    $env:BLOOD_BIN = Join-Path $bloodBin 'blood.exe'
    $store = Join-Path $tool 'share\blood\std-store'
    if (Test-Path -LiteralPath $store) {
        $env:BLOOD_STD_STORE = $store
    } elseif ($env:BLOOD_STD_STORE -and -not (Test-Path -LiteralPath $env:BLOOD_STD_STORE)) {
        Remove-Item Env:\BLOOD_STD_STORE -ErrorAction SilentlyContinue
    }
}

# Local dev toolchain extras (portable LLVM + xwin CRT/SDK headers and libs).
$BloodWin = 'C:\Users\edom_\BloodProjects\bloodshot\repo\target\win'
$ClangBin = 'C:\Users\edom_\BloodProjects\bloodshot\tools\llvm\clang+llvm-23.1.7-x86_64-pc-windows-msvc\bin'
$Crt = 'C:\Users\edom_\BloodProjects\bloodshot\tools\xwin\splat\crt'
$Sdk = 'C:\Users\edom_\BloodProjects\bloodshot\tools\xwin\splat\sdk'
$localClang = Join-Path $ClangBin 'clang.exe'
if (Test-Path -LiteralPath $localClang) {
    if ((";$env:PATH;").IndexOf(";$ClangBin;", [System.StringComparison]::OrdinalIgnoreCase) -lt 0) {
        $env:PATH = "$ClangBin;$env:PATH"
    }
    if (-not $env:BLOOD_CC) { $env:BLOOD_CC = $localClang }
    $env:CC = $localClang
    $env:CXX = Join-Path $ClangBin 'clang++.exe'
}
if ((Test-Path -LiteralPath (Join-Path $BloodWin 'include')) -and
    (Test-Path -LiteralPath (Join-Path $Crt 'include')) -and
    (Test-Path -LiteralPath (Join-Path $Sdk 'include\ucrt'))) {
    $env:INCLUDE = "$BloodWin\include;$Crt\include;$Sdk\include\ucrt;$Sdk\include\um;$Sdk\include\shared;$Sdk\include\winrt"
    $env:LIB = "$BloodWin\lib;$Crt\lib\x64;$Sdk\lib\ucrt\x64;$Sdk\lib\um\x64"
    $env:CPATH = "$BloodWin\include"
    $env:LIBRARY_PATH = "$BloodWin\lib"
    $env:WGPU_HOME = "$BloodWin"
}
