#!/usr/bin/env python3
"""Normalize and validate four orthographic character turnaround views (front, back, left, right).

Uses transparent margins or flood-fills a border-connected white background,
checks for blank views, edge-cropped extremities, and front/back or left/right
aspect mismatches, rescales all views uniformly to matched crown height and
foot baseline, and writes a horizontal landmark guide-line check strip.

Usage:
    uv run --no-project --with pillow python align_turnaround.py \
      --front f.png --back b.png --left l.png --right r.png \
      --out-dir out/ --prefix hero --size 1024 [--json report.json]

Exit codes: 0 all checks pass, 1 validation failed, 2 unreadable input/missing Pillow.
"""
from __future__ import annotations

import argparse
from collections import deque
import json
from pathlib import Path
import sys

try:
    from PIL import Image, ImageDraw
except ImportError:
    sys.exit("error: align_turnaround.py requires Pillow (run with `uv run --with pillow python ...`)")


VIEWS = ("left", "right", "front", "back")


def flood_clean_exterior_white(im: Image.Image, threshold: int) -> tuple[Image.Image, Image.Image]:
    """Flood-fill border-connected near-white pixels to exact (255, 255, 255)."""
    if "A" in im.getbands() or "transparency" in im.info:
        rgba = im.convert("RGBA")
        alpha = rgba.getchannel("A")
        if alpha.getbbox() != (0, 0, *im.size):
            return im.convert("RGB"), alpha
        im = Image.alpha_composite(Image.new("RGBA", im.size, "white"), rgba)
    rgb = im.convert("RGB")
    w, h = rgb.size
    px = rgb.load()
    visited = bytearray(w * h)
    q: deque[tuple[int, int]] = deque()

    def is_bg(x: int, y: int) -> bool:
        r, g, b = px[x, y]
        return (255 - r) <= threshold and (255 - g) <= threshold and (255 - b) <= threshold

    for x in range(w):
        for y in (0, h - 1):
            idx = y * w + x
            if not visited[idx] and is_bg(x, y):
                visited[idx] = 1
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            idx = y * w + x
            if not visited[idx] and is_bg(x, y):
                visited[idx] = 1
                q.append((x, y))

    while q:
        x, y = q.popleft()
        px[x, y] = (255, 255, 255)
        if x > 0:
            idx = y * w + (x - 1)
            if not visited[idx] and is_bg(x - 1, y):
                visited[idx] = 1
                q.append((x - 1, y))
        if x + 1 < w:
            idx = y * w + (x + 1)
            if not visited[idx] and is_bg(x + 1, y):
                visited[idx] = 1
                q.append((x + 1, y))
        if y > 0:
            idx = (y - 1) * w + x
            if not visited[idx] and is_bg(x, y - 1):
                visited[idx] = 1
                q.append((x, y - 1))
        if y + 1 < h:
            idx = (y + 1) * w + x
            if not visited[idx] and is_bg(x, y + 1):
                visited[idx] = 1
                q.append((x, y + 1))

    alpha = Image.new("L", (w, h), 255)
    apx = alpha.load()
    for y in range(h):
        row = y * w
        for x in range(w):
            if visited[row + x]:
                apx[x, y] = 0
    return rgb, alpha


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Align and validate 4 orthographic character turnaround views."
    )
    parser.add_argument("--front", required=True, type=Path, help="Raw front view image")
    parser.add_argument("--back", required=True, type=Path, help="Raw back view image")
    parser.add_argument("--left", required=True, type=Path, help="Raw left profile image")
    parser.add_argument("--right", required=True, type=Path, help="Raw right profile image")
    parser.add_argument("--out-dir", required=True, type=Path, help="Directory for aligned output PNGs")
    parser.add_argument("--prefix", default="character", help="Filename prefix (default: character)")
    parser.add_argument("--size", type=int, default=1024, help="Output square size in pixels (default: 1024)")
    parser.add_argument("--pad-x", type=float, default=0.04, help="Min left/right margin fraction (default: 0.04)")
    parser.add_argument("--pad-y", type=float, default=0.06, help="Min top/bottom margin fraction (default: 0.06)")
    parser.add_argument("--bg-threshold", type=int, default=12, help="Max RGB delta from 255 treated as background")
    parser.add_argument("--max-pair-aspect-diff", type=float, default=0.25, help="Max relative aspect diff for front/back and left/right pairs (default: 0.25)")
    parser.add_argument("--allow-edge-touch", action="store_true", help="Do not fail if raw subject touches image border")
    parser.add_argument("--transparent", action="store_true", help="Export RGBA PNGs with exterior white removed")
    parser.add_argument("--check-strip", type=Path, default=None, help="Custom path for 4-panel alignment check strip")
    parser.add_argument("--json", type=Path, default=None, help="Optional JSON report path")
    args = parser.parse_args()
    if not args.prefix or Path(args.prefix).name != args.prefix:
        parser.error("prefix must be a filename, not a path")
    if args.size < 8 or not (0 <= args.pad_x < 0.5 and 0 <= args.pad_y < 0.5):
        parser.error("require size >= 8 and padding fractions in [0, 0.5)")

    inputs = {"left": args.left, "right": args.right, "front": args.front, "back": args.back}
    for name, path in inputs.items():
        if not path.is_file():
            print(f"error: missing {name} image: {path}", file=sys.stderr)
            sys.exit(2)

    checks: list[dict[str, str]] = []

    def add(check: str, ok: bool, detail: str) -> None:
        checks.append({"check": check, "status": "PASS" if ok else "FAIL", "detail": detail})

    loaded = {}
    aspects: dict[str, float] = {}
    max_aspect = 0.0

    for name in VIEWS:
        with Image.open(inputs[name]) as raw:
            w, h = raw.size
            rgb, alpha = flood_clean_exterior_white(raw, args.bg_threshold)
        bbox = alpha.getbbox()
        if bbox is None:
            add(f"view:{name}:non_blank", False, "image is completely blank/white")
            continue
        x0, y0, x1, y1 = bbox
        bw, bh = x1 - x0, y1 - y0
        area_frac = (bw * bh) / max(1, w * h)
        add(f"view:{name}:non_blank", area_frac >= 0.01, f"foreground bbox {bw}x{bh} ({area_frac*100:.1f}% of frame)")

        touches_edge = (x0 <= 1) or (y0 <= 1) or (x1 >= w - 1) or (y1 >= h - 1)
        if not args.allow_edge_touch:
            add(
                f"view:{name}:uncropped",
                not touches_edge,
                "clean margin around subject" if not touches_edge else f"subject touches image border (bbox={bbox}, size={w}x{h})",
            )

        aspect = bw / max(1, bh)
        aspects[name] = aspect
        max_aspect = max(max_aspect, aspect)
        loaded[name] = (rgb, alpha, bbox)

    # Check mirror pair aspect consistency (front vs back, left vs right)
    for a, b in (("front", "back"), ("left", "right")):
        if a in aspects and b in aspects:
            diff = abs(aspects[a] - aspects[b]) / max(aspects[a], aspects[b], 1e-6)
            add(
                f"pair:{a}_{b}:aspect_match",
                diff <= args.max_pair_aspect_diff,
                f"{a}={aspects[a]:.3f} vs {b}={aspects[b]:.3f} (rel diff {diff*100:.1f}%, max {args.max_pair_aspect_diff*100:.0f}%)",
            )

    report: dict[str, object] = {
        "size": args.size,
        "checks": checks,
        "views": {},
    }

    outputs = {}
    if len(loaded) == 4:
        args.out_dir.mkdir(parents=True, exist_ok=True)
        size = args.size
        max_w = size * (1.0 - 2.0 * args.pad_x)
        max_h = size * (1.0 - 2.0 * args.pad_y)
        target_h = max(1, int(round(min(max_h, max_w / max(max_aspect, 1e-6)))))
        target_top = (size - target_h) // 2
        target_bot = target_top + target_h
        report["target_top"] = target_top
        report["target_bottom"] = target_bot
        report["target_height"] = target_h

        views_report = {}
        for name in VIEWS:
            rgb, alpha, (x0, y0, x1, y1) = loaded[name]
            cur_w, cur_h = x1 - x0, y1 - y0
            scale = target_h / max(1, cur_h)
            new_w = min(size, max(1, int(round(cur_w * scale))))
            paste_x = (size - new_w) // 2

            lanczos = getattr(Image, "Resampling", Image).LANCZOS
            rgb.putalpha(alpha)
            rgba = rgb.crop((x0, y0, x1, y1)).resize((new_w, target_h), lanczos)
            out_path = args.out_dir / f"{args.prefix}_{name}.png"

            preview = Image.new("RGB", (size, size), "white")
            preview.paste(rgba, (paste_x, target_top), rgba)
            if preview.convert("L").getextrema()[0] == 255:
                if not args.transparent:
                    add(f"view:{name}:visible", False, "white on white: rerun with --transparent")
                    continue
                preview = Image.new("RGB", (size, size), "#808080")
                preview.paste(rgba, (paste_x, target_top), rgba)
            outputs[name] = preview
            if args.transparent:
                canvas = Image.new("RGBA", (size, size), (255, 255, 255, 0))
                canvas.paste(rgba, (paste_x, target_top))
                canvas.save(out_path, "PNG")
            else:
                preview.save(out_path, "PNG")

            views_report[name] = {
                "path": str(out_path),
                "source_bbox": [x0, y0, x1, y1],
                "final_bbox": [paste_x, target_top, paste_x + new_w, target_bot],
                "scale": round(scale, 4),
            }

        report["views"] = views_report

    if len(outputs) == 4:
        strip = Image.new("RGB", (size * 4, size), (255, 255, 255))
        for i, name in enumerate(VIEWS):
            strip.paste(outputs[name], (i * size, 0))

        draw = ImageDraw.Draw(strip)
        # Humanoid landmark guides: crown (0%), eye (8%), shoulder (19%), hip (50%), knee (74%), feet (100%)
        for frac in (0.0, 0.08, 0.19, 0.50, 0.74, 1.0):
            y = int(round(target_top + frac * target_h))
            draw.line([(0, y), (size * 4, y)], fill=(195, 205, 255), width=2)
        for i in range(1, 4):
            draw.line([(i * size, 0), (i * size, size)], fill=(230, 230, 230), width=2)

        check_path = args.check_strip or (args.out_dir / f"{args.prefix}_align_check.png")
        check_path.parent.mkdir(parents=True, exist_ok=True)
        lanczos = getattr(Image, "Resampling", Image).LANCZOS
        strip.resize((1600, 400), lanczos).save(check_path, "PNG")
        report["check_strip"] = str(check_path)

    passed = all(c["status"] == "PASS" for c in checks) and len(loaded) == 4
    report["passed"] = passed
    for c in checks:
        print(f"[{c['status']}] {c['check']}: {c['detail']}")
    if "check_strip" in report:
        print(f"[INFO] check strip: {report['check_strip']}")

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2), encoding="utf-8")

    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
