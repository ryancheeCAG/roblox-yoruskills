"""What goes through what? The blade through a body, an arm through a chest, one fighter through the other, a foot through the floor.

    blender -b --factory-startup take.blend --python-exit-code 1 -P through_check.py -- [options]

    --weapon Sword=RightHand        a weapon and what holds it, by the bones' names (Sword=LeftHand,RightHand). Repeat for more. Without =... every part counts
    --deep 0.04                     how deep two parts may be in each other, in parts of the body's height. Twice that for a hand and its upper arm, a foot and its thigh
    --blade 0.015                   the same for a weapon in a part: nearly nothing
    --floor 0.0                     how high the floor is; --floor none leaves it out
    --skip RightHand/Head           a pair that is meant to touch: a fist on a jaw, a hand on a scabbard (repeat)
    --step 0.5                      how finely it looks, in frames. A fast blade is through an arm and out again between two of them
    --json out.json                 the numbers as data
    --only-print                    never fail

Every part is taken as a box: exact for Roblox's bodies and near enough for a mannequin's limbs. So check the plain body. Hair, a coat and wide trousers would make the
boxes too big: look at those. All bodies in the file are checked against themselves and against each other, every weapon against all of them. Left out, because nobody sees it:
two parts with a joint between them, they always share a corner (human_limits.py says whether the joint bends too far); the lower end of a shin or a forearm under the floor,
it dips there inside the shoe or the hand; the pommel in the arm that holds the weapon.

It ends with exit code 1 when something is found. It changes nothing."""
import json
import sys

import numpy as np


def push(Ca, Ra, ha, Cb, Rb, hb):
    """Two boxes over n moments: middles (n,3), turns (n,3,3), half sizes (3,). -> (n,) how far one has to be pushed to be free of the other; under 0: how far apart they are at least."""
    D, best = Cb - Ca, np.full(len(Ca), np.inf)
    lines = [Ra[:, :, i] for i in range(3)] + [Rb[:, :, i] for i in range(3)] + [np.cross(Ra[:, :, i], Rb[:, :, j]) for i in range(3) for j in range(3)]
    for L in lines:
        size = np.linalg.norm(L, axis=1)
        ok = size > 1e-4                                                        # two edges that run alike give no line of their own
        L = L / np.maximum(size, 1e-9)[:, None]
        reach = (np.abs(np.einsum("nij,ni->nj", Ra, L)) * ha).sum(1) + (np.abs(np.einsum("nij,ni->nj", Rb, L)) * hb).sum(1)
        best = np.where(ok, np.minimum(best, reach - np.abs((D * L).sum(1))), best)
    return best


def inside(P, C, R, h):
    """Points P (n,k,3) in a box over n moments. -> (n,) how deep the deepest one is, and which one it is; under 0: all outside."""
    q = h - np.abs(np.einsum("nij,nki->nkj", R, P - C[:, None]))
    d = q.min(2)
    k = d.argmax(1)
    return d[np.arange(len(d)), k], k


def skin(V, T, gap):
    """Points all over a surface, none further than gap from the next."""
    out = [V]
    for a, b, c in V[T]:
        n = int(np.ceil(max(np.linalg.norm(b - a), np.linalg.norm(c - a), np.linalg.norm(c - b)) / gap))
        if n > 1:
            i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1), indexing="ij")
            k = i + j <= n
            i, j = i[k][:, None] / n, j[k][:, None] / n
            out.append(a + (b - a) * i + (c - a) * j)
    P = np.concatenate(out)
    return P[np.unique(np.round(P / (gap / 2)).astype(int), axis=0, return_index=True)[1]]


def box_of(P, B):
    """The smaller of two boxes round the points: along the body's own axes, or along the bone's (3,3). -> middle, turn, half sizes."""
    out = []
    for R in (np.eye(3), B):
        q = P @ R
        lo, hi = q.min(0), q.max(0)
        out.append((np.prod(hi - lo), R @ ((lo + hi) / 2), R, (hi - lo) / 2))
    return min(out, key=lambda x: x[0])[1:]


