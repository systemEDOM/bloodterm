#!/usr/bin/env python3
"""Compare a BloodTerm capture against a CppTerm reference snapshot.

Usage:
  python scripts/snapdiff.py --ours target/shots/empty-hosts.png \
      --ref C:/Users/edom_/CLionProjects/cppterm/snapshots/empty-hosts.png \
      --out target/snapdiff [--tol 8] [--mask X,Y,W,H ...] \
      [--crop X,Y,W,H,NAME ...] [--zoom 2]

Outputs (in --out):
  diff_heatmap.png  amplified difference map (red where over tolerance)
  report.txt        summary: size, differing pixels, max/mean delta, bbox
  crop_<NAME>.png   optional side-by-side (ours | reference | diff) crop, zoomed

Exit code: 0 when every unmasked pixel is within --tol, 1 otherwise, 2 on usage/size errors.
Coordinates are physical pixels of the images (e.g. 2560x1600).
"""
from __future__ import annotations

import argparse
import os
import sys
from typing import Iterable

try:
    import numpy as np
    from PIL import Image, ImageDraw
except Exception as exc:  # pragma: no cover - environment guard
    print(f"snapdiff: needs Pillow and numpy ({exc})", file=sys.stderr)
    sys.exit(2)


def parse_rects(values: Iterable[str]) -> list[tuple[int, int, int, int]]:
    rects: list[tuple[int, int, int, int]] = []
    for raw in values or []:
        parts = raw.split(",")
        if len(parts) != 4:
            raise ValueError(f"bad rect '{raw}' (want X,Y,W,H)")
        rects.append(tuple(int(p, 0) for p in parts))  # type: ignore[arg-type]
    return rects


def parse_crops(values: Iterable[str]) -> list[tuple[int, int, int, int, str]]:
    crops: list[tuple[int, int, int, int, str]] = []
    for raw in values or []:
        parts = raw.split(",")
        if len(parts) != 5:
            raise ValueError(f"bad crop '{raw}' (want X,Y,W,H,NAME)")
        crops.append((int(parts[0], 0), int(parts[1], 0), int(parts[2], 0), int(parts[3], 0), parts[4]))
    return crops


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ours", required=True)
    ap.add_argument("--ref", required=True)
    ap.add_argument("--out", default="target/snapdiff")
    ap.add_argument("--tol", type=int, default=0, help="per-channel tolerance (0..255)")
    ap.add_argument("--mask", action="append", default=[], metavar="X,Y,W,H", help="rect excluded from diff")
    ap.add_argument("--crop", action="append", default=[], metavar="X,Y,W,H,NAME")
    ap.add_argument("--zoom", type=int, default=2, help="nearest-neighbor zoom for crop images")
    ap.add_argument("--no-heatmap", action="store_true")
    args = ap.parse_args(argv)

    try:
        masks = parse_rects(args.mask)
        crops = parse_crops(args.crop)
    except ValueError as exc:
        print(f"snapdiff: {exc}", file=sys.stderr)
        return 2

    try:
        ours_img = Image.open(args.ours).convert("RGB")
        ref_img = Image.open(args.ref).convert("RGB")
    except Exception as exc:
        print(f"snapdiff: cannot open images: {exc}", file=sys.stderr)
        return 2

    if ours_img.size != ref_img.size:
        print(f"snapdiff: size mismatch ours={ours_img.size} ref={ref_img.size}", file=sys.stderr)
        return 2

    os.makedirs(args.out, exist_ok=True)
    w, h = ours_img.size
    ours = np.asarray(ours_img, dtype=np.int16)
    ref = np.asarray(ref_img, dtype=np.int16)
    delta = np.abs(ours - ref)
    per_px = delta.max(axis=2)

    active = np.ones((h, w), dtype=bool)
    for (x, y, mw, mh) in masks:
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(w, x + mw), min(h, y + mh)
        if x1 > x0 and y1 > y0:
            active[y0:y1, x0:x1] = False

    over = (per_px > args.tol) & active
    n_diff = int(over.sum())
    n_active = int(active.sum())
    max_delta = int(per_px[active].max()) if n_active else 0
    mean_delta = float(delta[active].mean()) if n_active else 0.0
    mean_abs_rgb = [float(delta[..., c][active].mean()) if n_active else 0.0 for c in range(3)]

    bbox = None
    if n_diff:
        ys, xs = np.nonzero(over)
        bbox = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)

    if not args.no_heatmap:
        amp = np.clip(per_px * 4, 0, 255).astype(np.uint8)
        heat = np.zeros((h, w, 3), dtype=np.uint8)
        heat[..., 0] = amp
        heat[..., 1] = np.clip(per_px, 0, 255).astype(np.uint8) // 3
        heat[..., 2] = np.where(over, 96, 0).astype(np.uint8)
        Image.fromarray(heat, "RGB").save(os.path.join(args.out, "diff_heatmap.png"))

    lines = [
        f"ours: {args.ours}",
        f"ref:  {args.ref}",
        f"size: {w}x{h}  tol: {args.tol}  masks: {len(masks)}",
        f"unmasked pixels: {n_active}",
        f"pixels over tol: {n_diff} ({100.0 * n_diff / max(1, n_active):.4f}%)",
        f"max abs delta: {max_delta}  mean abs delta: {mean_delta:.4f}",
        f"mean abs rgb: R={mean_abs_rgb[0]:.4f} G={mean_abs_rgb[1]:.4f} B={mean_abs_rgb[2]:.4f}",
        f"diff bbox (x0,y0,x1,y1): {bbox}",
    ]
    if masks:
        lines.append(f"masked rects: {masks}")

    def ref_crop_view(x: int, y: int, cw: int, ch: int, name: str) -> None:
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(w, x + cw), min(h, y + ch)
        if x1 <= x0 or y1 <= y0:
            return
        a = ours_img.crop((x0, y0, x1, y1))
        b = ref_img.crop((x0, y0, x1, y1))
        d = Image.fromarray(np.clip(per_px[y0:y1, x0:x1] * 4, 0, 255).astype(np.uint8), "L").convert("RGB")
        gap = 8
        z = max(1, args.zoom)
        panel = Image.new("RGB", ((a.width * 3 + gap * 2), a.height), (24, 24, 24))
        panel.paste(a, (0, 0))
        panel.paste(b, (a.width + gap, 0))
        panel.paste(d, (a.width * 2 + gap * 2, 0))
        if z != 1:
            panel = panel.resize((panel.width * z, panel.height * z), Image.Resampling.NEAREST)
        draw = ImageDraw.Draw(panel)
        for i, label in enumerate(("ours", "reference", "diff x4")):
            draw.text((i * (a.width + gap) * z + 4, 4), label, fill=(255, 80, 80))
        panel.save(os.path.join(args.out, f"crop_{name}.png"))
        lines.append(f"crop {name}: ({x0},{y0})-({x1},{y1}) -> crop_{name}.png")

    for (cx, cy, cw, ch, name) in crops:
        ref_crop_view(cx, cy, cw, ch, name)

    report = "\n".join(lines) + "\n"
    with open(os.path.join(args.out, "report.txt"), "w", encoding="utf-8") as fh:
        fh.write(report)
    print(report, end="")
    return 0 if n_diff == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
