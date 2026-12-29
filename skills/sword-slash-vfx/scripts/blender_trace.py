"""Read animated blade geometry in a background session. No source scene is saved.

blender -b --factory-startup --offline-mode --disable-autoexec source.blend
  --python-exit-code 1 -P scripts/blender_trace.py --
  --heel Heel --tip Tip --start 1 --end 36 --strike 0.12:0.31 --out build

Choose exactly one source:
  --heel Heel --tip Tip    animated object origins or empties for a straight edge
  --curve Edge             one animated open curve, no bevel, or one mesh path
  --object Sword --edge local.json    points in the object's local scene units

Default world mapping (-Y forward, -X to the wearer's right, +Z up) becomes
+X forward, +Y right, +Z up in output centimetres. For another source facing
axis use e.g. --forward=+X. One source unit is 100 * scene scale_length cm
unless --unit-cm is set. No automatic centring or camera transforms.

With --meshes-only omit the source file and all sampling options. Ribbon.fbx
has 112 by 24 cells and Quad.fbx has one. Both use the same UV directions.
"""
# SPDX-License-Identifier: MIT
import argparse
import importlib.util
import math
from pathlib import Path
import sys
import bpy
from mathutils import Vector

# Avoid collisions with the standard library's trace module.
spec = importlib.util.spec_from_file_location("slash_samples", Path(__file__).with_name("trace.py"))
samples = importlib.util.module_from_spec(spec)
_no_cache = sys.dont_write_bytecode
try:
    sys.dont_write_bytecode = True
    spec.loader.exec_module(samples)
finally:
    sys.dont_write_bytecode = _no_cache


def curve_points(obj):
    """Follow mesh connectivity even if points aren't contiguous in storage."""
    mesh = obj.to_mesh()
    if mesh is None:
        raise ValueError("Could not evaluate the edge path.")
    try:
        if mesh.polygons or len(mesh.edges) < 1:
            raise ValueError("Use one open path without faces, thickness, or bevel.")
        links = [[] for _ in mesh.vertices]
        for e in mesh.edges:
            a, b = e.vertices
            links[a].append(b)
            links[b].append(a)
        ends = [i for i, adj in enumerate(links) if len(adj) == 1]
        if len(ends) != 2 or any(len(adj) not in (1,2) for adj in links):
            raise ValueError("Expected a single unbranched edge with two ends.")
        previous, current = None, ends[0]
        verts = []
        while current is not None:
            verts.append(obj.matrix_world @ mesh.vertices[current].co)
            following = next((i for i in links[current] if i != previous), None)
            previous, current = current, following
        if len(verts) != len(links):
            raise ValueError("There are disconnected pieces in the edge path.")
        return verts
    finally:
        obj.to_mesh_clear()


def collect(scene, args):
    source = []
    if args.curve:
        source = [scene.objects[args.curve]]
    elif args.object:
        source = [scene.objects[args.object]]
        local = [Vector(x) for x in samples.read_edge(args.edge)]
    else:
        source = [scene.objects[args.heel], scene.objects[args.tip]]

    mult = args.unit_cm if args.unit_cm is not None else 100. * scene.unit_settings.scale_length
    if not math.isfinite(mult) or mult <= 0:
        raise ValueError("Use a positive finite centimetres-per-unit conversion.")
    fx, fy = {"-Y":(0,-1), "+Y":(0,1), "+X":(1,0), "-X":(-1,0)}[args.forward]

    def world(v):
        x, y, z = v
        return ((fx*x + fy*y)*mult, (fy*x - fx*y)*mult, z*mult)

    fps = scene.render.fps / scene.render.fps_base
    start = args.start if args.start is not None else scene.frame_start
    end = args.end if args.end is not None else scene.frame_end
    print(f"Sampling scene {start}..{end} at {fps:.6f} fps with {mult:g} cm/unit, forward {args.forward}.")
    original = scene.frame_current, scene.frame_subframe
    try:
        for i in samples.ticks((end-start)/fps):
            frame = start + i*fps/samples.HZ
            base = math.floor(frame + 1.e-9)
            scene.frame_set(base, subframe=max(0., frame-base))
            deps = bpy.context.evaluated_depsgraph_get()
            evaluated = [o.evaluated_get(deps) for o in source]
            if args.curve:
                points = curve_points(evaluated[0])
            elif args.object:
                points = [evaluated[0].matrix_world @ v for v in local]
            else:
                points = [o.matrix_world.translation for o in evaluated]
            if args.reverse:
                points.reverse()
            try:
                yield samples.stations(world(v) for v in points)
            except ValueError as exc:
                raise ValueError(f"Invalid edge at frame {frame:.6f}: {exc}") from exc
    finally:
        scene.frame_set(original[0], subframe=original[1])


