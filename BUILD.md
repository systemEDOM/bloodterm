# Building BloodTerm

`target\bloodterm.exe` is a single self-contained PE32+ x86-64 Windows executable (PE optional-header
magic `0x020B`, machine `0x8664`) built by the Blood **0.0.26** compiler from entry
`bloodterm.main` (`src/main.blood`, package `bloodterm`, `package.blood`). The project is **pure
`.blood`**: **192 `.blood` files / 63,263 lines** (including tests), no `.c`/`.h` sources, no
`vendor/` folder and no C compiler step. The direct official Blood packages (6: `ui`, `ui.app`,
`color`, `motion`, `vt`, `bsqlite`) are fetched from the registry through `.Blood` dependencies in
`package.blood` and pinned in `package.lock` (**13 verified deps** in total, including transitive
ones: `abi`, `bsqlite`, `color`, `gpu`, `motion`, `ui`, `ui.app`, `ui.authority`, `ui.doc`,
`ui.handoff`, `ui.render_plan`, `ui.tokens`, `vt`). `vt` is a direct dependency for the live
terminal emulator (re-added when live SSH tabs landed; it is not a legacy dependency).

The platform layer (`src/platform/win.blood`, `extern service WinSys`) is pure-Blood Win32 FFI:
**35 exact symbols** plus `ffi.windows: Link { libs: ["dwmapi", "advapi32", "user32", "comdlg32"] }`
(kernel32 implicit) declared in `package.blood`. Compared with the earlier FFI list it adds
`GetCurrentProcess`, `K32EmptyWorkingSet` (working-set trim on minimize), `IsIconic` (minimize poll)
and `GetSaveFileNameW` (native `.bloodterm` Save dialog), on top of the credential, clipboard, DWM,
environment, heap, window and RtlMoveMemory/RtlZeroMemory symbols. `comdlg32` was added to the link
libs for the Save dialog. The manifest `windows: Windows { icon: "assets/icon.ico", product,
description, company, copyright }` embeds icon group 1 (`ui`'s window class loads resource id 1)
and the PE `VERSIONINFO` (file/product version `0.2.2`).

The toolchain is resolved by `scripts\env.ps1` in this order: (1) `$env:BLOOD_TOOLCHAIN_DIR`
(install root containing `bin\blood.exe`; used by CI and custom installs), (2) the local dev
toolchain `C:\Users\edom_\BloodProjects\bloodshot\v0.0.26` (this machine), (3)
`%LOCALAPPDATA%\Programs\Blood` (official per-user installer). It sets `BLOOD_BIN` and
`BLOOD_STD_STORE` from the resolved root. On the dev machine only (when that tree exists), Clang
23 and the xwin CRT/SDK headers/libs from the older `bloodshot\repo\target\win` and
`bloodshot\tools` paths are added (`PATH`, `CC`/`CXX`/`BLOOD_CC`, `INCLUDE`/`LIB`, `CPATH`,
`LIBRARY_PATH`, `WGPU_HOME`); on other machines (e.g. GitHub Actions Windows runners with MSVC +
LLVM) the caller's compiler environment is left untouched, which is what makes the Release
workflow portable. The offline package cache lives at `%LOCALAPPDATA%\blood\cache\v1\pkgs`; the
first `blood pkg lock`/build after a dependency change needs network, after which `--offline`
works. Fonts are **not** embedded: `fonts_base()` loads the
7 Montserrat / JetBrains Mono faces at runtime from `assets\fonts\` (cwd-relative, then
`..\assets\fonts\`, then the absolute `C:\Users\edom_\BloodProjects\bloodterm\assets\fonts\`
fallback). All 7 faces are genuinely used.

This file is the reference for target generation, headless capture, verification, memory
measurement and release packaging; the README keeps only the short quick start.

## Single app: the replica (live by default)

`src/main.blood` calls `win_prepare_env()` (process-local RAM env defaults), reads `std.os.args()`
and always runs the replica (`run_rep(args)`); the legacy app, `run_legacy` and `--legacy` were
removed on 2026-12-28.

Backend selection happens before the window opens (`src/app/args.blood`):

| Invocation | Backend | Notes |
|---|---|---|
| No arguments (normal launch) | **Live** (`rep_live_boot`) | Real vault at `BLOODTERM_DATA_DIR` or `%LOCALAPPDATA%\BloodTerm`; Onboarding when no vault exists, otherwise Locked. A headless no-arg run shows the replica "Vault is locked" screen. |
| `--scene NAME` | **Demo** + scene | Applies one of the 33 scenes; a scene wins over `--demo` / `--replica` / `--replica-live` / `--live` on the same command line. |
| `--demo` | **Demo** | Default demo workspace, no scene applied. |
| `--replica` | **Demo** | Default demo workspace (compatibility alias of `--demo`). |
| `--replica-live` / `--live` | **Live** | Compatibility no-ops: live is already the default. |
| `--list-scenes` | none (prints and exits) | Prints the 33 scene names, one per line, exit 0. |
| `--headless-render <png> [--frames N]` | **Live** unless a demo flag/scene is present | Engine still capture; pair with `--frames N` (recipe `--frames 4`). |
| `--snap <path>` | **Live** unless a demo flag/scene is present | App-level `snap = true` alias only; the v0.0.26 engine ignores it and writes no PNG. |
| `--size WxH` | same as above | Parsed into `s.width`/`s.height`; window spec logical `initial_size` (min 960x600). |
| `--scale N` | same as above | Parsed and discarded; no effect (headless capture stays 2x). |
| `--frames N` | engine flag | Still-capture tick/frame budget; required with `--headless-render`. |
| `--legacy` | **Removed** | No longer recognized (unknown arguments are ignored, so the app boots live). |

`target\bloodterm.exe` is always the same binary, and the PE `OptionalHeader.Subsystem` is Windows
GUI (2), so no console window opens.

## Current target (verified 2026-12-29)

| Property | Value |
|---|---|
| Path | `target\bloodterm.exe` (only file in `target\`) |
| Size | **7,332,864 B** (~6.99 MiB) |
| Format | PE32+ x86-64, subsystem **2** (Windows GUI), `VERSIONINFO` 0.2.2 (BloodTerm), icon group 1 from `assets/icon.ico` |
| Produced by | `scripts\build.ps1 -Release` (`blood build bloodterm.main --release --opt z --lto full`, then PE subsystem patch 3 -> 2) |
| Build time | ~74 s warm, ~107 s cold |
| Dependencies | 6 direct `.Blood` deps (`ui`, `ui.app`, `color`, `motion`, `vt`, `bsqlite`); `package.lock` resolves 13 verified deps |
| Headless scene capture | `--scene NAME --headless-render <png> --frames 4` -> exit 0, 2560x1600 RGBA PNG (silent by default) |
| Scene verification | `python scripts\verify_scenes.py --frames 4` -> 33/33 captured OK, 33/33 compare OK, pooled >tol8 99.9818% (134,060,385 / 134,084,784), pooled >tol48 43.6130% (expected colour diffs) |
| Tests | **212/212** (`blood test --offline`, `BLOOD_NO_VERDICT_CACHE=1`, with the synthetic dev server running): 45 test files |

Older figures (the earlier two-app builds, P0.5 sizes, dev-build sizes, `--legacy`, the removed
`--snap`/`--headless-still` capture flags) are historical; the README's historical notes keep them
qualitatively, and no older number should be quoted as current. Optional `-Upx` packing exists but
is not kept in `target\` by default.

## Build modes (run from repo root)

### 1. Release native (recommended)

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -Release
```

Runs `blood build bloodterm.main -o target\bloodterm.exe --release --opt z --lto full`, then
rewrites `OptionalHeader.Subsystem` from 3 (console, what Blood emits) to 2 (Windows GUI) in place
and prints `patched PE subsystem -> Windows GUI (2): ...`. Double-clicking the result opens only the
BloodTerm window. Measured: **7,332,864 B** (~6.99 MiB), ~74 s warm build / ~107 s cold build.
Rebuilds are not byte-reproducible (hashes differ), but the size matches.

### 2. Custom output, entry, opt/LTO

```powershell
# build somewhere else (does not touch target\bloodterm.exe)
powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -Release -Out "$env:TEMP\opencode\bt.exe"

# custom size/speed trade-off
powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -Release -Out target\bt-speed.exe -Opt 3 -Lto off

# plain debug-profile binary
powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -Dev -Out "$env:TEMP\opencode\bt-dev.exe"
```

| Parameter | Default | Effect |
|---|---|---|
| `-Release` | off | Adds `--release`; if `-Opt`/`-Lto` are not given, defaults them to `z` / `full`. Wins over `-Dev` if both are passed. |
| `-Dev` | off | Adds `--dev` (no release flag, no opt/LTO unless you pass them). |
| `-Out <path>` | `target\bloodterm.exe` | Passed as `-o`. Relative paths resolve from the repo root; absolute paths are used as is. |
| `-Entry <name>` | `bloodterm.main` | Entry passed to `blood build`. |
| `-Opt <0\|1\|2\|3\|s\|z>` | `""` (`z` with `-Release`) | Passed as `--opt` when non-empty. |
| `-Lto <off\|thin\|full>` | `""` (`full` with `-Release`) | Passed as `--lto` when non-empty. |
| `-Upx` | off | Runs `upx --best --lzma <exe>` after the subsystem patch (see below). |

Notes:

- The subsystem patch only runs when the output path ends in `.exe` (lowercase) and the file starts
  with `MZ`; a non-`.exe` output keeps Blood's console subsystem. If the subsystem is neither 2 nor
  3 the script warns and leaves the file alone.
- The script's exit code is the `blood build` exit code; UPX problems are warnings, not failures.
- `blood build` accepts `--offline` (use it once the dependency cache is warm).

### 3. Release + UPX

```powershell
# overwrites target\bloodterm.exe with the packed binary (default -Out)
powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -Release -Upx

# keep the native binary and write the packed one separately
powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -Release -Upx -Out target\bloodterm-upx.exe
```

Requires `upx` on `PATH` (on this machine: `C:\Users\edom_\scoop\shims\upx.exe`); if it is missing the
script warns and skips packing. UPX runs after the subsystem patch, so the packed exe stays GUI
subsystem 2. Off by default because packed executables can trip antivirus heuristics (script
comment), and the packed exe is not kept in `target\` by default. The packed size and capture
behavior have **not been re-measured** on the current 7.3 MB target; older P0.5 UPX numbers are
historical only.

### 4. Dev build

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -Dev
# safer: don't clobber the release target
powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -Dev -Out "$env:TEMP\opencode\bloodterm-dev.exe"
```

Runs `blood build bloodterm.main -o <Out> --dev` and patches the subsystem when the output ends in
`.exe`. Because the default `-Out` is `target\bloodterm.exe`, `-Dev` **without** `-Out` replaces the
release binary with the dev one. The dev size/time has not been re-measured on the current tree
(older P0.5 dev measurements are historical).

### 5. Manual `blood build` via `scripts\env.ps1` (not recommended for the target)

```powershell
. .\scripts\env.ps1
& $env:BLOOD_BIN build bloodterm.main -o "$env:TEMP\opencode\bloodterm-manual.exe" --release --opt z --lto full
```

`scripts\env.ps1` only sets the toolchain environment (`PATH` for Blood plus the resolved
`BLOOD_BIN` / `BLOOD_STD_STORE`; on the dev machine only, when the dev tree exists, it also adds
Clang 23 and the old xwin headers/libs via `CC`/`CXX`/`BLOOD_CC`, `INCLUDE`/`LIB`, `CPATH`,
`LIBRARY_PATH`, `WGPU_HOME`; on CI/other machines the caller's MSVC/LLVM environment is left
untouched). It does no patching, so a manual build is a **console-subsystem
(3)** exe: launching it opens a console window next to the app, and closing that console kills the
app. Prefer the script. If you must patch by hand, flip the `u16` at `pe + 24 + 68` (`pe = int32 at
0x3C`) from 3 to 2, exactly as `build.ps1` does. Add `--offline` after the dependency cache is warm.

## Check, test, lint

```powershell
. .\scripts\env.ps1
& $env:BLOOD_BIN check --offline          # clean
& $env:BLOOD_BIN build -h                 # compiler help / flags

# Full test suite (212/212) needs the synthetic dev server running in the same shell command
& .\scripts\dev-server.ps1 -Port 2222 | Out-Null
$env:BLOOD_NO_VERDICT_CACHE = '1'         # uncached verdicts (`blood test -h`)
& $env:BLOOD_BIN test --offline

# wrapper equivalents
powershell -ExecutionPolicy Bypass -File scripts\blood.ps1 check --offline
powershell -ExecutionPolicy Bypass -File scripts\blood.ps1 test --offline
```

- `scripts\blood.ps1 <args...>` dot-sources `scripts\env.ps1`, switches to the repo root, runs
  `& $env:BLOOD_BIN @args` and returns its exit code. Drop `--offline` on the first run after a
  dependency change so the registry can be reached; `package.lock` pins every `.Blood` dep (13
  verified deps, cache at `%LOCALAPPDATA%\blood\cache\v1\pkgs`).
- **Tests:** 45 test files, **212 tests**. Sibling `*_tests.blood` files cover state/scene
  invariants, commands/edits, shortcuts, polish, overlays, SFTP, shell layout
  (`src/app/actions/layout_tests.blood`, 13 tests: clamp formulas, geometry, drag state machine,
  render/handle nodes, Split menu), the hover pointer cursor
  (`src/app/actions/cursor_tests.blood`, 3 tests: `cursor:*` mapping + state-only fast path,
  I-beam over enabled fields/text areas, EW/NS over sidebar/dock/split handles), live
  settings/workspace/SSH/SFTP/forward/updater/export, vault, crypto and the updater core (version,
  text, meta, verify, state, stage — 41 tests in `src/updater/`); `src/ssh/tests.blood`,
  `src/ssh/sftp_tests.blood` and `src/ssh/tunnel_tests.blood` add the SSH/SFTP/tunnel module tests.
  Use `BLOOD_NO_VERDICT_CACHE=1` to bypass cached verdicts.
- **Synthetic dev server (required for 212/212):** start it in the same shell command:

  ```powershell
  . .\scripts\env.ps1; & .\scripts\dev-server.ps1 -Port 2222 | Out-Null; $env:BLOOD_NO_VERDICT_CACHE='1'; & $env:BLOOD_BIN test --offline
  ```

  `scripts\dev-server.ps1` needs
  `C:\Users\edom_\RustProjects\rustyterm\target\debug\examples\dev_server.exe` (build it from the
  Rust project with `cargo build -p rustyterm-ssh --features testing --example dev_server`). It
  listens on `127.0.0.1:2222` with user `dev`, password `devpass`, and supports
  password/publickey auth, shell, PTY, resize, exit, `direct-tcpip` and SFTP. Its banner is
  written to `%TEMP%\opencode\devserver.out`; banner-gated tests read that file and no-op when it
  is absent.
- **Stale banner gotcha:** if `%TEMP%\opencode\devserver.out` exists but the server port is closed,
  the banner-gated tests fail (they see the banner and try to connect). Re-run
  `scripts\dev-server.ps1` (it stops any old `dev_server` and rewrites the banner) or delete the
  banner before testing.
- `scripts\run.ps1 [args...]` launches `target\bloodterm.exe` with forwarded args (no arguments =
  live launch).
- Blood 0.0.26 toolchain check: `& $env:BLOOD_BIN --version` -> `blood 0.0.26 (#2be6ca2d, ...)`.

## Headless replica captures and snapshot comparison

```powershell
# 33 available scenes, one per line
.\target\bloodterm.exe --list-scenes | Out-Host

# still capture of a scene: writes a 2560x1600 RGBA PNG.
# --scene is required to get demo state (scene-less --headless-render boots live);
# --frames is REQUIRED (recipe: 4); without it the engine hangs.
.\target\bloodterm.exe --scene workspace --headless-render target\shots\rep_workspace.png --frames 4

# pixel diff against a CppTerm reference snapshot (masks hide the brand strings)
python scripts\snapdiff.py --ours target\shots\rep_empty-hosts.png `
  --ref C:\Users\edom_\CLionProjects\cppterm\snapshots\empty-hosts.png `
  --out target\snapdiff\empty-hosts-tol8 --tol 8 --mask 96,18,470,64 --mask 1215,854,716,36
```

> PowerShell note: `target\bloodterm.exe` is a GUI-subsystem exe, so PowerShell returns immediately
> when you call it directly or capture its output in a variable. Pipe through `| Out-Host`, or use
> `Start-Process -Wait -PassThru -RedirectStandardOutput <file>` when you need completion, the exit
> code, or stdout (`--list-scenes`).

Facts and caveats (verified against the current `target\bloodterm.exe`):

- **Capture geometry:** 1280x800 logical at 2x backing scale -> **2560x1600** RGBA8 PNG
  (`colorType` 6, bit depth 8). `scripts\verify_scenes.py` requires exactly this size.
- **`--headless-render` + `--frames 4`** is the only supported still-capture form in the v0.0.26
  engine: `--headless-still` and engine-side `--snap` were removed. A scene capture is silent by
  default (no stdout) and exits 0.
- **`--frames` is mandatory with `--headless-render`:** omitting it makes the capture run hang.
  `--frames 4` is what `verify_scenes.py` uses (`--frames` default 4).
- **Scene vs live in headless runs:** a scene capture needs `--scene NAME` (or `--demo`/`--replica`
  for the default demo workspace). `--snap` / `--headless-render` without a scene boot the live
  backend, and a headless no-arg run shows the replica "Vault is locked" screen. The updater is
  disabled in all headless/demo/scene/snapshot runs.
- **Motion in captures:** `rep_shell` sets `WindowSpec.motion = ui.MotionPref.Instant` when
  `settings.reduce_motion || s.snap`, so every capture shows the settled end state.
- **Data dir:** live runs use `BLOODTERM_DATA_DIR` (or `%LOCALAPPDATA%\BloodTerm`); demo scenes never
  touch the vault or `settings`/`workspace.json` persistence.
- **`--size` / `--scale`:** `--size` feeds the window spec's `initial_size` (min 960x600); whether
  the headless shell resizes its capture for `--size` has not been re-verified. `--scale` remains a
  no-op.

`scripts\snap.ps1` is a **live-window screen grabber**, not the replica capture path:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\snap.ps1 -Out target\shots\shot.png -WaitMs 2500 -AppArgs "--scene workspace" -KeepOpen
```

It starts `target\bloodterm.exe` with `-AppArgs` in the repo root, polls up to `WaitMs + 8 s` for the
main window, sleeps `-WaitMs` (default 2500 ms), shows/foregrounds it, copies the window rectangle from the screen
(`CopyFromScreen`, so window frame and title bar included) to `-Out` (default `target\shots\shot.png`),
then kills the process unless `-KeepOpen` is passed (prints `pid=<id>`). Exit code 1 if the process
exited before capture. It needs an interactive, unlocked desktop; for replica scene captures use
`--headless-render` instead.

`scripts\snapdiff.py` compares two images (needs Pillow + numpy):

- `--ours <png> --ref <png>` (required; reference loads as RGB; sizes must match or exit 2).
- `--tol N` per-channel tolerance, default `0`; `--mask X,Y,W,H` (repeatable) excludes regions from the
  diff; `--crop X,Y,W,H,NAME` (repeatable) writes `crop_<NAME>.png` panels (ours | reference | diff x4)
  zoomed by `--zoom` (default 2).
- `--out DIR` default `target/snapdiff`: writes `diff_heatmap.png` (unless `--no-heatmap`) and
  `report.txt` (size, pixels over tol, max/mean delta, bbox, crops) and prints the report.
- Exit code: `0` when every unmasked pixel is within `--tol`, `1` otherwise, `2` on usage/size errors.

**CppTerm snapshot diffs are not a meaningful parity gate.** After the move to the Blood Charcoal
dark theme (and the replica's hand-built widgets), the replica's colours intentionally differ from
the CppTerm reference snapshots, so pixel-over-tolerance percentages are dominated by palette
differences (the final run reports pooled >tol8 99.9818%, >tol48 43.6130%). The captures still
validate rendering and scene wiring (exit 0, 2560x1600 PNG, every scene renders, layout/geometry
regressions are visible in the diff images). Treat the diff table as diagnostic only; the old
pre-theme `empty-hosts` baseline from P0.5 is superseded and should not be quoted as a current
metric.

### Verify all replica scenes

[`scripts\verify_scenes.py`](scripts/verify_scenes.py) captures every replica scene and compares each
against its CppTerm reference snapshot in one run (`scripts\snapdiff.py` under the hood; needs Pillow + numpy):

```powershell
# all 33 scenes: capture to target\shots\rep_<scene>.png, diff into target\snapdiff\<scene>\
python scripts\verify_scenes.py --frames 4

# subset with an explicit exe / reference directory
python scripts\verify_scenes.py --frames 4 --scenes empty-hosts,palette,sftp --exe target\bloodterm.exe

# compare existing captures only (does not run the exe)
python scripts\verify_scenes.py --compare-only --scenes workspace --out-dir "$env:TEMP\opencode\verify-test"

# extra mask on top of the presets + fail if any scene is above a threshold at tol 8 (diagnostic only)
python scripts\verify_scenes.py --scenes palette --extra-mask 100,200,300,40 --fail-over 2
```

- **Status:** final verification run (`python scripts\verify_scenes.py --frames 4`) captured
  **33/33 scenes OK** and compared **33/33** (exit 0, 2560x1600 PNG each; pooled >tol8 99.9818%
  (134,060,385 / 134,084,784), pooled >tol48 43.6130%, expected colour diffs). It does not assert
  colour parity with CppTerm —
  only that every capture/compare ran (and optionally that no scene exceeds `--fail-over`).
- **Scene list:** base names of `*.png` in `--ref-dir` (default
  `C:\Users\edom_\CLionProjects\cppterm\snapshots`), sorted; `--scenes a,b,c` selects/filters a subset
  (falls back to `--scenes` if the ref dir has no PNGs). The replica itself knows 33 scene names
  (`--list-scenes`).
- **Capture** (skipped with `--compare-only` or `--no-capture`): runs
  `<exe> --scene NAME --headless-render <shots-dir>\rep_NAME.png --frames N` from the repo root with
  absolute paths (`--exe` default `target\bloodterm.exe`, `--shots-dir` default `target\shots`,
  `--frames` default 4, `--timeout` default 60 s), removes any stale `rep_NAME.png` first, and
  requires exit code 0 plus a 2560x1600 PNG.
- **Compare:** runs `scripts\snapdiff.py --no-heatmap` per scene with that scene's masks -
  `--out <out-dir>\<scene>` for `--tol` (default 8) and `--out <out-dir>\<scene>\tol2` for `--tol2`
  (default 48; `--no-tol2` drops the second column and run). `--out-dir` defaults to `target\snapdiff`.
  snapdiff exit 1 (pixels over tol) is a reported number, not a failure; exit 2 is a compare failure.
- **Output:** one row per scene - `scene | cap | size | >tol<tol>% | >tol<tol2>% | max | mean` - then
  totals, pooled percentages, the worst 5 scenes per tolerance and a `FAILURES` list. The per-scene
  `report.txt` files hold the full snapdiff stats (count/%, max/mean delta, bbox, masked rects).
- **Mask presets** (physical pixels `X,Y,W,H`, brand strings only; edit `MASK_PRESETS` and
  `SCENE_EXTRA_MASKS` at the top of the script to add scene-specific rects):
  - shell scenes (every scene except `onboarding*` / `locked*`): sidebar wordmark/byline `96,18,470,64`;
  - auth scenes (`onboarding*`, `locked*`): `70,56,440,64`, `1460,356,150,44`, `322,846,240,48`;
  - `empty-hosts` also gets the launcher brand line `1215,854,716,36`.

  `--extra-mask X,Y,W,H` (repeatable) appends a rect to every scene; `--no-mask` disables the presets
  (`--extra-mask` still applies).
- **Exit codes:** `0` all captures/compares ran and `--fail-over` (if given) is satisfied; `1` a capture
  or compare failed, or at least one scene's masked `>tol` percentage is above `--fail-over PCT`; `2`
  usage/config error (bad arguments, missing exe, ref dir or `snapdiff.py`, unknown scene name).

## Memory measurement

`scripts\measure-memory.ps1` launches `target\bloodterm.exe` windowed, waits for its main window,
settles, samples **only that process**, then stops it. It reports three numbers:

- `WorkingSet64` — total working set (`Process.WorkingSet64`);
- `PrivateMemorySize64` — private bytes (`Process.PrivateMemorySize64`);
- `WorkingSetPrivate` — the private working set from
  `Win32_PerfFormattedData_PerfProc_Process`, i.e. Task Manager's "Memoria" column.

App-level RAM defaults (`win_prepare_env` in `src/platform/win.blood`, run before the first window):

- **`BLOOD_UI_CLEARTYPE=0`** is set process-locally when unset/empty: grayscale text AA instead of
  the ClearType RGBA atlas. A value you set is never overridden.
- **`BLOODTERM_LOW_MEMORY=1`** maps to the official upstream env `BLOOD_UI_PREFER_WARP=1` (only when
  that variable is unset/empty); it selects CPU-rendered WARP. `BLOODTERM_LOW_MEMORY` is purely
  an app-level alias to the upstream env, not an engine patch.

Measured on the final build (windowed, `--scene workspace`, 6 s settle):

| Configuration | WorkingSet64 | PrivateMemorySize64 | WorkingSetPrivate ("Memoria") |
|---|---:|---:|---:|
| Default (`BLOOD_UI_CLEARTYPE=0`, native D3D12) | 91.6 MB | 102.6 MB | **64.1 MB** |
| `BLOODTERM_LOW_MEMORY=1` (WARP) | 73.7 MB | 88.4 MB | **42.0 MB** |
| `BLOOD_UI_CLEARTYPE=1` (ClearType RGBA atlas on) | 123.7 MB | 151.0 MB | 96.2 MB |

Working-set trim: the live 500 ms housekeeping timer polls `win_main_window_minimized` (`IsIconic`)
and on the not-minimized -> minimized transition calls `win_trim_working_set` (`K32EmptyWorkingSet`
on `GetCurrentProcess`). All 7 registered fonts are genuinely used (no drop planned).

Examples:

```powershell
.\scripts\measure-memory.ps1                                   # default: --scene workspace, default env
.\scripts\measure-memory.ps1 -Env @{ BLOOD_UI_CLEARTYPE = '1' }    # compare ClearType atlas on
.\scripts\measure-memory.ps1 -Env @{ BLOODTERM_LOW_MEMORY = '1' }  # low-memory opt-in (WARP)
.\scripts\measure-memory.ps1 -Env @{ BLOOD_UI_CLEARTYPE = $null }  # unset for this launch (app default applies)
.\scripts\measure-memory.ps1 -LaunchArgs '--scene workspace' -SettleSeconds 10
.\scripts\measure-memory.ps1 -LaunchArgs '--scene workspace' -KeepOpen
```

`-Env` entries apply only to the launched child process; `$null`/empty removes the variable so the
app's built-in default applies. Other options: `-Exe <path>`, `-SettleSeconds <s>` (default 6),
`-StartupTimeoutSeconds <s>` (default 20), `-KeepOpen`.

Reading the numbers: Task Manager "Memoria" is the private working set, so the default replica is
**64.1 MB** (96.2 MB with ClearType forced on, 42.0 MB with WARP). Upstream v0.0.26 engine caps,
atlas and caches are larger than the old vendor-patched fork, which is why the default is higher
than the old fork; WARP (~42 MB) is the low-memory option, but it is CPU-rendered — animations and
window resizes are slow there. There is no Settings toggle for low-memory mode.

## Release packaging and signing

The in-app updater consumes GitHub release assets from the public repo `systemEDOM/bloodterm`
(latest API `https://api.github.com/repos/systemEDOM/bloodterm/releases/latest`; stable tags
`vX.Y.Z` only). The current version is **0.2.2**; the **v0.2.2** release at
<https://github.com/systemEDOM/bloodterm/releases/tag/v0.2.2> is published by the GitHub Actions
Release workflow when tag `v0.2.2` is pushed, with these four assets:

