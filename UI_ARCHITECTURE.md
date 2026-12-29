# BloodTerm UI architecture

BloodTerm is a **single app**: the CppTerm-style replica, ported to Blood in `src/app/` + `src/ui/`
on top of the official Blood `ui` / `ui.app` Runner. `src/main.blood` always calls `run_rep(args)` —
there is no second app path and the old `src/legacy/` tree has been deleted.

The app has one `ui.View<M>` tree per frame. There is one UI thread, no worker threads, and no
virtual DOM: `Runner.next(state, shell, draw, update)` calls `draw_rep_main(w, s, mut v)` to build
the tree from the current state, then routes events back as `RepMsg`. All live networking
(SSH/SFTP/tunnels/updater) runs synchronously inside `rep_update`, driven by `.Cmd`, `.Tick` and
`.Housekeep` timers; views never do I/O.

## Layers

```text
src/main.blood  win_prepare_env(); register_fonts(); run_rep(args)
  -> Runner<ui.app.Main, RepMsg>  ->  src/app + src/ui  (single app, live by default)

src/app/  (application, namespace bloodterm)
  args.blood     CLI flags, live/demo selection, rep_shell WindowSpec
  window.blood   run_rep + rep_update (dispatch, cursor fast path rep_cursor_cmd + cursor apply
                 via ui.Window.set_cursor, live pumps, housekeeping, titlebar, persist)
  state.blood    RepState, RepMsg, RepMode/RepOverlay/RepView, settings, forms, live runtime types
  actions/       auth, tabs, commands (rep_cmd / rep_edit / rep_cmd_shortcut, layout:* commands
                 and resize drag state machine), layout_tests (13 layout/geometry/render tests),
                 cursor_tests (3 hover-cursor tests), shortcut tests
  demo/          data, scenes (33), terminal_model
  live/          live (vault boot/auth/lock), ssh, sftp, forward, updater, settings, workspace
  overlays/      host_editor, keychain, known_hosts, host_key, snippets, forwarding,
                 import_export (live .bloodterm export), palette, common
  sftp/          paths, transfers, inline, drag, commands (demo + live hooks)
  owns ALL mutation, I/O, vault calls, persistence, sockets, updater work

        │ RepState (read-only in views)         ▲ RepMsg (Cmd / Edit / TermInput / Tick /
        ▼                                       │        Housekeep / WinSize / Quit)

src/ui/  (presentation, namespace bloodterm; theme.blood = bloodterm.theme)
  root.blood      draw order: auth | shell, modal overlay wrapper rep-ov-host, toast layer rep-toast-layer
  theme.blood     Blood Charcoal tokens + Blood Dark terminal palette
  motion.blood    TOUCH / PRESENCE / RISE / GLIDE spring tokens (fade_exit ghosts)
  gfx.blood       sRGB flattening, styles, spacers, text measure/wrap
  icons.blood     44 CppTerm icons + brand mark (SVG path interpreter)
  toasts.blood    bottom-right toast stack
  widgets/        buttons, chips, dialog, fields (RepMsg-typed, hover cursor:text on enabled
                  fields), form, kbd, labels, note, progress, segmented, switches, textarea
                  (hover cursor:text), toast
  shell/          view (global shortcuts, rep_shell_view handles), layout (limits/formulas,
                  RepLayoutGeom, handles + drag badges + EW/NS resize hover cursors), sidebar,
                  tab_strip, content (4-side
                  rep_content, terminal area, split panes), launcher, host_list, status_bar,
                  helpers, update_strip, update_confirm
  auth/           screens, blocks, brand, helpers
  sftp/           view, pane, queue (incl. drag ghost), inline_bar, header_toolbar (full header
                  Split / Maximize terminal, dock header maximize / close), common
  terminal/       status (Connecting / live status / surface root), demo_surface,
                  live_surface (vt grid + TermInput), helpers
  overlays/       scrim, settings (incl. Updates card), palette, known_hosts, split_menu +
                  host_editor/, keychain/, snippets/, forwarding/, import_export/, host_key/

libraries + platform (no UI imports)
  model/     bloodterm.model    domain types, ids, validation, settings
  crypto/    bloodterm.crypto   HChaCha20, XChaCha20-Poly1305 seal, tests
  vault/     bloodterm.vault    SQLite store, hosts/groups/keys/known_hosts/snippets/forwards,
                                keychain, keygen (Ed25519), export/ (envelope, session build)
  ssh/       bloodterm.ssh      SSH-2 + SFTP client, RFC 4254 direct-tcpip tunnel (tunnel.blood),
                                module tests
  updater/   bloodterm.updater  version, text, meta, verify, transport, state, stage, errors + tests
  platform/  win.blood (WinSys FFI + wrappers), clipboard.blood
```

| Folder | `.blood` files | Lines | Role |
|---|---:|---:|---|
| `src/app/` | 58 | 26,393 | state, commands (incl. `layout:*` + drag state machine, `rep_cursor_cmd`), demo/live/overlay/SFTP/live SSH/SFTP/forward/updater logic, `layout_tests`, `cursor_tests` |
| `src/ui/` | 74 | 21,515 | widgets (fields/textarea hover cursors), shell (incl. `layout.blood` + resize hover cursors), auth, SFTP, terminal (demo + live), overlays, theme, motion |
| `src/updater/` | 15 | 5,078 | self-updater core (version, text, meta, verify, transport, state, stage, errors) + 6 test files |
| `src/vault/` | 22 | 4,839 | encrypted vault, keychain, keygen, export |
| `src/ssh/` | 12 | 3,554 | SSH-2/SFTP client, `direct-tcpip` tunnel, module tests |
| `src/crypto/` | 4 | 552 | seals, KDF wrappers, AAD, base64 |
| `src/model/` | 4 | 512 | domain types/validation |
| `src/platform/` | 2 | 785 | pure-Blood Win32 FFI + clipboard helpers |
| `src/main.blood` | 1 | 35 | entry, fonts, `run_rep` |
| **Total** | **192** | **63,263** | line counts include tests |

Namespaces:

- **flat `bloodterm`** — `src/main.blood`, all of `src/app/`, all of `src/ui/` except the theme
  module, `src/platform/`.
- **`bloodterm.theme`** — `src/ui/theme.blood` (the palette module).
- **`bloodterm.model`**, **`bloodterm.crypto`**, **`bloodterm.vault`**, **`bloodterm.ssh`**,
  **`bloodterm.updater`** — libraries. All are wired into the app: model/vault/crypto for storage
  and auth, ssh for live SSH/SFTP/tunnels, updater for the release contract and staged updates.

Tests are sibling `*_tests.blood` files inside the owning folder plus `src/ssh/tests.blood`,
`src/ssh/sftp_tests.blood` and `src/ssh/tunnel_tests.blood` — **45 test files, 212 tests**
(41 of them in `src/updater/`; 13 layout tests in `src/app/actions/layout_tests.blood`; 3 cursor
tests in `src/app/actions/cursor_tests.blood`).

## How the app renders and updates

The replica follows CppTerm's immediate-mode structure rather than a separate view-model layer:

```blood
fn draw_rep_main(_w: ui.app.Main, s: RepState, mut v: ui.View<RepMsg>)   // src/ui/root.blood
fn rep_shell_view(s: RepState, t: theme.Palette, mut v: ui.View<RepMsg>) // src/ui/shell/view.blood
```

