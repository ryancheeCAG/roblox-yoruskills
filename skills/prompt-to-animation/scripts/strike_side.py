"""Does a weapon hit with the side that does the damage? A sword with its edge, an axe with its blade, a hammer with its flat face, a spear with its point.

    blender -b --factory-startup take.blend --python-exit-code 1 -P strike_side.py -- --object Sword --hits 24,61 [options]

    --object NAME     the weapon, however it is moved: by a bone, a parent, a constraint or its own keys (repeat for more)
    --hits 24,61      the frames of the contact. Without it the fastest moments are taken, and the script says which
    --tip -Y          where its far end points, in the weapon's own axes (-Y: the stand-in of hold_weapon.py)
    --sides -Z        where its damaging side looks, in the same axes. One for a katana, an axe, a hammer or a pan; two for a double-edged sword: -Z,+Z
    --point           a stab counts too: a spear, a rapier, a thrust with a sword
    --at 0.85         where along the weapon the blow lands: 0 is its origin in the fist, 1 its far end
    --round 3         frames before and after the contact that are printed
    --most 25         degrees allowed while it is in the target: the frame of the contact and the two beside it, as long as the blow still runs. The end of a
                      stab, where the blade stands and goes back, doesn't count
    --json out.json   the numbers as data
    --only-print      never fail

0 degrees: the damaging side goes first. 90: the flat of the blade, or the hammer's cheek. 180: the back. Under 10 is normal in a good cut, up to 25
nobody sees it, from 40 on a blade looks like a stick. It ends with exit code 1 when a hit is over the limit, and says by how many degrees the weapon
has to turn about its own line. Do that turn during the wind-up, in the fist: hands, arms, timing and the way of the tip stay as they are.

It changes nothing in the file. The numbers come from the weapon's own axes, so look at the model first: which axis does the edge look along?"""
import json
import sys

import numpy as np

SLOW = .35                                            # a frame belongs to the blow while the weapon moves at least this part of the blow's fastest step
STILL = .1                                            # and there is no blow at all where it moves less than this part of the clip's fastest
ALONG = .35                                           # less than this part of the way goes across the weapon: it is pushed lengthwise, not swung


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def axis(name):
    """'-Y' as numbers."""
    v = np.zeros(3)
    v["XYZ".index(name[-1].upper())] = -1.0 if name.startswith("-") else 1.0
    return v


def across(way, line):
    """What is left of a way once its part along the weapon is taken out; way, line (..., 3), line of length 1."""
    return way - (way * line).sum(-1, keepdims=True) * line


def lead(way, line, sides, point=False):
    """way (n,3) how the striking place moves, line (n,3) towards the tip, sides (k,n,3). -> degrees (n,) between the way and the nearest side that hurts."""
    flat, full = across(way, line), np.linalg.norm(way, axis=-1)
    swung = np.linalg.norm(flat, axis=-1) >= ALONG * np.maximum(full, 1e-12)
    out = np.full(len(way), 180.0)
    for s in sides:
        c = (unit(flat) * unit(across(s, line))).sum(-1)
        out = np.minimum(out, np.where(swung, np.degrees(np.arccos(np.clip(c, -1, 1))), 180.0))
    if point:
        out = np.minimum(out, np.degrees(np.arccos(np.clip((unit(way) * line).sum(-1), -1, 1))))
    return out


def turn_needed(way, line, sides):
    """One moment, all (3,): the turn about the line to the tip (right hand) that brings the nearest damaging side to the front, in degrees."""
    u, best = unit(across(way, line)), None
    for s in sides:
        s = unit(across(s, line))
        a = float(np.degrees(np.arctan2(np.cross(s, u) @ line, s @ u)))
        best = a if best is None or abs(a) < abs(best) else best
    return best


def fastest(speed, apart=8, part=.6):
    """The fastest moments of a clip, at least so many frames apart and not much slower than the fastest of all."""
    out = []
    for i in np.argsort(-speed):
        if speed[i] < part * speed.max():
            break
        if all(abs(i - j) >= apart for j in out):
            out.append(int(i))
    return sorted(out)