- `bloodterm-0.2.2-windows-x64-updater-payload.bin` (raw exe bytes; the in-app payload),
- `BloodTerm-0.2.2-x64.exe` (manual single-file download; same exe, not fetched by the updater),
- `SHA256SUMS.txt` (LF lines `<64 lowercase hex>  <filename>`),
- `SHA256SUMS.txt.sig` (64 B raw Ed25519 signature over the exact manifest bytes).

The previous release **v0.2.1** at
<https://github.com/systemEDOM/bloodterm/releases/tag/v0.2.1> keeps its 0.2.1 assets
(`bloodterm-0.2.1-windows-x64-updater-payload.bin`, `BloodTerm-0.2.1-x64.exe`, `SHA256SUMS.txt`
204 B, `SHA256SUMS.txt.sig` 64 B); the local `dist\` still holds those four v0.2.1 files from the
earlier manual packaging.

The embedded release public key is
`fb339d19fbad297339624e654d4126921ba8ae0e5862e906b2730ee52ef87f3d`
(`RELEASE_SIGNING_PUBKEY_HEX` in `src/updater/updater.blood`). The matching **private seed is kept
offline outside the repository and is never committed, printed, logged or written by the scripts**.
On GitHub it is stored as the repository secret **`UPDATE_SIGNING_KEY`** (the Release workflow
passes it to `package-release.ps1` as `BLOODTERM_UPDATE_SIGNING_KEY`).

### GitHub Actions Release workflow

`.github/workflows/release.yml` (job `windows-x64`, `runs-on: windows-latest`, `shell: pwsh`,
`permissions: contents: write`, concurrency group `release-${{ github.ref }}`):

- **Triggers:** `workflow_dispatch` (build, test, package, sign and upload the four files as
  workflow artifacts; **no** GitHub release is created) and `push` of tags `v*` (the same steps
  plus `gh release create "$tag" <4 assets> --repo ... --title "BloodTerm $tag" --generate-notes
  --latest`).
- **Steps:** (1) `actions/checkout@v4`; (2) `ilammy/msvc-dev-cmd@v1` (MSVC developer environment);
  (3) install Blood **0.0.26** from `https://blood-lang.org/install.ps1`
  (`-Version 0.0.26 -InstallRoot <runner temp>\blood -NoPathUpdate -SkipDoctor`) and export
  `BLOOD_TOOLCHAIN_DIR=<root>` (LLVM is added to `PATH` when present); (4)
  `python -m pip install cryptography` (for `scripts\sign-release.py`); (5) `actions/cache@v4` for
  `%LOCALAPPDATA%\blood\cache`, keyed on `hashFiles('package.lock')`; (6) version validation —
  `package.blood` version must equal `APP_VERSION` and `REP_SET_VERSION`, and on a tag push the tag
  must be `v<version>`; (7) `blood pkg fetch`, `blood check --offline`,
  `BLOOD_NO_VERDICT_CACHE=1 blood test --offline` (via dot-sourced `scripts\env.ps1`; the
  dev-server-gated tests no-op without the synthetic dev server banner); (8)
  `scripts\package-release.ps1 -Version <version>` with
  `BLOODTERM_UPDATE_SIGNING_KEY: ${{ secrets.UPDATE_SIGNING_KEY }}` (fails if the secret is empty;
  the script signs and then verifies the manifest); (9) `actions/upload-artifact@v4` uploads
  `dist/*` as `bloodterm-<version>-windows-x64`; (10) on tag pushes only, `gh release create`
  publishes the GitHub release with the four assets.
