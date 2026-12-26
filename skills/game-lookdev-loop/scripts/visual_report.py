#!/usr/bin/env python3
"""Visual regression diagnostics, squint strips, and interactive comparison report for game-lookdev-loop.

Standard library only for 8-bit RGB/RGBA PNG tonal profiling, RGBA pixel diffing,
160 px grayscale squint strip generation, and HTML report output. Pillow (optional) enables
grayscale, indexed and interlaced PNG or JPEG/WebP loading. Tone percentiles use
encoded RGB luma on a 0-255 scale without alpha compositing or ICC conversion.
Metrics are regression signals only and never substitute for visual inspection.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import re
import shutil
import struct
import sys
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

try:
    from PIL import Image, ImageOps  # type: ignore
except ImportError:
    Image = None
    ImageOps = None

LW = (0.2126, 0.7152, 0.0722)
DIFF_THRESHOLD = 24
EMBED_LIMIT = 12 * 1024 * 1024
SQUINT_WIDTH = 160


def slug(text: str) -> str:
    value = re.sub(r"[\W_]+", "-", text.lower()).strip("-")
    if not value:
        raise ValueError(f"Pair name {text!r} has no letters or digits")
    return value


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _load_png_stdlib(path: Path) -> Tuple[int, int, bytes]:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path}: not a PNG (install Pillow for JPEG/WebP)")
    pos = 8
    width = height = bit_depth = color_type = interlace = 0
    idat = bytearray()
    transparency = None
    while pos < len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        ctype = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _, _, interlace = struct.unpack(">IIBBBBB", chunk)
        elif ctype == b"tRNS" and color_type == 2:
            transparency = bytes(struct.unpack(">HHH", chunk))
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    if bit_depth != 8 or color_type not in (2, 6) or interlace != 0:
        raise ValueError(f"{path}: the standard library reader needs non-interlaced 8-bit RGB/RGBA PNG "
                         f"(depth={bit_depth}, type={color_type}, interlace={interlace}). "
                         "Use --with pillow before python for grayscale, indexed or interlaced PNG")
    bpp = 3 if color_type == 2 else 4
    stride = width * bpp
    raw = zlib.decompress(bytes(idat))
    if not width or not height or len(raw) != (stride + 1) * height:
        raise ValueError(f"{path}: invalid PNG dimensions or data length")
    prev = bytearray(stride)
    rgba = bytearray(width * height * 4)
    in_pos = out_pos = 0
    for _ in range(height):
        filt = raw[in_pos]
        in_pos += 1
        row = bytearray(raw[in_pos : in_pos + stride])
        in_pos += stride
        if filt == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif filt == 2:
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif filt == 3:
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif filt == 4:
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                up = prev[i]
                ul = prev[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + _paeth(left, up, ul)) & 0xFF
        elif filt != 0:
            raise ValueError(f"{path}: unknown PNG filter {filt}")
        if bpp == 4:
            rgba[out_pos : out_pos + stride] = row
        else:
            for channel in range(3):
                rgba[out_pos + channel : out_pos + 4 * width : 4] = row[channel::3]
            rgba[out_pos + 3 : out_pos + 4 * width : 4] = b"\xff" * width
            if transparency is not None:
                for x in range(width):
                    if row[3 * x : 3 * x + 3] == transparency:
                        rgba[out_pos + 4 * x + 3] = 0
        out_pos += 4 * width
        prev = row
    return width, height, bytes(rgba)


def _write_rgb_png_stdlib(path: Path, width: int, height: int, rgb: bytes) -> None:
    def chunk(ctype: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", zlib.crc32(ctype + payload) & 0xFFFFFFFF)

    stride = width * 3
    rows = bytearray()
    for y in range(height):
        rows.append(0)
        rows.extend(rgb[y * stride : (y + 1) * stride])
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(rows), 6))
        + chunk(b"IEND", b"")
    )
    path.write_bytes(png)


def load_rgba(path: Path) -> Tuple[int, int, bytes]:
    if path.suffix.lower() == ".png":
        with path.open("rb") as f:
            header = f.read(25)
            if len(header) != 25 or header[12:16] != b"IHDR":
                raise ValueError(f"{path}: invalid PNG header")
            if header[24] > 8:
                raise ValueError(f"{path}: use an 8-bit display export to avoid losing channel precision")
            f.seek(-12, 2)
            if f.read() != b"\x00\x00\x00\x00IEND\xaeB\x60\x82":
                raise ValueError(f"{path}: incomplete PNG")
    elif path.suffix.lower() not in (".jpg", ".jpeg", ".webp"):
        raise ValueError(f"{path}: use PNG, JPEG or WebP")
    if Image is not None:
        with Image.open(path) as img:
            im = ImageOps.exif_transpose(img).convert("RGBA")
            return im.width, im.height, im.tobytes()
    return _load_png_stdlib(path)


def _percentile(hist: Sequence[int], total: int, q: float) -> int:
    rank = q * total
    acc = 0
    for idx, count in enumerate(hist):
        acc += count
        if acc >= rank:
            return idx
    return 255


def analyze_frame(w: int, h: int, rgba: bytes) -> Tuple[Dict[str, Any], bytearray]:
    total = w * h
    hist = [0] * 256
    gray = bytearray(total)
    crush_2 = clip_98 = 0
    for i in range(total):
        o = i * 4
        r, g, b = rgba[o], rgba[o + 1], rgba[o + 2]
        lum = round(LW[0] * r + LW[1] * g + LW[2] * b)
        gray[i] = lum
        hist[lum] += 1
        if lum <= 5:
            crush_2 += 1
        if max(r, g, b) >= 250:
            clip_98 += 1
    p05 = _percentile(hist, total, 0.05)
    p95 = _percentile(hist, total, 0.95)
    return {
        "width": w,
        "height": h,
        "p01": _percentile(hist, total, 0.01),
        "p05": p05,
        "p50": _percentile(hist, total, 0.50),
        "p95": p95,
        "p99": _percentile(hist, total, 0.99),
        "contrastRatio": round(p95 / max(p05, 1), 2),
        "blackCrushPct": round(100.0 * crush_2 / total, 2),
        "highlightClipPct": round(100.0 * clip_98 / total, 2),
        "flatFrame": rgba.count(rgba[:4]) == total or not any(rgba[3::4]),
    }, gray


def write_diff(w: int, h: int, before: bytes, after: bytes, threshold: int, path: Path) -> int:
    changed = 0
    overlay = bytearray(w * h * 3)
    for i in range(w * h):
        o = i * 4
        d = i * 3
        if max(
            abs(before[o] - after[o]),
            abs(before[o + 1] - after[o + 1]),
            abs(before[o + 2] - after[o + 2]),
            abs(before[o + 3] - after[o + 3]),
        ) >= threshold:
            changed += 1
            overlay[d] = 255
            overlay[d + 1] = overlay[d + 2] = 48
        else:
            overlay[d] = after[o] * 35 // 100
            overlay[d + 1] = after[o + 1] * 35 // 100
            overlay[d + 2] = after[o + 2] * 35 // 100
    _write_rgb_png_stdlib(path, w, h, bytes(overlay))
    return changed


def write_squint_strip(images: Sequence[Tuple[int, int, bytearray]], out_path: Path) -> None:
    """Average pixel blocks so thin repeating details survive the downsample."""
    gap = 6
    thumbs = []
    for w, h, gray in images:
        tw = min(SQUINT_WIDTH, w)
        th = max(1, round(h * tw / w))
        buf = bytearray(tw * th * 3)
        for ty in range(th):
            y0, y1 = ty * h // th, (ty + 1) * h // th
            for tx in range(tw):
                x0, x1 = tx * w // tw, (tx + 1) * w // tw
                value = sum(sum(gray[y * w + x0 : y * w + x1]) for y in range(y0, y1))
                level = round(value / ((x1 - x0) * (y1 - y0)))
                to = (ty * tw + tx) * 3
                buf[to] = buf[to + 1] = buf[to + 2] = level
        thumbs.append((tw, th, buf))

    max_h = max(th for _, th, _ in thumbs)
    total_w = sum(tw for tw, _, _ in thumbs) + gap * (len(thumbs) - 1)
    canvas = bytearray([24]) * (total_w * max_h * 3)
    x_off = 0
    for tw, th, buf in thumbs:
        y_off = (max_h - th) // 2
        for ty in range(th):
            dst = ((y_off + ty) * total_w + x_off) * 3
            src = ty * tw * 3
            canvas[dst : dst + tw * 3] = buf[src : src + tw * 3]
        x_off += tw + gap
    _write_rgb_png_stdlib(out_path, total_w, max_h, bytes(canvas))


def img_src(path: Path, embed: bool) -> str:
    if not embed:
        return html.escape(f"{path.parent.name}/{path.name}")
    ext = path.suffix.lower()
    mime = "image/png" if ext == ".png" else ("image/webp" if ext == ".webp" else "image/jpeg")
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def parse_pair_arg(raw: str) -> Dict[str, Any]:
    parts = [p.strip() for p in raw.split("|", 5)]
    if len(parts) < 3 or not all(parts[:3]):
        raise ValueError(f"--pair needs at least NAME|BEFORE|AFTER, got {raw!r}")
    return {
        "name": parts[0],
        "before": Path(parts[1]),
        "after": Path(parts[2]),
        "target": Path(parts[3]) if len(parts) > 3 and parts[3] else None,
        "ref": Path(parts[4]) if len(parts) > 4 and parts[4] else None,
        "note": parts[5] if len(parts) > 5 else "",
    }


def change_label(pair: Dict[str, Any]) -> str:
    if "diffSkipped" in pair:
        return "No diff"
    if pair["pixelsIdentical"]:
        return "0% · identical pixels"
    if not pair["changedPixels"]:
        return "0% at threshold · pixels differ"
    return f"{pair['changedPercent']:.4g}% · {pair['changedPixels']} changed pixels"


def render_html(
    title: str,
    base: str,
    after_label: str,
    pairs: List[Dict[str, Any]],
    report: Path,
    embed: bool,
    threshold: int,
) -> bool:
    sections = []
    for p in pairs:
        src = {k: img_src(report.parent / p[k], embed) for k in ("before", "after", "diff", "target", "ref", "squint") if k in p}
        labels = {"before": f"Before ({base})", "after": f"After ({after_label})", "target": "1:1 Target", "ref": "Reference"}
        frames = []
        stats = []
        name = html.escape(p["name"])
        for key, label in labels.items():
            if key not in src:
                continue
            m = p[key + "Stats"]
            frames.append(
                f'<figure><figcaption>{html.escape(label)}</figcaption>'
                f'<img src="{src[key]}" alt="{name} · {key}" width="{m["width"]}" height="{m["height"]}"></figure>'
            )
            stats.append(f"{key.title()} p01/p05/p50/p95={m['p01']}/{m['p05']}/{m['p50']}/{m['p95']} (clip {m['highlightClipPct']}%)")

        panels = {"side": ("Side by side", "".join(frames[:2]))}
        if "diff" in src:
            panels["slide"] = ("Slider", f"""
      <img src="{src['before']}" alt="Before">
      <div class="top"><img src="{src['after']}" alt="After"></div>
      <input type="range" min="0" max="100" value="50" aria-label="Compare before and after · {name}">
      <span class="lb">Before</span><span class="la">After</span>""")
            panels["diff"] = ("Diff", f'<img src="{src["diff"]}" alt="Pixels at or above the threshold in red">')
        if len(frames) > 2:
            panels["quad"] = ("All refs", "".join(frames))
        buttons = "".join(
            f'<button data-view="{key}" aria-pressed="{str(key == "side").lower()}">{label}</button>'
            for key, (label, _) in panels.items()
        )
        views = "".join(f'<div class="v-{key}">{panel}</div>' for key, (_, panel) in panels.items())
        badge_state = "warn" if p["issues"] else ("ok" if p["pixelsIdentical"] else "changed")
        sections.append(f"""
