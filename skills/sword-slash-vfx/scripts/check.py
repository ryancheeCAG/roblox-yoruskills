"""Audit the generated data and optionally inspect light along the filmed blade.

python -B check.py trace.json build --report qa.json
python -B check.py trace.json build --movie take.mp4 --camera camera.json

Camera JSON contains width, height, frames, fps (source samples per second),
startTime (trace seconds of the first movie frame), and cues, one per decoded
frame. A stationary camera may use one cam object instead. Each pose supplies
pos and target in trace coordinates, horizontal fov and optional roll in degrees.
A movie played at half speed still uses its original capture rate in this file.

The optional test looks at decoded movie pixels within a disk at each of the
25 projected stations. Reflections can pass and occlusion can fail. Check the
motion yourself, especially the guard and tip during release.
"""
# SPDX-License-Identifier: MIT
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OPENCV_OPENCL_RUNTIME", "disabled")
import cv2 as cv
import numpy as np
from PIL import Image
import build

cv.setNumThreads(1)
cv.ocl.setUseOpenCL(False)


def require(condition, text):
    if not condition:
        raise ValueError(text)


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def texture(file, mode, size):
    with Image.open(file) as im:
        require(im.mode == mode and im.size == size, f"{file.name} needs {size} {mode}.")
        return np.asarray(im)


def check_ink(folder, spec):
    file = folder / "T_Ink.png"
    require(spec["frames"] == 64 and spec["active_frames"] == 16 and
            spec["breakup_frames"] == 48 and spec["cell_size"] == 256, "Atlas timing or size mismatch.")
    atlas = texture(file, "RGBA", (2048, 2048))
    counts = []
    codes = [[] for _ in range(4)]
    silhouettes = [[] for _ in range(4)]
    for i in range(64):
        y, x = divmod(i, 8)
        tile = atlas[256*y:256*y+256, 256*x:256*x+256]
        count = np.count_nonzero(tile, axis=(0,1)).tolist()
        counts.append(count)
        if i == 63:
            require(max(count) == 0, "Final atlas frame still contains ink.")
        else:
            require(min(count) > 0, f"A channel vanishes early in frame {i}.")
        if i < 16:
            require(np.all(tile[:, -1, 0] == 255), f"Missing guard-to-tip border in active frame {i}.")
        for k in range(4):
            mask = tile[:, :, k]
            codes[k].append(hashlib.sha256(mask.tobytes()).digest())
            silhouettes[k].append(hashlib.sha256(np.packbits(mask > 127).tobytes()).digest())
    channels = []
    for k, ids in enumerate(codes):
        require(len(set(ids)) == 64, f"Repeated mask in channel {'RGBA'[k]}.")
        shapes = silhouettes[k]
        channels.append(dict(channel="RGBA"[k], distinct_active=len(set(ids[:16])),
                             distinct_breakup=len(set(ids[16:])),
                             silhouettes_above_127=[len(set(shapes[:16])), len(set(shapes[16:]))]))
    require(counts == spec["occupied_pixels"] and sha(file) == spec["sha256"],
            "Atlas contents disagree with manifest.")
    return dict(channels=channels, active_border=True, clear_last_frame=True)


def check_path(folder, spec, edge):
    require(spec["samples"] == len(edge), "Path length mismatch.")
    tex = texture(folder/"T_Path.png", "RGB", (64, len(edge)))
    origin = np.array(spec["origin"], float)
    span = np.array(spec["extent"], float)
    require(origin.shape == span.shape == (3,) and np.isfinite(origin).all()
            and np.isfinite(span).all() and np.all(span > 0.), "Invalid position range.")
    # High and low bytes live on separate halves of the same row. Do this
    # calculation in double precision, independently of the reported error.
    high = tex[:, :25].astype(float)
    packed = high*256. + tex[:, 32:57]
    restored = origin + packed*(span/65535.)
    delta = abs(restored-edge)
    ok = np.all(delta <= (.5/65535.)*span + 1.e-8, axis=-1)
    require(ok.all(), f"{int((~ok).sum())} positions exceed half a quantization step.")
    require(np.all(tex[:,25:32] == tex[:,24:25]) and np.all(tex[:,57:] == tex[:,56:57]),
            "The tip padding differs from the last station.")
    millimetres = np.linalg.norm(delta, axis=-1)*10.
    worst = float(millimetres.max())
    require(abs(spec["error_mm"] - worst) <= 1.e-6, "Reported storage error differs from the texture.")
    return dict(samples=len(edge), positions=int(ok.size), min_stations_per_sample=int(ok.sum(1).min()),
                max_error_mm=round(worst, 7), guard_mm=round(float(millimetres[:,0].max()), 7),
                tip_mm=round(float(millimetres[:,-1].max()), 7))