def room(up, k, l):
    """How much of --deep two parts of one body get. up: {bone: its parent}. -> None: they share a joint; 2: the two ends of one limb, a hand and its upper arm, a foot and
    its thigh; 1: all others. A forearm in the chest and a shin in the hips are others: there the bone two joints up is the trunk, where the limbs part, and it shows."""
    if up.get(k) == l or up.get(l) == k:
        return None
    parts = lambda b: sum(p == b and q in up.values() for q, p in up.items())
    return 2 if any(up.get(up.get(a)) == b and parts(b) < 2 for a, b in ((k, l), (l, k))) else 1


def runs(deep, times, limit):
    """[(first, last, the worst moment, how deep)] of every stretch over the limit."""
    w = np.where(deep > limit)[0]
    return [(float(times[r[0]]), float(times[r[-1]]), float(times[r[deep[r].argmax()]]), float(deep[r].max())) for r in np.split(w, np.where(np.diff(w) > 1)[0] + 1)] if len(w) else []


def read(argv):
    o, i = {"weapon": [], "skip": []}, 0
    while i < len(argv):
        k = argv[i].lstrip("-")
        if k == "only-print":
            o[k] = True
        else:
            i += 1
            o[k].append(argv[i]) if k in ("weapon", "skip") else o.__setitem__(k, argv[i])
        i += 1
    return o


