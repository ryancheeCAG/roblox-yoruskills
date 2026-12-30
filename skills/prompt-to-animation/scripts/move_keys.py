"""Step 5, what lies between the drawn poses: hips, chest, head, hands, elbows, feet and blade each get keys of their own at their own times, in the words
of a body. Out come every frame's joints for pose_from_points.py. Runs without Blender. Write one small Python file for each body of the move:

    import sys; sys.path.insert(0, "<this folder>")
    from move_keys import Move
    m = Move("pictures/joints.json", 208)                 the body at rest (first_pictures.py), how many frames; 60 a second
    m.poses("sheet.poses.json")                           the drawn poses as numbers (write_poses.py --read), to be called by their number
    m.pose(60, "3", at=(0, .7))                           drawn pose 3 at frame 60, the point under the hips there. Anything may be said over: chest=(-90, 4, 0).
                                                          but="feet blade" leaves these parts of the drawing out, only="arms" takes nothing else
    m.body(98, chest=(-104, -4, -10), height=.76)         single parts at any frame: hips, chest, head, at, height
    m.arm("R", 113, (-100, -40, .9), (.6, .2, -.8))       hand: compass, height, reach from the shoulder; elbow: out, ahead, up as the chest sees it.
                                                          chest=True: the compass counts from where the chest looks, for an arm that is only carried along
    m.blade(98, (-140, -10))                              where the weapon's far end points; edge=(compass, height) if the cutting side matters there
    m.cut([(104, -200), (120, 0), (130, 150)], lean=34, ahead=(0, 0), arm=[(104, -150, .9), (120, 0, 1)])
                                                          the far end on one flat plane, cutting side first: (frame, degrees past the middle; + = to the body's
                                                          left). lean: how much the plane rises to the left. arm: hand on the same plane, its own degrees, reach.
                                                          over=(121, 129): past the target the hand turns over, the cutting side need not lead any more
    m.stand("L", 0, 45, (x, y, turn), land="heel", leave=55, keys=[(30, 10, 20)])
                                                          a foot on its spot from the frame it touches to the frame it leaves. land: heel, toe, flat, or how
                                                          high the heel stays; leave: how high it is at the end; keys: (frame, turn, heel up); slide=[(f, x, y)].
                                                          The step from one stand to the next is written for you: m.step("L", 45, up=.3, out=.2) if it should
                                                          go higher, or further out to its own side so that it passes the other knee
    m.leg("L", 190, (0, 40, .9), (0, 60))                 a leg in the air on its way to no stand: compass, height, reach from the hip; where the toes point
    m.knee("L", 120, (.2, 1, 0))                          where the knee points as the hips see it. Left out: with the toes
    m.air(177, 207)                                       the hips fall freely between these frames
    m.late(head=2, handL=3)                               parts that follow so many frames behind the others
    m.save("cut")                                         cut.joints.json and cut.plan.json; says what doesn't fit

Degrees: compass 0 = ahead (-Y), + to the body's left; height + up. at, spots and steps in the file's own units; height in hip heights (1 = standing).
Between two keys everything moves in one curve that never runs past a key, and two equal keys hold still. A hold that lives needs keys that differ a little."""
import json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from write_poses import AHEAD, axes, bend, compass, orth, planted, rest, solve, span, turned, unit, way

SIDE = dict(L=1.0, R=-1.0)


class Curve:
    """Keys of one thing. It passes through every key, never beyond, and is smooth where it goes on in the same direction."""

    def __init__(s, turns=0):
        s.k, s.turns = {}, turns                                       # turns: how many of the first numbers are compass angles

    def key(s, t, v):
        s.k[float(t)] = np.atleast_1d(np.asarray(v, float))

    def done(s):
        t = np.array(sorted(s.k))
        v = np.array([s.k[q] for q in t])
        for c in range(s.turns):
            v[:, c] = np.degrees(np.unwrap(np.radians(v[:, c])))
        n, m = len(t), np.zeros_like(v)
        if n > 1:
            h, d = np.diff(t), np.diff(v, axis=0) / np.diff(t)[:, None]
            for i in range(1, n - 1):
                a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
                go = d[i - 1] * d[i] > 0
                m[i][go] = (a + b) / (a / d[i - 1][go] + b / d[i][go])
        s.t, s.v, s.m = t, v, m
        return s

    def at(s, x):
        if x <= s.t[0] or len(s.t) == 1:
            return s.v[0].copy()
        if x >= s.t[-1]:
            return s.v[-1].copy()
        i = int(np.searchsorted(s.t, x, side="right") - 1)
        h = s.t[i + 1] - s.t[i]
        u = (x - s.t[i]) / h
        return (2 * u ** 3 - 3 * u ** 2 + 1) * s.v[i] + (u ** 3 - 2 * u ** 2 + u) * h * s.m[i] + (3 * u ** 2 - 2 * u ** 3) * s.v[i + 1] + (u ** 3 - u ** 2) * h * s.m[i + 1]


