# GitHub Copilot Instructions — `cad-studio`

Read `AGENTS.md` at the repository root for the complete architecture, tooling, and lessons learned. Follow these core rules in every change:

## Project Purpose
Parametric 3D CAD studio using **OpenRSCAD (BOSL2)** for sculptural/Customizer `.scad` models and **Sculta** for rigid mechanical `.sculta` B-rep models, studio rendering, and automated **MakerWorld** release packaging.

## Key Commands
- `npm run doctor` — Verify local `openrscad`, `sculta`, `python3`, `gh`, and `OPENSCADPATH`.
- `npm run new -- <slug> [--engine sculta]` — Scaffold `models/<slug>/` with `model.json`.
- `npm run build -- <slug> [--strict]` — Compile STL(s) to `dist/<slug>/stl/` with manifold + dimension inspection.
- `npm run render -- <slug>` — Render Sculta 1024px studio PNGs (iso, quad, colorways), SVG blueprint, and GLB.
- `npm run pack -- <slug> [--open]` — Generate complete MakerWorld bundle (`dist/<slug>/makerworld/` with `.stl`, `.3mf`, numbered photos, and `listing.md`).
- `npm run gallery` — Rebuild `dist/gallery/index.html`.
- `npm run release -- <slug> v1.0.0` — Publish release binaries to GitHub Releases.

## Non-Negotiable Rules
1. **Never commit binaries** (`dist/`, `*.stl`, `*.3mf`, `*.glb`). All outputs live in gitignored `dist/`.
2. **3D printability (Bambu FDM):**
   - Closed manifold solids, grounded flat at `Z = 0` in print-ready orientation.
   - `0.5 mm` 45° bottom elephant's foot chamfer, walls `>= 1.6 mm`, overhangs `<= 45°`, bridges `<= 15 mm`.
   - Clearances: `0.30–0.40 mm` print-in-place, `+0.15–0.20 mm` vertical hole oversize.
3. **Always millimeters & native `.3mf` (never `.glb` for slicers):** All CAD work is in **millimeters (`unit="millimeter"`)**. Export slicer/MakerWorld files as native Bambu Studio `.3mf` via `tools/pack-ams-3mf.py` (`npm run pack -- <slug>`), which supports single-color and multicolor AMS (`variants[].parts`). Do not use `.glb` for slicers (glTF/GLB is meter-scaled and triggers Bambu Studio's "Object too small" prompt).
4. **Multicolor AMS geometry:** Use strict 2D priority clipping before extrusion so color meshes touch without overlapping, and subtract disjoint color regions sequentially from the base body.
4. **OpenRSCAD / BOSL2 hygiene:** Prefer `offset(r=...)` or `hull()` circles over `offset(delta=...)`; never use bitmap emoji fonts (`Apple Color Emoji.ttc`); guard conditional boolean children against empty geometry.
5. **Declarative metadata:** Configure model variants, filament colorways, print settings, and MakerWorld tags in `models/<slug>/model.json` rather than creating one-off export scripts.
