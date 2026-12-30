"""Few keys instead of one on every frame, so a person can edit the curves again.

    blender -b --factory-startup take.blend --python-exit-code 1 -P thin_keys.py -- thin.blend [options]

    --rig NAME        only this object (repeat for more). Without it: every object that has keys
    --end 0.5         how far any joint, or the far end of a weapon in the hand, may be off in the end: hundredths of the body's height
    --turn 1.5        and a single joint by itself at most so many degrees
    --keep 24,61      frames that keep a key whatever happens: contacts, the first and the last frame of a hold
    --loop            the last frame is the first one again: one slope through the seam, or the loop halts there for a moment
    --json out.json   the numbers as data

A joint near the hips is held tighter than a wrist, because everything hangs on it. Keys are added where the curve is furthest off, never spread evenly.
The curves are also held halfway between the frames: fitted to whole frames only, a curve may run flat, steep, flat from one to the next. No still picture
shows that. Motion blur does, and so does an engine that plays the clip at another frame rate.

The old action stays in the file with a fake user, and the new one is called like it with " - few keys" behind. take.blend itself is never written to.
It then compares old and new on every frame and halfway between, and ends with exit code 1 when they are further apart than --end. Run twitch_check.py
on the result all the same. Curves that jump on purpose (constant interpolation) are copied as they are."""
import json
import os
import sys

import numpy as np

HALF = 2.0           # halfway between two frames the curve may be this many times as far off as on a frame
PULL = 1e-3          # how hard a slope is held to what the frames round it show, where nothing else settles it


def slopes(y, sharp=(), loop=False):
    """How steep y (n,d) runs into and out of every frame, as the frames beside it show. sharp: frames where it breaks. loop: the last frame is the first again."""
    n = len(y)
    if n == 2:
        s = np.repeat(y[1:] - y[:1], 2, 0)
        return s, s.copy()
    s = np.empty_like(y)
    s[1:-1] = (y[2:] - y[:-2]) / 2
    if loop:
        s[0] = s[-1] = (y[1] - y[-2]) / 2
    else:
        s[0], s[-1] = (-3 * y[0] + 4 * y[1] - y[2]) / 2, (3 * y[-1] - 4 * y[-2] + y[-3]) / 2
    i, o = s.copy(), s.copy()
    for k in sharp:
        if 0 < k < n - 1:
            i[k], o[k] = y[k] - y[k - 1], y[k + 1] - y[k]
    return i, o


def chain(D, E, R, a, b, loop):
    """Solves for the slopes. Every piece ties only the slope it leaves with (a) to the one it arrives with (b), so they hang together like a chain and one walk
    there and back does it, however long the clip is. D: the diagonal, E: what ties each piece's two slopes, R: the right side, one row a slope."""
    D, R, m = D.copy(), R.copy(), len(E)
    if loop:                                              # the chain closes in slope 0: that one is set aside, the others are solved with and without it
        if m == 1:
            X = R / D[:, None]
            X[0] = R[0] / (D[0] + 2 * E[0])
            return X
        c = np.zeros((len(D), 1))
        c[b[0]] += E[0]
        c[a[-1]] += E[-1]
        d0, r0, R, walk = D[0], R[0].copy(), np.concatenate([R, c], 1), range(1, m - 1)
    else:
        walk = range(m)
    f = np.zeros(m)
    for j in walk:
        f[j] = E[j] / D[a[j]]
        D[b[j]] -= f[j] * E[j]
        R[b[j]] -= f[j] * R[a[j]]
    X = R / D[:, None]
    for j in reversed(walk):
        X[a[j]] -= f[j] * X[b[j]]
    if loop:
        x0 = (r0 - c[1:, 0] @ X[1:, :-1]) / (d0 - c[1:, 0] @ X[1:, -1])
        X = X[:, :-1] - X[:, -1:] * x0
        X[0] = x0
    return X