def mesh_fbx(scene, folder, name, nx, ny):
    # Give each UV cell real area before vertex displacement. The final
    # position comes from the trace. The rest plane is centred at its pivot.
    vertices, uv, faces = [], [], []
    for j in range(ny+1):
        for i in range(nx+1):
            u, v = i/nx, j/ny
            vertices.append((i-nx/2., ny/2.-j, 0.))
            # The target FBX importer reads V from the top.
            uv.append((u, 1.-v))
            if i < nx and j < ny:
                a = j*(nx+1)+i
                b, c, d = a+1, a+nx+1, a+nx+2
                faces.extend(((a,c,b), (b,c,d)))
    me = bpy.data.meshes.new(name)
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    try:
        me.from_pydata(vertices, [], faces)
        me.update()
        layer = me.uv_layers.new(name="UVMap")
        for loop in me.loops:
            layer.data[loop.index].uv = uv[loop.vertex_index]
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        status = bpy.ops.export_scene.fbx(
            filepath=str(folder / (name+".fbx")), check_existing=False,
            use_selection=True, object_types={"MESH"}, global_scale=1.,
            apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS",
            axis_forward="-Y", axis_up="Z", use_space_transform=True,
            mesh_smooth_type="FACE", add_leaf_bones=False, bake_anim=False,
            path_mode="STRIP")
        if "FINISHED" not in status:
            raise RuntimeError(f"Export failed for {name}.")
        print(f"{name} exported with {len(vertices)} vertices and {len(faces)} triangles.")
    finally:
        bpy.data.objects.remove(ob, do_unlink=True)
        if not me.users:
            bpy.data.meshes.remove(me)


def export_meshes(folder):
    folder.mkdir(parents=True, exist_ok=True)
    original = bpy.context.window.scene
    stage = bpy.data.scenes.new("SlashExport")
    try:
        bpy.context.window.scene = stage
        stage.unit_settings.system = "METRIC"
        stage.unit_settings.scale_length = .01
        mesh_fbx(stage, folder, "Ribbon", 112, 24)
        mesh_fbx(stage, folder, "Quad", 1, 1)
    finally:
        bpy.context.window.scene = original
        bpy.data.scenes.remove(stage)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--meshes-only", action="store_true")
    choice.add_argument("--curve")
    choice.add_argument("--heel")
    choice.add_argument("--object")
    parser.add_argument("--tip")
    parser.add_argument("--edge", type=Path)
    parser.add_argument("--reverse", action="store_true", help="reverse point order before resampling")
    parser.add_argument("--forward", choices=("-Y","+Y","+X","-X"), default="-Y")
    parser.add_argument("--unit-cm", type=float)
    parser.add_argument("--start", type=float, help="first source frame, inclusive")
    parser.add_argument("--end", type=float, help="last allowed source frame, inclusive")
    parser.add_argument("--out", type=Path, required=True, help="output directory")
    parser.add_argument("--strike", action="append", default=[], metavar="START:END")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    if not bpy.app.background:
        parser.error("Run in a separate background process with -b.")
    if bool(args.heel) != bool(args.tip):
        parser.error("Supply both --heel and --tip.")
    if bool(args.object) != bool(args.edge):
        parser.error("Supply both --object and --edge.")
    if args.edge and args.edge.resolve() == (args.out / "trace.json").resolve():
        parser.error("Do not overwrite the blade input.")
    if not args.meshes_only:
        samples.write_trace(args.out / "trace.json", collect(bpy.context.scene, args), args.strike)
    export_meshes(args.out)


if __name__ == "__main__":
    main()

