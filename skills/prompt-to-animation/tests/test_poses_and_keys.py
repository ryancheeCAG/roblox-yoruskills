"""python -m pytest tests, or python tests/test_poses_and_keys.py. No Blender needed. The body is a block one: its shoulder joint lies at the inside of the arm block
and its feet are of one piece, the two things that go wrong when the tools think of a person."""
import json
import math
import os
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "video-model-to-editable-animation" / "scripts"))
import through_check as tc
import write_poses as wp
from move_keys import Curve, Move

SPACE = dict(hips=[0, 0, 2], waist=[0, 0, 2.4], chest=[0, 0, 3.2], neck=[0, 0, 4], head=[0, 0, 4.66])
for x, s in (("L", 1), ("R", -1)):
    SPACE.update({"shoulder" + x: [s, 0, 3.763], "elbow" + x: [s * 1.4995, 0, 3.0346], "wrist" + x: [s * 1.4995, 0, 2.275], "hand" + x: [s * 1.4995, 0, 2.0319],
                  "hip" + x: [s * .5, 0, 2], "knee" + x: [s * .5, 0, 1.1781], "ankle" + x: [s * .5, 0, .2519], "toe" + x: [s * .5, -.32, .06]})
EDGES = {x: [[s * .5, -.5, 0], [s * .5, .5, 0]] for x, s in (("L", 1), ("R", -1))}
HERE = tempfile.mkdtemp()
FILE = os.path.join(HERE, "joints.json")
json.dump(dict(space=SPACE, edges=EDGES), open(FILE, "w"))
S = wp.rest(FILE)
U0, F0 = S["elbowR"] - S["shoulderR"], S["wristR"] - S["elbowR"]


def move(frames=60):
    m = Move(FILE, frames)
    m.body(0, (0, 0, 0), (0, 5, 0), (0, 0, 0), (0, 0), .9)
    m.stand("L", -9, 99, (.5, -.32, 0)), m.stand("R", -9, 99, (-.5, -.32, 0))
    return m


def joints(m, f):
    for c in m.c.values():
        c.done()
    cell = m.moment(f)[0]
    return {k: np.array(v) for k, v in cell["joints"].items()}, cell


def sole(J, cell, x, e, plan):
    """An edge of a sole in the world: the joints are told from the hips' own height, the plan says where the hips are."""
    F = np.array(cell["exact"]["feet"][x])
    return J["ankle" + x] - J["hips"] + np.array(plan["hips"]) + F @ (S[e + x] - S["ankle" + x])


# ---- the arm
def test_an_elbow_is_a_hinge():
    for to, pole in (((.3, -.9, .2), (-.5, 0, -1)), ((0, -1.2, .4), (-1, 0, 0)), ((.8, .5, -.6), (0, 1, .2))):
        U, L, e, w = wp.hinge(U0, F0, np.array(to, float), np.array(pole, float))
        K = U.T @ L
        assert np.allclose(w, to, atol=1e-6) and np.allclose(e + L @ F0, w, atol=1e-9)
        assert abs(K[0, 0] - 1) < 1e-9 and np.isclose(np.linalg.det(U), 1)          # the forearm turns about the body's own sideways line and nothing else


def test_a_block_arm_is_shorter_than_its_parts():
    far, parts = wp.span(U0, F0), np.linalg.norm(U0) + np.linalg.norm(F0)
    assert far < .96 * parts
    U, L, e, w = wp.hinge(U0, F0, np.array([0, -5.0, 0]), np.array([0, 0, -1.0]))
    assert np.isclose(np.linalg.norm(w), far)                                        # out of reach: as far as it goes, not longer
    straight = np.array([0, 0, -.8]), np.array([0, 0, -.7])
    assert np.isclose(wp.span(*straight), 1.5)                                       # an arm that hangs in one line loses nothing


# ---- the foot
def test_a_foot_of_one_piece_tips_over_its_edge():
    for heel, e in ((35, "front"), (-20, "back")):
        a, F = wp.planted(S, "L", (.7, 1.0), 25, heel)
        flat, F0_ = wp.planted(S, "L", (.7, 1.0), 25, 0)
        p, q = (k + R @ (S[e + "L"] - S["ankleL"]) for k, R in ((a, F), (flat, F0_)))
        assert np.allclose(p, q) and abs(p[2]) < 1e-9
        assert (a + F @ (S["toeL"] - S["ankleL"]))[2] > (flat + F0_ @ (S["toeL"] - S["ankleL"]))[2] + .01


def test_a_foot_with_a_toe_joint_comes_up_on_its_ball():
    T = {k: v for k, v in S.items() if not k.startswith(("front", "back"))}
    a, F = wp.planted(T, "L", (.5, 0), 0, 40)
    assert np.allclose(a + F @ (T["toeL"] - T["ankleL"]), [.5, 0, T["toeL"][2]])


