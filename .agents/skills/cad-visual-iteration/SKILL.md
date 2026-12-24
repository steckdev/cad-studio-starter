---
name: cad-visual-iteration
description: Headless AI-driven 3D CAD design, visual inspection, and iteration workflow combining OpenRSCAD (BOSL2) and Sculta. Use when creating or refining 3D printable models, matching reference photos or STLs, deciding whether to author in OpenSCAD vs Sculta, or rendering multi-angle studio previews and CAD inspection checks without opening a browser.
---

# CAD Visual Iteration Workflow (OpenRSCAD + Sculta)

Use this workflow to design, visually inspect, and iterate 3D models headlessly in milliseconds—catching geometry flaws (hollow shells, miter spikes, flat ledges, kinks, chopped crowns, non-manifold meshes) **before** handing off to the user.

## 1. When to Reach for OpenRSCAD vs. Sculta

| Use Case | Primary Authoring Tool | Visual / QA Tool | Why |
| :--- | :--- | :--- | :--- |
| **Organic / sculptural / parametric craft** (swirls, snowflakes, planters, votives, coasters, Customizer sliders) | **OpenRSCAD + BOSL2** (`models/<slug>/*.scad`) | **Sculta** (`load()` + `render` + `inspect`) | BOSL2 (`skin`, `smooth_path`, `offset_sweep`, `threading`) excels at dense organic geometry and Customizer sliders. |
| **Rigid mechanical B-rep parts** (brackets, enclosures, jigs, mounts, multi-part snap assemblies, STEP export) | **Sculta** (`*.sculta` or `sculta-mcp`) | **Sculta** (`--strict --critique --profile print`) | Semantic selectors (`top_rim`, `vertical`), transactional strict booleans with auto-rollback, contact/gap critique, native STEP/3MF/GLB export. |
| **Visual QA & studio previews for ANY STL** | Either | **Sculta CLI** | ~15 ms CPU 4-view quad PNG, iso hero PNG, 3-view SVG blueprint, and JSON `inspect` (bbox, bores, watertightness)—no browser needed. |

**Rule of thumb for this repo:** Author sculptural/Customizer designs in `models/<slug>/*.scad` (compiled by `openrscad` in ~50 ms), and pipe the STL through `sculta` for visual inspection, studio PNGs, SVG blueprints, and dimension checks. Author rigid mechanical brackets/enclosures directly in Sculta (`models/<slug>/*.sculta`) when STEP export or assembly contact checks matter.

---

## 2. The 4-Step Headless AI Iteration Loop

### Step 1 — Measure Reference (when matching a photo or STL)
If the user provides a reference STL, measure its exact bounding box, `Z/D` aspect ratio, and radial Z-profile before writing geometry so proportions match on pass 1.

### Step 2 — Fast Compile & Manifold Gate
- **Standard project build (auto-detects OpenRSCAD or Sculta):**
  ```bash
  npm run build -- <slug> --strict
  ```
- **Direct one-off `.scad` compile:**
  ```bash
  ../openrscad/target/release/openrscad models/<slug>/<name>.scad -o /tmp/<name>.stl
  ```
  - Must exit `0` with **zero** `ManifoldStatus(NotManifold)` warnings.
  - Check Euler/volume output (`rendered N triangles ... (volume V, area A)`).
- **Direct one-off `.sculta` compile:**
  ```bash
  sculta eval --strict --critique --profile print --unit mm --out /tmp/<name>.stl models/<slug>/<name>.sculta
  ```

### Step 3 — Headless Visual Render & Self-Critique (Sculta)
Render a 4-view quad + isometric hero PNG and inspect the JSON features directly—**never wait for the user to catch obvious visual bugs**:
```bash
printf 'units("mm")\np = load("/tmp/<name>.stl") | mat("clay", color=(0.82,0.78,0.74), metallic=0.12, roughness=0.35) | smooth(35)\n' \
  | sculta eval --no-strict --allow-import-dir /tmp --unit mm --size 1024 --view quad \
    --render /tmp/<name>_quad.png -

printf 'units("mm")\np = load("/tmp/<name>.stl") | mat("clay", color=(0.82,0.78,0.74), metallic=0.12, roughness=0.35) | smooth(35)\n' \
  | sculta render --no-strict --allow-import-dir /tmp --unit mm --size 1024 --view iso \
    --out /tmp/<name>_iso.png -

sculta inspect --unit mm --json /tmp/<name>.stl
```
Then call `read_file` on `/tmp/<name>_quad.png` and `/tmp/<name>_iso.png` to visually audit:
- **Silhouette & transitions:** No flat empty ledges, no miter spikes (`offset(r=...)` instead of `offset(delta=...)`), no chopped crowns, smooth `C²` ribbon curves.
- **3D printability:** `Z = 0` flat base with `0.5 mm` 45° bottom chamfer, `>= 1.6 mm` walls, overhangs `<= 45°`, real clearances (`0.3–0.4 mm`).
- Iterate Steps 2–3 until the visual renders match the target design.

### Step 4 — Publish & Package for MakerWorld
Once the design matches:
1. **Build & pack MakerWorld bundle (STLs, `.3mf`, studio PNGs, colorways, `listing.md`):**
   ```bash
   npm run pack -- <slug>
   ```
2. **Refresh local visual gallery (`dist/gallery/index.html`):**
   ```bash
   npm run gallery
   ```
3. **Publish versioned binaries to GitHub Releases (keeps git history clean):**
   ```bash
   npm run release -- <slug> v1.0.0
   ```

---

## 3. Command Quick Reference

| Goal | Command |
| :--- | :--- |
| Check local OpenRSCAD / Sculta / gh setup | `npm run doctor` |
| Scaffold a new model (`model.json` + source) | `npm run new -- <slug> [--engine sculta]` |
| Build STL(s) + manifold & bbox check | `npm run build -- <slug>` |
| Render studio PNGs, colorways, SVG, GLB | `npm run render -- <slug>` |
| Full MakerWorld bundle (`dist/<slug>/makerworld/`) | `npm run pack -- <slug> [--open]` |
| Rebuild local visual gallery | `npm run gallery` |
| Publish bundle to GitHub Releases | `npm run release -- <slug> v1.0.0` |
| Inspect / modify Bambu Studio `.3mf` | `npm run 3mf -- inspect <file.3mf>` |
| Sculta syntax docs (for agents) | `sculta spec` / `sculta spec --topic curves\|deform\|remesh\|scene` |