<section class="pair">
  <header>
    <h2>{name}</h2>
    <span class="chg" data-state="{badge_state}">{change_label(p)}</span>
  </header>
  {f'<p><strong>Failed</strong> · {html.escape(", ".join(p["issues"]))}</p>' if p["issues"] else ""}
  {f'<p class="note">{html.escape(p["note"])}</p>' if p.get("note") else ""}
  <p class="stats">{"<br>".join(stats)}</p>
  <div class="tabs" role="group" aria-label="Views · {name}">{buttons}</div>
  <div class="view" data-view="side">{views}</div>
  <div class="squint"><span>160px squint strip</span>
    <img src="{src["squint"]}" alt="Grayscale strip · {", ".join(k for k in labels if k in src)}">
  </div>
</section>""")
    content = {
        "TITLE": html.escape(title), "BASE": html.escape(base), "AFTER": html.escape(after_label),
        "WHEN": datetime.now().strftime("%Y-%m-%d %H:%M"), "COUNT": str(len(pairs)),
        "THRESHOLD": str(threshold), "PAIRS": "".join(sections),
    }
    page = re.sub(r"\{\{([A-Z]+)\}\}", lambda m: content[m[1]], TEMPLATE)
    encoded = page.encode("utf-8")
    if embed and len(encoded) > EMBED_LIMIT:
        return render_html(title, base, after_label, pairs, report, False, threshold)
    report.write_bytes(encoded)
    return embed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--title", required=True)
    ap.add_argument("--base", default="baseline")
    ap.add_argument("--after", default="after")
    ap.add_argument("--pair", action="append", required=True, metavar="NAME|BEFORE|AFTER|[TARGET]|[REF]|[NOTE]")
    ap.add_argument("--threshold", type=int, help="Minimum RGBA channel delta counted in the diff (1-255, default 24)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--expect-change", action="store_true", help="Require a change at the threshold and non-uniform captures")
    mode.add_argument("--expect-identical", action="store_true", help="Require non-blank captures and exact RGBA equality (threshold fixed at 1)")
    args = ap.parse_args()
    if args.expect_identical and args.threshold is not None:
        ap.error("--expect-identical uses exact pixels and cannot be combined with --threshold")
    if args.threshold is None:
        args.threshold = 1 if args.expect_identical else DIFF_THRESHOLD
    if not 1 <= args.threshold <= 255:
        ap.error("--threshold must be in 1..255")
    try:
        return build_report(args)
    except (OSError, ValueError, struct.error, zlib.error) as exc:
        ap.error(str(exc))


def build_report(args: argparse.Namespace) -> int:
    out = args.out.resolve()
    items = [parse_pair_arg(raw) for raw in args.pair]
    inputs = {path.resolve() for item in items for path in item.values() if isinstance(path, Path)}

    def output_path(dst: Path) -> Path:
        if dst.is_symlink() or (dst.exists() and any(dst.samefile(src) for src in inputs)):
            raise ValueError(f"output would overwrite an input or symlink: {dst}. Use a fresh --out folder")
        return dst

    for sub in ("before", "after", "diff", "squint", "refs"):
        if (out / sub).is_symlink():
            raise ValueError(f"output folder is a symlink: {out / sub}")
        (out / sub).mkdir(parents=True, exist_ok=True)

    pairs: List[Dict[str, Any]] = []
    seen = set()
    failures: List[str] = []
    for item in items:
        name = item["name"]
        pid = slug(name)
        if pid in seen:
            raise ValueError(f"duplicate pair name: {name}")
        seen.add(pid)
        entry = {"id": pid, "name": name, "note": item["note"]}
        frames = {}
        squint_inputs = []
        for key in ("before", "after", "target", "ref"):
            src = item[key]
            if src is None:
                continue
            w, h, rgba = load_rgba(src)
            if key == "target" and (w, h) != frames["before"][:2]:
                raise ValueError(f"{name}: target dimensions must match baseline (use REF for unaligned material)")
            if key in ("before", "after"):
                frames[key] = (w, h, rgba)
                dst = out / key / (pid + src.suffix.lower())
            else:
                dst = out / "refs" / f"{pid}-{key}{src.suffix.lower()}"
            if src.resolve() != dst:
                shutil.copyfile(src, output_path(dst))
            entry[key] = str(dst.relative_to(out))
            entry[key + "SHA256"] = sha256(dst)
            entry[key + "Stats"], gray = analyze_frame(w, h, rgba)
            squint_inputs.append((w, h, gray))

        squint_dst = output_path(out / "squint" / f"{pid}.png")
        write_squint_strip(squint_inputs, squint_dst)
        entry["squint"] = str(squint_dst.relative_to(out))

        bw, bh, before = frames["before"]
        aw, ah, after = frames["after"]
        entry["identical"] = entry["beforeSHA256"] == entry["afterSHA256"]
        entry["pixelsIdentical"] = frames["before"] == frames["after"]
        issues = []
        if (bw, bh) != (aw, ah):
            entry["changedPixels"] = entry["changedPercent"] = None
            entry["diffSkipped"] = f"sizes differ ({bw}x{bh} vs {aw}x{ah})"
            issues.append(entry["diffSkipped"])
        else:
            d_dst = output_path(out / "diff" / f"{pid}.png")
            count = write_diff(bw, bh, before, after, args.threshold, d_dst)
            entry["diff"] = str(d_dst.relative_to(out))
            entry["changedPixels"] = count
            entry["changedPercent"] = 100 * count / (bw * bh)
            if args.expect_change or args.expect_identical:
                for key in ("before", "after", "target"):
                    if key in entry and entry[key + "Stats"]["flatFrame"]:
                        issues.append(f"{key} frame is uniform or fully transparent")
            if args.expect_change and count == 0:
                issues.append(f"no pixels reached threshold {args.threshold}")
            if args.expect_identical and not entry["pixelsIdentical"]:
                issues.append(f"{count} pixels differ")
        failures.extend(f"{name}: {issue}" for issue in issues)
        entry["issues"] = issues
        pairs.append(entry)
        print(f"{name}: {change_label(entry)} | squint: {squint_dst}")

    # Count Base64 repeats in the side-by-side, slider and optional reference views.
    payload = 0
    for pair in pairs:
        views = 1 + ("diff" in pair) + ("target" in pair or "ref" in pair)
        for key in ("before", "after", "diff", "squint", "target", "ref"):
            if key in pair:
                copies = views if key in ("before", "after") else 1
                size = (out / pair[key]).stat().st_size
                payload += copies * 4 * ((size + 2) // 3)
    embed = render_html(args.title, args.base, args.after, pairs, output_path(out / "report.html"),
                        payload <= EMBED_LIMIT, args.threshold)
    manifest = {
        "title": args.title,
        "base": args.base,
        "after": args.after,
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "diffThreshold": args.threshold,
        "embedded": embed,
        "failures": failures,
        "pairs": pairs,
    }
    output_path(out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Report: {out / 'report.html'}")
    if failures:
        for msg in failures:
            print(f"FAIL: {msg}", file=sys.stderr)
        return 1
    return 0


TEMPLATE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lookdev Report · {{TITLE}}</title>
<style>
:root{--bg:#F6F5F2;--panel:#FFF;--ink:#16161A;--muted:#5E5E66;--line:rgba(22,22,26,.12);--accent:#AF2815;--warn:#814600;--ok:#065D32;
--sans:ui-sans-serif,-apple-system,system-ui,sans-serif;--mono:ui-monospace,Menlo,monospace}
@media (prefers-color-scheme:dark){:root{--bg:#0E0E10;--panel:#17171A;--ink:#F2F2F0;--muted:#A0A0A8;--line:rgba(242,242,240,.12);--accent:#FF5A3C;--warn:#F0A830;--ok:#2BC77A}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 var(--sans)}
main{max-width:1440px;margin:0 auto;padding:28px 16px 64px;overflow-wrap:anywhere}
.mast{display:grid;gap:6px;border-bottom:2px solid var(--ink);padding-bottom:16px;margin-bottom:28px}
.kicker{font:600 12px var(--mono);letter-spacing:.12em;text-transform:uppercase;color:var(--accent)}
h1{font:600 clamp(24px,2.5vw,40px)/1.1 var(--sans);margin:0}.meta,.stats{font:12px var(--mono);color:var(--muted);margin:4px 0}
.pair{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:18px;margin-bottom:24px}
.pair header{display:flex;justify-content:space-between;align-items:baseline;gap:12px;flex-wrap:wrap}
h2{margin:0;font:600 18px var(--sans)}.note{margin:4px 0 8px;color:var(--muted)}
.chg{font:600 12px var(--mono);padding:3px 9px;border-radius:99px;background:color-mix(in srgb,var(--accent) 14%,transparent);color:var(--accent)}
.chg[data-state="warn"]{background:color-mix(in srgb,var(--warn) 16%,transparent);color:var(--warn)}
.chg[data-state="ok"]{background:color-mix(in srgb,var(--ok) 14%,transparent);color:var(--ok)}
.tabs{display:flex;gap:6px;margin:10px 0 12px;flex-wrap:wrap}
.tabs button{font:500 13px var(--sans);color:var(--muted);background:none;border:1px solid transparent;border-radius:8px;padding:5px 10px;cursor:pointer}
.tabs button[aria-pressed="true"]{color:var(--ink);border-color:var(--line);background:var(--bg);font-weight:700}
.view>*{display:none}.view[data-view="side"] .v-side,.view[data-view="slide"] .v-slide,.view[data-view="diff"] .v-diff,.view[data-view="quad"] .v-quad{display:grid}
.v-side,.v-quad{grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:0}
figure{margin:0}figcaption{font:500 12px var(--mono);color:var(--muted);margin-bottom:4px}
img{max-width:100%;height:auto;display:block;border-radius:8px;border:1px solid var(--line)}
.v-slide{position:relative;max-width:1100px;--split:50%}
.v-slide>img{width:100%;clip-path:inset(0 calc(100% - var(--split)) 0 0)}
.v-slide .top{position:absolute;inset:0;clip-path:inset(0 0 0 var(--split))}.v-slide .top img{width:100%}
.v-slide:after{content:"";position:absolute;inset:0 auto 0 var(--split);border-left:2px solid white;box-shadow:0 0 3px black;pointer-events:none}
.v-slide:focus-within{outline:3px solid var(--accent);outline-offset:3px}
.v-slide input{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:ew-resize;margin:0}
.v-slide .lb,.v-slide .la{position:absolute;top:10px;font:600 11px var(--mono);background:var(--ink);color:var(--bg);padding:2px 7px;border-radius:5px;pointer-events:none}
.v-slide .lb{left:10px}.v-slide .la{right:10px}
.squint{display:flex;align-items:center;gap:12px;margin-top:14px;padding-top:12px;border-top:1px solid var(--line);flex-wrap:wrap}
.squint span{font:600 11px var(--mono);text-transform:uppercase;color:var(--muted)}
.squint img{min-width:0;border-radius:4px}
@media (max-width:760px){.v-side,.v-quad{grid-template-columns:1fr}}
</style></head><body><main>
<header class="mast"><span class="kicker">game-lookdev-loop</span><h1>{{TITLE}}</h1>
<span class="meta">before {{BASE}} | after {{AFTER}} | {{COUNT}} pair(s) | {{WHEN}}</span>
<span class="meta">Red pixels have a change of at least {{THRESHOLD}} on any RGBA channel (0–255).</span>
<span class="meta">Tone percentiles use encoded RGB luma (0–255) across the full frame, including transparent pixels.</span></header>
{{PAIRS}}
</main><script>
document.querySelectorAll('.pair').forEach(function(pair){
  var view=pair.querySelector('.view');
  pair.querySelectorAll('.tabs button').forEach(function(b){b.addEventListener('click',function(){
    pair.querySelectorAll('.tabs button').forEach(function(x){x.setAttribute('aria-pressed',String(x===b));});
    view.dataset.view=b.dataset.view;});});
  const range=pair.querySelector('input[type=range]');
  if(!range) return;
  function update(){
    range.parentElement.style.setProperty('--split',range.value+'%');
    range.setAttribute('aria-valuetext',range.value+'% before, '+(100-range.value)+'% after');
  }
  range.addEventListener('input',update);
  update();
});
</script></body></html>"""

if __name__ == "__main__":
    sys.exit(main())
