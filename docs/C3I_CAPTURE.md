# C3I-SynFace: Single-Head Blender Capture

## Goal

Generate a synthetic **one-person, neutral-expression, head-motion** dataset in Blender before processing it with VHAP / GaussianAvatars. This first step uses only Blender and the downloaded C3I scene/character: **no AutoDL, SLURM, or training**.

## Assets

Download these assets from the original C3I-SynFace research project:

- [Original scripts and documentation](https://github.com/shubhajitbasak/BlenderSyntheticDataGeneration)
- [Author-provided Blender scene files](https://drive.google.com/file/d/18UF2DQpHQ5N7L9Z-LCcD4P_elj_-LDco/view)
- [Author-provided character FBX models](https://drive.google.com/drive/folders/177Xem5rLg7GYRn6IDwWMwZtBgr57OrtB)

Use **Blender 2.93** for this first test: the original C3I scripts target old Blender APIs and contain machine-specific absolute paths. We do **not** run the author's full batch driver unchanged.

## Step 1 — Prepare a working scene

1. Open a C3I scene file in Blender 2.93.
2. If the scene does not contain a character, select **File → Import → FBX** and load one **Neutral** character with textures.
3. If textures are missing, use **File → External Data → Find Missing Files** and select the asset directory.
4. Verify the Outliner contains the **Armature** and an active **Camera**, and inspect the Armature in **Pose Mode** for **Head** and **NeckTwist01** bones.
5. Press **Numpad 0** to see the camera view, then **F12** to confirm the head renders correctly.
6. Save a working copy as **c3i_head.blend**, preserving the original files.

If a name differs, specify the name via the capture script options. Do not mix multiple characters in this first run.

## Step 2 — Create the pilot dataset

The repository includes [scripts/c3i_capture.py](../scripts/c3i_capture.py). Run the following in **Windows PowerShell** from the repository folder, changing the example Blender path and scene path to your actual paths:

~~~powershell
$blender = "C:\Program Files\Blender Foundation\Blender 2.93\blender.exe"
$scene = "D:\AR\c3i_head.blend"
& $blender -b $scene --python ".\scripts\c3i_capture.py" -- --output "D:\AR\captures\pilot" --frames 12 --views 3
~~~

This creates 12 head poses × 3 viewpoints = **36 PNGs** and a manifest. The program uses a simple head-motion sequence, the loaded Blender camera's optics, and additional virtual camera viewpoints.

~~~text
pilot/
├── images/
│   ├── 00000_00.png
│   ├── 00000_01.png
│   ├── 00000_02.png
│   └── ...
└── capture_manifest.json
~~~

The JSON records camera-to-world matrices, nominal camera intrinsics, time/view indices, bone transforms, and image paths. This is the **raw synthetic capture** stage, not a fully GaussianAvatars-compatible dataset.

## Step 3 — Validate the first 36 images

Open the first, middle, and last image sequences and check:

- One head is visible, centered, correctly textured, and not cut off.
- The head really rotates, and no neck/bone deformation looks incorrect.
- Different cameras at the **same time index** see the **same head pose**.
- Camera poses and PNG paths are recorded in the manifest.
- Background planes, scene props, or hair do not unexpectedly hide the face.

**Note:** Blender's transparent-film setting removes the World background but does not hide an actual plane or other objects. Hide scene backgrounds before producing training images.

If the actual FBX rig uses different axis conventions, adjust the script's neck rotation before making a large dataset. This pilot is designed to catch those mismatches.

## Step 4 — Expand only after the pilot works

A second run could use 60 time steps × 8 views = **480 images**:

~~~powershell
& $blender -b $scene --python ".\scripts\c3i_capture.py" -- --output "D:\AR\captures\head_01" --frames 60 --views 8 --engine CYCLES
~~~

Keep the working .blend, original FBX/textures, images, and capture_manifest.json together. Check the image quality before increasing render samples/resolution.

## Step 5 — Next handoff: VHAP / FLAME

The current capture is **not yet** GaussianAvatars training input. The next phase will fit the C3I character to **FLAME 2023**, generate canonical/per-frame FLAME parameters, and export the GaussianAvatars dynamic dataset JSON/NPZ layout.

Useful sources:
- [GaussianAvatars source-data requirements](https://github.com/ShenhanQian/GaussianAvatars/blob/main/scene/dataset_readers.py)
- [VHAP export workflow](https://github.com/ShenhanQian/VHAP/blob/main/doc/monocular.md)
- [VHAP exporter](https://github.com/ShenhanQian/VHAP/blob/main/vhap/export_as_nerf_dataset.py)

The Blender data-capture script is a **new project script** and has not yet been executed against the downloaded C3I assets. Its first run is the compatibility check.