def unit(a):
    length = np.linalg.norm(a)
    require(length > 1.e-9, "Degenerate camera. Use a finite, nonvertical direction.")
    return a / length


def project(points, cue, w, h):
    pos = np.asarray(cue["pos"], float)
    target = np.asarray(cue["target"], float)
    require(pos.shape == target.shape == (3,) and np.isfinite([pos, target]).all(), "Invalid camera vectors.")
    forward = unit(target - pos)
    right = unit(np.cross([0., 0., 1.], forward))
    down = np.cross(right, forward)
    roll = math.radians(float(cue.get("roll", 0.)))
    fov = float(cue["fov"])
    require(0. < fov < 180. and math.isfinite(roll), "Invalid camera field of view or roll.")
    a, b = math.cos(roll), math.sin(roll)
    axes = np.column_stack((right*a+down*b, down*a-right*b, forward))
    camera = (points-pos) @ axes
    depth = camera[:,2]
    focal = w*.5 / math.tan(math.radians(fov*.5))
    xy = camera[:,:2] * (focal/np.maximum(depth, 1.e-8))[:,None] + [w*.5,h*.5]
    valid = (depth > 1.e-8) & (xy[:,0] >= 0) & (xy[:,0] < w) & (xy[:,1] >= 0) & (xy[:,1] < h)
    return xy, valid


def measure(frame, index, points, cue, radius, threshold):
    h, w = frame.shape[:2]
    xy, inside = project(points, cue, w, h)
    values = []
    for point, visible in zip(xy, inside):
        if not visible:
            values.append(None)
            continue
        x,y = np.rint(point).astype(int)
        x0, x1 = max(0,x-radius), min(w,x+radius+1)
        y0, y1 = max(0,y-radius), min(h,y+radius+1)
        r,c = np.ogrid[y0:y1, x0:x1]
        disk = (r-y)**2+(c-x)**2 <= radius*radius
        values.append(int(frame[y0:y1,x0:x1][disk].max()))
    lit = sum(x is not None and x >= threshold for x in values)
    return dict(frame=index, visible=int(inside.sum()), lit=lit, guard=values[0], tip=values[-1],
                projected_length_px=round(float(np.linalg.norm(xy[-1]-xy[0])), 2)
                if inside[0] and inside[-1] else None, max_channel=values)