1. **Views read state directly and emit messages.** A view is
   `fn rep_x_view(s: RepState, t: theme.Palette, mut v: ui.View<RepMsg>)` (or a sub-part taking the
   fields it needs). It must not mutate `RepState`, call vault/SSH/SFTP/FS/clock APIs, or add
   `needs` clauses for I/O. It reports user intent through `RepMsg`:
   - `.Cmd(id)` — a string command id attached to a node (`v.button("rep-x", id)` and friends);
     handlers live in `src/app/`.
   - `.Edit(field, value)` — text input changes (`rep_edit` in `src/app/actions/commands.blood`);
     handlers in `src/app/` update the matching state field.
   - `.TermInput(text)` — raw keyboard/IME text captured by the focused live terminal surface
     (UTF-8 bytes as `str`), routed to the focused pane's live tab by `rep_live_send_input`.
   - `.Tick` — 16 ms timer while live work, demo SFTP transfers or snapshots need ticking.
   - `.Housekeep` — 500 ms live timer: toast TTL sweep + minimize poll (working-set trim) + re-arm.
   - `.WinSize(w, h)`, `.Quit` — runtime messages handled in `src/app/window.blood`.
2. **The app layer owns all mutation and I/O.** `rep_update` (`src/app/window.blood`) runs:
   titlebar apply on first frame, live wall-clock update (`s.now_ms = rep_now_ms()` for live runs),
   then the message dispatch; inside the `.Cmd(id)` arm `rep_cursor_cmd(mut s, id)` runs first and
   returns immediately when it handles a `cursor:*` id (state-only fast path: no `rep_cmd`, live
   pumps, timers or persistence). After `.Cmd` / `.Tick` / `.WinSize` on live non-snap runs it
   calls
   the non-blocking pumps in order — `rep_live_prepare`, `rep_live_reap`, `rep_live_sync_sizes`,
   `rep_live_sftp_pump(s, do_io)`, `rep_live_forward_pump(s, do_io)` — then arms the tick timers
   (`rep_live_arm_tick`, `rep_live_sftp_arm_tick`, `rep_live_forward_arm_tick`) and the
   housekeeping timer (`rep_hk_arm`). After every message it runs `rep_upd_pump` (when not
   snapshotting) and `rep_live_persist` (settings + workspace snapshots while unlocked). Since
   v0.2.2 `rep_upd_pump` runs a queued updater operation only once `s.updater.op_ready` is set by
   the deferred `updater:op` timer message, so the click turn paints "Checking for updates…" /
   "Downloading…" before the synchronous work starts. `needs` declarations for `std.sys.*` /
   `WinSys` belong here, not in `src/ui/`.
3. **Demo vs live is a backend switch inside the app layer.** `RepState.demo` is chosen before the
   window opens (`src/app/args.blood`): **live is the default** — no arguments, `--replica-live` /
   `--live` (compatibility no-ops), and `--snap` / `--headless-render` without a demo flag all boot
   the live vault (`rep_live_boot` in `src/app/live/live.blood`). Demo is selected only by
   `--scene NAME` (applies that scene), `--demo`, or `--replica` (both default demo workspace); a
   scene wins over the other demo flags. Demo scenes never arm live timers, pumps, sockets or the
   updater. Views branch on backend only for the few copy/affordance differences the reference has
   (e.g. subtitle text, live-only error strips). Live persistence (`rep_live_persist`) runs after
   every update while unlocked and is skipped for demo.
4. **Node ids are the UI contract.** Command strings (`host-editor:save`, `keychain:remove-confirm`,
   `sftp:drag-end:1`, `settings-reduce-motion`, `settings-update-now`, `update:restart`,
   `layout:terminal`, `layout:split`, `layout:sftp`, `layout:dock:<right|left|bottom|top|0..3>`,
   `layout:reset:<sidebar|dock|split>`, `layout:drag-start:<kind>:<x>:<y>`,
   `layout:drag-move:<x>:<y>`, `layout:drag-end`, `layout:drag-cancel`, `split:terminal`,
   `split:stack`, `cursor:text`, `cursor:ew`, `cursor:ns`, `cursor:pointer`, `cursor:default`,
   ...) are shared between `src/ui/` and `src/app/`. `*_tests.blood` command tests
   call `rep_cmd`/`rep_edit` on those ids, so a renamed id breaks a test instead of silently doing
   nothing. Unhandled ids are ignored (e.g. the removed `settings-theme:*` / `toggle-theme`).
5. **Overlay draw order** is fixed in `src/ui/root.blood`: auth screen or shell (sidebar, tab strip,
   content, live update strip, status bar) → one active overlay inside the modal wrapper
   `rep-ov-host` (`overlay: true, blocks_input: true`) → toast layer `rep-toast-layer` on top.
   The shell's resize handles and drag size badge are drawn by `rep_layout_handles` inside the
   `rep-body` stack (above the sidebar/main row, below overlays and toasts). Overlay modules split
   into `scrim` (shared `rep_ov_scrim`), a view root, and per-panel files; their app handlers live
   under `src/app/overlays/`.
6. **Colours are pre-composited before they reach the engine.** Blood's renderer blends straight
   alpha in linear RGB while the CppTerm snapshots were authored with sRGB compositing, so
   translucent tokens are flattened over the known opaque backdrop with `gfx.blood`
   (`rep_flat`/`rep_over`) instead of being passed raw. `src/ui/theme.blood` notes this at the top;
   widgets take a `back` colour for that reason. Text values are already formatted/masked by the app
   or by pure helpers before painting; no backend work in views.

Rules for new UI work:

- Keep views read-only over `RepState`; put any new state field in `src/app/state.blood`, any new
  command/edit handler in `src/app/` (`actions/`, `overlays/`, `sftp/`, `live/`), and a sibling
  `*_tests.blood` test for logic.
- Put reusable controls in `src/ui/widgets/` (mirroring CppTerm paint tables) rather than
  one-off styling; use `theme.blood` tokens, not raw hex in views. There is no `ui.kit` UI usage in
  `src/`; the replica draws its own widgets on official `ui` primitives.
- Icons go through `src/ui/icons.blood` (SVG path subset, 24x24 viewBox); don't add image assets for
  glyphs.
- New overlays need: `RepOverlay` variant + state struct (`state.blood`), handler file
  (`app/overlays/<name>.blood`), view folder (`ui/overlays/<name>/` + scrim use), a scene fixture if
  relevant (`app/demo/scenes.blood`/`data.blood`), and tests.
- Motion: use `src/ui/motion.blood` tokens with engine-native `Style` fields (`fade_enter`,
  `enter_dy`, `transition`, `fade_exit`, `View.spring`); never add app timer chains for animation.
- Live work runs in the app layer from `.Cmd`/`.Tick` handlers with `needs` clauses; set up state in
  the cheap `.Cmd` pass and do blocking work in the `.Tick` pump so the UI paints the pending state
  first. Follow the `live_*` tick-guard pattern (`live_tick_armed`, `sftp_tick_armed`,
  `live_sftp.pending_tab_id`, `live_forward.intents`) when adding runtime work.

## Shell layout (resize, dock, split)

New in v0.2.2. `src/ui/shell/layout.blood` holds the pure state math and the resize-handle
overlay; `src/app/actions/commands.blood` holds `rep_cmd_layout` (`layout:*`) and the drag state
machine; `src/ui/shell/view.blood` (`rep_shell_view`), `src/ui/shell/content.blood`
(`rep_content`, `rep_terminal_area`), `src/ui/sftp/view.blood` (`rep_files_dock_view(s, g, t,
mut v)`) and the live PTY grid (`rep_live_grid_dims`) all consume the same `RepLayoutGeom`.

### State and constants (`src/app/state.blood`)

Added to `RepState`:

- `sidebar_width: f32 = 292.0` (default `theme.SIDEBAR_W`); the painted width is 0 while
  `sidebar_collapsed` is true, else clamped.