def judge(at, ways, lines, sides, hits, frames, point=False, around=3, most=25.0):
    """at: which weapon. ways, lines (n,3), sides (k,n,3) at frames (n,). -> one row a hit."""
    deg, step, rows = lead(ways, lines, sides, point), np.linalg.norm(ways, axis=-1), []
    where = {int(f): i for i, f in enumerate(frames)}
    for h in hits:
        if h not in where:
            rows.append(dict(object=at, hit=h, why="outside the scene's frames", ok=False))
            continue
        i = where[h]
        see = list(range(max(0, i - around), min(len(frames), i + around + 1)))
        come = max(range(max(0, i - 2), i + 1), key=lambda j: step[j])                   # its fastest step on the way in
        if step[come] < STILL * step.max():
            rows.append(dict(object=at, hit=h, why="the weapon stands still here", ok=False))
            continue
        runs = [j for j in see if step[j] >= SLOW * step[come] and (j <= come or ways[j] @ ways[come] > 0)]     # not standing, not on its way back
        near = [j for j in runs if abs(j - i) <= 1] or [max(j for j in runs if j <= i)]
        worst = max(near, key=lambda j: deg[j])
        row = dict(object=at, hit=h, degrees={int(frames[j]): round(float(deg[j]), 1) for j in runs}, worst=round(float(deg[worst]), 1), ok=bool(deg[worst] <= most))
        if not row["ok"]:
            slid = np.linalg.norm(across(ways[worst], lines[worst])) < ALONG * step[worst]
            row["why"] = "it is pushed lengthwise: a stab. Swing it, or allow the point with --point" if slid else "the wrong side leads"
            if not slid:
                row["turn"] = round(turn_needed(ways[worst], lines[worst], sides[:, worst]), 0)
        rows.append(row)
    return rows


def read(argv):
    """--name value and --name=value; a value may begin with a minus."""
    o, i = {"object": []}, 0
    while i < len(argv):
        k = argv[i].lstrip("-")
        if "=" in k:
            k, v = k.split("=", 1)
        elif k in ("point", "only-print"):
            v = True
        else:
            i += 1
            v = argv[i]
        o["object"].append(v) if k == "object" else o.__setitem__(k, v)
        i += 1
    return o


def main():
    import bpy
    o = read(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    sc = bpy.context.scene
    names = o["object"] or [x.name for x in sc.objects if x.name.lower() in ("sword", "weapon")]
    if not names:
        raise SystemExit("name the weapon: --object NAME. In the file: " + ", ".join(x.name for x in sc.objects if x.type == "MESH"))
    missing = [n for n in names if n not in sc.objects]
    if missing:
        raise SystemExit(f"not in the file: {missing}. In the file: " + ", ".join(x.name for x in sc.objects if x.type in ("MESH", "EMPTY")))
    tip, sides = axis(o.get("tip", "-Y")), [axis(a) for a in o.get("sides", "-Z").split(",")]
    frames, around, most = np.arange(sc.frame_start, sc.frame_end + 1), int(o.get("round", 3)), float(o.get("most", 25))
    far = {}
    for n in names:                                     # how long it is from its origin to its far end, in its own units
        ob = sc.objects[n]
        pts = [np.array(c) @ tip for x in [ob] + list(ob.children_recursive) if x.type == "MESH" for c in (ob.matrix_world.inverted() @ x.matrix_world @ v.co for v in x.data.vertices)]
        far[n] = max(pts) if pts else 1.0

    def stand(t):
        sc.frame_set(int(np.floor(t)), subframe=float(t - np.floor(t)))
        dg, out = bpy.context.evaluated_depsgraph_get(), {}
        for n in names:
            M = np.array(sc.objects[n].evaluated_get(dg).matrix_world)
            place = M[:3, :3] @ (tip * far[n] * float(o.get("at", .85))) + M[:3, 3]
            out[n] = (place, unit(M[:3, :3] @ tip), [unit(M[:3, :3] @ s) for s in sides])
        return out

    rows, on, off, mid = [], [], [], []
    for f in frames:                                    # half a frame before and after: the way through the frame itself
        a, m, b = stand(f - .5), stand(f), stand(f + .5)
        off.append({n: b[n][0] - a[n][0] for n in names}), mid.append(m)
    for n in names:
        ways, lines = np.array([x[n] for x in off]), np.array([x[n][1] for x in mid])
        S = np.array([[x[n][2][k] for x in mid] for k in range(len(sides))])
        hits = [int(h) for h in o["hits"].split(",")] if "hits" in o else [int(frames[i]) for i in fastest(np.linalg.norm(ways, axis=-1))]
        if "hits" not in o:
            print(f"{n}: no --hits given, its fastest moments are {hits}")
        rows += judge(n, ways, lines, S, hits, frames, bool(o.get("point")), around, most)
    for r in rows:
        print(f"{r['object']}, hit {r['hit']}: " + ("fine" if r["ok"] else "NOT RIGHT, " + r["why"]) + (f", {r['worst']} degrees" if "worst" in r else "")
              + (f". Turn it by {r['turn']:+.0f} degrees about its own line (right hand, thumb to the tip)" if "turn" in r else "")
              + ("   " + "  ".join(f"{k}:{v:.0f}" for k, v in r["degrees"].items()) if "degrees" in r else ""))
    if "json" in o:
        open(o["json"], "w", encoding="utf-8").write(json.dumps(rows, indent=1))
    bad = [r for r in rows if not r["ok"]]
    print(f"strike_side: {len(rows)} hits, {len(bad)} with the wrong side" if rows else "strike_side: no hit looked at")
    if (bad or not rows) and not o.get("only-print"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
