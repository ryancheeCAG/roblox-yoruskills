---
name: prompt-to-animation
description: Make a game animation from one sentence, with no mocap and no video to trace, for Roblox R15, Roblox R6 and Unreal's mannequin. An image model draws twelve key poses on your own body with colored joint points, Claude reads the points, poses the rig, keys everything between by hand in Blender, checks every joint and works R6 out from the finished R15. Use when someone wants a sword combo, martial arts, a gun move, a kick, a dodge or any other move made from a description or a picture, a fight in which somebody is really hit, a whole movement set, weapon holds or first-person swings, or new animations for a game that has some, wants the same move on several bodies, or says "animate this" without having footage. Not for turning a video into animation (use video-to-roblox-mocap).
---

# Prompt to animation

One sentence in, an editable Blender action out, on every body asked for. It conducts three other skills and doesn't replace them. Load each one when its step comes:

| Step | Skill |
|---|---|
| Joint points, reading the drawings, joint and twitch checks | `video-model-to-editable-animation` |
| Timing, arcs, overlap, the audit | `keyframe-coach` |
| The R15 and R6 rigs, weapons in the hand | `video-to-roblox-mocap` |

All of them are in the same repository, https://github.com/yorusd1/yoruskills. If one is missing, say so and name it before you start. Blender 5 or newer and Python with numpy, scipy and opencv-python are needed.

