# Holding a weapon, and swinging it in first person

Read this for how a body stands, aims, runs and sprints with something in its hands, and for the player's own arms in first person. Ours cover 8 kinds of guns and 17 kinds of other weapons.

## Four holds for each kind of weapon

| Hold | What it is |
|---|---|
| Ready | nothing happens: he rests, the weapon hangs, lies on the shoulder or stands on the floor |
| Guard or aim | he is about to use it. This is the pose every blow and shot begins in and comes back to |
| Run | he can use it at once |
| Sprint | he can't: the weapon is out of the way |

Make them loops on the same clock as the legs. A breath takes 90 frames at rest, 60 to 120 in guard, and the chest moves by 1.2 to 1.8 degrees.

**Every kind has a shape of its own.** Fill the figure black and look: can you tell the hammer from the spear? A long sword runs with the blade across the shoulder, a katana point back and low, a rapier as one line with the arm, a pistol pumps in one hand. The shape also may not read as something else: a thick shaft with a round end held level in front of the hips does. Let it hang behind the leg.

| Matter | Number |
|---|---|
| Heavy blade, a step | rocks 5 to 8 degrees, 3 to 4 frames after the foot |
| Light blade in front | turns 3 to 6 degrees |
| One-handed blade in a run | 25 to 35 degrees below level, behind the hip |
| Big blade on the shoulder | 20 to 35 degrees above level |
| Two hands in front | blade 50 to 60 degrees up |
| Free arm in a run | swings as wide as without a weapon. The loaded one a third of that |
| Aiming a long gun | chest 40 to 50 degrees side-on, 12 to 16 forward, knees bent. A block body needs 55 to 64, or its arms hide the gun |
| Long gun on the run | 45 to 60 degrees across the chest, a tenth of a round behind it |
| Shot out of a run | on the aim within .09 s |

**What a block body can't do.** Its arm reaches 1.74 studs from the shoulder, and the forearm meets the chest's front edge. Two hands on a short handle can only be about 1.5 studs ahead and at chest height, never at the belt. When a pose moves the trunk by more than 8 degrees to be possible, look for another pose.

**Change of hold.** Count how far the handle turns inside the fist from one hold to the next. Over 90 degrees it spins in his hand while he starts to run. Turn the weapon in the earlier hold instead.

**Reloads.** Off the eye by .15 s, gun to the chest with the muzzle up, old magazine out by .30 of the time, new one touches at .52 and sits at .62, slap or bolt at .72 to .80, back on the eye at the end. The head looks at the gun, then at the target before the gun gets there. A magazine that is let go falls.

## First person: the arm swings, not the wrist

Our first swings were correct and dull: the hand stayed 60 cm from the eye and only turned. The blow was on screen for five frames, and what people saw was a wrist twisting at the edge of the picture. What fixed it:

1. **The whole arm is seen, in the slow moments too.** Wound up it is raised or folded across the chest, large and close: hand 36 to 45 cm from the eye. At the hit it is long: 74 to 80 cm. At the end it lies slanted across the lower view, the weapon still in the picture, and stays there.
2. **The arm always leaves the picture in a straight line.** If your arms are only forearms, make them longer than a real one, so no cut end and no elbow is ever seen.
3. **Three swings that run into each other:** right to left, back again, down from the other side. The end of one is the first frame of the next. The way home is a piece of its own and plays only when no click follows.
4. **The blow is seen for seven frames or more.** At the hit the weapon lies broadside to the eye. It trails behind the hand until then and whips through over about five frames.
5. **The damaging side goes first,** as in `fights.md`.
6. **The other arm works against it,** and the view goes along: 2 or 3 degrees away in the wind-up, exactly on the aim at the hit, 3 to 4 with the blow. Turn the view, never move it, and turn it off for players who asked for less motion.
7. Wrist under 55 degrees all the time.

Measure it before you show it: how far the hand travels, the share of the weapon's turn that comes from the arm, and in how many frames of the blow at least half of the weapon is in the picture. When you ask an image model for key poses here, say "one long straight arm, no elbow, no sleeves".
