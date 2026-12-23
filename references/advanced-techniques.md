# Advanced techniques

## Motivate every element

Professionals can name the cause of each effect: the beam explains where light comes from, a glitch
follows an event (the device is bumped, data arrives), spill proves it is in the room. If an effect has no
cause, remove it.

## Hierarchy of brightness

Give three levels and keep them: lens (brightest, blooms), edges and type, fills and beam (faint). When
everything glows nothing is in front. Check in greyscale.

## Build and break choreography

- Build from the source outwards. Points that arrive from below with staggered random delays read as a
  scan; a simple opacity fade reads as a video dissolve.
- A bright leading edge on the reveal height (in the shader) sells construction.
- Scan points hand over to the shell: fade them to a fraction once the surface exists, or they bury it.
- Shutdown is quicker than boot (about 0.3 s against 1 s) and collapses towards the lens.

## Glitch vocabulary

| Fault | Implementation | Length |
|---|---|---|
| Slice displacement | Post pass over the hologram layer only; vertex bands for parallax | 2 to 6 frames |
| Channel split surge | Raise `chroma_px`, then settle | With the slice burst |
| Dropout | Lower intensity one step, not to zero | 1 or 2 frames |
| Sideways jump | Offset the layer a few pixels | 1 to 3 frames |

Apply glitches to the hologram layer, never to the whole frame: the plate glitching says the camera is
broken. Vary slice seed every two frames; a new pattern every frame reads as noise.

Because faults are rare, one of them can be placed on a beat of the music or on the cut. Use `--quiet`
around the hero moment and pick the seed whose burst lands where you want it; the event list in the
JSON gives start frames.

## Depth cues beyond scanlines

- Two or three nested layers (cage, shell, inner detail) rotating at different rates give parallax on a
  still camera.
- Very slight depth of field: keep the hero sharp and let the back of the cage soften. Apply it to the
  hologram layer with the camera's real focus distance.
- Dust in the beam: a few dozen slow points inside the cone, faint and seeded.
- A faint mirrored copy on a glossy table (reflections are free in Cycles; in Three.js render a flipped
  copy at 0.1 to 0.2 intensity fading with distance).

## Hard-surface products

Rim alone leaves flat faces empty. Options, in order of effort: feature edges from `EdgesGeometry` with a
threshold of 20 to 40 degrees drawn with `Line2`; a second shell with a panel-line texture multiplied into
the light; world-space grid lines on two axes; contour lines from height (`fract(y * f)` thin lines).

## Silhouette honesty for product films

A hologram of a product is still the product. Keep proportions, port positions and logos accurate, and do
not show features it lacks. Treat HUD numbers as claims: in an advert they must be true and approved.

## Making it sit in the plate

- Spill light intensity tracks the hologram intensity frame by frame, including dropouts.
- Contact glow on the projector surface: a soft additive disc.
- Grain and lens effects (halation, mild vignette) go over plate and hologram together.
- If the camera moves, the hologram must be locked in world space; screen-space elements that drift with
  the frame betray a flat overlay.
