# A movement set: moves that belong together

Read this for walk, run, sprint, dash, jump, roll, slide, vault, climb, wall run: everything a player strings together himself. It isn't thirty clips. It is a few shared poses with clips between them. Ours is a set of that size, played on R15 and R6 in Roblox Studio.

## The clips

1. **Choose the shared poses first:** standing ready, one frame of the sprint and its mirror, falling, hanging, climbing. Every clip begins in one and ends in one, to the last digit.
2. **Write beside every clip:** does it loop; the frame the feet leave the floor and the frame they are back; for walls, where hands and feet touch, how high the wall was and how far off he stood; from which frame the player may do something else.
3. **Mirror every clip once** and pick the side by the foot that is on the floor.
4. **A loop's seam** needs one slope, not only one pose. `thin_keys.py --loop` does that. Without it he halts for a moment every round.

## Legs in eight directions

- All eight directions of one gait have the same length and the same ground a round. Frame 0 is the left foot touching, half a round later the right one. Only then can they be mixed.
- **Hips turn into the way, the chest stays on the aim:** 35 to 40 degrees for the forward diagonals, 50 to 55 for the sides, the waist takes the rest. Backward the hips stay square.
- **Side steps are uneven:** a long open step, then a shorter one that crosses in front. Even steps look like a crab.
- **There are two sets of hips:** ahead, diagonals ahead and sides turn into the way; the three backward ones turn the other way. Neighbours inside a set can be blended. Never blend across the two sets: the feet slid by 36 to 68 percent of the way. Change the set foot by foot, each while it is in the air.
- **Halfway between walk and run the soles sink** .15 to .25 studs, because both bend their knees at other moments. Lift the hips by the deepest sole while two gaits are mixed.
- **Numbers that worked:** two running steps .63 s, sprint .57, walk and crouch .8. A change of direction: outer foot planted far out, hips down by a fifth of a leg within .2 s, off after another .15.

## Who owns what

- **The clip owns the body, the rules own the way.** Take the way of the hips over the floor out of the clip and let the game move him. In the air the game uses one gravity. A clip that rises and falls by its own numbers never meets a floor of another height.
- **Walls differ.** Stretch the way to the wall and up it, never the pose at the edge. One vault served walls from 2.4 to 4.2 studs, one climb 6 to 11.
- **From one move into the next** in 6 to 8 frames: blend the joints, then look at hands and feet again. In the blend a sole sinks into the floor and an arm into the wall although both clips are clean. Lift the sole by hip and knee, tuck the arm. Knees and elbows only ever bend their own way.
- **A guard that keeps arms out of walls** belongs only where the clip doesn't know the wall: running past one, falling beside one. In a wall run or a climb it bends the arm away from the pose that was made for that wall.

## Try it

1. **Random presses first, outside the engine.** A minute of play takes a second there. Half an hour of it found what no hand-made test did: a wall run begun in a corner, a hang from the last stud of a ledge, a climb begun too low.
2. **Then real keys.** Random presses never push at one wall for ten seconds. A player does. At a wall he can't pass let him brake an arm's length before it and stand; met at a slant he turns and runs along it.
3. **From the player's own camera.** What a runner leaves behind, a ring of air or an after-image, flies past that camera a tenth of a second later. Fade it by its distance from the eye: gone at 5 to 6 studs, whole from 11.

After-images: show a copy only once the body is half its height away from it, or it lies on his clothes in patches. What he slides under becomes see-through while it stands between the camera and him.
