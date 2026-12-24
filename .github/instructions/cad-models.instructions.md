---
applyTo: "models/**/*.{scad,sculta,json}"
---

# CAD Model Authoring Rules

When creating or editing files under `models/`:

1. **Bed Grounding & Chamfer:** Every printable solid must rest flat on `Z = 0` in its print orientation with a `0.5 mm` 45° bottom elephant's foot chamfer (`bottom_chamfer = 0.5`).
2. **Support-Free Geometry:** Keep overhangs `<= 45°`, horizontal bridges `<= 15 mm`, walls `>= 1.6 mm`, and 2D inlay strokes `>= 1.05 mm`.
3. **Customizer Sections (`.scad`):** Organize top-level parameters using `/* [Section Name] */` comments with slider bounds (`// [min:step:max]`) and hide derived constants under `/* [Hidden] */`.
4. **BOSL2 & OpenRSCAD Safety:**
   - Use `include <BOSL2/std.scad>` (and any reusable modules you add under `libs/`).
   - Use `offset(r=...)` or 4-corner `hull()` circles instead of `offset(delta=...)` to prevent miter spikes.
   - Never rely on bitmap emoji fonts; author icons as pure procedural 2D geometry.
   - For AMS multicolor models, clip 2D color layers disjointly before 3D extrusion and guard empty children before `difference()`/`intersection()`.
   - Mirror bottom-face inlays (`mirror([1, 0, 0])`) so text/art reads correctly when flipped.
5. **Manifest (`model.json`):** Keep `variants`, `palette`, `colorways`, `print`, and `makerworld` metadata up to date so `npm run pack -- <slug>` builds all STLs, `.3mf` files, studio photos, and `listing.md` in one command.
6. **Verify Before Finishing:** Run `npm run build -- <slug>` and `npm run render -- <slug>`, and inspect the rendered PNGs in `dist/<slug>/media/`.
