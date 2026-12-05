"""
Pilot multiview capture for a loaded C3I-SynFace Blender scene (Blender 2.93).
Produces PNG images and capture_manifest.json, NOT FLAME/GaussianAvatars training data.
"""
import argparse
import json
import math
import sys
from pathlib import Path
import bpy
from mathutils import Quaternion

def cli():
    p = argparse.ArgumentParser(description="C3I single-head pilot capture")
    p.add_argument("--output", required=True)
    p.add_argument("--frames", type=int, default=12)
    p.add_argument("--views", type=int, default=3)
    p.add_argument("--width", type=int, default=640)
    p.add_argument("--height", type=int, default=480)
    p.add_argument("--armature", default="Armature")
    p.add_argument("--neck-bone", default="NeckTwist01")
    p.add_argument("--head-bone", default="Head")
    p.add_argument("--engine", choices=["EEVEE", "CYCLES"], default="EEVEE")
    p.add_argument("--yaw-amplitude", type=float, default=25.0)
    p.add_argument("--pitch-amplitude", type=float, default=10.0)
    p.add_argument("--view-span", type=float, default=45.0)
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    return p.parse_args(argv)

def as_rows(matrix):
    return [[float(v) for v in row] for row in matrix]

def get_intrinsics(camera, width, height):
    data = camera.data
    if data.type != "PERSP":
        raise RuntimeError("Perspective camera required")
    if abs(data.shift_x) > 1e-7 or abs(data.shift_y) > 1e-7:
        raise RuntimeError("Nonzero camera shift is unsupported by this pilot")
    if data.sensor_fit == "VERTICAL":
        focal_px = data.lens * height / data.sensor_height
    else:
        focal_px = data.lens * width / data.sensor_width
    return {
        "w": width, "h": height,
        "fx": float(focal_px), "fy": float(focal_px),
        "cx": width / 2.0, "cy": height / 2.0,
        "camera_angle_x": 2.0 * math.atan(width / (2.0 * focal_px)),
        "camera_angle_y": 2.0 * math.atan(height / (2.0 * focal_px)),
    }

def main():
    args = cli()
    if args.frames < 2 or args.views < 1:
        raise ValueError("frames must be >= 2 and views >= 1")

    scene = bpy.context.scene
    rig = bpy.data.objects.get(args.armature)
    if rig is None or rig.type != "ARMATURE":
        raise RuntimeError("Missing armature: " + args.armature)
    head = rig.pose.bones.get(args.head_bone)
    neck = rig.pose.bones.get(args.neck_bone)
    if head is None or neck is None:
        raise RuntimeError("Missing head/neck bone; available: " + str(list(rig.pose.bones.keys())[:40]))
    camera = scene.camera
    if camera is None or camera.parent is not None:
        raise RuntimeError("An active, unparented Blender camera is required")
    if neck.rotation_mode != "XYZ":
        raise RuntimeError("Neck pose must use XYZ Euler rotation in this pilot")

    output = Path(args.output).expanduser().resolve()
    images = output / "images"
    images.mkdir(parents=True, exist_ok=True)

    scene.frame_set(scene.frame_start)
    bpy.context.view_layer.update()
    center = rig.matrix_world @ head.head
    baseline = camera.matrix_world.translation - center
    if baseline.length < 1e-5:
        raise RuntimeError("Camera is too close to the head center")

    old_pose = neck.rotation_euler.copy()
    old_cam = camera.matrix_world.copy()
    old_engine = scene.render.engine
    old_settings = (
        scene.render.resolution_x, scene.render.resolution_y,
        scene.render.resolution_percentage, scene.render.film_transparent,
        scene.render.image_settings.file_format,
        scene.render.image_settings.color_mode, scene.render.filepath,
        scene.render.pixel_aspect_x, scene.render.pixel_aspect_y
    )
    old_frame = scene.frame_current
    old_scene_camera = scene.camera

    scene.render.engine = "BLENDER_EEVEE" if args.engine == "EEVEE" else "CYCLES"
    scene.render.resolution_x = args.width
    scene.render.resolution_y = args.height
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = 1.0
    scene.render.pixel_aspect_y = 1.0
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    camera_info = get_intrinsics(camera, args.width, args.height)
    offsets = [
        0.0 if args.views == 1
        else -args.view_span + 2.0 * args.view_span * i / (args.views - 1)
        for i in range(args.views)
    ]

    records = []
    try:
        for t in range(args.frames):
            scene.frame_set(scene.frame_start + t)
            frac = t / float(args.frames - 1)
            yaw = args.yaw_amplitude * math.sin(2.0 * math.pi * frac)
            pitch = args.pitch_amplitude * math.sin(4.0 * math.pi * frac)
            neck.rotation_euler = old_pose.copy()
            neck.rotation_euler.rotate_axis("Y", math.radians(yaw))
            neck.rotation_euler.rotate_axis("X", math.radians(pitch))
            bpy.context.view_layer.update()
            head_world = rig.matrix_world @ head.matrix

            for view, angle in enumerate(offsets):
                camera.location = center + Quaternion((0, 0, 1), math.radians(angle)) @ baseline
                camera.rotation_euler = (center - camera.location).to_track_quat("-Z", "Y").to_euler()
                bpy.context.view_layer.update()
                name = "{:05d}_{:02d}.png".format(t, view)
                scene.render.filepath = str(images / name)
                bpy.ops.render.render(write_still=True)

                record = {
                    "file_path": "images/" + name,
                    "timestep_index": t,
                    "camera_index": view,
                    "camera_to_world": as_rows(camera.matrix_world),
                    "head_bone_world": as_rows(head_world),
                    "requested_yaw_deg": yaw,
                    "requested_pitch_deg": pitch,
                }
                record.update(camera_info)
                records.append(record)
                print("C3I_CAPTURE {}/{} {}".format(
                    len(records), args.frames * args.views, name
                ), flush=True)
    finally:
        neck.rotation_euler = old_pose
        camera.matrix_world = old_cam
        scene.render.engine = old_engine
        (scene.render.resolution_x, scene.render.resolution_y,
         scene.render.resolution_percentage, scene.render.film_transparent,
         scene.render.image_settings.file_format,
         scene.render.image_settings.color_mode, scene.render.filepath,
         scene.render.pixel_aspect_x, scene.render.pixel_aspect_y) = old_settings
        scene.camera = old_scene_camera
        scene.frame_set(old_frame)

    metadata = {
        "purpose": "raw synthetic C3I head capture; not GA-ready",
        "source_blend": bpy.data.filepath,
        "armature": args.armature,
        "head_bone": args.head_bone,
        "neck_bone": args.neck_bone,
        "frames": args.frames, "views": args.views,
        "camera": camera_info,
        "captures": records,
    }
    with open(output / "capture_manifest.json", "w", encoding="utf-8") as file:
        json.dump(metadata, file, indent=2)
    print("Capture complete:", str(output), flush=True)

if __name__ == "__main__":
    main()
