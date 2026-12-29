"""Test the data pipeline with an analytic arc. No source art or game assets."""
import argparse
import csv
import math
from pathlib import Path
import subprocess
import sys
import json


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path, help="a new directory for the test")
    cli.add_argument("--brief", default="cherry blossom")
    cli.add_argument("--style", choices=["realistic", "stylized"], default="stylized")
    opt = cli.parse_args()
    dest = opt.directory.resolve()
    dest.mkdir(parents=True, exist_ok=False)
    scripts = Path(__file__).resolve().parent
    guard = (23., -5., 100.)
    def angle(t):
        u = min(1., max(0., (t-.07)/.28))
        return math.radians(-75.+150.*u*u*(3.-2.*u))
    with (dest/"poses.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow("time_s,x_cm,y_cm,z_cm,qx,qy,qz,qw".split(","))
        for i in range(361):
            t = i / 480.
            a = angle(t)/2
            w.writerow([t, *guard, 0, 0, math.sin(a), math.cos(a)])
    (dest/"edge.json").write_text("[[0,0,0],[74,0,0]]")
    def run(tool, *args):
        subprocess.run([sys.executable, "-B", str(scripts/tool), *args], cwd=dest, check=True)
    run("trace.py", "--poses", "poses.csv", "--edge", "edge.json", "--strike", "0.07:0.35", "--out", "trace.json")
    rows = json.loads((dest/"trace.json").read_text())["edge"]
    if len(rows) != 361:
        raise ValueError("Unexpected sample count")
    errors = []
    for i, row in enumerate(rows):
        a = angle(i / 480.)
        for j, pos in enumerate(row):
            r = 74.*j/24.
            ideal = (guard[0]+math.cos(a)*r, guard[1]+math.sin(a)*r, guard[2])
            errors.append(math.dist(ideal, pos))
    if max(errors) > .00001:
        raise ValueError("Trace is off the analytical arc")
    print(f"Analytic check passed on {len(errors):,} positions.", flush=True)
    run("build.py", "trace.json", ".", "--brief", opt.brief, "--style", opt.style)
    run("check.py", "trace.json", ".", "--report", "qa.json")


if __name__ == "__main__":
    main()
