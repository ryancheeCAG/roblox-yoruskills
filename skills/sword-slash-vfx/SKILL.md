---
name: sword-slash-vfx
description: Author a sword trail for a specific blade and animated attack in Unreal Engine Niagara. Use when someone wants a stylized or realistic elemental sword slash, guard-to-tip tracking, a stroke that breaks into changing flipbook silhouettes, or a per-cut analysis of gaps between blade and trail. Accept a posed Blender scene or timed sword transforms and a local cutting edge.
---

# Sword Slash VFX

Work on one attack first. Keep the original motion and the new effects in separate files. Use assets the user may work with. The included brush code is sufficient to start.

## Get a usable brief

Ask only for missing decisions.

1. “Which new element or feeling should I use?” Accept an image-free answer such as “black lightning, dark forked cuts with violet flashes.”
2. “Which sword, swing and style should I use?” Resolve the sword file, equipped action and desired treatment. Confirm world units, the cutting edge nearest the guard and the last metal vertex. Request a measured edge or a pair of moving markers if either is unclear.

Watch the unlit swing first. Write down each strike in seconds relative to the first sample. Isolate the part that cuts through the target. A fast backswing can be a recovery. Keep enough quiet time for the very last piece to go out. Ask for contact timing if intent is ambiguous.

## Build and test

Read [the runnable workflow](README.md) for commands, file formats and editor prerequisites. Use a new local build directory and a fresh Unreal package path for each variant.

1. **Trace.** Run `scripts/blender_trace.py` on an evaluated rig or `scripts/trace.py` on a pose CSV. For a curved blade use a centreline along the cutting edge, including the tip. Retain exactly measured stations with `--measured` on CSV input. Compare the guard, middle and tip against the actual sword at wind-up, maximum speed and recovery. Recheck scale, grip orientation and sample zero before touching brightness.
2. **Design.** Choose a motion family and a value hierarchy. If the user has texture packs, inspect those first and use compatible local maps for every style. Verify the actual packed channels, frame grids, orientation and timing. Use custom art only to fill a missing role. Keep the licensed files local. For unusual feelings write a small recipe using [art direction](references/direction.md). Give each moving color a coherent silhouette. Use the brief flag verbatim. If the keyword guess misses, override it. Explain any approximation.
3. **Compile.** Run `scripts/build.py`, export the carrier meshes if using CSV, then `scripts/check.py`. Read the verified errors, active and release counts, station coverage and final cell. Inspect channels separately. An atlas viewer displaying A as opacity can hide three drawings.
4. **Cast.** Use `scripts/niagara.py` inside a scratch editor project. Reopen the project. Inspect the ten emitters, texture settings and shader compiler. Align particle age with the real swing. Put the body on the actual source transform. See the README for pre-roll and the 480 Hz clock.
5. **Review.** Keep the camera still and frame the entire attack. Watch normal speed, then recorded subframes. Scrub the whole cut and death, including the back and the view down the blade. A bright seam can hide a floating trail. Toggle Contact and each of the four body layers independently. Check all hits again after a change.
6. **Deliver.** Give the editable system location, manifest, recipe, review findings and any actual captures. Separate generated data, editor compilation and observed playback in the report. State which cuts were inspected and qualify any light test. The user controls external uploads and purchases.

The system uses a measured, world-space action. Retrace a different swing. Do not promise procedural tracking of arbitrary live inputs or a complete environment, character, lighting rig or movie from this package.
