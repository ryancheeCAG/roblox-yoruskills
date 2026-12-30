"""python -m pytest tests, or python tests/test_new_checks.py. No Blender needed. Every check is also tried on something broken: one that can't fail says nothing."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import flight_check as fc
import strike_side as ss
import thin_keys as tk

FPS = 60


def about(v, k, deg):
    """v turned about k by deg, right hand."""
    a = np.radians(deg)
    return v * np.cos(a) + np.cross(k, v) * np.sin(a) + k * (k @ v) * (1 - np.cos(a))


def cut(turn=0.0, n=21):
    """A blade that swings about the grip: tip along X, moving to +Y at every moment; its edge turned away by so many degrees."""
    ang = np.radians(np.linspace(-60, 60, n))
    line = np.stack([np.cos(ang), np.sin(ang), np.zeros(n)], -1)
    way = np.stack([-np.sin(ang), np.cos(ang), np.zeros(n)], -1) * .1
    edge = np.array([about(ss.unit(w), l, turn) for w, l in zip(way, line)])
    return way, line, edge[None]


def test_edge_flat_and_back():
    for turn, want in ((0, 0), (90, 90), (180, 180), (-30, 30)):
        assert np.allclose(ss.lead(*cut(turn)), want, atol=1e-6), turn


def test_two_edges_cut_both_ways():
    way, line, edge = cut(180)
    assert np.allclose(ss.lead(way, line, np.concatenate([edge, -edge])), 0, atol=1e-6)


def test_the_turn_it_asks_for_puts_it_right():
    for turn in (70, -50, 120):
        way, line, edge = cut(turn)
        a = ss.turn_needed(way[10], line[10], edge[:, 10])
        assert abs(a + turn) < 1e-6
        back = np.array([about(e, l, a) for e, l in zip(edge[0], line)])[None]
        assert ss.lead(way, line, back).max() < 1e-6


def test_a_stab_needs_the_point():
    line = np.tile([1.0, 0, 0], (7, 1))
    way, edge = line * .1, np.tile([0, 0, 1.0], (1, 7, 1))
    f = np.arange(7)
    assert ss.lead(way, line, edge).min() == 180 and ss.lead(way, line, edge, True).max() < 1e-6
    assert not ss.judge("spear", way, line, edge, [3], f)[0]["ok"] and "lengthwise" in ss.judge("spear", way, line, edge, [3], f)[0]["why"]
    assert ss.judge("spear", way, line, edge, [3], f, point=True)[0]["ok"]


def test_a_hit_with_the_flat_is_found_and_a_weapon_at_rest_too():
    f = np.arange(100, 121)
    good, bad = ss.judge("sword", *cut(8), [110], f)[0], ss.judge("sword", *cut(75), [110], f)[0]
    assert good["ok"] and not bad["ok"] and abs(bad["turn"] + 75) < 1
    way, line, edge = cut(0)
    way[8:13] *= .01
    assert not ss.judge("sword", way, line, edge, [110], f)[0]["ok"]
    assert not ss.judge("sword", way, line, edge, [300], f)[0]["ok"]


def test_a_stab_is_judged_on_its_way_in():
    line, f = np.tile([1.0, 0, 0], (9, 1)), np.arange(9)
    way = line * np.array([.1, .6, .8, .8, .5, .05, -.3, -.6, -.6])[:, None]              # in, a moment at its deepest, and out again
    way[5] = [.02, .06, 0]                                                               # there the hand shakes a little to the side
    edge = np.tile([0, 0, 1.0], (1, 9, 1))
    r = ss.judge("rapier", way, line, edge, [5], f, point=True)[0]
    assert r["ok"] and set(r["degrees"]) == {2, 3, 4}
    way[2:5, 1] = way[2:5, 0] * 1.4                                                      # the same stab, sliding sideways as it goes in
    assert not ss.judge("rapier", way, line, edge, [5], f, point=True)[0]["ok"]


def test_the_fastest_moments():
    v = np.ones(80) * .1
    v[20], v[22], v[60] = 2, 1.9, 1.5
    assert ss.fastest(v) == [20, 60]


def jump(n=41, pull=2.0, height=1.8):
    t = (np.arange(n) - (n - 1) / 2) / FPS
    return np.stack([3 * t, 0 * t + 1, 2 - .5 * pull * fc.EARTH * height / fc.PERSON * t ** 2], -1), np.arange(n)


def test_a_true_fall_passes_and_its_pull_is_read():
    for h in (1.8, 5.0):
        c, f = jump(height=h)
        rows, alike = fc.fly(c, f, [(0, 40)], [], h, FPS)
        assert rows[0]["ok"] and rows[0]["off"] < .01 and abs(rows[0]["pull"] - 2) < .01 and alike


def test_hanging_at_the_top_and_steering_are_found():
    c, f = jump()
    hang = c.copy()
    hang[14:27, 2] = c[14, 2]
    assert not fc.fly(hang, f, [(0, 40)], [], 1.8, FPS)[0][0]["ok"]
    steer = c.copy()
    steer[20:, 1] += np.linspace(0, .4, 21)
    assert not fc.fly(steer, f, [(0, 40)], [], 1.8, FPS)[0][0]["ok"]
    assert all(r["ok"] for r in fc.fly(steer, f, [(0, 40)], [20], 1.8, FPS)[0])          # a push in that frame explains it
    up = c.copy()
    up[:, 2] = 4 - c[:, 2]
    assert fc.fly(up, f, [(0, 40)], [], 1.8, FPS)[0][0]["why"] == "it doesn't fall"


def test_the_repair_falls_freely_and_leaves_both_ends_alone():
    c, f = jump()
    hang = c.copy()
    hang[14:27, 2] = c[14, 2]
    hang[20:, 1] += np.sin(np.linspace(0, np.pi, 21)) * .2
    assert not fc.fly(hang, f, [(0, 40)], [], 1.8, FPS)[0][0]["ok"]
    for pull in (None, 3 * fc.EARTH):
        line = fc.through(hang, FPS, pull)
        r = fc.fly(line, f, [(0, 40)], [], 1.8, FPS)[0][0]
        assert r["ok"] and r["off"] < .01 and np.allclose(line[[0, -1]], hang[[0, -1]])
    assert abs(r["pull"] - 3) < .01
    assert np.allclose(fc.through(c, FPS), c)                                            # a true fall is left as it is


def test_two_worlds_in_one_clip():
    a, _ = jump(pull=1.2)
    b, _ = jump(pull=3.0)
    c, f = np.concatenate([a, b]), np.arange(82)
    rows, alike = fc.fly(c, f, [(0, 40), (41, 81)], [], 1.8, FPS)
    assert all(r["ok"] for r in rows) and not alike
    assert fc.fly(c, f, [(0, 40), (41, 47)], [], 1.8, FPS)[1]                             # seven frames are too few to say how hard it pulls


def test_flights_are_found_by_the_feet():
    low = np.zeros(60)
    low[20:35], low[50:52], low[57:] = .1, .1, .1                         # a jump, a step too short to count, one the clip ends in
    assert fc.flights(low, np.arange(100, 160)) == [(119, 135)]


def test_the_middle_of_a_body():
    J = {k: np.zeros((3, 3)) for _, a, b, _ in fc.PARTS for k in (a, b)}
    assert np.allclose(fc.middle(J), 0) and abs(sum(p[0] for p in fc.PARTS) - 1) < .01


def wave(n=121, d=3):
    """A held pose, a fast blow, a slow way back: the sort of curve a hit has."""
    t = np.arange(n, dtype=float)
    s = 1 / (1 + np.exp(-(t - 45) / 1.6))
    return np.stack([s * (1 + .3 * c) - .4 * np.exp(-((t - 80) / (12 + c)) ** 2) for c in range(d)], 1)


def test_few_keys_hold_the_curve_on_and_between_the_frames():
    y = wave()
    k, V, i, o = tk.fit(y, [45], .004)
    x = np.arange(0, 120.01, .5)
    d = np.abs(tk.at(k, V, i, o, x)[::2] - y).max()
    assert d <= .004 + 1e-9 and len(k) < len(y) / 5 and 45 in k and {0, 120} <= set(k)
    into, out = tk.slopes(y)
    between = (y[:-1] + y[1:]) / 2 + (out[:-1] - into[1:]) / 8        # the smooth way halfway between two frames
    assert np.abs(tk.at(k, V, i, o, x)[1::2] - between).max() <= tk.HALF * .004 + 1e-9
    V = V.copy()
    V[len(V) // 2] += .02                                            # one key moved by hand: the same measure must see it
    assert np.abs(tk.at(k, V, i, o, x)[::2] - y).max() > .015


def test_a_loop_has_one_slope_at_its_seam():
    t = np.linspace(0, 2 * np.pi, 41)
    y = np.stack([np.sin(t), np.cos(2 * t)], 1)
    k, V, i, o = tk.fit(y, [], .01, loop=True)
    assert np.allclose(i[-1], o[0]) and np.abs(tk.at(k, V, i, o, np.arange(41.0)) - y).max() <= .01 + 1e-9
    k, V, i, o = tk.fit(y, [], .01)
    assert not np.allclose(i[-1], o[0], atol=1e-6)                    # without the word it runs through the seam with two


def test_only_the_two_end_halves_are_left_out_of_the_comparison():
    m = tk.judged(41)                                                    # 21 frames and the 20 halves between them
    assert m[1] == 0 and m[-2] == 0 and m.sum() == 39 and m[::2].all()


def test_the_walk_along_the_chain_is_the_plain_solution():
    rng = np.random.default_rng(3)
    for loop in (False, True):
        for m in (2, 5, 9):
            D, E, R = rng.uniform(2, 3, m + (0 if loop else 1)), rng.uniform(-.4, .4, m), rng.normal(size=(m + (0 if loop else 1), 2))
            a = np.arange(m)
            b = (a + 1) % m if loop else a + 1
            A = np.diag(D)
            for j in range(m):
                A[a[j], b[j]] += E[j]
                A[b[j], a[j]] += E[j]
            assert np.allclose(tk.chain(D, E, R, a, b, loop), np.linalg.solve(A, R), atol=1e-12), (loop, m)


def test_turns_without_jumps_of_sign():
    a = np.linspace(0, 6, 50)
    q = np.stack([np.cos(a / 2), np.sin(a / 2), 0 * a, 0 * a], 1)
    r = q * np.where(np.arange(50) % 7 < 3, -1, 1)[:, None]
    out = tk.one_way(r)
    assert np.abs(np.diff(out, axis=0)).max() < .1 and np.allclose(np.abs((out * q).sum(1)), 1)


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
