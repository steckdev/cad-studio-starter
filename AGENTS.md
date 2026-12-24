# AGENTS.md — CAD Studio Starter

Master instructions for **Gemini Antigravity**, **GitHub Copilot**, and coding agents working in `cad-studio-starter`.

---

## 1. Repository Architecture

This repository is the source of truth for parametric 3D printable models, reusable CAD libraries, and automated MakerWorld release packaging.

```text
cad-studio/
├── models/<slug>/             # Self-contained project folder
│   ├── model.json             # Declarative build, colorway, print-profile & MakerWorld manifest
│   ├── <name>.scad            # OpenRSCAD + BOSL2 source (sculptural / Customizer / organic)
│   ├── <name>.sculta          # Sculta B-rep source (mechanical / brackets / STEP assemblies)
│   ├── spec/                  # Optional product.md & tech.md invariants
│   └── assets/                # Optional SVGs or reference images
├── libs/                      # Shared personal OpenSCAD modules (auto-mounted on OPENSCADPATH)
├── tools/                     # Unified build, render, Bambu .3mf, MakerWorld pack, gallery, release CLI
├── docs/                      # Deep technical references (e.g. docs/BAMBU_3MF.md)
├── .agents/                   # Antigravity rules & skills (3d-printing-rules, cad-visual-iteration, etc.)
├── .github/                   # GitHub Copilot instructions & path-scoped rules
└── dist/                      # GITIGNORED — generated STLs, 3MFs, PNGs, SVGs, GLBs, MakerWorld bundles
```

> [!IMPORTANT]
> **Never commit generated binaries** (`dist/`, `*.stl`, `*.3mf`, `*.glb`, `*.gcode`). Publish versioned binary bundles to GitHub Releases via `npm run release -- <slug> v1.0.0`.

---

## 2. Tooling & Engine Selection

Run `npm run doctor` first if any binary is missing. `tools/config.mjs` auto-detects local `openrscad`, `sculta`, `python3`, `gh`, and `OPENSCADPATH` (`./libs` + `~/Documents/OpenSCAD/libraries`).

| Design Type | Primary Engine | Visual QA & Export | When to Choose |
| :--- | :--- | :--- | :--- |
| **Organic, sculptural, decorative, Customizer** (swirls, snowflakes, lamps, tokens, coasters, planters) | **OpenRSCAD + BOSL2** (`*.scad`) | **Sculta CLI** (`render`, `inspect`, `.3mf`/`.glb`/`.svg`) | BOSL2 (`skin`, `smooth_path`, `offset_sweep`) excels at dense relief/organic geometry and compiles in ~20–60 ms via `openrscad`. |
| **Rigid mechanical B-rep parts** (brackets, mounts, enclosures, jigs, snap assemblies, STEP) | **Sculta** (`*.sculta`) | **Sculta CLI** (`--strict --critique --profile print`) | Semantic selectors (`top_rim`, `vertical`), strict transactional booleans with auto-rollback, contact/gap print critique, native STEP export. |
| **Multi-plate / AMS `.3mf` packaging** | **`tools/bambu-3mf.py`** (`npm run 3mf`) | `python3 tools/bambu-3mf.py verify` | Preserves Bambu Studio plate grid math, AMS sub-part naming, cover thumbnails, and Project tab rich-text HTML. |

---

## 3. Core Design & Iteration Workflow

### Step 1 — Spec First (for multi-part or mechanical designs)
For complex assemblies (lamps, multi-plate token systems, gear mechanisms), write `models/<slug>/spec/product.md` (numbered behavior invariants) and `spec/tech.md` (exact dimensional stack, clearance math, and test mapping) before writing CAD code.

### Step 2 — Scaffold or Open Model
```bash
npm run new -- <slug>                   # OpenRSCAD (.scad) + model.json
npm run new -- <slug> --engine sculta   # Sculta (.sculta) + model.json
```

### Step 3 — Headless Visual Iteration Loop (Mandatory Before Handoff)
**Never hand off a model without visually inspecting rendered images.**
1. Compile & check dimensions/manifoldness:
   ```bash
   npm run build -- <slug>              # add --strict to fail hard on OpenRSCAD NotManifold warnings
   ```
2. Render studio 4-view quad + isometric hero PNGs + SVG blueprint + GLB:
   ```bash
   npm run render -- <slug>
   ```
3. Inspect `dist/<slug>/media/*_quad.png` and `*_iso.png` directly to catch:
   - Hollow shells, flat empty ledges, chopped crowns, kinks, or miter spikes.
   - Unsupported overhangs (`> 45°`), floating parts, or missing `Z = 0` bed grounding.
4. Iterate geometry until visual renders and `dist/<slug>/build.json` pass cleanly.