- `files_dock_width: f32 = 0.0` (0 = auto) and `files_dock_height: f32 = 0.0` (0 = auto).
- `files_dock_side: u8` — `REP_DOCK_RIGHT = 0`, `REP_DOCK_LEFT = 1`, `REP_DOCK_BOTTOM = 2`,
  `REP_DOCK_TOP = 3` (default Right); out-of-range values normalize to Right
  (`rep_dock_side_of`).
- `split_ratio: f32 = 0.5`, `split_stacked: bool = false`.
- Drag state: `layout_drag` (`REP_DRAG_NONE = 0`, `REP_DRAG_SIDEBAR = 1`, `REP_DRAG_DOCK = 2`,
  `REP_DRAG_SPLIT = 3`), `layout_drag_start_x/y`, `layout_drag_base` (effective width/height/ratio
  at press), `layout_drag_stored` (raw stored value at press, for Esc restore), `layout_drag_px/py`
  (current pointer, drives the badge).
- Hover cursor (post-v0.2.2 on `main`): `cursor_kind: u8 = 0u8` — runtime-only, not persisted —
  with `REP_CURSOR_DEFAULT = 0`, `REP_CURSOR_POINTER = 1`, `REP_CURSOR_TEXT = 2`,
  `REP_CURSOR_EW = 3`, `REP_CURSOR_NS = 4`, matching the `ui.PointerCursor.raw()` wire
  discriminants (`Default` / `Pointer` / `Text` / `ResizeEW` / `ResizeNS`).

The defaults reproduce the original geometry. All fields reset on live boot
(`rep_live_boot_at`) and demo init (`rep_init_demo`), including `cursor_kind` ->
`REP_CURSOR_DEFAULT`.

### Limits, clamps and formulas (`src/ui/shell/layout.blood`)

- Sidebar: `REP_SIDEBAR_MIN_W = 220`, `REP_SIDEBAR_MAX_W = 420`, `REP_SIDEBAR_MIN_MAIN_W = 520`;
  max = `clamp(winW - 520, 220, 420)`, effective width = `clamp(stored, 220, max)` (non-finite
  values fall back to 292); drags store the rounded width.
- Files dock (Right/Left): `REP_DOCK_MIN_W = 360`, `REP_DOCK_MAX_W = 720`,
  `REP_DOCK_MIN_TERMINAL_W = 300`; bounds `hi = min(720, max(0, mainW - 300 - 1))`,
  `lo = min(360, hi)`; auto width = `rep_default_dock_w(winW)` = `rep_files_dock_width(winW)` =
  `round(clamp(windowW * 0.42, 480, 600))` (538 at 1280). Eligible side-by-side when
  `mainW >= 360 + 300 + 1 = 661`.
- Files dock (Top/Bottom): `REP_DOCK_MIN_H = 200`, `REP_DOCK_MAX_H = 420`,
  `REP_DOCK_MIN_TERMINAL_H = 220`, `REP_DOCK_DEFAULT_H_FRAC = 0.38`; auto height =
  `round(clamp(contentH * 0.38, 220, 420))` (276 at 1280×800); bounds
  `hi = min(420, max(0, contentH - 220 - 1))`, `lo = min(200, hi)`; eligible when
  `contentH >= 200 + 220 + 1 = 421`. When not eligible the old full-window SFTP fallback
  (`show_sftp_full`) applies.
- Split: `REP_SPLIT_MIN_RATIO = 0.25`, `REP_SPLIT_MAX_RATIO = 0.75`, `REP_SPLIT_MIN_PANE = 200`;
  the ratio is clamped to 25%..75% and to `200 / (axis - 1)` .. `1 - 200 / (axis - 1)` when the
  axis allows, else 0.5.
- Hit zones: `REP_RESIZE_SIDEBAR_HIT = 8` (inside the sidebar's right edge),
  `REP_RESIZE_DIV_HIT = 9` (straddling a 1 px divider).

### Geometry (`RepSplitGeom`, `RepLayoutGeom`)

`rep_layout_geom(s, win_w, win_h)` returns `RepLayoutGeom { win_w, win_h, side_w, body_h, main_w,
content_h, dock_ok, dock_side, dock_w, dock_h, dock_x, dock_y, term_x, term_y, term_w, term_h,
div_x, div_y, show_sftp_full, split: RepSplitGeom }`:

- `side_w = rep_sidebar_w(s, win_w)` (0 collapsed), `main_w = winW - side_w`,
  `body_h = winH - STATUS_H - rep_upd_strip_h(s)`, `content_h = body_h - TAB_STRIP_H`.
- The dock is `dock_ok` when `s.files_dock && s.view is .Terminal && !s.tabs.is_empty()` and the
  stored side is eligible; Right/Left put the dock pane beside the terminal (`dock_x` / `div_x`
  ordered by side), Top/Bottom put it above/below with the divider spanning the main width;
  otherwise `show_sftp_full = (s.view is .Sftp) || s.files_dock`.
- `split = rep_split_geom_of(...)` is active only for two distinct resolved tabs in `.Terminal`
  view inside the terminal area rect, with `RepSplitGeom { active, stacked, area_x/y/w/h,
  ax/ay/aw/ah (first pane: left or top), bx/by/bw/bh (second pane: right or bottom), dx/dy (1 px
  divider), ratio }`. Side-by-side: `left_w = trunc((area_w - 1) * ratio)`; stacked:
  `top_h = trunc((area_h - 1) * ratio)`; the default 0.5 reproduces the previous 493|1|494 split
  at 1280×800. `split.active` is cleared when `show_sftp_full`.

### Draw and interaction

- `rep_shell_view` computes `geom = rep_layout_geom(s, v.width(), v.height())`, passes
  `geom.side_w` to `rep_sidebar`, passes `geom` to `rep_content`, and calls `rep_layout_handles(s,
  geom, tsb, t, mut v)` inside the `rep-body` stack. The `rep-main` FLIP transition is
  `MOTION_GLIDE` normally and `.Snap` while a sidebar drag is active.
- `rep_content` builds the body from `geom`: Right/Left = row of `content-term`
  (`.Fixed(g.term_w)`), 1 px `content-dock-div`, `content-dock` (`rep_files_dock_view(s, g, t,
  mut v)`); Bottom/Top = column with `content-dock` fixed to `dock_h` and the divider 1 px high;
  otherwise full-window `rep-content-sftp` (`rep_sftp_view`) or `rep_terminal_area`.
  `rep_terminal_area` uses `geom.split` for the two pane rects (row side-by-side, column stacked,
  1 px divider between).
- `rep_layout_handles` (in `layout.blood`) draws nothing when there is no sidebar, dock or split
  and no drag. It paints:
  - **sidebar handle** at `side_w - 8` over the body height (8 px hit zone; resting hint is a
    stepped 3-piece accent line on the hairline + 3×26 pill, hover brightens via `inherit_hover`;
    while active a 7 px glow + 2 px accent line + 5×56 pill; sidebar accent token `tsb.accent`);
  - **dock handle** (9 px across the divider, vertical for Right/Left, horizontal for Top/Bottom;
    `t.accent`);
  - **split handle** (9 px across `split.dx/dy`, vertical side-by-side, horizontal stacked);
  - **drag badge** `rep_layout_badge_text` / `rep_layout_badge`: 24 px pill (`t.panel`,
    `accent_line` border, MICRO text) positioned near the pointer and clamped to the window; texts
    `Sidebar <n> px`, `Files <n> px`, `Split <a>/<b>`.
- Each handle is a `rep_resize_handle` stack with `on_drag` emitting
  `.Cmd("layout:drag-start:<kind>:<x>:<y>")` / `layout:drag-move:<x>:<y>` / `layout:drag-end` /
  `layout:drag-cancel`, and an `on_input` click handler that emits `layout:reset:<kind>` on a
  double click (`clicks >= 2`). `rep_shell_view` binds Escape to `layout:drag-cancel` while
  `s.layout_drag != REP_DRAG_NONE`.
- **Drag state machine** (`src/app/actions/commands.blood`): `rep_layout_drag_begin` ignores
  handles that are not painted (collapsed sidebar, `!dock_ok`, inactive split) and stores base +
  stored values; `rep_layout_drag_move` applies `sidebar = clamp(base + dx)`, dock Right
  `base - dx`, Left `base + dx`, Bottom `base - dy`, Top `base + dy`, split
  `base ± delta/(axis - 1)` (dx side-by-side, dy stacked); `layout:drag-end` clears the drag;
  `layout:drag-cancel` restores the stored raw value; `layout:reset:<sidebar|dock|split>` sets
  sidebar 292 / dock width+height 0 (auto) / split 0.5.

### Pointer cursor (hover shapes, post-v0.2.2 on `main`)

Hover pointer shapes are driven by app hover handlers (there is no declarative per-node cursor
attribute in `ui`):

- **Command + fast path.** `rep_cursor_cmd(mut s, id)` in `src/app/window.blood` maps
  `cursor:text` -> `REP_CURSOR_TEXT`, `cursor:ew` -> `REP_CURSOR_EW`, `cursor:ns` ->
  `REP_CURSOR_NS`, `cursor:pointer` -> `REP_CURSOR_POINTER`, `cursor:default` -> default (any
  other `cursor:*` suffix also maps to default) into `s.cursor_kind` (state only). The `.Cmd(id)`
  arm of `rep_update` calls it first and returns immediately when handled: no `rep_cmd`, no live
  pumps, timers or persistence.
- **Apply.** `run_rep` applies the shape after each `Runner.next` turn through the official API:
  `Runner.with_window(ui.app.MAIN, { mut w => w.set_cursor(c) })`, where `c` is
  `ui.PointerCursor.from_raw(s.cursor_kind.to_u32())`. `ui.Window.set_cursor` dedupes unchanged
  shapes, so there is no FFI on most turns; `ui.PointerCursor` shapes are Default / Pointer /
  Text / ResizeEW / ResizeNS, and the `REP_CURSOR_*` constants mirror `ui.PointerCursor.raw()`.
- **Where hover is emitted** (`src/ui/`):
  - `widgets/fields.blood`: `rep_field` and `rep_field_enter` are now `RepMsg`-typed (were generic
    `<M>`); when `spec.enabled`, they attach `rep_field_cursor` — `on_input_masked(Move|Leave)` on
    the just-closed `rf-<key>` container — sending `.Move` -> `.Cmd("cursor:text")` and `.Leave`
    -> `.Cmd("cursor:default")`. Disabled fields attach nothing. A generic
    `rep_field_enter_gen<M>` remains for the headless Enter-to-submit test
    (`src/app/actions/shortcut_tests.blood`).
  - `widgets/textarea.blood`: `rep_text_area` is `RepMsg`-typed; its existing `on_input` handler
    gained `.Move` -> `cursor:text` and `.Leave` -> `cursor:default` arms (enabled text areas
    only).
  - `shell/layout.blood`: `rep_resize_handle`'s existing `on_input` handler (double-click reset
    via `layout:reset:<kind>`, single press `.Pass`, drag through `on_drag`) gained `.Move` ->
    `cursor:ew` for vertical dividers (sidebar edge, Left/Right dock, side-by-side split) or
    `cursor:ns` for horizontal dividers (Top/Bottom dock, stacked split), and `.Leave` ->
    `cursor:default`. While a drag is active the resize shape persists even if the pointer leaves
    the handle; releasing outside resets to the arrow.
