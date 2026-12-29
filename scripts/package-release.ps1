#requires -Version 5.1
<#
.SYNOPSIS
Packages BloodTerm release assets into dist\ and writes (and optionally signs) SHA256SUMS.txt.

.DESCRIPTION
Painless release packaging for the in-app updater contract (docs/UPDATER.md):

  1. Builds the Release executable with scripts\build.ps1 -Release (unless -SkipBuild).
  2. Copies target\bloodterm.exe to:
       dist\bloodterm-<version>-windows-x64-updater-payload.bin   (in-app updater payload)
       dist\BloodTerm-<version>-x64.exe                           (manual single-file download)
  3. Runs `python scripts\sign-release.py manifest dist <payload> <manual>` to write
     dist\SHA256SUMS.txt (LF lines "<64 lowercase hex>  <basename>").
  4. When BLOODTERM_UPDATE_SIGNING_KEY (or the UPDATE_SIGNING_KEY fallback) is set, signs the
     manifest with `python scripts\sign-release.py sign dist\SHA256SUMS.txt` (the signer refuses
     any seed that does not derive the embedded release public key) and verifies the result with
     `python scripts\sign-release.py verify`. The seed is never printed, logged or written here.
  5. Prints the produced files with sizes; exits non-zero on any failure.

.PARAMETER Version
Release version as MAJOR.MINOR.PATCH (no leading "v", no leading zeros). Defaults to 0.2.2,
matching package.blood.

.PARAMETER SkipBuild
Reuse the existing target\bloodterm.exe instead of running scripts\build.ps1 -Release.

.EXAMPLE
$env:BLOODTERM_UPDATE_SIGNING_KEY = '<43-char unpadded base64url Ed25519 seed>'
.\scripts\package-release.ps1 -Version 0.2.2
Remove-Item Env:\BLOODTERM_UPDATE_SIGNING_KEY

.EXAMPLE
.\scripts\package-release.ps1 -SkipBuild
#>
param(
    [string]$Version = "0.2.2",
    [switch]$SkipBuild
)

$ErrorActionPreference = 'Stop'
$scriptRoot = $PSScriptRoot
$root = Split-Path -Parent $scriptRoot

function Fail([string]$Message, [int]$Code = 1) {
    [Console]::Error.WriteLine("package-release: $Message")
    exit $Code
}

function Resolve-Python {
    $cmd = Get-Command python -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $cmd) {
        $cmd = Get-Command python3 -ErrorAction SilentlyContinue | Select-Object -First 1
    }
    if (-not $cmd) {
        Fail "python was not found on PATH (needed for SHA256SUMS.txt / signing)"
    }
    return $cmd.Source
}

if ($Version -notmatch '^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$') {
    Fail "Version must be MAJOR.MINOR.PATCH without leading zeros or a 'v' prefix: '$Version'" 2
}

Push-Location $root
try {
    if (-not $SkipBuild) {
        $buildScript = Join-Path $scriptRoot 'build.ps1'
        & $buildScript -Release
        $buildCode = $LASTEXITCODE
        if ($buildCode -ne 0) {
            Fail "build.ps1 -Release failed with exit code $buildCode" $buildCode
        }
    }

    $exe = Join-Path $root 'target\bloodterm.exe'
    if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) {
        Fail "built executable not found: $exe (run without -SkipBuild, or run scripts\build.ps1 -Release first)"
    }

    $dist = Join-Path $root 'dist'
    New-Item -ItemType Directory -Force -Path $dist | Out-Null

    $payloadName = "bloodterm-$Version-windows-x64-updater-payload.bin"
    $manualName = "BloodTerm-$Version-x64.exe"
    $payload = Join-Path $dist $payloadName
    $manual = Join-Path $dist $manualName
    $manifestPath = Join-Path $dist 'SHA256SUMS.txt'
    $sigPath = Join-Path $dist 'SHA256SUMS.txt.sig'

    Copy-Item -LiteralPath $exe -Destination $payload -Force
    Copy-Item -LiteralPath $exe -Destination $manual -Force
    # Drop a signature from an earlier run so a failed sign/verify never leaves it beside a fresh manifest.
    if (Test-Path -LiteralPath $sigPath) {
        Remove-Item -LiteralPath $sigPath -Force
    }

    $python = Resolve-Python
    $signer = Join-Path $scriptRoot 'sign-release.py'
    if (-not (Test-Path -LiteralPath $signer -PathType Leaf)) {
        Fail "signing script not found: $signer"
    }

    & $python $signer manifest $dist $payload $manual
    $manifestCode = $LASTEXITCODE
    if ($manifestCode -ne 0) {
        Fail "sign-release.py manifest failed with exit code $manifestCode" $manifestCode
    }

    $primarySeed = $env:BLOODTERM_UPDATE_SIGNING_KEY
    $fallbackSeed = $env:UPDATE_SIGNING_KEY
    $hasSeed = (-not [string]::IsNullOrWhiteSpace($primarySeed)) -or (-not [string]::IsNullOrWhiteSpace($fallbackSeed))
    if ($hasSeed) {
        & $python $signer sign $manifestPath $sigPath
        $signCode = $LASTEXITCODE
        if ($signCode -ne 0) {
            if (Test-Path -LiteralPath $sigPath) {
                Remove-Item -LiteralPath $sigPath -Force
            }
            Fail "sign-release.py sign failed with exit code $signCode (the seed must derive the embedded release public key)" $signCode
        }
        & $python $signer verify $manifestPath $sigPath
        $verifyCode = $LASTEXITCODE
        if ($verifyCode -ne 0) {
            if (Test-Path -LiteralPath $sigPath) {
                Remove-Item -LiteralPath $sigPath -Force
            }
            Fail "sign-release.py verify failed with exit code $verifyCode" $verifyCode
        }
    } else {
        Write-Host "BLOODTERM_UPDATE_SIGNING_KEY / UPDATE_SIGNING_KEY not set: wrote unsigned SHA256SUMS.txt (no .sig). Set the offline release seed and re-run to sign."
    }

    Write-Host ""
    Write-Host "Release assets in dist:"
    foreach ($candidate in @($payload, $manual, $manifestPath, $sigPath)) {
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            $item = Get-Item -LiteralPath $candidate
            $rel = $item.FullName.Substring($root.Length + 1)
            Write-Host ("  {0,-66} {1,10} bytes" -f $rel, $item.Length)
        }
    }
} finally {
    Pop-Location
}
exit 0
