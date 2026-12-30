# Fights: two bodies, real hits

Read this when somebody or something is hit. Numbers are for 60 frames a second and a body five studs high (a stud is a fifth of the body). They come from eight fights we made this way on R15 and R6: with swords, with bare hands, one with thrown energy.

## Write the list of touches first

Before any key: which hand, foot or blade, on what, from which frame to which, and what it does there. One line each.

| From | To | What | On what | Does |
|---|---|---|---|---|
| 57 | 62 | blade, edge | his guard | bites, both stand still |
| 58 | 80 | his soles | floor | slides back |
| 141 | 144 | right foot | his chest | pushes off |

Everything later hangs on this list: the checks read it, the effects start by it, the camera is set by it. Give every touch whole frames. A foot that leaves the floor on half a frame jumps sideways for one.

**Then make the hardest few seconds first,** finished, seen from two sides, without a cut. If they don't work, nothing round them is worth keying.

## The damaging side goes first

A sword that hits with its flat looks like a stick, and people feel it before they know why.

| Weapon | Goes first |
|---|---|
| Sword, katana, knife | the cutting edge |
| Axe | the blade's edge, never the cheek |
| Hammer | the flat face, never the side |
| Pan, shovel, shield | the flat front |
| Spear, rapier, drill, any stab | the point, or an edge when it sweeps |

1. Look at the model first: which of its own axes does the damaging side look along? Write that down once for each weapon.
2. `strike_side.py -- --object Sword --sides -Z --hits 57,101` measures the angle between the way the blade moves and that side. **At most 25 degrees while it is in the target. 10 is normal.** Add `--point` for a stab: it then has to travel along its own line, not slide in sideways. One of our fencer's five quick stabs did, by 56 degrees. This script found it after the film was made.
3. When it is wrong, turn the weapon about its own line inside the fist, during the wind-up. The script says by how much. Arms, timing and the way of the tip stay as they are. Spread the turn: never more than 25 degrees from one frame to the next.
4. Two arms can't bring every side to the front. A long blade in two hands on a block body cuts from 110 degrees on the right of the chest to about 15 on the left. So turn the chest with the blow instead of twisting the arms.

## What makes a blow strong

- **Hips first, blade last.** The blade still goes back while the hips already step forward: 6 to 9 frames with a heavy sword.
- **Every cut has its own bow.** Up a little in the wind-up, down at the hit by .25 to .45 studs, .5 to .7 with a heavy weapon, up again.
- **The free arm works against it:** ahead in the wind-up, thrown back in the hit. A hand with nothing to do holds the scabbard, guards or takes the floor.
- **A heavy blade never stops dead.** It runs on for 14 to 20 frames and pulls him into a step.
- **The end pose of one blow is the wind-up of the next.** Cuts in a fast burst lie 6 to 8 frames apart, four in a row at most. Then a breath.
- **The one who strikes closes the distance with his feet.** An arm that reaches is weak.

## The hit itself

- **Depth.** The blade or the fist is .05 to .4 studs inside the other body in the frame of the hit. Less looks like a miss, more like a ghost. Measure it along the way the fist came in. To the nearest surface a chest one stud thick never reads more than .5, even with the fist sticking out of the back.
- **Hit stop.** Both bodies stand still together, then go on: 2 or 3 frames for a parry or a quick cut, 5 or 6 for a real hit, 7 to 9 for the biggest. Light and dust go on during it.
- **The one who is hit answers from the place of the blow.** That part goes first, then the chest, then the hips, in the direction of the blow. Never the same answer twice in one fight.
- **After the last hit look on.** The quiet frames at the end are where forgotten things stand about.

## In the air

Nobody steers up there. Speed, height and spin are made before the feet leave the floor. The weighted middle of the body then follows one falling curve until the landing, whatever arms and legs do. A tuck spins faster, a stretched body slower.

`flight_check.py -- --air 40:66` measures it, on the body's real flights: name them, a climb looks the same to the script. When it fails, `--fix new.blend` moves the hips until the middle falls freely; take-off and landing stay where they are. Is the jump then too high or too flat, change its length. Bending the middle of the curve never looks right. In our fights the bodies fall at .8 to 1 times the earth's pull and leave their curve by at most one hundredth of their height. Keep one pull for a whole clip. A jump the player controls falls harder: ours 3.5 times.

## Bodies in each other

- Every body is made in a file of its own, facing -Y, on the same frame numbers. `together.py` puts them in one scene, `through_check.py` then looks at each pair of parts, of one body and of both, and at the blade between the frames too. Do it as soon as both are posed, not at the end: where they stand is a guess until then.
- Write the second body's distances down as the first one sees them. The one who is hit doesn't move before the blow is there, not by one frame.
- Look at every pair of parts in every frame, not only at the hits. Two fighters close together brush each other all the time: up to about .15 studs nobody sees.
- With a blade in each hand he has to stand far enough off that the guard passes outside the other's chest.
- A foot that lands higher or lower than you keyed it: look at the clean-up first. It may have pushed the other knee out of the way and the kicking leg with it.

## On R6

- The blocks touch at other places than R15 does. Check every hit again on R6.
- In a tuck, a roll or a deep crouch an arm block can go through the head. Open it sideways by the least that clears, eased in and out over five frames.
- Where a fist would go through a head that ducks, give back part of the lift the R6 rule adds to the arm's top.

## When it feels like a puppet

Eyes first, then weight, then hips, chest, limb. And finish every move, down to the breath after it.
