"""Poses in numbers, both ways: written numbers -> joints in space for pose_from_points.py, and a lifted drawing -> numbers you can correct.

    python write_poses.py poses.json pictures/joints.json poses.joints.json
    python write_poses.py --read sheet.joints.json pictures/figure.json poses.json [--points sheet.points.json --long 1.27 --away 3,4]

pictures/joints.json comes from first_pictures.py: the body at rest. The first form also writes poses.plan.json: frames, standing feet, look.
Use it for the extremes you send along with the order, for a pose the drawing got wrong, or when there is no image model. The second form turns the drawn
sheet into the same numbers, for move_keys.py. --long: guard to tip of the weapon in the figure's units. --away: cells in which its tip points away
from the camera (in all others it comes towards it).

poses.json, by number. Degrees; a compass of 0 is ahead (-Y), + is to the body's left; a height of + is up. Lengths in hip heights: 1 is how high the
hips are when the body stands, so the same numbers fit every body.
  "1": {"frame": 0, "at": [0, 0],             where in the world the point under the hips is
        "hips": [turn, forward, left],        which way they look, how far they lean forward and over to the left. "chest" and "head" the same way.
                                              All three are said against the world, not against each other
        "height": .8,                         how high the hips are
        "handR": [compass, height, reach],    from the shoulder; reach 1 = arm stretched out
        "elbowR": [out, ahead, up],           where the elbow points, as the chest sees it. Left out: down and a little out
        "footR": [x, y, turn, heel],          a foot on the floor: its ball, measured from the point under the hips; where the toes point; heel up
        "legL": [compass, height, reach], "toesL": [compass, height]          or a leg in the air, from the hip joint
        "kneeL": [out, ahead, up],            where the knee points, as the hips see it. Left out: where the toes point
        "blade": [compass, height]}           where the far end of the weapon points

A joint can't be longer than it is: what doesn't reach is said, with how much is missing."""
import json, math, sys
import numpy as np

AHEAD = np.array([0, -1.0, 0])


def turned(t, forward=0, left=0):
    t, a, b = (math.radians(v) for v in (t, forward, left))
    Z = np.array([[math.cos(t), -math.sin(t), 0], [math.sin(t), math.cos(t), 0], [0, 0, 1]])
    X = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Y = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    return Z @ X @ Y


def angles(R):
    """Turn, forward, left of such a matrix; a trunk that hangs lower than level stays 'forward', it doesn't become a turned one."""
    a, b, t = math.degrees(math.asin(max(-1, min(1, R[2, 1])))), math.degrees(math.atan2(-R[2, 0], R[2, 2])), math.degrees(math.atan2(-R[0, 1], R[1, 1]))
    if abs(b) > 90:
        a, b, t = 180 - a, b - math.copysign(180, b), t + 180
    if abs(R[2, 1]) > .985:                                            # nearly level: turning and leaning to the side are the same thing there
        b, t = 0.0, math.degrees(math.atan2(R[1, 0], R[0, 0]))
    return [round((t + 180) % 360 - 180, 1), round(a, 1), round(b, 1)]


def way(compass, height):
    c, h = math.radians(compass), math.radians(height)
    return np.array([math.sin(c) * math.cos(h), -math.cos(c) * math.cos(h), math.sin(h)])


def compass(v):
    v = unit(np.asarray(v, float))
    return [round(math.degrees(math.atan2(v[0], -v[1])), 1), round(math.degrees(math.asin(max(-1, min(1, v[2])))), 1)]


def unit(v):
    return v / max(np.linalg.norm(v), 1e-12)


def orth(v, n):
    return v - (v @ n) * n


def axes(a, b):
    a = unit(a)
    b = unit(orth(b, a))
    return np.stack([a, b, np.cross(a, b)], 1)


