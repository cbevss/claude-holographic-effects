# Quality control

## Stills

- [ ] Squint test: silhouette of the hologram and its source read in greyscale.
- [ ] Front-facing surfaces are clearly darker than edges (at least 3:1 in linear light).
- [ ] No area larger than a fingernail at 1080p is clipped to pure white except the lens.
- [ ] Hue is the specified hue in mid-tones (not washed by tone mapping).
- [ ] The set near the source picks up the hologram colour.
- [ ] Every object that should be in front of the projection covers it, with clean edges.

## Motion

- [ ] Line pitch 4 px or more at the smallest delivery size; no shimmer or moire after encoding.
- [ ] Drift 0.25 cycles per frame or less; lines never stall or reverse.
- [ ] Points do not pop or boil (sub-pixel points dim).
- [ ] Glitch bursts 2 to 6 frames, at least 0.2 s apart, none over read copy.
- [ ] Spill light follows dropouts on the same frame.
- [ ] Loops: first and last frame join (integer drift cycles over the loop), or the shot boots and shuts down.

## Type

- [ ] Cap height at least 14 px at 1080 lines; checked on a phone for vertical deliveries.
- [ ] Each value held still at least 1.5 s.
- [ ] No claim on the panel that the client has not approved.

## Safety and delivery

- [ ] `flash_check.py` passes on the final encode (25 percent of any 10 degree field, native frame rate).
- [ ] Saturated red flashing checked separately if the palette uses red (the script does not).
- [ ] Watched once on the delivery platform after its transcode.

## Repeatability

- [ ] Seed, timeline JSON, preset and script versions saved with the project.
- [ ] Re-rendering a frame gives the same image on the same machine and renderer.