- A `workflow_dispatch` test run succeeded: Blood 0.0.26 install, dependency fetch, tests, Release
  build, signed + verified manifest, and the workflow artifacts were uploaded.
- `scripts\env.ps1` is CI-portable: it resolves the toolchain as `BLOOD_TOOLCHAIN_DIR` -> local dev
  `bloodshot\v0.0.26` -> `%LOCALAPPDATA%\Programs\Blood`, and only applies the local LLVM/xwin
  header/lib overrides when that dev tree exists (so the runner's MSVC + LLVM environment is left
  intact).
- `.gitattributes` keeps text sources LF (`* text=auto eol=lf`) and marks binaries (`*.ttf`,
  `*.ico`, `*.png`, `*.jpg`, `*.exe`, `*.bin`, `*.zip`, `*.pdf`).

### Version bump checklist

Update these together before releasing:

1. `package.blood` -> `Package { version: "X.Y.Z" }` (also the PE `VERSIONINFO`).
2. `src/updater/updater.blood` -> `pub const APP_VERSION: str = "X.Y.Z"` (update baseline and
   `User-Agent`).
3. `REP_SET_VERSION` in `src/ui/overlays/settings.blood` (the Settings card / about label; also
   validated by the Release workflow).
4. `REP_AUTH_VERSION` in `src/ui/auth/helpers.blood` (the auth-screen version footer; not checked
   by the workflow, keep it in sync by hand).