def check_movie(movie, camera, edge, cuts, radius, threshold):
    w, h, count = (int(camera[k]) for k in ("width", "height", "frames"))
    fps, start = float(camera["fps"]), float(camera.get("startTime", 0.))
    require(math.isfinite(fps) and fps > 0 and math.isfinite(start) and start >= 0 and count > 0,
            "Invalid camera timing.")
    require(start + (count-1)/fps <= (len(edge)-1)/480. + 1.e-6, "Movie extends beyond the trace.")
    cues = camera.get("cues")
    if cues is None:
        require("cam" in camera and not camera["cam"].get("follow") and "endPos" not in camera["cam"],
                "Use per-frame cues for a moving camera.")
    else:
        require(len(cues) == count, "Supply one pose for each encoded frame.")
    peaks = [round((cut["peak"]-start)*fps) for cut in cuts]
    indices = {n for p in peaks for n in range(p-2,p+3) if 0 <= n < count}
    require(movie.is_file(), "Select a local movie.")
    cap = (cv.VideoCapture(str(movie), cv.CAP_FFMPEG, [cv.CAP_PROP_N_THREADS, 1])
           if hasattr(cv, "CAP_PROP_N_THREADS") and cv.videoio_registry.hasBackend(cv.CAP_FFMPEG)
           else cv.VideoCapture(str(movie)))
    require(cap.isOpened(), "Cannot decode this movie.")
    readings = {}
    try:
        for i in range(count):
            require(cap.grab(), f"Movie stops before frame {i}.")
            if i not in indices:
                continue
            success, frame = cap.retrieve()
            require(success and frame.shape == (h,w,3), "Movie dimensions disagree with the camera.")
            cue = cues[i] if cues is not None else camera["cam"]
            t = start + i/fps
            if cues is not None and "time" in cue:
                require(abs(float(cue["time"])-t) <= 1.e-5, f"Camera time mismatch at frame {i}.")
            sample = min(t*480., len(edge)-1)
            j = math.floor(sample)
            u = sample-j
            points = (1.-u)*edge[j]+u*edge[min(j+1,len(edge)-1)]
            readings[i] = measure(frame, i, points, cue, radius, threshold)
        require(not cap.grab(), "Movie is longer than the camera record.")
    finally:
        cap.release()
    events = []
    for cut,p in zip(cuts, peaks):
        nearby = [readings[i] for i in range(p-2,p+3) if i in readings] if 0 <= p < count else []
        best = max(nearby, key=lambda row:(row["lit"], row["visible"], -abs(row["frame"]-p)), default=None)
        events.append(dict(peak_time=cut["peak"], nearest_frame=p, best_frame=best["frame"] if best else None,
                           best_lit=best["lit"] if best else None, readings=nearby))
    return dict(radius_px=radius, threshold=threshold, events=events,
                all_lit=sum(e["best_lit"] == 25 for e in events),
                outside_capture=sum(e["best_lit"] is None for e in events))


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("trace", type=Path)
    cli.add_argument("build", type=Path)
    cli.add_argument("--movie", type=Path)
    cli.add_argument("--camera", type=Path)
    cli.add_argument("--report", type=Path)
    cli.add_argument("--radius", type=int, default=6)
    cli.add_argument("--threshold", type=int, default=180)
    cli.add_argument("--require-lit", action="store_true", help="fail on incomplete movie coverage")
    args = cli.parse_args()
    if bool(args.movie) != bool(args.camera) or (args.require_lit and not args.movie):
        cli.error("Supply both --movie and --camera for a light check.")
    if not (1 <= args.radius <= 64 and 1 <= args.threshold <= 255):
        cli.error("Use a radius of 1..64 pixels and a threshold of 1..255.")
    try:
        spec = load(args.build/"manifest.json")
        edge, cuts = build.read_trace(args.trace)
        require(spec["source_sha256"] == sha(args.trace), "Trace hash differs from the build.")
        require(spec["hz"] == 480 and spec["stations"] == 25, "Trace schema mismatch.")
        require(len(cuts) == len(spec["strikes"]) and
                all(abs(c[k]-m[k]) < 1.e-8 for c,m in zip(cuts,spec["strikes"]) for k in ("start","stop","peak")),
                "Strike times differ from manifest.")
        result = dict(path=check_path(args.build, spec["path"], edge),
                      atlas=check_ink(args.build, spec["art"]), strikes=len(cuts))
        print(f"Verified {result['path']['positions']} positions, 25/25 at each sample. "
              f"Max error {result['path']['max_error_mm']} mm. Four channels each have 16 + 48 distinct frames.")
        if args.movie:
            movie = check_movie(args.movie, load(args.camera), edge, cuts, args.radius, args.threshold)
            result["movie"] = movie
            print(f"{movie['all_lit']}/{len(cuts)} cuts lit all 25 stations near peak speed. "
                  f"{movie['outside_capture']} peaks outside this capture. Review actual contact in motion.")
        if args.report:
            protected = [args.trace, args.camera, args.movie] + [args.build / name for name in
                         ("manifest.json", "T_Path.png", "T_Ink.png")]
            require(all(args.report.resolve() != path.resolve() for path in protected if path),
                    "Use a separate report path.")
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf-8")
        if args.require_lit and result["movie"]["all_lit"] != len(cuts):
            cli.error("Incomplete light coverage. Inspect the reported frames.")
    except (OSError, KeyError, IndexError, ValueError, TypeError, cv.error) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()

