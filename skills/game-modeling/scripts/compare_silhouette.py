# /// script
# dependencies = ["numpy", "pillow", "scipy"]
# ///
"""Measure two registered silhouettes without scaling or recentering either one.

uv run --no-project compare_silhouette.py target.png front.png --overlay delta.png --max-p95 3 --min-iou .94
Use single-channel masks (white object) or PNGs with transparent backgrounds.
Magenta marks missing material, cyan marks excess. Distances are in pixels.
"""
import argparse
import json

import numpy as np
from PIL import Image
from scipy import ndimage


def mask(path):
    with Image.open(path) as image:
        if image.mode in ("1", "L"):
            channel = image.convert("L")
        elif "A" in image.getbands():
            channel = image.getchannel("A")
        else:
            raise ValueError(f"{path}: need a grayscale mask or an alpha channel")
        shape = np.asarray(channel) > 127
    if not shape.any() or shape[[0, -1]].any() or shape[:, [0, -1]].any():
        raise ValueError(f"{path}: empty or touches frame edge, inspect mask and framing")
    return shape


def distance(source, target):
    y, x = np.nonzero(source)
    distances = ndimage.distance_transform_edt(~target)[y, x]
    i = distances.argmax()
    return dict(p95_px=float(np.percentile(distances, 95)), max_px=float(distances[i]),
                worst_xy=[int(x[i]), int(y[i])])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("reference")
    parser.add_argument("model")
    parser.add_argument("--overlay", help="fresh PNG path")
    parser.add_argument("--min-iou", type=float)
    parser.add_argument("--max-p95", type=float, help="limit for each direction, in pixels")
    args = parser.parse_args()
    if args.min_iou is not None and not 0 <= args.min_iou <= 1:
        parser.error("expected --min-iou in [0, 1]")
    if args.max_p95 is not None and not 0 <= args.max_p95 < float('inf'):
        parser.error("expected a finite non-negative --max-p95")
    try:
        ref, model = mask(args.reference), mask(args.model)
        if ref.shape != model.shape:
            raise ValueError(f"mask dimensions differ {ref.shape} vs {model.shape}")
        if args.overlay:
            rgb = np.zeros((*ref.shape, 3), dtype=np.uint8)
            rgb[ref & model] = (150, 150, 150)
            rgb[ref & ~model] = (240, 30, 180)
            rgb[model & ~ref] = (18, 210, 240)
            with open(args.overlay, "xb") as output:
                Image.fromarray(rgb).save(output, "PNG")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    a, b = (s ^ ndimage.binary_erosion(s) for s in (ref, model))
    iou = float((ref & model).sum() / (ref | model).sum())
    forward, reverse = distance(a, b), distance(b, a)
    report = dict(iou=iou, reference_to_model=forward, model_to_reference=reverse)
    if args.max_p95 is not None or args.min_iou is not None:
        report["pass"] = (
            (args.min_iou is None or iou >= args.min_iou)
            and (args.max_p95 is None or max(forward["p95_px"], reverse["p95_px"]) <= args.max_p95)
        )
    print(json.dumps(report, indent=2))
    return 1 if report.get("pass") is False else 0


if __name__ == "__main__":
    raise SystemExit(main())
