# CAD Studio Starter

An AI-assisted parametric 3D CAD studio & 3D printing pipeline powered by **OpenRSCAD (BOSL2)** and **Sculta**.

Describe an idea to your AI coding agent (Antigravity, GitHub Copilot, etc.), and it uses the rules and skills in `AGENTS.md`, `.agents/`, and `.github/` to:
1. Author parametric 3D-printable geometry in **OpenRSCAD + BOSL2** (`.scad`) or **Sculta** (`.sculta`).
2. Compile and validate watertight, manifold, support-free geometry in milliseconds.
3. Render headless 1024px multi-angle studio previews via **Sculta** so the agent can visually inspect and iterate on its own work.
4. Package print-ready millimeter **Bambu Studio `.3mf`** files, STLs, studio photos, and MakerWorld listings in one command.

---

## Layout

- `models/<slug>/` — Self-contained model projects (`.scad` or `.sculta`, `model.json`, optional `spec/` & `assets/`).
  - `models/starter-coaster/` — Starter **OpenRSCAD + BOSL2** parametric coaster with Customizer sliders.
  - `models/starter-bracket/` — Starter **Sculta** mechanical L-bracket.
- `libs/` — Shared reusable OpenSCAD modules (automatically mounted on `OPENSCADPATH`).
- `tools/` — Unified build, Sculta studio render, Bambu `.3mf` packer, MakerWorld bundler, local HTML gallery, and GitHub Release scripts.
- `.agents/` & `.github/` — Agent rules, 3D printing guardrails, visual QA skills, and MakerWorld publishing workflows.
- `dist/` — **Gitignored** generated artifacts (STLs, `.3mf`, PNGs, SVGs, MakerWorld upload bundles).

---

## Prerequisites

1. **Node.js `>= 18.12`** and **Python 3** (standard library; optional `Pillow` for `tools/bambu-3mf.py` image embedding).
2. **OpenRSCAD CLI** (`openrscad`) + **BOSL2** library installed in `~/Documents/OpenSCAD/libraries/BOSL2` (or set `OPENSCADPATH` in `.env`).
3. **Sculta CLI** (`sculta`) installed on your `PATH` or `~/.local/bin/sculta` (handles B-rep `.sculta` builds, mesh inspection, and headless studio PNG/SVG rendering).
4. Optional: **Bambu Studio** (to slice `.3mf` files) and **GitHub CLI (`gh`)** (for `npm run release`).

Verify your local setup anytime with:

```bash
npm run doctor
```

Copy `.env.example` to `.env` if your `openrscad`, `sculta`, or `OPENSCADPATH` live in custom locations.

---

## Quick Commands

```bash
npm run doctor                                 # Verify OpenRSCAD, Sculta, Python, gh CLI
npm run new -- my-model                        # Scaffold models/my-model/ (.scad + model.json)
npm run new -- my-bracket --engine sculta      # Scaffold a Sculta B-rep model
npm run build -- starter-coaster --strict      # Compile STL + manifold & bounding-box check
npm run render -- starter-coaster              # Render 4-view quad, iso hero, colorways, SVG
npm run pack -- starter-coaster --open         # Build .3mf + STL + numbered photos + listing.md
npm run gallery                                # Generate local visual catalog at dist/gallery/index.html
npm run release -- starter-coaster v1.0.0      # Publish bundle to GitHub Releases
```

---

## Trying It With Your AI Agent

Open this repo in your AI IDE and try a prompt like:
- *"Create a new OpenRSCAD model `desk-pen-cup` — a ribbed cylindrical pen holder, 80 mm wide, 100 mm tall, support-free, and render previews so we can review it."*
- *"Create a new Sculta model `under-desk-hook` — a sturdy headphone hook with two M4 screw holes, validate printability, and render a 4-view quad."*

The agent will follow `AGENTS.md` and `.agents/skills/cad-visual-iteration/SKILL.md` to build, visually inspect, and refine the design automatically.
