# Fundamentals

## A hologram is emitted light

The fictional hologram of films is light in mid-air. Physical stage illusions that get called holograms,
such as Pepper's ghost, reflect a hidden bright scene in a tilted sheet, and black in the hidden scene
reflects nothing. Both behave additively: they can brighten what is behind, never darken it. Three
consequences:

- Dark parts of the hologram are transparent. Design in values of light, not in colours of paint.
- Over a bright plate the contrast is gone. Darken the plate where the hologram sits, or give up realism
  deliberately with partial occlusion.
- The device that emits it is part of the picture: beam, lens glow, coloured spill on nearby surfaces.

## Blending

With premultiplied colour `C` and coverage `a`:

```
out = C + (1 - a) * behind          blend factors ONE, ONE_MINUS_SRC_ALPHA
```

`a = 0` is pure addition; `a = 1` replaces the background. Addition is order independent, so additive
layers need no sorting. As soon as `a > 0` order matters again.

| `a` (occlusion) | Use |
|---|---|
| 0 | Dark studio plate |
| 0.2 to 0.4 | Panels with type over a mid-grey plate |
| 0.7 to 0.9 | Daylight interiors, white product sweeps: use saturated colours, because a pale edge over a pale plate has no contrast |

Worked numbers for a light grey sweep (sRGB `#d8dadd`, about 0.70 linear): adding 0.3 gives 1.0, a contrast
of only 1.4 to 1. Dimming the plate behind a panel by 0.8 first leaves 0.14, and the same type now sits at
about 7 to 1. That is what `backing` does in `createPanelMaterial`. Bloom adds light everywhere it reaches,
so on such a plate keep its strength at or below 0.1 and its threshold above the plate.

Blend in linear light. In Three.js, a ShaderMaterial drawn straight to the canvas applies
`colorspace_fragment` first and the GPU then adds sRGB-encoded numbers, which brightens overlaps far more
than linear addition. Render to half-float targets and convert once at the end.

In Blender the same equation is `Add Shader(Emission(C), Transparent((1-a) grey))`.

## Rim light

```
rim = (1 - |N . V|) ^ p
```

`N` surface normal, `V` direction to the camera. 0 facing the camera, 1 at grazing angles. This is an
art-directed term, not Fresnel reflectance. Physical reflectance, for comparison, is Schlick's
`R = R0 + (1 - R0)(1 - cos)^5`, with `R0 = 0.04` for glass or plastic: it stays near 4 percent over most of
a shape and only climbs at the very edge, which is too thin to read as a hologram.

| `p` | Look |
|---|---|
| 1.5 to 2 | Soft, glassy, thick edge (bright plates, small on screen) |
| 2.5 to 3 | Default: clear edge, readable form |
| 4 to 6 | Hairline edge; needs high resolution and bloom |

Use `abs()` or flip `N` on back faces. Low-polygon hard-surface models show faceted or uniform rim on flat
faces: add edge lines or a wireframe there instead of expecting rim to draw them.

## Scanlines and sampling

World space (lines belong to the object, turn with perspective) suits projected objects. Screen space
(lines belong to the display) suits flat panels.

Pixels per world unit at distance `d`, vertical field of view `fov`, frame height `H`:

```
ppu = H / (2 d tan(fov / 2))
lines per world unit = ppu / pitch_px
```

**Space.** A pixel averages the sine over `w` cycles; the exact contrast left is `sin(pi w) / (pi w)`,
with `w = fwidth(cycles)`. At a 6 px pitch 95 percent remains, at 2 px 64 percent, at 1 px nothing.
Keep the pitch at 4 px or more so that encoding and downscaling do not turn it into moire. Perspective and
grazing surfaces compress lines; the `fwidth` term fades those regions instead of letting them sparkle.

**Time.** A grating drifting `c` cycles per frame appears to move `((c + 0.5) mod 1) - 0.5`. At 0.5 the
direction is ambiguous, at 1 it stands still. Keep `|c| <= 0.25`: at 25 fps that is 6.25 lines per second.
Calm drift is 0.5 to 3 lines per second.
Camera or object movement across the lines adds to this: `v * ppu / (pitch_px * fps)` cycles per frame for a
vertical speed of `v` units per second. Lines attached to the object move with it, so a fast crane or boom
move can reverse them even when the drift is zero.

**Interference.** Two line sets of frequencies `f1` and `f2` beat at `|f1 - f2|`. Accidental beats come
from a scan pitch close to the pixel grid, a panel texture's own fine pattern or a second scaling step.
If you want a visible rolling band, author it as one wide soft band (about 30 percent of its period lit);
it survives compression where moire does not.

## Depth

| Behaviour wanted | depthTest | depthWrite | Extra |
|---|---|---|---|
| Real objects occlude the hologram | on | off | Holdout if the object is rendered in another pass |
| Only the front shell glows | on | off | Depth-only prepass of the same geometry and vertex shader |
| X-ray | on | off | No prepass, base 0.02 to 0.05 |

The prepass writes depth for everything drawn after it, so it also hides other hologram elements that lie
behind that shell and have a higher `renderOrder`. Elements left at `renderOrder` 0 (the wireframe and
points in the examples) draw before it and show through.

## Points and lines

- `gl_PointSize` is in pixels: `px = size_world * projection[1][1] * H / 2 / view_depth`. Only the range
  1 to 100 can be assumed across GPUs. A point smaller than a pixel should dim by its area (`px * px`)
  so that distant clouds do not flicker.
- WebGL ignores line width. For wires with a chosen width use barycentric coordinates and `fwidth`, or
  the `Line2` addon.
- Triangle wireframes show diagonals. For a designed look use `EdgesGeometry` (feature edges) with
  `Line2`, or model a clean quad cage for the hologram.

## Colour and intensity

- Cyan and blue read as "projection" by convention; amber reads as schematic or warning. One hue plus a
  whiter version of it for edges. A second hue means something: alert, selection.
- Blue has low luminance (weight 0.0722 against 0.7152 for green): pure blue never looks bright. Push
  edges towards cyan-white.
- Bloom should catch edges and the lens only. Threshold about 0.75 to 0.85 in linear light.

## Flash safety

WCAG 2.2 success criterion 2.3.1: nothing flashes more than three times in any one-second period unless it
is below the general and red flash thresholds. A general flash is a pair of opposing changes in relative
luminance of 0.10 or more where the darker state is below 0.80. Faster flashing is tolerated only when its
combined area is at most 0.006 steradians within any 10 degree visual field, which is 25 percent of that
field. W3C estimates the field itself as a 341 x 256 rectangle anywhere on a 1024 x 768 screen, so the limit
is about 21,800 of those pixels, under 3 percent of the screen. (The page's introduction can be read as
allowing the whole rectangle; `flash_check.py` follows the stricter normative definition.)

Flicker is the classic way a hologram effect breaks this. A dip is one flash (down, up); a stutter is two.
Broadcasters apply their own rules and analysers; `flash_check.py` is a screen, not a certificate.