- **Resulting shapes:** I-beam over enabled single-line fields and text areas; ResizeEW over the
  sidebar edge, Left/Right Files dock divider and side-by-side split divider; ResizeNS over the
  Top/Bottom dock divider and stacked split divider; the default arrow elsewhere (including
  disabled fields). No hand/pointer cursor over buttons or clickable rows is wired
  (`cursor:pointer` exists in the command map, but buttons/rows do not emit hover cursors).
- **Verification:** `src/app/actions/cursor_tests.blood` (3 tests: command mapping + state-only
  fast path via `rep_update`; a headless `ui.Scene` mini view with an enabled field, disabled
  field and textarea; a real `draw_rep_main` scene with sidebar edge + pill child + drag, Right
  dock EW, Bottom/Top dock NS, split EW -> stacked NS, leave resets). Manual (not automated):
  `GetCursorInfo` on the live exe gave IBEAM over the Label/Hostname/Port fields of
  `--scene host-editor` (ARROW on helper text) and SIZEWE over the sidebar edge x = 284..291 of
  `--scene workspace` (ARROW at x >= 292 / the terminal).

### Commands, Split menu and SFTP headers

- `rep_cmd_layout` handles `layout:terminal` (view `.Terminal`, `files_dock = false`),
  `layout:split` (view `.Terminal`, `files_dock = true`, dock on stored side; narrow windows fall
  back to full-window Files while `files_dock` stays on), `layout:sftp` (view `.Sftp`,
  `files_dock = false`), `layout:dock:<side|0..3>` (set side, view `.Terminal`, `files_dock =
  true`), the resets and drag commands. `layout:split` / `layout:sftp` / `layout:dock:*` with no
  tabs toast `"Connect to a host first"`; any layout/dock choice closes an open `.SplitMenu`.
  Legacy `split:terminal` (toggle two terminal panes) and `split:dock-files` (toggle dock /
  full-window Files) are unchanged in `rep_cmd_split`; `split:stack` toggles `split_stacked` and
  closes `.SplitMenu`. `Ctrl+Shift+S` (`shortcut:files-dock`) and `files-action` open the dock on
  its stored side.
