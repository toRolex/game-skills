#!/usr/bin/env python3
"""Create a new Blender scene with the left camera and named 3D motion targets."""

import argparse
import json
import math
import os
from pathlib import Path
import sys

import bpy


def make_scene(data):
    if data["mode"] not in ("stereo", "constrained"):
        raise ValueError("2D tracks need depth constraints or a calibrated stereo pair")
    fps, count, tracks = data["fps"], data["frames"], data["tracks"]
    start = data.get("frame_start", 1)
    if not tracks or not math.isfinite(fps) or fps <= 0 or count < 2 or start < 1:
        raise ValueError("invalid tracks, frame rate or duration")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    end = start + count - 1
    scene.frame_end, scene.frame_start = end, start
    render = scene.render
    render.fps, render.fps_base = math.ceil(fps), math.ceil(fps) / fps
    width, height = data["size_px"]
    render.resolution_x, render.resolution_y = width, height
    render.resolution_percentage = 100
    if (not math.isclose(render.fps / render.fps_base, fps, rel_tol=1e-6)
            or (scene.frame_start, scene.frame_end) != (start, end)
            or (render.resolution_x, render.resolution_y) != (width, height)):
        raise ValueError("source timing or resolution outside Blender limits")
    scene["motion_source"] = data["mode"]
    for name, track in tracks.items():
        obj = bpy.data.objects.new(name, None)
        scene.collection.objects.link(obj)
        obj.empty_display_type = "SPHERE"
        obj.empty_display_size = 0.02
        obj.show_name = True
        if obj.name != name or len(track["xyz_m"]) != count:
            raise ValueError(f"invalid name or incomplete track for {name}")
        for frame, point in enumerate(track["xyz_m"], start):
            if len(point) != 3 or not all(map(math.isfinite, point)) or point[1] <= 0:
                raise ValueError(f"invalid 3D point for {name} at frame {frame}")
            obj.location = point
            obj.keyframe_insert(data_path="location", frame=frame)
        # Each new Empty owns one action and slot. Python key insertion can ignore UI preferences.
        action = obj.animation_data.action
        curves = action.layers[0].strips[0].channelbags[0].fcurves if hasattr(action, "layers") else action.fcurves
        for curve in curves:
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"

    cx, cy = data["principal_px"]
    lens = bpy.data.cameras.new("Reference")
    lens.sensor_fit = "HORIZONTAL"
    lens.lens = data["focal_px"] * lens.sensor_width / width
    lens.shift_x, lens.shift_y = (width / 2 - cx) / width, (cy - height / 2) / width
    camera = bpy.data.objects.new("Reference", lens)
    scene.collection.objects.link(camera)
    camera.rotation_euler.x = math.pi / 2
    scene.camera = camera
    alignment = bpy.data.objects.new("Motion Alignment", None)
    for obj in scene.objects:
        obj.parent = alignment
    scene.collection.objects.link(alignment)
    scene.frame_set(start)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if not bpy.app.background or args.out.suffix != ".blend" or os.path.lexists(args.out):
        parser.error("run in background and choose a new .blend path")
    make_scene(json.loads(args.input.read_text()))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(args.out.resolve()))


if __name__ == "__main__":
    main()
