# Changelog

All notable changes to FRACTAL RAID will be documented here.

## [2.1.1]

### Fixed

- Interleave target models with terrain strips in back-to-front order, reducing distant bridges and targets appearing through foreground mountains around bends.
- No changes to terrain generation, water, collisions, controls or scoring.

## [2.1.0]

### Added

- Procedural sun and bank color reflections, animated ripples, rapids and foam.
- Terrain-following waterfalls outside the desert biome, with flowing highlights and animated splash marks.
- Water rendering isolated in `water.py`.
- Headless checks for deterministic water rendering, animation and waterfall placement.

### Unchanged

- All four biomes, GOD MODE, autopilot and core gameplay.
- River geometry, collision rules, fuel, scoring and controls.

## [2.0.0]

### Added

- Four procedural biome profiles with distinct terrain geometry, palettes, vegetation and industrial decorations.
- Automatic biome cycling and smooth terrain transitions; optional fixed biome via the CLI.
- GOD MODE toggle (G), unlimited fuel, collision immunity, visible HUD status and safe re-centering at riverbanks.
- Regression tests for biome rendering, deterministic terrain, boundary continuity, and GOD MODE across a full campaign cycle.
- Original Windows v1.0 gameplay screenshot in README.

### Unchanged

- Core gameplay, enemies, fuel rules outside GOD MODE, score and controls.
- Existing v1.0 baseline remains in Git history.

## [1.0.0] — 2026-12-13

Initial playable baseline (River Campaign).

### Added

- Procedural 3D river and fractal terrain.
- Fighter movement, speed control and optional steering autopilot.
- Continuous shooting, collision detection and particle effects.
- Boats, helicopters, enemy fighters, destructible bridges and fuel pickups.
- Fuel consumption, scoring, three lives, game over and restart.
- HUD, wireframe mode, pause and fullscreen.
- Configurable seed, screenshot generation and built-in headless self-tests.
- README, Python dependency manifest and MIT license (existing repository license).

### Known limitations

- No audio or enemy projectiles yet.
- Visuals are intentionally simple low-poly geometry.

## Versioning

Use MAJOR.MINOR.PATCH: patch releases for fixes, minor releases for compatible features, and major releases for substantial planned milestones.
