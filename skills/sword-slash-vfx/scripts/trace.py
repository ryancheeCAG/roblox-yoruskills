"""Build a 480 Hz blade trace from your own motion, with no external libraries.

Run python trace.py --poses poses.csv --edge edge.json --out build/trace.json
Add --strike 0.12:0.31 for each attack, relative to the first sample.

CSV header: time_s,x_cm,y_cm,z_cm,qx,qy,qz,qw
An optional final scale field gives positive uniform scale. Times increase in
seconds. World translation is in centimetres, +X forward, +Y right, +Z up.
Quaternions rotate local vectors into world space. The edge file contains
ordered blade-local points in cm, e.g. [[0,0,0],[40,0,-1],[70,0,0]].
Point zero touches the guard and the final point is the tip. Two points give
a straight edge. Include extra points wherever the metal curves.

Prefer a real 480 Hz source. Between rows this script interpolates position
and scale linearly and takes the shortest quaternion arc. Sparse input loses
fast motion. Capture more rows instead of relying on interpolation for spins.
"""
# SPDX-License-Identifier: MIT
import argparse
import bisect
import csv
import json
import math
from pathlib import Path
import sys

HZ = 480
STATIONS = 25
HEADER = "time_s,x_cm,y_cm,z_cm,qx,qy,qz,qw".split(",")


def point(x):
    if not isinstance(x, (list, tuple)) or len(x) != 3:
        raise ValueError("Every edge sample must be a three-number array.")
    if any(type(a) not in (float, int) or not math.isfinite(a) for a in x):
        raise ValueError("Edge coordinates must be finite numbers.")
    return tuple(float(a) for a in x)


def read_edge(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, list):
        raise ValueError("Expected a JSON array of [x,y,z] samples ordered guard to tip.")
    return [point(x) for x in data]


def mix(a, b, u):
    return tuple(x + (y - x) * u for x, y in zip(a, b))


def stations(points):
    """Sample an open polyline at equal distances, preserving both endpoints."""
    verts, lengths = [], []
    for v in points:
        v = point(v)
        if not verts:
            lengths.append(0.0)
        else:
            delta = math.dist(verts[-1], v)
            if delta <= 1.e-10:
                continue
            lengths.append(lengths[-1] + delta)
        verts.append(v)
    if len(verts) < 2 or math.dist(verts[0], verts[-1]) <= 1.e-8:
        raise ValueError("Provide an open edge with a distinct guard and tip.")
    result = [verts[0]]
    for i in range(1, STATIONS - 1):
        t = lengths[-1] * i / (STATIONS - 1)
        j = bisect.bisect_left(lengths, t, 1)
        result.append(mix(verts[j-1], verts[j], (t-lengths[j-1])/(lengths[j]-lengths[j-1])))
    result.append(verts[-1])
    return result


def normalized(q):
    length = math.hypot(*q)
    if not math.isfinite(length) or length < 1.e-9:
        raise ValueError("Invalid quaternion.")
    return tuple(a/length for a in q)


def slerp(a, b, u):
    dot = sum(x*y for x, y in zip(a, b))
    if dot < 0:
        b, dot = tuple(-y for y in b), -dot
    if dot > 0.9995:
        return normalized(mix(a, b, u))
    angle = math.acos(dot)
    c1 = math.sin((1.-u)*angle) / math.sin(angle)
    c2 = math.sin(u*angle) / math.sin(angle)
    return tuple(c1*x + c2*y for x, y in zip(a, b))


def rotate(q, v):
    x, y, z, w = q
    a, b, c = v
    i, j, k = 2*(y*c-z*b), 2*(z*a-x*c), 2*(x*b-y*a)
    return a+w*i+y*k-z*j, b+w*j+z*i-x*k, c+w*k+x*j-y*i


