# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/).

## [1.0.0] - 2026-12-22

### Added

- Three.js hologram library: rim and scanline shell with depth prepass, barycentric wireframe, seeded
  point cloud, projector beam, curved HUD panel, composite pass for channel split and slice glitches,
  holdouts for foreground objects.
- Blender builder for the same look (surface, wire, points, beam, bloom, keyed timeline), for a demo set
  or an existing mesh.
- Seeded flicker and glitch timeline generator with a flash-rate limit, and a pixel-level flash screen
  that applies the WCAG area limit inside every 10 degree field.
- Scanline sampling planner, headless web frame renderer, preview builder.
- Three example tiers, presets, panel spec, shot brief and reference guides.