- **Split menu** (`src/ui/overlays/split_menu.blood`, `rep_split_menu_view`): 324 px popover
  (`REP_SMV_PANEL_W`), `x = w - 10 - pw`, `y = TAB_STRIP_H + 6 = 50`, `R_LG`, `shadow_dy 12`;
  scrim `overlay:scrim`, `split:panel` swallow, Esc `overlay:close`. Items built by
  `rep_smv_build_items`: (1) `split:terminal` "Split terminal", (2) `split:stack` "Stack panes top
  and bottom" (checked when stacked), (3) `layout:terminal` "Maximize terminal", (4)
  `layout:split` "Split terminal & Files", (5) `layout:sftp` "Maximize SFTP". Then the boxed
  "Files dock position" section (`rep_smv_dock_section`): title, 4-way segmented rail Right /
  Left / Bottom / Top (`layout:dock:<0..3>`, accent-soft plate gliding on `MOTION_TOUCH`), helper
  "Where the Files dock sits beside the terminal." (or "Connect to a host first."). Footer:
  `Ctrl Shift S` kbd + "toggles the Files dock". Total height ~407–441 px, fits 1280×800. Helpers
  mirror C++ `buildItems` plus stacked/dock-side variants ("On — two stacked terminal panes…",
  "On — Files docked to the left/right/below/above the terminal.", "On — full-window Files while
  the window is narrow.").
- **SFTP headers** (`src/ui/sftp/header_toolbar.blood`): `rep_sftp_header` (full view, h 54) has
  right-aligned buttons "Split" (`layout:split`, `.Active` while `files_dock`) and "Maximize
  terminal" (`layout:terminal`, `.Subtle`); the connection badge drops out when the title column
  would get too tight. `rep_sftp_dock_header` (dock, h 48) has icon buttons maximize Files
  (`layout:sftp`, `.ArrowRight`, 26×26) and close (`layout:terminal`, `.X`, 26×26).
- **Files dock view** (`src/ui/sftp/view.blood`): `rep_files_dock_view(s, g, t, mut v)` takes the
  `RepLayoutGeom` dock rect (`g.dock_x/y/w/h`) so content and drag/drop overlays work on all four
  sides. `src/ui/sftp/pane.blood` degrades at compact heights: `pw <= 0` or `ph < 40` renders
  nothing, shorter panes drop the file list first (header/breadcrumbs only).
- **Live PTY grid:** `rep_live_grid_dims` derives pane dimensions from the same layout so the
  remote PTY resize tracks sidebar resizes, dock side/width/height and split ratio/orientation.
- **Known limits:** no hand/pointer cursor over buttons or clickable rows (hover cursors are wired
  for the I-beam over enabled text inputs/text areas and EW/NS resize arrows over the layout
  handles; see "Pointer cursor" above); no gradient surface in `ui`, so the resting handle seam is
  a stepped 3-piece accent line and hover only brightens (full-height line only while dragging);
  Top/Bottom docks at the 276 px auto height leave ~78 px per SFTP pane (header + breadcrumbs only
  until enlarged); double-click reset uses the engine's 400 ms / 4 pt window; no single "reset
  whole layout" command (double-click each handle).
- Tests: `src/app/actions/layout_tests.blood` (13 tests: clamp formulas, vertical bounds,
  eligibility, badge text, geometry for the default + all four sides, split geometry, explicit
  layouts and resets, drag state machine, boot/demo reset, render checks for handles, dock sides,
  split rects, pointer drag/cancel/double-click, Split menu rows/dock rail/1280×800 fit, SFTP
  header layout buttons) and `src/app/actions/cursor_tests.blood` (3 tests: cursor command
  mapping + fast path, I-beam over enabled fields/text areas, EW/NS over sidebar/dock/split
  handles, leaving resets).

## Live runtime modules (`src/app/live/`)

### SSH runtime — `ssh.blood` + `src/ui/terminal/live_surface.blood`

State in `RepState` (`state.blood`):

- `RepLiveSession { tab_id, conn: bloodterm.ssh.SshConn, term: vt.Terminal }` — one live SSH shell
  + vt emulator per tab. Stored in `live_sessions`.
- `RepLiveOpen { tab_id, new_tab }` — an open/quick-connect request queued by `rep_live_open_host` /
  `rep_live_quick_connect` (handlers cannot read the vault directly: no `Fs` there); drained by
  `rep_live_prepare` against the vault to resolve auth. Stored in `live_opens`.
- `RepPendingConnect { tab_id, auth, password, private_key, passphrase }` — resolved auth waiting
  for the next non-snap `.Tick` (`connect_shell`), in `live_pending`.
- `live_closing` — sessions whose tabs closed/locked; their sockets are reaped by `rep_live_reap`.
- `RepHostKeyState` gained live fields: `public_key`, `hostname`, `port`, `username`, `tab_id` for
  TOFU/mismatch trust/replace and ephemeral quick connect.

Functions: `rep_live_open_host`, `rep_live_reconnect_tab`, `rep_live_retry_tab`,
`rep_live_quick_connect`, `rep_live_prepare` (vault auth resolution, `Fs`),
`rep_live_hostkey_unknown` / `rep_live_hostkey_mismatch`, `rep_live_connect_failed`,
`rep_live_remember_host_key` (persist via `vault.remember_host_key`), `rep_live_pump` (deferred
connects + poll/feed vt + cleanup), `rep_live_sync_sizes`, `rep_live_reap`,
`rep_live_send_input`, `rep_live_forget_tab`, `rep_live_shutdown`.

- Connection: dial capped 2 s, handshake 2.8 s; vault auth supports password (`host_password`) and
  unencrypted Ed25519 key (`key_private_material`); `.Agent` shows `"SSH agent authentication is not
  available in this build yet."`. Missing password/key toasts.
- View: `src/ui/terminal/live_surface.blood` (`rep_live_surface`) paints the `vt` grid (colors, bold,
  cursor) inside `terminal/status.blood`; `View.on_input` captures keys/text while the terminal has
  focus and emits `.TermInput`. Keys: text, Enter/Backspace/Tab/Esc/arrows/Home/End/PageUp/Down/
  Delete/F1–F12, Ctrl+letter. Resize is synced to the pane (`rep_live_sync_sizes`).
- Limits: no scrollback/wheel/mouse reporting/selection/copy/right-click, no Ctrl+V paste;
  wide/grapheme glyphs approximate; focus requires a click on the terminal (no auto-focus); sockets
  close on tab close/lock, not explicitly on window quit.

### SFTP runtime — `sftp.blood`

State:

- `RepLiveSftp { tab_id, host_id, client: bloodterm.ssh.SftpClient, pending_tab_id, local_ops,
  remote_ops, local_ready, local_listed, remote_listed, want_local_list, want_remote_list,
  failed_valid, failed_tab }` — stored as `s.live_sftp`. Defaults are all empty so demo scenes are
  untouched.
- `RepLiveSftpOp { kind (MKDIR/RENAME/DELETE), side (LOCAL/REMOTE), dir, name, from, is_dir }` —
  deferred mutations queued by the no-effects SFTP command handlers; local ops run in the cheap pump
  pass (`Fs` only), remote ops wait for the attached SFTP client on `.Tick`.
- `RepTransfer` gained `live`, `src_path`, `dest_dir` (demo rows keep `live: false`; the demo tick
  skips live rows and the live pump executes them).

Functions: `rep_live_sftp_pump(mut s, do_io)`, `_ensure_local_path`, `_resolve_auth`,
`_process_connect`, `_sync_target`, `_process_local`, `_process_remote`, `_process_transfer`,
`_close_client`, `_close_idle`, `_detach`, `_forget_tab`, `_on_lock`, `_drop_dead_client`,
`_connect_failed`, `_fail_remote_ops`, `_fail_active_transfers`, `_wants_tick`,
`_sftp_arm_tick`.

- Attaches to the focused live tab's host (`sftp_connect`), local Windows drive segments + remote
  POSIX, listings cached in `sftp.local_dirs` / `remote_dirs`, navigate/breadcrumbs/refresh,
  mkdir/rename/delete both sides via intents.
- Uploads go to a `.part` file then rename (cleanup on failure); downloads use `sftp_download`; one
  transfer per tick; cancellable while queued; error strip under the toolbar (live non-demo only).
- Detaches on hide/tab close/lock/boot/focus change, kept until active transfers finish. Ephemeral
  quick-connect tabs show `"Open a host session before browsing files."`; folder transfer unsupported
  (`"Folder transfer isn't supported yet."`).

### Local forwarding runtime — `forward.blood` + `src/ssh/tunnel.blood`

`src/ssh/tunnel.blood` (`bloodterm.ssh`): `TunnelConn`, `tunnel_conn_new`,
`build_direct_tcpip_open`, `apply_open_confirmation`, `open_failure_reason_text`,
`open_failure_error`, `open_direct_tcpip`, `open_tunnel` (`connect_auth` + RFC 4254 `direct-tcpip`
`CHANNEL_OPEN`), `tcp_listener_listen` / `tcp_listener_accept` / `tcp_listener_port`,
`tunnel_io_retry`, `tunnel_trim_sent`, `tunnel_pump` relay, `tunnel_close`. The
`src/ssh/runtime.blood` reply to incoming `CHANNEL_OPEN` was fixed to RFC 4254.

State (`s.live_forward`):

- `RepLiveForward { rules: Vec<RepLiveFwdRule>, tunnels: Vec<RepLiveFwdTunnel>,
  intents: Vec<RepLiveFwdIntent>, auto_blocked, auto_failed, closing }`.
- `RepLiveFwdIntent { kind (START/STOP/RECONCILE), rule_id, quiet }` — queued by command handlers
  and drained by the pump.
- `RepLiveFwdRule { id, host_id, bind_host, bind_port, target_host, target_port, listener, err_at_ns }`
  — one bound local listener mirroring `s.fwd_running`.
- `RepLiveFwdTunnel { rule_id, conn: TunnelConn }` — one active relayed connection.

Functions: `rep_live_forward_pump(mut s, do_io)`, `_intent_start` / `_intent_stop` /
`_intent_reconcile`, `_start_rule`, `_stop_rule`, `_drop_rule`, `_close_tunnels`, `_close_all`,
`_sync_hosts`, `_accept`, `_open_client`, `_relay`, `_report_error`, `_on_lock`, `_on_boot`,
`_wants_tick`, `_forward_arm_tick`.

- Wired into `rep_update` `.Cmd` / `.Tick` / `.WinSize`: `fwd:start:<id>` toggles start/stop,
  `fwd:stop:<id>` stops. Only `.Local` rules run; `.Remote`/`.Dynamic` info toast `"Only local (-L)
  forwarding is available in this build."`. Requires the host connected
  (`"Connect to <label> first to start this forward."`).
- Bind toast `"Forward started: <route>"`, stop `"Forward stopped: <route>"`, errors
  `"Couldn't start <name>: …"`. Accepted clients capped 1/tick → blocking `open_tunnel` →
  `tunnel_pump` relay; per-connection errors toast `"Couldn't forward to host:port: …"` rate-limited
  to 3 s (`err_at_ns`).
- Auto-start rules start on host connect, stop on disconnect, latch `auto_blocked` (user stop) /
  `auto_failed` (bind/auth failure), reset on disconnect/edit/toggle. Edits reconcile; deletes queue
  a quiet stop; lock/boot close all listeners/tunnels. Limits: per-connection login blocks the tick
  (dial 2 s / handshake 2.8 s), no multiplexing, no `-R`/`-D`, EOF closes both directions.

### Updater runtime — `updater.blood` + `src/updater/*`

Core (`bloodterm.updater`): `version.blood`, `text.blood`, `meta.blood`, `verify.blood`,
`transport.blood`, `state.blood`, `stage.blood`, `errors.blood`, `updater.blood` (contract constants
and limits: `APP_VERSION` `0.2.2`, `REPO_SLUG` `systemEDOM/bloodterm`, API/download/HTML URL
prefixes, `SHA256SUMS.txt` + `.sig`, payload naming, embedded pubkey, `updater-state.json`, 24 h
throttle, 2 MiB API / 256 KiB manifest / 4 KiB notes / 256 MiB payload caps, 10 s connect, 60 s
metadata, 600 s payload, 24 h check interval, `UNCONFIRMED_LAUNCH_LIMIT = 2`) plus 6 test files.

State (`s.updater`, `RepUpdaterState` in `state.blood`): `phase` (`REP_UPD_IDLE` / `CHECKING` /
`UP_TO_DATE` / `AVAILABLE` / `DOWNLOADING` / `READY` / `MANUAL` / `ERROR`), `version`, `message`,
`detail`, `notes`, `html_url`, `strip_dismissed`, `restart_confirm`, `pending_sessions`,
`candidate: Option<Candidate>`, `pending_op` (`NONE` / `CHECK_AUTO` / `CHECK_MANUAL` / `DOWNLOAD` /
`RESTART`), `op_ready` (bool, v0.2.2: set only by the deferred `updater:op` message),
`running`, `open_url_pending`, `exe_path`, `unlock_pending`, `auto_check_armed`, `disabled`. All
defaults are idle so demo scenes and snapshots never touch the updater.

App runtime (`src/app/live/updater.blood`):

- `rep_upd_configure` latches `disabled` from `BLOODTERM_NO_UPDATER` (legacy `CPPTERM_NO_UPDATER`
  fallback) and non-interactive args (`--snap`, `--headless-render`, `--frames`, `--list-scenes`,
  `--scene`, `--demo`, `--replica`); `rep_upd_startup` runs the staged apply/relaunch step in
  `run_rep` (live interactive only).
- After unlock, `confirm_healthy` runs and a throttled auto-check is scheduled via a 1.5 s deferred
  `.Cmd("updater:auto-check")`. Commands (`settings-update-now`, auto-check, download, restart)
  enqueue an operation through `rep_upd_queue_op`: set `pending_op`, clear `op_ready`, set
  `running = true`, and arm a 0 ms deferred `.Cmd("updater:op")` via `cmds.after(...)`.
- **v0.2.2 `op_ready` latch:** `rep_upd_pump` returns early while `!s.updater.op_ready`, so the
  queued op is not run in the same update as the click. The deferred `updater:op` message sets
  `op_ready = true` on a later turn; the pump then runs the blocking core call (sync system
  `curl.exe` via `std.sys.Process`; UI blocks for the duration: normal check < 2 s, metadata cap
  60 s, payload cap 600 s). This lets "Checking for updates…" / "Downloading…" paint first, so
  "Check again" no longer looks dead when the app is already up to date. Regression test:
  `rlive_updater_tests` — "rep updater: pump waits for updater:op so Checking paints first".
- Deferred updater commands `updater:op` / `updater:auto-check` run through the same `rep_update`
  dispatch; `RepMsg.Housekeep` stays the 500 ms housekeeping timer (toast sweep + minimize poll)
  and is independent of the updater.

Update UI:

- **Settings → Updates card** (`src/ui/overlays/settings.blood`, pure `rep_upd_card` in
  `app/live/updater.blood`): title/detail, primary button (`settings-update-now`,
  `settings-update-download`, `settings-update-restart`, `settings-update-github`), optional notes
  button (`settings-update-notes`) + notes preview, plus the existing update switches
  (`check_updates_on_startup`, `auto_download_updates`). The About label shows
  `v${bloodterm.updater.APP_VERSION}`; `REP_SET_VERSION` in the same file is the Settings card
  version constant.
- **Update strip** (`src/ui/shell/update_strip.blood`): 32 px full-width bar rendered between the
  shell body and the status bar only while live, unlocked, `overlay is .None`, `phase == Ready` and
  not dismissed (`rep_upd_strip_visible` / `rep_upd_strip_h`). Shows `Update vX.Y.Z ready` and the
  buttons `Release notes` (`update:notes`), `Later` (`update:later`), `Restart now`
  (`update:restart`).
- **Restart confirm** (`src/ui/shell/update_confirm.blood`): modal shown when a restart is requested
  with live sessions open; `update-confirm-restart` / `update-confirm-cancel`, with the scrim
  cancelling. Restart is blocked by active SFTP transfers or a running updater op
  (`rep_upd_restart_blocked`). Confirming auto-locks the vault keeping the device credential and
  relaunches. `update:later` hides the strip for the session.

## Input and shortcuts

Global bindings live in `rep_shell_shortcut_keys` (`src/ui/shell/view.blood`), attached to the shell
root only while the vault is unlocked and `overlay is .None`:

| Binding | Command id | Action |
|---|---|---|
| `Cmd/Ctrl+K` | `search-trigger` | Palette (focuses query via `ui.Cmds.focus`) |
| `Cmd/Ctrl+Shift+N` | `new-host` | New host editor |
| `Cmd/Ctrl+Shift+L` | `lock-vault` | Lock vault |
| `Cmd/Ctrl+Shift+S` | `shortcut:files-dock` | Toggle files dock on its stored side (no tabs → no-op; `rep_cmd_shortcut`) |
| `Cmd/Ctrl+,` | `tool-settings` | Settings |
| `Cmd/Ctrl+B` | `shortcut:sidebar` | Toggle sidebar (`rep_cmd_shortcut`) |
| `Cmd/Ctrl+Tab` | `shortcut:next-tab` | Next tab (`rep_cmd_shortcut`, wraps, >1 tab) |
| `Cmd/Ctrl+Shift+Tab` | `shortcut:prev-tab` | Previous tab |

- `ui.Mods.cmd` is Command on macOS and Control on Windows/Linux (`ui.engine.mac_mods`), so one
  table mirrors CppTerm's Qt `command` chords on every host. (Note: `Mods.ctrl` is Win/Super on
  Windows and is not used for these chords.) Plain text-editing chords (`Cmd/Ctrl+A/C/V/X/Z/Y`) stay
  with focused fields because `ui.edit_key` claims them before any `View.key` binding. Letter chords
  arrive lowercase under Cmd/Ctrl on all hosts (`KeyIn.Char`).
