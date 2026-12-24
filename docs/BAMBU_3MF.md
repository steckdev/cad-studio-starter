# Bambu Studio `.3mf` Project Workflow & CLI Guide

`tools/bambu-3mf.py` (or `npm run 3mf -- ...`) inspects, splits, renames, updates, and verifies **Bambu Studio (`02.09+`) / MakerWorld `.3mf` project files** directly from JSON manifests—without opening Bambu Studio manually for bulk plate splitting, object/sub-part naming, cover thumbnail wiring, or Project tab rich-text descriptions.

---

## Quick Start Commands

### 1. Inspect an Existing `.3mf`
Prints printer/bed dimensions, AMS filament slots, Project metadata, embedded photos, and every build plate's objects, sub-parts, and local `[0..256]` XY coordinates:

```bash
python3 tools/bambu-3mf.py inspect ~/Downloads/Example_Project.3mf
```

### 2. Bootstrap a JSON Manifest from Any `.3mf`
Generates an editable JSON config populated with all current plates, object IDs, sub-part names, and metadata:

```bash
python3 tools/bambu-3mf.py export-manifest ~/Downloads/MyProject.3mf -o manifest.json
```

### 3. Update or Split `.3mf` Projects from a Manifest
Updates a single `.3mf` in place—or splits one multi-plate master `.3mf` into multiple standalone `.3mf` project files—and runs automatic integrity & plate-bounds verification:

```bash
python3 tools/bambu-3mf.py update --config manifest.json --backup-dir ./backups
```

### 4. Verify `.3mf` Integrity & Plate Coordinates
Checks ZIP integrity, required XML/JSON files, sub-model references, cover images, and verifies all object transforms land inside the printer's printable bed bounds:

```bash
python3 tools/bambu-3mf.py verify ~/Downloads/Example_*.3mf
```

> **Dependency:** Requires Python 3 + `Pillow` (`pip install Pillow`) only when embedding/resizing cover photos (`pictures` array).

---

## How Bambu Studio Stores Data Inside a `.3mf` Archive

A Bambu Studio `.3mf` file is a standard ZIP container with Open Packaging Conventions (OPC) relationships plus Bambu-specific `Metadata/` and `Auxiliaries/` folders:

| Path inside `.3mf` | Purpose |
| :--- | :--- |
| `3D/3dmodel.model` | Root 3MF XML: `<metadata>` tags (`Title`, `Description`, `ProfileTitle`, `ProfileDescription`, `DesignerCover`, `ProfileCover`, `License`, etc.), `<resources><object>` component references, and `<build><item transform="..."/>` world positions. |
| `3D/Objects/object_*.model` | Actual triangle meshes and multi-volume sub-parts referenced via `p:path="/3D/Objects/object_N.model"`. |
| `3D/_rels/3dmodel.model.rels` | OPC relationships listing every `3D/Objects/object_*.model` used by `3D/3dmodel.model`. |
| `Metadata/project_settings.config` | JSON print profile: `printer_model`, `printable_area` (e.g. `256x256`), `layer_height`, `filament_type`, `filament_colour`. |
| `Metadata/model_settings.config` | XML tree mapping `<object>` / `<part>` names & extruders, `<plate>` definitions (`plater_id`, `plater_name`, `<model_instance>`), and `<assemble>` view offsets. |
| `Metadata/plate_N.png` (+ `_small`, `top_N`, `pick_N`, `plate_no_light_N`) | Per-plate isometric, top-down, and object-picking thumbnails indexed by 1-based `plater_id`. |
| `Metadata/cut_information.xml` & `filament_sequence.json` | Sequential object cut checksums (`1..K`) and per-plate filament sequence arrays (`plate_1..plate_N`). |
| `Auxiliaries/Model Pictures/*` | Gallery photos shown in Bambu Studio's **Project** tab and uploaded to MakerWorld. |
| `Auxiliaries/Profile Pictures/*` | Cover image(s) for the Print Profile section. |
| `Auxiliaries/.thumbnails/` | `thumbnail_3mf.png` (`512x512`), `thumbnail_middle.png` (`512x512`), and `thumbnail_small.png` (`128x128`) used by OS Finder/Explorer, Bambu Studio home screen, and printer LCDs. |
| `_rels/.rels` & `[Content_Types].xml` | Root thumbnail relationships (`cover-thumbnail-middle`, `cover-thumbnail-small`) and MIME content types (`model`, `rels`, `png`, `jpg`, `gcode`). |

---

## Critical Bambu Studio Internals Handled Automatically

When modifying `.3mf` files outside Bambu Studio, four non-obvious rules from Bambu Studio's C++ implementation (`bbs_3mf.cpp` and `PartPlate.cpp`) must be respected:

1. **Multi-Plate XY Grid Math (`PartPlate.hpp` / `PartPlate.cpp`):**
   - Bambu Studio places all plates in a single global 3D coordinate space using stride `plate_width * 1.2` (`256 * 1.2 = 307.2 mm` in `+X` for columns and `-307.2 mm` in `-Y` for rows).
   - Grid column count is **not** fixed; it changes dynamically with total plate count `N`:
     ```python
     value = math.sqrt(N)
     cols = round(value) + 1 if value > round(value) else round(value)
     # N=1 -> 1 col | N=2,3,4 -> 2 cols | N=5..9 -> 3 cols
     ```
   - Whenever you delete, split, or reorder plates (for example, extracting Plate 3 from a 9-plate `3-col` file into a 3-plate `2-col` file, or moving Plate 8 to Plate 1), `bambu-3mf-project.py` automatically shifts every `<item transform="m0..m8 tx ty tz"/>` by `(new_origin_x - old_origin_x, new_origin_y - old_origin_y)` so objects stay centered on their target plates instead of floating off-bed.

2. **Two-Level Escaped HTML in `Description` & `ProfileDescription` (`bbs_3mf.cpp`):**
   - Bambu Studio's Project tab uses an HTML rich-text view (`<h3>`, `<p>`, `<ul>`, `<li>`, `<strong>`).
   - On save, `bbs_3mf.cpp` runs `xml_escape()` on the HTML string *before* serializing XML, and on load runs `xml_unescape()` *after* Expat XML parsing. `bambu-3mf-project.py` matches this exact two-level encoding so rich formatting displays cleanly without raw tags.

3. **Bare Filename in `DesignerCover` / `ProfileCover` + `ZIP_STORED` Images:**
   - `<metadata name="DesignerCover">` and `<metadata name="ProfileCover">` store **only the filename** (e.g. `01_cover.jpg`), resolved inside `Auxiliaries/Model Pictures/` and `Auxiliaries/Profile Pictures/`.
   - `.png` and `.jpg` entries are written with `ZIP_STORED` (uncompressed), matching `nocomp_exts` in `bbs_3mf.cpp`.

4. **Multicolor Sub-Part Naming (`OpenSCAD -> Bambu Studio`):**
   - When importing multicolor `.3mf` files exported from OpenSCAD Playground, sub-parts default to generic names (`ColorPart_0` or `OpenSCAD Model_2`).
   - Setting `object_renames` in the manifest renames both top-level objects and each sub-part inside `Metadata/model_settings.config` so AMS filament assignment in Bambu Studio is self-documenting.

---

## Manifest JSON Schema Example

A single manifest can define `"targets": [ ... ]` to split one master `.3mf` project into multiple clean `.3mf` deliverables in one pass:

```json
{
  "targets": [
    {
      "source_3mf": "~/Downloads/Master_Project.3mf",
      "output_3mf": "~/Downloads/Example_Split_Project.3mf",
      "title": "Example Modular Coaster Set",
      "profile_title": "0.20mm Face-Down AMS Multicolor",
      "license": "CC License",
      "designer": "",
      "description_html": "<h3>Example Modular Coaster Set</h3><p>Support-free multicolor print.</p>",
      "profile_description_html": "<p><strong>Print Settings:</strong> Face-down on Textured PEI, 0.20mm layers, no supports.</p>",
      "plates": [
        { "source_plate": 1, "name": "COASTER_BASE_PLATE" },
        { "source_plate": 2, "name": "COASTER_HOLDER_PLATE" }
      ],
      "pictures": [
        { "name": "01_cover.jpg", "src": "./photos/cover.jpg" }
      ],
      "object_renames": {
        "102": {
          "name": "Coaster_1",
          "parts": [
            "Base_Body",
            "Accent_Ring",
            "Center_Inlay"
            "Intercardinal_Exit_Arrows"
          ]
        }
      }
    }
  ]
}
```

### Field Reference
- `source_3mf` *(required)*: Input `.3mf` path (absolute or relative to manifest directory).
- `output_3mf` *(optional)*: Output `.3mf` path. Defaults to updating `source_3mf` in place.
- `plates` *(optional)*: Ordered array of `{ "source_plate": <1-based old plater_id>, "name": "<new plate name>" }`. Omit to keep all plates in their current order. Unreferenced plates, objects, and `3D/Objects/*.model` files are pruned automatically.
- `pictures` *(optional)*: Array of `{ "name": "01_hero.jpg", "src": "path/to/photo.jpg" }` (or plain path strings). The **first image** becomes `DesignerCover`, `ProfileCover`, and generates the `512x512` & `128x128` 3MF thumbnails. Omit to preserve any existing `Auxiliaries/` assets.
- `object_renames` *(optional)*: Map of `"<object_id>"` to either `"New_Object_Name"` or `{ "name": "New_Object_Name", "parts": ["Part_1", "Part_2", ...] }`.
- `default_object_name` *(optional)*: Fallback name applied to any kept object ID not listed in `object_renames` (handy for plates with 50+ identical token instances).