# ---- poses there and back
def test_a_turn_reads_back():
    for a in ((0, 0, 0), (-120, 34, -12), (170, -25, 8), (30, 112, 5)):
        assert np.allclose(wp.turned(*wp.angles(wp.turned(*a))), wp.turned(*a), atol=2e-3), a


def test_limbs_keep_their_length_in_every_pose():
    m = move()
    m.body(30, (40, 30, 10), (70, 50, -10), (10, 0, 0), (.2, .4), .6)
    m.arm("R", 0, (0, 0, .5), (.5, 0, -1)), m.arm("R", 30, (90, 60, 1.0), (1, 0, 0))
    for f in range(0, 31, 3):
        J, _ = joints(m, f)
        for a, b in (("knee", "hip"), ("ankle", "knee"), ("elbow", "shoulder"), ("wrist", "elbow")):
            for x in "LR":
                assert np.isclose(np.linalg.norm(J[a + x] - J[b + x]), np.linalg.norm(S[a + x] - S[b + x]), atol=1e-3), (f, a, x)


# ---- what lies between the keys
def test_a_curve_never_runs_past_its_keys():
    c = Curve()
    for t, v in ((0, 0), (10, 5), (12, 5), (20, -3), (40, -2.9)):
        c.key(t, v)
    c.done()
    v = np.array([c.at(t)[0] for t in np.arange(0, 40.1, .25)])
    assert v.max() <= 5 + 1e-9 and v.min() >= -3 - 1e-9 and np.allclose(v[40:49], 5)


def test_a_compass_goes_the_short_way_round():
    c = Curve(1)
    c.key(0, [170.0]), c.key(10, [-170.0])
    assert abs(math.cos(math.radians(c.done().at(5)[0])) + 1) < 1e-9


def test_a_foot_that_stands_stands():
    m = move()
    m.body(30, (30, 20, 0), (50, 30, 0), None, (.5, -.8), .7)
    at = []
    for f in range(0, 31):
        J, cell = joints(m, f)
        plan = m.moment(f)[1]
        at.append(sole(J, cell, "L", "front", plan))
        assert min(sole(J, cell, x, e, plan)[2] for x in "LR" for e in ("front", "back")) > -1e-3, f      # and never goes through the floor
    assert np.ptp(np.array(at), axis=0).max() < 2e-3


def test_a_step_leaves_and_lands_without_a_jump():
    m = move()
    m.st["R"] = []
    m.stand("R", -9, 15, (-.5, -.32, 0), leave=40), m.stand("R", 33, 99, (-.5, -2.0, 0), land="heel"), m.step("R", 15, up=.4, out=.3)
    m.body(33, (10, 5, 0), (0, 5, 0), None, (0, -.9), .85)
    p = []
    for f in np.arange(8, 45, .5):
        J, cell = joints(m, f)
        plan = m.moment(f)[1]
        p.append(J["ankleR"] - J["hips"] + np.array(plan["hips"]))
        assert min(sole(J, cell, "R", e, plan)[2] for e in ("front", "back")) > -2e-3, f
    p = np.array(p)
    assert np.linalg.norm(np.diff(p, 2, axis=0), axis=1).max() < .06                 # its speed never changes at once
    assert p[:, 0].min() < -.7 and p[:, 2].max() > .5                                 # out to its own side, and up


def test_a_cut_lies_on_one_plane_with_its_edge_ahead():
    m = move()
    m.cut([(10, -140), (20, 0), (28, 120)], lean=34, ahead=(0, -8))
    L, E = np.array([m.c["blade"].k[f] for f in range(10, 29)]), np.array([m.c["edge"].k[f] for f in range(10, 29)])
    n = np.cross(L[0], L[6])
    assert np.abs(L @ (n / np.linalg.norm(n))).max() < 1e-6                          # one flat plane
    way = np.diff(L, axis=0)
    assert ((way / np.linalg.norm(way, axis=1)[:, None]) * E[:-1, :3]).sum(1).min() > .97         # the cutting side goes first
    assert np.allclose(L[10], wp.way(0, -8)) and L[-1][0] > 0                        # over the middle, and away to the left


def test_nobody_steers_in_the_air():
    m = move(80)
    m.body(20, at=(0, 0), height=.9), m.body(50, at=(0, -3), height=.9), m.air(20, 50)
    for c in m.c.values():
        c.done()
    p = np.array([m._hips(f)[1] for f in range(20, 51)])
    assert np.allclose(np.diff(p[:, 1], 2), 0, atol=1e-9) and np.allclose(np.diff(p[:, 2], 2), np.diff(p[:, 2], 2)[0], atol=1e-9) and np.diff(p[:, 2], 2)[0] < 0