- **Palette**: `Cmd/Ctrl+K` closes it when open; Tab is swallowed; Up/Down move, Enter runs; the
  query field gets focus through `ui.Cmds.focus`.
- **Escape**: closes overlays; cancels confirm sub-states (host delete, keychain remove, known-host
  delete, snippet delete/run, forwarding delete, restart confirm, SFTP inline bar); cancels the
  host-key prompt; cancels an in-progress resize-handle drag and restores the stored width
  (`layout:drag-cancel`, bound on the shell root while `layout_drag != REP_DRAG_NONE`). Inside the
  modal overlay wrapper (`rep-ov-host`, `overlay: true, blocks_input: true`) overlay keys win over
  base bindings.
- **Enter**: focused overlay form fields submit (`rep_field_enter`, focus-owned).
- **Live terminal**: `live_surface.blood` `on_input` consumes keys/text while focused (as C++
  `liveOnKey` precedes global shortcuts) and emits `.TermInput`; text, Enter/Backspace/Tab/Esc/
  arrows/Home/End/PageUp/Down/Delete/F1–F12 and Ctrl+letter are forwarded to the SSH channel.
- A second `View.key` layer for the palette's modal field is scoped to the palette subtree; tests in
  `src/app/actions/shortcut_tests.blood` and `polish_tests.blood` pin the ids.

