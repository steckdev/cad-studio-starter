---
name: 3d-print-validation
description: Verification checklist and FDM/AMS design rules ensuring OpenRSCAD and Sculta models are watertight, manifold, support-free, and optimized for Bambu Studio / MakerWorld.
---

# 3D Print Validation Skill

Run this validation checklist on every new or modified model in `models/<slug>/` before packaging or handing off.

## 1. Automated Gate (OpenRSCAD + Sculta)

```bash
npm run build -- <slug> --strict     # Compiles STLs, fails on OpenRSCAD NotManifold warnings
sculta inspect --unit mm --json dist/<slug>/stl/<variant>.stl
```

Verify in output / `dist/<slug>/build.json`:
- Exit code `0` with zero `ManifoldStatus(NotManifold)` warnings.
- Bounding box fits Bambu `256 × 256 × 256 mm` printable bed.
- `bbox_min[2] == 0.0` (grounded flat on `Z = 0`).
- Watertight closed mesh with positive volume.

## 2. Multicolor AMS Boolean Verification (Critical)

- **Zero overlapping color volumes:** Never union overlapping colored solids—CGAL/Manifold drops internal boundaries and breaks slicer multi-material assignment.
- **2D Priority Clipping:** Clip color layers disjointly in 2D *before* 3D extrusion (`Color1`, `Color2 - Color1`, `Color3 - (Color1 ∪ Color2)`).
- **Sequential Base Subtraction:** Subtract each disjoint color solid sequentially from the base body (avoids 2D union pinch vertices).
- **Empty-Child Guard:** Guard conditional color modules with boolean predicates before `difference()`/`intersection()` in OpenRSCAD.
- **Double-Sided Mirroring:** Mirror bottom-face inlays (`Z = 0..0.6 mm`) via `mirror([1, 0, 0])` so text/icons read left-to-right when flipped.

## 3. FDM Geometry & Printability Checklist

1. **Bottom Chamfer:** `0.5 mm` 45° elephant's foot chamfer on all bed-contacting perimeters.
2. **Wall Thickness:** `>= 1.6 mm` structural walls (multiples of `0.4 mm` nozzle); `>= 1.05 mm` minimum 2D icon/inlay stroke width.
3. **Overhangs & Bridges:** Overhangs `<= 45°` from vertical; horizontal bridges `<= 15 mm`; horizontal circular holes use teardrop tops.
4. **Print Orientation:** Export parts already oriented for zero supports (e.g., flared lamp tiers flipped `180°` upside down onto their flat narrow collar at `Z = 0`).
5. **Clearances:**
   - Print-in-place moving joints: `0.30–0.40 mm`
   - Twist-lock / bayonet radial fit: `0.30 mm` (`0.25 mm` axial)
   - Vertical screw/hanging holes: `+0.15–0.20 mm` oversize for FDM shrinkage.
6. **No Font / Miter Traps:**
   - Never use `Apple Color Emoji.ttc` (bitmap `sbix` → 0 triangles). Use procedural 2D BOSL2 geometry.
   - Use `offset(r=...)` or 4-corner `hull()` circles instead of `offset(delta=...)` to avoid miter spikes.
