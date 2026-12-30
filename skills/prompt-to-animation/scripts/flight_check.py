"""In the air nobody steers. Does the body follow one falling curve from the last push to the landing?

    blender -b --factory-startup take.blend --python-exit-code 1 -P flight_check.py -- [options]

    --rig NAME --map bones.json     as in first_pictures.py
    --air 40:66                     off the floor from frame 40 (the last one with a foot on it) to frame 66 (the first one back). Repeat for every flight.
                                    Without it the script only lists where nothing is near the floor, and judges nothing: a climb, a vault and a body
                                    somebody carries look the same to it. The flat steps of a run don't need naming
    --push 52                       a frame in the air in which something hits or pushes him: a blow, a wall, a rope. The curve may break there (repeat)
    --off 2                         how far the weighted middle of the body may be off its curve, in hundredths of the body's height
    --fix new.blend                 puts the flights named with --air right and saves that as a new file: the hips give way in every frame until the middle
                                    falls freely. Take-off, pushes and landing stay where they are. take.blend is never written to
    --pull 1.0                      with --fix: how hard it pulls. Without it, whatever comes nearest to what was keyed
    --json out.json                 the numbers as data
    --only-print                    never fail

A jump looks wrong for a reason the eye can't name: the body hangs at the top, comes down along a straight line, or is pulled sideways with nothing to
push against. Arms, legs and hips may do what they like up there. The weighted middle of all of them may not: it flies at an even speed over the floor
and falls faster and faster, whatever he does. So this looks at the middle, not at the hips: in a tuck the hips move against it.

It also gives the pull of every flight, 1 being the earth's on a person of 1.8 m. The fights we made fall at .8 to 1. A jump a player controls falls
harder: ours at 3.5, Roblox's own at 7.2 on a body of five studs. What matters is that all flights of one clip pull about the same: a jump at 1 beside
one at 3 looks like two worlds. When a flight fails, make it higher, shorter or longer. Never bend the middle of the curve.

It ends with exit code 1 when something is found, after --fix when something is left. After --fix there is a key on every frame of the flight: run
thin_keys.py, and look at the feet just after take-off and just before landing."""
import json
import os
import sys

import numpy as np

# how much each part weighs in a person, and where its middle lies between two joints
PARTS = [(.081, "neck", "head", .5), (.497, "neck", "hips", .5)]
PARTS += [(w, a + s, b + s, u) for s in "LR" for w, a, b, u in
          ((.028, "shoulder", "elbow", .44), (.016, "elbow", "wrist", .43), (.006, "wrist", "hand", .5), (.100, "hip", "knee", .43), (.0465, "knee", "ankle", .43), (.0145, "ankle", "toe", .5))]
EARTH, PERSON = 9.81, 1.8
ALIKE = 1.5                                         # the strongest pull of a clip may be this many times the weakest
LONG = 1 / 6                                        # seconds: a shorter flight is too short to say how hard it pulls


def middle(J):
    """{joint: (n,3)} -> the weighted middle of the body (n,3)."""
    return sum(w * (J[a] * (1 - u) + J[b] * u) for w, a, b, u in PARTS) / sum(p[0] for p in PARTS)


def curve(c, fps):
    """The falling curve that fits c (n,3) best, z up: the same points on it, and its pull in units a second a second."""
    t = (np.arange(len(c)) - (len(c) - 1) / 2) / fps
    out = np.empty_like(c)
    for k in range(3):
        p = np.polyfit(t, c[:, k], 2 if k == 2 else 1)
        out[:, k] = np.polyval(p, t)
        if k == 2:
            pull = -2 * p[0]
    return out, float(pull)


def through(c, fps, pull=None):
    """The falling curve from the first point of c (n,3) to its last, z up. pull in units a second a second; without it the one nearest to c."""
    t = np.arange(len(c)) / fps
    T = t[-1]
    line, arch = c[0] + (c[-1] - c[0]) * (t / T)[:, None], t * (T - t) / 2
    if pull is None:
        pull = max(float((c[:, 2] - line[:, 2]) @ arch / (arch @ arch)), 0.0)
    line[:, 2] += pull * arch
    return line


def pieces(a, b, pushes):
    """A flight cut at the frames in which something pushes: [(first, last)]."""
    cuts = [a] + sorted(p for p in pushes if a < p < b) + [b]
    return list(zip(cuts[:-1], cuts[1:]))


def fly(c, frames, air, pushes, height, fps, off=2.0):
    """c (n,3) the body's middle at frames (n,). air: [(last frame on the floor, first frame back)]. -> one row a piece of flight."""
    at, rows = {int(f): i for i, f in enumerate(frames)}, []
    for a, b in air:
        if a not in at or b not in at:
            rows.append(dict(air=f"{a}:{b}", ok=False, why="outside the scene's frames"))
            continue
        for p, q in pieces(a, b, pushes):
            c0 = c[at[p]:at[q] + 1]
            if len(c0) < 5:
                rows.append(dict(air=f"{p}:{q}", ok=True, why="too short to say anything"))
                continue
            line, pull = curve(c0, fps)
            d = np.linalg.norm(c0 - line, axis=-1) / height * 100
            i = int(d.argmax())
            r = dict(air=f"{p}:{q}", off=round(float(d[i]), 2), at=int(frames[at[p] + i]), pull=round(pull / height * PERSON / EARTH, 2), ok=bool(d[i] <= off and pull > 0))
            r["long"] = (q - p) / fps >= LONG
            if not r["ok"]:
                r["why"] = "it doesn't fall" if pull <= 0 else "it leaves the curve"
            rows.append(r)
    g = [r["pull"] for r in rows if r.get("long") and r["pull"] > 0]
    alike = len(g) < 2 or max(g) <= ALIKE * min(g)
    return rows, alike


