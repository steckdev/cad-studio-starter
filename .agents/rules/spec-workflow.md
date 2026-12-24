---
trigger: model_decision
description: Spec-driven workflow for multi-part or mechanical CAD projects in cad-studio using models/<slug>/spec/product.md and tech.md.
---

# Spec-Driven CAD Workflow

Use this workflow for multi-part assemblies, lamps, game token systems, or mechanical mechanisms:

1. **Product Spec (`models/<slug>/spec/product.md`):** Define numbered behavior invariants, target dimensions, bed-size constraints, and non-goals before coding.
2. **Tech Spec (`models/<slug>/spec/tech.md`):** Map each numbered invariant to exact modules (`.scad` / `.sculta`), shared `libs/` dependencies, Customizer parameters (`/* [Section] */`), clearance math, and bed-orientation (`Z = 0`) rules from `.agents/rules/3d-printing-rules.md`.
3. **Implementation & Manifest:** Author `models/<slug>/<name>.scad` (or `.sculta`) and `models/<slug>/model.json`.
4. **Visual & Print Verification:** Run `npm run build -- <slug> --strict` and `npm run render -- <slug>`, visually inspect the PNGs in `dist/<slug>/media/`, and verify every numbered invariant.
5. **MakerWorld Pack & Gallery:** Run `npm run pack -- <slug>` and `npm run gallery`.
