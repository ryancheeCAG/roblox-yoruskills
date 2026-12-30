"""Two or more bodies in one scene. Every body of a fight is made in a file of its own, facing -Y; here they meet, for through_check.py and for the film.

    blender -b --factory-startup first.blend -P together.py -- scene.blend --add second.blend=180,0,-7.2 [--add third.blend=90,3,-2]

    --add FILE=turn,x,y     the body of that file, turned by so many degrees round the middle of its own floor and then moved there. 180 and a few units
                            along -Y: it stands in front of the first one and looks at it
    --keep NAME             something of that file which doesn't hang on the body and comes along too (repeat)

The first body stays where it is. From the other files come the armature that has the action, what rides on it and what its bones hold, and nothing else: rig files
often keep a spare body that would stand in the picture. Each armature gets the name of its file, so the checks say who is meant. The files themselves don't change."""
import math
import os
import sys

import bpy


def animated(objects):
    found = [o for o in objects if o and o.type == "ARMATURE" and o.animation_data and o.animation_data.action]
    if not found:
        raise SystemExit("no armature with an action in this file")
    return max(found, key=lambda o: o.animation_data.action.frame_range[1])


def rides(o, arm):
    """Does it hang on this armature: parent of a parent, or by an armature modifier, its own or its parent's?"""
    while o:
        if o == arm or any(m.type == "ARMATURE" and m.object == arm for m in getattr(o, "modifiers", [])):
            return True
        o = o.parent
    return False


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    out, add, keep, i = argv[0], [], set(), 1
    while i < len(argv):
        if argv[i] == "--add":
            file, place = argv[i + 1].rsplit("=", 1)
            add.append((file, [float(v) for v in place.split(",")]))
        elif argv[i] == "--keep":
            keep.add(argv[i + 1])
        else:
            raise SystemExit(f"unknown: {argv[i]}")
        i += 2
    sc = bpy.context.scene
    name = lambda f: os.path.splitext(os.path.basename(f))[0]
    first = animated(sc.objects)
    first.name = name(bpy.data.filepath)
    last = max(sc.frame_end, int(first.animation_data.action.frame_range[1]))
    for file, (turn, x, y) in add:
        with bpy.data.libraries.load(os.path.abspath(file)) as (src, dst):
            dst.objects = src.objects
        got = [o for o in dst.objects if o]
        arm = animated(got)
        mine = [o for o in got if rides(o, arm) or o.name.split(".")[0] in keep or o in [*walk(arm)]]
        for o in mine:
            sc.collection.objects.link(o)
        spot = bpy.data.objects.new("spot of " + name(file), None)
        sc.collection.objects.link(spot)
        spot.rotation_euler, spot.location = (0, 0, math.radians(turn)), (x, y, 0)
        for o in mine:
            if o.parent is None:
                o.parent = spot
        arm.name = name(file)
        for o in got:
            if o not in mine:
                bpy.data.objects.remove(o, do_unlink=True)
        last = max(last, int(arm.animation_data.action.frame_range[1]))
        print(f"TOGETHER: {arm.name} with {len(mine) - 1} things, turned {turn:g}, at {x:g}, {y:g}")
    sc.frame_end = last
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out))
    print(f"SAVED {out}: {len(add) + 1} bodies, frames {sc.frame_start} to {sc.frame_end}")


def walk(o):
    """Its parents."""
    while o.parent:
        o = o.parent
        yield o


if __name__ == "__main__":
    main()