def main():
    import os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import bpy
    from body_points import meshes_of, rest_points
    o = read(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    sc = bpy.context.scene
    arms = {}
    held = {(w.split("=")[0]): (w.split("=") + [""])[1].split(",") for w in o["weapon"]}
    missing = [w for w in held if w not in sc.objects]
    if missing:
        raise SystemExit(f"not in the file: {missing}. In the file: " + ", ".join(x.name for x in sc.objects if x.type in ("MESH", "EMPTY")))
    arsenal = {x.name for w in held for x in [sc.objects[w], *sc.objects[w].children_recursive]}
    for a in (x for x in sc.objects if x.type == "ARMATURE" and x.animation_data and x.animation_data.action):
        parts = {}
        for m in meshes_of(a):
            for k, v in (rest_points(m, a).items() if m.name not in arsenal else ()):
                parts.setdefault(k, []).append(v)
        if len(parts) > 3:
            arms[a.name] = {k: box_of(np.concatenate(v), np.array(a.data.bones[k].matrix_local.to_3x3().normalized())) for k, v in parts.items()}
    if not arms:
        raise SystemExit("no body with a move of its own in this file")
    times = np.arange(sc.frame_start, sc.frame_end + 1e-6, float(o.get("step", .5)))
    size, weapons = {}, {}
    for w in held:
        W, V, T, n = np.array(sc.objects[w].matrix_world), [], [], 0
        for m in (x for x in [sc.objects[w], *sc.objects[w].children_recursive] if x.type == "MESH"):
            K = np.linalg.inv(W) @ np.array(m.matrix_world)
            v = np.array([p.co for p in m.data.vertices])
            m.data.calc_loop_triangles()
            V.append(v @ K[:3, :3].T + K[:3, 3]), T.append(np.array([t.vertices for t in m.data.loop_triangles]) + n)
            n += len(v)
        V, T = np.concatenate(V), np.concatenate(T)
        weapons[w] = skin(V, T, np.ptp(V, axis=0).max() / 60)
    place, way = {(a, k): ([], []) for a in arms for k in arms[a]}, {w: [] for w in held}
    for t in times:
        sc.frame_set(int(np.floor(t)), subframe=float(t - np.floor(t)))
        dg = bpy.context.evaluated_depsgraph_get()
        for a in arms:
            arm = sc.objects[a].evaluated_get(dg)
            M = np.array(arm.matrix_world)
            size[a] = np.cbrt(abs(np.linalg.det(M[:3, :3])))
            for k, (c, R, h) in arms[a].items():
                K = M @ np.array(arm.pose.bones[k].matrix) @ np.linalg.inv(np.array(arm.data.bones[k].matrix_local))
                place[a, k][0].append(K[:3, :3] @ c + K[:3, 3])
                place[a, k][1].append(K[:3, :3] @ R / size[a])
        for w in held:
            K = np.array(sc.objects[w].evaluated_get(dg).matrix_world)
            way[w].append(weapons[w] @ K[:3, :3].T + K[:3, 3])
    place = {k: (np.array(c), np.array(r)) for k, (c, r) in place.items()}
    half = {(a, k): arms[a][k][2] * size[a] for a in arms for k in arms[a]}
    tall = {}
    for a in arms:
        z = [c[2] + s * abs(R[2]) @ h for c, R, h in arms[a].values() for s in (-1, 1)]
        tall[a] = (max(z) - min(z)) * size[a]
    height = float(np.mean(list(tall.values())))
    up = {a: {b.name: b.parent and b.parent.name for b in sc.objects[a].data.bones} for a in arms}
    free = {frozenset(s.split("/")) for s in o["skip"]}
    deep, blade, found, keys = float(o.get("deep", .04)), float(o.get("blade", .015)), [], list(place)
    who = lambda a, k: f"{a} {k}" if len(arms) > 1 else k

    def tell(what, d, limit):
        for first, last, at, x in runs(d, times, limit * height):
            found.append(dict(what=what, first=first, last=last, at=at, deep=round(x / height, 4)))
    for i, (a, k) in enumerate(keys):
        for b, l in keys[i + 1:]:
            much = room(up[a], k, l) if a == b else 1
            if frozenset((k, l)) in free or not much:
                continue
            tell(f"{who(a, k)} in {who(b, l)}", push(*place[a, k], half[a, k], *place[b, l], half[b, l]), deep * much)
        if o.get("floor", "0") != "none":
            c, R = place[a, k]
            low = c[:, 2] - (np.abs(R[:, 2]) * half[a, k]).sum(1)
            if any(q.name in arms[a] for q in sc.objects[a].data.bones[k].children):            # only the end where it hangs, a knee or an elbow
                c0, R0, h = arms[a][k]
                line = R0.T @ (np.array(sc.objects[a].data.bones[k].head_local) - c0) / h
                i = int(np.abs(line).argmax())
                low = c[:, 2] + R[:, 2, i] * np.sign(line[i]) * half[a, k][i] - (np.abs(np.delete(R[:, 2], i, 1)) * np.delete(half[a, k], i)).sum(1)
            tell(f"{who(a, k)} in the floor", float(o.get("floor", 0)) - low, blade)
    for w, P in way.items():
        P = np.array(P)
        grip = [(a, k) for a, k in keys if k in held[w] and np.linalg.norm(place[a, k][0] - P.mean(1), axis=1).min() < np.ptp(weapons[w], axis=0).max()]
        for a, k in keys:
            if (a, k) in grip or frozenset((w, k)) in free:
                continue
            Q = P
            for b, g in grip:                                           # what is still in the fist, or sticks out behind it, doesn't count for the arm of that fist
                if a == b and k in [q.name for q in sc.objects[a].data.bones[g].parent_recursive]:
                    near = np.linalg.norm(P - place[b, g][0][:, None], axis=2) < 1.1 * np.linalg.norm(half[b, g])
                    Q = np.where(near[..., None], 1e6, Q)
            tell(f"{w} in {who(a, k)}", inside(Q, *place[a, k], half[a, k])[0], blade)
        if o.get("floor", "0") != "none":
            tell(f"{w} in the floor", float(o.get("floor", 0)) - P[:, :, 2].min(1), blade)
    for r in sorted(found, key=lambda r: -r["deep"]):
        print(f"THROUGH: {r['what']}, {r['deep'] * 100:.1f} hundredths of the body's height ({r['deep'] * height:.2f} units) at {r['at']:g} ({r['first']:g} to {r['last']:g})")
    print(f"through_check: {len(times)} moments, {len(arms)} bodies, {len(held)} weapons: " + (f"{len(found)} places where one thing is in another" if found else "nothing goes through anything"))
    if o.get("json"):
        json.dump(found, open(o["json"], "w", encoding="utf-8"), indent=1)
    if found and not o.get("only-print"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
