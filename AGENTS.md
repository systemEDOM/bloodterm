# AGENTS.md

## Project
- BloodTerm is a local-first desktop terminal app written 100% in Blood. It is Windows-only today: pure-Blood Win32 FFI platform layer, PE32+ x86-64 Windows GUI target (`target\bloodterm.exe`).
- `BUILD.md` is the reference for build, check/test, captures and release packaging; `UI_ARCHITECTURE.md` documents the UI.

## Stack and toolchain
- Blood 0.0.26, single app package (`package.blood`, dependency pins in `package.lock`, workspace in `workspace.blood`).
- CI runs on `windows-latest` with MSVC + LLVM. `scripts\env.ps1` resolves the toolchain (`BLOOD_TOOLCHAIN_DIR` in CI, local dev tree, or per-user install) and sets `BLOOD_BIN`.

## Commands (Windows / PowerShell, from the repo root)
```powershell
. .\scripts\env.ps1
& $env:BLOOD_BIN pkg fetch
& $env:BLOOD_BIN check --offline
$env:BLOOD_NO_VERDICT_CACHE = '1'; & $env:BLOOD_BIN test --offline
```

- Build/package release: `.\scripts\package-release.ps1 -Version <x.y.z>` — requires the signing secret (`UPDATE_SIGNING_KEY` exported as `BLOODTERM_UPDATE_SIGNING_KEY`); CI/release only.
- Some SSH tests are gated on the synthetic dev server (`scripts\dev-server.ps1`); they no-op without its banner. See `BUILD.md`.

## CI and release
- `.github/workflows/ci.yml`: runs `pkg fetch`, `check --offline` and `test --offline` on pull requests, pushes to `main` and `workflow_dispatch` (no packaging, no signing, no release).
- `.github/workflows/release.yml`: only on tags `v*` (build, package, sign and publish a GitHub release) or `workflow_dispatch` (artifacts only, no release).

## Release rules
- Do not create or push `v*` tags, and do not publish releases, without an explicit request.
- Keep versions in sync: `version:` in `package.blood`, `APP_VERSION` in `src/updater/updater.blood` and `REP_SET_VERSION` in `src/ui/overlays/settings.blood` (the Release workflow validates these; see the version bump checklist in `BUILD.md`).
- Do not touch secrets, signing logic or the publish steps of `release.yml` without approval.

## Git rules
- Work on a feature branch and open a pull request; wait for CI (`.github/workflows/ci.yml`) before merging.
- Never push directly to `main` unless the user explicitly asks for it.