def bend(a, c, l1, l2, pole):
    """The joint between a and c, on the side of the pole. Gives the joint, the end as far as it reaches, what is missing, and the pole square to the limb."""
    d = float(np.linalg.norm(c - a))
    far = min(max(d, abs(l1 - l2) * 1.02), (l1 + l2) * .9995)
    n = unit(c - a)
    p = orth(np.asarray(pole, float), n)
    if np.linalg.norm(p) < 1e-3:
        p = np.cross(n, [1.0, 0, 0])
    k = max(-1, min(1, (l1 * l1 + far * far - l2 * l2) / (2 * l1 * far)))
    return a + l1 * (n * k + unit(p) * math.sqrt(1 - k * k)), a + n * far, d - far, unit(p)


def span(u0, f0, fold=AHEAD):
    """How far the wrist gets from the shoulder with the elbow open. On a block body that is less than both parts together: its shoulder joint lies at the inside
    of the arm block, so the three joints of a straight arm don't lie in one line."""
    side = unit(np.cross(f0, fold))
    return math.hypot(u0 @ side + f0 @ side, np.linalg.norm(orth(u0, side)) + np.linalg.norm(orth(f0, side)))


def as_far(to, drawn, u0, f0, fold=AHEAD):
    """From the shoulder to the wrist of another body, for this one: the same way, and the same share of a stretched arm. drawn: how long that body's arm is, both parts
    together. An arm scaled with the legs would come out too short on a block body, and bent where the drawing shows it straight."""
    return to * span(u0, f0, fold) / drawn


def hinge(u0, f0, to, pole, fold=AHEAD):
    """An arm that bends only where an elbow bends: on one hinge, square to the forearm and to the way it folds at rest. u0, f0: upper arm and forearm at rest.
    to: from the shoulder to the wrist. pole: where the elbow points. -> how the upper arm and the forearm are turned away from rest, elbow, wrist (from the shoulder)."""
    side = unit(np.cross(f0, fold))
    a, b, along = orth(u0, side), orth(f0, side), u0 @ side + f0 @ side
    la, lb = np.linalg.norm(a), np.linalg.norm(b)
    flat = math.sqrt(max(float(to @ to) - along * along, 0))
    flat = min(max(flat, abs(la - lb) * 1.02, .15 * (la + lb)), la + lb)
    c = max(-1, min(1, (flat * flat - la * la - lb * lb) / (2 * la * lb)))
    front = unit(orth(orth(fold, side), a / la))
    now = lb * (c * a / la + math.sqrt(1 - c * c) * front)
    q = math.atan2(np.cross(b, now) @ side, b @ now)
    K = np.array([[0, -side[2], side[1]], [side[2], 0, -side[0]], [-side[1], side[0], 0]])
    Q = np.eye(3) + math.sin(q) * K + (1 - math.cos(q)) * K @ K
    w0 = u0 + (f0 @ side) * side + now
    p = orth(np.asarray(pole, float), unit(to))
    if np.linalg.norm(p) < 1e-3:
        p = np.cross(unit(to), [1.0, 0, 0])
    U = axes(to, p) @ axes(w0, -front).T
    return U, U @ Q, U @ u0, U @ w0


