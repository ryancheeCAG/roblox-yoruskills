# Sword Slash VFX

Make a sword attack leave an elemental trail in Unreal Engine Niagara. Supply your own equipped blade and timed swing. The effect follows 25 positions on the cutting edge, draws four layers at different depths and lets the old trail break into smaller pieces. The scripts generate the meshes, motion texture and drawings locally.

> Use $sword-slash-vfx on my equipped sword. Give the three cuts black lightning with dark forks and violet flashes. Keep the frame still and check the edge through the last cut.

For agent use, put the entire `sword-slash-vfx` directory in your skill library. For manual use, run the commands below from this directory. Use a new empty work directory for each take. Avoid running arbitrary downloaded scripts, scenes or packages in your production project.

## Prerequisites

- A working desktop Python with NumPy, Pillow and OpenCV. The command-line route was exercised with Python 3.14. Use a separate environment. The editor and Blender use their own Python installations.
- Blender with its FBX exporter. Background mesh export was exercised in Blender 5.3.1. Use the Blender executable's absolute path if needed.
- A scratch Unreal Engine 5.8 project with Niagara, Cascade to Niagara Converter, Python Editor Script Plugin and Editor Scripting Utilities enabled. Restart after enabling plugins. The conversion API and module paths are engine-version dependent. Run authoring code only in the editor.
- For film checks, a conventional perspective camera, a recording and its matching timing data. Camera moves or re-timed exports need their own matching metadata.

```sh
python -m pip install -r requirements.txt
```

Try `python -B scripts/test_swing.py sample --brief "cherry blossom"` in a new sample directory before working on a character. The script creates an analytic swing, tests 9,025 positions, makes the maps and writes sample/qa.json. To preview that effect in the editor, use the CSV route's Blender command with `--out sample` and proceed to step 3 with the same folder. The test contains no character or visible sword.

## 1 · Pick one input route

Strike windows are seconds from the first input pose. Mark actual cuts in time order. Repeat `--strike` for a combo. Leave clear gaps and enough recovery at the end. The scripts reject overlap, zero motion at a cut and an incomplete last window. Prefer at least 0.3 s after the last strike.

### Blender

Place a marker named Heel on the sharp edge just above the guard and Tip at the last metal point. Parent both to the equipped sword. For a curved blade, replace `--heel Heel --tip Tip` with `--curve Edge` for an animated open curve or a connected, unbranched mesh edge path. Check the direction visually. The `--reverse` option flips the samples. Another option is `--object Sword --edge local.json` for an ordered list of local coordinates in Blender units. The sample command assumes a 30 fps scene.

```sh
blender -b --factory-startup --offline-mode --disable-autoexec shot.blend --python-exit-code 1 -t 2 -P scripts/blender_trace.py -- --out build --start 1 --end 36 --heel Heel --tip Tip --strike 0.12:0.31
```

The background script evaluates subframes, leaves the source unsaved and exports trace.json, Ribbon.fbx and Quad.fbx. Default facing is −Y with upright Z. Set `--forward=+X`, `--forward=+Y` or `--forward=-X` for other facings. A unit defaults to 100 times scene scale in cm. Override with `--unit-cm`. Bake any motion that needs disabled Python drivers before using this route.

### CSV

Use an equipped socket or sword transform at each time. Translation is in world cm, X forward, Y right, Z up. The quaternion rotates local into world space. An optional final `scale` column must be a positive uniform multiplier. In edge.json supply ordered blade-local samples in cm, for example `[[0,0,0],[35,0,-1],[72,0,0]]`. Do not apply the grip offset twice.

The header and first two rows could look like this. Use an entire swing for the command.

```csv
time_s,x_cm,y_cm,z_cm,qx,qy,qz,qw
0.0,22,-11,124,0,0,0,1
0.002083333333,22.3,-11,124,0,0,0.004,0.999992
```

```sh
python -B scripts/trace.py --poses poses.csv --edge edge.json --strike 0.12:0.31 --out build/trace.json
blender -b --factory-startup --offline-mode --disable-autoexec --python-exit-code 1 -t 2 -P scripts/blender_trace.py -- --meshes-only --out build
```

By default the script places stations at equal distances along the edge. Use `--measured` to preserve exactly 25 given stations. CSV sampling uses linear translation and shortest-arc quaternion interpolation. Coarse transforms can miss a tight turn between keys.

## 2 · Draw the stroke

```sh
python -B scripts/build.py build/trace.json build --brief "black lightning with violet flashes" --style stylized
python -B scripts/check.py build/trace.json build --report check.json
```

Available style values are `stylized` and `realistic`. The brief selects from eight shape families with some palette words. See [direction and control values](references/direction.md) to supply a `--recipe autumn.json` override. Unknown words fall back to magic. Inspect the chosen recipe in manifest.json.

The checker verifies trace identity, strike times, position errors and the four channels of T_Ink.png. Its 8 × 8 tiles read left to right and top to bottom. R gives the body, G the lip, B the highlights and A the loose pieces. Each channel has 16 active drawings and 48 breakup drawings, including the empty end. T_Path.png stores the 25 XYZ samples in two RGB byte groups per row. The manifest carries units, scale and timings.

## 3 · Build in Unreal

Start a fresh editor session. In the Python console, substitute absolute local paths and a new content folder. This command imports into the scratch project and saves assets there. The FBX importer uses the legacy FBX path for this editor process. A failed run can leave partial assets. Choose a new folder on retry.