# ---- what goes through what
def test_how_deep_two_boxes_are_in_each_other():
    n, I, h = 3, np.repeat(np.eye(3)[None], 3, 0), np.array([.5, .5, .5])
    x = np.array([[2.0, 0, 0], [.8, 0, 0], [.8, .9, 0]])
    assert np.allclose(tc.push(np.zeros((n, 3)), I, h, x, I, h), [-1, .2, .1])
    a = math.radians(45)
    Z = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])[None]
    assert np.allclose(tc.push(np.zeros((1, 3)), I[:1], h, np.array([[1.1, 0, 0]]), Z, h), .5 + math.sqrt(.5) - 1.1)


def test_a_corner_that_pokes_into_a_face():
    # a box that stands on its corner: the long way through it lies along X
    turned = np.array([[1, 1, 1], [-math.sqrt(1.5), math.sqrt(1.5), 0], [-math.sqrt(.5), -math.sqrt(.5), math.sqrt(2)]]) / math.sqrt(3)
    h = np.array([.5, .5, .5])
    for away in (1.2, 1.3):
        got = tc.push(np.zeros((1, 3)), np.eye(3)[None], h, np.array([[away, 0, 0]]), turned[None], h)[0]
        assert np.isclose(got, .5 + math.sqrt(3) / 2 - away), got


def test_a_forearm_in_the_chest_gets_no_extra_room():
    up = {"LowerTorso": None, "UpperTorso": "LowerTorso", "Head": "UpperTorso"}
    for x in ("Left", "Right"):
        up.update({x + "UpperArm": "UpperTorso", x + "LowerArm": x + "UpperArm", x + "Hand": x + "LowerArm", x + "UpperLeg": "LowerTorso", x + "LowerLeg": x + "UpperLeg", x + "Foot": x + "LowerLeg"})
    assert tc.room(up, "LeftHand", "LeftLowerArm") is None and tc.room(up, "UpperTorso", "LeftUpperArm") is None
    assert tc.room(up, "LeftUpperArm", "LeftHand") == tc.room(up, "RightFoot", "RightUpperLeg") == 2
    assert tc.room(up, "UpperTorso", "LeftLowerArm") == tc.room(up, "RightLowerLeg", "LowerTorso") == tc.room(up, "LeftHand", "RightUpperArm") == 1
    up.update({"twist": "LeftUpperArm"})                                            # a bone that only helps the skin is no limb of its own
    assert tc.room(up, "LeftUpperArm", "LeftHand") == 2


def test_a_drawn_arm_keeps_its_bend_on_another_body():
    way = np.array([.6, -.8, 0])
    straight = wp.as_far(way * .549, .549, U0, F0)                                    # a person's arm in metres, stretched out: 0.291 and 0.258
    assert np.isclose(np.linalg.norm(straight), wp.span(U0, F0)) and np.allclose(wp.unit(straight), way)
    assert np.isclose(np.linalg.norm(wp.as_far(way * .40, .549, U0, F0)) / wp.span(U0, F0), .40 / .549)


def test_two_edges_that_cross():
    c, h = math.sqrt(.5), np.array([.5, .5, .5])
    X, Y = np.array([[1, 0, 0], [0, c, -c], [0, c, c]]), np.array([[c, 0, c], [0, 1, 0], [-c, 0, c]])       # one roof along X, on it one along Y, upside down
    assert np.isclose(tc.push(np.zeros((1, 3)), X[None], h, np.array([[0, 0, 1.3]]), Y[None], h)[0], math.sqrt(2) - 1.3)


def test_a_blade_in_a_body_is_found_and_one_beside_it_is_not():
    blade = tc.skin(np.array([[0, 0, 0], [0, -4, 0], [0, -4, .1], [0, 0, .1]], float), np.array([[0, 1, 2], [0, 2, 3]]), .1)
    box, I, h = np.array([[.3, -2, 0], [.9, -2, 0]]), np.repeat(np.eye(3)[None], 2, 0), np.array([.5, .5, .5])
    d, k = tc.inside(np.repeat(blade[None], 2, 0), box, I, h)
    assert np.isclose(d[0], .2) and d[1] < 0 and abs(blade[k[0]][1] + 2) < .5
    assert tc.runs(np.array([0, .1, .3, .2, 0, .5]), np.arange(6) / 2, .15) == [(1.0, 1.5, 1.0, .3), (2.5, 2.5, 2.5, .5)]


def test_the_weapon_is_read_from_the_hand_to_its_far_end():
    from read_key_sheet import near_to_far
    got = near_to_far([[100, 10], [60, 10], [0, 10]], [[62, 12], [300, 300]])
    assert [list(map(float, p)) for p in got][-1] == [0.0, 10.0]


if __name__ == "__main__":
    bad = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            try:
                f()
                print("ok  ", k)
            except Exception as e:
                bad += 1
                print("BAD ", k, type(e).__name__, e)
    sys.exit(bad > 0)