## Theme and motion

- **One theme: Blood Charcoal** (`src/ui/theme.blood`). `theme.dark()` is the workspace/dialog
  palette (`bg #111113`, `text #f4f4f5`, `accent #dc2626`, brand mark `#dc1f3a`); `theme.sidebar()`
  is the `#0D0D10` frame palette for the sidebar/status bar; `theme.light()` exists only as a
  transitional alias of `dark()` kept for callers. The terminal canvas uses the official "Blood
  Dark" palette (`#0F1116` / `#E0E4EB` / cursor `#F0525F`). There is no System/Light appearance,
  no theme switcher, and no `settings-theme:*` handling.
- The native title bar is painted dark (`#0D0D10` caption, `#F4F4F5` text, `#27272A` border,
  immersive dark mode) via `win_apply_titlebar` from `src/app/window.blood`; it is a no-op in
  headless runs.
- **Engine-native motion** (`src/ui/motion.blood`): four critically damped spring tokens — TOUCH
  0.14 s (switch knob, segmented indicator, tab fill, focus bars), PRESENCE 0.17 s (overlay layers,
  confirm bars, mount fades), RISE 0.20 s (toasts, launcher), GLIDE 0.26 s (`rep-main` FLIP X when
  the sidebar collapses/expands, snapped to `.Snap` while the sidebar edge is dragged). The Split
  menu's dock-position plate glides on `MOTION_TOUCH.enter`; the drag badge and handle visuals are
  static (no track). `rep_shell` passes `WindowSpec.motion = Instant` when
  `settings.reduce_motion || snap`, otherwise `Full`; Instant snaps every track/spring/enter/exit
  fade to its end state (this is also what makes snapshot captures deterministic).
- Animation roots: only the outermost newly mounted node animates (engine rule), so overlay layers,
  toast roots and the launcher root own enter tracks; wrapper rows own bar fades; confirm bars rise
  4 px, overlays rise 6 px, toasts rise 12 px with `fade_exit`.
- **Exit ghosts**: `m_layer_style` and `m_rise_style` set `fade_exit: true`, so closing overlays,
  confirm bars and toasts leaves non-interactive fading ghosts; ghosts are disabled under
  `MotionPref.Instant`/snap.
- **Timers**: the demo SFTP transfer queue tick (16 ms, armed only while the queue is visible with
  Active transfers and never when `s.snap`); the live 16 ms tick chain for SSH/SFTP/forward pumps
  (armed while live work remains, shared guard across the three runtimes); the live 500 ms
  `.Housekeep` timer (toast TTL sweep against wall-clock `s.now_ms`, minimize poll for
  `K32EmptyWorkingSet` trim, re-armed while unlocked or while toasts exist, never in demo/snapshot).
  No motion uses app timer chains.
- **Toasts**: 3.6 s TTL (`REP_TOAST_TTL_MS`), max 4 visible, swept on live ticks and on
  `.Housekeep`; `next_toast_id` monotonic across live boot.
- **SFTP drag ghost**: `sftp/queue.blood` draws a decorative clamped ghost chip (`drag-ghost`) at the
  pointer position fed by `sftp:drag-begin` / `sftp:drag-move` / `sftp:drag-pos` commands from the
  panes; it does not hit-test or intercept input.

## Platform layer: pure-Blood Win32 FFI

`src/platform/win.blood` replaces the old C helper files. It declares `extern service WinSys` with
the exact import list in `package.blood` `ffi.symbols` (**35 entries**) and links `dwmapi`,
`advapi32`, `user32`, `comdlg32` through `ffi.windows: Link { libs }` (kernel32 implicit). No
`std.Unsafe`, no `.c`/`.h` sources, no build step for C.

- **`@repr(C)` `CredentialW`** (80 bytes, matching `wincred.h`) is filled/copied via `RtlMoveMemory`
  / `RtlZeroMemory`; credential blobs are wiped before `CredFree`.
- **`@repr(C)` `OpenFileNameW`** (152 bytes, matching `<commdlg.h>` with explicit alignment pads) is
  used by `win_save_file_dialog` for `GetSaveFileNameW`: filter pairs include `*.bloodterm`, default
  extension `bloodterm`, title `"Save BloodTerm export"`, a 4096-unit UTF-16 buffer, and returns the
  chosen path (`""` on cancel). The app appends `.bloodterm` when missing.
- Wrappers used by the app: `win_prepare_env` (sets `BLOOD_UI_CLEARTYPE=0` when unset; maps truthy
  `BLOODTERM_LOW_MEMORY` to `BLOOD_UI_PREFER_WARP=1` when unset; never overrides user values),
  `win_apply_titlebar`, `win_trim_working_set` (`K32EmptyWorkingSet` on `GetCurrentProcess`),
  `win_main_window_minimized` (`IsIconic` via window discovery), `win_cred_write` /
  `win_cred_read` / `win_cred_delete`, `win_clipboard_write` / `win_clipboard_read` (used by
  `src/platform/clipboard.blood`: `rep_clipboard_set` / `rep_clipboard_get`), and
  `win_save_file_dialog`.