def solve(S, hips, chest, head, up, hands, feet):
    """One moment. S: the joints at rest. hips, chest, head: matrices. up: height of the hips in the file's units. hands: {x: (vector from the shoulder, pole)}.
    feet: {x: (ankle seen from the hips, foot's matrix, pole)}. -> joints, the moment's exact turns, what is too short."""
    v, ln = lambda a, b: S[a] - S[b], lambda a, b: float(np.linalg.norm(S[a] - S[b]))
    r = lambda M: np.asarray(M).round(5).tolist()
    J, P, A, short = {"hips": np.zeros(3)}, {}, {}, {}
    J["waist"] = hips @ v("waist", "hips")
    J["chest"] = J["waist"] + chest @ v("chest", "waist")
    J["neck"] = J["chest"] + chest @ v("neck", "chest")
    J["head"] = J["neck"] + head @ v("head", "neck")
    for x in "LR":
        s = J["shoulder" + x] = J["neck"] + chest @ v("shoulder" + x, "neck")
        U, L, e, w = hinge(v("elbow" + x, "shoulder" + x), v("wrist" + x, "elbow" + x), *hands[x])
        J["elbow" + x], J["wrist" + x], A[x], P["elbow" + x] = s + e, s + w, [r(U), r(L)], unit(orth(np.asarray(hands[x][1], float), unit(w)))
        J["hand" + x] = J["wrist" + x] + L @ v("hand" + x, "wrist" + x)
        h = J["hip" + x] = hips @ v("hip" + x, "hips")
        ankle, F, pole = feet[x]
        J["knee" + x], J["ankle" + x], miss, P["knee" + x] = bend(h, ankle, ln("knee" + x, "hip" + x), ln("ankle" + x, "knee" + x), pole)
        J["toe" + x] = J["ankle" + x] + F @ v("toe" + x, "ankle" + x)
        if miss > .004 * S["head"][2]:
            short[x] = miss
    return J, dict(arms=A, up=round(float(up), 5), turns=dict(hips=r(hips), chest=r(chest), head=r(head)), feet={x: r(feet[x][1]) for x in "LR"}, pole={k: r(p) for k, p in P.items()}), short


def moment(c, S):
    """One pose of poses.json."""
    H, u = turned(*c.get("hips", (0, 0, 0))), S["hips"][2]
    C = turned(*c.get("chest", c.get("hips", (0, 0, 0))))
    N = turned(*c.get("head", c.get("chest", (0, 0, 0))))
    up, hands, feet = u * c.get("height", 1.0), {}, {}
    for x, out in (("L", 1.0), ("R", -1.0)):
        side = lambda p: np.array([p[0] * out, -p[1], p[2]], float)
        arm = span(S["elbow" + x] - S["shoulder" + x], S["wrist" + x] - S["elbow" + x])
        az, el, r = c.get("hand" + x, (out * 8, -80, .97))
        hands[x] = way(az, el) * r * arm, C @ side(c.get("elbow" + x, (.35, -.35, -1)))
        if "leg" + x in c:
            az, el, r = c["leg" + x]
            leg = np.linalg.norm(S["knee" + x] - S["hip" + x]) + np.linalg.norm(S["ankle" + x] - S["knee" + x])
            ankle, t = H @ (S["hip" + x] - S["hips"]) + way(az, el) * r * leg, way(*c.get("toes" + x, (az, el + 60)))
            F = axes(t, H @ np.array([1.0, 0, 0])) @ axes(S["toe" + x] - S["ankle" + x], np.array([1.0, 0, 0])).T
            look = H @ AHEAD
        else:
            fx, fy, t, *heel = c.get("foot" + x, (S["toe" + x][0] / u, S["toe" + x][1] / u, 0))
            ankle, F = planted(S, x, (fx * u, fy * u), t, heel[0] if heel else 0)
            ankle, look = ankle - [0, 0, up], turned(t) @ AHEAD
        feet[x] = ankle, F, H @ side(c["knee" + x]) if "knee" + x in c else look
    return solve(S, H, C, N, up, hands, feet)


def rest(file):
    d = json.load(open(file, encoding="utf-8"))
    edges = {a + x: p for x, e in d.get("edges", {}).items() for a, p in zip(("front", "back"), e)}
    return {k: np.array(v, float) for k, v in {**d["space"], **edges}.items()}


def planted(S, x, ball, turn, heel):
    """A foot that stands. ball: where its ball would be with the sole flat (x, y). -> its ankle in the world, how it is turned. A foot with a toe joint comes up on its
    ball. One that is all one piece, as on every block body, tips over the front edge of its sole, or its toes would go through the floor."""
    toe, ankle, F, T = S["toe" + x], S["ankle" + x], turned(turn, heel), turned(turn)
    edge = S.get(("front" if heel >= 0 else "back") + x)
    if edge is None:                                                   # toes up: it stands on the heel, which lies under and a little behind the ankle
        edge = toe if heel >= 0 else np.array([ankle[0], toe[1] + (ankle[1] - toe[1]) * 1.35, 0])
    return np.array([ball[0], ball[1], toe[2]]) + T @ (edge - toe) + F @ (ankle - edge), F


