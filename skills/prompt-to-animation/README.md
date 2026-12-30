# Prompt to animation

You write a move in one sentence. The skill turns it into an animation you can edit in Blender, for Roblox R15, Roblox R6 and Unreal's mannequin. No mocap, no video to trace.

## Start

Say this to Claude Code:

> Use prompt-to-animation: a samurai draw cut, for R15, R6 and Unreal.

It asks which bodies, what is in the hands, whether somebody gets hit, how long it should be and which image model you use. Then it shows you twelve drawn key poses. You say which ones to change before anything is animated.

## What you need

- Claude Code and Blender 5 or newer.
- Python with numpy, scipy and opencv-python.
- An image model for the key poses. We used Nano Banana 3: one sheet cost us 12 to 21 US cents.
- These three skills from the same repository, next to this one: `video-model-to-editable-animation`, `video-to-roblox-mocap`, `keyframe-coach`.
- For Unreal: the mannequin out of your own project. Without Unreal the skill builds a plain jointed person to draw and pose with.

Copy the four folders into your Claude skills folder.

## What it covers since December 30

- **Fights** in which somebody is really hit, with the edge of the blade first and bodies that fall like bodies.
- **Movement sets:** walk to wall run, clips that fit together when a player strings them himself.
- **Weapon holds and first-person swings** with the whole arm.
- **New animations for a game that already has some,** next to the old ones, with a switch between the two.
- **The frames between the drawn poses** in the words of a body: `move_keys.py` (turn the chest, stand on this spot, cut on one plane) and `write_poses.py` (a pose in numbers, or a drawn sheet read into numbers).
- New checks: `strike_side.py` (which side of the weapon hits), `through_check.py` (what goes through what) and `flight_check.py` (jumps that fall, and the repair). And `thin_keys.py`: few keys instead of one on every frame. The two files in `tests` try them, also on broken examples.
- Repaired: `hold_weapon.py` hung every weapon with its top down, so a sword's edge faced backwards and a gun lay upside down. On R15 a stretched elbow no longer bends sideways, and a foot that lifts its heel no longer dips into the floor.

## Honest limits

- We made six moves this way first: a samurai combo, two martial arts combos, charged punches, a sword with wide cuts and a rifle with its reload. After them came six fights with two bodies, a parkour run, a movement set in a playable test place, and new animations for a whole Roblox game. All of it was made with somebody looking at every step. The skill is that way of working written down.
- One move has been made with the packed skill alone: a sword cut with two R15 bodies, from the order for the drawn poses to the finished files. What was missing or wrong on the way is mended. It was the same Claude session that wrote the skill, so it knew its way around. Nobody else has done it yet, and that run made no R6 and no Unreal version.
- The scripts of the other three skills were each tried on those moves. The ones in this folder are newer: they rebuilt the twelve samurai poses from the drawing, on the plain person and on R15. What they give you is a start, a third or more of the poses still needs its feet, wrists or depth corrected.
- We played the first six moves in Roblox Studio on R15 and R6 and imported them into Unreal 5.8 onto the mannequin. They stand where they stood in Blender. Everything after them was made for R15 and R6 only.
- The new animations of that game were tried in Studio and run in it now. Nobody has tried them on a phone, with a controller or with several real players yet.
- It finds broken arms, twitches and sliding feet. It can't tell whether a move feels good. You have to look.
- It takes hours for a move with several hits, not minutes.
- It is not triple A yet.

## Learned from

[conceptual-smooth-rigging](https://github.com/gokayfem/conceptual-smooth-rigging) by gokayfem gave us ideas for the fights: write the touches down first, make the hardest seconds first, let the body's middle fall freely, try every check on something broken. They are here in our own words and our own code. Its files are not included. It has no license file, so ask its author before you copy any.