5. The default `-Version` in `scripts\package-release.ps1` (currently `0.2.2`).
6. Version assertions in `src/updater/version_tests.blood` (`APP_VERSION`, `user_agent()`, and the
   manifest test asset names if they carry the version).
7. Push `main`, then tag `vX.Y.Z` and push the tag. The Release workflow builds, tests, signs and
   publishes the GitHub release; the repository secret `UPDATE_SIGNING_KEY` must exist. Manual
   local equivalent: run `scripts\package-release.ps1 -Version X.Y.Z` with
   `BLOODTERM_UPDATE_SIGNING_KEY` set, then attach all four `dist\` assets to a release. A
   `workflow_dispatch` run is a no-publish dry run. The updater only considers releases newer than
   `APP_VERSION`, with the exact payload asset name for the candidate version.

### Packaging with `scripts\package-release.ps1`

```powershell
# build (unless -SkipBuild) + copy + manifest; signs when the seed env var is set
$env:BLOODTERM_UPDATE_SIGNING_KEY = '<43-char unpadded base64url Ed25519 seed>'
powershell -ExecutionPolicy Bypass -File scripts\package-release.ps1 -Version 0.2.2
Remove-Item Env:\BLOODTERM_UPDATE_SIGNING_KEY

# reuse the existing target\bloodterm.exe
powershell -ExecutionPolicy Bypass -File scripts\package-release.ps1 -Version 0.2.2 -SkipBuild
```

- Parameters: `-Version` (default `0.2.2`, must be `MAJOR.MINOR.PATCH` without leading zeros or a
  `v`) and `-SkipBuild` (reuse `target\bloodterm.exe`; fails if it is missing).
- The script copies `target\bloodterm.exe` to
  `dist\bloodterm-<version>-windows-x64-updater-payload.bin` and
  `dist\BloodTerm-<version>-x64.exe`, removes any old `dist\SHA256SUMS.txt.sig`, runs
  `python scripts\sign-release.py manifest dist <payload> <manual>` to write `dist\SHA256SUMS.txt`,
  and when `BLOODTERM_UPDATE_SIGNING_KEY` (fallback `UPDATE_SIGNING_KEY`) is non-empty:
  - signs with `python scripts\sign-release.py sign dist\SHA256SUMS.txt dist\SHA256SUMS.txt.sig`,
  - verifies with `python scripts\sign-release.py verify dist\SHA256SUMS.txt dist\SHA256SUMS.txt.sig`,
  - deletes the signature and fails if signing or verification fails (no stale sig is left next
    to a fresh manifest).
- The seed is an unpadded base64url 43-character string decoding to a 32-byte Ed25519 seed.
  `sign-release.py` derives the public key from it and refuses it unless it matches the embedded
  `RELEASE_SIGNING_PUBKEY_HEX` (so rotating the key requires updating both the constant and the
  script's expected hex). The seed itself is never printed, logged or written to disk by the
  scripts. Without the env var the script produces the payload, manual exe and manifest but no
  signature (fine for local builds, not releasable).
- `python scripts\sign-release.py` can also be driven directly:
  - `manifest <out_dir_or_manifest> <asset> [<asset>...]` — write `SHA256SUMS.txt` for the given
    files in argument order;
  - `sign <SHA256SUMS.txt> [<SHA256SUMS.txt.sig>]` — 64 raw Ed25519 bytes (default output
    `<manifest>.sig`);
  - `verify <SHA256SUMS.txt> [<SHA256SUMS.txt.sig>]` — verify with the embedded pubkey;
  - exit codes `0` success, `1` failure (including verify mismatch), `2` usage error.
- Local `dist\` currently holds the four **v0.2.1** artifacts from the earlier manual packaging
  (`bloodterm-0.2.1-windows-x64-updater-payload.bin`, `BloodTerm-0.2.1-x64.exe`,
  `SHA256SUMS.txt` 204 B, `SHA256SUMS.txt.sig` 64 B). The v0.2.2 files are produced into `dist\`
  by the Release workflow on the runner (and uploaded as workflow artifacts / the GitHub release
  assets).

### Updater runtime notes

- Verification order in the app: signature over the exact manifest bytes with the embedded Ed25519
  key before parsing the manifest -> checksum entry for the exact payload asset -> payload download
  (cap 256 MiB / 600 s) -> size + SHA-256. Transport is the system `curl.exe` via
  `std.sys.Process` (no shell, HTTPS-only allow-listed GitHub hosts, timeouts, response caps).
- State lives in `updater-state.json` in the app data dir (atomic `.tmp` + rename, 24 h throttle,
  corrupt/>64 KiB -> defaults). Staging uses `<exe>.new` + `<exe>.new.meta` (`.part` + rename);
  apply/rollback uses rename retries (50/150/400 ms), relaunch, and rolls back after two further
  unconfirmed starts (third start) with `failed_version` and `confirm_healthy`.
- Env kill switch: **`BLOODTERM_NO_UPDATER=1`** (legacy `CPPTERM_NO_UPDATER` accepted as fallback).
  The updater is also skipped for demo/scene, `--snap`, `--headless-render`, `--frames` and
  `--list-scenes` runs.
- **Deferred op + `op_ready` latch (v0.2.2 fix):** commands queue an operation and arm a deferred
  `updater:op` timer (`cmds.after(0 ms, .Cmd("updater:op"))`); `RepUpdaterState.op_ready` stays
  false until that message arrives, so `rep_upd_pump` skips the queued check/download/restart on
  the click turn. The "Checking for updates…" / "Downloading…" state therefore paints first, and
  "Check again" no longer looks dead when the app is already up to date (previously the synchronous
  curl ran in the same update as the click). Regression test: "rep updater: pump waits for
  updater:op so Checking paints first" in `src/app/live/rlive_updater_tests.blood`.
- Sync curl runs deferred after the painting phase; the UI blocks for the curl duration (normal
  check < 2 s, metadata cap 60 s, payload cap 600 s).
- Core is offline-tested via mock transports (41 tests in `src/updater/`); real GitHub release
  assets exist for v0.2.1 (published and verified) and v0.2.2 (built, signed, verified and uploaded
  as workflow artifacts by the Release workflow; the tag push publishes them); the interactive GUI
  updater/restart path is not exercised end-to-end by automation.

## Pros and cons per mode

Current size and memory are from the 2026-12-29 measurements (7,332,864 B release; `--scene
workspace` 6 s settle); build time is ~74 s warm / ~107 s cold. P0.5 measurements that were not
repeated for the current target are marked historical.

| Mode | Exe size | Build time | Runtime | Memory | Debuggability | AV / UPX risk | Use for |
|---|---|---|---|---|---|---|---|
| **Release native** (`-Release`) | **7,332,864 B** (~6.99 MiB) | ~74 s warm, ~107 s cold | Fast; headless capture exits 0 (see verify) | `--scene workspace`, 6 s: 91.6 MB WS / 102.6 MB private bytes / **64.1 MB private WS**; WARP opt-in: 73.7 / 88.4 / **42.0 MB** | Optimized, no debug checks | None (no packer); lowest false-positive risk | **Recommended**: the `target\bloodterm.exe` to ship and run daily |
| **Release + UPX** (`-Release -Upx`) | Not re-measured on the 7.3 MB target (P0.5 packing was historical) | Compile + `--best --lzma` pass | Same code after unpack; extra launch overhead observed on P0.5 | Not measured (image unpacked at load; runtime dominated by engine caches) | Harder: packed image, needs the unpacked twin to debug | Packed exe can trip AV heuristics (script comment); off by default, not kept | Only when the smaller download matters and AV/SmartScreen flags are acceptable |
| **Dev** (`-Dev`) | Not re-measured on the current tree (P0.5 dev size was historical) | Not re-measured (P0.5 was faster) | Slower than release (P0.5 observed ~50% slower captures) | Not measured | **Best**: unoptimized `--dev` profile keeps debug checks/assertions | None, but a large debug binary | Development and bug hunting; never for distribution |
| **Manual `blood build`** (no script) | Same as release with `--opt z --lto full` | Slightly shorter (no patch step) | Same as release with the same flags | Same as release | Same as release | None, but **console subsystem 3**: an extra console window opens and closing it kills the app | Compiler experiments and custom flags only; patch the subsystem or use the script for real targets |

Notes:

- Dev-profile claim: `blood build --dev` is Blood's development profile (no `--release`, no
  optimisation/LTO unless forced).
- UPX also slows the first launch after boot more than warm launches.
- The release measurements use the windowed demo scene (`--scene workspace`).

## Verify the current target

```powershell
(Get-Item target\bloodterm.exe).Length                                  # 7330304
$b = [IO.File]::ReadAllBytes('target\bloodterm.exe'); $pe = [BitConverter]::ToInt32($b, 0x3C)
[BitConverter]::ToUInt16($b, $pe + 24 + 68)                             # 2 = Windows GUI
(Get-Item target\bloodterm.exe).VersionInfo | Format-List FileVersion, ProductName, CompanyName, FileDescription
.\target\bloodterm.exe --list-scenes | Out-Host                         # 33 scene names
.\target\bloodterm.exe --scene workspace --headless-render "$env:TEMP\opencode\check.png" --frames 4 | Out-Host
# exit 0; check.png is a 2560x1600 RGBA PNG
(Get-ChildItem src -Recurse -Filter *.blood).Count                      # 192
(Get-ChildItem src -Recurse -Filter *.blood | ForEach-Object { (Get-Content $_ | Measure-Object -Line).Lines } | Measure-Object -Sum).Sum  # 63263
```

## Troubleshooting

- **Tests fail or hang with dev-server errors (`212/212` expected):** the synthetic dev server
  must be running when `blood test` runs. Start it in the same shell command:
  `. .\scripts\env.ps1; & .\scripts\dev-server.ps1 -Port 2222 | Out-Null; $env:BLOOD_NO_VERDICT_CACHE='1'; & $env:BLOOD_BIN test --offline`.
  If `dev_server.exe` is missing, build it from `C:\Users\edom_\RustProjects\rustyterm` with
  `cargo build -p rustyterm-ssh --features testing --example dev_server`. If a **stale banner**
  (`%TEMP%\opencode\devserver.out`) exists while port 2222 is closed, the banner-gated tests fail
  — re-run `scripts\dev-server.ps1` or delete the banner.
- **No `vendor/`:** dependencies are registry-fetched `.Blood` packages pinned in `package.lock`;
  there are no local brand patches. If a command complains about missing deps, run it once with
  network (for example `blood pkg lock` or `scripts\blood.ps1 check`) and then use `--offline`.
- **Offline:** `blood check --offline`, `blood test --offline` and `blood build ... --offline` work
  once the package cache is warm (`%LOCALAPPDATA%\blood\cache\v1\pkgs`); the first lock/fetch after a
  dependency or lockfile change needs network. `vt` and the other five direct deps must be in the
  cache.
- **Launch mode:** no arguments launch the **live** vault (Onboarding or Locked); use `--scene NAME`
  (or `--demo` / `--replica`) for demo state and scene captures. `--legacy` no longer exists;
  unknown flags are ignored, so the app boots live. `--replica-live` / `--live` are compatibility
  no-ops.
- **Capture hangs:** `--headless-render` requires `--frames N`; `--frames 4` is the working recipe.
  `--snap` alone does not capture with the v0.0.26 engine, and `--headless-still` no longer exists.
  Scene-less `--headless-render` / `--snap` boots the live backend, not demo.
- **No stdout/exit code from the exe in PowerShell:** it is a GUI-subsystem binary; use
  `| Out-Host` or `Start-Process -Wait -PassThru -RedirectStandardOutput <file>`.
- **`-Dev` without `-Out`** overwrites `target\bloodterm.exe` with the dev binary; pass `-Out`.
- **Console window after a manual build:** the manual `blood build` output is subsystem 3; use
  `scripts\build.ps1` or patch `pe + 24 + 68` to 2.
- **`-Upx`:** needs `upx` on `PATH`; missing UPX is a warning, and the packed exe is not kept in
  `target\` by default.
- **Fonts:** the exe loads fonts at runtime from `assets\fonts`; keep `assets\` next to the repo
  root (fallback is the absolute repo path). All 7 faces are used; do not drop any.
- **Updater in a dev/offline environment:** set `BLOODTERM_NO_UPDATER=1` to disable all updater
  network/process work. Demo, snapshot, headless, `--frames` and `--list-scenes` runs already skip
  the updater. A normal interactive launch checks after unlock (throttled to 24 h via
  `updater-state.json`) using the system `curl.exe`.
- **Signing key errors:** `sign-release.py sign` fails if `BLOODTERM_UPDATE_SIGNING_KEY` /
  `UPDATE_SIGNING_KEY` is unset, empty, not an unpadded 43-char base64url string, or derives a
  public key different from the embedded `fb339d19...` key. Never commit or print the seed.
- **Package-release `-SkipBuild` fails:** `target\bloodterm.exe` is missing; run
  `scripts\build.ps1 -Release` first or omit `-SkipBuild`. `-Version` must match the version in
  `package.blood`/`APP_VERSION` for an updatable release.
- **Release workflow fails on version validation:** `package.blood`, `APP_VERSION`
  (`src/updater/updater.blood`) and `REP_SET_VERSION` (`src/ui/overlays/settings.blood`) must all
  equal the tag (`vX.Y.Z` needs `X.Y.Z`); also bump `REP_AUTH_VERSION` and the default `-Version`
  in `scripts\package-release.ps1`. **Fails with "UPDATE_SIGNING_KEY repository secret is not
  set":** configure the repository secret with the offline Ed25519 seed (never commit or print
  it).
- **Toolchain not found by `scripts\env.ps1`:** set `BLOOD_TOOLCHAIN_DIR` to an install root that
  contains `bin\blood.exe` (resolution order: `BLOOD_TOOLCHAIN_DIR` -> dev
  `bloodshot\v0.0.26` -> `%LOCALAPPDATA%\Programs\Blood`). Local LLVM/xwin overrides apply only on
  the dev machine.

## Historical figures (superseded)

- Pre-`src/legacy` removal and P0.5 two-app builds, their exe sizes, build times, UPX results and
  old test counts are superseded by the current 7,332,864 B single app and 212 tests.
- The old vendor-patched `ui` fork's memory numbers, the P0.5 masked `empty-hosts` snapshot
  baseline, and the pre-replica RustyTerm parity percentages belong to earlier code; see the
  README historical notes.
- `--snap`/`--headless-still` engine captures, `--legacy` and the legacy RustyTerm-port app no
  longer exist. Dev-build and UPX sizes were not re-measured after the live SSH/SFTP/updater work.
