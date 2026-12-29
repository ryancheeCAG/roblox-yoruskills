# From a feeling to an attack

Choose a verb before a color. Give the silhouette a readable leading edge and a tail with a cause. Keep the moving blade uncovered enough to see why the light is there.

| Shape key | Read from far away | Read on release |
| --- | --- | --- |
| lightning | Dark cuts crossed by broken forks | A few tips flash, their joints separate, then go dark |
| fire | A loaded belly and uneven rising tongues | Holes open under hot tips and the remaining embers climb |
| water | A stretched crest with a pale rim | Negative spaces open in the foam, spray falls |
| ice | Facets and hard clipped planes | Short angular chips drop through cold mist |
| petals | Separate pointed fans drifting across the arc | The wind loses its grip on individual leaves |
| wind | Narrow breaks and open channels | A few slivers linger after the push |
| poison | Uneven lobes, dark under bright | Voids widen in the vapor |
| magic | A graphic, strongly tapered stroke | Islands of light separate from the main shape |

## Recipe example

For “a warm autumn gust” choose leaves that catch amber light. Put the following in autumn.json. Values are linear RGB and can exceed one for emission.

```json
{
  "shape": "petals",
  "body": [0.21, 0.026, 0.006],
  "lip": [6.5, 2.3, 0.39],
  "vein": [2.7, 0.31, 0.018],
  "seed": 39,
  "history": 0.102,
  "release": 0.305,
  "depth": [0, 1.7, -3.0, 4.8],
  "breadth": 1.06,
  "flash": 0.8,
  "mist": 0.4,
  "floor": 0,
  "intensity": 1.0
}
```

`history` controls how many seconds of past motion still shape the band. `release` sets the maximum seconds available to traverse the breakup. Each end must fit before the next strike. `breadth` ranges from 0.7 through 1.3. Depth is four signed offsets in cm at reference scale, further shaped by blade length and position on the band. The live cross section always wins. Floor height is in world cm. Lower flash, mist or intensity to reduce local flashing, secondary opacity or overall emission. For a low-flash version also soften the flicker and spark gates in shaders.py. Zero flash alone leaves those gates active.

For a new family start with the closest brush function in ink.py. Register it with the other painters and give it a matching entry in build.py and a motion choice in shaders.py. Preserve U=1 for the live edge, V=0 at the guard, V=1 at the tip. Protect the body’s live border in the first 16 drawings. The other 48 must open holes and separate shapes until the last cell is empty. Rerun checks for each seed and style.

## Diagnose in this order

- **Gap on one side only.** Hide the flash and look across the metal. Correct a reversed curve, mirrored axis, grip offset or a path starting above the guard. A real curve needs more than its two endpoints.
- **Gap grows with speed.** Compare the displayed mesh to the path one sample earlier and later. At 120 m/s one 480 Hz step is 25 cm. Correct the shared clock and verify a second strike.
- **Bright line with no trail.** Inspect mask channels and texture settings after a cold editor start. Disable Contact to expose the body. Verify the particle age, materials, bounds and that all four meshes are using their own material.
- **Same-shaped rings.** Inspect the dark body by itself. Change silhouette, width, drag, force or release. Distinguish a twisting leaf from a falling chip while showing both in the same color.
- **Last piece disappears as a solid.** Inspect cells 16, 28, 42, 56 and 63. Check the next strike has left enough time. A change in overall opacity alone will not solve this.
- **Screenspace clutter.** Cut down the sparks and star emitters first. Leave space behind the guard and preserve the silhouette against both bright and dark backgrounds.
