#!/usr/bin/env python3
"""Bake aligned 3D targets onto named pose bone heads in a new rig file (Blender 4.5)."""

import argparse
import json
import math
import os
from pathlib import Path
import runpy
import sys

import bpy


def open_blend(path):
    if path.suffix != ".blend" or not path.is_file():
        raise ValueError(f"expected an existing .blend file: {path}")
    result = bpy.ops.wm.open_mainfile(filepath=str(path.resolve()), load_ui=False, use_scripts=False)
    if "FINISHED" not in result:
        raise ValueError(f"could not open {path}")
    return bpy.context.scene


def sample_take(path, mapping):
    if path.suffix == ".json":
        make_scene = runpy.run_path(str(Path(__file__).with_name("motion_blender.py")))["make_scene"]
        make_scene(json.loads(path.read_text()))
        scene = bpy.context.scene
    else:
        scene = open_blend(path)
    if scene.get("motion_source") not in ("constrained", "stereo"):
        raise ValueError("use 3D tracks from track_motion.py or a scene from motion_blender.py")
    if not 1 <= scene.frame_start < scene.frame_end:
        raise ValueError("select at least two source frames starting at frame 1 or later")
    targets = {}
    for name, bone in mapping:
        obj = scene.objects.get(name)
        if not obj or obj.type != "EMPTY" or not obj.parent or obj.parent.type != "EMPTY":
            raise ValueError(f"expected a motion target under the alignment Empty: {name}")
        targets[bone] = obj

    # Opening the rig invalidates every Blender ID from the take. Keep only world samples.
    samples = {}
    for frame in range(scene.frame_start, scene.frame_end + 1):
        scene.frame_set(frame)
        samples[frame] = {}
        for bone, target in targets.items():
            point = target.matrix_world.translation.copy()
            if not all(map(math.isfinite, point)):
                raise ValueError(f"invalid position for {target.name} at frame {frame}")
            samples[frame][bone] = point
    return samples, scene.render.fps, scene.render.fps_base


def bake(scene, rig, samples, action_name):
    if not rig or rig.type != "ARMATURE" or rig.library or rig.data.pose_position != "POSE":
        raise ValueError("choose a local armature in Pose Position")
    if not action_name.strip() or action_name in bpy.data.actions or len(action_name.encode()) > 63:
        raise ValueError("choose a new nonempty action name of up to 63 bytes")
    controls = []
    for name in samples[scene.frame_start]:
        bone = rig.pose.bones.get(name)
        if not bone or bone.bone.use_connect or any(bone.lock_location):
            raise ValueError(f"expected a disconnected control with unlocked location: {name}")
        controls.append(bone)
    controls.sort(key=lambda bone: len(bone.parent_recursive))
    paths = {bone.path_from_id("location") for bone in controls}
    animation = rig.animation_data_create()
    if any(driver.data_path in paths for driver in animation.drivers):
        raise ValueError("mapped control locations must not be driven")
    if animation.use_nla and any(not track.mute and track.strips for track in animation.nla_tracks):
        raise ValueError("mute NLA tracks before baking")
    original = animation.action
    if original:
        if len(original.slots) != 1 or not animation.action_slot:
            raise ValueError("use a single-slot action on the armature")
        original.use_fake_user = True
        action = original.copy()
        action.name = action_name
        for curve in list(action.fcurves):
            if curve.data_path in paths:
                action.fcurves.remove(curve)
    else:
        action = bpy.data.actions.new(action_name)
    animation.action = action

    for frame, points in samples.items():
        scene.frame_set(frame)
        world_to_pose = rig.matrix_world.inverted()
        for bone in controls:
            pose = bone.matrix.copy()
            pose.translation = world_to_pose @ points[bone.name]
            bone.location = rig.convert_space(pose_bone=bone, matrix=pose,
                                              from_space="POSE", to_space="LOCAL").translation
            if not bone.keyframe_insert(data_path="location", frame=frame, group=bone.name):
                raise ValueError(f"cannot key {bone.name} at frame {frame}")
            bpy.context.view_layer.update()

    for curve in action.fcurves:
        if curve.data_path in paths:
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"
    action.use_frame_range = True
    action.frame_end, action.frame_start = scene.frame_end, scene.frame_start
    for frame, points in samples.items():
        scene.frame_set(frame)
        for bone in controls:
            error = (rig.matrix_world @ bone.head - points[bone.name]).length
            if not math.isfinite(error) or error > 0.0001:
                raise ValueError(f"{bone.name} misses frame {frame} by {error:g} units. "
                                 "Check constraints and control space.")
    scene.frame_set(scene.frame_start)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--take", type=Path, required=True, help="edited target .blend or 3D tracker JSON")
    parser.add_argument("--rig", type=Path, required=True, help="existing rig .blend")
    parser.add_argument("--armature", required=True, help="armature object name")
    parser.add_argument("--map", action="append", nargs=2, required=True, metavar=("TARGET", "BONE"))
    parser.add_argument("--action", default="Tracked Motion")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if not bpy.app.background or args.out.suffix != ".blend" or os.path.lexists(args.out):
        parser.error("run in background and choose a new .blend path")
    if any(len(set(names)) != len(args.map) for names in zip(*args.map)):
        parser.error("map each target and control only once")
    samples, fps, fps_base = sample_take(args.take, args.map)
    scene = open_blend(args.rig)
    scene.frame_end, scene.frame_start = max(samples), min(samples)
    scene.use_preview_range = False
    scene.render.fps, scene.render.fps_base = fps, fps_base
    bake(scene, scene.objects.get(args.armature), samples, args.action)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    output = args.out.resolve()
    if output.exists():
        parser.error("output already exists")
    result = bpy.ops.wm.save_as_mainfile(filepath=str(output), relative_remap=True)
    if "FINISHED" not in result:
        raise OSError(f"could not save {output}")
    print(f"{args.action}: {len(args.map)} controls, frames {scene.frame_start}-{scene.frame_end}")


if __name__ == "__main__":
    main()