def fit(y, start, tol, sharp=(), loop=False):
    """Cubic pieces with handles at a third of the gap through y (n,d), one value a frame. start: frames that must have a key.
    -> the frames with a key, their values, the slopes arriving and leaving, a frame."""
    n, d = y.shape
    K = sorted({0, n - 1, *[int(k) for k in start if 0 < k < n - 1]})
    if np.abs(y - y[:1]).max() < tol * .2:
        return np.array([0]), y[:1], np.zeros((1, d)), np.zeros((1, d))
    si, so = slopes(y, sharp, loop)
    x = np.arange(2 * n - 1) / 2                          # the frames and the moments halfway between them
    Y = np.empty((2 * n - 1, d))
    Y[::2] = y
    Y[1::2] = (y[:-1] + y[1:]) / 2 + (so[:-1] - si[1:]) / 8
    w = np.where(np.arange(2 * n - 1) % 2, 1 / HALF, 1.0)[:, None]
    while True:
        k, m = np.array(K), len(K)
        seg = np.clip(np.searchsorted(k, x, side="right") - 1, 0, m - 2)
        h = (k[seg + 1] - k[seg]).astype(float)
        u = (x - k[seg]) / h
        H = np.stack([2 * u ** 3 - 3 * u ** 2 + 1, (u ** 3 - 2 * u ** 2 + u) * h, -2 * u ** 3 + 3 * u ** 2, (u ** 3 - u ** 2) * h], 1)
        V, out, into, P = y[k], np.arange(m), np.arange(m), [so[j] for j in K]
        for j in range(m):                                # one slope a key; a key where the way breaks gets two
            if K[j] in sharp and 0 < j < m - 1:
                into[j] = len(P)
                P.append(si[K[j]])
        P = np.array(P)
        if loop:
            into[m - 1] = 0
        a, b, q = out[seg], into[seg + 1], len(P)
        rest = Y - H[:, 0:1] * V[seg] - H[:, 2:3] * V[seg + 1]
        l, r, g = H[:, 1] * w[:, 0], H[:, 3] * w[:, 0], (rest - H[:, 1:2] * P[a] - H[:, 3:4] * P[b]) * w
        S = P + chain(np.bincount(a, l * l, q) + np.bincount(b, r * r, q) + PULL, np.bincount(seg, l * r, m - 1),
                      np.stack([np.bincount(a, l * g[:, c], q) + np.bincount(b, r * g[:, c], q) for c in range(d)], 1), out[:-1], into[1:], loop)
        e = (np.abs(H[:, 1:2] * S[a] + H[:, 3:4] * S[b] - rest) * w).max(1)
        if e.max() <= tol or m >= n:
            return k, V, S[into], S[out]
        new = []                                          # one more key in every gap that is off, on the frame at or beside its worst moment
        for j in range(m - 1):
            a, b = K[j], K[j + 1]
            q = e[2 * a + 1:2 * b]
            if q.max() <= tol:
                continue
            if b - a < 2:                                 # two keys side by side: only their slopes can be off, bound by the pieces beside them
                new += [v for v in (a - 1, b + 1) if 0 < v < n - 1 and v not in K]
                continue
            t = a + (1 + int(np.argmax(q))) / 2
            c = [int(t)] if t == int(t) else [int(t), int(t) + 1]
            new.append(max((v for v in c if a < v < b), key=lambda v: e[2 * v]))
        if not new:
            return k, V, S[into], S[out]
        K = sorted({*K, *new})


def at(k, V, into, out, x):
    """The curve of fit() at the moments x."""
    if len(k) == 1:
        return np.repeat(V[:1], len(x), 0)
    s = np.clip(np.searchsorted(k, x, side="right") - 1, 0, len(k) - 2)
    h = (k[s + 1] - k[s]).astype(float)
    u = ((x - k[s]) / h)[:, None]
    h = h[:, None]
    return (2 * u ** 3 - 3 * u ** 2 + 1) * V[s] + (u ** 3 - 2 * u ** 2 + u) * h * out[s] + (-2 * u ** 3 + 3 * u ** 2) * V[s + 1] + (u ** 3 - u ** 2) * h * into[s + 1]


