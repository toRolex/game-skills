#!/usr/bin/env python3
"""Track named landmarks through one fixed-camera shot or a rectified stereo pair."""

import argparse
import json
import math
from pathlib import Path

import cv2
import numpy as np


def numbers(values, shape, label):
    array = np.asarray(values)
    if array.shape != shape or array.dtype.kind not in "iuf" or not np.isfinite(array).all():
        raise ValueError(f"{label} requires finite numbers with shape {shape}")
    return array.astype(float)


def advance(previous, image, points, names, view, frame):
    # A small round trip can still land on a vanished feature. Check patch error too.
    params = dict(winSize=(21, 21), maxLevel=3)
    result, found, error = cv2.calcOpticalFlowPyrLK(previous, image, points, None, **params)
    back, returned, _ = cv2.calcOpticalFlowPyrLK(image, previous, result, None, **params)
    good = (found & returned).ravel().astype(bool)
    good &= (error.ravel() <= 25) & (np.linalg.norm(back - points, axis=1) <= 1.5)
    good &= ((result >= 0) & (result < image.shape[::-1])).all(axis=1)
    if not good.all():
        label = names[np.flatnonzero(~good)[0]]
        raise ValueError(f"{view} lost {label} at frame {frame}. "
                         "Select a clear range with --start/--end and reseed at --start.")
    return result


def track(path, seeds, names, view, args):
    if not path.is_file():
        raise ValueError(f"missing {view} video {path}")
    if not isinstance(seeds, dict) or seeds.keys() != set(names):
        raise ValueError(f"{view} view needs the same landmark names")
    points = numbers([seeds[n] for n in names], (len(names), 2), view).astype(np.float32)
    video = cv2.VideoCapture(str(path))
    frames = []
    try:
        fps = video.get(cv2.CAP_PROP_FPS)
        if not video.isOpened() or not math.isfinite(fps) or fps <= 0:
            raise ValueError(f"cannot read {view} video at a valid frame rate")
        decoded = 0
        while args.end is None or decoded < args.end:
            ok, pixels = video.read()
            if not ok:
                break
            decoded += 1
            timestamp = video.get(cv2.CAP_PROP_POS_MSEC)
            if decoded == 1:
                origin = timestamp
            # Check the prefix too. Source frame offsets only preserve timing on a CFR timeline.
            expected_ms = origin + (decoded - 1) * 1000 / fps
            if (not math.isfinite(timestamp) or (decoded > 1 and timestamp <= previous_ms)
                    or abs(timestamp - expected_ms) > 1.0001):
                raise ValueError(f"{view} variable or missing timestamps at frame {decoded}. "
                                 "Convert to constant frame rate (CFR) before tracking.")
            previous_ms = timestamp
            if decoded < args.start:
                continue
            image = cv2.cvtColor(pixels, cv2.COLOR_BGR2GRAY)
            if not frames:
                size = image.shape[::-1]
                if not ((points >= 0) & (points < size)).all():
                    raise ValueError(f"{view} initial point outside {size}")
            elif image.shape != previous.shape:
                raise ValueError(f"{view} resolution changed during the shot")
            else:
                points = advance(previous, image, points, names, view, decoded)
            frames.append(points)
            previous = image
            if args.overlay:
                for name, point in zip(names, points):
                    xy = tuple(np.rint(point).astype(int))
                    cv2.drawMarker(pixels, xy, (0, 255, 255), markerSize=10)
                    cv2.putText(pixels, name, xy, cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255))
                if not cv2.imwrite(str(args.overlay / f"{view}_{decoded:05d}.png"), pixels):
                    raise ValueError("cannot write overlay")
        if args.end is not None:
            if decoded != args.end:
                raise ValueError(f"{view} decoded only {decoded} frames (requested --end {args.end})")
        else:
            expected = video.get(cv2.CAP_PROP_FRAME_COUNT)
            if not math.isfinite(expected) or round(expected) != decoded:
                raise ValueError(f"{view} decoded {decoded} frames (reported {expected}). "
                                 "Verify the cut and select a known complete range with --end.")
        if len(frames) < 2:
            raise ValueError(f"{view} needs at least two frames from --start {args.start}")
        return fps, size, np.stack(frames).astype(float)
    finally:
        video.release()


def depth_curve(keys, start, end, name):
    if not isinstance(keys, list) or len(keys) < 2:
        raise ValueError(f"{name} needs at least first and last depth keys")
    frames, depths = numbers(keys, (len(keys), 2), name).T
    if (frames[0] != start or frames[-1] != end or (np.diff(frames) <= 0).any()
            or (frames % 1 != 0).any() or (depths <= 0).any()):
        raise ValueError(f"{name} needs increasing integer frames {start} through {end} and positive depth")
    return np.interp(np.arange(start, end + 1), frames, depths)