### Step 4 — Package & Publish for MakerWorld
```bash
npm run pack -- <slug> --open          # Builds STLs, .3mf, numbered studio PNGs, colorways, listing.md
npm run gallery                        # Updates local visual browser at dist/gallery/index.html
npm run release -- <slug> v1.0.0       # Uploads dist/<slug>/makerworld/* to GitHub Releases
```

---

## 4. Non-Negotiable 3D Printing Invariants (Bambu / FDM)

Full 20-rule checklist: `.agents/rules/3d-printing-rules.md`.

1. **Watertight Manifold Solids:** Closed manifold meshes only. Zero self-intersections, zero open shells.
2. **Z = 0 Bed Grounding & Orientation:** Export every printable part in its default print orientation resting flat at `Z = 0` (e.g., flip flared lamp tiers upside down so the narrower flat collar sits on the bed).
3. **First-Layer Elephant's Foot Chamfer:** Include a `0.5 mm` 45° bottom chamfer on bed-contacting edges.
4. **Wall & Stroke Minimums:** Walls `>= 1.6 mm` (multiples of `0.4 mm` nozzle); recessed/inlaid 2D icon strokes `>= 1.05 mm`.
5. **Support-Free Overhangs & Bridges:** Overhangs `<= 45°` from vertical; horizontal bridges `<= 15 mm`; horizontal holes use teardrop tops.
6. **Print-in-Place & Assembly Clearances:**
   - Moving/interlocking print-in-place joints: `0.30–0.40 mm`
   - Twist-lock / bayonet radial clearance: `0.30 mm` (`0.25 mm` axial)
   - Vertical holes: oversize `+0.15–0.20 mm` for FDM shrinkage.
7. **Bambu Bed Bounds:** Every build plate fits within `256 × 256 × 256 mm`.

---

## 5. Hard-Won CAD Lessons Learned (Do Not Regress)

These lessons came directly from real bugs solved across our lamps, token boards, swirls, and mechanical projects:

- **Always Millimeters & Native `.3mf` for Slicers (Never `.glb`):** We ALWAYS work in **millimeters (`unit="millimeter"`)**. Never deliver `.glb` files for Bambu Studio / MakerWorld — glTF/GLB stores coordinates in meters, which triggers Bambu Studio's *"Object too small — import using millimeters?"* prompt. `npm run pack -- <slug>` packs both single-color and multicolor AMS models via `tools/pack-ams-3mf.py` into native millimeter Bambu Studio `.3mf` projects (centered on `256×256 mm` with AMS extruder slots & filament colors). `.glb` is opt-in (`npm run render -- <slug> --glb`) for web previewing only.
- **Multicolor AMS Boolean Discipline:** Never union overlapping solids of different colors (causes CGAL/Manifold to drop internal boundaries). Apply strict **2D priority clipping** (`ColorA`, `ColorB - ColorA`, `ColorC - (ColorA ∪ ColorB)`) before 3D extrusion, and subtract disjoint color solids **sequentially** from the base body to avoid 2D union pinch vertices.
- **Avoid Miter Spikes & Polygon Quantization Collisions:** Use `offset(r=...)` or 4-corner `hull()` circles instead of `offset(delta=...)` on 2D rounded shapes.
- **Zero Emoji Font Dependencies:** `Apple Color Emoji.ttc` is a bitmap `sbix` font and produces **0 triangles** in OpenRSCAD. Author token/board icons as **pure procedural 2D BOSL2 geometry** (`>= 1.05 mm` stroke width) so models compile identically everywhere with zero warnings.
- **Guard Empty Children in OpenRSCAD:** Before passing conditional color geometry into `difference()` or `intersection()`, guard with boolean predicates (e.g., `face_has_red`) so OpenRSCAD never receives an empty child.
- **Double-Sided Token Mirroring:** Bottom-face inlays (`Z = 0..0.6 mm`) must pass through `mirror([1, 0, 0])` so text and asymmetric art read left-to-right when flipped face-up.
- **Shared Hardware Foundations:** Place reusable personal OpenSCAD modules in `libs/` (auto-mounted on `OPENSCADPATH`) and import them with `use <my_module.scad>`.
- **Customizer Conventions:** Group user-facing parameters with `/* [Section] */` headers, inline slider hints (`// [min:step:max]`), and `/* [Hidden] */` for internal constants.

---

## 6. Agent Skills Index

- **`.agents/skills/cad-visual-iteration/SKILL.md`** — Headless OpenRSCAD + Sculta visual QA loop and CLI reference.
- **`.agents/skills/3d-print-validation/SKILL.md`** — Manifold, multicolor AMS, overhang, wall, and bed-grounding verification checklist.
- **`.agents/skills/makerworld-publishing/SKILL.md`** — `model.json` manifest schema, `npm run pack`, `tools/bambu-3mf.py`, and GitHub Release publishing.
- **`.agents/rules/spec-workflow.md`** — Spec-driven `product.md` → `tech.md` workflow for complex multi-part designs.
