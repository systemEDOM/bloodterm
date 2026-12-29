# BloodTerm (CppTerm-style SSH workspace in Blood)

A local-first SSH workspace written in [Blood](https://github.com/anomalyco/blood) (compiler
0.0.26): a single app, the **CppTerm-style replica** with a live backend. It is a pure `.blood`
project: **192 `.blood` files / 63,263 lines** (including tests), **0 `.c`/`.h` files**, no
`vendor/` folder. The official Blood packages (`ui`, `ui.app`, `color`, `motion`, `vt`, `bsqlite`)
are fetched from the package registry through `.Blood` dependencies in `package.blood` and pinned
in `package.lock` (**13 verified deps** in total, including transitive ones). The full source lives
in the public GitHub repository [`systemEDOM/bloodterm`](https://github.com/systemEDOM/bloodterm)
(`main`; baseline commit, release-workflow commit and the shell-layout/v0.2.2 commit). The project
folder was renamed from `rustyterm` to `bloodterm`.

> **Status (2026-12-29, v0.2.2): the single CppTerm-style replica app is feature-complete for live
> use — live SSH/SFTP, live CRUD, `.bloodterm` export, local `-L` forwarding, shortcuts, polish,
> the resizable shell layout and the signed updater are in place.**
>
> - **New in v0.2.2:** shell layout flexibility (drag-resize sidebar, Files dock and terminal
>   split; Files dock placeable Right / Left / Bottom / Top; stacked or side-by-side terminal
>   panes; reworked 324 px Split menu; Split / Maximize buttons in the SFTP headers), the updater
>   check-button fix (`op_ready` latch so "Checking for updates…" / "Downloading…" paints before
>   the blocking work runs), and a GitHub Actions release pipeline (pushing tag `v0.2.2` builds,
>   tests, signs and publishes the release). Details: [Shell layout](#shell-layout-resizable-sidebar-files-dock-and-terminal-split),
>   [Updater](#updater), [Build, release and signing](#build-release-and-signing).
> - **Post-v0.2.2 on `main` (not in the published v0.2.2 binary):** hover pointer cursor — an
>   I-beam over enabled text fields and text areas, resize EW/NS arrows over the shell layout
>   dividers (sidebar edge, Left/Right dock and side-by-side split show EW; Top/Bottom dock and
>   stacked split show NS), and the arrow elsewhere. Applied through `ui.Window.set_cursor`
>   after each frame; `cursor:*` commands take a state-only fast path in `rep_update`. Only the
>   hand/pointer cursor over buttons and clickable rows is still not wired.
> - **Normal launch (no arguments) boots LIVE** against the real vault under
>   `%LOCALAPPDATA%\BloodTerm` (or `BLOODTERM_DATA_DIR`). A headless no-arg run shows the replica
>   "Vault is locked" screen. **Demo mode** is only via `--scene NAME`, `--demo` or `--replica`
>   (a scene always wins). `--replica-live` / `--live` are kept as compatibility no-ops;
>   `--legacy` was removed and is not recognized.
> - **Live in place:** all **33 scenes** (demo + live auth) in the single **Blood Charcoal** dark
>   theme with replica widgets and engine-native motion; live vault create / unlock / device
>   unlock / lock (Windows Credential Manager via pure-Blood FFI), onboarding, settings
>   persistence (`app.settings.v1`), workspace save/restore (`workspace.json`), Ed25519 OpenSSH
>   key generation, hosts/groups/keys/known-hosts/snippets/forwards CRUD, live SSH tabs with a
>   `vt` terminal grid, live SFTP browsing/transfers/mutations, native Win32 `.bloodterm` export
>   save dialog, local `-L` port forwarding (with auto-start rules), global keyboard shortcuts
>   and Escape handling, overlay/toast/drag polish, resizable shell layout, and the signed in-app
>   updater against [`systemEDOM/bloodterm`](https://github.com/systemEDOM/bloodterm).
> - **Remaining gaps are specific and listed honestly** in
>   [Known gaps and limitations](#known-gaps-and-limitations) (terminal scrollback/copy/paste and
>   mouse reporting, `-R`/`-D` forwarding, key import/passphrase-protected generation, live
>   export import, palette scroll-into-view, no hand cursor over buttons/rows, compact panes in
>   short Top/Bottom docks, and the updater's GUI path not being exercised end-to-end by
>   automation).
> - The earlier RustyTerm-port app and its `--legacy` path have been **deleted**; the replica is
>   the only app. `vt` is a direct dependency for the live terminal emulator (it is not a legacy
>   dependency).

**Rename note.** The project, package, entry point, scripts and binary are `bloodterm`
(`target\bloodterm.exe`); namespaces are `bloodterm` for the app/UI/platform code,
`bloodterm.theme` for the palette, and `bloodterm.{model,crypto,vault,ssh,updater}` for the
libraries. The visible product brand is **BloodTerm** (window title, copy, logo, `bloodterm
status` demo log, SSH client identifier `SSH-2.0-BloodTerm_0.2`, updater `User-Agent`
`BloodTerm/0.2.2`). The default vault path is `%LOCALAPPDATA%\BloodTerm`; if only the
RustyTerm-era `%LOCALAPPDATA%\RustyTerm\vault.db` exists it is used automatically, so older
vaults still open. `BLOODTERM_DATA_DIR` overrides; `RUSTYTERM_DATA_DIR` remains accepted as a
legacy data-path fallback. User-visible export files use the `.bloodterm` extension everywhere;
the internal compatibility identifiers keep their historical names (envelope format id
`rustyterm-export`, AAD domain `RustyTerm:vault:`, env `RUSTYTERM_DATA_DIR`).

**No console window.** Blood links executables as console-subsystem binaries (PE subsystem 3),
which made Explorer open a terminal alongside the app — and closing that terminal terminated
BloodTerm. `scripts\build.ps1` rewrites `OptionalHeader.Subsystem` to Windows GUI (2) after the
Blood build; double-clicking `target\bloodterm.exe` opens only the BloodTerm window, and there is
no console/terminal to close. BloodTerm registers 7 bundled Montserrat and JetBrains Mono faces
from `assets\fonts` (all 7 are genuinely used by the UI); `assets\icon.ico` is embedded as the exe
icon/resource group 1 via the `package.blood` manifest.

## Quick start

```powershell
# Build (release = target\bloodterm.exe, Windows GUI subsystem: no console window opens)
# Release defaults: --opt z --lto full -> 7,332,864 B (~6.99 MiB); ~74 s warm / ~107 s cold.
powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -Release

# Run against a throwaway data dir (never point this at your real %LOCALAPPDATA%\BloodTerm vault).
# No arguments = live vault (onboarding when no vault exists, otherwise Locked).
$env:BLOODTERM_DATA_DIR = 'C:\Temp\bloodterm-dev'
.\target\bloodterm.exe                       # live: onboarding / locked (unlock to workspace)
.\target\bloodterm.exe --scene workspace     # demo scene (33 scenes: --list-scenes)
.\target\bloodterm.exe --demo                # demo backend, default demo workspace
.\target\bloodterm.exe --replica             # same as --demo (kept for compatibility)

# Check + tests (212/212; tests read the synthetic dev server banner, see below)
. .\scripts\env.ps1
& $env:BLOOD_BIN check --offline
& .\scripts\dev-server.ps1 -Port 2222 | Out-Null
$env:BLOOD_NO_VERDICT_CACHE = '1'
& $env:BLOOD_BIN test --offline

# Scene verification (33/33 captured and compared) and memory sample (windowed, 6 s settle)
python scripts\verify_scenes.py --frames 4
powershell -ExecutionPolicy Bypass -File scripts\measure-memory.ps1 -LaunchArgs '--scene workspace'
powershell -ExecutionPolicy Bypass -File scripts\measure-memory.ps1 -LaunchArgs '--scene workspace' -Env @{ BLOODTERM_LOW_MEMORY = '1' }
```

The exe contains the single replica app. Flags: `--scene NAME`, `--demo`, `--replica` select the
demo backend; `--replica-live` / `--live` are compatibility no-ops (live is default);
`--list-scenes` prints the 33 scene names and quits; headless captures use
`--scene NAME --headless-render <png> --frames 4` (a scene-less `--headless-render`/`--snap`
boots the live backend). `--legacy` no longer exists. All build modes, flags, headless captures,
snapshot tooling and memory measurement: [BUILD.md](BUILD.md).

The toolchain is resolved by `scripts\env.ps1` in this order: `$env:BLOOD_TOOLCHAIN_DIR` (an
install root containing `bin\blood.exe`, used by CI/custom installs), then the local dev toolchain
`C:\Users\edom_\BloodProjects\bloodshot\v0.0.26`, then the official per-user installer location
`%LOCALAPPDATA%\Programs\Blood`. On the dev machine, Clang 23 and the xwin CRT/SDK headers/libs
from the older `bloodshot\repo\target\win` and `bloodshot\tools` paths are still applied
(`INCLUDE`/`LIB`), but only when that dev tree exists; elsewhere (e.g. GitHub Actions runners with
LLVM + MSVC) the caller's compiler environment is left untouched (`BLOOD_BIN`, `BLOOD_STD_STORE`
are set from the resolved root). Official packages resolve from the registry (offline cache
`%LOCALAPPDATA%\blood\cache\v1\pkgs`): the first `blood pkg lock`/build (or any command that
resolves deps) needs network, and `--offline` works once the cache is warm. Fonts are the same
OFL glyph subsets as the Rust app (`assets\fonts`, Montserrat + JetBrains Mono) loaded via
`Runner.font` (`register_fonts` in `src/main.blood`).

### Scripts

| Script | Purpose |
|---|---|
| `scripts\build.ps1` | Release/dev build, PE subsystem patch, optional `-Upx` |
| `scripts\env.ps1` | Toolchain environment (`BLOOD_TOOLCHAIN_DIR` → dev `bloodshot\v0.0.26` → `%LOCALAPPDATA%\Programs\Blood`; sets `BLOOD_BIN`, `BLOOD_STD_STORE`; dev-only LLVM/xwin `INCLUDE`/`LIB`) |
| `scripts\blood.ps1` | Wrapper: dot-sources `env.ps1`, runs `blood <args>` from the repo root |
| `scripts\run.ps1` | Launches `target\bloodterm.exe` with forwarded args |
| `scripts\dev-server.ps1` | Starts the synthetic Rust SSH/SFTP dev server and writes its banner |
| `scripts\package-release.ps1` | Builds/copies release assets into `dist\`, writes and (with a seed) signs `SHA256SUMS.txt` (default `-Version` 0.2.2; also run by the Release workflow) |
| `scripts\sign-release.py` | `manifest` / `sign` / `verify` for release `SHA256SUMS.txt` + Ed25519 signature |
| `scripts\verify_scenes.py` | Captures and diffs all 33 scenes against CppTerm reference snapshots |
| `scripts\snapdiff.py` | Pixel diff engine used by `verify_scenes.py` |
| `scripts\snap.ps1` | Live-window screen grabber (not the headless replica capture path) |
| `scripts\measure-memory.ps1` | Windowed working-set / private-bytes / private-working-set sampler |

## Testing and the synthetic dev server

`blood check --offline` is clean. `blood test --offline` reports **212/212** when the synthetic
dev server is running; start it in the **same shell command** as the test run:

```powershell
. .\scripts\env.ps1; & .\scripts\dev-server.ps1 -Port 2222 | Out-Null; $env:BLOOD_NO_VERDICT_CACHE='1'; & $env:BLOOD_BIN test --offline
```

- There are **45 test files / 212 tests** (sibling `*_tests.blood` files plus
  `src/ssh/tests.blood`, `src/ssh/sftp_tests.blood`, `src/ssh/tunnel_tests.blood` and the updater
  core tests). The v0.2.2 additions are `src/app/actions/layout_tests.blood` (13
  layout/geometry/drag/render tests) and a regression test in
  `src/app/live/rlive_updater_tests.blood` for the updater `op_ready` latch; the post-v0.2.2
  hover-cursor work on `main` adds `src/app/actions/cursor_tests.blood` (3 tests: cursor command
  mapping + fast path, I-beam over enabled fields/text areas, EW/NS over layout handles).
- The Release workflow runs the same check + tests on a runner without the dev server; the
  dev-server-gated tests then no-op because the banner file is absent.
- `scripts\dev-server.ps1` needs `C:\Users\edom_\RustProjects\rustyterm\target\debug\examples\dev_server.exe`
  (built from the Rust project with
  `cargo build -p rustyterm-ssh --features testing --example dev_server`). It listens on
  `127.0.0.1:2222` (user `dev`, password `devpass`) and covers password/publickey auth, shell, PTY,
  resize, exit, `direct-tcpip` and SFTP. Its banner is written to `%TEMP%\opencode\devserver.out`;
  banner-gated tests read that file and no-op when it is absent.
- **Stale-banner gotcha:** if the banner file exists but the port is closed, the banner-gated tests
  fail. Re-run `scripts\dev-server.ps1` (it stops the old server and rewrites the banner) or delete
  `%TEMP%\opencode\devserver.out` before running the tests.

## Layout

```text
src/
  main.blood                 entry: win_prepare_env, font registration, run_rep(args)
  app/                       application layer (namespace bloodterm)
    state.blood              RepState, RepMsg, RepMode/RepOverlay/RepView, RepSettings, live runtime state
    args.blood               CLI flags, live/demo setup, rep_shell WindowSpec
    window.blood             run_rep, rep_update loop, cursor fast path (rep_cursor_cmd) + cursor
                             apply (ui.Window.set_cursor), housekeeping, titlebar apply, tick/snap
    app_tests.blood          CLI, fixture and 33-scene state-invariant tests
    actions/                 auth.blood, tabs.blood, commands.blood (rep_cmd/rep_edit/shortcuts,
                             layout:* commands + resize drag state machine), layout_tests.blood,
                             cursor_tests.blood, action_cmd_tests.blood, shortcut_tests.blood,
                             polish_tests.blood
    demo/                    data.blood, scenes.blood (33 scenes), terminal_model.blood
    live/                    live.blood (vault boot/auth/lock), ssh.blood, sftp.blood, forward.blood,
                             updater.blood, settings.blood, workspace.blood + r*_tests.blood
    overlays/                common, host_editor, keychain, known_hosts, host_key, snippets, forwarding,
                             import_export, palette + *_tests.blood (live CRUD, live export, live forward)
    sftp/                    paths, transfers, inline, drag, commands + *_tests.blood (demo SFTP layer
                             extended by live SFTP)
  ui/                        presentation layer (namespace bloodterm; theme.blood = bloodterm.theme)
    theme.blood              Blood Charcoal tokens + official "Blood Dark" terminal palette
    motion.blood             TOUCH / PRESENCE / RISE / GLIDE spring tokens + style helpers
    gfx.blood                sRGB colour flattening, style builders, spacers, text measure/wrap/ellipsis
    icons.blood              44 CppTerm icons + BloodTerm brand mark
    root.blood               draw order: auth or shell, modal overlay wrapper (rep-ov-host), toasts
    toasts.blood             bottom-right toast stack (rep-toast-layer)
    widgets/                 buttons, chips, dialog, fields, form, kbd, labels, note, progress, segmented,
                             switches, textarea, toast (13 files)
    shell/                   view (shortcuts), sidebar, tab_strip, content, launcher, host_list,
                             status_bar, helpers, update_strip, update_confirm, layout
                             (limits/formulas, RepLayoutGeom, handles/badges) (11 files)
    auth/                    screens, blocks, brand, helpers (4)
    sftp/                    view, pane, queue (incl. drag ghost), inline_bar, header_toolbar, common (6)
    terminal/                status, demo_surface, live_surface (vt grid + TermInput), helpers (4)
    overlays/                scrim, settings (incl. Updates card), palette, known_hosts, split_menu +
                             host_editor/ (3), keychain/ (4), snippets/ (5), forwarding/ (4),
                             import_export/ (5), host_key/ (4)
  updater/                   bloodterm.updater: version, text, meta, verify, transport, state,
                             stage, errors, updater + 6 test files (41 tests)
  model/                     bloodterm.model: domain types, ids, validation, settings
  crypto/                    bloodterm.crypto: HChaCha20, XChaCha20-Poly1305 seal, types, tests
  vault/                     bloodterm.vault: store/schema, hosts, groups, known_hosts, snippets, forwards,
                             keys, keychain (device unlock), keygen (Ed25519), export/ (5 + 3 test files)
  ssh/                       bloodterm.ssh: SSH-2 + SFTP client + RFC 4254 direct-tcpip tunnel
                             (tunnel.blood) + module tests
  platform/                  win.blood (WinSys pure-Blood FFI + wrappers), clipboard.blood
```

| Folder | `.blood` files | Lines |
|---|---:|---:|
| `src/app/` | 58 | 26,393 |
| `src/ui/` | 74 | 21,515 |
| `src/vault/` | 22 | 4,839 |
| `src/updater/` | 15 | 5,078 |
| `src/ssh/` | 12 | 3,554 |
| `src/crypto/` | 4 | 552 |
| `src/model/` | 4 | 512 |
| `src/platform/` | 2 | 785 |
| `src/main.blood` | 1 | 35 |
| **Total** | **192** | **63,263** |

Line counts include tests; 45 test files hold **212 tests**. Namespaces: flat `bloodterm` for app,
UI and platform code; `bloodterm.theme`, `bloodterm.model`, `bloodterm.crypto`,
`bloodterm.vault`, `bloodterm.ssh`, `bloodterm.updater` for the libraries.

Workspace root: `workspace.blood` (members: `["."]`), `package.blood`, `package.lock`. **There is
no `vendor/` folder**; official packages are fetched from the registry and pinned in
`package.lock`:

- `package.blood` direct deps (all `source: .Blood`, 6): `ui` (`allow_ffi: true`,
  `allow_callbacks: ["blood_ui_live_relayout_cb"]`), `ui.app` (`allow_ffi: true`), `color`,
  `motion`, `vt` (live terminal emulator), `bsqlite` (caps `[.Clock, .Fs, .Stdio]`).
  `package.lock` resolves **13 verified deps** in total, including transitive ones (`abi`,
  `bsqlite`, `color`, `gpu`, `motion`, `ui`, `ui.app`, `ui.authority`, `ui.doc`, `ui.handoff`,
  `ui.render_plan`, `ui.tokens`, `vt`). No brand patch: upstream packages are used as shipped.
- Pure-Blood Win32 FFI in `src/platform/win.blood`: an `extern service WinSys` with **35 exact
  symbols** listed in `package.blood` `ffi.symbols` — heap, environment, process (`GetCurrentProcess`,
  `GetCurrentProcessId`, `K32EmptyWorkingSet`, `Sleep`), window discovery and minimize
  (`FindWindowExW`, `GetWindowThreadProcessId`, `IsWindowVisible`, `IsIconic`, `GetWindow`,
  `GetWindowTextLengthW`, `SetWindowPos`), clipboard, native Save dialog (`GetSaveFileNameW`),
  `RtlMoveMemory`/`RtlZeroMemory`, Credential Manager (`CredWriteW`/`CredReadW`/`CredDeleteW`/
  `CredFree`), DWM (`DwmSetWindowAttribute`) — with
  `ffi.windows: Link { libs: ["dwmapi", "advapi32", "user32", "comdlg32"] }` (kernel32 implicit).
  Wrappers: `win_prepare_env`, `win_apply_titlebar`, `win_trim_working_set`,
  `win_main_window_minimized`, `win_cred_write` / `win_cred_read` / `win_cred_delete`,
  `win_clipboard_write` / `win_clipboard_read`, `win_save_file_dialog` (`GetSaveFileNameW` with
  `@repr(C) OpenFileNameW`, 152 bytes; filter `*.bloodterm`, title `"Save BloodTerm export"`). No
  `std.Unsafe`, no C sources, no C compiler step.
- `package.blood` manifest `windows: Windows { icon: "assets/icon.ico", product, description,
  company, copyright }` embeds icon group 1 and PE `VERSIONINFO` (file/product version `0.2.2`);
  `ui`'s window class loads resource id 1, so the app icon needs no runtime Win32 code.
- All controls are the replica's own widgets under `src/ui/widgets/`, drawn on official `ui`
  primitives; there is no `ui.kit` usage in `src/` (only comments referencing its design tokens).

## Features

### Live SSH tabs and terminal

`src/app/live/ssh.blood` + `src/ui/terminal/live_surface.blood`, driven by the `RepState` runtime
(`live_sessions` holding `SshConn` + `vt.Terminal`, `live_opens`, `live_pending`, `live_closing`,
tick guards).

- Host rows (`host-row:`), favorite rows (`empty-fav:`), palette hosts and quick connect open real
  tabs; "Save & connect" in the host editor opens a live tab.
- Vault auth supports password (`host_password`) and unencrypted Ed25519 keys
  (`key_private_material`). `.Agent` shows `"SSH agent authentication is not available in this
  build yet."`; missing password/key produces toasts.
- Connect is deferred to the next `.Tick` (dial capped at 2 s, handshake 2.8 s). TOFU/mismatch is
  resolved through the Host Key overlay; **Trust** / **Replace** persist with
  `vault.remember_host_key` and retry the connect.
- The live terminal renders the `vt` grid (colors, bold, cursor) and sends keyboard input via
  `RepMsg.TermInput` (text, Enter/Backspace/Tab/Esc/arrows/Home/End/PageUp/Down/Delete/F1–F12,
  Ctrl+letter); resizing is synced to the pane.
- **Limits:** no scrollback/wheel/mouse reporting/selection/copy/right-click; no Ctrl+V paste;
  wide/grapheme glyphs are approximate; keyboard focus requires clicking the terminal (no
  auto-focus); sockets close on tab close/lock, not explicitly on window quit.

### Live SFTP

`src/app/live/sftp.blood` extends the replica SFTP view and files dock.

- Connects to the focused live tab's host (`sftp_connect`), with local Windows path segments
  (drive roots) and remote POSIX paths. Listings are cached in `local_dirs` / `remote_dirs`;
  navigate, breadcrumbs and refresh work; mkdir/rename/delete on both sides run through queued
  intents.
- Live transfer rows (`RepTransfer.live`) upload to `.part` then rename (with cleanup on failure)
  and download through `sftp_download`. One transfer runs per tick; queued transfers are
  cancellable.
- A live non-demo error strip sits under the toolbar. The client closes on hide/tab close/lock/
  boot/focus change, while kept alive until active transfers finish.
- Ephemeral quick-connect tabs show `"Open a host session before browsing files."`; folder
  transfer is unsupported like the reference (`"Folder transfer isn't supported yet."`). Demo
  scenes are unchanged.

### Shell layout (resizable sidebar, Files dock and terminal split)

`src/ui/shell/layout.blood` holds the layout state math and `src/app/actions/commands.blood`
the `layout:*` commands and resize drag state machine. `rep_layout_geom(s, winW, winH)` is the
single source of truth for the draw code (`rep_shell_view`, `rep_content`,
`rep_terminal_area`, `rep_files_dock_view`), the live PTY grid (`rep_live_grid_dims`) and the
drag commands, so paint and pointer drags can never disagree.

- **State** (`RepState`, `src/app/state.blood`): `sidebar_width = 292.0`, `files_dock_width =
  0.0` (0 = auto `round(clamp(windowW*0.42, 480, 600))`, 538 at 1280), `files_dock_height = 0.0`
  (0 = auto `round(clamp(contentH*0.38, 220, 420))`, 276 at 1280×800), `files_dock_side =
  REP_DOCK_RIGHT` (0 Right, 1 Left, 2 Bottom, 3 Top), `split_ratio = 0.5`, `split_stacked =
  false`, plus drag state (`layout_drag` `REP_DRAG_NONE` / `REP_DRAG_SIDEBAR` / `REP_DRAG_DOCK` /
  `REP_DRAG_SPLIT`, drag start x/y, base value, stored raw value, pointer x/y). The defaults
  reproduce the original geometry (sidebar 292; 493|1|494 panes at 1280×800). Layout fields reset
  on live boot (`rep_live_boot_at`) and demo init (`rep_init_demo`).
- **Clamps:** sidebar 220..min(420, max(220, winW-520)); Files dock width 360..720 keeping the
  terminal ≥ 300 px + 1 px divider (eligible when mainW ≥ 661); dock height 200..420 keeping the
  terminal ≥ 220 px + 1 px divider (eligible when contentH ≥ 421, otherwise the old full-window
  SFTP fallback); split ratio 25%..75% with ≥ 200 px panes when the area allows.
- **Sidebar resize:** drag the sidebar's right edge (8 px hit zone inside the sidebar). A resting
  accent seam + 3×26 pill brightens on hover; while dragging, a full-height accent line + glow +
  5×56 pill and a `Sidebar <n> px` badge follow the pointer (sidebar accent token). Double-click
  resets to 292; Esc while dragging restores the stored width; collapse/expand preserves the
  width; terminal/main and the live PTY grid follow the effective width; the FLIP glide is kept
  for collapse/expand and snapped while dragging.
- **Files dock:** placeable Right/Left/Top/Bottom via the Split menu's "Files dock position"
  4-way rail (`layout:dock:<right|left|bottom|top>`, also emits `layout:dock:<0..3>`). Row layout
  on Left/Right, column layout on Top/Bottom with a 1 px hairline; a 9 px divider handle overlay
  exists on every side (drag resizes the dock: Right base − dx, Left base + dx, Bottom base − dy,
  Top base + dy). Double-click resets the dock to auto (raw 0); Esc restores the stored raw
  value; badge `Files <n> px`. SFTP dock content and drop-overlay geometry derive from the dock
  rect so drag & drop works on every side. Short heights degrade compactly in the dock panes
  (header/breadcrumbs only; below 40 px blank).
- **Layout commands:** `layout:terminal` ("Maximize terminal": close Files, full terminal),
  `layout:split` ("Split terminal & Files": terminal pane beside/above/below Files at the stored
  side), `layout:sftp` ("Maximize SFTP": full-window Files). `layout:split` / `layout:sftp` with
  no tabs toast `"Connect to a host first"`. The Split menu closes after any layout/dock choice.
  Legacy `split:terminal` (toggle two terminal panes) and `split:dock-files` (toggle dock/full
  Files) still work; `Ctrl+Shift+S` and `files-action` open the dock on its stored side.
- **Terminal split:** uses `split_ratio` + `split_stacked`; default 0.5/false reproduces the
  previous 493|1|494 geometry; stacked = top/bottom panes; 1 px hairline + overlay handle (drag
  ratio, `Split <a>/<b>` badge, double-click reset 0.5, Esc restore). The Split menu row
  `split:stack` ("Stack panes top and bottom", checked when stacked) toggles the orientation
  while preserving the active split.
- **Split menu** (`src/ui/overlays/split_menu.blood`): 324 px popover (y = 50, right 10,
  ~407–441 px tall, fits 1280×800): (1) Split terminal, (2) Stack panes top and bottom,
  (3) Maximize terminal, (4) Split terminal & Files, (5) Maximize SFTP, (6) boxed "Files dock
  position" 4-way rail Right / Left / Bottom / Top + helper, (7) footer `Ctrl Shift S` +
  "toggles the Files dock". Helpers follow C++ `buildItems` plus stacked/dock-side variants
  ("On — two stacked terminal panes…", "On — Files docked to the left/right/below/above the
  terminal.").
- **SFTP header buttons** (`src/ui/sftp/header_toolbar.blood`): the full SFTP header has "Split"
  (`layout:split`, Active while docked) and "Maximize terminal" (`layout:terminal`); the dock
  header has maximize Files (`layout:sftp`, ArrowRight) and close (`layout:terminal`, X).
- **Pointer cursor (post-v0.2.2, on `main`; not in the published v0.2.2 binary):** hovering an
  enabled single-line field (`rep_field`) or text area (`rep_text_area`) shows the I-beam
  (`cursor:text`); disabled fields attach no hover handler. The sidebar edge, Left/Right Files
  dock divider and side-by-side split divider show ResizeEW (`cursor:ew`); the Top/Bottom dock
  divider and stacked split divider show ResizeNS (`cursor:ns`); everywhere else is the default
  arrow (`cursor:default`). Hover is reported by `on_input` Move/Leave on `rf-<key>` field
  containers, the text area and `rep_resize_handle`. `cursor:*` commands are handled by
  `rep_cursor_cmd` in `src/app/window.blood` through a state-only fast path in `rep_update` (no
  `rep_cmd`, live pumps, timers or persistence), and `run_rep` applies `s.cursor_kind` after each
  turn via `Runner.with_window(ui.app.MAIN, ...)` →
  `ui.Window.set_cursor(ui.PointerCursor.from_raw(...))` (unchanged shapes are deduped, so no FFI
  on most turns). The resize shape persists while dragging even if the pointer leaves the handle;
  releasing outside resets to the arrow. Covered by `src/app/actions/cursor_tests.blood` (3
  tests) and a manual live-window `GetCursorInfo` check (`--scene host-editor`: IBEAM over
  Label/Hostname/Port, ARROW on helper text; `--scene workspace`: SIZEWE at sidebar x = 284..291,
  ARROW at x ≥ 292). Buttons and clickable rows keep the arrow.
- **Limits:** no hand/pointer cursor over buttons or clickable rows (only the I-beam over text
  inputs and EW/NS over resize handles are wired; `ui` has no declarative per-node cursor
  attribute, so app hover handlers drive it); `ui` has no gradient surface, so the resting handle
  seam is a stepped 3-piece accent line and hover brightens it rather than switching to a
  full-height line (dragging shows the full-height line); Top/Bottom docks at the 276 px auto
  height leave ~78 px per SFTP pane (header + breadcrumbs only until enlarged); double-click
  resets use the engine's 400 ms / 4 pt double-click window; there is no single "reset whole
  layout" command (double-click each handle).

### Live CRUD

Hosts, groups, keys, known hosts, snippets and forwarding rules persist through the vault
(`save_host`, `delete_host`, `save_group`, `save_known_host`, `save_snippet`, `save_forward` and
their delete helpers).

- Host editor save/edit/delete/groups work live; deleting a group clears the forward rule and
  closes affected tabs (cascades forward rule delete / tab close).
- Keychain: generate (`generate_and_save_key`); delete via the new `vault.delete_key` (toast
  `"Key removed"`, FK RESTRICT plus a UI in-use guard). Import shows the reference copy
  `"Importing existing key files isn't available in this build yet. Generate a new Ed25519 key
  instead."`; passphrase-protected generation shows `"Passphrase-protected generated keys aren't
  supported in this build yet. Leave the passphrase blank."`.
- Known-hosts delete, snippet save/delete, forwarding save/delete and the auto-start toggle all
  persist. Snippet run/paste in a live session keep their info toasts (`"Running/Pasting snippets
  in a live session isn't available yet"`).
- Sidebar favorite stars (`host-star:`) persist via `save_host` (password kept). Quick connect
  does not create saved hosts: an existing saved-host match opens it; new hosts are created in the
  host editor.

### `.bloodterm` export

- Every user-visible export file uses the `.bloodterm` extension: default name
  `cppterm-export-2026-12-25.bloodterm`, validation `"Export files end in .bloodterm."`, UI copy
  `"portable .bloodterm file"`, demo/test names. Internal envelope compatibility identifiers are
  unchanged (`rustyterm-export` format id, export AAD, `RustyTerm:vault:` domain,
  `RUSTYTERM_DATA_DIR`).
- Live `ie:export-submit` validates, builds the payload with `rep_export_build_session`, opens the
  native Win32 Save dialog (`GetSaveFileNameW`, `@repr(C) OpenFileNameW` 152 B; filter
  `*.bloodterm`, default extension `bloodterm`, title `"Save BloodTerm export"`), appends
  `.bloodterm` if missing, writes the UTF-8 file, and toasts `"Export cancelled"` /
  `"Plain-text export ready"` / `"Encrypted export ready"` / `"Export failed: …"`.
- Live import commands set `"Importing export files isn't available in this build yet."`. Demo
  export/import is unchanged.

### Local forwarding (`-L`)

`src/ssh/tunnel.blood` (`TunnelConn`, `open_tunnel` = `connect_auth` + RFC 4254 `direct-tcpip`
`CHANNEL_OPEN`, `tunnel_pump` relay, `tcp_listener_listen/accept/port`, `tunnel_close`) plus the
runtime in `src/app/live/forward.blood`, wired into `rep_update` (`.Cmd` / `.Tick` / `.WinSize`).

- `fwd:start:<id>` toggles start/stop (routed via intents; the pump owns `fwd_running` and
  listeners); `fwd:stop:<id>` stops. Only `.Local` rules run — `.Remote`/`.Dynamic` show the info
  toast `"Only local (-L) forwarding is available in this build."`. A rule needs its host
  connected (`"Connect to <label> first to start this forward."`).
- Starting binds the listener and toasts `"Forward started: <route>"` / `"Forward stopped:
  <route>"`; errors read `"Couldn't start <name>: …"`. Accepted clients are capped at one per tick
  → blocking `open_tunnel` → `tunnel_pump` relay; per-connection errors toast `"Couldn't forward to
  host:port: …"`, rate-limited to once per 3 s.
- Auto-start rules start on host connect and stop when the host disconnects; a user stop latches
  `auto_blocked` and a bind/auth failure latches `auto_failed` (both reset on disconnect, rule
  edit or toggle). Edits reconcile (restart if bind/target/host changed, stop if non-local or host
  gone); deleting a rule queues a quiet stop; lock/boot close listeners and tunnels. The
  `src/ssh/runtime.blood` reply to incoming `CHANNEL_OPEN` was fixed to RFC 4254.
- **Limits:** per-connection SSH login blocks the tick (dial 2 s / handshake 2.8 s), there is no
  channel multiplexing, no `-R`/`-D`, and EOF closes both directions.

### Shortcuts and input

- Global bindings live on the shell root only while **Unlocked** and **no overlay is open**, using
  `ui.Mods.cmd` (Control on Windows/Linux, Command on macOS; note `Mods.ctrl` is Win/Super on
  Windows):

  | Shortcut | Action |
  |---|---|
  | `Ctrl+K` | Command palette (focuses the query field via `ui.Cmds.focus`) |
  | `Ctrl+Shift+N` | New host editor |
  | `Ctrl+Shift+L` | Lock vault |
  | `Ctrl+Shift+S` | Toggle files dock on its stored side (no tabs: no-op) |
  | `Ctrl+,` | Settings |
  | `Ctrl+B` | Toggle sidebar |
  | `Ctrl+Tab` / `Ctrl+Shift+Tab` | Next / previous tab |

- Palette: `Ctrl+K` closes it, Tab is swallowed, Up/Down and Enter work. `Esc` closes overlays
  and cancels confirm sub-states (host delete, keychain remove, known-host delete, snippet
  delete/run, forwarding delete, restart confirm, SFTP inline bar); `Esc` on the host-key prompt
  cancels it; `Esc` during a resize-handle drag cancels it and restores the stored width
  (`layout:drag-cancel`).
- Focused overlay form fields submit on Enter (`rep_field_enter`, focus-owned). Live terminal
  input consumes keys while focused (like C++). The modal overlay wrapper `rep-ov-host`
  (`overlay: true, blocks_input: true`) and the toast layer `rep-toast-layer` live in
  `src/ui/root.blood`.

### Updater

Core in `src/updater/*` (version, text, meta, verify, transport, state, stage, errors, updater +
6 test files, 41 tests) and signing tool `scripts/sign-release.py` (`manifest` / `sign` /
`verify`). The offline Ed25519 signing seed comes from env `BLOODTERM_UPDATE_SIGNING_KEY` (fallback
`UPDATE_SIGNING_KEY`) as an unpadded base64url 43-char seed; the signer cross-checks that the seed
derives the embedded release pubkey. The seed is kept offline outside the repo and is never
committed (never printed/logged/written by the scripts).

Release contract:

- Public repository **`systemEDOM/bloodterm`**; current version **`0.2.2`**; previous release
  **v0.2.1** at <https://github.com/systemEDOM/bloodterm/releases/tag/v0.2.1> (0.2.1 binaries).
  The **v0.2.2** release at <https://github.com/systemEDOM/bloodterm/releases/tag/v0.2.2> is
  published by the GitHub Actions [Release workflow](#build-release-and-signing) when tag
  `v0.2.2` is pushed, with assets `bloodterm-0.2.2-windows-x64-updater-payload.bin`,
  `BloodTerm-0.2.2-x64.exe`, `SHA256SUMS.txt` and `SHA256SUMS.txt.sig` (64 B raw Ed25519). The
  Release workflow also builds the same four files as downloadable workflow artifacts on every
  run (including `workflow_dispatch` dry runs, which do not publish).
- Latest API: `https://api.github.com/repos/systemEDOM/bloodterm/releases/latest`. Only stable
  tags `vX.Y.Z` are candidates (drafts/prereleases ignored). The updater only considers releases
  newer than `APP_VERSION`, with the exact payload asset name for the candidate version.
- Verification order: signature over the exact manifest bytes → manifest parse → entry for the
  payload asset → payload download (cap 256 MiB / 600 s) → SHA-256 + size. The embedded Ed25519
  release public key (hex) is
  `fb339d19fbad297339624e654d4126921ba8ae0e5862e906b2730ee52ef87f3d`.
- State: `updater-state.json` in the data dir (atomic `.tmp` + rename, 24 h throttle, corrupt or
  > 64 KiB → defaults, records only completed API outcomes). Staging: `<exe>.new` + `<exe>.new.meta`
  (`.part` + rename). Apply/rollback: rename retries at 50/150/400 ms, relaunch, rollback after
  two further unconfirmed starts (third start), `failed_version`, `confirm_healthy`.
- Transport: hardened system `curl.exe` via `std.sys.Process` (no shell, HTTPS-only allow-listed
  GitHub hosts, timeouts, response caps, curl exit 63 → TooLarge, 22 + 403/429 → RateLimited).
  Metadata timeout 60 s, payload 600 s, API body cap 2 MiB, manifest cap 256 KiB, notes cap 4 KiB.

App integration (`src/app/live/updater.blood`, `RepUpdaterState` in `RepState`):

- Startup apply runs in `run_rep` (live interactive only). After unlock the app calls
  `confirm_healthy` and schedules a throttled auto-check via the deferred `updater:auto-check`
  command; housekeeping runs on `RepMsg.Housekeep`.
- Manual check, download and restart are available from the Settings → Updates card
  (`settings-update-now`, `settings-update-download`, `settings-update-notes`,
  `settings-update-restart`, `settings-update-github`, plus the existing update switches).
- **v0.2.2 check-button fix (`op_ready` latch):** commands queue an operation and arm a deferred
  `updater:op` timer; `RepUpdaterState.op_ready` stays false until that message arrives, so
  `rep_upd_pump` skips the queued check/download/restart on the click turn. The "Checking for
  updates…" / "Downloading…" phase therefore paints first, and "Check again" no longer looks
  dead when the app is already up to date (previously the synchronous curl ran in the same update
  as the click). Regression test "rep updater: pump waits for updater:op so Checking paints
  first" in `rlive_updater_tests`.
- When an update is Ready, a 32 px strip appears above the status bar (`Update vX.Y.Z ready`,
  `Restart now` / `Later` / `Release notes`, ids `update:restart`, `update:later`,
  `update:notes`). Restart shows a confirm modal when live sessions exist
  (`update-confirm-restart` / `update-confirm-cancel`); confirming auto-locks the vault keeping
  the device credential and relaunches.
- `update:later` hides the strip for this session. Env kill switch `BLOODTERM_NO_UPDATER=1`
  (legacy `CPPTERM_NO_UPDATER` accepted as fallback). The updater is skipped in demo, snapshot,
  headless and `--list-scenes` runs. Sync curl work runs deferred after the painting phase, so
  the UI blocks for the curl duration (normal check < 2 s, metadata cap 60 s, payload cap 600 s).
- Core is offline-tested via mocks; real GitHub release assets exist for v0.2.1 (verified) and
  v0.2.2 (built, signed, verified and uploaded as workflow artifacts by the Release workflow; the
  tag push publishes them). The interactive GUI updater path is **not exercised end-to-end by
  automation**.

### Theme, motion and polish

- One appearance: **Blood Charcoal** (`src/ui/theme.blood`): window bg `#111113`, sidebar/status
  frame `#0D0D10`, accent `#dc2626`, brand mark `#dc1f3a`, text `#f4f4f5`, terminal canvas
  official "Blood Dark" (`#0F1116` / `#E0E4EB` / cursor `#F0525F`), DWM title bar `#0D0D10` /
  `#F4F4F5` / `#27272A`. Settings → Appearance keeps only **Reduce motion**.
- Engine-native motion (`src/ui/motion.blood`): TOUCH 0.14 s, PRESENCE 0.17 s, RISE 0.20 s,
  GLIDE 0.26 s critically damped springs; `WindowSpec.motion = Instant` for
  `settings.reduce_motion`, snapshots or `--headless-render`.
- Overlay and confirm exit ghosts: `fade_exit: true` on `m_layer_style` / `m_rise_style`; exit
  ghosts are non-interactive and disabled under `MotionPref.Instant`/snap.
- Toasts: 3.6 s TTL swept by the live 500 ms `.Housekeep` tick (`rep_toasts_sweep`; live clock
  `s.now_ms = rep_now_ms()`, monotonic `next_toast_id` across live boot; first armed on the first
  live `.Cmd`/`.Tick`, stops when locked with no toasts).
- SFTP drag ghost chip (decorative, clamped, follows the pointer via `sftp:drag-begin` /
  `sftp:drag-move` / `sftp:drag-pos` coordinates).
- Working-set trim: `K32EmptyWorkingSet` on the minimize transition (housekeeping poll +
  `IsIconic`).
- **Not done:** palette scroll-into-view — `ui` v0.0.26 exposes no public scroll-offset API for
  `v.scroll`, the engine `Ephemera` scroll setters are unreachable from app code, and
  `VList.scroll_to` only exists for `v.list`.

## Memory use

Measured with `scripts\measure-memory.ps1` on the final build (windowed, `--scene workspace`, 6 s
settle). The script samples `WorkingSet64`, `PrivateMemorySize64` and the perf counter
`WorkingSetPrivate` (Task Manager's "Memoria"):

| Configuration | WorkingSet64 | PrivateMemorySize64 | WorkingSetPrivate (Task Manager) |
|---|---:|---:|---:|
| Default (`BLOOD_UI_CLEARTYPE=0` set by `win_prepare_env`) | 91.6 MB | 102.6 MB | **64.1 MB** |
| `BLOODTERM_LOW_MEMORY=1` (maps to `BLOOD_UI_PREFER_WARP=1`) | 73.7 MB | 88.4 MB | **42.0 MB** |
| `BLOOD_UI_CLEARTYPE=1` (ClearType RGBA atlas on) | 123.7 MB | 151.0 MB | 96.2 MB |

How the defaults work (`win_prepare_env()` in `src/platform/win.blood`, called at the top of
`main()` before any Runner opens a window):

- **`BLOOD_UI_CLEARTYPE=0`** is set process-locally when the variable is unset/empty: grayscale
  text AA avoids the ClearType RGBA atlas. A value you set yourself (`BLOOD_UI_CLEARTYPE=1`, etc.)
  is never overridden.
- **`BLOODTERM_LOW_MEMORY=1`** is an app-level switch mapped to the official upstream env
  `BLOOD_UI_PREFER_WARP=1` when that variable is unset/empty. It selects WARP software rendering:
  ~42 MB Task Manager private WS at the cost of CPU-rendered frames — an emergency low-memory
  option, not the default.
- Working-set trim (`win_trim_working_set`, `K32EmptyWorkingSet` on `GetCurrentProcess`) runs once
  on the not-minimized → minimized transition, detected by the 500 ms housekeeping poll
  (`win_main_window_minimized` via `IsIconic`).
- All 7 registered fonts (4 Montserrat + 3 JetBrains Mono) are genuinely used; none is dropped.
- No Settings toggle for low-memory mode exists (env only). Old fork-vendor memory figures no
  longer apply; see [Historical notes](#historical-notes-superseded).

## UI architecture

Full description: [`UI_ARCHITECTURE.md`](UI_ARCHITECTURE.md). Summary:

```text
main.blood ──► win_prepare_env(); run_rep(args)
                    │
                    ▼
        Runner<ui.app.Main, RepMsg>  ──►  src/app (state, commands, I/O, live runtime) + src/ui (draws RepState)
                    ▲                              │
                    └── RepMsg (Cmd/Edit/TermInput/Tick/Housekeep/WinSize/Quit) ──┘
```

- Views are functions `rep_x_view(s: RepState, t: theme.Palette, mut v: ui.View<RepMsg>)`: they
  **read** `RepState` directly and emit `RepMsg`; they never mutate state or do I/O. All mutation
  and I/O live in `src/app/` (`rep_update`, `rep_cmd*`, `rep_edit`, live/auth/sftp/forward/updater
  handlers). That is a partial separation (views still see the state struct) and matches the
  CppTerm port.
- Libraries are UI-free: `src/model`, `src/crypto`, `src/vault`, `src/ssh` (SSH/SFTP client +
  tunnel helpers), `src/updater` (self-updater core), `src/platform` (Win32 FFI wrappers).
  `src/ui/theme.blood` is the shared palette module.

## Libraries (`model`, `crypto`, `vault`, `ssh`, `updater`)

- **Vault format compatibility**: SQLite schema v1 (`vault_meta`, `groups`, `ssh_keys`, `hosts`,
  `known_hosts`, `snippets`, `port_forwards`, `settings`), `PRAGMA user_version = 1`, foreign keys
  + WAL, same natural keys and validation rules from `rustyterm-core`. `bsqlite`'s read-only
  opener refuses a WAL database while a `-shm` file exists on Windows (`Error.Busy`), so every
  vault connection goes through bsqlite's writer, which reads pending WAL frames and checkpoints
  on close.
- **Crypto**: Argon2id (64 MiB, 3 iterations, 1 lane, 16-byte salt, 32-byte key) via
  `std.crypto`; XChaCha20-Poly1305 built from HChaCha20 + RFC 8439 ChaCha20-Poly1305; sealed blob
  `0x01 || nonce(24) || ciphertext || tag(16)`; AAD `vault_id|table|record_id|field`. Verified by
  unlocking and decrypting a vault created by the Rust binary.
- **Device unlock (keychain)**: wraps the vault DEK under a random 32-byte keychain key stored in
  Windows Credential Manager (`CRED_TYPE_GENERIC`), with the wrapped blob using the same sealed
  layout and AAD; pure-FFI `CredWriteW`/`CredReadW`/`CredDeleteW` wrappers in
  `src/platform/win.blood`.
- **Ed25519 key generation** (`src/vault/keygen.blood`): unencrypted `openssh-key-v1` private
  armor from `std.crypto` Ed25519, vault save helpers, tests. Key deletion lives in
  `vault.delete_key` (FK RESTRICT, UI in-use guard).
- **Export v1** (`src/vault/export/`): envelope build, collect, JSON, parse/decrypt (plain and
  encrypted envelopes, Argon2id + XChaCha20-Poly1305, envelope AAD), `rep_export_build_session`
  for live export; tests cover build/parse/round trip.
- **SSH-2 client in Blood** (`src/ssh/`, `bloodterm.ssh`): version exchange, KEXINIT,
  `curve25519-sha256`, exchange hash + `ssh-ed25519` host-key verification before auth,
  `chacha20-poly1305@openssh.com` packet cipher, password auth, Ed25519 public-key auth
  (unencrypted OpenSSH keys), PTY `xterm-256color`, shell, resize, channel data/exit, SFTP v3 on a
  second connection, and RFC 4254 `direct-tcpip` tunnels (`tunnel.blood`). Structured failures:
  `HostKeyUnknown`, `HostKeyMismatch`, `AuthFailed`. Module tests run against the synthetic
  dev server (no-op without its banner); the replica UI wires these clients into live SSH tabs,
  live SFTP and local `-L` forwarding.
- **Updater core** (`src/updater/`, `bloodterm.updater`): semver parsing/ordering, release
  metadata, checksum manifest parsing, Ed25519 verification, SHA-256, state file, staged apply /
  rollback, hardened curl transport. Offline-tested via mock transports; no UI imports.

## Coverage

| Area | State |
|---|---|
| UI scenes / theme | **Done**: 33 scenes, Blood Charcoal dark, replica widgets, engine-native motion; captures via `verify_scenes.py` (33/33) |
| Default launch / live boot | **Done**: no-arg launch boots live (`rep_live_boot`); Onboarding when no vault exists, otherwise Locked; headless no-arg shows the locked screen |
| Demo mode | **Done**: `--scene NAME` (33 scenes), `--demo`, `--replica`; demo command logic for every overlay, SFTP demo commands/transfers, terminal demo model |
| Vault create / unlock / lock | **Done (live)**: create vault, master-password unlock, device unlock via Credential Manager, explicit lock |
| Windows device unlock (keychain) | **Done (live)**: enable / unlock / disable via pure-FFI Credential Manager wrappers |
| Vault CRUD (hosts, groups, keys, known hosts, snippets, forwards) | **Done (live)**: save/edit/delete persist through the vault; key generate + delete; key import and passphrase-protected generation show documented not-available messages |
| SSH connect + terminal | **Done (live)**: deferred connect, TOFU/mismatch Host Key flow, `vt` grid render, `TermInput` keyboard, pane-synced resize; limits listed under [Known gaps](#known-gaps-and-limitations) |
| SFTP | **Done (live)**: browse, breadcrumbs, refresh, mkdir/rename/delete both sides, uploads via `.part` + rename, downloads, cancellable queue, error strip; folder transfer unsupported |
| Settings persistence | **Done (live)**: `app.settings.v1` settings row; Appearance keeps Reduce motion (theme fixed dark) |
| Workspace restore | **Done (live)**: `workspace.json` save/restore (Disconnected tabs, never auto-connects) |
| Key generation | **Done (live)**: Ed25519 OpenSSH keygen wired into the keychain overlay; import/passphrase-protected generation not available |
| Export v1 | **Done (live)**: `.bloodterm` envelope build + native Win32 Save dialog + UTF-8 write; live import not available (`"Importing export files isn't available in this build yet."`) |
| Port forwarding | **Done (live, local `-L`)**: start/stop, auto-start rules, listener + `direct-tcpip` relay; `-R`/`-D` not available |
| Shell layout (v0.2.2) | **Done**: drag-resize sidebar / Files dock / terminal split, 4-side Files dock (Right/Left/Bottom/Top), stacked or side-by-side split, 324 px Split menu, SFTP header Split / Maximize terminal and dock maximize / close buttons, double-click reset + Esc cancel, drag size badges; **hover pointer cursor** (post-v0.2.2 on `main`): I-beam over enabled fields/text areas, ResizeEW over sidebar edge / Left-Right dock / side-by-side split, ResizeNS over Top-Bottom dock / stacked split, arrow elsewhere, kept while dragging; limits: no hand cursor over buttons/rows, stepped resting seam (no gradient surface), compact panes in short Top/Bottom docks, no single reset-all command |
| Updater | **Done**: signed updater against `systemEDOM/bloodterm`; current version 0.2.2 (v0.2.2 published by the Release workflow on tag push; v0.2.1 is the previous release); `op_ready` latch so Checking/Downloading paints before the blocking work; 41 core tests; Settings card, strip, restart confirm; GUI path not E2E-tested by automation |
| Release pipeline | **Done**: GitHub Actions Release workflow (`.github/workflows/release.yml`, `windows-latest`): `workflow_dispatch` dry run (build/test/package/sign + workflow artifacts, no publish) and tag `v*` push (also publishes the GitHub release); `UPDATE_SIGNING_KEY` secret holds the offline Ed25519 seed |
| Global shortcuts / Escape | **Done**: 7 global chords, Esc cancels/closes (and cancels resize drags), Enter submits focused form fields |
| Overlay fade-out / toast TTL polish | **Done**: `fade_exit` ghosts, 500 ms housekeep toast sweep, SFTP drag ghost; palette scroll-into-view not done |
| Tests | **212/212**: 45 test files; dev-server-gated tests need the running synthetic server (stale banner fails them); `layout_tests.blood`, `cursor_tests.blood` + updater `op_ready` regression included |
| Binary size | **7,332,864 B** (~6.99 MiB) release (`--opt z --lto full`); optional `-Upx`, not kept by default |

Security notes: secrets live in `RepState` (`str`/`[u8; 32]`) without zeroizing drops; SQLite
`secure_delete` is not set (bsqlite rejects it); sealed data is still encrypted at rest. Do not
use for production secrets.

## Screenshots and scene verification

Current captures (`target\shots\rep_<scene>.png`, 2560×1600, all **Blood Charcoal dark**).
`python scripts\verify_scenes.py --frames 4` (2026-12-29 verification) captured **33/33 scenes
OK** and compared **33/33** against the CppTerm reference snapshots: pooled **>tol8 99.9818%**
(134,060,385 / 134,084,784) and **>tol48 43.6130%**. Colour differences vs CppTerm are expected
because the theme is intentionally Blood Charcoal dark; the diffs are diagnostic, not a colour
parity gate.

- Auth: `rep_onboarding.png`, `rep_onboarding-errors.png`, `rep_locked.png`, `rep_locked-error.png`
- Shell / terminal: `rep_workspace.png`, `rep_empty-session.png`, `rep_empty-hosts.png`,
  `rep_split.png`, `rep_light.png` (same pixels as `rep_workspace.png`; `light` renders dark)
- SFTP: `rep_sftp.png`, `rep_sftp-empty.png`
- Overlays: `rep_host-editor.png`, `rep_host-editor-new.png`, `rep_host-editor-errors.png`,
  `rep_keychain.png`, `rep_keychain-generate.png`, `rep_keychain-import.png`, `rep_known-host.png`,
  `rep_known-host-confirm.png`, `rep_host-key.png`, `rep_host-key-mismatch.png`, `rep_snippets.png`,
  `rep_forwarding.png`, `rep_forwarding-new.png`, `rep_import.png`, `rep_import-file.png`,
  `rep_import-preview.png`, `rep_import-done.png`, `rep_export-ready.png`, `rep_export-plain.png`,
  `rep_settings.png`, `rep_palette.png`, `rep_palette-connect.png`

Historical / outdated captures may still exist in `target\shots\` (old branding, earlier themes,
removed pre-replica app captures, RustyTerm 0.2.1 references); they are not current. `target\`
holds only `bloodterm.exe` after a release build, and `verify_scenes.py` writes captures into
`target\shots\` / `target\snapdiff\` when run.

## Build, release and signing

```powershell
# Release build -> target\bloodterm.exe (7,332,864 B, ~74 s warm / ~107 s cold)
powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -Release

# Package release assets into dist\ (builds unless -SkipBuild) and write SHA256SUMS.txt
powershell -ExecutionPolicy Bypass -File scripts\package-release.ps1 -Version 0.2.2

# With the offline signing seed present in the environment, package-release also signs + verifies
$env:BLOODTERM_UPDATE_SIGNING_KEY = '<43-char unpadded base64url Ed25519 seed>'
powershell -ExecutionPolicy Bypass -File scripts\package-release.ps1 -Version 0.2.2
Remove-Item Env:\BLOODTERM_UPDATE_SIGNING_KEY

# Or drive the signer directly
python scripts\sign-release.py manifest dist dist\bloodterm-0.2.2-windows-x64-updater-payload.bin dist\BloodTerm-0.2.2-x64.exe
python scripts\sign-release.py sign dist\SHA256SUMS.txt dist\SHA256SUMS.txt.sig
python scripts\sign-release.py verify dist\SHA256SUMS.txt dist\SHA256SUMS.txt.sig
```

- `package-release.ps1` (default `-Version 0.2.2`) copies `target\bloodterm.exe` to
  `dist\bloodterm-<ver>-windows-x64-updater-payload.bin` and `dist\BloodTerm-<ver>-x64.exe`,
  writes `dist\SHA256SUMS.txt` (LF lines `<64 lowercase hex>  <basename>`), and when
  `BLOODTERM_UPDATE_SIGNING_KEY` (fallback `UPDATE_SIGNING_KEY`) is set signs the manifest to
  `dist\SHA256SUMS.txt.sig` and verifies it. The seed is never printed, logged or written by the
  scripts, and a seed that does not derive the embedded release public key is refused.
- **GitHub Actions Release workflow** (`.github/workflows/release.yml`, `windows-latest`):
  - triggers: `workflow_dispatch` (build, test, package and sign; uploads workflow artifacts; no
    publish) and tag pushes `v*` (also publishes the GitHub release with
    `gh release create <tag> <4 assets> --generate-notes --latest`);
  - steps: checkout → `ilammy/msvc-dev-cmd@v1` → install Blood 0.0.26 via
    `https://blood-lang.org/install.ps1` into the runner temp directory (`BLOOD_TOOLCHAIN_DIR`) →
    `pip install cryptography` → cache `%LOCALAPPDATA%\blood\cache` keyed on `package.lock` →
    validate versions (`package.blood` = `APP_VERSION` = `REP_SET_VERSION` = tag `vX.Y.Z`) →
    `blood pkg fetch` → `blood check --offline` → `BLOOD_NO_VERDICT_CACHE=1 blood test --offline`
    → `scripts\package-release.ps1 -Version <ver>` (signs with the repository secret
    `UPDATE_SIGNING_KEY`) → upload workflow artifacts → on tags, publish the GitHub release;
  - a `workflow_dispatch` run succeeded (Blood 0.0.26 install, deps fetch, tests, Release build,
    signed + verified manifest, artifacts uploaded). Repository secret `UPDATE_SIGNING_KEY` holds
    the offline Ed25519 seed; it is never committed or printed. `scripts\env.ps1` is CI-portable
    (resolution: `BLOOD_TOOLCHAIN_DIR` → local dev `bloodshot\v0.0.26` →
    `%LOCALAPPDATA%\Programs\Blood`; local LLVM/xwin overrides only when the dev tree exists).
- Previous GitHub release **v0.2.1** assets: `bloodterm-0.2.1-windows-x64-updater-payload.bin`,
  `BloodTerm-0.2.1-x64.exe`, `SHA256SUMS.txt` (204 B), `SHA256SUMS.txt.sig` (64 B raw Ed25519);
  the local `dist\` still holds those four v0.2.1 artifacts. The **v0.2.2** assets
  (`bloodterm-0.2.2-windows-x64-updater-payload.bin`, `BloodTerm-0.2.2-x64.exe`,
  `SHA256SUMS.txt`, `SHA256SUMS.txt.sig`) are produced by the Release workflow when tag `v0.2.2`
  is pushed and published at
  <https://github.com/systemEDOM/bloodterm/releases/tag/v0.2.2>.
- **Version bump checklist:** update together `package.blood` (`version`),
  `src/updater/updater.blood` (`APP_VERSION`), `REP_SET_VERSION` in
  `src/ui/overlays/settings.blood`, `REP_AUTH_VERSION` in `src/ui/auth/helpers.blood`,
  `scripts\package-release.ps1`'s default `-Version`, and the version assertions in
  `src/updater/version_tests.blood`. Push `main`, then tag `vX.Y.Z` and push the tag — the
  Release workflow builds, tests, signs and publishes the GitHub release (the
  `UPDATE_SIGNING_KEY` repository secret is required). Manual local equivalent:
  `scripts\package-release.ps1 -Version X.Y.Z` with `BLOODTERM_UPDATE_SIGNING_KEY` set; a
  `workflow_dispatch` run is a no-publish dry run.
- In-app updater environment kill switch: `BLOODTERM_NO_UPDATER=1`. More build flags, headless
  capture and signing details: [BUILD.md](BUILD.md).

## Comparison (historical RustyTerm benchmark)

The Rust + Rune measurements were taken on 2026-12-27 and are kept as a historical benchmark; the
BloodTerm column reflects the current single app (2026-12-29). The numbers are not
apples-to-apples.

| Metric | Rust + Rune (2026-12-27) | BloodTerm (current, 2026-12-29) |
|---|---:|---:|
| Source | 105 `.rs` files, **67,236** lines (incl. tests) | **192** `.blood` files, **63,263** lines (incl. tests). No C/H sources, no `vendor/`. |
| Release binary | 23,526,912 B (22.4 MiB), fat LTO `opt-level="z"` | **7,332,864 B (~6.99 MiB)**, `--opt z --lto full` (single replica app; manifest icon/VERSIONINFO included). Optional UPX not kept. |
| Build output folder | 77+ GB before cleanup (`target`) | **target holds only `bloodterm.exe`** (toolchain outside project). |
| Resident memory (windowed, 6 s) | 43.1 MB WS / 17.4 MB private bytes (demo; not re-measured) | `--scene workspace` default: **91.6 MB WS / 102.6 MB private / 64.1 MB private WS**; ClearType on: 123.7 / 151.0 / 96.2 MB; `BLOODTERM_LOW_MEMORY=1` (WARP): 73.7 / 88.4 / **42.0 MB** |
| Tests | 200+ (vault, ssh, terminal, app, ui) | **212/212** (45 test files; dev-server-gated tests need the synthetic server running) |

Interpretation: the binary is **~3.2x smaller** than Rust's 22.4 MiB and the Blood source is
~1.06x smaller (67,236 → 63,263 lines) while covering live SSH/SFTP/forwarding/updater and the
resizable layout. Resident memory is higher in the default configuration because upstream
v0.0.26 engine caps/atlas/caches are larger (and the 64.1 MB figure is private WS, a different
metric from Rust's WS/private bytes); the WARP low-memory option lands at ~42.0 MB Task Manager
private WS. Feature parity is broad but not total — see
[Known gaps and limitations](#known-gaps-and-limitations). Earlier builds (for example the P0.5
build with vendor-patched UI and 13 tests) are superseded.

## Known gaps and limitations

- **Live terminal:** no scrollback, mouse wheel, mouse reporting, selection, copy, right-click
  menu, or Ctrl+V paste; wide/grapheme glyph handling is approximate; the terminal needs a click
  to take keyboard focus (no auto-focus); connections close on tab close/lock but not explicitly
  on window quit.
- **Forwarding:** only local `-L` rules run; `.Remote`/`.Dynamic` show `"Only local (-L) forwarding
  is available in this build."`. Each accepted client performs a blocking SSH login inside the
  tick (dial 2 s / handshake 2.8 s), there is no channel multiplexing, and EOF closes both
  directions.
- **SFTP:** folder transfer is unsupported (`"Folder transfer isn't supported yet."`); ephemeral
  quick-connect tabs need an open host session (`"Open a host session before browsing files."`);
  transfers run one per tick and are cancellable while queued; a focus/hide/lock/tab close
  detaches the client once active transfers finish.
- **Auth / CRUD:** SSH agent auth is not available; key import is not available (`"Importing
  existing key files isn't available in this build yet. Generate a new Ed25519 key instead."`);
  passphrase-protected generated keys are not supported; snippet run/paste in live are info
  toasts; quick connect does not save hosts; live export import shows `"Importing export files
  isn't available in this build yet."`.
- **Shell layout:** no hand/pointer cursor over buttons or clickable rows (hover cursors are wired
  only for the I-beam over enabled text inputs/text areas and EW/NS resize arrows over the layout
  handles; `ui` has no declarative per-node cursor attribute); no gradient surface in `ui`, so the
  resting handle seam is a stepped 3-piece accent line and hover brightens rather than becoming a
  full-height line (dragging shows the full-height line); Top/Bottom docks at the 276 px auto
  height leave ~78 px per SFTP pane (header + breadcrumbs only until enlarged); double-click
  resets use the engine's 400 ms / 4 pt window; there is no single "reset whole layout" command
  (double-click each handle: sidebar 292, dock auto, split 0.5).
- **Palette:** scroll-into-view is not implemented (`ui` v0.0.26 has no public scroll-offset API
  for `v.scroll`; engine `Ephemera` setters are unreachable from app code; `VList.scroll_to` only
  applies to `v.list`).
- **Updater:** the interactive GUI restart/relaunch path is not exercised end-to-end by
  automation (core is offline-tested with mocks; the Release workflow builds, signs and verifies
  the v0.2.2 assets and a `workflow_dispatch` run uploaded them, while the tag push publishes);
  curl work is synchronous and runs after the paint phase, so the UI blocks for its duration
  (normal check < 2 s, metadata cap 60 s, payload cap 600 s); the updater is disabled in
  demo/snapshot/headless/`--list-scenes` runs and via `BLOODTERM_NO_UPDATER=1`.
- **RAM:** no Settings toggle for low-memory mode (env only); memory is higher than the old
  vendor-patched fork due to upstream engine caches/atlas.
- **Security:** secrets in `RepState` are not zeroized on drop; SQLite `secure_delete` is off.
- **Release:** the v0.2.2 GitHub release is published only after tag `v0.2.2` is pushed and the
  Release workflow succeeds; the repository secret `UPDATE_SIGNING_KEY` must be present (never
  commit or print the seed).

## Historical notes (superseded)

- **Removed RustyTerm-port app (2026-12-28):** the legacy `src/legacy/` slice, its
  `--legacy` flag, `run_legacy`, the `bloodterm.vm` auth view models and `ui.kit` screens were
  deleted. The replica is the only app; `vt` was later re-added as a direct dependency for the
  live terminal emulator.
- **Old vendor-patched `ui` fork (v0.0.23):** `vendor/{ui,vt,...}` with BloodTerm brand patches
  (Navy & Azure palette, custom glyph atlas/frame ring/caches, `BLOODTERM_LOW_MEMORY` inside
  vendored C sources) was removed with the move to official v0.0.26 `.Blood` packages and the
  pure-Blood FFI layer; its memory numbers and alias description are obsolete.
- **C sources:** `src/win/chrome_win.c`, `src/platform/win_chrome.blood` (`WinChrome`), and
  `src/win/env_win.c` plus the `c_sources`/c_flags build path were deleted; replaced by
  `src/platform/win.blood` (`WinSys`) + `package.blood` FFI/manifest.
- **Old theme pass:** "Navy & Azure" with System/Dark/Light switching and light title bar
  captures; superseded by Blood Charcoal (dark only).
- **Old RustyTerm parity pass and P0.5 snapshot baseline:** pre-replica captures and the earlier
  masked CppTerm diff baseline were retired after the Blood Charcoal theme; the current scene
  diff is diagnostic only.
- **Earlier build/test figures** (two-app/P0.5 sizes, dev builds, UPX packing, old test counts)
  are superseded by the current 7,332,864 B single-app release and 212 tests.

## Reproduce the measurements

```powershell
(Get-Item target\bloodterm.exe).Length          # 7332864 (-Oz --lto full)
(Get-ChildItem target -Recurse -File | Measure-Object Length -Sum).Sum      # target: exe (+ captures if verify_scenes ran)
(Get-ChildItem src -Recurse -Filter *.blood | ForEach-Object { (Get-Content $_ | Measure-Object -Line).Lines } | Measure-Object -Sum).Sum  # 63263
(Get-ChildItem src -Recurse -Filter *.blood).Count                          # 192
. .\scripts\env.ps1; & $env:BLOOD_BIN check --offline
. .\scripts\env.ps1; & .\scripts\dev-server.ps1 -Port 2222 | Out-Null; $env:BLOOD_NO_VERDICT_CACHE='1'; & $env:BLOOD_BIN test --offline
python scripts\verify_scenes.py --frames 4
powershell -ExecutionPolicy Bypass -File scripts\measure-memory.ps1
powershell -ExecutionPolicy Bypass -File scripts\measure-memory.ps1 -Env @{ BLOOD_UI_CLEARTYPE = '1' }
powershell -ExecutionPolicy Bypass -File scripts\measure-memory.ps1 -Env @{ BLOODTERM_LOW_MEMORY = '1' }
```