Use the full editor. For automation, launch it with `-ExecutePythonScript` and optionally `-RenderOffscreen`. A test with `-run=pythonscript -NullRHI` saved the meshes and materials but stopped in Slate during Niagara finalization. The editor’s property system needs an initialized application.

```python
import sys
sys.path.insert(0, r"C:/MyTools/sword-slash-vfx/scripts")
import niagara
system = niagara.create(r"C:/MyTools/sword-slash-vfx/build", "/Game/SlashStudy/First")
```

### Use local textures first

If your project contains licensed textures, inspect them before making extra artwork. Use the optional third argument to refer to suitable Texture2D assets already in your project. This example uses illustrative paths. Supply the entries that actually match your content. Run either the basic command above or this one in a new folder.

```python
maps = {
    "StrokeMask": "/Game/MyTextures/Stroke",
    "Cutout": "/Game/MyTextures/Split",
    "Turbulence": "/Game/MyTextures/Wind",
    "VaporDetail": "/Game/MyTextures/Cloud",
    "GlintMask": "/Game/MyTextures/Star",
    "FlashMask": "/Game/MyTextures/Flash",
    "CurrentSheet": "/Game/MyTextures/Current",
    "ForkSheet": "/Game/MyTextures/Forks",
    "ArcSheet": "/Game/MyTextures/ShortArc"
}
system = niagara.create(r"C:/MyTools/sword-slash-vfx/build", "/Game/SlashStudy/Second", maps=maps)
```

The first six slots use red-channel masks. The final three are specifically for electrical cuts. Omit them for other elements. They read coverage from G and field strength from B, in row order. CurrentSheet uses two columns by three rows, ForkSheet two by four, ArcSheet four by six. Check each sheet in the texture viewer before binding. A different sheet layout requires changing the sampling code. Supply ordinary 2D color or linear-color textures. Virtual textures, special sampler types and normal maps need different material nodes. These references stay in your project. Keep the library out of any redistributable archive.

The included brush generator provides registered 16 + 48 breakup masks when a library lacks that exact job. For an equivalent custom atlas, preserve all channel, edge, grid and timing checks in ink.py. Use the local image as the output of its render function and recompute the recorded occupancy and hash.

### Play the attack

Reopen the editor once the import completes. Check NS_Slash, its ten mesh emitters, the two non-sRGB uncompressed textures with mipmaps disabled, and the shader compiler output. Use an identity transform at the world origin. Match the character, sword and stage to the coordinate space of the trace. Use bounds large enough for the whole arc and particles. The band uses 112 intervals along history and 24 across the blade. The contact mesh uses the same grid rolled around the blade. Five quad emitters supply sparks, chips, mist, low-tip dust and local flashes.

Place the system before the swing. Its burst is at system time 0.5 s. Advance at a fixed 1/480 s for close synchronization. Match **particle age zero** with the first trace sample. With a fixed-step player that spawns one tick late, begin evaluating at 0.5 + 1/480 s and confirm guard and tip alignment at the fastest sample. For a trimmed shot, add its start time. Verify the lead against the actual player. Restart from a clean instance after testing the initial draw. Render full resolution and check the first cold frame.

## 4 · Check a recorded take

For a 0.75 s test starting at zero, 181 frames sampled at 240 Hz, camera.json might look like the following. Use the actual camera values and frame count. A take encoded at 60 fps from 240 samples per second uses 240 in this file when all samples were kept.

```json
{
  "width": 1920, "height": 1080, "frames": 181, "fps": 240, "startTime": 0,
  "cam": {"pos": [-390,220,115], "target": [0,0,95], "fov": 39, "roll": 0}
}
```

FOV is horizontal in degrees. A moving view uses `cues`, an array of cam objects in recorded order, in place of `cam`. Supply the complete uncut attack. Each strike must be visible for the check.

```sh
python -B scripts/check.py build/trace.json build --movie quarter.mp4 --camera camera.json --report movie.json
```

Inspect the best of five native frames around each peak. The default threshold is 180 in the brightest channel within six pixels of each projected station. Add `--require-lit` to return an error if a strike has incomplete coverage. A bright background can pass, and a physically occluded blade can fail. Watch the whole swing and check behind the blade. Export a separate real-time pass by sampling every fourth frame of 240 Hz footage.

## Honest limits

- This is a world-space, precomputed attack for desktop authoring. A changed swing, socket, scale, root path or blade requires a fresh trace. Dynamic combat needs its own runtime integration. No game integration, performance budget or mobile support is implied.
- The input range is 3–8192 samples at 480 Hz. Use a compact stage near the origin. Sample timing cannot recover motion missing from the source. Breakup uses available cells at the speed of the attack. A short release can skip drawings on a 60 Hz display.
- A custom feeling needs art direction. New silhouettes can require brush and shader work. Realistic mode adds softer detail to a stylized system. Mist and ground dust are procedural approximations. Dust reacts to blade height over a flat plane. There is no foot tracker, fluid solver, scene collision, character rig, sword model, stage lighting or camera recorder in the package.
- No texture pack, motion clip, reference footage or image service is included. The showcase uses separate production assets, local texture bindings and lighting. The package works with its own brushes alone and supplies a lighter set of secondary effects. It cannot reproduce a private showcase shot exactly.
- Effects contain brief local flashes. Review sensitivity and reduce or disable the pulses before showing to a sensitive audience. Validate on your target device and engine version.

## License

[MIT](LICENSE) for the included code and documentation. Source models, third-party assets and engine software retain their own terms. [SlashFX](https://github.com/KanghyuckMoon/slashfx) was a settings reference during development. No code or assets from it are distributed here.
