# /// script
# requires-python = ">=3.10"
# dependencies = ["Pillow>=10", "numpy>=1.23"]
# ///
"""Measure display colors and relative luminance in named image regions."""
import argparse
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms, ImageDraw, ImageOps


SRGB = np.arange(256, dtype=np.float32) / 255
LINEAR = np.where(SRGB <= 0.04045, SRGB / 12.92, ((SRGB + 0.055) / 1.055) ** 2.4)


def measure(patch):
    rgba = np.asarray(patch)
    rgb = rgba[rgba[:, :, 3] == 255, :3]
    if not len(rgb):
        raise ValueError("region has no opaque pixels")
    groups = Image.fromarray(rgb.reshape((-1, 1, 3))).quantize(colors=5)
    table = groups.getpalette()
    clusters = [
        {"hex": "#" + bytes(table[i*3:i*3+3]).hex(), "pixels": count}
        for count, i in sorted(groups.getcolors(), reverse=True)
    ]
    y = sum(weight * LINEAR[channel] for weight, channel in
            zip((0.2126, 0.7152, 0.0722), rgb.T))
    percentiles = (5, 50, 95)
    values = np.percentile(y, percentiles, method="inverted_cdf")
    levels = {f"p{k}": round(float(v), 4) for k, v in zip(percentiles, values)}
    peak = rgb.max(axis=1)
    saturation = (peak - rgb.min(axis=1)) / np.maximum(peak, 1)
    return {"opaque": len(rgb), "palette": clusters, "Y": levels,
            "median_hsv_s": round(float(np.median(saturation)), 4),
            "channel_255_fraction": round(float((peak == 255).mean()), 6)}


def check_png(path, info):
    # Pillow can downsample 16-bit RGB and discard cICP before exposing the image.
    with path.open("rb") as stream:
        header = stream.read(33)  # PNG signature and IHDR
        if len(header) != 33 or header[24] > 8:
            raise ValueError("export a tone-mapped 8-bit SDR PNG first")
        while len(header := stream.read(8)) == 8:
            size, kind = int.from_bytes(header[:4], "big"), header[4:]
            if kind in (b"IDAT", b"IEND"):
                break
            if kind == b"cICP":
                if size != 4 or stream.read(4) != bytes((1, 13, 0, 1)):
                    raise ValueError("unsupported PNG cICP color encoding: export as SDR sRGB first")
                return
            stream.seek(size + 4, io.SEEK_CUR)
    if info.get("icc_profile") or "srgb" in info:
        return
    primaries = (0.3127, 0.329, 0.64, 0.33, 0.30, 0.60, 0.15, 0.06)
    if info.get("gamma", 0.45455) != 0.45455 or info.get("chromaticity", primaries) != primaries:
        raise ValueError("PNG gamma or primaries differ from sRGB. Convert to sRGB first.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--region", action="append", metavar="NAME=X,Y,W,H")
    parser.add_argument("--overlay", type=Path, help="new local PNG showing numbered sample regions")
    args = parser.parse_args()
    try:
        with Image.open(args.image) as source:
            if source.format == "PNG":
                check_png(args.image, source.info)
            if source.mode not in ("RGB", "RGBA", "L", "LA", "P"):
                parser.error("supply an 8-bit SDR RGB, grayscale or indexed image")
            image = ImageOps.exif_transpose(source)
        rgba = image.convert("RGBA")
        profile = image.info.get("icc_profile")
        if profile:
            embedded = ImageCms.ImageCmsProfile(io.BytesIO(profile))
            family = embedded.profile.xcolor_space.strip()
            if family == "GRAY" and image.mode in ("L", "LA"):
                mode = "L"
            elif family == "RGB":
                mode = "RGB"
            else:
                parser.error(f"ICC space {family} does not match {image.mode}. Export as sRGB first.")
            corrected = ImageCms.profileToProfile(image.convert(mode), embedded,
                ImageCms.createProfile("sRGB"), outputMode="RGB")
            corrected.putalpha(rgba.getchannel("A"))
            rgba = corrected
        width, height = rgba.size
        results = {}
        for region in args.region or [f"frame=0,0,{width},{height}"]:
            name, _, rect = region.partition("=")
            x, y, w, h = map(int, rect.split(","))
            if not name.strip() or name in results:
                parser.error("region names must be unique and nonempty")
            if min(x, y) < 0 or min(w, h) <= 0 or x+w > width or y+h > height:
                parser.error(f"invalid region {region} for {width}x{height}")
            results[name] = {"xywh": [x, y, w, h], **measure(rgba.crop((x, y, x+w, y+h)))}
        if args.overlay:
            draw = ImageDraw.Draw(rgba)
            for n, result in enumerate(results.values(), 1):
                x, y, w, h = result["xywh"]
                draw.rectangle((x, y, x+w-1, y+h-1), outline="#ffdc26", width=2)
                draw.text((x+3, y+3), str(n), fill="white", stroke_width=2, stroke_fill="black")
            with args.overlay.open("xb") as dest:
                rgba.save(dest, format="PNG")
        print(json.dumps({"image": args.image.name, "size": rgba.size,
                          "sRGB": "converted" if profile else "assumed",
                          "regions": results}, ensure_ascii=False, indent=2))
    except (ValueError, OSError, ImageCms.PyCMSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
