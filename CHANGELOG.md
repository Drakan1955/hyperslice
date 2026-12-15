# Changelog

## 1.1.3 — 2026-12-11
Includes everything from 1.0.1 to 1.1.2 (those versions were not published separately).
- New: **Follow a curve** — the sculpture bends along any curve object (Arc bend is then ignored). Rotation-minimizing frame along the curve (no unwanted twist), curve evaluated with its modifiers, closed curves close the sculpture into a ring.
- *Length*: **Fit to curve** (stretches or compresses the whole sculpture along its axis, like Stretch Z, with a warning when the factor is beyond x3 or below x1/3) or **Keep length** (own length from the start, straight beyond the end).
- *Align to curve* button; *Regenerate* after editing the curve; panel messages for curves with Bevel/Extrude/Fill, curves without usable points, only the first spline used, and curves too tight for the thickness.
- Parameter files remember the curve by name (and warn when it is not found).
- Normals on the seams recomputed with Taper / Vase swell; twisted closures no longer leave faces turned the wrong way.
- Fix: the open-edges check now looks at the mesh as exported (modifiers applied).
- Manuals (English, Italian) updated; author shown as "Drakan"; `support` link added to the manifest.

## 1.0.1
- Bake animation (keyframes or drivers to shape keys); Blender Extensions listing.

## 1.0.0 — 2026-11-19
First public release.
- Public contact address and repository link in the manifest.

Since the 0.6 drafts:
- Presets: new thumbnail list with Séquin's 20 demos, 6 more sculptures and "My presets" (save/delete your own).
- Perforated lattice (Cells, Wire thickness), with a warning above 3000 cells (limit 6000).
- Stretch angle, overall Scale saved in `.sg1` (`size_scale`), UV map with tiles, Reflective surface.
- STL export with a chosen size in millimetres; overwrite warning on STL and `.sg1` saving.
- Edit Mode alert; shorter labels so they fit the default sidebar width.
- Fix: open edges on 5-branch towers with Taper (weld tolerance).
- Known, not fixed: small self-intersections on the axis of sculptures with 5–6 branches and a thick wall
  (reduce Thickness, e.g. 0.05, or widen the flange); see the manual.
- Licence: GPL-3.0-or-later.
