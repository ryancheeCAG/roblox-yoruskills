# Replacing the animations of a game that already runs

Read this when a finished game gets new animations for the ones it has. We did it once, whole: 261 clips for bodies and 126 for the player's own view, for 25 kinds of weapons, in a Roblox game of ours. The server's code didn't change.

## Before the first new clip

1. **List what plays today,** every clip: how long it is, the frame that counts (the hit, the shot, the magazine out and in, the hand that lets go), what it starts from and ends in, and which script plays it. Read it out of the code, not out of memory.
2. **The new clip has to fit those numbers.** Hits, damage, speed and sound hang on them. A new swing hits in the same frame as the old one, or the game feels late.
3. **Record the old clips on your own body.** You compare against them all the time.

## Build it beside the old one

- The new player is a script of its own. The game's scripts get one small hook each: "if there is a new clip for this, play it, else go on as before". So the set can grow weapon by weapon, and a missing piece never leaves a stiff body.
- **Sort things into kinds first:** everything that is held and swung alike shares its clips. A clip for one thing only goes before its kind's clip.
- **A switch between old and new,** for every body on the screen at once, also in the middle of a step or a reload. It is the best tool for looking. In the released version it stays as the way back: one attribute set on the server, nothing published.
- With the switch on "old" the changed scripts have to give exactly what they gave before. Ours: 53 scenes for bodies and 34 for the own view, difference 0.

## What a clip can't know

- **Looking up and down** is added on top, against the aim. So say the chest in the clip against the aim, never against the hips.
- **Legs run while the arms strike.** The waist turns 62 degrees at most, an arm reaches .955 of its length, a heel comes up before an ankle breaks. Put these limits into the player, not only into the clips.
- **Clicks come when they like.** People click slower than a test does. A click up to .12 s after a swing goes on from its end pose, a later one begins with the first swing. Weapons that wait for the server's answer need .3 s. Test calm clicks as well as fast ones, or every second swing starts from the wrong place.
- **A shot out of a run:** the gun is on the aim within .09 s and stays up 1.4 s.
- **Whoever is hit** and at that moment runs, jumps, strikes or shoots is out of the hit's animation again within .1 s.

## Pack it

Fit the keys (`thin_keys.py`), a third of a degree is enough for a game. A Roblox script holds 200,000 characters: split the clips over several data modules. Look at the memory before and after.

## Try it, in this order

1. **Outside the engine,** all scenes: joints past their end, and how far each joint moved against the last copy. That finds what a small change broke somewhere else.
2. **In the engine, in a copy of the whole game.** Every thing once, in the hand, on a body and in the own view. Errors, frame time with 24 bodies, old against new. Ours cost .15 ms more a frame.
3. **Side by side:** the same scene at the same moment, old on the left, new on the right. Show the person that film and ask what they'd rather have.
4. **Then into the real one,** with their word for it. Start from the version that is live, never from your working folder. Compare every script and every thing with the copy you tested. Keep the file of the old version.
5. Say what nobody tried: a phone, a controller, several real players.