def write(a):
    poses, S = json.load(open(a[0], encoding="utf-8")), rest(a[1])
    out, plan, u = dict(sheet=a[0], pixels_a_unit=1, view=dict(az=-90, el=0), cells={}), {}, S["hips"][2]
    for i, k in enumerate(sorted(poses, key=int)):
        c = poses[k]
        J, exact, short = moment(c, S)
        out["cells"][k] = dict(joints={j: p.round(4).tolist() for j, p in J.items()}, size=1, exact=exact)
        if "blade" in c:
            out["cells"][k]["blade"] = way(*c["blade"]).round(4).tolist()
        at = [v * u for v in c.get("at", (0, 0))]
        plan[k] = dict(frame=c.get("frame", 20 * i), hips=[round(at[0], 4), round(at[1], 4), exact["up"]], stand={})
        for x in "LR":
            if "leg" + x not in c:
                f = c.get("foot" + x, (S["toe" + x][0] / u, S["toe" + x][1] / u, 0))
                plan[k]["stand"][x] = [round(at[0] + f[0] * u, 3), round(at[1] + f[1] * u, 3), f[2]]
        print(k, "written" + "".join(f"; leg {x} is too short by {v / u:.2f} hip heights: lower the hips or bring the foot nearer" for x, v in short.items()))
    json.dump(out, open(a[2], "w", encoding="utf-8"), indent=1)
    p = a[2].replace(".joints.json", "") + ".plan.json"
    json.dump(plan, open(p, "w", encoding="utf-8"), indent=1)
    print("wrote", a[2], "and", p)