def one_way(q):
    """q (n,4): the same turns without jumps of sign, so that a curve can run through them."""
    f = np.sign(np.sum(q[1:] * q[:-1], 1))
    f[f == 0] = 1
    return q * np.concatenate([[1.0], np.cumprod(f)])[:, None]


def judged(n):
    """Which of n moments (frames and halves in turn) count when old and new are compared. The halves in the first and the last interval don't: with a key on
    every frame Blender lays the handles of the two end keys flat, so a move that is under way there has a kink in the old file, and following it is no aim."""
    m = np.ones(n)
    if n > 6:
        m[[1, -2]] = 0
    return m


def main():
    import bpy
    from bpy_extras import anim_utils
    from mathutils import Vector
    argv, o, i = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [], {"rig": []}, 0
    while i < len(argv):
        k = argv[i].lstrip("-")
        if not argv[i].startswith("--"):
            o["out"] = argv[i]
        elif k == "loop":
            o[k] = True
        else:
            i += 1
            o[k].append(argv[i]) if k == "rig" else o.__setitem__(k, argv[i])
        i += 1
    if "out" not in o:
        raise SystemExit("name the new file: -- thin.blend")
    if os.path.abspath(o["out"]) == os.path.abspath(bpy.data.filepath):
        raise SystemExit("the new file needs another name than the old one")
    sc = bpy.context.scene
    keyed = [x for x in sc.objects if x.animation_data and x.animation_data.action and x.animation_data.action_slot]
    things = [x for x in keyed if x.name in o["rig"]] if o["rig"] else keyed
    if not things or len(things) < len(set(o["rig"])):
        raise SystemExit(f"no keys found on {o['rig'] or 'anything'}. With keys in this file: " + ", ".join(x.name for x in keyed))
    rigs = [x for x in sc.objects if x.type == "ARMATURE"]
    tall = lambda a: max(np.ptp([(a.matrix_world @ p)[c] for b in a.data.bones for p in (b.head_local, b.tail_local)]) for c in range(3))
    height = max([tall(a) for a in rigs] or [max(x.dimensions) for x in things])
    end, turn, keep = float(o.get("end", .5)) / 100 * height, np.radians(float(o.get("turn", 1.5))), [int(x) for x in o.get("keep", "").split(",") if x]
    first, last = sc.frame_start, sc.frame_end
    frames = np.arange(first, last + 1)

    def hung(a):
        """What hangs on a rig's bones without being its body: {object: bone}."""
        return {x: x.parent_bone for x in sc.objects if x.parent == a and x.parent_type == "BONE" and x.parent_bone in a.data.bones and x.type == "MESH"}

    def reach(a):
        """How far the furthest thing that hangs on each bone is from it, in the world's units."""
        size, tips = float(np.mean(a.matrix_world.to_scale())), {b.name: [b.head_local, b.tail_local] for b in a.data.bones}
        for x, b in hung(a).items():
            to_rest = a.data.bones[b].matrix_local @ a.pose.bones[b].matrix.inverted() @ a.matrix_world.inverted() @ x.matrix_world
            tips[b] = tips[b] + [to_rest @ Vector(c) for c in x.bound_box]
        return {b.name: max((p - b.head_local).length for c in [b] + list(b.children_recursive) for p in tips[c.name]) * size for b in a.data.bones}

    def places():
        """Everything the eye follows, on every frame and halfway between: (moments, points, 3)."""
        out = []
        for t in np.arange(first, last + .25, .5):
            sc.frame_set(int(np.floor(t)), subframe=float(t - np.floor(t)))
            dg, row = bpy.context.evaluated_depsgraph_get(), []
            for x in things:
                e = x.evaluated_get(dg)
                if x.type == "ARMATURE":
                    row += [e.matrix_world @ p for b in e.pose.bones for p in (b.head, b.tail)]
                    row += [h.evaluated_get(dg).matrix_world @ Vector(c) for h in hung(x) for c in h.bound_box]
                else:
                    row += [e.matrix_world @ Vector(c) for c in x.bound_box]
            out.append([tuple(p) for p in row])
        return np.array(out, float)

    before, old, levers = places(), {x: (x.animation_data.action, x.animation_data.action_slot) for x in things}, {x: reach(x) if x.type == "ARMATURE" else {} for x in things}

    def write(x, tight):
        """A new action for x, its curves fitted. -> (keys before, keys after)."""
        was, slot = old[x]
        a = bpy.data.actions.new(was.name + " - few keys")
        s = a.slots.new(id_type=x.id_type, name=x.name)
        bag, had, has, paths = a.layers.new("Keys").strips.new(type="KEYFRAME").channelbag(s, ensure=True), 0, 0, {}
        for f in anim_utils.action_get_channelbag_for_slot(was, slot).fcurves:
            paths.setdefault(f.data_path, []).append(f)
        for path, F in paths.items():
            had += sum(len(f.keyframe_points) for f in F)
            bone = path.split('"')[1] if path.startswith("pose.bones[") else None
            steps = all(p.interpolation == "CONSTANT" for f in F for p in f.keyframe_points)
            y = np.array([[f.evaluate(float(t)) for f in F] for t in frames])
            if path.endswith("rotation_quaternion") and len(F) == 4:
                y, tol = one_way(y), min(turn, .5 * end / max(levers[x].get(bone, height), 1e-6)) / 2
            elif "rotation" in path:
                tol = min(turn, .5 * end / max(levers[x].get(bone, height), 1e-6))
            elif path.endswith("location"):
                tol = .5 * end / (float(np.mean(x.matrix_world.to_scale())) if bone else 1.0)
            else:
                tol = .002 * max(1.0, np.abs(y).max())
            if not steps:
                k, V, into, out = fit(y, [f - first for f in keep], tol * tight, loop=bool(o.get("loop")))
                gap = np.diff(k).astype(float)
                left, right = np.concatenate([[1.0], gap]) / 3, np.concatenate([gap, [1.0]]) / 3
            for c, f in enumerate(F):
                g = bag.fcurves.new(path, index=f.array_index, group_name=f.group.name if f.group else "")
                p = g.keyframe_points
                if steps:
                    for q in f.keyframe_points:
                        p.insert(q.co[0], q.co[1]).interpolation = "CONSTANT"
                else:
                    p.add(len(k))
                    p.foreach_set("co", np.stack([k + first, V[:, c]], 1).ravel())
                    for q in p:
                        q.interpolation, q.handle_left_type, q.handle_right_type = "BEZIER", "FREE", "FREE"
                    p.foreach_set("handle_left", np.stack([k + first - left, V[:, c] - left * into[:, c]], 1).ravel())
                    p.foreach_set("handle_right", np.stack([k + first + right, V[:, c] + right * out[:, c]], 1).ravel())
                    g.update()
                has += len(p)
        was.use_fake_user = True
        x.animation_data.action, x.animation_data.action_slot = a, s
        return had, has

    tight = 1.0
    for go in range(6):
        for x in things:                                  # what an earlier, looser try wrote goes again
            a = x.animation_data.action
            if a != old[x][0]:
                x.animation_data.action = None
                bpy.data.actions.remove(a)
        count = {x.name: write(x, tight) for x in things}
        d = np.linalg.norm(places() - before, axis=-1) * judged(len(before))[:, None]
        if d.max() <= end:
            break
        tight *= max(.35, .8 * end / d.max())
    off = d / height * 100
    m = int(off.max(1).argmax())
    for n, (had, has) in count.items():
        print(f"{n}: {had} keys before, {has} now")
    print(f"thin_keys: furthest off {off.max():.2f} hundredths of the height, at frame {first + m / 2:g}" + ("" if d.max() <= end else ": MORE than --end allows"))
    if "json" in o:
        open(o["json"], "w", encoding="utf-8").write(json.dumps(dict(keys=count, off=round(float(off.max()), 3), at=first + m / 2), indent=1))
    sc.frame_set(first)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(o["out"]), copy=True)
    if d.max() > end:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
