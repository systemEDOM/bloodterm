# Local Blood toolchain environment for BloodTerm.
# Dot-source this file (or use scripts\blood.ps1) before running `blood`.
# Blood 0.0.26 toolchain (official ui/ui.app/vt packages are fetched via .Blood deps).
$BloodTool = 'C:\Users\edom_\BloodProjects\bloodshot\v0.0.26'
$BloodWin = 'C:\Users\edom_\BloodProjects\bloodshot\repo\target\win'
$ClangBin = 'C:\Users\edom_\BloodProjects\bloodshot\tools\llvm\clang+llvm-23.1.7-x86_64-pc-windows-msvc\bin'
$Crt = 'C:\Users\edom_\BloodProjects\bloodshot\tools\xwin\splat\crt'
$Sdk = 'C:\Users\edom_\BloodProjects\bloodshot\tools\xwin\splat\sdk'
if ((";$env:PATH;").IndexOf(";$ClangBin;", [System.StringComparison]::OrdinalIgnoreCase) -lt 0) { $env:PATH = "$ClangBin;$env:PATH" }
if ((";$env:PATH;").IndexOf(";$BloodTool\bin;", [System.StringComparison]::OrdinalIgnoreCase) -lt 0) { $env:PATH = "$BloodTool\bin;$env:PATH" }
$env:BLOOD_BIN = "$BloodTool\bin\blood.exe"
$env:BLOOD_STD_STORE = "$BloodTool\share\blood\std-store"
if (-not $env:BLOOD_CC) { $env:BLOOD_CC = "$ClangBin\clang.exe" }
$env:CC = "$ClangBin\clang.exe"
$env:CXX = "$ClangBin\clang++.exe"
$env:INCLUDE = "$BloodWin\include;$Crt\include;$Sdk\include\ucrt;$Sdk\include\um;$Sdk\include\shared;$Sdk\include\winrt"
$env:LIB = "$BloodWin\lib;$Crt\lib\x64;$Sdk\lib\ucrt\x64;$Sdk\lib\um\x64"
$env:CPATH = "$BloodWin\include"
$env:LIBRARY_PATH = "$BloodWin\lib"
$env:WGPU_HOME = "$BloodWin"