def read(a, o):
    """Lifted joints -> numbers. The points say nothing about where the face looks: the head is read as looking ahead."""
    sheet, S = json.load(open(a[0], encoding="utf-8")), rest(a[1].replace("figure.json", "joints.json"))
    px = json.load(open(o["points"], encoding="utf-8"))["cells"] if o.get("points") else []
    az, el, u, out = *(math.radians(sheet["view"].get(q, d)) for q, d in (("az", -90), ("el", 0))), S["hips"][2], {}
    to, right = np.array([math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)]), np.array([math.cos(az), math.sin(az), 0.0])
    trunk, top, left = axes(S["neck"] - S["hips"], np.array([1.0, 0, 0])), axes(S["neck"] - S["chest"], np.array([1.0, 0, 0])), np.array([1.0, 0, 0])
    marks = {}
    for k in sheet["cells"] if px else ():                             # the weapon's points, near end first; and how long it is drawn
        w = px[int(k) - 1]["points"].get("weapon")
        w = [w[q] for q in ("pommel", "butt", "guard", "tip", "muzzle") if w.get(q)] if isinstance(w, dict) else w
        if w and len(w) > 1:
            marks[k] = (np.array(w[-1], float) - w[-2])[:2] * [1, -1] / (sheet["pixels_a_unit"] * sheet["cells"][k]["size"])
    drawn = max([np.linalg.norm(v) for k, v in marks.items()], default=0)
    L = min(float(o.get("long", 0)), 1.02 * drawn)                     # a weapon is often drawn too short: the longest one on the sheet lies flat in the picture
    if o.get("long") and L < .95 * float(o["long"]):
        print(f"the weapon is drawn {100 * L / float(o['long']):.0f} % as long as it is; counted from the longest one on the sheet")
    for k in sorted(sheet["cells"], key=int):
        J = {j: np.array(p, float) for j, p in sheet["cells"][k]["joints"].items()}
        d = lambda i, j, e: J[i] - J[j] if i in J and j in J else e
        flat = lambda v: v - (v @ to) * to                             # a trunk drawn a little short reads as leaning at the camera: taken as upright in that direction
        H = axes(flat(d("chest", "hips", np.array([0, 0, 1.0]))), d("hipL", "hipR", left)) @ trunk.T
        C = axes(flat(d("neck", "chest", H[:, 2])), d("shoulderL", "shoulderR", H[:, 0])) @ top.T
        N = axes(flat(d("head", "neck", C[:, 2])), left) @ axes(S["head"] - S["neck"], left).T
        low = min(J[t][2] for t in ("toeL", "toeR") if t in J)
        p = out[k] = dict(hips=angles(H), chest=angles(C), head=angles(N), height=round(float((S["toeL"][2] - low) / u), 3))
        for x, s in (("L", 1.0), ("R", -1.0)):
            side = lambda v, M: [round(float(q), 2) for q in (unit(M.T @ v) * [s, -1, 1])]
            if all(j + x in J for j in ("shoulder", "elbow", "wrist")):
                arm, v = sum(np.linalg.norm(J[i + x] - J[j + x]) for i, j in (("elbow", "shoulder"), ("wrist", "elbow"))), J["wrist" + x] - J["shoulder" + x]
                p["hand" + x] = [*compass(v), round(float(min(1, np.linalg.norm(v) / arm)), 2)]
                e = orth(J["elbow" + x] - J["shoulder" + x], unit(v))
                if np.linalg.norm(e) > .06 * arm:                      # a straight arm has no elbow that points anywhere
                    p["elbow" + x] = side(e, C)
            if not all(j + x in J for j in ("hip", "knee", "ankle", "toe")):
                continue
            t, v = J["toe" + x] - J["ankle" + x], J["ankle" + x] - J["hip" + x]
            if J["toe" + x][2] - low < .06 * u:
                rise = math.degrees(math.asin(max(-1, min(1, -unit(t)[2])))) - math.degrees(math.asin(-unit(S["toe" + x] - S["ankle" + x])[2]))
                look = t if np.hypot(t[0], t[1]) > .4 * np.linalg.norm(t) else H @ AHEAD
                p["foot" + x] = [round(float(J["toe" + x][0] / u), 3), round(float(J["toe" + x][1] / u), 3), round(compass(look * [1, 1, 0])[0] - (compass((S["toe" + x] - S["ankle" + x]) * [1, 1, 0])[0] if look is t else 0), 1), max(0, round(rise)) if rise > 12 else 0]
            else:
                p["leg" + x] = [*compass(v), round(float(min(1, np.linalg.norm(v) / sum(np.linalg.norm(J[i + x] - J[j + x]) for i, j in (("knee", "hip"), ("ankle", "knee"))))), 2)]
                p["toes" + x] = compass(t)
            e = orth(J["knee" + x] - J["hip" + x], unit(v))
            if np.linalg.norm(e) > .05 * u:
                p["knee" + x] = side(e, H)
        if k in marks and o.get("long"):
            v = marks[k]
            deep = math.sqrt(max(L * L - v @ v, 0)) * (-1 if k in o.get("away", "").split(",") else 1)
            p["blade"] = compass(right * v[0] + np.cross(to, right) * v[1] + to * deep)
    open(a[2], "w", encoding="utf-8").write("{\n" + ",\n".join(f' "{k}": {json.dumps(v)}' for k, v in out.items()) + "\n}\n")
    print("wrote", a[2], len(out), "poses. The side the camera can't see is a guess: read them, and correct what a body wouldn't do")


def main(argv):
    a, o, i = [], {}, 0
    while i < len(argv):
        if argv[i] == "--read":
            o["read"] = True
        elif argv[i].startswith("--"):
            o[argv[i][2:]] = argv[i + 1]
            i += 1
        else:
            a.append(argv[i])
        i += 1
    if len(a) < 3:
        raise SystemExit(__doc__)
    read(a, o) if o.get("read") else write(a)


if __name__ == "__main__":
    main(sys.argv[1:])