def poses(path):
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        table = csv.reader(f)
        keys = [x.strip() for x in next(table, [])]
        if keys not in (HEADER, HEADER + ["scale"]):
            raise ValueError("Expected CSV header " + ",".join(HEADER) + " with optional ,scale")
        for row in table:
            if not row:
                continue
            if len(row) != len(keys):
                raise ValueError(f"Wrong field count at CSV line {table.line_num}.")
            numbers = list(map(float, row))
            t, scale = numbers[0], numbers[8] if len(row) == 9 else 1.
            if not all(map(math.isfinite, numbers)) or scale <= 0.:
                raise ValueError(f"Use finite values and positive scale on line {table.line_num}.")
            if rows and t <= rows[-1][0]:
                raise ValueError(f"Time must increase at CSV line {table.line_num}.")
            rows.append((t, numbers[1:4], normalized(numbers[4:8]), scale))
    if len(rows) < 2:
        raise ValueError("Provide at least two timed transforms.")
    gap = max(b[0]-a[0] for a,b in zip(rows,rows[1:]))
    if gap > 1.01/HZ:
        print(f"Interpolating source gaps up to {gap*1000:.3f} ms. Check fast turns.", file=sys.stderr)
    return rows


def ticks(duration):
    if not math.isfinite(duration) or duration < 0:
        raise ValueError("Expected a nonnegative, finite duration.")
    # Do not append an irregular final interval or invent another pose.
    count = math.floor(duration*HZ + 1.e-6)
    if not 2 <= count < 8192:
        raise ValueError("Choose a shorter or longer range to fit 3 through 8192 samples at 480 Hz.")
    return range(count + 1)


def sample_csv(rows, edge, measured=False):
    if measured and (len(edge)!=STATIONS or any(math.dist(a,b)<1.e-8 for a,b in zip(edge,edge[1:]))):
        raise ValueError("Supply 25 ordered, distinct measurements for --measured.")
    local = edge if measured else stations(edge)
    j = 1
    for i in ticks(rows[-1][0]-rows[0][0]):
        time = rows[0][0] + i/HZ
        while j < len(rows)-1 and rows[j][0] < time:
            j += 1
        a, p0, q0, s0 = rows[j-1]
        b, p1, q1, s1 = rows[j]
        u = min(1., max(0., (time-a)/(b-a)))
        pos = mix(p0, p1, u)
        q = slerp(q0, q1, u)
        scale = s0+(s1-s0)*u
        yield [[d+v*scale for d,v in zip(pos, rotate(q, x))] for x in local]


def windows(values, duration):
    result = []
    for value in values:
        try:
            a, b = map(float, value.split(":"))
        except ValueError as exc:
            raise ValueError("Each strike needs start:end in seconds.") from exc
        if not 0 <= a < b <= duration+1.e-9:
            raise ValueError(f"Strike {value} is outside the usable range 0..{duration:.9f}s.")
        if result and a <= result[-1][1]:
            raise ValueError("Supply ordered strikes with a gap between ranges.")
        if math.floor(min(b, duration)*HZ) <= math.ceil(a*HZ):
            raise ValueError("Include at least two recorded ticks in each strike.")
        result.append([a, min(b, duration)])
    return result


def write_trace(path, frames, strikes):
    edge = []
    for frame in frames:
        if len(frame) != STATIONS:
            raise ValueError("Missing station.")
        edge.append([[round(x, 6) for x in point(v)] for v in frame])
    if not 3 <= len(edge) <= 8192:
        raise ValueError("Expected 3 through 8192 samples.")
    duration = (len(edge)-1)/HZ
    attacks = windows(strikes, duration)
    payload = {"hz": HZ, "edge": edge, "strikes": attacks}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, allow_nan=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{path}  {len(edge)} samples, {duration:.6f} s, {len(attacks)} strike ranges")
    if not attacks:
        print("Inspection pass only. Choose the strike ranges from the actual swing.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--poses", type=Path, required=True)
    parser.add_argument("--edge", type=Path, required=True)
    parser.add_argument("--measured", action="store_true", help="Preserve the exact 25 supplied stations instead of redistributing them.")
    parser.add_argument("--strike", action="append", default=[], metavar="START:END")
    parser.add_argument("--out", type=Path, required=True, help="output JSON file")
    args = parser.parse_args()
    try:
        if args.out.resolve() in (args.poses.resolve(), args.edge.resolve()):
            raise ValueError("Choose a separate destination for the trace.")
        write_trace(args.out, sample_csv(poses(args.poses), read_edge(args.edge), args.measured), args.strike)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