def flights(low, frames, least=5):
    """low (n,): how far the lowest part of the body is off the floor, in parts of the height -> [(last on the floor, first back)], flights of so many frames or more."""
    up, out, i = low > .015, [], 0
    while i < len(up):
        if not up[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(up) and up[j + 1]:
            j += 1
        if j - i + 1 >= least and i > 0 and j + 1 < len(up):
            out.append((int(frames[i - 1]), int(frames[j + 1])))
        i = j + 1
    return out


def main():
    import bpy
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from body_points import Body, find_rig, load_map
    o, argv, i = {"air": [], "push": []}, sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [], 0
    while i < len(argv):
        k = argv[i].lstrip("-")
        if k == "only-print":
            o[k] = True
        else:
            i += 1
            o[k].append(argv[i]) if k in ("air", "push") else o.__setitem__(k, argv[i])
        i += 1
    sc = bpy.context.scene
    arm, roles = find_rig(o.get("rig"), load_map(o))
    body, frames = Body(arm, roles), np.arange(sc.frame_start, sc.frame_end + 1)
    fps = sc.render.fps / sc.render.fps_base

    def watch():
        seen = []
        for f in frames:
            sc.frame_set(int(f))
            seen.append(body.now())
        return {k: np.array([s[k] for s in seen], float) for k in seen[0]}

    J = watch()
    height = body.height * body.scale
    M = np.array(arm.matrix_world)
    floor = float((M[:3, :3] @ (body.up * body.floor) + M[:3, 3])[2])
    stands = {k: (float((M[:3, :3] @ body.at[k][1] + M[:3, 3])[2]) - floor if k[:-1] in ("ankle", "toe") else .06 * height) for k in J}
    low = np.min([(J[k][:, 2] - floor - stands[k]) / height for k in J], 0)
    air = [tuple(int(x) for x in a.split(":")) for a in o["air"]]
    if not air:
        air = flights(low, frames)
        if not air:
            print("flight_check: the feet never leave the floor for long, nothing to judge")
            return
        for r in fly(middle(J), frames, air, [], height, fps)[0]:
            print(f"{arm.name}, off the floor {r['air']}" + (f": {r['off']} hundredths of his height off a falling curve, pull {r['pull']}" if "off" in r else ""))
        print("flight_check: nothing judged. Name the real flights with --air")
        if not o.get("only-print"):
            raise SystemExit(1)
        return
    pushes, off = [int(p) for p in o["push"]], float(o.get("off", 2))
    if "fix" in o:
        if os.path.abspath(o["fix"]) == os.path.abspath(bpy.data.filepath):
            raise SystemExit("the repaired file needs another name than the old one")
        pull = float(o["pull"]) * EARTH * height / PERSON if "pull" in o else None
        c, first, hips, way = middle(J), int(frames[0]), arm.pose.bones[body.hips], {}
        for a, b in air:
            for p, q in pieces(a, b, pushes):
                part = c[p - first:q - first + 1]
                for f, d in zip(range(p, q + 1), through(part, fps, pull) - part):
                    way[f] = d                              # how far the hips have to give way in this frame, in the world
        keys, to = {}, np.linalg.inv(np.array(arm.matrix_world)[:3, :3])
        for f, d in way.items():
            sc.frame_set(f)
            up = hips.parent
            A = np.array(hips.bone.matrix_local)[:3, :3]
            if up:                                          # the hips' own axes, as they lie in the armature now
                A = np.array(up.matrix @ up.bone.matrix_local.inverted())[:3, :3] @ A
            keys[f] = np.array(hips.location) + np.linalg.solve(A, to @ d)
        for f, v in keys.items():
            hips.location = v
            hips.keyframe_insert("location", frame=f)
        most = max(float(np.linalg.norm(d)) for d in way.values()) / height * 100
        print(f"{arm.name}: the hips gave way by {most:.1f} hundredths of his height at most")
        J = watch()
        sc.frame_set(first)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(o["fix"]), copy=True)
    rows, alike = fly(middle(J), frames, air, pushes, height, fps, off)
    for r in rows:
        print(f"{arm.name}, air {r['air']}: " + ("fine" if r["ok"] else "NOT RIGHT") + (f", {r['why']}" if "why" in r else "")
              + (f", {r['off']} hundredths of his height off the curve at most (frame {r['at']}), pull {r['pull']}" if "off" in r else ""))
    if not alike:
        print("NOT RIGHT, the flights of this clip don't pull alike: " + ", ".join(str(r["pull"]) for r in rows if r.get("long")))
    if "json" in o:
        open(o["json"], "w", encoding="utf-8").write(json.dumps(dict(flights=rows, alike=alike), indent=1))
    bad = [r for r in rows if not r["ok"]]
    print(f"flight_check: {len(rows)} flights, {len(bad)} wrong" + ("" if alike else ", pull uneven"))
    if (bad or not alike) and not o.get("only-print"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