- The exe icon and `VERSIONINFO` come from the `package.blood` manifest (`windows: Windows { icon:
  "assets/icon.ico", ... }`); `ui`'s window class loads resource id 1 — no runtime Win32 icon code.
- Callers must `provide { ..., WinSys }` at the root (`main()` does) or in tests. To add a Win32
  call: add the symbol to `ffi.symbols` (and the lib to `ffi.windows.libs` if not kernel32), declare
  the `fn ... = "ExactName"` in `WinSys`, and wrap it in `src/platform/`; keep raw pointers as
  addresses because the FFI has no address-of-local/slice-to-pointer.

## Testing, fixtures and captures

- **Unit/integration tests:** `. .\scripts\env.ps1; & .\scripts\dev-server.ps1 -Port 2222 |
  Out-Null; $env:BLOOD_NO_VERDICT_CACHE='1'; & $env:BLOOD_BIN test --offline` → **212/212**
  (45 test files). Tests read the synthetic dev server's banner at `%TEMP%\opencode\devserver.out`
  and no-op when it is absent; a stale banner with the port closed makes them fail (re-run
  `scripts\dev-server.ps1` or delete the banner). Coverage includes: replica state/scene invariants
  for all 33 scenes (`app_tests.blood`), command/edit handlers (`action_cmd_tests.blood`, shortcut
  and polish tests, overlay `*_tests.blood`, `sftp/*_tests.blood`), shell layout/geometry/drag/
  render/Split-menu tests (`actions/layout_tests.blood`, 13 tests), hover pointer cursor tests
  (`actions/cursor_tests.blood`, 3 tests: command map + fast path, I-beam over enabled
  fields/text areas, EW/NS over sidebar/dock/split handles), live settings/workspace
  encode/parse/boot/round-trip, live SSH/SFTP/forward/export/updater runtime tests
  (`live/rlive_*_tests.blood`, including the updater `op_ready` regression), vault
  store/keychain/keygen/export, crypto seal, SSH/SFTP/tunnel against the dev server, and the
  updater core (`src/updater/*_tests.blood`, 41 tests, mock transports). `blood check --offline`
  is clean. Use `BLOOD_NO_VERDICT_CACHE=1` to bypass cached test verdicts. The Release workflow
  runs the same check + tests on a runner without the dev server (banner-gated tests no-op).
- **Fixtures:** demo data lives in `src/app/demo/data.blood` and `src/app/demo/scenes.blood`
  (`rep_init_demo`, `apply_scene` for 33 scenes, ported from CppTerm `app.cpp`); the demo terminal
  model (`terminal_model.blood`) supplies canned transcripts/prompt runs. Tests build explicit
  state via `new_rep_state()` / `rep_init_demo(...)` and assert scene invariants; live tests use
  explicit temp data directories and mock transports rather than touching real `%LOCALAPPDATA%` or
  GitHub.
- **Scene captures:** `target\bloodterm.exe --scene NAME --headless-render <png> --frames 4`
  (`--frames` required; v0.0.26 has no `--snap`/`--headless-still` engine flags). `--scene` (or
  `--demo`/`--replica`) is required for demo state — scene-less `--headless-render`/`--snap` and a
  no-arg run boot the live backend (headless no-arg shows "Vault is locked"). 2560x1600 RGBA PNG,
  settled motion (`MotionPref.Instant`), 33 scenes. The final run
  `python scripts\verify_scenes.py --frames 4` captured 33/33 OK and compared 33/33 with
  `snapdiff.py` against the CppTerm snapshots (brand-string masks): pooled >tol8 **99.9818%**
  (134,060,385 / 134,084,784), pooled >tol48 **43.6130%**.
- **Snapshot diffs are not a colour parity gate** after Blood Charcoal: the palette intentionally
  differs from CppTerm, so the diff percentages are dominated by colour. Use captures to check
  rendering/scene wiring and layout regressions, not to assert pixel parity; the old pre-theme
  P0.5 baseline is obsolete. Details and commands:
  [BUILD.md](BUILD.md#headless-replica-captures-and-snapshot-comparison).
- **Memory:** `scripts\measure-memory.ps1` samples WorkingSet64 / PrivateMemorySize64 /
  WorkingSetPrivate for a windowed demo scene; current numbers and env defaults are in README
  [Memory use](README.md#memory-use) and BUILD.md.

## Known gaps

Implemented and wired live: default live boot and vault create/unlock/device-unlock/lock, the 33
demo scenes, settings (`app.settings.v1`) and workspace (`workspace.json`) persistence, Ed25519
keygen, live SSH tabs with the `vt` terminal surface, live SFTP browsing/transfers/mutations, live
host/group/key/known-host/snippet/forward CRUD, `.bloodterm` export with native Save dialog, local
`-L` forwarding with auto-start rules, global shortcuts/Esc/Enter handling, overlay exit ghosts,
toast TTL sweep, SFTP drag ghost, the shell layout (resizable sidebar / Files dock / terminal
split, four dock sides, stacked split, Split menu, SFTP header layout buttons), the hover pointer
cursor (post-v0.2.2 on `main`: I-beam over enabled fields/text areas, ResizeEW/ResizeNS over the
layout dividers), the signed updater (Settings card, 32 px strip, restart confirm, startup
apply/rollback, `op_ready` latch), and the GitHub Actions Release workflow (publish on tag push).

Remaining, specific gaps:

- **Live terminal:** no scrollback, mouse wheel, mouse reporting, selection, copy, right-click, or
  Ctrl+V paste; wide/grapheme glyphs approximate; click required for keyboard focus; sockets close
  on tab close/lock, not explicitly on window quit.
- **Forwarding:** only local `-L`; `.Remote`/`.Dynamic` show an info toast; each accepted client
  blocks the tick for its SSH login (dial 2 s / handshake 2.8 s); no channel multiplexing; EOF
  closes both directions.
- **SFTP:** folder transfer unsupported; ephemeral quick-connect tabs require an open host session;
  one transfer per tick.
- **Shell layout:** no hand/pointer cursor over buttons or clickable rows (hover cursors are wired
  only for the I-beam over enabled text inputs/text areas and EW/NS resize arrows over the layout
  handles; `ui` has no declarative per-node cursor attribute, so app hover handlers drive them);
  no gradient surface in `ui`, so the resting handle seam is a stepped 3-piece accent line and
  hover only brightens (full-height accent line only while dragging); Top/Bottom docks at the
  auto 276 px height leave ~78 px per SFTP pane (header + breadcrumbs only until enlarged);
  double-click reset uses the engine's 400 ms / 4 pt window; no single "reset whole layout"
  command (double-click each handle: sidebar 292, dock auto, split 0.5).
- **Auth / CRUD / export:** SSH agent auth, key import, passphrase-protected generated keys,
  snippet run/paste in live, saved hosts from quick connect, and live export import are not
  available and show their documented messages. Key delete works (`vault.delete_key`).
- **Palette:** scroll-into-view is not implemented — `ui` v0.0.26 exposes no public scroll-offset API
  for `v.scroll`, engine `Ephemera` scroll setters are unreachable from app code, and
  `VList.scroll_to` only applies to `v.list`.
- **Updater:** the interactive GUI restart/relaunch path is not exercised end-to-end by
  automation (v0.2.2 assets are built/signed/verified and uploaded as workflow artifacts by the
  Release workflow; the tag push publishes); synchronous curl blocks the UI after paint (check
  < 2 s normally, metadata cap 60 s, payload cap 600 s); disabled in
  demo/snapshot/headless/`--list-scenes` and via `BLOODTERM_NO_UPDATER=1`.
- **RAM:** no Settings low-memory toggle (env only).

The README [Coverage](README.md#coverage) table is the source of truth for what is live, demo-only
or limited.