The scripts, step by step (`HERE` is this skill's `scripts` folder, `EDIT` the folder of `video-model-to-editable-animation`, `MOCAP` the one of `video-to-roblox-mocap`; `blender` is always called with `-b --factory-startup`):

| Step | Script | What it does |
|---|---|---|
| 1 | `blender ... -P HERE/make_person.py -- person.blend` | A plain jointed person with human proportions, to draw from and to pose on. Not needed if you have Unreal's mannequin |
| 1 | `blender ... --python MOCAP/scripts/make_rigs.py -- MOCAP/assets/rig_spec.json plain-rigs.blend` | The plain R15 and R6 |
| 1 | `blender ... person.blend -P HERE/hold_weapon.py -- person.blend` | Puts a plain stand-in sword in the right hand, or your own model with `--object NAME`. `--sizes pommel,guard,tip` gives the stand-in the lengths of the real weapon. Skip it for empty hands. Run it on `plain-rigs.blend` too |
| 1 | `blender ... person.blend -P HERE/first_pictures.py -- pictures --weapon Sword` | Front, three-quarter and side with joint points, lines and the weapon's pink points, plus `figure.json` with the limb lengths. Leave `--weapon` off for empty hands |
| 4 | `python EDIT/scripts/read_key_sheet.py sheet.png 4 3 --weapon` | Finds the colored points on the sheet and names the joints. Look at the picture it writes, every time |
| 4 | `python EDIT/scripts/lift_points.py sheet.points.json figure.json sheet.joints.json` | Turns flat points and real limb lengths into joints in space |
| 4 | `blender ... person.blend -P HERE/pose_from_points.py -- sheet.joints.json poses.blend --points sheet.points.json --weapon Sword` | Turns the rig's bones until it stands like that, keeps standing feet on one spot, keys the twelve poses. What you decide for each pose is in `sheet.plan.json` |
| 4 | `python HERE/write_poses.py poses.json pictures/joints.json poses.joints.json` | A pose in numbers instead of a drawing: the two extremes you send along, a cell the drawing got wrong. With `--read` the other way round: the drawn sheet as numbers you can correct |
| 4 | `blender ... poses.blend -P HERE/first_pictures.py -- check --weapon Sword --frames 0,20,40` | One picture of these frames, to lay beside the drawn sheet |
| 4, 8 | `blender ... poses.blend -P EDIT/scripts/human_limits.py --` | Every joint, every frame: could a person do this? |
| 5 | your own small file with `from move_keys import Move` | Everything between the drawn poses, in the words of a body: turn the chest, stand on this spot, step, cut on one plane, tremble. The top of `move_keys.py` says every word it knows. `pose_from_points.py` then puts the result on the rig |
| 5 | `blender ... take.blend -P HERE/flight_check.py -- --air 40:66` | In the air: does the body follow one falling curve? `--fix new.blend` puts it right |
| 5 | `blender ... take.blend -P HERE/thin_keys.py -- thin.blend` | Few keys instead of one on every frame, held between the frames too |
| 7 | `blender ... take.blend -P EDIT/scripts/r6_follow.py -- "take - R6.blend"` | Makes the R6 from the finished R15 |
| 8 | `blender ... take.blend -P HERE/strike_side.py -- --object Sword --hits 24,61` | Does the edge, the flat face or the point go first in every hit? |
| 8 | `blender ... first.blend -P HERE/together.py -- scene.blend --add second.blend=180,0,-7` | Two bodies, each made in a file of its own, in one scene: turned by so many degrees and moved there. For the next line and for the film |
| 8 | `blender ... take.blend -P HERE/through_check.py -- --weapon Sword=RightHand` | What goes through what: the blade through a body, a forearm through a chest, one body through the other, a foot through the floor |
| 8 | `blender ... take.blend -P EDIT/scripts/twitch_check.py --` | Snaps, flicks and wobbles, also between the frames |
| 8 | `anatomy_check.py`, `leg_surfaces.py`, `grip_check.py` in `EDIT/scripts` | Limbs, legs and the weapon in the hand, for bodies that aren't made of blocks |

`body_points.py` in `HERE` is what the others share. `EDIT/references/source-pictures.md` has the long version of steps 1 to 5 with our numbers. Read it before step 1.

**Then the page that fits the job.** The steps below make one move. These pages say what changes:

| The job | Read first |
|---|---|
| Somebody or something is hit, two bodies, a blow in the air | `references/fights.md` |
| Walk, run, dash, jump, roll, vault, climb: moves a player strings together | `references/movement-set.md` |
| How a body stands, aims and runs with a weapon; swings in first person | `references/weapon-holds.md` |
| New animations for a game that already has some | `references/into-a-game.md` |
| A film of it, or a game's effects on it | `references/films-and-effects.md` |

## Ask first, in one go

Skip what the request already answers. Never guess the first three.

1. **Which bodies?** R15, R6, Unreal's mannequin, their own rig. More than one is normal.
2. **What is in the hands?** Nothing, a sword (one hand, two hands, a scabbard), a gun with a magazine, something else. What does the free hand do? An empty hand that floats looks wrong: let it hold the scabbard, guard or balance.
3. **Is somebody hit?** Then a second body acts too, and every hit has to land on it.
4. **How long, and does it loop?** A short combo is 3 to 6 seconds. An idle or a run loops.
5. **Which image model, and may it cost something?** One sheet of twelve poses cost us 12 to 21 US cents with Nano Banana 3 at 4K. Say the price and wait for a yes. Without an image model you can pose the twelve moments by hand and go on from step 5.
6. **A character to put on it?** Same body, same joints.

## The steps

### 1. The body
`first_pictures.py` renders the empty body on a plain light floor: a colored point with a thin dark ring on every joint, thin lines between them, the body's own left side blue, its right side orange, spine white. Put the weapon in the hand first (`hold_weapon.py`), and look whether the grip really sits in the fist. It gets three pink points: pommel, guard and tip of a sword; butt, sight and muzzle of a gun. Keep to these colors: the script that reads the sheet looks for them. Three views.

**Use a body with human proportions here, even when the target is R15 or R6:** Unreal's mannequin, or the plain person of `make_person.py`. On a block body 7 of 12 poses were unusable: the wrong leg in front, arms sunk into the chest.

**Show the extremes you want.** An image model draws careful, half-hearted poses. Pose the body once at its furthest wound up and once at its furthest stretched out, and send those two pictures along.

### 2. The timing
Write the move down as twelve moments before anything is drawn, each with its time. Beside them the **list of touches:** which hand, foot or blade, on what, from which frame to which. The checks and the effects hang on that list. Learn the timing from good clips, picture by picture: how long the wind-up, how many frames the strike, how long the end pose stands. Take the numbers, never the move. What worked at 60 frames a second:

| Part | Frames |
|---|---|
| Wind-up of a big punch, held | 8 to 14 |
| Wind-up of a sword cut | 8 to 14 |
| Wind-up of a kick, then the kick itself | 10 to 16, then 6 to 10 |
| Strike of a fist, from back to stretched out | 5 to 6 |
| A blade across the body | 4 to 6 in the clips we studied. In our own cuts the blade turned 120 degrees in 3 to 6, the big finisher took 8, one slow rising cut 13 |
| End pose, drifting a little | 18 to 27; inside a fast combo 12 to 17; after the biggest hits 54 to 60 |
| From one hit to the next | 13 to 64, uneven on purpose. An even beat looks like a machine |

### 3. The key frames
Ask for **one sheet with twelve cells**, four across and three down, at 4K, the same body, seen from the side, every pose big in its cell. Send the pictures of step 1 with it. Describe each cell by what the body does: which foot is in front, how low the hips are, which way the chest turns, where each hand is, where the blade points. Don't write the name of a move, a character or a series. Ask for "colored joint points joined by thin lines" on every pose. The word skeleton gets you bones.

Never ask for the frames in between. About half of the ones we got were unusable.

**The drawing carries the move.** When a cell doesn't work, have it drawn again with clearer words. Posing it by hand instead gives you the stiff move you had before. Ask only for poses the target can take: two hands on a short handle at the belt can be drawn, but not reached by a block body.

**Stop here and show the sheet.** Ask which poses to change. Redrawing one costs less than animating it.

### 4. Onto the body
1. **Read the points** with `read_key_sheet.py`. What it gets wrong you correct in a small file and run it again; expect that in about a third of the cells. The hand that holds the weapon is often hidden: trust the weapon, not the hand.
2. **Give them depth** with `lift_points.py`. One picture shows none: every limb could point towards the camera or away from it. Decide from what covers what and from the poses before and after, and write it into `figure.json`.
3. **Pose the rig** with `pose_from_points.py`. Its first run writes a plan with a guess for every pose. Correct the plan and run it again. **Feet first:** one spot and one direction for every contact, the same numbers for as long as the foot stands. The drawn cells differ in size by 4 to 8 percent, so never measure a step from one cell to the next.
4. **Lay it beside the drawing** and look. Put swapped arms, extra arms and missing blades right by hand, or leave the cell out.
5. **Run `human_limits.py` on the twelve poses now**, before anything is keyed between them. A pose no person can do is cheap to repair here and expensive later. Hands, wrists and feet need it most: the drawing hardly shows them. A sword lies slanted in a fist, so its blade can go on in the line of the arm without breaking the wrist: set that once, on the weapon in the hand.

For R15 run step 3 again on `plain-rigs.blend` with the same `sheet.joints.json` and a plan of its own (`--plan r15.plan.json`): it keeps the directions of the limbs and scales the steps to the shorter legs.

### 5. Everything in between
Blocked poses alone are a slide show. Key the rest by hand. The quickest way we know is one small file for each body with `move_keys.py`: you write `m.body(98, chest=(-104, -4, -10))`, `m.stand("L", 11, 207, (.6, 1.7, -4))` or `m.cut(...)`, change a number, and thirty seconds later the whole move stands on the rig again and is checked. Keep that file: it is the move, and the next one starts from it.

- **Order:** hips, chest, shoulder, elbow, hand, tip of the weapon. Each a little after the one before.
- **Charge every big hit.** This is what makes it strong. Our first straight punches took the fist 1 to 3 studs from furthest back to stretched out, and they looked weak. The charged ones take it 5 on the R15. The fist goes a whole arm behind the shoulder, hips and chest turn away, the weight sits on the back leg, the other arm points at the target. Hold it. Then go.
- **A fist flies, it doesn't fold.** From behind the shoulder it goes down past the hip, under the shoulder and straight at the target, and the elbow opens on the way.
- **The hit stands still for a moment.** Nothing is frozen, it drifts.
- **One clean curve** for the tip of the weapon through each cut, and **the damaging side goes first:** the edge of a sword, the flat face of a hammer, the point of a spear. Turn the weapon in the fist during the wind-up until it does.
- **In the air nobody steers.** The weighted middle of the body falls on one curve from the last push to the landing. `flight_check.py` measures it and can put it right.
- **The hardest seconds first,** finished, from two sides. The easy parts wait.
- As few keys as hold the motion, so the curves stay editable. `thin_keys.py` thins them out and says how far it is off; run `twitch_check.py` after it.

### 6. Every body its own fit
Same moments, same frame numbers, its own keys. A block body stands and steps wider, or its arms end up in its chest. The mannequin has longer legs and walks further. A fist on the floor lies in line with its forearm, not with the chest.

What an R15 body can't do like a person, and what the scripts do about it:

- **A stretched arm is shorter than its parts,** 1.57 studs and not 1.64: the shoulder joint sits at the inside of the arm block. `reach` 1 already means the real one.
- **An elbow is one hinge.** Pushed sideways to reach a point it looks broken. Say where the elbow points and let the hand end where it can.
- **The foot is one stiff block.** It can't stand on its ball: when the heel comes up it tips over its front edge, and a landing heel over its back edge. Tipped over the ball, the edge is in the floor.
- **A thigh goes into the belly** when the two fold together past a right angle: about 0.2 studs deep at 100 degrees, 0.3 at 110, 0.65 at 140. A body that folds over a blow bends at the waist and pushes the hips back; the thighs stay under it.
- **A guard with both fists up** puts the forearms in the chest. Fists a little further out and ahead, elbows out to the side.

### 7. R6 last
Work it out from the **finished** R15 with `r6_follow.py`. The top of each arm and leg stands in for the elbow and the knee:

- The elbow bends: the arm's top goes down and back. It straightens: up and forward again.
- The knee lifts: the leg's top goes forward and up. In a crouch the torso comes down.
- A small bend (under about 35 degrees at the elbow, 45 at the knee) stays straight.
- Not all the way: up to about 80 percent. At 100 it looked exaggerated.
- A foot that stands, stands. When the R15 is on its toes its heel is up, and a block put at that height hangs. It goes straight down until it touches the floor, and never leaves the hip by more than 0.17 studs for it (`--hip-gap`; 0.45 for a character with trousers and thick shoes, which hide the gap). Where the leg is still too short, the whole body sinks a little, 0.25 studs at most.
- In a fast swing an elbow can stretch and bend again within a few frames. The block would jump out and back: let that turn start a little sooner and end a little later (`--ease`).
- A foot that is lifted only a little can flip its block. The script catches most of these by itself (`--short-step`). What is left: send the sole straight to its new place and let the block swing over it.
- **Judge R6 on a dressed body, or paint one side of every block.** An empty block looks the same after a quarter turn. A shoe doesn't: ours pointed sideways for half a move and nobody saw it on the empty body. Shoe, knee pad and sleeve point where the R15's knee and elbow do.

### 8. The checks
On the **saved and reopened** file, on every frame of every body, before anyone sees a preview:

1. `human_limits.py`: is this a pose a person can do? Repair from the hips outward, never only the joint it names.
2. `twitch_check.py`: does anything snap, flick or wobble?
3. Parts inside each other: `through_check.py` on the plain body, and for a mannequin or a dressed character also `anatomy_check.py` and `leg_surfaces.py`. The weapon fixed in the hand (`grip_check.py`, on the file as `reopen_action.py --armed` opens it), feet through the floor or sliding (the audit of `keyframe-coach`).
4. Every hit reaches the target, and `strike_side.py` says the damaging side goes first.
5. `flight_check.py` on every flight.
6. R6 on its own: the last lines of `r6_follow.py` say how high a standing foot still hangs, which blocks flick and which ones point sideways.

Write a check of your own for whatever went wrong twice, and try it on something broken first. One that can't fail says nothing.

### 9. Look at it
Render it at full speed and watch it, from the side and from the game's camera. **No check knows whether a move feels right.** Ours passed a punch that had no charge at all. Show it to the person, ask what feels weak, and go back to step 5.

### 10. The character
Put it on the same bones. For R6 join upper arm, lower arm and hand into one arm, thigh, shin and foot into one leg, both torso parts into one. Hair, coats, capes and sashes get keys of their own and move a little later than the body. A face can change on the hits. Thick boots need a little more floor: set the feet again.

## Deliver

- One Blender file per move with every body in it, the actions named, plus an export for each engine that was asked for.
- A short film of each body at full speed.
- Playing right in Blender is not playing right in the engine. Test it there, or say that you didn't:
  - **Roblox Studio:** an empty baseplate, the same R15 and R6 the move was made on, a real `Animator`. `KeyframeSequenceProvider:RegisterKeyframeSequence` plays a move in Studio without uploading it. Compare the parts with Blender while it plays: ours stayed within 0.08 studs.
  - **Unreal:** name the armature object `root`, 1 unit = 1 cm, export bones and keys only as FBX at 60 frames a second, and import it onto the mannequin's own skeleton (Unreal's Y is Blender's -Y). Read the bones back: ours were within 0.003 cm.
  - The weapon is no part of the skeleton: bring it in as its own mesh and move it with the hand.

## Never

- Trace a clip, or name a game, a series or a character in a prompt.
- Spend money without a yes.
- Call a skipped check passed.
