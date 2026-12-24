---
name: makerworld-publishing
description: End-to-end MakerWorld release automation using model.json manifests, npm run pack, Sculta studio renders, Bambu Studio .3mf inspection/editing (tools/bambu-3mf.py), and GitHub Releases.
---

# MakerWorld Publishing & Automation Skill

Use this skill whenever preparing a model in `cad-studio` for **MakerWorld**, **Bambu Studio**, or **GitHub Releases**—replacing one-off export scripts with declarative `model.json` manifests.

## 1. Author `models/<slug>/model.json`

Every publishable model declares its variants, studio colorways, print profile, and MakerWorld metadata in `models/<slug>/model.json`:

```json
{
  "slug": "my-model",
  "title": "Human-Readable MakerWorld Title",
  "summary": "One-paragraph pitch highlighting support-free geometry and key features.",
  "engine": "openrscad",
  "entry": "my_model.scad",
  "palette": "frost",
  "colorways": ["rose", "champagne"],
  "heroVariant": "standard",
  "variants": [
    { "id": "standard", "label": "Standard", "params": { "size": 96 } }
  ],
  "print": {
    "nozzle": "0.4 mm",
    "layerHeight": "0.20 mm",
    "walls": 3,
    "infill": "15% gyroid",
    "supports": false,
    "brim": false,
    "filament": ["Bambu PLA Silk Frost"]
  },
  "notes": "Print flat at Z=0 with zero supports.",
  "makerworld": {
    "category": "Home & Decor",
    "license": "Standard Digital File License",
    "tags": ["parametric", "no-supports"]
  }
}
```

Available Sculta palettes in `tools/config.mjs`: `frost`, `rose`, `berry`, `champagne`, `mint`, `clay`, `obsidian`, `emerald`, `crimson`.

## 2. One-Command MakerWorld Bundle (Native Millimeter `.3mf`)

```bash
npm run pack -- <slug> --open
```

Generates a drag-and-drop bundle under `dist/<slug>/makerworld/` (gitignored):
- `files/*.3mf` — Native **Bambu Studio `.3mf`** (`unit="millimeter"`, centered on `256×256 mm`, pre-assigned AMS extruders & filament hex colors via `tools/pack-ams-3mf.py`, zero "Object too small" prompts).
- `files/*.stl` — Raw millimeter STLs for reference/fallback.
- `photos/01_cover_*.png`, `02_views_*.png`, `03_colorway_*.png`, `...` — Numbered 1024px Sculta PBR renders ordered for MakerWorld gallery upload.
- `listing.md` — Copy-paste title, description, variant dimensions table, recommended print settings, category, license, and tags.

> [!IMPORTANT]
> **Never upload or open `.glb` in Bambu Studio.** glTF/GLB uses meters, which triggers Bambu Studio's *"Object too small"* dialog. `.glb` is disabled by default (`--glb` opt-in for web previews only).

### Multicolor AMS Variants in `model.json`
Add a `parts` array inside any variant to compile disjoint color STLs and pack them into one multi-extruder Bambu Studio `.3mf`:
```json
{
  "id": "vortex_ams",
  "label": "Vortex Frost (3-Color AMS)",
  "params": { "design_style": "vortex_frost" },
  "parts": [
    { "id": "base", "name": "1_Base_Wall", "extruder": 1, "color": "#DCE8F0", "params": { "export_mode": "base_layer" } },
    { "id": "mid",  "name": "2_Crystals",  "extruder": 2, "color": "#A7CCE0", "params": { "export_mode": "mid_layer" } },
    { "id": "top",  "name": "3_Ribbons",   "extruder": 3, "color": "#FFFFFF", "params": { "export_mode": "top_layer" } }
  ]
}
```

## 3. Multi-Plate / AMS Bambu Studio `.3mf` Manipulation

When splitting plates, renaming AMS sub-parts, or embedding cover photos and Project tab rich-text HTML into a Bambu Studio `.3mf`, use `tools/bambu-3mf.py` (full reference in `docs/BAMBU_3MF.md`):

```bash
npm run 3mf -- inspect path/to/project.3mf
npm run 3mf -- export-manifest path/to/project.3mf -o manifest.json
npm run 3mf -- update --config manifest.json --backup-dir ./backups
npm run 3mf -- verify path/to/project.3mf
```

## 4. Visual Gallery & Versioned Binary Storage

- **Local visual browser:** `npm run gallery` updates `dist/gallery/index.html` and `dist/gallery/catalog.json`.
- **GitHub Releases (no git bloat):** `npm run release -- <slug> v1.0.0` uploads all `.stl`, `.3mf`, and studio `.png` assets plus `listing.md` notes to a tagged GitHub Release on your repository.
