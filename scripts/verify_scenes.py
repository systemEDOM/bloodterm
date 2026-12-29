#!/usr/bin/env python3
"""Capture every replica scene and compare it against the CppTerm reference snapshots.

Usage:
  python scripts/verify_scenes.py [--scenes a,b,c] [--exe target\\bloodterm.exe]
      [--ref-dir <cppterm snapshots>] [--shots-dir target\\shots]
      [--out-dir target\\snapdiff] [--tol 8] [--tol2 48] [--frames 4]
      [--compare-only | --no-capture] [--extra-mask X,Y,W,H ...] [--no-mask]
      [--zoom 2] [--fail-over PCT] [--timeout 60] [--no-tol2]

Default mode (run from the repo root, or anywhere - paths are resolved for you):
  1. Scene list = base names of *.png in --ref-dir (sorted; falls back to --scenes
     when the ref dir has no PNGs). --scenes selects/filters a subset.
  2. Capture: <exe> --scene NAME --headless-render <shots-dir>\\rep_NAME.png --frames N
     (headless, cwd = repo root, absolute paths); requires exit code 0 and a
     2560x1600 PNG. Skipped with --compare-only / --no-capture.
  3. Compare: scripts/snapdiff.py --no-heatmap per scene, with the masks for that
     scene; --out <out-dir>\\NAME for --tol and <out-dir>\\NAME\\tol2 for --tol2.
     report.txt of each run is parsed for pixels over tol (count, %), max/mean delta.
  4. Prints one table row per scene plus totals, pooled percentages, worst scenes
     and a FAILURES list.

Exit codes:
  0  every capture/compare ran (diff sizes are reported, not failures) and
     --fail-over (if given) is satisfied
  1  a capture or compare failed, or --fail-over PCT was exceeded
  2  usage/config error (bad arguments, missing exe/ref dir/snapdiff.py, no scenes)
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

try:
    from PIL import Image
except Exception as exc:  # pragma: no cover - environment guard
    print(f"verify_scenes: needs Pillow ({exc})", file=sys.stderr)
    raise SystemExit(2)


REPO_ROOT = Path(__file__).resolve().parent.parent
SNAPDIFF = Path(__file__).resolve().parent / "snapdiff.py"

DEFAULT_REF_DIR = Path(r"C:\Users\edom_\CLionProjects\cppterm\snapshots")
DEFAULT_EXE = REPO_ROOT / "target" / "bloodterm.exe"
DEFAULT_SHOTS_DIR = REPO_ROOT / "target" / "shots"
DEFAULT_OUT_DIR = REPO_ROOT / "target" / "snapdiff"

EXPECTED_SIZE = (2560, 1600)  # physical pixels of every replica capture (1280x800 @ 2x)
SHOT_PREFIX = "rep_"          # captured file: <shots-dir>\rep_<scene>.png
TOP_WORST = 5                 # how many scenes to list in the "worst" lines
SNAPDIFF_TIMEOUT = 180.0      # seconds per snapdiff invocation

# ---------------------------------------------------------------------------
# Mask presets (physical pixels, "X,Y,W,H"). Edit this block when a brand area
# or a scene needs another excluded rectangle.
# ---------------------------------------------------------------------------
MASK_PRESETS = {
    # Shell scenes (sidebar visible): sidebar wordmark + byline. Applied to every
    # scene whose name does NOT start with one of the auth prefixes below.
    "sidebar": ["96,18,470,64"],
    # Auth screens (scene names starting with one of these prefixes) get "auth" instead.
    "auth_prefixes": ("onboarding", "locked"),
    # Auth screens: brand strings (heading, tagline, footer line).
    "auth": ["70,56,440,64", "1460,356,150,44", "322,846,240,48"],
}

# Extra masks per scene, added on top of the preset chosen above (disabled by --no-mask).
SCENE_EXTRA_MASKS = {
    "empty-hosts": ["1215,854,716,36"],  # launcher brand body line
    # "palette": ["X,Y,W,H"],
}

RE_OVER = re.compile(r"^pixels over tol:\s*(\d+)\s*\(([0-9.]+)%\)", re.MULTILINE)
RE_MAXMEAN = re.compile(r"^max abs delta:\s*(\d+)\s+mean abs delta:\s*([0-9.]+)", re.MULTILINE)
RE_SIZE = re.compile(r"^size:\s*(\d+)x(\d+)", re.MULTILINE)
RE_UNMASKED = re.compile(r"^unmasked pixels:\s*(\d+)", re.MULTILINE)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _error(msg: str) -> int:
    print(f"verify_scenes: error: {msg}", file=sys.stderr)
    return 2


def _first_line(data, limit: int = 180) -> str:
    if not data:
        return ""
    if isinstance(data, bytes):
        data = data.decode("utf-8", "replace")
    for line in str(data).splitlines():
        line = line.strip()
        if line:
            return line[:limit]
    return ""


def parse_rects(values, ap: argparse.ArgumentParser) -> list[str]:
    """Validate X,Y,W,H masks and return them normalized as 'x,y,w,h' strings."""
    rects: list[str] = []
    for raw in values or []:
        parts = raw.split(",")
        if len(parts) != 4:
            ap.error(f"bad --extra-mask '{raw}' (want X,Y,W,H)")
        try:
            x, y, w, h = (int(p.strip(), 0) for p in parts)
        except ValueError:
            ap.error(f"bad --extra-mask '{raw}' (want four integers X,Y,W,H)")
        if w <= 0 or h <= 0:
            ap.error(f"bad --extra-mask '{raw}' (width and height must be > 0)")
        rects.append(f"{x},{y},{w},{h}")
    return rects


def masks_for(scene: str, extra: list[str], no_mask: bool) -> list[str]:
    """Masks applied to one scene: preset (unless --no-mask) + scene extras + CLI extras."""
    masks: list[str] = []
    if not no_mask:
        if scene.startswith(tuple(MASK_PRESETS["auth_prefixes"])):
            masks.extend(MASK_PRESETS["auth"])
        else:
            masks.extend(MASK_PRESETS["sidebar"])
        masks.extend(SCENE_EXTRA_MASKS.get(scene, []))
    masks.extend(extra)
    seen = set()
    out: list[str] = []
    for m in masks:
        if m not in seen:
            seen.add(m)
            out.append(m)
    return out


def mask_summary(no_mask: bool, extra: list[str]) -> str:
    chunks: list[str] = []
    if no_mask:
        chunks.append("presets off")
    else:
        chunks.append("sidebar [" + ", ".join(MASK_PRESETS["sidebar"]) + "]")
        prefixes = ", ".join(p + "*" for p in MASK_PRESETS["auth_prefixes"])
        chunks.append(f"auth ({prefixes}) [" + ", ".join(MASK_PRESETS["auth"]) + "]")
        if SCENE_EXTRA_MASKS:
            chunks.append("scene-extra " + "; ".join(f"{k} [{', '.join(v)}]" for k, v in SCENE_EXTRA_MASKS.items()))
    chunks.append("cli-extra [" + ", ".join(extra) + "]" if extra else "cli-extra none")
    return " | ".join(chunks)


def discover_scenes(ref_dir: Path, requested: list[str], ap: argparse.ArgumentParser) -> list[str]:
    if not ref_dir.is_dir():
        ap.error(f"reference directory not found: {ref_dir}")
    refs = sorted(p.stem for p in ref_dir.glob("*.png") if p.is_file())
    if requested:
        if not refs:
            return requested  # fallback: ref dir has no PNGs, trust --scenes as given
        lookup = {r.lower(): r for r in refs}
        chosen: list[str] = []
        unknown: list[str] = []
        for name in requested:
            canon = name if name in refs else lookup.get(name.lower())
            if canon is None:
                unknown.append(name)
            elif canon not in chosen:
                chosen.append(canon)
        if unknown:
            ap.error(f"unknown scene(s) not found in {ref_dir}: {', '.join(unknown)}")
        return chosen
    if not refs:
        ap.error(f"no *.png reference snapshots in {ref_dir} and no --scenes given")
    return refs


def capture_scene(exe: Path, scene: str, shot: Path, frames: int, timeout: float) -> tuple[str, str]:
    """Run one headless capture. Returns ('ok', '') or ('FAIL', short detail)."""
    if shot.exists():
        try:
            shot.unlink()  # never accept a stale capture from an earlier run
        except OSError as exc:
            return "FAIL", f"cannot remove stale {shot}: {exc}"
    cmd = [str(exe), "--scene", scene, "--headless-render", str(shot), "--frames", str(frames)]
    try:
        proc = subprocess.run(cmd, cwd=str(REPO_ROOT), stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    except subprocess.TimeoutExpired:
        return "FAIL", f"timeout after {timeout:g}s"
    except OSError as exc:
        return "FAIL", f"cannot start exe: {exc}"
    if proc.returncode != 0:
        line = _first_line(proc.stderr) or _first_line(proc.stdout)
        return "FAIL", f"exit code {proc.returncode}" + (f": {line}" if line else "")
    if not shot.is_file():
        return "FAIL", f"no PNG written ({shot})"
    try:
        with Image.open(shot) as im:
            size = im.size
    except Exception as exc:  # unreadable / not an image
        return "FAIL", f"bad PNG: {exc}"
    if tuple(size) != EXPECTED_SIZE:
        return "FAIL", f"size {size[0]}x{size[1]} (want {EXPECTED_SIZE[0]}x{EXPECTED_SIZE[1]})"
    return "ok", ""


def parse_report(path: Path) -> dict | None:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    m_over = RE_OVER.search(text)
    m_mm = RE_MAXMEAN.search(text)
    m_size = RE_SIZE.search(text)
    m_active = RE_UNMASKED.search(text)
    if not (m_over and m_mm and m_size and m_active):
        return None
    return {
        "n_over": int(m_over.group(1)),
        "pct": float(m_over.group(2)),
        "n_active": int(m_active.group(1)),
        "max": int(m_mm.group(1)),
        "mean": float(m_mm.group(2)),
        "size": f"{m_size.group(1)}x{m_size.group(2)}",
    }


def run_snapdiff(shot: Path, ref: Path, out_dir: Path, tol: int, masks: list[str],
                 zoom: int) -> tuple[dict | None, str | None]:
    """Run scripts/snapdiff.py once and parse its report.txt. Returns (stats, error)."""
    report = out_dir / "report.txt"
    # Drop stale outputs so an old report/heatmap can never be mistaken for this run's.
    for stale in (report, out_dir / "diff_heatmap.png"):
        try:
            if stale.exists():
                stale.unlink()
        except OSError:
            pass
    cmd = [sys.executable, str(SNAPDIFF), "--ours", str(shot), "--ref", str(ref),
           "--out", str(out_dir), "--tol", str(tol), "--no-heatmap", "--zoom", str(zoom)]
    for m in masks:
        cmd += ["--mask", m]
    try:
        proc = subprocess.run(cmd, cwd=str(REPO_ROOT), stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              text=True, errors="replace", timeout=SNAPDIFF_TIMEOUT)
    except subprocess.TimeoutExpired:
        return None, f"snapdiff timed out after {SNAPDIFF_TIMEOUT:g}s"
    except OSError as exc:
        return None, f"cannot start snapdiff: {exc}"
    # snapdiff exit 0 = within tol, 1 = pixels over tol (a report, not a failure), 2 = error.
    if proc.returncode not in (0, 1):
        msg = _first_line(proc.stderr) or _first_line(proc.stdout) or "no error output"
        return None, f"snapdiff exit {proc.returncode}: {msg}"
    if not report.is_file():
        return None, f"snapdiff wrote no report ({report})"
    stats = parse_report(report)
    if stats is None:
        return None, f"cannot parse {report}"
    return stats, None


def pct_text(st: dict | None) -> str:
    return f"{st['pct']:.4f}" if st else "-"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="verify_scenes.py",
        description="Capture every replica scene and compare it against the CppTerm reference snapshots.",
        epilog="Exit codes: 0 all captures/compares ran (and --fail-over satisfied); "
               "1 capture/compare failure or --fail-over exceeded; 2 usage/config error.",
    )
    ap.add_argument("--scenes", action="append", default=[], metavar="a,b,c",
                    help="scene name(s), comma separated and/or repeated; filters the ref-dir list")
    ap.add_argument("--exe", default=str(DEFAULT_EXE), help="replica executable (default: target\\bloodterm.exe)")
    ap.add_argument("--ref-dir", default=str(DEFAULT_REF_DIR),
                    help="CppTerm snapshots directory (default: %(default)s)")
    ap.add_argument("--shots-dir", default=str(DEFAULT_SHOTS_DIR),
                    help="capture directory, files rep_<scene>.png (default: target\\shots)")
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR),
                    help="snapdiff output root, one subdir per scene (default: target\\snapdiff)")
    ap.add_argument("--tol", type=int, default=8, help="per-channel tolerance for the primary %% column (default: 8)")
    ap.add_argument("--tol2", type=int, default=48, help="second tolerance column (default: 48)")
    ap.add_argument("--no-tol2", action="store_true", help="drop the --tol2 column and its snapdiff run")
    ap.add_argument("--frames", type=int, default=4, help="--frames value passed to the capture (default: 4)")
    ap.add_argument("--compare-only", action="store_true",
                    help="skip capture; compare existing <shots-dir>\\rep_<scene>.png files")
    ap.add_argument("--no-capture", action="store_true", help="same as --compare-only")
    ap.add_argument("--extra-mask", action="append", default=[], metavar="X,Y,W,H",
                    help="extra mask rect appended to every scene (repeatable)")
    ap.add_argument("--no-mask", action="store_true",
                    help="disable mask presets (--extra-mask still applies)")
    ap.add_argument("--zoom", type=int, default=2, help="zoom passed to snapdiff (default: 2)")
    ap.add_argument("--fail-over", type=float, default=None, metavar="PCT",
                    help="exit 1 if any scene's masked >tol percentage is above PCT")
    ap.add_argument("--timeout", type=float, default=60.0, metavar="SEC",
                    help="per-capture subprocess timeout in seconds (default: 60)")

    args = ap.parse_args(argv)

    if not (0 <= args.tol <= 255):
        ap.error("--tol must be in 0..255")
    if not (0 <= args.tol2 <= 255):
        ap.error("--tol2 must be in 0..255")
    if args.frames < 1:
        ap.error("--frames must be >= 1")
    if args.zoom < 1:
        ap.error("--zoom must be >= 1")
    if args.timeout <= 0:
        ap.error("--timeout must be > 0")
    if args.fail_over is not None and args.fail_over < 0:
        ap.error("--fail-over must be >= 0")

    extra_masks = parse_rects(args.extra_mask, ap)

    if not SNAPDIFF.is_file():
        return _error(f"snapdiff.py not found next to this script: {SNAPDIFF}")

    exe = Path(args.exe).expanduser().resolve()
    ref_dir = Path(args.ref_dir).expanduser().resolve()
    shots_dir = Path(args.shots_dir).expanduser().resolve()
    out_dir = Path(args.out_dir).expanduser().resolve()

    requested: list[str] = []
    for chunk in args.scenes:
        for part in chunk.split(","):
            part = part.strip()
            if part and part not in requested:
                requested.append(part)

    scenes = discover_scenes(ref_dir, requested, ap)
    skip_capture = args.compare_only or args.no_capture
    show_tol2 = not args.no_tol2

    if not skip_capture:
        if not exe.is_file():
            return _error(f"exe not found: {exe} "
                          "(pass --exe, or use --compare-only to reuse existing captures)")
        try:
            shots_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            return _error(f"cannot create shots dir {shots_dir}: {exc}")

    print(f"verify_scenes: {len(scenes)} scene(s) | capture {'off' if skip_capture else 'on'} | tol={args.tol}"
          + (f" tol2={args.tol2}" if show_tol2 else "")
          + ("" if skip_capture else f" | frames={args.frames} | timeout={args.timeout:g}s"))
    print(f"  exe:   {'(skipped)' if skip_capture else exe}")
    print(f"  ref:   {ref_dir}")
    print(f"  shots: {shots_dir}")
    print(f"  out:   {out_dir}")
    print(f"  masks: {mask_summary(args.no_mask, extra_masks)}")

    rows: list[dict] = []
    failures: list[str] = []
    tol2_enabled = show_tol2

    for name in scenes:
        shot = shots_dir / f"{SHOT_PREFIX}{name}.png"
        ref = ref_dir / f"{name}.png"
        row: dict = {"name": name, "cap": "skip" if skip_capture else "", "st": None, "st2": None}

        if not skip_capture:
            status, detail = capture_scene(exe, name, shot, args.frames, args.timeout)
            row["cap"] = status
            if status != "ok":
                failures.append(f"{name}: capture failed ({detail})")
                rows.append(row)
                continue

        if not shot.is_file():
            if skip_capture:
                row["cap"] = "FAIL"
            failures.append(f"{name}: missing capture {shot} "
                            "(capture it, or drop --compare-only/--no-capture)")
            rows.append(row)
            continue
        if not ref.is_file():
            failures.append(f"{name}: missing reference {ref}")
            rows.append(row)
            continue

        masks = masks_for(name, extra_masks, args.no_mask)
        scene_out = out_dir / name

        st, err = run_snapdiff(shot, ref, scene_out, args.tol, masks, args.zoom)
        if err:
            failures.append(f"{name}: compare tol={args.tol} failed: {err}")
            rows.append(row)
            continue
        row["st"] = st

        if tol2_enabled:
            if args.tol2 == args.tol:
                row["st2"] = st
            else:
                st2, err2 = run_snapdiff(shot, ref, scene_out / "tol2", args.tol2, masks, args.zoom)
                if err2:
                    failures.append(f"{name}: compare tol={args.tol2} failed: {err2}")
                else:
                    row["st2"] = st2

        rows.append(row)

    # ---- table -----------------------------------------------------------
    hdr_p1 = f">tol{args.tol}%"
    hdr_p2 = f">tol{args.tol2}%"
    cap_cells = [r["cap"] for r in rows]
    size_cells = [r["st"]["size"] if r["st"] else "-" for r in rows]
    p1_cells = [pct_text(r["st"]) for r in rows]
    p2_cells = [pct_text(r["st2"]) for r in rows]
    max_cells = [str(r["st"]["max"]) if r["st"] else "-" for r in rows]
    mean_cells = [f"{r['st']['mean']:.4f}" if r["st"] else "-" for r in rows]

    w_scene = max([len("scene")] + [len(r["name"]) for r in rows])
    w_cap = max([len("cap")] + [len(c) for c in cap_cells])
    w_size = max([len("size")] + [len(c) for c in size_cells])
    w_p1 = max([len(hdr_p1)] + [len(c) for c in p1_cells])
    w_p2 = max([len(hdr_p2)] + [len(c) for c in p2_cells])
    w_max = max([len("max")] + [len(c) for c in max_cells])
    w_mean = max([len("mean")] + [len(c) for c in mean_cells])

    header = f"{'scene':<{w_scene}}  {'cap':<{w_cap}}  {'size':<{w_size}}  {hdr_p1:>{w_p1}}"
    if show_tol2:
        header += f"  {hdr_p2:>{w_p2}}"
    header += f"  {'max':>{w_max}}  {'mean':>{w_mean}}"

    print()
    print(header)
    print("-" * len(header))
    for i, r in enumerate(rows):
        line = (f"{r['name']:<{w_scene}}  {cap_cells[i]:<{w_cap}}  {size_cells[i]:<{w_size}}"
                f"  {p1_cells[i]:>{w_p1}}")
        if show_tol2:
            line += f"  {p2_cells[i]:>{w_p2}}"
        line += f"  {max_cells[i]:>{w_max}}  {mean_cells[i]:>{w_mean}}"
        print(line)

    # ---- totals / worst / failures ----------------------------------------
    compared = [r for r in rows if r["st"] is not None]
    cap_ok = sum(1 for r in rows if r["cap"] == "ok")
    cap_fail = sum(1 for r in rows if r["cap"] == "FAIL")
    cap_skip = sum(1 for r in rows if r["cap"] == "skip")
    cmp_ok = len(compared)
    cmp_failed = len(rows) - cmp_ok

    n_over = sum(r["st"]["n_over"] for r in compared)
    n_active = sum(r["st"]["n_active"] for r in compared)
    pooled = (100.0 * n_over / n_active) if n_active else 0.0

    print()
    print(f"TOTAL {len(rows)} scene(s) | capture: {cap_ok} ok, {cap_fail} failed, {cap_skip} skipped"
          f" | compare: {cmp_ok} ok, {cmp_failed} failed")
    pooled_line = f"  pooled >tol{args.tol}: {pooled:.4f}% ({n_over} / {n_active} px)"
    if show_tol2:
        c2 = [r for r in rows if r["st2"] is not None]
        n2 = sum(r["st2"]["n_over"] for r in c2)
        a2 = sum(r["st2"]["n_active"] for r in c2)
        pooled2 = (100.0 * n2 / a2) if a2 else 0.0
        pooled_line += f" | pooled >tol{args.tol2}: {pooled2:.4f}% ({n2} / {a2} px)"
    print(pooled_line)

    if compared:
        worst = sorted(compared, key=lambda r: r["st"]["pct"], reverse=True)[:TOP_WORST]
        suffix = f" (top {TOP_WORST} of {len(compared)})" if len(compared) > TOP_WORST else ""
        print(f"  worst >tol{args.tol}: "
              + ", ".join(f"{r['name']} {r['st']['pct']:.4f}%" for r in worst) + suffix)
        if show_tol2 and args.tol2 != args.tol:
            c2 = [r for r in rows if r["st2"] is not None]
            if c2:
                worst2 = sorted(c2, key=lambda r: r["st2"]["pct"], reverse=True)[:TOP_WORST]
                suffix2 = f" (top {TOP_WORST} of {len(c2)})" if len(c2) > TOP_WORST else ""
                print(f"  worst >tol{args.tol2}: "
                      + ", ".join(f"{r['name']} {r['st2']['pct']:.4f}%" for r in worst2) + suffix2)

    if failures:
        print()
        print(f"FAILURES ({len(failures)}):")
        for text in failures:
            print(f"  - {text}")

    exit_code = 1 if failures else 0
    if args.fail_over is not None:
        over_limit = [r for r in compared if r["st"]["pct"] > args.fail_over]
        if over_limit:
            over_limit.sort(key=lambda r: r["st"]["pct"], reverse=True)
            print()
            print(f"FAIL-OVER: {len(over_limit)} scene(s) over {args.fail_over:g}% at tol{args.tol}: "
                  + ", ".join(f"{r['name']} {r['st']['pct']:.4f}%" for r in over_limit))
            exit_code = 1
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