def soft(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


class Move:
    def __init__(s, at_rest, frames, fps=60):
        s.S, s.n, s.fps = rest(at_rest), int(frames), fps
        s.u = float(s.S["hips"][2])
        s.arms = {x: span(s.S["elbow" + x] - s.S["shoulder" + x], s.S["wrist" + x] - s.S["elbow" + x]) for x in "LR"}
        s.legs = {x: np.linalg.norm(s.S["knee" + x] - s.S["hip" + x]) + np.linalg.norm(s.S["ankle" + x] - s.S["knee" + x]) for x in "LR"}
        s.c, s.D = {}, {}                                              # the curves; the drawn poses
        s.st, s.how, s.flights, s.lag, s.cuts, s.shakes = dict(L=[], R=[]), {}, [], {}, [], []

    def _key(s, name, t, v, turns=0):
        s.c.setdefault(name, Curve(turns)).key(t, v)

    # ---- what a move file says
    def poses(s, file):
        s.D = json.load(open(file, encoding="utf-8")) if isinstance(file, str) else file
        return s.D

    def pose(s, f, cell, at=None, but="", only="", **over):
        c = {**s.D[cell], **over}
        use = lambda part: (not only or part in only.split() or any(k in over for k in s._names(part))) and (part not in but.split() or any(k in over for k in s._names(part)))
        if use("body"):
            s.body(f, **{k: c[k] for k in ("hips", "chest", "head", "height") if k in c})
        if at is not None:
            s.body(f, at=at)
        for x in "LR":
            if use("arms") and use("arm" + x) and "hand" + x in c:
                s.arm(x, f, c["hand" + x], c.get("elbow" + x))
            if use("feet") and "leg" + x in c:
                s.leg(x, f, c["leg" + x], c.get("toes" + x, (c["leg" + x][0], c["leg" + x][1] + 60)))
            if use("knees") and "knee" + x in c:
                s.knee(x, f, c["knee" + x])
        if use("blade") and "blade" in c:
            s.blade(f, c["blade"], c.get("edge"))

    def _names(s, part):
        return dict(body=("hips", "chest", "head", "height"), arms=("handL", "handR"), armL=("handL",), armR=("handR",), feet=("legL", "legR"), knees=("kneeL", "kneeR"), blade=("blade",)).get(part, ())

    def spot(s, x, cell, at, turn=0):
        """Where a foot was drawn when the point under the hips is at `at`: m.stand("L", 0, 40, m.spot("L", "3", (0, .7)))."""
        a, b, t, *_ = s.D[cell]["foot" + x]
        return at[0] + a * s.u, at[1] + b * s.u, t + turn

    def body(s, f, hips=None, chest=None, head=None, at=None, height=None):
        for name, v in (("hips", hips), ("chest", chest), ("head", head)):
            if v is not None:
                s._key(name, f, v, 1)
        if at is not None:
            s._key("at", f, at)
        if height is not None:
            s._key("height", f, height)

    def arm(s, x, f, hand=None, elbow=None, chest=False):
        if hand is not None:
            s._key("hand" + x, f, [*(way(hand[0], hand[1]) * hand[2]), float(chest)])
        if elbow is not None:
            s._key("elbow" + x, f, unit(np.array(elbow, float)))

    def blade(s, f, to, edge=None):
        s._key("blade", f, way(*to))
        s._key("edge", f, [*(way(*edge) if edge is not None else (0, 0, 0)), float(edge is not None)])

    def cut(s, tip, lean=0, ahead=(0, 0), arm=(), hand="R", over=None):
        a, l = way(*ahead), math.radians(lean)
        left = unit(np.cross(np.array([0, 0, 1.0]), a))
        b = left * math.cos(l) + np.cross(a, left) * math.sin(l)
        go, wave = Curve(), Curve()
        for f, d in tip:
            go.key(f, d)
        for f, d, r, *off in arm:
            wave.key(f, [d, r, off[0] if off else 0])
        go.done()
        for f in range(int(min(go.t)), int(max(go.t)) + 1):
            d, e = math.radians(go.at(f)[0]), go.at(f + .5)[0] - go.at(f - .5)[0]
            s._key("blade", f, a * math.cos(d) + b * math.sin(d))
            s._key("edge", f, [*((b * math.cos(d) - a * math.sin(d)) * (1 if e >= 0 else -1)), 1 - soft((f - over[0]) / (over[1] - over[0])) if over else 1.0])
        if arm:
            wave.done()
            for f in range(int(min(wave.t)), int(max(wave.t)) + 1):
                d, r, off = wave.at(f)
                d, off = math.radians(d), math.radians(off)
                s._key("hand" + hand, f, [*((a * math.cos(d) + b * math.sin(d)) * math.cos(off) + np.cross(a, b) * math.sin(off)) * r, 0.0])

    def stand(s, x, f0, f1, spot, land="flat", leave=0, over=9, keys=(), slide=()):
        s.st[x].append(dict(f0=float(f0), f1=float(f1), spot=[float(v) for v in spot], land=land, leave=float(leave), over=over, keys=list(keys), slide=list(slide)))

    def step(s, x, f, up=None, out=0):
        s.how[(x, float(f))] = dict(up=up, out=out)

    def leg(s, x, f, leg, toes):
        s._key("leg" + x, f, way(leg[0], leg[1]) * leg[2])
        s._key("toes" + x, f, way(*toes))

    def knee(s, x, f, to):
        s._key("knee" + x, f, unit(np.array(to, float)))

    def air(s, f0, f1):
        s.flights.append((f0, f1))

    def late(s, **frames):
        s.lag.update(frames)

    def tremble(s, x, f0, f1, degrees=.6):
        """The arm works against something for so long: it shakes a little, never twice the same."""
        s.shakes.append((x, f0, f1, degrees))

    # ---- and what is made of it
    def _get(s, name, t, e=None):
        c = s.c.get(name)
        return c.at(t - s.lag.get(name, 0)) if c else e

    def _standing(s, x, q, t):
        """Its ankle in the world, the foot's turn and how high the heel is while it stands."""
        if "curve" not in q:
            c, over = Curve(1), min(q["over"], .45 * max(q["f1"] - q["f0"], 1))
            come = dict(heel=-20.0, toe=30.0, flat=0.0).get(q["land"], q["land"])
            stay = float(q["land"]) if not isinstance(q["land"], str) else 0.0
            c.key(q["f0"], [q["spot"][2], come if q["f0"] > 0 else stay])
            c.key(q["f0"] + min(6, over), [q["spot"][2], stay])
            for f, turn, heel in q["keys"]:
                c.key(f, [turn, heel])
            if q["leave"] and q["f1"] < s.n - 1:
                last = max([k for k in c.k if k < q["f1"]])
                if q["f1"] - over > last:
                    c.key(q["f1"] - over, c.k[last])
                c.key(q["f1"], [c.k[last][0], q["leave"]])
            q["curve"] = c.done()
            p = q["path"] = Curve()
            p.key(q["f0"], q["spot"][:2])
            for f, a, b in q["slide"]:
                p.key(f, [a, b])
            p.done()
        (turn, heel), spot, (H, p) = q["curve"].at(t), q["path"].at(t), s._hips(t)
        hip = p + H @ (s.S["hip" + x] - s.S["hips"])
        ankle, F = planted(s.S, x, spot, turn, heel)
        if q["leave"] and np.linalg.norm(ankle - hip) > .992 * s.legs[x]:                      # a back foot whose leg gets too long comes up on its toes
            up = next((h for h in np.arange(max(heel, 0), 76, .5) if np.linalg.norm(planted(s.S, x, spot, turn, h)[0] - hip) <= .992 * s.legs[x]), 76)
            heel += (up - heel) * min(1, (t - q["f0"]) / 6)
            ankle, F = planted(s.S, x, spot, turn, heel)
        up = s._folded(x, hip, ankle, F, s._look(x, t, F, H))
        while up > 0 and heel < 70:                                    # and so does one whose shin leans further ahead than an ankle bends
            heel += min(up, 2) + .2
            ankle, F = planted(s.S, x, spot, turn, heel)
            up = s._folded(x, hip, ankle, F, s._look(x, t, F, H))
        return ankle, F, heel

    def _look(s, x, t, F, H):
        """Where the knee points: as said, or with the toes and a little with the hips."""
        k = s._get("knee" + x, t)
        return H @ (k * [SIDE[x], -1, 1]) if k is not None else unit(F @ (s.S["toe" + x] - s.S["ankle" + x]) * [1, 1, .3]) * .7 + H @ AHEAD * .5

    def _foot(s, x, t, hip, H):
        """Ankle in the world, the foot's turn, does it stand."""
        S, st = s.S, sorted(s.st[x], key=lambda q: q["f0"])
        v = S["ankle" + x] - S["toe" + x]
        for q in st:
            if q["f0"] <= t <= q["f1"]:
                return *s._standing(x, q, t)[:2], q
        before, after = [q for q in st if q["f1"] < t], [q for q in st if q["f0"] > t]
        lo, hi = before[-1]["f1"] if before else -1e9, after[0]["f0"] if after else 1e9
        own = [k for k in s.c["leg" + x].k if lo < k < hi] if "leg" + x in s.c else []
        if own:                                                        # said by hand: from the hip joint, joined to the stands on both sides
            ends, L, T = [], Curve(), Curve()
            for q, f in ((before[-1], lo) if before else (None, 0), (after[0], hi) if after else (None, 0)):
                if q:
                    b, F, _ = s._standing(x, q, f)
                    Hf, hf = s._hips(f)
                    ends.append((f, (b - hf - Hf @ (S["hip" + x] - S["hips"])) / s.legs[x], F @ unit(-v)))
            for f, a, b in ends:
                L.key(f, a), T.key(f, b)
            for f in own:
                L.key(f, s.c["leg" + x].k[f]), T.key(f, s.c["toes" + x].k[f])
            F = axes(T.done().at(t), H @ np.array([1.0, 0, 0])) @ axes(-v, np.array([1.0, 0, 0])).T
            for f, a, b in ends:                                       # the foot leaves and lands turned as it stands
                w = 1 - soft(abs(t - f) / 6)
                if w > 0:
                    G = s._standing(x, before[-1] if f == lo else after[0], f)[1]
                    F = axes((1 - w) * F[:, 1] + w * G[:, 1], (1 - w) * F[:, 0] + w * G[:, 0])[:, [1, 0, 2]] * [1, 1, -1]
            return hip + L.done().at(t) * s.legs[x], F, None
        if not before or not after:
            q = (before or after)[-1 if before else 0]
            return *s._standing(x, q, q["f1"] if before else q["f0"])[:2], None
        A, B = before[-1], after[0]
        (a, Fa, pa), (b, Fb, pb) = s._standing(x, A, lo), s._standing(x, B, hi)
        a, b, ta, tb = a - Fa @ v, b - Fb @ v, A["curve"].at(lo)[0], B["curve"].at(hi)[0]      # from ball to ball
        u, far = (t - lo) / (hi - lo), float(np.linalg.norm((b - a)[:2]))
        how = s.how.get((x, lo), {})
        up = how.get("up") or .08 * s.u + .10 * far
        tb = ta + (tb - ta + 180) % 360 - 180
        P = Curve()
        for k, w in ((0, pa), (.2, max(pa + 8, 20) if far > .2 * s.u else pa), (.62, .35 * pb + 4), (1, pb)):
            P.key(k, w)
        go, arc = soft(u), 16 * u ** 2 * (1 - u) ** 2
        ball = a + (b - a) * go + np.array([0, 0, up * arc * (1.25 - .5 * u)]) + unit(H[:, 0] * [1, 1, 0]) * SIDE[x] * how.get("out", 0) * arc
        F = turned(ta + (tb - ta) * go, P.done().at(u)[0])
        return ball + F @ v, F, None

    def _hips(s, t):
        at, up = s._get("at", t, np.zeros(2)), float(s._get("height", t, np.ones(1))[0]) * s.u
        for a, b in s.flights:
            if a < t < b:                                              # one falling curve through both ends, straight along the floor
                u, T = (t - a) / (b - a), (b - a) / s.fps
                z0, z1 = (float(s._get("height", q, np.ones(1))[0]) * s.u for q in (a, b))
                g = 9.81 * s.u / .985                                  # a person's hips are .985 m high
                up = z0 + (z1 - z0) * u + .5 * g * T * T * (u - u * u)
                at = s._get("at", a) + (s._get("at", b) - s._get("at", a)) * u
        return turned(*s._get("hips", t, np.zeros(3))), np.array([at[0], at[1], up])

    def moment(s, t):
        S, (H, p) = s.S, s._hips(t)
        C, N = turned(*s._get("chest", t, s._get("hips", t, np.zeros(3)))), turned(*s._get("head", t, s._get("chest", t, np.zeros(3))))
        hands, feet, down, needs = {}, {}, {}, {}
        for x, out in SIDE.items():
            v = s._get("hand" + x, t, np.array([*(way(out * 8, -80) * .97), 0]))
            d, w = v[:3], min(1, max(0, v[3]))
            if "hand" + x in s.c and w > 0:                            # carried by the chest: from where the chest looks
                T = turned(s._get("chest", t, np.zeros(3))[0])
                d = d * (1 - w) + T @ d * w
            r = s._reach("hand" + x, t, np.linalg.norm(d))
            d = unit(d) * r
            for y, a, b, deg in s.shakes:
                if y == x and a <= t <= b:
                    k, q = soft((t - a) / 10) * soft((b - t) / 10) * math.radians(deg), t / s.fps * 2 * math.pi
                    d = d + r * k * np.array([math.sin(7.3 * q + 1) * .6, math.sin(9.1 * q) * .4, math.sin(8.2 * q + .6 * math.sin(2.3 * q))])
            e = s._get("elbow" + x, t, np.array([.35, -.35, -1]))
            hands[x] = d * s.arms[x], C @ (e * [out, -1, 1])
        for x in SIDE:
            hip = p + H @ (S["hip" + x] - S["hips"])
            ankle, F, q = s._foot(x, t, hip, H)
            look = s._look(x, t, F, H)
            if q is None:                                              # in the air: toes nearer to the shin than an ankle lets them (+), or stretched too far away (-)
                F = F @ turned(0, s._folded(x, hip, ankle, F, look))
            if q is None and "front" + x in S:                         # and not through the floor either
                ankle[2] += max(0, -min((ankle + F @ (S[e + x] - S["ankle" + x]))[2] - S[e + x][2] for e in ("front", "back")))
            feet[x] = ankle - p, F, look
            if q:
                down[x] = [round(float(a), 4) for a in ankle + F @ (S["toe" + x] - S["ankle" + x])][:2] + [round(float(q["curve"].at(t)[0]), 1)]
        J, exact, short = solve(S, H, C, N, p[2], hands, feet)
        cell = dict(joints={j: np.round(q, 5).tolist() for j, q in J.items()}, size=1, exact=exact)
        if "blade" in s.c:
            cell["blade"] = np.round(unit(s._get("blade", t)), 5).tolist()
            e = s._get("edge", t)
            if e[3] > .01 and np.linalg.norm(e[:3]) > .05:
                cell["edge"] = [*np.round(unit(orth(e[:3], unit(s._get("blade", t)))), 5).tolist(), round(float(min(1, e[3])), 3)]
        return cell, dict(frame=int(t), hips=[round(float(q), 5) for q in p], stand=down), short

    def _folded(s, x, hip, ankle, F, look, up=20, down=48):
        S = s.S
        knee, end, *_ = bend(hip, ankle, *(np.linalg.norm(S[a + x] - S[b + x]) for a, b in (("knee", "hip"), ("ankle", "knee"))), look)
        d = math.degrees(math.asin(max(-1, min(1, float(F @ AHEAD @ unit(knee - end))))))
        return d - up if d > up else d + down if d < -down else 0.0

    def _reach(s, name, t, e):
        """How far the hand is from the shoulder goes from key to key, not through the middle when the arm swings round."""
        c = s.c.get(name)
        if c is None:
            return e
        if not hasattr(c, "r"):
            c.r = Curve()
            for k, v in c.k.items():
                c.r.key(k, np.linalg.norm(v[:3]))
            c.r.done()
        return float(c.r.at(t - s.lag.get(name, 0))[0])

    def save(s, name):
        for c in s.c.values():
            c.done()
        for n, c in s.c.items():
            if n[:4] in ("hand", "blad", "legL", "legR"):
                for a, b, i, j in zip(c.v, c.v[1:], c.t, c.t[1:]):
                    if unit(a[:3]) @ unit(b[:3]) < -.35:
                        print(f"{n}: more than 110 degrees between frame {i:g} and {j:g}. Say with a key between them which way round it goes")
        cells, plan, bad = {}, {}, {}
        for t in range(s.n):
            cells[str(t + 1)], plan[str(t + 1)], short = s.moment(t)
            for x, v in short.items():
                bad.setdefault(x, []).append((t, v))
        for x, v in bad.items():
            k = max(v, key=lambda q: q[1])
            print(f"leg {x} is too short on {len(v)} frames ({v[0][0]} to {v[-1][0]}), most at {k[0]} by {k[1]:.3f}: lower the hips there, bring the spot nearer or let the heel come up")
        json.dump(dict(sheet=name, pixels_a_unit=1, view=dict(az=-90, el=0), cells=cells), open(name + ".joints.json", "w"))
        json.dump(plan, open(name + ".plan.json", "w"))
        print("wrote", name + ".joints.json and .plan.json:", s.n, "frames")
        return cells