def reconstruct(spec, args):
    if not isinstance(spec, dict) or not isinstance(spec.get("points"), dict) or not spec["points"]:
        raise ValueError("spec needs named points")
    names = list(spec["points"])
    if any(not n.strip() or len(n.encode()) > 63 or "\0" in n for n in names):
        raise ValueError("use nonempty Blender names up to 63 bytes")
    required = {"points"}
    if args.right:
        mode = "stereo"
        required.update(("focal_px", "principal_px", "right_points", "baseline_m"))
    elif "depth_m" in spec:
        mode = "constrained"
        required.update(("focal_px", "principal_px", "depth_m"))
    else:
        mode = "image"
    if spec.keys() != required:
        raise ValueError(f"{mode} mode requires exactly {sorted(required)}")
    if args.overlay:
        args.overlay.mkdir(parents=True)
    fps, size, left = track(args.video, spec["points"], names, "left", args)
    tracks = {name: {"xy_px": left[:, i].tolist()} for i, name in enumerate(names)}
    report = dict(mode=mode, fps=fps, size_px=size, frame_start=args.start, frames=len(left), tracks=tracks)
    if mode == "image":
        return report

    focal = numbers(spec["focal_px"], (), "focal_px").item()
    cx, cy = numbers(spec["principal_px"], (2,), "principal_px")
    if focal <= 0:
        raise ValueError("focal_px must be positive")
    report.update(focal_px=focal, principal_px=[cx, cy])
    if mode == "stereo":
        baseline = numbers(spec["baseline_m"], (), "baseline_m").item()
        if baseline <= 0:
            raise ValueError("baseline_m must be positive")
        right_fps, right_size, right = track(args.right, spec["right_points"], names, "right", args)
        if right_size != size or not math.isclose(right_fps, fps, abs_tol=1e-4) or len(right) != len(left):
            raise ValueError("stereo views must match resolution, fps and frame count")
        disparity, vertical = (left - right).transpose(2, 0, 1)
        invalid = (disparity <= 1) | (np.abs(vertical) > 2)
        if invalid.any():
            frame, i = np.argwhere(invalid)[0]
            raise ValueError(f"invalid stereo disparity or vertical mismatch for {names[i]} at frame {frame + args.start}")
        depth = focal * baseline / disparity
        report["baseline_m"] = baseline
        for i, name in enumerate(names):
            tracks[name]["right_xy_px"] = right[:, i].tolist()
    else:
        keys = spec["depth_m"]
        if not isinstance(keys, dict) or keys.keys() != spec["points"].keys():
            raise ValueError("supply depth_m for every landmark")
        end = args.start + len(left) - 1
        depth = np.column_stack([depth_curve(keys[n], args.start, end, n) for n in names])
        report["depth_m"] = keys

    # Blender world axes in the left camera frame: right, forward, up.
    x = (left[:, :, 0] - cx) * depth / focal
    z = (cy - left[:, :, 1]) * depth / focal
    for i, name in enumerate(names):
        tracks[name]["xyz_m"] = np.column_stack((x[:, i], depth[:, i], z[:, i])).tolist()
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", required=True, type=Path, help="left or only shot")
    parser.add_argument("--right", type=Path, help="synchronized rectified right shot")
    parser.add_argument("--start", type=int, default=1, help="first source frame, seeded here (1-based)")
    parser.add_argument("--end", type=int, help="last source frame, inclusive (default: verify entire shot)")
    parser.add_argument("--spec", required=True, type=Path, help="landmarks and optional calibration JSON")
    parser.add_argument("--json", required=True, type=Path, help="new output path")
    parser.add_argument("--overlay", type=Path, help="new folder for annotated PNGs")
    args = parser.parse_args()
    if args.start < 1 or (args.end is not None and args.end <= args.start):
        parser.error("select at least two frames with 1 <= --start < --end")
    cv2.setNumThreads(2)
    try:
        result = reconstruct(json.loads(args.spec.read_text()), args)
        output = json.dumps(result, allow_nan=False)
        args.json.parent.mkdir(parents=True, exist_ok=True)
        with args.json.open("x") as stream:
            stream.write(output + "\n")
        print(f"{result['mode']}: {result['frames']} frames, {len(result['tracks'])} tracks")
    except (ValueError, OSError, cv2.error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
